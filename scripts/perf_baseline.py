"""Misure ripetibili delle prestazioni di RoboChess AI su Windows.

Ogni scenario gira in un processo Python separato, con preferenze temporanee e Qt nativo
(``QT_QPA_PLATFORM=windows`` salvo diversa indicazione), così che memoria e tempi non
dipendano dagli scenari precedenti. Il motore Stockfish e i pesi neurali non sono
richiesti: la scelta della mossa del motore è sostituita da una sequenza fissa, mentre
traiettorie, prese e depositi sono pianificati ed eseguiti dal simulatore reale.

Uso::

    python -m scripts.perf_baseline --runs 5 --output .local/audit/perf-baseline.json

Le misure riportano mediana, minimo e massimo delle ripetizioni. La memoria del processo
(working set e memoria privata) è letta da Windows; la memoria Python è misurata con
tracemalloc in uno scenario separato, perché tracemalloc rallenta le allocazioni.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("startup", "local_game", "planning", "persistence", "python_heap")


# --- Child side -----------------------------------------------------------------------------------------------

def memory() -> dict[str, float]:
    """Working set and private bytes of this process in MiB (Windows), or RSS elsewhere."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                        ("PrivateUsage", ctypes.c_size_t)]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise OSError("GetProcessMemoryInfo non riuscita")
        mib = 1024 * 1024
        return {"working_set_mib": counters.WorkingSetSize / mib, "private_mib": counters.PrivateUsage / mib,
                "peak_working_set_mib": counters.PeakWorkingSetSize / mib}
    import resource
    return {"working_set_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}


class Timer:
    """Wraps a bound method and records the duration of each call in milliseconds."""

    def __init__(self, owner, name: str):
        self.samples: list[float] = []
        original = getattr(owner, name)

        def timed(*args, **kwargs):
            start = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.samples.append((time.perf_counter() - start) * 1000)

        setattr(owner, name, timed)

    def summary(self) -> dict[str, float]:
        if not self.samples:
            return {"count": 0}
        ordered = sorted(self.samples)
        return {"count": len(ordered), "mean_ms": statistics.fmean(ordered), "median_ms": statistics.median(ordered),
                "p95_ms": ordered[min(len(ordered) - 1, int(len(ordered) * .95))], "max_ms": ordered[-1],
                "total_ms": sum(ordered)}


def _window(tmp: Path):
    from PySide6.QtWidgets import QApplication

    sys.path.insert(0, str(ROOT))
    from robochess.gui import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    window = MainWindow(preferences=tmp / "settings.json", verify_engine=False)
    return app, window


def _pump(app, seconds: float) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(.002)


def _idle(app, seconds: float) -> dict[str, float]:
    """CPU percentage of one logical core while the event loop runs without user input."""
    from PySide6.QtCore import QEventLoop, QTimer

    cpu, wall = time.process_time(), time.perf_counter()
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()
    return {"cpu_percent_one_core": 100 * (time.process_time() - cpu) / (time.perf_counter() - wall)}


def child_startup(tmp: Path) -> dict:
    started = time.perf_counter()
    from PySide6.QtWidgets import QApplication  # noqa: F401

    import robochess.gui  # noqa: F401
    imported = time.perf_counter()
    app, window = _window(tmp)
    built = time.perf_counter()
    window.resize(1366, 768)
    window.show()
    _pump(app, .3)
    shown = time.perf_counter()
    result = {"import_s": imported - started, "window_s": built - imported, "show_s": shown - built - .3,
              "memory_ready": memory()}
    result["idle_dashboard"] = _idle(app, 8)
    window.tabs.setCurrentWidget(window.play_page)
    _pump(app, .3)
    result["idle_play_preview"] = _idle(app, 8)
    window.tabs.setCurrentWidget(window.robot_page)
    _pump(app, .3)
    result["idle_simulator"] = _idle(app, 8)
    result["memory_after_idle"] = memory()
    closing = time.perf_counter()
    window.close()
    app.processEvents()
    result["close_s"] = time.perf_counter() - closing
    return result


def child_local_game(tmp: Path) -> dict:
    import chess

    import robochess.gui as gui
    from robochess.viewport import BenchViewport

    replies = iter(("e7e5", "b8c6", "g8f6"))
    gui.best_move = lambda board, *args: board.parse_uci(next(replies))
    paint = Timer(BenchViewport, "paintEvent")
    app, window = _window(tmp)
    window.engine_field.setText("stockfish-benchmark")
    window.speed.setCurrentIndex(1)  # x4: realistic animation, bounded duration
    window.resize(1366, 768)
    window.show()
    window.tabs.setCurrentWidget(window.play_page)
    _pump(app, .3)
    tick, refresh = Timer(window, "on_tick"), Timer(window, "refresh")
    window.timer.timeout.disconnect()
    window.timer.timeout.connect(window.on_tick)
    moves = []
    for human in ("e2e4", "g1f3", "f1c4"):
        window.uci.setText(human)
        window.action(window.submit_text)
        start, cpu = time.perf_counter(), time.process_time()
        window.action(window.request_reply)
        count = len(window.session.game.board.move_stack) + 1
        limit = time.perf_counter() + 180
        while time.perf_counter() < limit and not (len(window.session.game.board.move_stack) >= count
                                                    and not window.session.sim.active and window.preflight is None):
            app.processEvents()
            time.sleep(.001)
        wall = time.perf_counter() - start
        moves.append({"move": window.session.game.board.peek().uci(), "wall_s": wall,
                      "cpu_percent_one_core": 100 * (time.process_time() - cpu) / wall,
                      "fault": window.session.fault})
    result = {"moves": moves, "on_tick": tick.summary(), "refresh": refresh.summary(),
              "bench_paint": paint.summary(), "memory": memory(),
              "position": window.session.game.board.fen()}
    window.close()
    app.processEvents()
    return result


def child_planning(tmp: Path) -> dict:
    import chess

    sys.path.insert(0, str(ROOT))
    from robochess.game import Game
    from robochess.geometry import MotionProfile
    from robochess.robotics.overhead import profile as overhead_profile
    from robochess.robotics.hybrid import HYBRID, LATERAL, PRINTED, nominal_profile
    from robochess.robotics.lateral import lateral_profile
    from robochess.session import Session, resolve_move

    builders = {"DESKTOP": MotionProfile, LATERAL: lateral_profile, PRINTED: overhead_profile, HYBRID: nominal_profile}
    cases = {}
    for key, builder in builders.items():
        start = time.perf_counter()
        profile = builder()
        built = time.perf_counter() - start
        for moves in (("e2e4", "e7e5"), ("e2e4", "d7d5", "e4d5")):
            board = chess.Board()
            for move in moves[:-1]:
                board.push_uci(move)
            session = Session(Game(board.copy()), profile, human_color=not board.turn)
            request = session.prepare_robot(board.parse_uci(moves[-1]))
            start = time.perf_counter()
            try:
                run = resolve_move(request, session.arm_pose)
                outcome = "ok" + (" alternativo" if getattr(run, "used_alternative", False) else "")
            except ValueError as exc:
                outcome = "rifiuto: " + str(exc)[:80]
            cases[f"{key} {moves[-1]}"] = {"seconds": time.perf_counter() - start, "outcome": outcome,
                                           "profile_s": built}
    return {"cases": cases, "memory": memory()}


def child_persistence(tmp: Path) -> dict:
    import chess

    sys.path.insert(0, str(ROOT))
    from robochess.game import Game

    board, game = chess.Board(), Game()
    for move in ("e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Nb8 d4 Nbd7 c4 c6 cxb5 axb5 Nc3 Bb7 "
                 "Bg5 b4 Nb1 h6 Bh4 c5 dxe5 Nxe4 Bxe7 Qxe7 exd6 Qf6 Nbd2 Nxd6 Nc4 Nxc4 Bxc4 Nb6").split():
        game.commit(board.parse_san(move))
        board.push_san(move)
    path = tmp / "partita.json"
    saves, loads, failures = [], [], 0
    for _ in range(100):
        start = time.perf_counter()
        try:
            game.save(path)
        except PermissionError:
            failures += 1  # BUG-016 before the bounded retry of write_json
            continue
        saves.append((time.perf_counter() - start) * 1000)
        start = time.perf_counter()
        Game.load(path)
        loads.append((time.perf_counter() - start) * 1000)
    return {"plies": len(game.board.move_stack), "save_ms": statistics.median(saves), "load_ms": statistics.median(loads),
            "save_failures_per_100": failures, "bytes": path.stat().st_size}


def child_python_heap(tmp: Path) -> dict:
    import tracemalloc

    from PySide6.QtWidgets import QApplication  # noqa: F401

    import robochess.gui  # noqa: F401
    tracemalloc.start()
    app, window = _window(tmp)
    window.show()
    _pump(app, .3)
    current, peak = tracemalloc.get_traced_memory()
    top = tracemalloc.take_snapshot().statistics("filename")[:8]
    tracemalloc.stop()
    result = {"window_current_mib": current / 2**20, "window_peak_mib": peak / 2**20,
              "top_files": [{"file": str(stat.traceback[0].filename).replace(str(ROOT), "."),
                             "mib": stat.size / 2**20} for stat in top]}
    window.close()
    return result


def performance_cpus() -> list[int]:
    """Logical processors of the fastest efficiency class (P-cores on hybrid Intel CPUs), Windows only.

    On hybrid CPUs Windows may run a single-threaded benchmark on an efficiency core, roughly halving its
    speed: repeated runs then mix two populations. Pinning every run to the same class keeps them comparable.
    """
    if sys.platform != "win32":
        return []
    kernel = ctypes.windll.kernel32
    size = wintypes.ULONG(0)
    kernel.GetSystemCpuSetInformation(None, 0, ctypes.byref(size), None, 0)
    buffer = (ctypes.c_ubyte * size.value)()
    if not kernel.GetSystemCpuSetInformation(buffer, size, ctypes.byref(size), None, 0):
        return []
    raw, offset, cpus = bytes(buffer), 0, []
    while offset < size.value:
        entry = int.from_bytes(raw[offset:offset + 4], "little")
        # SYSTEM_CPU_SET_INFORMATION: Group (WORD) at 12, LogicalProcessorIndex at 14, EfficiencyClass at 18.
        if int.from_bytes(raw[offset + 12:offset + 14], "little") == 0:
            cpus.append((raw[offset + 18], raw[offset + 14]))
        offset += entry
    best = max((cls for cls, _ in cpus), default=0)
    return sorted(cpu for cls, cpu in cpus if cls == best) if len({cls for cls, _ in cpus}) > 1 else []


def pin_to(cpus: list[int]) -> None:
    mask = sum(1 << cpu for cpu in cpus)
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessAffinityMask.argtypes = (wintypes.HANDLE, ctypes.c_size_t)
    if not kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), mask):
        raise OSError("SetProcessAffinityMask non riuscita")


def child(name: str) -> None:
    from tempfile import TemporaryDirectory

    if os.environ.get("ROBOCHESS_PERF_CPUS"):
        pin_to([int(cpu) for cpu in os.environ["ROBOCHESS_PERF_CPUS"].split(",")])
    with TemporaryDirectory(prefix="perf-") as tmp:
        result = globals()["child_" + name](Path(tmp))
    print("RESULT " + json.dumps(result), flush=True)


# --- Parent side ----------------------------------------------------------------------------------------------

def run_child(name: str, platform_name: str, cpus: list[int] | None = None) -> dict:
    env = dict(os.environ, QT_QPA_PLATFORM=platform_name, PYTHONIOENCODING="utf-8",
               ROBOCHESS_PIPER_DIR=str(ROOT / ".local" / "perf-no-piper"))
    if cpus:
        env["ROBOCHESS_PERF_CPUS"] = ",".join(map(str, cpus))
    start = time.perf_counter()
    process = subprocess.run([sys.executable, "-m", "scripts.perf_baseline", "--child", name], cwd=ROOT, env=env,
                             capture_output=True, text=True, encoding="utf-8", timeout=900)
    wall = time.perf_counter() - start
    line = next((line for line in process.stdout.splitlines() if line.startswith("RESULT ")), None)
    if process.returncode != 0 or line is None:
        raise RuntimeError(f"Scenario {name} non riuscito ({process.returncode}):\n{process.stderr[-3000:]}")
    result = json.loads(line[len("RESULT "):])
    result["process_wall_s"] = wall
    return result


def aggregate(samples: list[dict]) -> dict:
    """Median, min and max of every numeric leaf across repeated runs."""
    first = samples[0]
    if isinstance(first, dict):
        return {key: aggregate([s[key] for s in samples if key in s]) for key in first}
    if isinstance(first, list):
        return [aggregate([s[i] for s in samples if i < len(s)]) for i in range(len(first))]
    if isinstance(first, bool) or not isinstance(first, (int, float)):
        values = sorted({json.dumps(s, sort_keys=True) for s in samples})
        return first if len(values) == 1 else [json.loads(v) for v in values]
    return {"median": statistics.median(samples), "min": min(samples), "max": max(samples), "n": len(samples)}


def environment() -> dict:
    import PySide6
    import chess
    import cv2
    import numpy

    return {"python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
            "processor": platform.processor(), "pyside6": PySide6.__version__, "numpy": numpy.__version__,
            "opencv": cv2.__version__, "python_chess": chess.__version__,
            "git": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                  text=True).stdout.strip(),
            "stockfish": "assente: mossa del motore sostituita da una sequenza fissa",
            "neural_weights": "assenti in .local/model-evaluation: inferenza non misurata"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--child", choices=SCENARIOS)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--scenarios", nargs="*", choices=SCENARIOS, default=list(SCENARIOS))
    parser.add_argument("--platform", default="windows", help="Piattaforma Qt per gli scenari con finestra.")
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "audit" / "perf.json")
    parser.add_argument("--performance-cores", action="store_true",
                        help="Esegue ogni scenario solo sui core più veloci (CPU ibride), per misure confrontabili.")
    args = parser.parse_args()
    if args.child:
        child(args.child)
        return
    cpus = performance_cpus() if args.performance_cores else []
    report = {"environment": environment() | {"affinity": cpus or "nessuna"}, "runs": args.runs,
              "scenarios": {}, "raw": {}}
    for name in args.scenarios:
        samples = []
        for index in range(args.runs):
            samples.append(run_child(name, args.platform, cpus))
            print(f"{name} {index + 1}/{args.runs}: {samples[-1]['process_wall_s']:.2f} s", flush=True)
        report["raw"][name] = samples
        report["scenarios"][name] = aggregate(samples)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Rapporto: {args.output}")


if __name__ == "__main__":
    main()
