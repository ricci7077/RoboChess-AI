"""Verifica grafica e schermate delle modalità di gioco e della difficoltà Elo, in una finestra Qt nativa.

Dati solo sintetici: archivio di prova in `.local/game-modes-demo/` (mai l'archivio personale), partite generate da
`scripts/archive_synthetic.py`. Nessun robot, webcam, porta seriale o rete. Il fattore DPI si sceglie con la
variabile `QT_SCALE_FACTOR` (1, 1.25, 1.5).

    python -m scripts.capture_game_modes --check-layout
    python -m scripts.capture_game_modes --output docs/ui/screenshots/modalita
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys
from time import sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import chess  # noqa: E402
from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QScrollArea  # noqa: E402

from robochess.archive_store import ArchiveStore, default_paths  # noqa: E402
from robochess.difficulty import EngineCaps  # noqa: E402
from robochess.engine import engine_capabilities, locate_engine  # noqa: E402
from robochess.game import Game  # noqa: E402
from robochess.game_modes import GameConfig  # noqa: E402
from robochess.gui import MainWindow  # noqa: E402
from robochess.new_game_qt import NewGameDialog  # noqa: E402
from robochess.robotics.hybrid import LATERAL  # noqa: E402
from robochess.session import Session  # noqa: E402
from scripts.archive_synthetic import synthetic_records  # noqa: E402

RESOLUTIONS = ((1280, 720), (1366, 768), (1920, 1080))
OPENING = ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "d2d3", "f8c5")


def settle(rounds=6):
    for _ in range(rounds):
        QApplication.processEvents()
        sleep(.02)


def build(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    database, _ = default_paths(folder)
    database.parent.mkdir(parents=True)
    store = ArchiveStore.open(database)
    try:
        profile = store.create_profile("Sintetico Utente")
        store.set_active_profile(profile)
        store.save_many([record.with_changes(profile_id=profile) for record in synthetic_records(160)])
    finally:
        store.close()


def resize_client(window, width, height):
    ratio = window.devicePixelRatio()
    for _ in range(2):
        window.showNormal()
        window.resize(round(width / ratio), round(height / ratio))
        settle(2)


def dialog_for(window, size, setup) -> NewGameDialog:
    """Finestra «Nuova partita» dimensionata come la dimensionerebbe uno schermo della risoluzione indicata."""
    dialog = NewGameDialog(window.next_config(), window.engine_caps, window, engine_name=window.engine_name)
    ratio = window.devicePixelRatio()
    width, height = size
    dialog.resize(min(680, round(width / ratio) - 34), min(760, round(height / ratio) - 65))
    setup(dialog)
    dialog.show()
    settle(4)
    return dialog


def game(window, robot: bool):
    board = chess.Board()
    for move in OPENING:
        board.push_uci(move)
    settings = {"human": chess.WHITE, "clock": 900, "increment": 10, "game_mode": "robot" if robot else "digital",
                **window.opponent_settings()}
    profile = window.robot_profiles[LATERAL] if robot else window.session.profile
    window.replace(Session(Game(board, settings=settings), profile, chess.WHITE, digital=not robot))
    if robot:
        window.set_play_view("robot")
    window.tabs.setCurrentWidget(window.play_page)
    window.refresh()
    settle(10)


def statistics(window):
    page = window.archive.stats_page
    window.tabs.setCurrentWidget(page)
    settle(20)
    area = page.findChild(QScrollArea)
    if area is not None:
        area.ensureWidgetVisible(page.stockfish, 0, 40)
    settle(6)


DIALOGS = {
    "nuova-partita-senza-robot": lambda d: None,
    "nuova-partita-con-robot": lambda d: (d.with_robot.setChecked(True),
                                          d.configuration.setCurrentIndex(d.configuration.findData(LATERAL))),
    "difficolta-personalizzata": lambda d: d.difficulty.set_choice("custom", 1100),
}
WINDOWS = {
    "partita-digitale": lambda w: game(w, False),
    "partita-robot": lambda w: game(w, True),
    "statistiche-difficolta": statistics,
}


def check_layout(window, themes) -> int:
    from collaudo_grafica_support import layout_findings

    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    failures = 0
    for theme in themes:
        window.appearance.setCurrentText(theme)
        for width, height in RESOLUTIONS:
            resize_client(window, width, height)
            for name, setup in DIALOGS.items():
                dialog = dialog_for(window, (width, height), setup)
                findings = [str(item) for item in layout_findings(dialog)]
                dialog.close()
                dialog.deleteLater()
                failures += report(scale, theme, width, height, name, findings)
            for name, action in WINDOWS.items():
                action(window)
                findings = [str(item) for item in layout_findings(window)]
                failures += report(scale, theme, width, height, name, findings)
    return failures


def report(scale, theme, width, height, name, findings) -> int:
    print(f"DPI {scale} · {theme:14} · {width}×{height} · {name:26} · rilievi {len(findings)}"
          + "".join(f"\n    {finding}" for finding in findings[:40]), flush=True)
    return bool(findings)


def save(picture: QPixmap, destination: Path, name: str):
    target = destination / f"modalita-{name}.png"
    if not picture.save(str(target)):
        raise OSError(f"Impossibile salvare {target.name}")
    print(f"{target.name}: {picture.width()} × {picture.height()}", flush=True)


def level_list(dialog) -> QPixmap:
    """Finestra con l'elenco dei livelli aperto: l'elenco a comparsa è un'altra finestra, qui composta sopra."""
    combo = dialog.difficulty.level
    dialog.findChild(QScrollArea).ensureWidgetVisible(combo)
    settle(4)
    combo.showPopup()
    settle(8)
    popup = combo.view().window()
    base = dialog.grab()
    ratio = base.devicePixelRatio()
    offset = popup.mapToGlobal(QPoint(0, 0)) - dialog.mapToGlobal(QPoint(0, 0))
    overlay = popup.grab()
    height = max(base.height(), round((offset.y() + popup.height()) * ratio))
    canvas = QPixmap(base.width(), height)
    canvas.setDevicePixelRatio(ratio)
    canvas.fill(dialog.palette().window().color())
    with QPainter(canvas) as painter:
        painter.drawPixmap(0, 0, base)
        painter.drawPixmap(offset, overlay)
    combo.hidePopup()
    settle(2)
    return canvas


def screenshots(window, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    window.appearance.setCurrentText("Scuro · Ardesia")
    resize_client(window, 1366, 768)
    for name, setup in DIALOGS.items():
        dialog = dialog_for(window, (1366, 768), setup)
        save(dialog.grab(), destination, name)
        if name == "nuova-partita-senza-robot":
            save(level_list(dialog), destination, "difficolta-elenco")
        dialog.close()
        dialog.deleteLater()
    for name, action in WINDOWS.items():
        action(window)
        save(window.grab(), destination, name)
    window.appearance.setCurrentText("Chiaro")
    dialog = dialog_for(window, (1366, 768), DIALOGS["nuova-partita-senza-robot"])
    save(dialog.grab(), destination, "nuova-partita-chiaro")
    dialog.close()
    window.appearance.setCurrentText("Scuro · Ardesia")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-layout", action="store_true")
    parser.add_argument("--themes", nargs="+")
    args = parser.parse_args()
    folder = ROOT / ".local" / "game-modes-demo"
    build(folder)
    app = QApplication([])
    app.setStyle("Fusion")
    window = MainWindow(preferences=folder / "settings.json", verify_engine=False, startup_from_preferences=True)
    window.automatic.setChecked(False)
    executable = locate_engine()
    caps = engine_capabilities(executable) if executable else EngineCaps()
    window.engine_caps, window.engine_name = caps, caps.name if executable else "Stockfish"
    window.difficulty.set_caps(caps)
    window.apply_next_config(GameConfig())
    window.show()
    try:
        settle(20)
        failures = 0
        if args.check_layout:
            from robochess.design import THEMES

            failures = check_layout(window, args.themes or THEMES)
            print(f"Combinazioni con rilievi: {failures}")
        if args.output:
            screenshots(window, args.output)
        return 1 if failures else 0
    finally:
        window.close()
        settle(4)


if __name__ == "__main__":
    raise SystemExit(main())
