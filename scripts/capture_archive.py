"""Verifica grafica e schermate dell'archivio partite, in una finestra Qt nativa con dati sintetici.

L'archivio di prova è creato in `.local/archive-demo/` (mai l'archivio personale) con partite generate da
`scripts/archive_synthetic.py`. Il fattore DPI si sceglie con la variabile `QT_SCALE_FACTOR` (1, 1.25, 1.5).

    python -m scripts.capture_archive --check-layout
    python -m scripts.capture_archive --output docs/ui/screenshots/archivio
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys
from time import monotonic, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from robochess.archive_store import ArchiveStore, default_paths  # noqa: E402
from robochess.gui import MainWindow  # noqa: E402
from scripts.archive_synthetic import synthetic_records  # noqa: E402

RESOLUTIONS = ((1280, 720), (1366, 768), (1920, 1080))


def wait(condition, seconds=20.):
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


def build(folder: Path, count: int) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    database, _ = default_paths(folder)
    database.parent.mkdir(parents=True)
    store = ArchiveStore.open(database)
    try:
        profile = store.create_profile("Sintetico Utente")
        for platform in ("lichess", "chesscom"):
            store.link_account(profile, platform, "sintetico_utente")
        store.set_active_profile(profile)
        records = [record.with_changes(profile_id=profile) for record in synthetic_records(count)]
        for start in range(0, len(records), 500):
            store.save_many(records[start:start + 500])
    finally:
        store.close()


def resize_client(window, width, height):
    ratio = window.devicePixelRatio()
    for _ in range(2):
        window.showNormal()
        window.resize(round(width / ratio), round(height / ratio))
        settle(2)


def views(window):
    """Schermate da verificare: (nome, azione che le mostra, widget di cui controllare l'impaginazione)."""
    archive = window.archive
    games = archive.games_page

    def show(page):
        def action():
            window.tabs.setCurrentWidget(page)
            settle()
        return action

    def replay():
        window.tabs.setCurrentWidget(games)
        wait(lambda: games.current is not None)
        games.replay_current()
        games.replay.show_ply(8)
        settle()

    def back():
        games.show_list()
        settle()

    def filters():
        window.tabs.setCurrentWidget(games)
        games.filters.more.setChecked(True)
        settle()

    return [("dashboard", show(window.dashboard)), ("partite", show(games)), ("filtri", filters),
            ("riproduzione", replay), ("elenco", back), ("statistiche", show(archive.stats_page)),
            ("profili", show(archive.profiles_page)), ("importa", show(archive.import_page))]


def check_layout(window, themes) -> int:
    from collaudo_grafica_support import layout_findings

    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    failures = 0
    for theme in themes:
        window.appearance.setCurrentText(theme)
        for width, height in RESOLUTIONS:
            resize_client(window, width, height)
            for name, action in views(window):
                action()
                findings = [str(finding) for finding in layout_findings(window)]
                print(f"DPI {scale} · {theme:14} · {width}×{height} · {name:12} · rilievi {len(findings)}"
                      + "".join(f"\n    {finding}" for finding in findings[:8]), flush=True)
                failures += bool(findings)
            window.archive.games_page.filters.more.setChecked(False)
    return failures


def screenshots(window, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    plan = (("Scuro · Ardesia", (1366, 768)), ("Chiaro", (1366, 768)), ("Alto contrasto", (1366, 768)))
    slugs = {"Scuro · Ardesia": "scuro", "Chiaro": "chiaro", "Alto contrasto": "alto-contrasto"}
    for theme, (width, height) in plan:
        window.appearance.setCurrentText(theme)
        resize_client(window, width, height)
        for name, action in views(window):
            if name in ("elenco", "filtri") or (theme != "Scuro · Ardesia" and name not in ("partite", "statistiche")):
                continue
            action()
            settle(10)
            slug = slugs[theme]
            picture = window.grab()
            target = destination / f"archivio-{name}-{slug}.png"
            if not picture.save(str(target)):
                raise OSError(f"Impossibile salvare {target.name}")
            print(f"{target.name}: {picture.width()} × {picture.height()}", flush=True)
        window.archive.games_page.show_list()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-layout", action="store_true")
    parser.add_argument("--themes", nargs="+")
    parser.add_argument("--games", type=int, default=600)
    args = parser.parse_args()
    folder = ROOT / ".local" / "archive-demo"
    build(folder, args.games)
    app = QApplication([])
    app.setStyle("Fusion")
    window = MainWindow(preferences=folder / "settings.json", verify_engine=False)
    window.automatic.setChecked(False)
    window.show()
    try:
        wait(lambda: window.archive.active_profile is not None)
        themes = args.themes or [window.appearance.itemText(index) for index in range(window.appearance.count())]
        if args.check_layout:
            return 1 if check_layout(window, themes) else 0
        screenshots(window, args.output or ROOT / "docs" / "ui" / "screenshots" / "archivio")
        return 0
    finally:
        window.close()


if __name__ == "__main__":
    raise SystemExit(main())
