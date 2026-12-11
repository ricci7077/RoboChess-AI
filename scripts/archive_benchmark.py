"""Misure dell'archivio con partite sintetiche: importazione PGN, ricerca, filtri, statistiche, memoria e UI.

Uso: python -m scripts.archive_benchmark --sizes 100 1000 10000 --output .local/audit/archive_benchmark.json
Lavora in una cartella temporanea: non apre mai l'archivio personale.
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
from threading import Event
from time import perf_counter
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robochess.archive_import import Identity  # noqa: E402
from robochess.archive_stats import ArchiveStatistics  # noqa: E402
from robochess.archive_store import PAGE_SIZE, ArchiveFilter, ArchiveStore  # noqa: E402
from robochess.archive_sync import import_files  # noqa: E402
from scripts.archive_synthetic import synthetic_records  # noqa: E402


def working_set_mb() -> float | None:
    """Memoria del processo (Windows: picco del working set)."""
    if os.name != "nt":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    kernel.K32GetProcessMemoryInfo.restype = ctypes.c_int
    if not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        return None
    return round(counters.PeakWorkingSetSize / 1048576, 1)


def timed(fn, runs: int = 5) -> dict:
    values = []
    result = None
    for _ in range(runs):
        start = perf_counter()
        result = fn()
        values.append((perf_counter() - start) * 1000)
    return {"median_ms": round(statistics.median(values), 2), "max_ms": round(max(values), 2), "result": result}


def measure(size: int, folder: Path, ui: bool) -> dict:
    records = synthetic_records(size, seed=48)
    source = folder / f"sintetiche-{size}.pgn"
    source.write_text("\n\n".join(record.pgn.strip() for record in records) + "\n", encoding="utf-8")
    # Importazione da file PGN (senza link di piattaforma: tutte le partite risultano «Altro»).
    imported = ArchiveStore.open(folder / f"importazione-{size}.sqlite3")
    try:
        profile = imported.create_profile("Sintetico Utente")
        identity = Identity(profile, ("Sintetico Utente",))
        start = perf_counter()
        counts = import_files(imported, [source], identity, Event())
        import_s = perf_counter() - start
        start = perf_counter()
        repeat = import_files(imported, [source], identity, Event())
        reimport_s = perf_counter() - start
    finally:
        imported.close()
    # Archivio con provenienze, modalità e rating realistici per ricerche, filtri e statistiche.
    store = ArchiveStore.open(folder / f"archivio-{size}.sqlite3")
    try:
        profile = store.create_profile("Sintetico Utente")
        for platform in ("lichess", "chesscom"):
            store.link_account(profile, platform, "sintetico_utente")
        start = perf_counter()
        for first in range(0, size, 500):
            store.save_many([record.with_changes(profile_id=profile) for record in records[first:first + 500]])
        save_s = perf_counter() - start
        combined = ArchiveFilter(platforms=("lichess", "chesscom"), outcomes=("win", "draw"),
                                 categories=("blitz", "rapid"), date_from="2025-01-01", rating_min=1000)
        results = {
            "games": store.count(),
            "import": {"seconds": round(import_s, 3), "games_per_s": round(size / import_s, 1),
                       "summary": counts.summary()},
            "reimport": {"seconds": round(reimport_s, 3), "summary": repeat.summary()},
            "save_many": {"seconds": round(save_s, 3), "games_per_s": round(size / save_s, 1)},
            "filtered_games": store.count(combined),
            "first_page": timed(lambda: len(store.query(limit=PAGE_SIZE))),
            "count": timed(lambda: store.count()),
            "search_text": timed(lambda: store.count(ArchiveFilter(text="Gamma"))),
            "filters_combined": timed(lambda: store.count(combined)),
            "filtered_page": timed(lambda: len(store.query(combined, sort="rating", limit=PAGE_SIZE))),
            "sort_opening": timed(lambda: len(store.query(sort="opening", limit=PAGE_SIZE))),
            "deep_page": timed(lambda: len(store.query(limit=PAGE_SIZE, offset=max(0, size - PAGE_SIZE)))),
            "statistics_report": timed(lambda: ArchiveStatistics(store).report(ArchiveFilter())["summary"]["total"],
                                       runs=3),
            "pgn_export_all": timed(lambda: len(store.pgn_export(store.ids())), runs=1),
            "integrity": timed(lambda: store.integrity(), runs=1)["median_ms"],
        }
        store.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        results["database_mb"] = round(store.path.stat().st_size / 1048576, 2)
        tracemalloc.start()
        ArchiveStatistics(store).report(ArchiveFilter())
        store.query(limit=PAGE_SIZE)
        results["read_python_peak_mb"] = round(tracemalloc.get_traced_memory()[1] / 1048576, 2)
        tracemalloc.stop()
        if ui:
            results["ui_model_reset"] = ui_measure(store)
        for value in results.values():
            if isinstance(value, dict):
                value.pop("result", None)
        results["process_peak_working_set_mb"] = working_set_mb()
        return results
    finally:
        store.close()


def ui_measure(store: ArchiveStore) -> dict:
    """Tempo del thread Qt per mostrare una pagina dell'elenco (la lettura avviene nel thread dell'archivio)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QTableView

    from robochess.archive_qt import GamesModel

    app = QApplication.instance() or QApplication([])
    rows = store.query(limit=PAGE_SIZE)

    class Page:
        def load_more(self):
            pass

        def set_sort(self, *_):
            pass

    model = GamesModel(Page())
    view = QTableView()
    view.setModel(model)
    view.resize(1280, 600)
    view.show()

    def show():
        model.reset(rows, len(rows))
        app.processEvents()
        return view.grab().isNull()

    return timed(show)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 1000, 10000])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--no-ui", action="store_true")
    args = parser.parse_args(argv)
    if any(size < 1 or size > 50000 for size in args.sizes):
        parser.error("Dimensioni ammesse: 1–50 000 partite.")
    report = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "python": sys.version.split()[0], "platform": platform.platform(),
              "processor": platform.processor(), "sizes": {}}
    with tempfile.TemporaryDirectory(prefix="robochess-archive-bench-") as folder:
        for size in args.sizes:
            report["sizes"][str(size)] = measure(size, Path(folder), ui=not args.no_ui)
            print(json.dumps({size: report["sizes"][str(size)]}, ensure_ascii=False))
    report["process_peak_working_set_mb"] = working_set_mb()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
