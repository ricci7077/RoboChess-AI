"""Impronta esatta delle traiettorie pianificate per i casi sentinella delle quattro configurazioni.

Serve a dimostrare che un'ottimizzazione non cambia i risultati robotici: ogni assetto articolare
viene serializzato con ``repr`` (rappresentazione esatta dei float) e riassunto con SHA-256.
Eseguire lo script sul codice di riferimento e su quello modificato, poi confrontare le impronte.

Uso: ``python -m scripts.plan_fingerprint [--cases NOME ...] [--output FILE]``
Solo simulazione: nessun dispositivo, nessun movimento fisico.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from robochess.game import Game  # noqa: E402
from robochess.geometry import MotionProfile  # noqa: E402
from robochess.robotics.hybrid import nominal_profile  # noqa: E402
from robochess.robotics.lateral import lateral_profile  # noqa: E402
from robochess.robotics.overhead import profile as overhead_profile  # noqa: E402
from robochess.session import Session, resolve_move  # noqa: E402

BUILDERS = {"desktop": MotionProfile, "lateral": lateral_profile,
            "printed": overhead_profile, "hybrid": nominal_profile}
POSITIONS = {"reply": ("e2e4", "e7e5"), "capture": ("e2e4", "d7d5", "e4d5")}
CASES = tuple(f"{configuration}-{position}" for configuration in BUILDERS for position in POSITIONS)


def fingerprint(case: str) -> dict:
    configuration, position = case.split("-")
    moves = POSITIONS[position]
    board = chess.Board()
    for move in moves[:-1]:
        board.push_uci(move)
    session = Session(Game(board.copy()), BUILDERS[configuration](), human_color=not board.turn)
    request = session.prepare_robot(chess.Move.from_uci(moves[-1]))
    digest = hashlib.sha256()
    started = time.perf_counter()
    try:
        run = resolve_move(request, session.arm_pose)
    except ValueError as error:
        outcome = "rifiuto"
        digest.update(f"{type(error).__name__}:{error}".encode())
        poses = 0
    else:
        outcome = "ok"
        digest.update(repr((type(run).__name__, run.used_alternative, run.alternatives_tested,
                            run.original_waypoints)).encode())
        poses = 0
        for step in run.plan.steps:
            samples = run.samples[id(step)]
            poses += len(samples)
            digest.update(repr((step.kind, step.site, step.target, samples)).encode())
    return {"case": case, "outcome": outcome, "poses": poses, "sha256": digest.hexdigest(),
            "seconds": round(time.perf_counter() - started, 3)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    results = []
    for case in args.cases:
        result = fingerprint(case)
        results.append(result)
        print(f"{case:18} {result['outcome']:8} pose {result['poses']:5} "
              f"{result['seconds']:8.2f} s  {result['sha256'][:16]}", flush=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
