"""Cattura della finestra Qt nativa con partite e acquisizioni sintetiche."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import chess
from PySide6.QtWidgets import QApplication, QTabWidget

from robochess.coach_qt import TRAINING
from robochess.game import Game
from robochess.gui import MainWindow
from robochess.online_providers import ChessComAPI
from robochess.robotics.hybrid import HYBRID
from robochess.session import Session
from robochess.vision import render_scene

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_online import MockCredentials, MockHTTP, MockProvider, account, open_game, physical_frame


def visit(window, page):
    window.tabs.setCurrentWidget(page)
    QApplication.processEvents()
    assert window.tabs.currentWidget() is page


def resize_client(window, width, height):
    scale = window.devicePixelRatio()
    for _ in range(2):
        window.resize(round(width / scale), round(height / scale))
        QApplication.processEvents()


def capture(window, destination, name, page):
    visit(window, page)
    shot = window.grab()
    if not shot.save(str(destination / f"{name}.png")):
        raise OSError(f"Impossibile salvare {name}.png")
    print(f"{name}: {shot.width()} × {shot.height()}", flush=True)


def show_sample(window, moves=""):
    position = chess.Board()
    for move in moves.split():
        position.push_uci(move)
    window.optics.display(render_scene(position.piece_map()), physical_frame(moves))
    window.optics.status.setText("Fotogramma di prova sintetico · Webcam spenta")


def screenshots(window, transport, destination):
    resize_client(window, 1366, 768)
    destination.mkdir(parents=True, exist_ok=True)

    def save(name, page):
        capture(window, destination, name, page)

    save("01-dashboard", window.dashboard)
    local = chess.Board()
    for move in ("e4", "e5", "Nf3", "Nc6", "Bb5", "a6"):
        local.push_san(move)
    window.replace(Session(Game(local, settings={"clock": 600}), digital=True))
    save("02-partita-locale", window.play_page)

    window.coach.active.setChecked(True)
    window.coach.mode.setCurrentIndex(TRAINING)
    save("06-allenatore", window.coach)
    window.coach.active.setChecked(False)
    window.replace(Session())
    window.simulator_configuration.setCurrentIndex(window.simulator_configuration.findData(HYBRID))
    save("07-simulatore", window.robot_page)
    show_sample(window)
    save("08-visione", window.optics)

    window.action(lambda: window.begin_physical(chess.WHITE))
    show_sample(window)
    save("05-partita-fisica", window.optics)
    window.replace(Session())

    window.controls.findChild(QTabWidget).setCurrentIndex(2)
    save("09-impostazioni", window.controls)
    window.appearance.setCurrentText("Chiaro")
    save("11-tema-chiaro", window.controls)
    window.appearance.setCurrentText("Alto contrasto")
    save("12-tema-alto-contrasto", window.controls)
    window.appearance.setCurrentIndex(0)

    save("13-hardware", window.hardware)
    save("14-inventario", window.inventory_page)
    save("15-assistente-vocale", window.voice_panel)
    save("19-diagnostica", window.diagnostics)
    for name, launch, dialog_name in (
        ("16-teach-playback", window.open_teach, "teach_dialog"),
        ("17-calibrazione-guidata", window.open_guided_calibration, "guided_dialog"),
        ("18-diagnostica-robot", window.open_robot_diagnostics, "diagnostics_dialog"),
    ):
        launch()
        dialog = getattr(window, dialog_name)
        QApplication.processEvents()
        picture = dialog.grab()
        if not picture.save(str(destination / f"{name}.png")):
            raise OSError(f"Impossibile salvare {name}.png")
        print(f"{name}: {picture.width()} × {picture.height()}", flush=True)
        dialog.close()

    panel = window.online
    visit(window, panel)
    account(panel.controller, transport)
    save("03-lobby-lichess", panel)
    open_game(panel.controller, transport, "c2c4 e7e5 g1f3", black=True)
    save("04-partita-online", panel)
    window.toggle_focus_mode()
    try:
        save("10-concentrazione", panel)
    finally:
        window.toggle_focus_mode()


def check_layout(window, transport):
    for width, height in ((1280, 720), (1366, 768), (1920, 1080)):
        if width == 1920:
            window.showFullScreen()
            QApplication.processEvents()
        else:
            resize_client(window, width, height)
        for index in range(window.tabs.count()):
            page = window.tabs.widget(index)
            visit(window, page)
            assert window.rect().contains(page.mapTo(window, page.rect().bottomRight())), window.tabs.tabText(index)
        visit(window, window.play_page)
        assert window.board.isVisible() and window.board.geometry_cells()[2] > 23
        picture = window.grab()
        assert abs(picture.width() - width) <= 1 and abs(picture.height() - height) <= 1
        print(f"Qt {window.devicePixelRatio():g}× | {width}×{height} | "
              f"render {picture.width()}×{picture.height()} | lato caselle {window.board.geometry_cells()[2]:.1f}",
              flush=True)
    account(window.online.controller, transport)
    open_game(window.online.controller, transport, "c2c4", black=True)
    window.showNormal()
    resize_client(window, 1280, 720)
    visit(window, window.online)
    assert window.online.board.isVisible() and window.online.board.geometry_cells()[2] > 23
    assert window.online.top_player.isVisible() and window.online.bottom_player.isVisible()
    assert window.online.move_entry.isVisible() and window.online.actions.isVisible()
    assert "FAIR PLAY" in window.mode_label.text()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-layout", action="store_true", help="Controlla le dimensioni, senza salvare immagini.")
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="ui-capture-", dir=local) as scratch:
        transport = MockHTTP()
        window = MainWindow(preferences=Path(scratch) / "settings.json", verify_engine=False,
                            online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
        window.online.controller.credentials = MockCredentials()
        window.show()
        try:
            if args.check_layout:
                check_layout(window, transport)
            else:
                screenshots(window, transport, ROOT / "docs" / "ui" / "screenshots")
        finally:
            window.close()


if __name__ == "__main__":
    main()
