"""Campagna OVERHEAD, con risultati distinti dalle misure DESKTOP."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

from robochess.game import write_json
from robochess.reachability import survey
from robochess.robotics.overhead import HEIGHTS, profile


def measure(task):
    height, full, crowded, alternatives, king_grip, path = task
    robot = profile(height)
    if king_grip is not None:
        robot = replace(robot, grip_heights=(*robot.grip_heights[:5],king_grip))
    result = survey(robot, full=full, crowded=crowded, max_alternatives=alternatives)
    record = {"configuration": "OVERHEAD", "height": height, "full": full, "crowded": crowded,
              "alternatives": alternatives, "king_grip":robot.grip_heights[-1], "static": sum(c.static == 6 for c in result.cells),
              "complete": sum(c.transfer for c in result.cells),
              "bidirectional": sum(c.transfer and c.recoverable for c in result.deposits),
              "survey": asdict(result)}
    write_json(path, record)
    return {k: v for k, v in record.items() if k != "survey"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--height", type=int, action="append")
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--sparse", action="store_true")
    cli.add_argument("--alternatives", type=int, default=0)
    cli.add_argument("--king-grip", type=float)
    cli.add_argument("--workers", type=int, default=3)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tasks = [(h, args.full, not args.sparse, args.alternatives, args.king_grip, args.out / f"{h}.json")
             for h in args.height or HEIGHTS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        summary = list(pool.map(measure, tasks))
    write_json(args.out / "summary.json", summary)
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
