"""Confronto limitato fra misure e lati, con criteri identici su più revisioni."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path

from robochess.game import write_json
from robochess.kinematics import ArmModel
from robochess.reachability import (SQUARE_SIZES, bench_dimensions, check_cell, check_deposit,
                                  reference_profile, survey)


TRANSFERS = (("a1", "h8"), ("e2", "a8"), ("d4", "h8"), ("e6", "a1"), ("h8", "a1"))
SLOTS = ("C0", "C7", "C15", "C22", "C29")


def measure(profile, budget, *, static=False):
    arm = ArmModel.from_profile(profile)
    grid = survey(profile, full=False, include_deposits=False) if static else None
    moves = [check_cell(profile, arm, source, target, max_alternatives=budget)
             for source, target in TRANSFERS]
    trays = [check_deposit(profile, arm, site, max_alternatives=budget)
             for site in SLOTS if site in profile.deposit_sites]
    return {"profile": asdict(profile), "static_6_of_6": sum(cell.static == 6 for cell in grid.cells) if grid else None,
            "squares": [asdict(cell) for cell in moves], "slots": [asdict(cell) for cell in trays],
            "complete": sum(cell.transfer for cell in moves),
            "bidirectional": sum(slot.transfer and slot.recoverable for slot in trays),
            "extent_mm": bench_dimensions(profile)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--budget", type=int, default=1)
    parser.add_argument("--mounts", action="store_true")
    parser.add_argument("--side-trays", action="store_true")
    args = parser.parse_args()
    if args.budget < 0:
        parser.error("Il budget deve essere non negativo.")
    args.out.mkdir(parents=True, exist_ok=True)
    profiles = [(str(pitch), reference_profile(pitch)) for pitch in SQUARE_SIZES]
    profiles.extend((("A", reference_profile(31.25, "A")), ("B", reference_profile(36., "B"))))
    if args.mounts:
        from robochess.reachability import _side_mounts
        profiles = [("35.0", reference_profile(35.))]
        profiles.extend((f"35-lato-{index}", mount)
                        for index, mount in enumerate(_side_mounts(profiles[0][1]), 1))
    if args.side_trays:
        from robochess.reachability import _side_tray_mounts
        profiles = [(f"35-vassoi-ruotati-{index}", mount)
                    for index, mount in enumerate(_side_tray_mounts(reference_profile(35.)), 1)]
    reports = []
    for label, profile in profiles:
        result = {"label": label, **measure(profile, args.budget, static=not (args.mounts or args.side_trays))}
        reports.append(result)
        write_json(args.out / f"{label}.json", result)
        print(label, result["static_6_of_6"], result["complete"], result["bidirectional"], flush=True)
    write_json(args.out / "comparison.json", reports)


if __name__ == "__main__":
    main()
