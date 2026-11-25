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
