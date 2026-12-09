import json
import os
import time

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from robochess.gui import MainWindow
from robochess.engine import locate_engine


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    win.show()
    app.processEvents()
    yield win
    win.close()


def test_square_clicks_manual_stop_and_recover(window):
    window.automatic.setChecked(False)
    window.board.clicked.emit(chess.E2)
    window.board.clicked.emit(chess.E4)
    assert window.session.game.board.peek().uci() == "e2e4"
    assert window.log.item(0, 1).text() == "e4"
    window.emergency_stop()
    assert window.turn.text() == "Arresto attivo"
    window.action(window.recover)
    assert window.reply_button.isEnabled()
    assert len(window.session.game.board.move_stack) == 1


def test_real_gui_engine_response(window):
    if not locate_engine():
        pytest.skip("Richiede Stockfish locale.")
    window.uci.setText("e4")
    window.uci.returnPressed.emit()
    deadline = time.monotonic() + 20
    while len(window.session.game.board.move_stack) < 2 and time.monotonic() < deadline:
        window.on_tick()
        QApplication.processEvents()
        time.sleep(.01)
    assert len(window.session.game.board.move_stack) == 2, window.statusBar().currentMessage()
    assert window.session.sim.scene == window.session.game.board.piece_map()
    assert window.log.item(0, 2).text()


def test_queued_result_cannot_move_after_stop(window):
    window.automatic.setChecked(False)
    window.uci.setText("d4")
    window.submit_text()
    from concurrent.futures import Future
    completed = Future()
    completed.set_result(chess.Move.from_uci("d7d5"))
    window.future = completed
    window.emergency_stop()
    window.on_tick()
    assert not window.session.sim.active
    assert len(window.session.game.board.move_stack) == 1


def test_desktop_archive_profile_and_calibration(window, tmp_path, monkeypatch):
    window.automatic.setChecked(False)
    window.uci.setText("d4")
    window.submit_text()
    archive = tmp_path / "esempio.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(archive), ""))
    window.save_game()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window.new_game()
    assert not window.session.game.board.move_stack
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(archive), ""))
    window.open_game()
    assert window.session.game.board.peek().uci() == "d2d4"
    profile = tmp_path / "profilo.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(profile), ""))
    window.export_profile()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(profile), ""))
    window.import_profile()
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    window.calibrate()
    assert window.session.sim.profile.square_mm == pytest.approx(36)
    assert window.session.sim.scene == window.session.game.board.piece_map()

def test_robot_interruption_can_be_saved_and_retried_with_confirmation(window, tmp_path, monkeypatch):
    window.automatic.setChecked(False)
    session = window.session
    session.human_color = None
    move = chess.Move.from_uci("e2e4")
    session.start_robot(move)
    while session.sim.held is None:
        session.tick(2)
    window.emergency_stop()
    held = session.sim.held

    archive = tmp_path / "presa-interrotta.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(archive), ""))
    window.save_game()
    saved = json.loads(archive.read_text(encoding="utf-8"))
    saved_failure = saved["settings"]["robotics_interruption"]["failures"][0]
    assert saved_failure["move"] == move.uci()
    assert saved_failure["before"]["inventory"] != saved_failure["partial"]["inventory"]

    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    window.retry_robot_move()
    assert session.sim.held == held and session.fault and window.preflight is None
    assert not session.game.board.move_stack

    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window.retry_robot_move()
    assert window.preflight is not None
    window.preflight[2].result(timeout=20)
    window.on_tick()
    while session.active:
        session.tick(2)
    assert not session.fault
    assert session.game.board.peek() == move
    assert len(session.sim.stock.records) == 32
