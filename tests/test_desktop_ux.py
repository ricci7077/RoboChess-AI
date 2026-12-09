import json
import os

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog

from robochess.game import Game
from robochess.gui import MainWindow
from robochess.robotics.hybrid import CONFIGURATIONS
from robochess.session import Session
from robochess.views import BOARD_THEMES


@pytest.fixture
def desktop(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    window.automatic.setChecked(False)
    window.resize(1280, 720)
    window.show()
    app.processEvents()
    yield window
    window.close()


def square_position(board, square):
    x, y, size = board.geometry_cells()
    col, rank = chess.square_file(square), chess.square_rank(square)
    col, row = (col, 7 - rank) if board.white_at_bottom() else (7 - col, rank)
    return QPoint(round(x + (col + .5) * size), round(y + (row + .5) * size))


def test_sidebar_follows_pages_and_does_not_change_position(desktop):
    window = desktop
    assert window.tabs.currentWidget() is window.dashboard
    position = window.session.game.board.fen()
    for navigation, _, _, page in window.sidebar.entries:
        if page is not None:
            window.sidebar.scroll.ensureWidgetVisible(navigation)
            QTest.mouseClick(navigation, Qt.MouseButton.LeftButton)
            assert window.tabs.currentWidget() is page
            assert navigation.isChecked()
    QTest.mouseClick(window.menu_button, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert all(not button.text() and button.accessibleName() and not button.icon().isNull()
               for button, _, _, _ in window.sidebar.entries)
    for navigation, _, _, _ in window.sidebar.entries:
        viewport = window.sidebar.scroll.viewport()
        center = navigation.mapTo(viewport, navigation.rect().center())
        assert 0 < center.x() < viewport.width()
    assert window.session.game.board.fen() == position
    assert [window.simulator_configuration.itemData(i) for i in range(window.simulator_configuration.count())] == [
        key for key, _ in CONFIGURATIONS
    ]
    window.tabs.setCurrentWidget(window.robot_page)
    for key, _ in (*CONFIGURATIONS[1:], CONFIGURATIONS[0]):
        window.simulator_configuration.setCurrentIndex(window.simulator_configuration.findData(key))
        assert window.large_bench.session.sim.profile.configuration == key
        assert window.robot_configuration.currentData() == key


def test_local_input_rotation_clock_and_concentration(desktop, monkeypatch):
    window = desktop
    window.replace(Session(Game(settings={"clock": 300}), digital=True))
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    board = window.board
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.E2))
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.E4))
    assert window.session.game.board.peek().uci() == "e2e4"
    assert window.local_players[0].clock.text() == "05:00"
    assert window.local_players[0].property("active") is True
    window.rotate_local_board()
    assert not board.white_at_bottom()
    position = window.session.game.board.fen()
    window.activateWindow()
    QTest.qWait(20)
    QTest.keyClick(window, Qt.Key.Key_F11)
    assert window.focus_mode
    assert window.sidebar.width() == 58
    assert all(card.isVisible() for card in window.local_players)
    QTest.keyClick(window, Qt.Key.Key_F11)
    assert not window.focus_mode
    assert window.session.game.board.fen() == position

    fen = "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"
    monkeypatch.setattr(QInputDialog, "getItem", lambda *_: ("Torre", True))
    window.replace(Session(Game(chess.Board(fen)), digital=True))
    QTest.mousePress(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.A7))
    QTest.mouseRelease(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.A8))
    assert window.session.game.board.peek().uci() == "a7a8r"


def test_theme_and_board_preferences_persist_for_all_boards(desktop):
    window = desktop
    window.appearance.setCurrentText("Chiaro")
    window.board_theme.setCurrentText("Alto contrasto")
    window.board_coordinates.setChecked(False)
    window.board_highlight.setChecked(False)
    window.board_scale.setValue(85)
    assert json.loads(window.preferences.read_text(encoding="utf-8"))["board_appearance"]["scale"] == 85

    restored = MainWindow(preferences=window.preferences, verify_engine=False)
    try:
        assert restored.appearance.currentText() == "Chiaro"
        assert "#FFFFFF" in restored.styleSheet()
        for board in (restored.board, restored.online.board, restored.coach.preview):
            assert board.board_theme == BOARD_THEMES["Alto contrasto"]
            assert not board.coordinates and not board.highlight_last and board.board_scale == 85
    finally:
        restored.close()


def test_legacy_theme_and_launch_preferences(desktop):
    desktop.save_preferences()
    path = desktop.preferences
    settings = json.loads(path.read_text(encoding="utf-8"))
    settings.pop("board_appearance")
    settings.update(theme=1, launch=3)
    path.write_text(json.dumps(settings), encoding="utf-8")
    restored = MainWindow(preferences=path, verify_engine=False)
    try:
        assert restored.appearance.currentText() == "Scuro · Verde"
        assert restored.tabs.currentWidget() is restored.optics
        assert restored.board.board_theme == BOARD_THEMES["Legno"]
    finally:
        restored.close()
