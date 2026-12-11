"""Benchmark della scacchiera: tempi di disegno, fotogrammi delle animazioni, memoria e CPU, in Qt nativo.

Ogni scenario gira in un processo separato, così la memoria misurata non dipende dagli scenari precedenti. Gli
scenari sono gli stessi prima e dopo le modifiche grafiche: la vista 3D e le animazioni sono misurate solo se il
codice le offre (altrimenti lo scenario è registrato come «non disponibile»). Nessun dispositivo, rete o archivio
personale: preferenze in una cartella temporanea, partite sintetiche.

    python -m scripts.graphics_benchmark --output .local/audit/graphics_before.json
    python -m scripts.graphics_benchmark --output .local/audit/graphics_after.json --label dopo
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import threading
from time import perf_counter, process_time, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

POSITIONS = {
    "iniziale": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "mediogioco": "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 9",
    "finale": "8/5pk1/6p1/3R4/8/6P1/5PK1/3r4 w - - 0 40",
}
SIZES = (480, 720, 960)
FRAMES = 40


def memory() -> dict[str, float]:
    from scripts.perf_baseline import memory as read

    return {key: round(value, 1) for key, value in read().items()}


def summary(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    return {"mediana_ms": round(statistics.median(ordered), 2),
            "p95_ms": round(ordered[min(len(ordered) - 1, int(.95 * len(ordered)))], 2),
            "massimo_ms": round(ordered[-1], 2), "campioni": len(ordered)}


def application():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app


def settle(app, seconds=.2, step=.002):
    end = perf_counter() + seconds
    while perf_counter() < end:
        app.processEvents()
        sleep(step)


def view_modes(view) -> list[str]:
    """Visualizzazioni offerte dalla scacchiera di questo codice."""
    if hasattr(view, "set_view_mode") and getattr(view, "available_modes", None):
        return list(view.available_modes())
    return ["2d"]


def set_mode(view, mode: str) -> None:
    if hasattr(view, "set_view_mode"):
        view.set_view_mode(mode)


def board_view(fen: str):
    import chess

    from robochess.game import Game
    from robochess.session import Session
    from robochess.views import BoardView

    return BoardView(Session(Game(chess.Board(fen)), digital=True))


def repaint_times(app, widget, frames=FRAMES) -> list[float]:
    samples = []
    for _ in range(frames):
        start = perf_counter()
        widget.repaint()
        samples.append((perf_counter() - start) * 1000)
    return samples


def child_board() -> dict:
    """Ridisegno completo della scacchiera per posizione, dimensione e visualizzazione."""
    app = application()
    results = {}
    for name, fen in POSITIONS.items():
        view = board_view(fen)
        view.show()
        for mode in view_modes(view):
            set_mode(view, mode)
            for size in SIZES:
                view.resize(size, size)
                settle(app, .15)
                view.repaint()  # primo disegno: preparazione delle risorse, misurata dallo scenario «resize»
                results[f"{mode}/{name}/{size}"] = summary(repaint_times(app, view))
        view.close()
    return {"ridisegno": results, "memoria": memory()}


def child_resize() -> dict:
    """Ridimensionamento interattivo: un ridisegno a ogni nuova dimensione, da 480 a 960 px e ritorno."""
    app = application()
    view = board_view(POSITIONS["mediogioco"])
    view.resize(480, 480)
    view.show()
    steps = list(range(480, 961, 12))
    steps += steps[-2::-1]
    out = {}
    for mode in view_modes(view):
        set_mode(view, mode)
        view.resize(480, 480)
        settle(app, .2)
        view.repaint()
        samples = []
        for size in steps:
            start = perf_counter()
            view.resize(size, size)
            view.repaint()
            samples.append((perf_counter() - start) * 1000)
        out[mode] = summary(samples)
    view.close()
    return out


def child_first_paint() -> dict:
    """Primo disegno di una scacchiera nuova: durata del primo paintEvent (preparazione delle risorse compresa) e
    tempo dalla comparsa della finestra alla fine di quel disegno. Un repaint() subito dopo show() non disegna
    ancora (finestra nativa non esposta), perciò si cronometra il paintEvent stesso."""
    from robochess.views import BoardView

    app = application()
    stamps: list[tuple[float, float]] = []
    original = BoardView.paintEvent

    def timed(self, event):
        start = perf_counter()
        original(self, event)
        stamps.append((start, perf_counter()))

    BoardView.paintEvent = timed
    out = {}
    for mode in view_modes(board_view(POSITIONS["iniziale"])):
        view = board_view(POSITIONS["iniziale"])
        view.resize(720, 720)
        set_mode(view, mode)
        stamps.clear()
        before = memory()
        shown = perf_counter()
        view.show()
        limit = shown + 5
        while not stamps and perf_counter() < limit:
            app.processEvents()
            sleep(.001)
        if not stamps:
            out[mode] = {"errore": "nessun disegno entro 5 s"}
            continue
        start, done = stamps[0]
        out[mode] = {"primo_disegno_ms": round((done - start) * 1000, 1),
                     "fino_al_disegno_ms": round((done - shown) * 1000, 1),
                     "memoria_prima": before, "memoria_dopo": memory()}
        view.close()
        settle(app, .05)
    return out


def child_animation() -> dict:
    """Fotogrammi effettivi durante le animazioni (solo se il codice le offre)."""
    import chess

    app = application()
    view = board_view(POSITIONS["iniziale"])
    if not hasattr(view, "animator"):
        return {"disponibile": False, "nota": "Scacchiera senza animazioni: le mosse appaiono istantaneamente."}
    view.resize(720, 720)
    view.show()
    settle(app, .3)
    out = {"disponibile": True}
    lines = {"pedone": ["e2e4"], "cavallo": ["g1f3"], "cattura": ["e2e4", "d7d5", "e4d5"],
             "arrocco": ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "e1g1"]}
    for mode in view_modes(view):
        set_mode(view, mode)
        for speed in (200, 350):
            view.animator.duration_ms = speed
            for name, moves in lines.items():
                board = chess.Board()
                for move in moves[:-1]:
                    board.push_uci(move)
                view.session.game.board = board.copy()
                view.update()
                settle(app, .1)
                stamps = []
                view.frame_painted = lambda: stamps.append(perf_counter())
                cpu = process_time()
                wall = perf_counter()
                board.push_uci(moves[-1])
                view.session.game.board = board.copy()
                view.update()
                while view.animator.running() or perf_counter() - wall < speed / 1000 + .05:
                    app.processEvents()
                    if perf_counter() - wall > 3:
                        break
                    sleep(.001)
                elapsed = perf_counter() - wall
                view.frame_painted = None
                intervals = [(b - a) * 1000 for a, b in zip(stamps, stamps[1:])]
                out[f"{mode}/{speed}ms/{name}"] = {
                    "fotogrammi": len(stamps), "durata_s": round(elapsed, 3),
                    "fps_medi": round(len(stamps) / elapsed, 1) if elapsed else None,
                    "intervallo": summary(intervals) if intervals else None,
                    "cpu_percento": round(100 * (process_time() - cpu) / elapsed, 1)}
    out["memoria"] = memory()
    return out


def child_idle() -> dict:
    """CPU a scacchiera ferma: senza modifiche non deve ridisegnare di continuo."""
    app = application()
    view = board_view(POSITIONS["mediogioco"])
    view.resize(720, 720)
    view.show()
    out = {}
    # Attesa a basso consumo (20 ms fra un giro di eventi e l'altro): un ciclo più fitto misurerebbe sé stesso.
    # Risoluzione: un tick del timer di Windows (15,6 ms) vale circa 0,26 % su 6 s.
    # I disegni si contano sul paintEvent della classe, uguale in ogni versione del codice.
    from robochess.views import BoardView

    painted = []
    original = BoardView.paintEvent

    def counted(self, event):
        painted.append(1)
        original(self, event)

    BoardView.paintEvent = counted
    for mode in view_modes(view):
        set_mode(view, mode)
        settle(app, 2., step=.02)
        painted.clear()
        cpu, wall = process_time(), perf_counter()
        settle(app, 6., step=.02)
        out[mode] = {"cpu_percento": round(100 * (process_time() - cpu) / (perf_counter() - wall), 2),
                     "disegni_in_6s": len(painted)}
    return out


def child_startup() -> dict:
    """Avvio della finestra principale con preferenze temporanee (nessun archivio personale)."""
    app = application()
    from robochess.gui import MainWindow

    with tempfile.TemporaryDirectory() as folder:
        before = memory()
        start = perf_counter()
        window = MainWindow(preferences=Path(folder) / "settings.json", verify_engine=False)
        window.automatic.setChecked(False)
        window.resize(1366, 768)
        window.show()
        window.board.repaint()
        elapsed = perf_counter() - start
        settle(app, .5)
        out = {"avvio_s": round(elapsed, 3), "memoria_prima": before, "memoria_dopo": memory()}
        window.close()
        settle(app, .2)
    return out


def child_stockfish() -> dict:
    """Ridisegno mentre Stockfish calcola in un altro thread (ricerca di 3 s a forza piena)."""
    import chess

    from robochess.engine import best_move, locate_engine

    executable = locate_engine()
    if not executable:
        return {"disponibile": False, "nota": "Stockfish non trovato."}
    app = application()
    view = board_view(POSITIONS["mediogioco"])
    view.resize(720, 720)
    view.show()
    out = {"disponibile": True}
    for mode in view_modes(view):
        set_mode(view, mode)
        settle(app, .2)
        idle = repaint_times(app, view)
        worker = threading.Thread(target=best_move, args=(chess.Board(POSITIONS["mediogioco"]), executable, 3.))
        worker.start()
        sleep(.3)
        loaded = repaint_times(app, view)
        worker.join()
        out[mode] = {"senza_motore": summary(idle), "con_motore": summary(loaded)}
    return out


def child_robot() -> dict:
    """Finestra in modalità con robot e anteprima del banco visibile: ridisegno di scacchiera e anteprima."""
    app = application()
    import chess

    from robochess.gui import MainWindow

    with tempfile.TemporaryDirectory() as folder:
        window = MainWindow(preferences=Path(folder) / "settings.json", verify_engine=False)
        window.automatic.setChecked(False)
        window.resize(1366, 768)
        window.show()
        window.tabs.setCurrentWidget(window.play_page)
        if window.session.digital:
            return {"disponibile": False, "nota": "La finestra di prova è partita senza robot."}
        window.set_play_view("robot")
        for move in ("e2e4", "e7e5", "g1f3"):
            window.session.game.commit(chess.Move.from_uci(move))
        window.refresh()
        settle(app, .5)
        out = {"disponibile": True}
        for mode in view_modes(window.board):
            set_mode(window.board, mode)
            settle(app, .2)
            out[mode] = {"scacchiera": summary(repaint_times(app, window.board, 20)),
                         "anteprima": summary(repaint_times(app, window.robot_preview.viewport, 10)),
                         "finestra": summary(repaint_times(app, window, 10))}
        out["memoria"] = memory()
        window.close()
        settle(app, .2)
    return out


def child_analysis() -> dict:
    """Scacchiera di analisi con tre frecce, come nella pagina «Analisi partita»."""
    import chess

    app = application()
    view = board_view(POSITIONS["mediogioco"])
    view.analysis_board = chess.Board(POSITIONS["mediogioco"])
    view.orientation = chess.WHITE
    arrows = [(chess.Move.from_uci("d3h7"), "#2f8f5b", False), (chess.Move.from_uci("e1g1"), "#2f6f8f", True),
              (chess.Move.from_uci("c3c4"), "#8f6f2f", True)]
    if hasattr(view, "show_arrows"):
        view.show_arrows(arrows)
    view.resize(720, 720)
    view.show()
    out = {}
    for mode in view_modes(view):
        set_mode(view, mode)
        settle(app, .2)
        out[mode] = summary(repaint_times(app, view))
    return out


CHILDREN = {"board": child_board, "resize": child_resize, "first_paint": child_first_paint, "animation": child_animation,
            "idle": child_idle, "startup": child_startup, "stockfish": child_stockfish, "robot": child_robot,
            "analysis": child_analysis}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", choices=CHILDREN)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--label", default="")
    parser.add_argument("--only", nargs="+", choices=CHILDREN)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(CHILDREN[args.child](), ensure_ascii=False))
        return 0
    import platform

    from robochess.design import VERSION

    report = {"etichetta": args.label, "versione": VERSION, "python": platform.python_version(),
              "piattaforma": os.environ.get("QT_QPA_PLATFORM"), "scale": os.environ.get("QT_SCALE_FACTOR", "1"),
              "processore": platform.processor(), "scenari": {}}
    for name in args.only or CHILDREN:
        result = subprocess.run([sys.executable, "-m", "scripts.graphics_benchmark", "--child", name],
                                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600)
        lines = [line for line in result.stdout.splitlines() if line.startswith("{")]
        report["scenari"][name] = (json.loads(lines[-1]) if result.returncode == 0 and lines else
                                   {"errore": (result.stderr or result.stdout)[-800:]})
        print(f"{name}: {'ok' if 'errore' not in report['scenari'][name] else 'errore'}", flush=True)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
