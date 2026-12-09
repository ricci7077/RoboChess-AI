"""Phase 3 of DESKTOP-004E: level A coverage of separate lateral mounting variants.

The nominal ``lateral_profile()`` is unchanged. Variants are uncalibrated, synthetic
profiles used only for this comparison. The last rows keep the nominal mounting and
shrink the squares to find the largest board that the arm covers completely.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from math import dist
from pathlib import Path
import sys

import chess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from robochess.game import write_json  # noqa: E402
from robochess.geometry import MotionError  # noqa: E402
from robochess.reachability import _mount_clear, bench_dimensions  # noqa: E402
from robochess.robotics.lateral import grasp_reach, lateral_profile  # noqa: E402
from scripts.check_lateral_coverage import level_a_cases, run_static, variant_profile  # noqa: E402

VARIANTS = ("nominale", "distanza:46", "distanza:65", "rialzo:50", "rialzo:95",
            "rialzo-vassoi:50", "compatta:50", "lungo-lato:-100", "lungo-lato:100", "imbardata:30")
SQUARES = (55., 50., 45., 42., 40., 38., 36.)
OUTPUT = ROOT / "hardware/desktop/lateral_500/VARIANTI.json"


def static_coverage(profile) -> dict:
    rows = [run_static(profile, case) for case in level_a_cases(profile)]
    result = {}
    for scene in ("vuota", "affollata"):
        sites = {}
        for row in rows:
            if row["scene"] == scene:
                sites.setdefault(row["site"], []).append(row["status"] == "riuscito")
        result[scene] = dict(caselle=sum(all(v) for k, v in sites.items() if k in chess.SQUARE_NAMES),
                             depositi=sum(all(v) for k, v in sites.items() if k not in chess.SQUARE_NAMES))
    causes = {}
    for row in rows:
        if row["category"]:
            causes[row["category"]] = causes.get(row["category"], 0) + 1
    result["cause"] = causes
    farthest = max(dist(profile.site_xyz(site)[:2], profile.arm_origin[:2]) for site in chess.SQUARE_NAMES)
    result.update(distanza_massima_mm=round(farthest, 1), pianta_mm=bench_dimensions(profile),
                  ingombro_libero=_mount_clear(profile))
    return result


def scaled(square_mm: float):
    """Nominal mounting with smaller squares, frame and trays moved with the board edge."""
    base = lateral_profile()
    frame = (base.board_mm - 8*base.square_mm)/2
    board = 8*square_mm + 2*frame
    shift = base.board_mm - board
    center = frame + square_mm/2
    x, y, z = base.arm_origin
    trays = tuple((ox - shift, oy - shift/2, oz) for ox, oy, oz in (base.capture_origin, base.second_tray_origin))
    return replace(base, square_mm=square_mm, board_mm=board, a1=(center, center, 0.),
                   arm_origin=(x - shift, y - shift/2, z), parking_xy=(base.parking_xy[0]-shift, board/2),
                   capture_origin=trays[0], second_tray_origin=trays[1])


def kinematic_coverage(profile) -> dict:
    counts = {}
    for kind in chess.PIECE_TYPES:
        counts[chess.piece_symbol(kind)] = sum(grasp_reach(profile, site, kind) == "ok" for site in chess.SQUARE_NAMES)
    every = sum(all(grasp_reach(profile, site, kind) == "ok" for kind in chess.PIECE_TYPES)
                for site in chess.SQUARE_NAMES)
    return dict(per_tipo=counts, tutti_i_tipi=every)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = dict(varianti={}, scacchiera_ridotta={})
    for name in VARIANTS:
        try:
            profile = variant_profile(name)
        except MotionError as error:
            report["varianti"][name] = dict(errore=str(error))
            continue
        entry = static_coverage(profile)
        entry["cinematica"] = kinematic_coverage(profile)
        report["varianti"][name] = entry
        print(name, entry["vuota"], entry["affollata"], entry["cinematica"]["tutti_i_tipi"], flush=True)
    for square in SQUARES:
        try:
            profile = scaled(square)
        except MotionError as error:
            report["scacchiera_ridotta"][str(square)] = dict(errore=str(error))
            continue
        entry = dict(tavola_mm=profile.board_mm, **kinematic_coverage(profile))
        report["scacchiera_ridotta"][str(square)] = entry
        print("casella", square, entry, flush=True)
    write_json(args.output, report)


if __name__ == "__main__":
    main()
