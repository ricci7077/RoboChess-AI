"""Schermate dell'anteprima 3D integrata nella partita, da una finestra Qt nativa di Windows.

Le mosse del robot sono pianificate ed eseguite dal simulatore reale. Solo la scelta della
mossa di Stockfish è scritta nello script, perché il motore può mancare. Nessun dispositivo
reale viene usato. Le schermate vanno in `docs/ui/screenshots/`.
"""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import chess
from PySide6.QtWidgets import QApplication

import robochess.gui as gui
from robochess.game import Game
from robochess.gui import MainWindow
from robochess.online_providers import ChessComAPI
from robochess.robotics.hybrid import HYBRID, LATERAL, PRINTED
from robochess.session import Session
from test_online import MockCredentials, MockHTTP, MockProvider, account, open_game, state

REPLIES: list[str] = []


def scripted_reply(board, *_args):
    """Sostituisce soltanto la scelta di Stockfish: il robot pianifica ed esegue davvero."""
    return board.parse_uci(REPLIES.pop(0))


def wait(condition, seconds=90.):
    limit = monotonic() + seconds
    while not condition() and monotonic() < limit:
        QApplication.processEvents()
        sleep(.005)
    if not condition():
        raise TimeoutError("Condizione non raggiunta entro il tempo previsto.")


def resize_client(window, width, height):
    for _ in range(2):
        window.showNormal()
        window.resize(width, height)
        QApplication.processEvents()


def save(window, destination, name, widget=None):
    QApplication.processEvents()
    picture = (widget or window).grab()
    if not picture.save(str(destination / f"{name}.png")):
        raise OSError(f"Impossibile salvare {name}.png")
    print(f"{name}: {picture.width()} × {picture.height()}", flush=True)


def play(window, human, reply):
    REPLIES.append(reply)
    window.uci.setText(human)
    window.action(window.submit_text)
    window.action(window.request_reply)
    expected = len(window.session.game.board.move_stack) + 1
    wait(lambda: len(window.session.game.board.move_stack) >= expected or bool(window.session.fault))


def fresh(window, configuration):
    window.replace(Session(profile=window.session.sim.profile))
    window.action(lambda: window.switch_robot_configuration(configuration))
    if window.session.sim.profile.configuration != configuration:
        raise RuntimeError(f"Configurazione non attivata: {configuration}")


def screenshots(window, transport, destination):
    destination.mkdir(parents=True, exist_ok=True)
    resize_client(window, 1366, 768)
    window.tabs.setCurrentWidget(window.play_page)
    window.speed.setCurrentIndex(2)
    fresh(window, "DESKTOP")
    window.set_play_view("robot")
    play(window, "e2e4", "e7e5")
    play(window, "g1f3", "b8c6")
    save(window, destination, "20-partita-anteprima-3d")
    window.set_play_view("classic")
    save(window, destination, "21-partita-classica")
    window.set_play_view("expanded")
    QApplication.processEvents()
    save(window, destination, "22-anteprima-estesa")
    window.set_play_view("robot")

    for name, configuration in (("23-configurazione-desktop", "DESKTOP"),
                                ("24-configurazione-desktop-laterale", LATERAL),
                                ("25-configurazione-overhead-printed", PRINTED),
                                ("26-configurazione-overhead-hybrid", HYBRID)):
        fresh(window, configuration)
        play(window, "e2e4", "e7e5")
        if window.session.fault:
            raise RuntimeError(f"{configuration}: {window.session.fault}")
        save(window, destination, name)

    # A capture on the original Desktop, photographed while the piece is carried to the deposit.
    fresh(window, "DESKTOP")
    window.speed.setCurrentIndex(0)
    game = Game(chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"))
    window.replace(Session(game, window.session.sim.profile, chess.BLACK))
    REPLIES.append("e4d5")
    window.action(window.request_reply)
    wait(lambda: window.session.sim.held is not None and "Trasferimento" in window.session.sim.phase)
    save(window, destination, "27-movimento-simulato")
    window.speed.setCurrentIndex(2)
    wait(lambda: not window.session.active and window.session.game.board.move_stack)
    window.action(window.start_replay)
    wait(lambda: window.replay is not None and window.replay.frame.held is not None)
    save(window, destination, "28-replay-virtuale")
    wait(lambda: window.replay is None)

    fresh(window, LATERAL)
    play(window, "e2e4", "d7d5")
    save(window, destination, "29-traiettoria-non-disponibile")
    window.action(window.recover)

    panel = window.online
    window.tabs.setCurrentWidget(panel)
    account(panel.controller, transport)
    stream = open_game(panel.controller, transport, "c2c4 e7e5 g1f3", black=True)
    stream.record(state("c2c4 e7e5 g1f3"))
    panel.match_details.setCurrentWidget(panel.bench_tab)
    save(window, destination, "30-online-banco-3d")


def check_window_states(window, destination):
    """Finestra normale e massimizzata con l'anteprima visibile, salvate fuori dalla documentazione."""
    screen = window.screen()
    print(f"Schermo {screen.geometry().width()}×{screen.geometry().height()} · scala {screen.devicePixelRatio():g}",
          flush=True)
    window.tabs.setCurrentWidget(window.play_page)
    for name, show in (("finestra-normale", window.showNormal), ("finestra-massimizzata", window.showMaximized)):
        show()
        wait(lambda: window.isVisible(), 5)
        QApplication.processEvents()
        sleep(.3)
        QApplication.processEvents()
        assert window.robot_preview.isVisible() and window.board.geometry_cells()[2] > 23
        save(window, destination, name)
    window.showNormal()


def check_layout(window):
    """Qt nativo: tre dimensioni, tre viste, Concentrazione e menu compresso, con i controlli del collaudo grafico."""
    from collaudo_grafica_support import layout_findings

    window.tabs.setCurrentWidget(window.play_page)
    window.speed.setCurrentIndex(2)
    play(window, "e2e4", "e7e5")
    ratio = window.devicePixelRatio()
    failures = []
    for width, height in ((1280, 720), (1366, 768), (1920, 1080)):
        resize_client(window, round(width / ratio), round(height / ratio))
        for state in ("robot", "expanded", "classic", "concentrazione", "menu-compresso"):
            window.set_play_view(state if state in ("robot", "expanded", "classic") else "robot")
            if state == "concentrazione":
                window.toggle_focus_mode()
            elif state == "menu-compresso":
                window.toggle_sidebar()
            for _ in range(3):
                QApplication.processEvents()
            cell = window.board.geometry_cells()[2]
            preview = window.robot_preview.isVisible()
            bench = window.bench.height() if preview else 0
            rail = window.play_rail
            scrolls = rail.verticalScrollBar().maximum() > 0, rail.horizontalScrollBar().maximum() > 0
            findings = [str(f) for f in layout_findings(window)]
            print(f"{ratio:g}× {width}×{height} {state:15} casella {cell:5.1f} px · banco {bench:4d} px · "
                  f"scorrimento verticale {'sì' if scrolls[0] else 'no'} · rilievi {len(findings)}", flush=True)
            if cell <= 23 or (state != "classic") != preview or (preview and bench < 140) or scrolls[1] or findings:
                failures.append((ratio, width, height, state, cell, bench, scrolls, findings))
            if state == "concentrazione":
                window.toggle_focus_mode()
            elif state == "menu-compresso":
                window.toggle_sidebar()
    if failures:
        raise AssertionError(failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "ui" / "screenshots")
    parser.add_argument("--window-states", type=Path, help="Cartella per le prove di finestra normale e massimizzata.")
    parser.add_argument("--check-layout", action="store_true", help="Controlla l'impaginazione, senza schermate.")
    args = parser.parse_args()
    gui.best_move = scripted_reply
    app = QApplication([])
    app.setStyle("Fusion")
    (ROOT / ".local").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="ui-anteprima-", dir=ROOT / ".local") as scratch:
        transport = MockHTTP()
        window = MainWindow(preferences=Path(scratch) / "settings.json", verify_engine=False,
                            online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
        window.online.controller.credentials = MockCredentials()
        window.automatic.setChecked(False)
        window.engine_field.setText("stockfish-script")
        window.show()
        try:
            if args.check_layout:
                check_layout(window)
            elif args.window_states:
                args.window_states.mkdir(parents=True, exist_ok=True)
                check_window_states(window, args.window_states)
            else:
                screenshots(window, transport, args.output)
        finally:
            window.close()


if __name__ == "__main__":
    main()
