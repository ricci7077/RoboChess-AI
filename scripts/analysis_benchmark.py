"""Misure dell'analisi completa con Stockfish reale su partite sintetiche (corta, media, lunga).

Uso: python -m scripts.analysis_benchmark --output .local/audit/analysis_benchmark.json [--profiles quick standard deep]
Lavora in una cartella temporanea con un archivio sintetico: non apre mai l'archivio personale.
Misura tempo per profilo, profondità e limiti raggiunti, CPU di sistema, memoria del processo Python, dimensione del
database, tempo di caricamento del rapporto, riuso della cache, latenza di annullamento e ripresa.
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys
import tempfile
from time import monotonic, perf_counter, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robochess import analysis_store as persistence  # noqa: E402
from robochess.analysis_engine import executable_sha256  # noqa: E402
from robochess.analysis_metrics import assess_game  # noqa: E402
from robochess.analysis_model import CPU_COUNT, PROFILES, GameInput, position_key  # noqa: E402
from robochess.analysis_service import FINAL, AnalysisWorker  # noqa: E402
from robochess.archive_service import ArchiveService  # noqa: E402
from robochess.engine import locate_engine  # noqa: E402
from scripts.archive_benchmark import working_set_mb  # noqa: E402
from scripts.archive_synthetic import OPENING_LINES, random_game, synthetic_records  # noqa: E402

SIZES = {"corta": 30, "media": 80, "lunga": 160, "equilibrata": 80}


class SystemCpu:
    """Uso medio della CPU di tutto il sistema (Windows, GetSystemTimes): include il processo Stockfish."""

    def __init__(self):
        self.start = self._times()

    @staticmethod
    def _times():
        if os.name != "nt":
            return None
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return idle.value, kernel.value + user.value

    def percent(self) -> float | None:
        end = self._times()
        if self.start is None or end is None:
            return None
        idle, total = end[0] - self.start[0], end[1] - self.start[1]
        return round(100 * (total - idle) / total, 1) if total else None


def synthetic_game(plies: int, seed: int):
    """Partita sintetica legale di esattamente `plies` semimosse (mosse casuali, nessun dato personale)."""
    base = synthetic_records(1, seed=seed)[0]
    for attempt in range(200):
        rng = random.Random(seed * 1000 + attempt)
        moves, result = random_game(rng, rng.choice(OPENING_LINES), plies)
        if len(moves) == plies:
            return base.with_changes(uid=f"benchmark-{plies}-{seed}", moves_uci=tuple(moves), result=result,
                                     completion="completed", platform="local", source="autosave", mode="digital",
                                     platform_game_id=None, source_ref=None)
    raise RuntimeError(f"Impossibile generare una partita di {plies} semimosse")


def selfplay_game(executable: str, plies: int, seed: int):
    """Partita sintetica equilibrata: Stockfish contro sé stesso a profondità 8, scegliendo a caso tra le tre
    migliori mosse vicine (entro 40 cp). Le posizioni restano complesse come in una partita reale."""
    import chess
    import chess.engine as uci

    rng = random.Random(seed)
    board = chess.Board()
    with uci.SimpleEngine.popen_uci(executable, timeout=10) as engine:
        while len(board.move_stack) < plies and not board.is_game_over():
            infos = engine.analyse(board, uci.Limit(depth=8), multipv=3)
            best = infos[0]["score"].relative.score(mate_score=100000)
            choices = [info["pv"][0] for info in infos
                       if best - info["score"].relative.score(mate_score=100000) <= 40]
            board.push(rng.choice(choices))
    base = synthetic_records(1, seed=seed)[0]
    moves = tuple(move.uci() for move in board.move_stack)
    outcome = board.outcome()
    return base.with_changes(uid=f"benchmark-equilibrata-{seed}", moves_uci=moves,
                             result=outcome.result() if outcome else "1/2-1/2", completion="completed",
                             platform="local", source="autosave", mode="digital", platform_game_id=None,
                             source_ref=None)


def wait(worker, token, timeout):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        state = worker.state(token)
        if state is not None and state.status in FINAL:
            return state
        sleep(.02)
    raise TimeoutError("analisi non terminata entro il limite del benchmark")


def run_profile(service, worker, game_id, profile, plies):
    cpu = SystemCpu()
    start = perf_counter()
    token = worker.enqueue(game_id, profile, force=True)
    state = wait(worker, token, timeout=plies * (profile.seconds + 2) * 3 + 60)
    elapsed = perf_counter() - start
    cpu_percent = cpu.percent()

    def read(store):
        run = persistence.latest_run(store, game_id, state.params_key)
        evaluations = persistence.run_evals(store, run["id"])
        return run, evaluations

    run, evaluations = service.submit(read).result(30)
    searched = [item for item in evaluations.values() if not item.terminal]
    stops = {}
    for item in searched:
        stops[item.stop_reason] = stops.get(item.stop_reason, 0) + 1
    depths = [item.depth for item in searched]
    times = [item.time_ms for item in searched if item.time_ms is not None]
    return {
        "profile": profile.key, "parameters": profile.parameters(), "status": state.status,
        "positions": run["total_positions"], "searched": len(searched), "seconds": round(elapsed, 2),
        "seconds_per_position": round(elapsed / max(1, run["total_positions"]), 3),
        "depth": {"min": min(depths), "median": statistics.median(depths), "max": max(depths)} if depths else None,
        "engine_time_ms_median": statistics.median(times) if times else None,
        "nodes_median": statistics.median(item.nodes for item in searched) if searched else None,
        "stop_reasons": stops, "system_cpu_percent": cpu_percent,
        "accuracy": {color: side.get("accuracy") for color, side in run["summary"].get("sides", {}).items()},
    }


def load_time(service, game_id, params_key, runs=5):
    def read(store):
        game = store.game(game_id)
        run = persistence.latest_run(store, game_id, params_key)
        source = GameInput(game["id"], game["initial_fen"], tuple(game["moves"]), game["completion"],
                           game["result"], game["white_name"], game["black_name"])
        boards = source.boards()
        evaluations = persistence.run_evals(store, run["id"])
        positions = [evaluations.get(index) if evaluations.get(index) is not None
                     and evaluations[index].key == position_key(board) else None
                     for index, board in enumerate(boards)]
        return assess_game(source, positions, boards)

    values = []
    for _ in range(runs):
        start = perf_counter()
        report = service.submit(read).result(30)
        values.append((perf_counter() - start) * 1000)
    return {"median_ms": round(statistics.median(values), 1), "max_ms": round(max(values), 1),
            "complete": report.complete}


def cancel_and_resume(service, worker, game_id, profile):
    token = worker.enqueue(game_id, profile, force=True)
    deadline = monotonic() + 120
    while monotonic() < deadline:
        state = worker.state(token)
        if state is not None and state.done >= 10:
            break
        sleep(.01)
    start = perf_counter()
    worker.cancel(token)
    state = wait(worker, token, 30)
    cancel_ms = (perf_counter() - start) * 1000
    saved = state.done
    start = perf_counter()
    token = worker.enqueue(game_id, profile)
    resumed = wait(worker, token, 600)
    return {"cancel_latency_ms": round(cancel_ms, 1), "positions_saved_before_cancel": saved,
            "resume_status": resumed.status, "resume_seconds": round(perf_counter() - start, 2),
            "searched_on_resume": resumed.searched}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".local/audit/analysis_benchmark.json"))
    parser.add_argument("--profiles", nargs="+", default=["quick", "standard", "deep"], choices=sorted(PROFILES))
    args = parser.parse_args(argv)
    executable = locate_engine()
    if not executable:
        print("Stockfish non trovato: benchmark non eseguito.")
        return 2
    results = {"date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "machine": {"platform": platform.platform(), "processor": platform.processor(),
                           "logical_cpus": CPU_COUNT, "python": platform.python_version()},
               "engine_sha256": executable_sha256(executable), "games": {}, "notes": []}
    with tempfile.TemporaryDirectory(prefix="robochess-analysis-bench-") as folder:
        root = Path(folder)
        service = ArchiveService(root / "archivio-sintetico.sqlite3", root / "backups")
        worker = AnalysisWorker(service, executable)
        try:
            ids = {}
            for seed, (name, plies) in enumerate(SIZES.items(), start=11):
                record = selfplay_game(executable, plies, seed) if name == "equilibrata" else synthetic_game(plies, seed)
                ids[name] = service.submit(lambda store, record=record: store.save(record).game_id).result(30)
            for name, plies in SIZES.items():
                plies = service.submit(lambda store, game=ids[name]: store.game(game)["ply_count"]).result(30)
                entry = results["games"].setdefault(name, {"plies": plies, "profiles": [],
                                                           "kind": "Stockfish contro sé stesso (profondità 8)"
                                                           if name == "equilibrata" else "mosse casuali legali"})
                for key in args.profiles:
                    measured = run_profile(service, worker, ids[name], PROFILES[key], plies)
                    entry["profiles"].append(measured)
                    print(f"{name:6} {key:9} {measured['seconds']:8.1f} s  profondità {measured['depth']}  "
                          f"limiti {measured['stop_reasons']}  CPU {measured['system_cpu_percent']} %", flush=True)
            # Riuso della cache: la stessa richiesta non rilancia il motore.
            start = perf_counter()
            token = worker.enqueue(ids["lunga"], PROFILES[args.profiles[0]])
            state = wait(worker, token, 60)
            results["cache_reuse"] = {"status": state.status, "seconds": round(perf_counter() - start, 3)}
            params = state.params_key
            results["report_load_lunga"] = load_time(service, ids["lunga"], params)
            results["cancel_resume_media"] = cancel_and_resume(service, worker, ids["media"], PROFILES["quick"])
            size = (root / "archivio-sintetico.sqlite3").stat().st_size
            wal = root / "archivio-sintetico.sqlite3-wal"
            counts = service.submit(lambda store: store.connection.execute(
                "SELECT (SELECT count(*) FROM position_evals), (SELECT count(*) FROM analysis_runs), "
                "(SELECT count(*) FROM analysis_plies)").fetchone()).result(30)
            results["database"] = {"bytes": size, "wal_bytes": wal.stat().st_size if wal.exists() else 0,
                                   "position_evals": counts[0], "runs": counts[1], "plies": counts[2]}
            results["python_peak_working_set_mb"] = working_set_mb()
        finally:
            worker.shutdown()
            service.close()
    results["notes"].append("La CPU è quella media dell'intero sistema durante l'analisi (include Stockfish e "
                            "altri processi); la memoria è il picco del solo processo Python.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Risultati: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
