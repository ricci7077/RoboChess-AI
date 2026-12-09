from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
import os
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import chess
import chess.engine as uci
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.coach import Analysis, Candidate, CoachAnalyzer
from robochess.coach_qt import FREE, REVIEW, TITLE, TRAINING, VERIFY_PHYSICAL
from robochess.engine import EngineError
from robochess.game import Game
from robochess.gui import MainWindow
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.robotics.web import RobotWebView
from robochess.session import Session
from robochess.vision import FrameAssessment, colors


@pytest.fixture
def desktop():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(Session(digital=True), verify_engine=False)
    window.show()
    window.open_coach()
    app.processEvents()
    yield app, window
    window.close()
    app.processEvents()


def _wait(app, condition):
    deadline = monotonic() + 5
    while not condition() and monotonic() < deadline:
        app.processEvents()
        sleep(.01)
    assert condition()


def _result(board):
    if board.turn:
        moves = (chess.Move.from_uci("e2e4"), chess.Move.from_uci("d2d4"))
    else:
        moves = (chess.Move.from_uci("e7e5"),)
    return Analysis(board.turn, tuple(Candidate((move,), uci.Cp(42 - i * 18), 13,
                                                uci.Wdl(100, 850, 50))
                                      for i, move in enumerate(moves)))


def test_levels_visibility_and_free_analysis_do_not_change_game(desktop, monkeypatch):
    app, window = desktop
    coach = window.coach
    calls = []

    def run(board, executable, limits, cancellation, *, review):
        calls.append(board.fen())
        return _result(board)

    monkeypatch.setattr(coach.analyzer, "run", run)
    assert coach.windowTitle() == TITLE
    assert not coach.active.isChecked() and not coach.hint.isEnabled()
    coach.request("hint")
    assert not calls
    coach.active.setChecked(True)
    coach.overlay.setChecked(True)
    assert coach.hint.isEnabled()
    assert not calls  # L’attivazione in Partita normale non avvia il motore.
    for level in range(3):
        coach.level.setCurrentIndex(level)
        coach.hint.click()
        _wait(app, lambda: coach.job is None)
        output = coach.output.toPlainText()
        if level == 0:
            assert "centro" in output and "e2" not in output and "e4" not in output
            assert not window.board.coach_marks
        elif level == 1:
            assert "pedone in e2" in output and "e4" not in output
            assert window.board.coach_marks == (chess.E2,) and window.board.coach_arrow is None
        else:
            assert "e2 → e4" in output and "Prospettiva del Bianco" in output and "+42 cp" in output
            assert "stima WDL 10%" in output
            assert window.board.coach_marks == (chess.E2, chess.E4)
            assert window.board.coach_arrow == chess.Move.from_uci("e2e4")
            window.board.grab()  # Esercita anche il disegno della freccia.
    coach.mode.setCurrentIndex(FREE)
    assert window.board.coach_arrow is None
    coach.fen.setText("fen errata")
    coach.analyse.click()
    assert "FEN valida" in coach.status.text()
    coach.fen.setText(chess.STARTING_FEN)
    coach.analyse.click()
    _wait(app, lambda: coach.job is None)
    assert "divario dalla prima: 18 cp" in coach.output.toPlainText()
    assert coach.preview.coach_arrow == chess.Move.from_uci("e2e4")
    assert window.session.game.board.fen() == chess.STARTING_FEN
    coach.active.setChecked(False)
    assert coach.output.toPlainText() == "" and not coach.preview.coach_marks


def test_qt_can_cancel_and_drops_results_from_previous_position(desktop, monkeypatch):
    app, window = desktop
    coach = window.coach
    entered, released = Event(), Event()
    cancellations = []

    def running(board, executable, limits, cancellation, *, review):
        cancellations.append(cancellation)
        entered.set()
        if cancellation.event.wait(3):
            released.set()
            raise EngineError("Analisi annullata.")
        return _result(board)

    monkeypatch.setattr(coach.analyzer, "run", running)
    coach.active.setChecked(True)
    coach.analyse.click()
    assert entered.wait(1)
    coach.cancel_button.click()
    assert released.wait(1) and "annullata" in coach.status.text()
    entered.clear()
    coach.analyse.click()
    assert entered.wait(1)
    window.session.human_move(chess.Move.from_uci("e2e4"))
    _wait(app, lambda: coach.job is None)
    assert cancellations[-1].event.is_set()
    assert coach.output.toPlainText() == "" and not window.board.coach_marks


def test_archived_review_and_training_display_confirmed_moves(desktop, monkeypatch, tmp_path):
    app, window = desktop
    coach = window.coach
    board = window.session.game.board
    request_positions = []

    def run(snapshot, executable, limits, cancellation, *, review):
        assert review
        request_positions.append(tuple(snapshot.move_stack))
        post = _result(snapshot)
        previous = snapshot.copy()
        previous.pop()
        return CoachAnalyzer._review(previous, snapshot.peek(), _result(previous), post)

    archive = tmp_path / "partita.json"
    monkeypatch.setattr(coach.analyzer, "run", run)
    coach.active.setChecked(True)
    coach.mode.setCurrentIndex(TRAINING)
    coach.auto.setChecked(True)
    coach.poll()
    move = board.parse_san("e4")
    window.future = Future()
    window.session.human_move(move)
    coach.poll()
    assert coach.job is None
    window.session.start_robot(board.parse_san("e5"))
    window.future = None
    _wait(app, lambda: "Migliore mossa" in coach.output.toPlainText())
    assert "Continuazioni" not in coach.output.toPlainText()
    assert request_positions == [(move,)]
    coach.mode.setCurrentIndex(REVIEW)
    assert "Migliore mossa" in coach.history.item(0).text()
    window.session.game.save(archive)
    window.replace(Session(Game.load(archive), digital=True))
    coach.mode.setCurrentIndex(REVIEW)
    assert coach.history.count() == 2 and coach.history.item(0).text() == "1.e4"
    coach.history.setCurrentRow(0)
    coach.analyse.click()
    _wait(app, lambda: coach.job is None)
    assert "Migliore mossa" in coach.history.item(0).text()
    assert "Continuazioni dalla posizione precedente" in coach.output.toPlainText()
    assert coach.preview.analysis_board.fen() == chess.STARTING_FEN
    assert [played.uci() for played in window.session.game.board.move_stack] == ["e2e4", "e7e5"]


def test_live_physical_requires_stable_matching_confirmed_position(desktop, monkeypatch):
    app, window = desktop
    coach = window.coach
    coach.active.setChecked(True)
    physical = PhysicalGame(window.session.game, chess.WHITE, window.session.sim.profile, mirror=True)
    physical.phase = PhysicalPhase.HUMAN
    physical.confirmed_image = object()
    window.physical = physical
    window.optics.orientation_confirmed = True
    reading = SimpleNamespace(assessment=FrameAssessment(colors(physical.board.piece_map()), (), 0),
                              types={chess.E1: chess.KING})
    window.coach_observation = (physical, reading)
    assert not window.coach_position_confirmed()  # Nessun flusso video.
    coach.analyse.click()
    assert coach.status.text() == VERIFY_PHYSICAL and coach.job is None
    monkeypatch.setattr(window, "fresh_physical_reading", lambda: True)
    assert window.coach_position_confirmed()
    baseline = reading.assessment
    reading.assessment = replace(baseline, uncertain=(chess.B5,))
    assert not window.coach_position_confirmed()
    reading.assessment = replace(baseline, pieces={})
    assert not window.coach_position_confirmed()
    reading.assessment = baseline
    reading.types[chess.E1] = chess.QUEEN
    assert not window.coach_position_confirmed()
    reading.types[chess.E1] = chess.KING
    physical.requested = chess.Move.from_uci("e7e5")
    assert not window.coach_position_confirmed()
    physical.requested = None
    monkeypatch.setattr(coach.analyzer, "run", lambda board, *args, **kwargs: _result(board))
    coach.analyse.click()
    _wait(app, lambda: coach.job is None)
    assert "+42 cp" in coach.output.toPlainText()
    reading.assessment = replace(baseline, occluded=(chess.B5,))
    _wait(app, lambda: coach.status.text() == VERIFY_PHYSICAL)
    assert coach.output.toPlainText() == ""


def test_web_coach_is_read_only_and_shares_visible_qt_result(desktop, monkeypatch):
    app, window = desktop
    window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    coach = window.coach
    coach.active.setChecked(True)
    monkeypatch.setattr(coach.analyzer, "run", lambda board, *args, **kwargs: _result(board))
    coach.analyse.click()
    _wait(app, lambda: coach.job is None)
    url = window.robot_web.url + "allenatore"

    def fetch(request):
        try:
            with urlopen(request, timeout=4) as response:
                return response.status, response.read().decode()
        except HTTPError as exc:
            return exc.code, exc.read().decode()

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fetch, window.robot_web.url)
        _wait(app, future.done)
        code, page = future.result()
        assert code == 200 and 'href="/allenatore"' in page and "Configurazione robotica" in page
        future = pool.submit(fetch, url)
        _wait(app, future.done)
        code, page = future.result()
        assert code == 200 and TITLE in page and "+42 cp" in page
        future = pool.submit(fetch, Request(url, b"action=analyse"))
        _wait(app, future.done)
        assert future.result()[0] == 405
        future = pool.submit(fetch, Request(url, b""))
        _wait(app, future.done)
        assert future.result()[0] == 405
        coach.active.setChecked(False)
        future = pool.submit(fetch, url)
        _wait(app, future.done)
        code, page = future.result()
        assert code == 200 and "Allenatore disattivato" in page and "+42 cp" not in page
