from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import chess
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from robochess.coach import AnalysisLimits, CoachAnalyzer
from robochess.coach_explain import explain_move
from robochess.engine import EngineError, SearchCancellation, best_move, probe_engine
from robochess.fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play
from robochess.gui import MainWindow, STYLE
from robochess.neural_vision import ChessQLiteClassifier, NEURAL_MODELS, NeuralFreeOptics
from robochess.online import OnlineError, OnlineGame, PRESETS, Provider, TimeControl, read_history
from robochess.online_controller import OnlineController
from robochess.online_http import NDJSON, OnlineHTTP, Response
from robochess.online_physical import PhysicalOnline, PhysicalOnlinePhase
from robochess.online_providers import ChessComAPI, LichessAPI
from robochess.optics import OpticalReading
from robochess.robotics.web import RobotWebView
from robochess.vision import RECTIFIED, Calibration, FrameAssessment


TOKEN = "fixture_session_token"
ID = "abcD5678"
PROFILE = {"id": "bianco", "username": "Bianco", "perfs": {"rapid": {"rating": 1500, "games": 12}}}
PGN = """[Event "Prova sintetica"]
[White "Bianco"]
[Black "Nero"]
[Date "2026.12.08"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

"""


@dataclass
class MockRequest:
    path: str
    done: object
    fields: dict
    cancelled: bool = False

    def cancel(self):
        self.cancelled = True
        if callback := self.fields.get("on_cancel"):
            callback()

    def open(self):
        assert not self.cancelled
        self.fields["opened"]()

    def record(self, value):
        assert not self.cancelled
        self.fields["record"](value)

    def reply(self, status=200, data=None, headers=None, problem=""):
        assert not self.cancelled
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.done(Response(status, body, headers or {}, problem))


class MockHTTP:
    def __init__(self):
        self.requests = []
        self.delay = 0

    def send(self, path, done, **fields):
        job = MockRequest(path, done, fields)
        self.requests.append(job)
        return job

    def last(self, path):
        return next(request for request in reversed(self.requests) if request.path.startswith(path))

    def request_delay_ms(self):
        return self.delay

    def close(self):
        for request in self.requests:
            request.cancel()


class MockProvider(LichessAPI):
    provider = Provider.ONLINE_MOCK


class MockCredentials:
    token = None

    def read(self):
        return self.token

    def save(self, token, _username):
        self.token = token

    def delete(self):
        self.token = None


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def backend(app, tmp_path):
    http = MockHTTP()
    controller = OnlineController(MockProvider(http), tmp_path / "local" / "recovery.json", MockCredentials())
    yield controller, http
    controller.close()
    assert not fair_play.active


def account(controller, http, *, board_scope="board:play", remember=False, ongoing=(), token=TOKEN):
    controller.login(token, remember=remember)
    http.last("/api/token/test").reply(data={TOKEN: {"userId": "bianco", "scopes": board_scope}})
    if "board:play" not in board_scope:
        return
    http.last("/api/account").reply(data=PROFILE)
    http.last("/api/stream/event").open()
    http.last("/api/account/playing").reply(data={"nowPlaying": list(ongoing)})


def state(moves="", status="started", **fields):
    return {"type": "gameState", "moves": moves, "wtime": 900000, "btime": 899000,
            "winc": 10000, "binc": 10000, "status": status, **fields}


def game_full(moves="", status="started", *, black=False, fen="startpos", **fields):
    players = ({"id": "bianco", "name": "Bianco", "rating": 1500},
               {"id": "nero", "name": "Nero", "rating": 1520})
    if black:
        players = tuple(reversed(players))
    return {"type": "gameFull", "id": ID, "variant": {"key": "standard"}, "speed": "rapid",
            "initialFen": fen, "white": players[0], "black": players[1], "state": state(moves, status, **fields)}


def ongoing(identifier=ID, *, variant="standard", speed="rapid"):
    return {"gameId": identifier, "variant": {"key": variant}, "speed": speed, "color": "white",
            "opponent": {"username": "Nero", "rating": 1520}, "compat": {"board": True}}


def open_game(controller, http, moves="", *, black=False):
    events = http.last("/api/stream/event")
    events.record({"type": "gameStart", "game": ongoing()})
    controller.resume(ID)
    stream = http.last("/api/board/game/stream/")
    stream.record(game_full(moves, black=black))
    return stream


def physical_frame(moves="", *, fen=chess.STARTING_FEN, uncertain=(), untyped=None, size=RECTIFIED):
    board = chess.Board(fen)
    for move in moves.split():
        board.push_uci(move)
    pieces = board.piece_map()
    frame = np.zeros((size, size, 3), dtype=np.uint8)
    tile = size // 8
    margin = tile // 5
    for square, piece in pieces.items():
        row, col = 7 - chess.square_rank(square), chess.square_file(square)
        frame[row*tile + margin:(row + 1)*tile - margin, col*tile + margin:(col + 1)*tile - margin] = (
            220 if piece.color else 100)
    return OpticalReading(frame, FrameAssessment({sq: p.color for sq, p in pieces.items()}, uncertain, 0.),
                          {sq: p.piece_type for sq, p in pieces.items() if sq != untyped}, 2., 40.)


@pytest.mark.parametrize("turns", range(4))
def test_online_chessq_preserves_whole_frame_and_rotates_by_calibration(monkeypatch, turns):
    source = physical_frame("e2e4", size=80).rectified
    corners = ((0, 0), (79, 0), (79, 79), (0, 79))
    calibration = Calibration(80, 80, corners).rotated(turns)
    camera = np.rot90(source, -turns)
    received = []
    model = object.__new__(ChessQLiteClassifier)
    board = chess.Board()
    board.push_uci("e2e4")
    probabilities = np.zeros((64, 13))
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        probabilities[square, model.classes.index(piece.symbol()) if piece else 0] = 1.
    monkeypatch.setattr(model, "classify", lambda frame: received.append(frame) or probabilities)
    monkeypatch.setattr("robochess.neural_vision._free_backend", lambda *args: model)
    default = NeuralFreeOptics(calibration, NEURAL_MODELS[2], Path("."))
    online = NeuralFreeOptics(calibration, NEURAL_MODELS[2], Path("."), orient_chessq=True)
    default.read(camera)
    reading = online.read(camera)
    assert np.array_equal(received[0], camera) and np.array_equal(received[1], source)
    assert reading.types[chess.E4] == chess.PAWN and reading.assessment.pieces[chess.E4] == chess.WHITE


@pytest.mark.parametrize("black", [False, True])
def test_physical_full_move_cycle_from_simulated_camera(app, tmp_path, monkeypatch, black):
    import robochess.online_qt as ui

    transport = MockHTTP()
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False,
                        online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
    try:
        panel, optics = window.online, window.optics
        controller = panel.controller
        camera = type("SimulatedCamera", (), {"close": lambda self: None})()
        monkeypatch.setattr(optics, "open_camera", lambda: setattr(optics, "video", camera))
        spoken = []
        monkeypatch.setattr(window.voice_panel, "say", lambda msg, channel: spoken.append((msg, channel)))
        now = monotonic()
        monkeypatch.setattr(ui, "monotonic", lambda: now)

        def capture(moves, **options):
            nonlocal now
            reading = physical_frame(moves, **options)
            for _ in range(5):
                now += .3
                optics.consume(reading.rectified, reading, None)

        panel.play_mode.setCurrentIndex(1)
        assert optics.video is None
        panel.lobby_camera.click()
        assert optics.video is camera
        panel.camera_preview_toggle.setChecked(True)
        assert panel.camera_preview_window.isVisible()
        panel.camera_preview_window.close()
        assert not panel.camera_preview_toggle.isChecked()
        capture("")
        assert panel.physical_setup_ready
        account(controller, transport)
        before = "e2e4" if black else ""
        our_move = "e7e5" if black else "e2e4"
        opponent = "g1f3" if black else "e7e5"
        updated = " ".join(filter(None, (before, our_move)))
        stream = open_game(controller, transport, before, black=black)
        assert panel.uses_physical and panel.board.white_at_bottom() is not black and fair_play.active
        assert panel.match_details.currentWidget() is panel.physical_controls
        if black:
            assert panel.physical.phase is PhysicalOnlinePhase.REPLICA
            capture(updated)
            assert not panel.confirm_observed.isEnabled()
        capture(before)
        assert panel.physical.phase is PhysicalOnlinePhase.USER
        assert panel.match_title.text() == "Tocca a te"
        panel.select(chess.E7 if black else chess.E2)
        panel.drag(chess.E7 if black else chess.E2, chess.E5 if black else chess.E4)
        panel.move_entry.setText(our_move)
        panel.submit_keyboard()
        capture(updated, uncertain=(chess.B1,))
        assert not panel.confirm_observed.isEnabled()
        capture(updated, untyped=chess.E5 if black else chess.E4)
        assert not panel.confirm_observed.isEnabled()
        capture(updated)
        assert panel.physical.phase is PhysicalOnlinePhase.CONFIRM
        path = f"/api/board/game/{ID}/move/{our_move}"
        assert not any(job.path == path for job in transport.requests)
        now += 6
        panel.update_clocks()
        assert not panel.confirm_observed.isEnabled()
        capture(updated)
        panel.confirm_observed.click()
        panel.confirm_observed.click()
        assert sum(job.path == path for job in transport.requests) == 1
        assert panel.physical.phase is PhysicalOnlinePhase.PENDING and controller.game.moves == tuple(before.split())
        transport.last(path).reply(data={"ok": True})
        assert controller.game.moves == tuple(before.split())
        stream.record(state(updated))
        assert controller.game.moves == tuple(updated.split())
        capture(updated)
        after = f"{updated} {opponent}"
        stream.record(state(after))
        assert panel.physical.phase is PhysicalOnlinePhase.REPLICA and panel.physical.last_received
        assert not panel.confirm_observed.isEnabled()
        capture(updated)
        assert not panel.confirm_observed.isEnabled()
        capture(after)
        assert panel.physical.phase is PhysicalOnlinePhase.USER
        assert sum(job.path == path for job in transport.requests) == 1
        assert any("Mossa confermata da Lichess" in msg for msg, _ in spoken)
        assert any("Riproduci" in msg for msg, _ in spoken)
        assert any("Tocca a te" in msg for msg, _ in spoken)

        window.tabs.setCurrentWidget(window.coach)
        stream.reply(503)
        assert panel.physical.phase is PhysicalOnlinePhase.OFFLINE and fair_play.active
        with pytest.raises(EngineError, match=FAIR_PLAY_MESSAGE):
            probe_engine("unused", SearchCancellation())
        assert not window.coach.analyse.isEnabled() and not window.reply_button.isEnabled()
        controller._open_game_stream()
        stream = transport.last("/api/board/game/stream/")
        stream.record(game_full(after, black=black))
        assert panel.physical.phase is PhysicalOnlinePhase.VERIFY
        capture(after)
        assert panel.physical.phase is PhysicalOnlinePhase.USER
        optics.stop()  # La sorgente simulata sparisce sotto la pipeline esistente.
        assert panel.physical.phase is PhysicalOnlinePhase.VERIFY
        assert not panel.confirm_observed.isEnabled()

        monkeypatch.setattr(panel, "confirm", lambda *args: False)
        panel._continue_digital()
        assert panel.uses_physical
        monkeypatch.setattr(panel, "confirm", lambda *args: True)
        panel._continue_digital()
        assert not panel.uses_physical and controller.selected_id == ID and controller.game.moves == tuple(after.split())
        assert panel.send_move.isEnabled() and fair_play.active
        assert not panel.match_details.isTabVisible(0) and panel.match_details.currentIndex() == 1
        stream.record(state(after, "resign", winner="black"))
        assert not fair_play.active
    finally:
        window.close()


@pytest.mark.parametrize(("moves", "move", "black"), [
    ("e2e4 d7d5", "e4d5", False),
    ("e2e4 e7e5 g1f3 b8c6 f1e2 g8f6", "e1g1", False),
    ("d2d4 d7d5 b1c3 g8f6 c1f4 e7e6 d1d2 f8e7", "e1c1", False),
    ("e2e4 a7a6 e4e5 d7d5", "e5d6", False),
    ("e2e4 d7d5 a2a4 g8f6 d1h5 f6h5 a4a5 h7h6 a5a6 b8c6 a6b7 c8e6", "b7a8q", False),
    ("e2e4 e7e5 d1h5 a7a6", "h5f7", False),
    ("f2f3 e7e5 g2g4", "d8h4", True),
])
def test_physical_special_moves_require_exact_replication_and_confirmation(backend, moves, move, black):
    controller, http = backend
    observation = PhysicalOnline()
    account(controller, http)
    stream = open_game(controller, http, moves, black=black)
    game = controller.game
    observation.update_server(game, controller.pending)
    proposal = f"{moves} {move}"
    observation.capture(physical_frame(proposal), 1)
    assert observation.proposal is None
    observation.capture(physical_frame(moves), 2)
    observation.capture(physical_frame(proposal), 3)
    assert observation.proposal == chess.Move.from_uci(move)
    observation.confirm(controller, 3)
    http.last(f"/api/board/game/{ID}/move/{move}").reply(data={"ok": True})
    assert controller.game.moves == tuple(moves.split())
    stream.record(state(proposal))
    observation.update_server(game, controller.pending)
    observation.capture(physical_frame(proposal), 4)
    assert observation.stock.board_view == game.board.piece_map()
    assert len(observation.stock.records) == 32
    assert observation.phase is PhysicalOnlinePhase.OPPONENT


def test_physical_unavailable_promotion_blocks_both_sides_and_cannot_guess_type(backend):
    controller, http = backend
    moves = "a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2"
    promoted = f"{moves} b7a8q"
    account(controller, http)
    stream = open_game(controller, http, moves)
    physical = PhysicalOnline()
    physical.update_server(controller.game, None)
    physical.capture(physical_frame(moves), 1)
    physical.capture(physical_frame(promoted, untyped=chess.A8), 2)
    assert physical.phase is PhysicalOnlinePhase.RECOGNIZING and physical.proposal is None
    physical.capture(physical_frame(promoted), 3)
    assert physical.phase is PhysicalOnlinePhase.UNAVAILABLE
    with pytest.raises(OnlineError):
        physical.confirm(controller, 3)
    stream.record(state(promoted))
    remote = PhysicalOnline()
    other_side = OnlineGame(game_full(promoted, black=True), "bianco")
    other_side.connected = True
    remote.update_server(other_side, None)
    remote.capture(physical_frame(promoted), 4)
    assert remote.unavailable and remote.phase is PhysicalOnlinePhase.UNAVAILABLE
    assert not any("/move/" in job.path for job in http.requests)


def test_physical_rejected_move_requires_restore_and_fresh_confirmation(backend):
    controller, http = backend
    account(controller, http)
    open_game(controller, http)
    physical = PhysicalOnline()
    physical.update_server(controller.game, controller.pending)
    physical.capture(physical_frame(""), 1)
    invented = replace(physical_frame("e2e4"), rectified=physical_frame("").rectified)
    physical.capture(invented, 2)
    assert physical.phase is PhysicalOnlinePhase.RECOGNIZING and not physical.proposal
    physical.capture(physical_frame("e2e4 e7e5"), 2.5)
    assert physical.phase is PhysicalOnlinePhase.RECOGNIZING and not physical.proposal
    physical.capture(physical_frame("e2e4"), 3)
    physical.confirm(controller, 3)
    path = f"/api/board/game/{ID}/move/e2e4"
    http.last(path).reply(422)
    physical.update_server(controller.game, controller.pending)
    physical.capture(physical_frame("e2e4"), 4)
    assert physical.phase is PhysicalOnlinePhase.VERIFY and not physical.proposal
    assert controller.game.moves == () and sum(job.path == path for job in http.requests) == 1
    physical.capture(physical_frame(""), 5)
    physical.capture(physical_frame("e2e4"), 6)
    assert physical.ready(controller, 6)


@pytest.mark.parametrize(("status", "winner"), [("mate", "black"), ("draw", None), ("resign", "white"),
                                              ("outoftime", "black"), ("aborted", None)])
def test_physical_terminal_state_blocks_confirmation(backend, status, winner):
    controller, http = backend
    account(controller, http)
    moves = "f2f3 e7e5 g2g4"
    stream = open_game(controller, http, moves, black=True)
    physical = PhysicalOnline()
    physical.update_server(controller.game, controller.pending)
    physical.capture(physical_frame(moves), 1)
    last = f"{moves} d8h4"
    physical.capture(physical_frame(last), 2)
    assert physical.ready(controller, 2)
    stream.record(state(last if status == "mate" else moves, status, winner=winner))
    physical.update_server(controller.game, controller.pending)
    assert physical.phase is PhysicalOnlinePhase.FINISHED and not physical.ready(controller, 2)
    assert not fair_play.active


@pytest.mark.parametrize(("minutes", "increment"), PRESETS)
def test_board_presets(minutes, increment):
    selected = TimeControl(minutes, increment, "black", True)
    fields = selected.fields()
    assert fields["time"] == minutes and fields["increment"] == increment
    assert fields["color"] == "black" and fields["rated"] == "true" and fields["variant"] == "standard"
    assert selected.fields(direct=True)["clock.limit"] == minutes * 60


def test_time_rules_and_increment_units():
    with pytest.raises(OnlineError):
        TimeControl(5, 0).fields()
    with pytest.raises(OnlineError):
        TimeControl(1, 0).fields(direct=True)
    assert TimeControl(5, 0).fields(direct=True)["clock.limit"] == 300
    assert TimeControl(8, 0).fields()["time"] == 8
    with pytest.raises(OnlineError):
        TimeControl(15, 5, "magenta").fields()


def test_ndjson_chunking_blank_lines_partial_tail_and_invalid_object():
    parser = NDJSON()
    assert list(parser.feed(b'\n{"mo')) == []
    assert list(parser.feed(b've":1}\r\n\n{"move":2}')) == [{"move": 1}]
    assert list(parser.feed(b"", final=True)) == [{"move": 2}]
    with pytest.raises(ValueError):
        list(parser.feed(b"[]\n"))


def test_black_castling_promotions_en_passant_and_clocks():
    game = OnlineGame(game_full("e2e4 e7e5", black=True), "bianco", now=10.0)
    assert game.color == chess.BLACK and game.players[chess.WHITE].name == "Nero"
    assert game.clock_ms(chess.WHITE, now=11.2) == 898800
    assert game.clock_ms(chess.BLACK, now=11.2) == 899000
    game.update(state("e2e4 a7a6 e4e5 d7d5 e5d6"), now=12.0)
    assert game.board.piece_at(chess.D5) is None
    assert game.board.piece_at(chess.D6) == chess.Piece(chess.PAWN, chess.WHITE)
    castle = OnlineGame(game_full("e8a8", black=True, fen="r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1"), "bianco")
    assert castle.board.king(chess.BLACK) == chess.C8
    assert castle.board.piece_at(chess.D8) == chess.Piece(chess.ROOK, chess.BLACK)
    assert castle.moves == ("e8c8",)
    promotion = OnlineGame(game_full("a7a8n", fen="8/P6k/8/8/8/8/8/7K w - - 0 1"), "bianco")
    assert promotion.board.piece_at(chess.A8) == chess.Piece(chess.KNIGHT, chess.WHITE)
    game.update({"moves": "", "status": "started"}, now=12.2)
    assert game.clock_ms(chess.WHITE) is None and game.clock_label(chess.BLACK) == "—"
    with pytest.raises(ValueError):
        game.update(state("e2e5"))
    assert game.moves == ()


def test_first_move_deadline_is_independent_of_the_main_clocks():
    game = OnlineGame(game_full("d2d4", black=True, expiration={"idleMillis": 1400, "millisToMove": 20000}),
                      "bianco", now=10.0)
    assert game.first_move_ms(now=12.0) == 16600
    assert game.clock_ms(chess.BLACK, now=12.0) == 899000
    assert game.first_move_ms(now=40.0) == 0 and not game.finished
    game.update(state("d2d4 e7e5"), now=41.0)
    assert game.first_move_ms(now=42.0) is None
    assert game.clock_ms(chess.WHITE, now=42.0) == 899000


@pytest.mark.parametrize(("status", "winner", "expected"), [
    ("outoftime", "black", "0–1 · Tempo esaurito"),
    ("mate", "white", "1–0 · Scacco matto"),
    ("resign", "black", "0–1 · Abbandono"),
    ("draw", None, "½–½ · Patta"),
    ("aborted", None, "Annullata"),
])
def test_verified_results(status, winner, expected):
    game = OnlineGame(game_full(status=status, winner=winner), "bianco")
    assert game.finished and game.result == expected


def test_authentication_scope_recovery_and_optional_credentials(backend):
    controller, http = backend
    account(controller, http, board_scope="challenge:read")
    assert controller.profile is None and "board:play" in controller.message
    assert len(http.requests) == 1 and not fair_play.active
    account(controller, http, remember=True)
    assert controller.ready and controller.scopes == ("board:play",)
    assert controller.credentials.token == TOKEN and not controller.safety_path.exists()
    assert http.last("/api/account").fields["token"] == TOKEN
    assert http.last("/api/token/test").fields["body"] == TOKEN.encode()
    controller.logout()
    assert controller.credentials.token is None and not fair_play.active


def test_seek_is_cancellable_and_close_before_start_still_loads_pairing(backend):
    controller, http = backend
    account(controller, http)
    controller.start_search(TimeControl())
    seek = http.last("/api/board/seek")
    assert seek.fields["form"] == TimeControl().fields() and fair_play.active
    seek.open()
    controller.cancel_matching()
    assert seek.cancelled and fair_play.active
    controller.refresh_games()
    http.last("/api/account/playing").reply(data={"nowPlaying": []})
    assert controller.can_pair and not fair_play.active
    controller.start_search(TimeControl())
    http.last("/api/board/seek").reply()
    http.last("/api/stream/event").record({"type": "gameStart", "game": ongoing()})
    http.last("/api/board/game/stream/").record(game_full())
    assert controller.can_move and fair_play.active
    assert TOKEN not in controller.safety_path.read_text(encoding="utf-8")


def test_move_requires_stream_confirmation_and_can_never_retry_itself(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http)
    first = chess.Move.from_uci("e2e4")
    controller.play(first)
    request = http.last("/api/board/game/" + ID + "/move/")
    assert request.path.endswith("/e2e4")
    request.reply(data={"ok": True})
    assert controller.game.moves == () and not controller.can_move
    stream.record(state("e2e4"))
    assert controller.game.moves == ("e2e4",) and controller.pending is None
    stream.record(state("e2e4 e7e5"))
    assert controller.can_move
    controller.play(chess.Move.from_uci("g1f3"))
    http.last("/api/board/game/" + ID + "/move/").reply(status=0, problem="Connessione scaduta.")
    assert stream.cancelled and not controller.can_move and fair_play.active
    reopened = http.last("/api/board/game/stream/")
    assert reopened is not stream
    reopened.record(game_full("e2e4 e7e5 g1f3 b8c6"))
    assert controller.pending is None and controller.can_move
    assert len([item for item in http.requests if "/move/" in item.path]) == 2
    reopened.record(state("e2e4 e7e5 g1f3 b8c6", "outoftime", winner="white"))
    assert controller.game.finished and not fair_play.active
    assert not controller.safety_path.exists()


def test_rejected_and_divergent_moves_preserve_authoritative_board(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http)
    controller.play(chess.Move.from_uci("e2e4"))
    http.last("/api/board/game/" + ID + "/move/").reply(status=400)
    assert controller.game.moves == () and not controller.can_move and "HTTP 400" in controller.message
    assert stream.cancelled
    stream = http.last("/api/board/game/stream/")
    stream.record(game_full())
    assert controller.can_move
    controller.play(chess.Move.from_uci("e2e4"))
    stream.record(state("d2d4 d7d5"))
    assert controller.game.moves == ("d2d4", "d7d5") and controller.pending is None
    assert "cronologia diversa" in controller.message


def test_first_reply_uses_the_game_stream_during_an_account_event_outage(backend):
    controller, http = backend
    account(controller, http, ongoing=(ongoing(),))
    assert fair_play.active and not controller.can_pair and not controller.can_move
    controller.resume(ID)
    stream = http.last("/api/board/game/stream/")
    stream.record(game_full(black=True))
    http.last("/api/stream/event").reply(503)
    stream.record(state("d2d4", expiration={"idleMillis": 200, "millisToMove": 20000}))
    assert not controller.ready and controller.can_move and fair_play.active
    controller.play(chess.Move.from_uci("e7e5"))
    request = http.last("/api/board/game/" + ID + "/move/")
    assert request.fields["permitted"]()
    request.reply(data={"ok": True})
    stream.record(state("d2d4 e7e5"))
    assert controller.pending is None and controller.game.moves == ("d2d4", "e7e5")
    stream.record(state("d2d4 e7e5 d4e5"))
    controller.play(chess.Move.from_uci("b8c6"))
    queued = http.last("/api/board/game/" + ID + "/move/")
    stream.reply(503)
    assert not queued.fields["permitted"]() and not controller.can_move and fair_play.active
    queued.done(Response(problem="Invio annullato", sent=False))
    assert controller.pending is None and controller.game.moves == ("d2d4", "e7e5", "d4e5")
    controller._open_events()
    http.last("/api/stream/event").open()
    http.last("/api/account/playing").reply(data={"nowPlaying": [ongoing()]})
    http.last("/api/board/game/stream/").record(game_full("d2d4 e7e5 d4e5", black=True))
    assert controller.can_move
    assert len([item for item in http.requests if "/move/" in item.path]) == 2


def test_move_rejection_remains_visible_after_early_abort(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http, "d2d4", black=True)
    controller.play(chess.Move.from_uci("e7e5"))
    http.last(f"/api/board/game/{ID}/move/").reply(403)
    stream.record(state("d2d4", "aborted"))
    assert controller.game.result == "Annullata"
    assert "HTTP 403" in controller.move_issue
    assert not controller.can_move and not fair_play.active


def test_logout_invalidates_a_queued_action_before_aborting_earlier_request(backend):
    controller, http = backend
    account(controller, http)
    open_game(controller, http)
    controller.refresh_games()
    sync = http.last("/api/account/playing")
    controller.perform("resign")
    action = http.last(f"/api/board/game/{ID}/resign")
    assert action.fields["permitted"]()
    calls = []
    sync.fields["on_cancel"] = lambda: calls.append(action.fields["permitted"]())
    controller.logout()
    assert calls == [False]
    assert not action.fields["permitted"]() and fair_play.active
    del sync.fields["on_cancel"]


def test_disconnect_relogin_and_terminal_export_restore_fair_play(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http, "e2e4 e7e5")
    stream.reply(503)
    assert fair_play.active and not controller.can_move
    controller.logout()
    assert fair_play.active and controller.safety_path.exists()
    recovered_http = MockHTTP()
    recovered = OnlineController(MockProvider(recovered_http), controller.safety_path)
    controller.close()
    assert fair_play.active and ID in recovered.active_games
    try:
        account(recovered, recovered_http)
        assert fair_play.active
        recovered_http.last("/game/export/").reply(data={"id": ID, "status": "started"})
        assert fair_play.active
        recovered.refresh_games()
        recovered_http.last("/api/account/playing").reply(data={"nowPlaying": []})
        recovered_http.last("/game/export/").reply(data={"id": ID, "status": "resign", "winner": "black"})
        assert not fair_play.active and not recovered.safety_path.exists()
    finally:
        recovered.close()


def test_http_401_403_429_do_not_remove_active_game(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http)
    controller.play(chess.Move.from_uci("e2e4"))
    http.last("/api/board/game/" + ID + "/move/").reply(403)
    assert controller.can_move and "HTTP 403" in controller.message
    http.delay = 62000
    stream.reply(429)
    assert controller._game_retry.remainingTime() > 59500
    assert fair_play.active and not controller.can_move
    http.last("/api/stream/event").reply(401)
    assert controller.profile is None and fair_play.active and ID in controller.active_games


def test_confirmed_challenges_and_draw_actions(backend):
    controller, http = backend
    account(controller, http)
    with pytest.raises(OnlineError):
        controller.send_challenge("Nero", TimeControl())
    controller.send_challenge("Nero", TimeControl(5, 0), confirmed=True)
    outgoing = http.last("/api/challenge/Nero")
    assert outgoing.fields["form"]["keepAliveStream"] == "true"
    controller.cancel_matching()
    assert outgoing.cancelled
    controller.refresh_games()
    http.last("/api/account/playing").reply(data={"nowPlaying": []})
    event = http.last("/api/stream/event")
    challenge = {"id": ID, "challenger": {"id": "nero", "name": "Nero"}, "destUser": {"id": "bianco"},
                 "variant": {"key": "standard"}, "speed": "rapid", "timeControl": {"type": "clock", "show": "15+10"}}
    event.record({"type": "challenge", "challenge": challenge})
    controller.respond_challenge(ID, False)
    http.last(f"/api/challenge/{ID}/decline").reply()
    assert not controller.challenges
    event.record({"type": "challenge", "challenge": challenge})
    with pytest.raises(OnlineError):
        controller.respond_challenge(ID, True)
    controller.respond_challenge(ID, True, confirmed=True)
    http.last(f"/api/challenge/{ID}/accept").reply()
    game_stream = http.last("/api/board/game/stream/")
    game_stream.record(game_full(bdraw=True))
    assert controller.game.draw_offers[chess.BLACK]
    controller.perform("draw/yes")
    http.last(f"/api/board/game/{ID}/draw/yes").reply()
    assert not controller.game.finished and fair_play.active
    game_stream.record(state(status="draw"))
    assert controller.game.finished and not fair_play.active


def test_late_event_finish_requires_authoritative_game_state(backend):
    controller, http = backend
    account(controller, http)
    stream = open_game(controller, http, "e2e4")
    event = http.last("/api/stream/event")
    event.record({"type": "gameFinish", "game": {**ongoing(), "status": {"name": "resign"}}})
    assert fair_play.active
    stream.record(state("e2e4 e7e5", "resign", winner="white"))
    assert controller.game.moves == ("e2e4", "e7e5")
    assert not fair_play.active and not controller.can_move


def test_completed_history_and_chess_com_serial_cache(backend):
    controller, http = backend
    account(controller, http)
    captured = []
    controller.history_ready.connect(captured.extend)
    controller.history()
    request = http.last("/api/games/user/bianco?")
    assert "ongoing=false" in request.path and request.fields["accept"] == "application/x-chess-pgn"
    request.reply(data=(PGN + PGN.replace('1-0', '*')).encode())
    assert len(captured) == 1 and captured[0].board().is_checkmate()
    assert not read_history(PGN.replace("Qxf7#", "Qh8#"))
    assert not read_history(PGN.replace("Qxf7# 1-0", "Qxf7# *"))
    public = MockHTTP()
    api = ChessComAPI(public)
    profiles = []
    api.profile("Nero", lambda *args: profiles.append(args))
    assert len(public.requests) == 1 and public.requests[0].path == "/pub/player/nero"
    public.requests[0].reply(data={"username": "Nero"}, headers={b"etag": b"v1", b"cache-control": b"max-age=0"})
    assert public.requests[1].path.endswith("/stats")
    public.requests[1].reply(data={"chess_rapid": {"last": {"rating": 1800}}},
                             headers={b"cache-control": b"max-age=1800"})
    api.profile("Nero", lambda *args: profiles.append(args))
    assert public.requests[2].fields["headers"] == {b"If-None-Match": b"v1"}
    public.requests[2].reply(304, headers={b"cache-control": b"max-age=100"})
    assert len(profiles) == 2 and profiles[0] == profiles[1] and len(public.requests) == 3
    months = []
    api.archives("Nero", lambda entries, error: months.extend(entries))
    public.last("/pub/player/nero/games/archives").reply(data={"archives": [
        "https://api.chess.com/pub/player/nero/games/2026/10",
        "https://api.chess.com/pub/player/nero/games/2026/12",
        "https://example.test/pub/player/nero/games/2026/11",
    ]})
    assert months == ["2026/12", "2026/10"]
    api.history("Nero", months[0], lambda entries, error: captured.extend(entries))
    public.last("/pub/player/nero/games/2026/12").reply(data={"games": [{"rules": "chess", "pgn": PGN}]})
    assert len(captured) == 2
    assert all("token" not in request.fields for request in public.requests)


def test_fair_play_cancels_running_jobs_and_blocks_engines_coach_and_explanations(backend, monkeypatch):
    controller, http = backend
    account(controller, http)
    opening_calls = []
    monkeypatch.setattr(chess.engine.SimpleEngine, "popen_uci", lambda *_args, **_kw: opening_calls.append(1))
    board = chess.Board()
    opening = chess.Move.from_uci("e2e4")
    cancel = SearchCancellation()
    with pytest.raises(FairPlayError):
        with fair_play.calculation(cancel.cancel):
            open_game(controller, http)
            assert cancel.event.is_set()
    with pytest.raises(EngineError, match="FAIR PLAY|annullato"):
        best_move(board, "Stockfish.exe")
    with pytest.raises(EngineError, match="FAIR PLAY"):
        probe_engine("Stockfish.exe", SearchCancellation())
    with pytest.raises(EngineError, match="FAIR PLAY"):
        CoachAnalyzer().run(board, "Stockfish.exe", AnalysisLimits(), SearchCancellation())
    with pytest.raises(FairPlayError):
        explain_move(board, opening)
    assert opening_calls == []


def _wait(condition, seconds=4):
    until = monotonic() + seconds
    while not condition() and monotonic() < until:
        QTest.qWait(20)
    assert condition()


def test_qt_http_transport_records_forms_auth_serial_requests_and_429(app):
    posted = []
    release_stream = Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == "/events":
                first, last = b'\n{"type":"first"}\r\n\n', b'{"type":"second"}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(first) + len(last)))
                self.end_headers()
                self.wfile.write(first)
                self.wfile.flush()
                if release_stream.wait(timeout=8):
                    self.wfile.write(last)
            else:
                self.send_response(429)
                self.send_header("Retry-After", "75")
                self.end_headers()

        def do_POST(self):
            fields = self.rfile.read(int(self.headers["Content-Length"]))
            posted.append((self.headers["Authorization"], fields, self.headers["User-Agent"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
    thread.start()
    client = OnlineHTTP(f"http://127.0.0.1:{server.server_port}")
    try:
        records, finished, opened = [], [], []
        client.send("/events", finished.append, record=records.append, opened=lambda: opened.append(True))
        _wait(lambda: len(records) == 1)
        client.send("/write", finished.append, token=TOKEN, form={"rated": "false"})
        _wait(lambda: len(finished) == 1)
        assert opened == [True]
        assert posted[0][0:2] == ("Bearer " + TOKEN, b"rated=false")
        assert "RoboChess AI" in posted[0][2]
        client.send("/write", finished.append, form={}, permitted=lambda: False)
        _wait(lambda: len(finished) == 2)
        assert not finished[-1].sent and not finished[-1].uncertain and len(posted) == 1
        client.send("/write", finished.append, token=TOKEN, form={})
        _wait(lambda: len(finished) == 3)
        assert finished[-1].ok and posted[-1][0:2] == ("Bearer " + TOKEN, b"")
        release_stream.set()
        _wait(lambda: len(finished) == 4)
        assert [item["type"] for item in records] == ["first", "second"]
        client.send("/limit", finished.append)
        client.send("/write", finished.append, token=TOKEN, form={})
        _wait(lambda: len(finished) == 6)
        assert client.request_delay_ms() > 74000 and len(posted) == 2
        assert all(result.status == 429 for result in finished[-2:])
    finally:
        client.close()
        release_stream.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)


def test_qt_online_tab_move_rotation_pg_review_and_local_web_fair_play(app, tmp_path, monkeypatch):
    transport = MockHTTP()
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False,
                        online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
    try:
        panel = window.online
        c = panel.controller
        assert panel.token.echoMode() == QLineEdit.EchoMode.Password
        assert window.tabs.indexOf(panel) == window.tabs.indexOf(window.play_page) + 1
        assert panel.control() == TimeControl()
        assert panel.provider.count() == 2
        assert panel.play_mode.count() == 3 and panel.play_mode.model().item(1).isEnabled()
        assert not panel.play_mode.model().item(2).isEnabled()
        account(c, transport)
        window.coach.active.setChecked(True)
        window.coach.output.setPlainText("Suggerimento locale precedente")
        c.start_search(panel.control())
        stream = open_game(c, transport, "d2d4", black=True)
        stream.record(state("d2d4", expiration={"idleMillis": 300, "millisToMove": 20000}))
        assert "Tua prima mossa" in panel.first_move_clock.text()
        assert "Clicca un tuo pezzo" in panel.position_status.text()
        assert not panel.board.white_at_bottom() and not window.reply_button.isEnabled()
        assert window.coach.output.toPlainText() == "" and not window.coach.analyse.isEnabled()
        window.tabs.setCurrentWidget(window.coach)
        app.processEvents()
        window.coach.request("analyse")
        assert window.coach.job is None
        voice = window.voice_panel
        spoken = []
        monkeypatch.setattr(voice, "say", lambda text, category: spoken.append((text, category)))
        voice.enabled.setChecked(True)
        voice.commands.setChecked(True)
        voice.dispatch("hint")
        assert window.coach.job is None and not voice._allowed("explanations")
        assert spoken[-1][0] == FAIR_PLAY_MESSAGE
        voice.dispatch("clock")
        assert "Bianco, 15 minuti" in spoken[-1][0]
        voice.enabled.setChecked(False)
        window.tabs.setCurrentWidget(panel)
        window.show()
        QTest.qWait(20)

        def click_black(square):
            x, y, size = panel.board.geometry_cells()
            column = 7 - chess.square_file(square)
            row = chess.square_rank(square)
            QTest.mouseClick(panel.board, Qt.MouseButton.LeftButton,
                             pos=QPoint(round(x + (column + .5) * size), round(y + (row + .5) * size)))

        click_black(chess.E7)
        assert "Origine e7 selezionata" in panel.position_status.text()
        click_black(chess.E5)
        transport.last("/api/board/game/" + ID + "/move/").reply(data={"ok": True})
        assert panel.board.analysis_board.piece_at(chess.E7) == chess.Piece(chess.PAWN, chess.BLACK)
        stream.record(state("d2d4 e7e5"))
        assert panel.board.analysis_board.piece_at(chess.E5) == chess.Piece(chess.PAWN, chess.BLACK)
        assert panel.first_move_clock.text() == ""
        assert not window.session.game.board.move_stack
        panel.rotate.click()
        assert panel.board.white_at_bottom()
        window.robot_web = RobotWebView(window, window.switch_robot_configuration)

        def fetch(path):
            with urlopen(window.robot_web.url + path, timeout=4) as response:
                return response.read().decode()

        def reject_write():
            with pytest.raises(HTTPError) as response:
                urlopen(Request(window.robot_web.url + "online", data=b"", method="POST"), timeout=4)
            return response.value.code

        with ThreadPoolExecutor(max_workers=1) as pool:
            online = pool.submit(fetch, "online")
            coach = pool.submit(fetch, "allenatore")
            blocked_post = pool.submit(reject_write)
            _wait(lambda: online.done() and coach.done() and blocked_post.done())
            assert TOKEN not in online.result() and "e5" in online.result()
            assert FAIR_PLAY_MESSAGE in online.result() and FAIR_PLAY_MESSAGE in coach.result()
            assert "Suggerimento locale precedente" not in coach.result()
            assert blocked_post.result() == 405
        stream.record(state("d2d4 e7e5", "resign", winner="black"))
        assert window.coach.analyse.isEnabled()
        panel.history.set_entries(read_history(PGN))
        panel.history.open_review()
        assert window.coach.review_archive.is_checkmate()
        assert not window.session.game.board.move_stack
    finally:
        window.close()


def test_native_board_click_through_streaming_http_after_c4(app, tmp_path):
    events, moves, seek = Queue(), Queue(), Queue()
    received = Queue()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def respond(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def stream(self, records):
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                # Anche le righe vuote del servizio devono far avanzare il flusso.
                self.wfile.write(b"1\r\n\n\r\n")
                self.wfile.flush()
                while True:
                    try:
                        record = records.get(timeout=2)
                    except Empty:
                        record = {}
                    if record is None:
                        self.wfile.write(b"0\r\n\r\n")
                        return
                    body = json.dumps(record).encode() + b"\n" if record else b"\n"
                    self.wfile.write(f"{len(body):X}\r\n".encode() + body + b"\r\n")
                    self.wfile.flush()
            except OSError:
                self.close_connection = True

        def do_GET(self):
            if self.path == "/api/account":
                self.respond(PROFILE)
            elif self.path.startswith("/api/account/playing?"):
                self.respond({"nowPlaying": []})
            elif self.path == "/api/stream/event":
                self.stream(events)
            elif self.path == f"/api/board/game/stream/{ID}":
                self.stream(moves)
            else:
                self.respond({}, 404)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/api/token/test":
                self.respond({body.decode(): {"userId": PROFILE["id"], "scopes": "board:play"}})
            elif self.path == "/api/board/seek":
                self.stream(seek)
            elif self.path.startswith(f"/api/board/game/{ID}/move/"):
                received.put((self.path, body, self.headers.get("Authorization")))
                self.respond({"ok": True})
            else:
                self.respond({}, 404)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
    thread.start()
    transport = OnlineHTTP(f"http://127.0.0.1:{server.server_port}")
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False,
                        online_api=LichessAPI(transport), chess_com_api=ChessComAPI(MockHTTP()))
    try:
        panel = window.online
        controller = panel.controller
        window.setStyleSheet(STYLE)
        window.tabs.setCurrentWidget(panel)
        window.showMaximized()
        panel.token.setText(TOKEN)
        panel.login_button.click()
        _wait(lambda: controller.ready)
        panel.seek.click()
        _wait(lambda: "in corso" in panel.status.text())
        events.put({"type": "gameStart", "game": {**ongoing(), "color": "black"}})
        moves.put(game_full(black=True))
        _wait(lambda: controller.game is not None)
        assert not controller.can_move and not panel.move_entry.isEnabled()
        # Partita a cadenza rapida: animazioni con la durata scelta; Blitz e Bullet le accorciano (0.4.9.dev2).
        assert panel.board.animator.cap_ms is None
        controller.game.speed = "blitz"
        panel._shown_game = None
        panel._refresh_game()
        assert panel.board.animator.cap_ms == 120
        controller.game.speed = "rapid"
        panel._shown_game = None
        panel._refresh_game()
        assert panel.board.animator.cap_ms is None
        QTest.qWait(20)

        def board_position(square):
            x, y, size = panel.board.geometry_cells()
            col = 7 - chess.square_file(square)
            row = chess.square_rank(square)
            local = QPoint(round(x + (col + .5) * size), round(y + (row + .5) * size))
            return panel.board.mapTo(window, local)

        def click(square):
            # L'evento arriva al QWindow come un clic sul desktop, senza
            # indirizzarlo direttamente al widget della scacchiera.
            QTest.mouseClick(window.windowHandle(), Qt.MouseButton.LeftButton, pos=board_position(square))

        click(chess.E7)
        assert panel.board.selected is None and received.empty()
        assert "Clic sulla scacchiera. Turno dell’avversario." in panel.move_report()
        moves.put(state("c2c4", expiration={"idleMillis": 50, "millisToMove": 20000}))
        _wait(lambda: controller.can_move)
        window.toggle_focus_mode()
        QTest.qWait(20)
        assert window.focus_mode and panel.moves.isHidden()
        assert panel.top_player.isVisible() and panel.bottom_player.isVisible()
        assert "FAIR PLAY" in window.mode_label.text()
        assert "Tocca a te" in panel.match_title.text()
        assert panel.first_move_clock.isVisible()
        click(chess.E7)
        assert panel.board.selected == chess.E7
        click(chess.E5)
        _wait(lambda: not received.empty())
        assert received.get_nowait() == (f"/api/board/game/{ID}/move/e7e5", b"", "Bearer " + TOKEN)
        assert controller.game.moves == ("c2c4",)
        moves.put(state("c2c4 e7e5"))
        _wait(lambda: controller.game.moves == ("c2c4", "e7e5"))
        assert received.empty() and fair_play.active
        assert "Mossa confermata nello stream." in panel.move_report()
        window.toggle_focus_mode()
        assert panel.moves.isVisible() and fair_play.active

        moves.put(state("c2c4 e7e5 g1f3"))
        _wait(lambda: controller.can_move)
        QTest.mousePress(window.windowHandle(), Qt.MouseButton.LeftButton, pos=board_position(chess.B8))
        QTest.mouseRelease(window.windowHandle(), Qt.MouseButton.LeftButton, pos=board_position(chess.C6))
        _wait(lambda: not received.empty())
        assert received.get_nowait()[0].endswith("/b8c6")
        moves.put(state("c2c4 e7e5 g1f3 b8c6 f3g1"))
        _wait(lambda: controller.can_move)
        panel.move_entry.setText("d7d6")
        QTest.keyClick(panel.move_entry, Qt.Key.Key_Return)
        _wait(lambda: not received.empty())
        assert received.get_nowait()[0].endswith("/d7d6")
        moves.put(state("c2c4 e7e5 g1f3 b8c6 f3g1 d7d6", "resign", winner="black"))
        _wait(lambda: controller.game.finished)
        assert received.empty() and not fair_play.active
        trace = panel.move_report()
        assert "Trascinamento ricevuto." in trace and "Mossa legale ricevuta da tastiera." in trace
        assert "Partita conclusa (resign)." in trace
        assert not any(value in trace for value in (TOKEN, ID, "e7e5", PROFILE["id"]))
    finally:
        for records in (events, moves, seek):
            records.put(None)
        window.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)


def test_online_view_keeps_match_controls_and_result_in_context(app, tmp_path):
    transport = MockHTTP()
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False,
                        online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
    try:
        panel = window.online
        c = panel.controller
        window.tabs.setCurrentWidget(panel)
        window.show()
        app.processEvents()
        assert panel.stage.currentWidget() is panel.lobby_page
        account(c, transport)
        stream = open_game(c, transport, "c2c4 e7e5 b1c3", black=True)
        assert panel.stage.currentWidget() is panel.match_page
        assert panel.match_title.text() == "Tocca a te"
        assert panel.match_state.property("state") == "turn"
        assert panel.bottom_player.role.text() == "Tu · Nero"
        assert panel.top_player.role.text() == "Avversario · Bianco"
        assert panel.bottom_player.property("active") is True
        assert panel.moves.rowCount() == 2
        assert panel.moves.item(0, 1).text() == "c4"
        assert panel.moves.item(0, 2).text() == "e5"
        assert panel.moves.item(1, 1).text() == "Cc3"
        assert panel.keyboard.isVisible() and not panel.new_game.isVisible()
        assert not panel.lobby.isVisible() and panel.resign.isVisible()
        panel.rotate.click()
        assert panel.top_player.role.text() == "Tu · Nero"

        stream.record(state("c2c4 e7e5 b1c3", wdraw=True))
        assert panel.draw_answer.isVisible() and not panel.draw.isVisible()
        stream.record(state("c2c4 e7e5 b1c3", "resign", winner="white"))
        assert panel.match_title.text() == "Hai perso"
        assert panel.position_status.text() == "1–0 · Abbandono"
        assert panel.moves.rowCount() == 2 and panel.new_game.isVisible()
        assert not panel.keyboard.isVisible() and not panel.resign.isVisible()
        assert panel.copy_input_report.isEnabled() and not fair_play.active
        count = len(transport.requests)
        panel.new_game.click()
        assert panel.stage.currentWidget() is panel.lobby_page
        assert panel.lobby.tabText(panel.lobby.currentIndex()) == "Abbinamento"
        assert panel.view_switch.text() == "Vedi ultimo risultato"
        panel.view_switch.click()
        assert panel.stage.currentWidget() is panel.match_page
        assert panel.match_title.text() == "Hai perso"
        assert len(transport.requests) == count
    finally:
        window.close()
