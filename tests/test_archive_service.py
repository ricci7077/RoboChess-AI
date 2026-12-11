"""Servizio dell'archivio in background, salvataggio automatico e importazioni online simulate (nessuna rete)."""
from __future__ import annotations

from dataclasses import dataclass
import json
from threading import current_thread, main_thread
from time import monotonic

import chess
import pytest
from PySide6.QtWidgets import QApplication

from robochess.archive_recorder import LocalRecorder, local_snapshot, record_from_online, save_local
from robochess.archive_service import ArchiveClient, ArchiveService
from robochess.archive_store import ArchiveFilter, ArchiveStore
from robochess.archive_sync import ChessComImportJob, FileImportJob, LichessImportJob, LichessRequest
from robochess.fair_play import fair_play
from robochess.game import Game
from robochess.online import OnlineGame
from robochess.online_http import Response
from robochess.online_providers import ChessComAPI, LichessAPI

pytestmark = pytest.mark.core


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def wait_until(app, condition, timeout=8.0):
    deadline = monotonic() + timeout
    while not condition():
        app.processEvents()
        if monotonic() > deadline:
            raise AssertionError("Condizione non raggiunta entro il limite.")


@pytest.fixture
def service(tmp_path):
    service = ArchiveService(tmp_path / "archivio.sqlite3", tmp_path / "backups")
    yield service
    service.close()


@dataclass
class FakeRequest:
    path: str
    done: object
    fields: dict
    cancelled: bool = False

    def cancel(self):
        self.cancelled = True


class FakeHTTP:
    def __init__(self):
        self.requests = []

    def send(self, path, done, **fields):
        request = FakeRequest(path, done, fields)
        self.requests.append(request)
        return request

    def reply(self, index, status=200, data=None, headers=None, problem=""):
        request = self.requests[index]
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        request.done(Response(status, body, headers or {}, problem))


def lichess_game(index, *, created=None, status="mate", moves="f3 e5 g4 Qh4#", winner="black"):
    return {"id": f"Sint{index:04d}", "rated": True, "variant": "standard", "speed": "blitz", "perf": "blitz",
            "createdAt": created or 1735689600000 + index * 60000, "lastMoveAt": 1735689700000 + index * 60000,
            "status": status, "winner": winner, "moves": moves,
            "players": {"white": {"user": {"name": "sint_me", "id": "sint_me"}, "rating": 1500 + index},
                        "black": {"user": {"name": "sint_rivale", "id": "sint_rivale"}, "rating": 1510}},
            "clock": {"initial": 180, "increment": 2, "totalTime": 260}}


def test_service_runs_in_its_own_thread_and_survives_errors(app, service):
    names = []

    def where(store):
        names.append(current_thread().name)
        return store.count()

    assert service.submit(where).result(5) == 0
    assert names[0].startswith("robochess-archive") and current_thread() is main_thread()
    failing = service.submit(lambda store: store.game(999))
    with pytest.raises(Exception, match="non trovata"):
        failing.result(5)
    assert service.start().result(5)["recovered"] == 0


def test_guarded_reads_are_blocked_during_fair_play(app, service):
    client = ArchiveClient(service)
    owner = object()
    errors, results = [], []
    fair_play.set(owner, True)
    try:
        client.call(lambda store: store.count(), done=results.append, failed=errors.append, guarded=True)
        wait_until(app, lambda: errors)
        assert "FAIR PLAY" in errors[0] and not results
        # Passive writes (saving the game) remain allowed.
        written = []
        client.call(lambda store: store.create_profile("Sintetico"), done=written.append)
        wait_until(app, lambda: written)
    finally:
        fair_play.set(owner, False)
    client.call(lambda store: store.count(), done=results.append, guarded=True)
    wait_until(app, lambda: results)


def test_result_is_discarded_if_fair_play_starts_meanwhile(app, service):
    client = ArchiveClient(service)
    owner = object()
    errors, results = [], []
    blocker = service.submit(lambda store: __import__("time").sleep(.2))
    client.call(lambda store: store.count(), done=results.append, failed=errors.append, guarded=True)
    fair_play.set(owner, True)
    try:
        blocker.result(5)
        wait_until(app, lambda: errors or results)
    finally:
        fair_play.set(owner, False)
    assert errors and not results


def test_local_recorder_throttles_in_progress_saves():
    clock = [0.0]
    saved = []
    recorder = LocalRecorder(saved.append, clock=lambda: clock[0])
    game = Game(settings={"human": chess.WHITE})
    factory = lambda completion=None: (len(game.board.move_stack), completion)  # noqa: E731
    assert not recorder.observe(game, factory)
    game.commit(chess.Move.from_uci("f2f3"))
    assert recorder.observe(game, factory) and saved == [(1, None)]
    game.commit(chess.Move.from_uci("e7e5"))
    clock[0] = 1.0
    assert not recorder.observe(game, factory) and recorder.pending
    clock[0] = 6.0
    assert recorder.flush() and saved[-1] == (2, None)
    game.commit(chess.Move.from_uci("g2g4"))
    game.commit(chess.Move.from_uci("d8h4"))
    clock[0] = 6.5
    assert recorder.observe(game, factory) and saved[-1] == (4, None)
    assert not recorder.observe(game, factory)
    count = len(saved)
    assert not recorder.close_game(game, factory) and len(saved) == count
    open_game = Game(settings={"human": chess.WHITE})
    open_game.commit(chess.Move.from_uci("e2e4"))
    open_factory = lambda completion=None: (len(open_game.board.move_stack), completion)  # noqa: E731
    assert recorder.close_game(open_game, open_factory) and saved[-1] == (1, "interrupted")


def snapshot_for(game, completion=None, *, session="sessione", profile=None):
    return local_snapshot(game, human=chess.WHITE, mode="digital", engine_skill=8, profile_id=profile,
                          profile_name="Sintetico Utente", session=session, completion=completion)


def test_local_autosave_lifecycle_without_duplicates(tmp_path):
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    profile = store.create_profile("Sintetico Utente")
    game = Game(settings={"human": chess.WHITE, "clock": 600})
    game.commit(chess.Move.from_uci("e2e4"))
    first = save_local(store, snapshot_for(game, profile=profile))
    assert first["status"] == "inserted" and game.settings["archive_id"] == first["uid"]
    stored = store.game(first["game_id"])
    assert stored["completion"] == "in_progress" and stored["engine_skill"] == 8 and stored["time_category"] == "rapid"
    for uci in ("e7e5", "d1h5", "b8c6", "f1c4", "g8f6", "h5f7"):
        game.commit(chess.Move.from_uci(uci))
    final = save_local(store, snapshot_for(game, profile=profile))
    assert final["game_id"] == first["game_id"] and store.count() == 1
    stored = store.game(first["game_id"])
    assert (stored["completion"], stored["result"], stored["user_outcome"]) == ("completed", "1-0", "win")
    assert stored["termination"].startswith("Scacco matto") and stored["profile_id"] == profile
    assert save_local(store, snapshot_for(game, "interrupted"))["status"] == "unchanged"
    # Same saved file reopened and played differently: a new game, the old one is kept.
    other = Game(settings=dict(game.settings))
    other.commit(chess.Move.from_uci("d2d4"))
    forked = save_local(store, snapshot_for(other))
    assert forked["uid"] != first["uid"] and store.count() == 2
    store.close()


def test_unfinished_games_are_interrupted_or_recoverable(tmp_path):
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    game = Game(settings={"human": chess.BLACK})
    game.commit(chess.Move.from_uci("e2e4"))
    saved = save_local(store, snapshot_for(game, session="vecchia"))
    assert store.mark_stale_in_progress("nuova") == 1
    assert store.game(saved["game_id"])["completion"] == "interrupted"
    replaced = Game(settings={"human": chess.WHITE})
    replaced.commit(chess.Move.from_uci("d2d4"))
    closed = save_local(store, snapshot_for(replaced, "interrupted"))
    row = store.game(closed["game_id"])
    assert row["completion"] == "interrupted" and row["user_outcome"] is None and row["result"] == "*"
    assert store.count(ArchiveFilter(completions=("completed",))) == 0
    store.close()


def online_game(status="started", winner=None):
    record = {"id": "OnLine01", "variant": {"key": "standard"}, "speed": "rapid", "rated": False,
              "clock": {"initial": 900000, "increment": 10000}, "createdAt": 1735689600000,
              "white": {"id": "sint_me", "name": "sint_me", "rating": 1500},
              "black": {"id": "sint_avv", "name": "sint_avv", "rating": 1490},
              "initialFen": "startpos",
              "state": {"moves": "e2e4 e7e5", "status": status, "winner": winner, "wtime": 1, "btime": 1}}
    return OnlineGame(record, "sint_me")


def test_online_games_are_archived_only_after_server_confirmation(tmp_path):
    assert record_from_online(online_game(), account="sint_me", mode="online", profile_id=None) is None
    finished = online_game("resign", "white")
    record = record_from_online(finished, account="sint_me", mode="online_physical", profile_id=None)
    assert (record.result, record.user_color, record.rated, record.time_initial_s) == ("1-0", "white", False, 900)
    assert record.time_category == "rapid" and record.mode == "online_physical"
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    profile = store.create_profile("Sintetico")
    store.link_account(profile, "lichess", "sint_me")
    saved = store.save(record)
    row = store.game(saved.game_id)
    assert (row["profile_id"], row["user_outcome"]) == (profile, "win")
    aborted = record_from_online(online_game("aborted"), account="sint_me", mode="online", profile_id=None)
    assert (aborted.completion, aborted.result) == ("aborted", "*")
    store.close()


def test_lichess_import_batches_cursor_cancel_and_resume(app, service):
    client = ArchiveClient(service)
    http = FakeHTTP()
    api = LichessAPI(http)
    job = LichessImportJob(client, api, LichessRequest("sint_me", "all"))
    states = []
    job.finished.connect(lambda status, counts: states.append((status, counts)))
    job.start()
    wait_until(app, lambda: http.requests)
    request = http.requests[0]
    assert request.path.startswith("/api/games/user/sint_me?") and "sort=dateAsc" in request.path
    assert "token" not in request.fields and "evals=true" in request.path and "since=" not in request.path
    for index in range(130):
        request.fields["record"](lichess_game(index))
    request.fields["record"](lichess_game(500, status="started"))
    request.fields["record"]({"id": "bad", "variant": "standard"})
    http.reply(0, 200, b"")
    wait_until(app, lambda: states)
    status, counts = states[0]
    assert status == "completed" and counts.imported == 130 and counts.skipped == 1 and counts.invalid == 1
    cursor = service.submit(lambda store: store.sync_state("lichess", "sint_me")).result(5)["cursor"]
    assert cursor == str(lichess_game(500)["createdAt"])
    # Update: only games after the cursor, duplicates are not repeated.
    update = LichessImportJob(client, api, LichessRequest("sint_me", "update"))
    update.finished.connect(lambda status, counts: states.append((status, counts)))
    update.start()
    wait_until(app, lambda: len(http.requests) == 2)
    assert f"since={int(cursor) + 1}" in http.requests[1].path
    http.requests[1].fields["record"](lichess_game(3))
    http.reply(1, 200, b"")
    wait_until(app, lambda: len(states) == 2)
    assert states[1][1].duplicates == 1 and states[1][1].imported == 0
    # Cancel: the stream is closed, saved batches stay.
    cancelled = LichessImportJob(client, api, LichessRequest("sint_me", "latest", latest=20))
    cancelled.finished.connect(lambda status, counts: states.append((status, counts)))
    cancelled.start()
    wait_until(app, lambda: len(http.requests) == 3)
    assert "max=20" in http.requests[2].path and "sort=dateDesc" in http.requests[2].path
    cancelled.cancel()
    wait_until(app, lambda: len(states) == 3)
    assert states[2][0] == "cancelled" and http.requests[2].cancelled
    assert service.submit(lambda store: store.count()).result(5) == 130


def test_lichess_http_errors_and_timeouts_keep_saved_games(app, service):
    client = ArchiveClient(service)
    http = FakeHTTP()
    states = []
    for status, problem, expected in ((429, "", "Limite di richieste"), (0, "Connessione scaduta.", "scaduta"),
                                      (404, "", "non trovato")):
        job = LichessImportJob(client, LichessAPI(http), LichessRequest("sint_me", "update"))
        job.finished.connect(lambda state, counts: states.append(state))
        messages = []
        job.progress.connect(messages.append)
        job.start()
        wait_until(app, lambda: len(http.requests) == len(states) + 1)
        http.requests[-1].fields["record"](lichess_game(len(states)))
        http.reply(len(http.requests) - 1, status, b"", problem=problem)
        wait_until(app, lambda: len(states) == len(http.requests))
        assert states[-1] == "failed" and any(expected in message for message in messages)
    assert service.submit(lambda store: store.count()).result(5) == 3
    imports = service.submit(lambda store: store.imports()).result(5)
    assert [entry["status"] for entry in imports[:3]] == ["failed"] * 3


def chess_com_month(month, games):
    return {"games": [{"url": f"https://www.chess.com/game/live/{month.replace('/', '')}{index}",
                       "end_time": 1735689600 + index, "rated": True, "time_class": "blitz", "rules": "chess",
                       "white": {"username": "SintCom", "rating": 1200 + index, "result": "win"},
                       "black": {"username": "Rivale", "rating": 1100, "result": "checkmated"},
                       "pgn": ('[Event "Live Chess"]\n[White "SintCom"]\n[Black "Rivale"]\n[Result "1-0"]\n'
                               f'[Link "https://www.chess.com/game/live/{month.replace("/", "")}{index}"]\n\n'
                               '1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n')}
                      for index in range(games)] + [{"rules": "chess960", "pgn": "x"}]}


def test_chess_com_import_is_serial_and_incremental(app, service):
    client = ArchiveClient(service)
    http = FakeHTTP()
    api = ChessComAPI(http)
    job = ChessComImportJob(client, api, "SintCom", first="2025/01")
    states = []
    job.finished.connect(lambda status, counts: states.append((status, counts)))
    job.start()
    wait_until(app, lambda: http.requests)
    assert http.requests[0].path == "/pub/player/sintcom/games/archives"
    base = "https://api.chess.com/pub/player/sintcom/games/"
    http.reply(0, 200, {"archives": [base + "2024/12", base + "2025/01", base + "2025/02"]})
    wait_until(app, lambda: len(http.requests) == 2)
    assert http.requests[1].path.endswith("/games/2025/01") and len(http.requests) == 2
    http.reply(1, 200, chess_com_month("2025/01", 3))
    wait_until(app, lambda: len(http.requests) == 3)
    assert http.requests[2].path.endswith("/games/2025/02")
    http.reply(2, 200, chess_com_month("2025/02", 2))
    wait_until(app, lambda: states)
    status, counts = states[0]
    assert status == "completed" and counts.imported == 5 and counts.skipped == 2
    assert service.submit(lambda store: store.sync_state("chesscom", "sintcom")).result(5)["cursor"] == "2025/02"
    update = ChessComImportJob(ArchiveClient(service), ChessComAPI(http), "SintCom", update=True)
    update.finished.connect(lambda status, counts: states.append((status, counts)))
    update.start()
    wait_until(app, lambda: len(http.requests) == 4)
    http.reply(3, 200, {"archives": [base + "2025/01", base + "2025/02"]})
    wait_until(app, lambda: len(http.requests) == 5)
    assert http.requests[4].path.endswith("/games/2025/02")
    http.reply(4, 500, b"")
    wait_until(app, lambda: len(states) == 2)
    assert states[1][0] == "failed"
    assert service.submit(lambda store: store.count()).result(5) == 5


def test_file_import_job_reports_summary(app, service, tmp_path):
    path = tmp_path / "prova.pgn"
    path.write_text('[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n1. e4 e5 1-0\n\n'
                    '[White "C"]\n[Black "D"]\n[Result "0-1"]\n\n1. e4 e4 0-1\n', encoding="utf-8")
    original = path.read_bytes()
    states = []
    job = FileImportJob(ArchiveClient(service), [path], None)
    job.finished.connect(lambda status, counts: states.append((status, counts)))
    job.start()
    wait_until(app, lambda: states)
    status, counts = states[0]
    assert status == "completed" and counts.imported == 1 and counts.invalid == 1
    assert path.read_bytes() == original
