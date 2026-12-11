"""Verifica grafica e schermate dell'analisi completa, in una finestra Qt nativa con dati sintetici.

L'archivio di prova è creato in `.local/analysis-demo/` (mai l'archivio personale). La partita analizzata è
generata da Stockfish contro sé stesso con alcune mosse casuali, così compaiono errori e momenti decisivi; le altre
partite vengono da `scripts/archive_synthetic.py`. L'analisi usa Stockfish reale con il profilo Rapida. Il fattore
DPI si sceglie con la variabile `QT_SCALE_FACTOR` (1, 1.25, 1.5).

    python -m scripts.capture_analysis --check-layout
    python -m scripts.capture_analysis --output docs/ui/screenshots/analisi
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import random
import shutil
import sys
from time import monotonic, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import chess  # noqa: E402
import chess.engine as uci  # noqa: E402
from PySide6.QtWidgets import QApplication, QTabWidget  # noqa: E402

from robochess import analysis_store as persistence  # noqa: E402
from robochess.analysis_metrics import BLUNDER, ERRORS, MISTAKE  # noqa: E402
from robochess.archive_store import ArchiveStore, default_paths  # noqa: E402
from robochess.engine import locate_engine  # noqa: E402
from robochess.fair_play import fair_play  # noqa: E402
from robochess.gui import MainWindow  # noqa: E402
from scripts.archive_synthetic import synthetic_records  # noqa: E402

RESOLUTIONS = ((1280, 720), (1366, 768), (1920, 1080))


def wait(condition, seconds=60.):
    limit = monotonic() + seconds
    while not condition() and monotonic() < limit:
        QApplication.processEvents()
        sleep(.005)
    if not condition():
        raise TimeoutError("Condizione non raggiunta entro il tempo previsto.")


def settle(rounds=6):
    for _ in range(rounds):
        QApplication.processEvents()
        sleep(.02)


def demo_game(executable: str, seed: int = 7, plies: int = 70) -> tuple[str, ...]:
    """Stockfish (profondità 6) contro sé stesso, con una mossa casuale ogni tanto: errori reali da spiegare."""
    rng = random.Random(seed)
    board = chess.Board()
    with uci.SimpleEngine.popen_uci(executable, timeout=10) as engine:
        while len(board.move_stack) < plies and not board.is_game_over():
            if len(board.move_stack) > 8 and rng.random() < .12:
                board.push(rng.choice(list(board.legal_moves)))
            else:
                board.push(engine.play(board, uci.Limit(depth=6)).move)
    return tuple(move.uci() for move in board.move_stack)


def build(folder: Path, executable: str) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    database, _ = default_paths(folder)
    database.parent.mkdir(parents=True)
    store = ArchiveStore.open(database)
    try:
        profile = store.create_profile("Sintetico Utente")
        store.set_active_profile(profile)
        records = [record.with_changes(profile_id=profile) for record in synthetic_records(40)]
        moves = demo_game(executable)
        board = chess.Board()
        for text in moves:
            board.push_uci(text)
        outcome = board.outcome()
        records.append(records[0].with_changes(
            uid="analisi-dimostrativa", moves_uci=moves, result=outcome.result() if outcome else "1/2-1/2",
            completion="completed", platform="local", source="autosave", mode="digital", white_name="Sintetico Utente",
            black_name="Sintetico Avversario", user_color="white", opponent_kind="human", engine_name=None,
            engine_skill=None, white_rating=None, black_rating=None, rated=None, platform_game_id=None,
            source_ref=None, started_at="2026-12-10T18:00:00Z", ended_at="2026-12-10T18:40:00Z"))
        store.save_many(records)
    finally:
        store.close()


def resize_client(window, width, height):
    ratio = window.devicePixelRatio()
    for _ in range(2):
        window.showNormal()
        window.resize(round(width / ratio), round(height / ratio))
        settle(2)


def demo_id(window) -> int:
    return window.archive.service.submit(lambda store: store.connection.execute(
        "SELECT id FROM games WHERE uid = 'analisi-dimostrativa'").fetchone()[0]).result(10)


def prepare(window, executable: str) -> int:
    worker = window.analysis.worker
    worker.executable = lambda: executable
    page = window.analysis.page
    page.profile.setCurrentIndex(page.profile.findData("quick"))
    game_id = demo_id(window)
    window.archive.open_analysis(game_id, start=True)
    wait(lambda: page.report is not None and page.report.complete and page.run is not None
         and page.run["status"] == "completed", 180)
    return game_id


def first_error(page) -> int:
    for label in (BLUNDER, MISTAKE):
        for move in page.report.moves:
            if move.label == label:
                return move.ply
    return next((move.ply for move in page.report.moves if move.label in ERRORS), 1)


def views(window):
    """(nome, azione) delle schermate da verificare."""
    page = window.analysis.page
    games = window.archive.games_page

    def summary():
        window.tabs.setCurrentWidget(page)
        page.show_ply(first_error(page))
        page.side.setCurrentIndex(0)
        settle()

    def move():
        window.tabs.setCurrentWidget(page)
        page.show_ply(first_error(page))
        page.side.setCurrentIndex(1)
        settle()

    def variation():
        move()
        page.explore(0)
        page.variation_step(1)
        settle()

    def retry():
        page.leave_variation() if page.variation is not None else None
        move()
        page.start_retry()
        settle()

    def queue():
        page.stop_retry()
        page.side.setCurrentIndex(2)
        settle()

    def archive():
        window.tabs.setCurrentWidget(games)
        settle(10)

    def settings():
        window.tabs.setCurrentWidget(window.controls)
        categories = window.controls.findChild(QTabWidget)
        for index in range(categories.count()):
            if categories.tabText(index) == "Analisi partite":
                categories.setCurrentIndex(index)
        settle()

    return [("riepilogo", summary), ("mossa", move), ("variante", variation), ("riprova", retry), ("coda", queue),
            ("archivio", archive), ("impostazioni", settings)]


def locked(window, action):
    owner = object()
    fair_play.set(owner, True)
    try:
        window.online_safety(True)
        window.tabs.setCurrentWidget(window.analysis.page)
        settle(8)
        return action()
    finally:
        fair_play.set(owner, False)
        window.online_safety(False)
        settle(8)


def check_layout(window, themes) -> int:
    from collaudo_grafica_support import layout_findings

    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    failures = 0
    for theme in themes:
        window.appearance.setCurrentText(theme)
        for width, height in RESOLUTIONS:
            resize_client(window, width, height)
            checks = views(window) + [("fair-play", None)]
            for name, action in checks:
                if action is None:
                    findings = locked(window, lambda: [str(finding) for finding in layout_findings(window)])
                else:
                    action()
                    findings = [str(finding) for finding in layout_findings(window)]
                print(f"DPI {scale} · {theme:14} · {width}×{height} · {name:12} · rilievi {len(findings)}"
                      + "".join(f"\n    {finding}" for finding in findings[:40]), flush=True)
                failures += bool(findings)
            window.analysis.page.stop_retry()
            wait(lambda: window.analysis.page.report is not None, 30)
    return failures


def grab(window, destination: Path, name: str):
    picture = window.grab()
    target = destination / f"analisi-{name}.png"
    if not picture.save(str(target)):
        raise OSError(f"Impossibile salvare {target.name}")
    print(f"{target.name}: {picture.width()} × {picture.height()}", flush=True)


def screenshots(window, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    slugs = {"Scuro · Ardesia": "scuro", "Chiaro": "chiaro", "Alto contrasto": "alto-contrasto"}
    for theme, slug in slugs.items():
        window.appearance.setCurrentText(theme)
        resize_client(window, 1366, 768)
        for name, action in views(window):
            if theme != "Scuro · Ardesia" and name not in ("mossa", "riepilogo"):
                continue
            action()
            settle(10)
            grab(window, destination, f"{name}-{slug}")
        window.analysis.page.stop_retry()
    window.appearance.setCurrentText("Scuro · Ardesia")
    resize_client(window, 1366, 768)
    locked(window, lambda: grab(window, destination, "fair-play-scuro"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-layout", action="store_true")
    parser.add_argument("--themes", nargs="+")
    args = parser.parse_args()
    executable = locate_engine()
    if not executable:
        print("Stockfish non trovato: verifica non eseguita.")
        return 2
    folder = ROOT / ".local" / "analysis-demo"
    build(folder, executable)
    app = QApplication([])
    app.setStyle("Fusion")
    window = MainWindow(preferences=folder / "settings.json", verify_engine=False)
    window.automatic.setChecked(False)
    window.show()
    try:
        wait(lambda: window.archive.active_profile is not None)
        prepare(window, executable)
        themes = args.themes or [window.appearance.itemText(index) for index in range(window.appearance.count())]
        if args.check_layout:
            return 1 if check_layout(window, themes) else 0
        screenshots(window, args.output or ROOT / "docs" / "ui" / "screenshots" / "analisi")
        return 0
    finally:
        window.close()


if __name__ == "__main__":
    raise SystemExit(main())
