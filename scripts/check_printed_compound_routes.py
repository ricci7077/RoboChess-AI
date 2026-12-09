"""Replay the same Overhead joint samples with compound base errors."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import product
import json
from math import cos, radians, sin
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from scripts import check_printed_mount_error as fixed
from scripts import check_printed_mount_yaw as yaw_screen
from scripts import check_printed_tilt_routes as tilt
from scripts import check_printed_yaw_routes as yaw
from scripts.printed_overhead import _campaign_results


def perturbations():
    yield (0., 0., 0., 0., 0., 0.)
    for (angle, shift), axis in product(((.1, .25), (.25, .5)), range(0, 360, 45)):
        bearing = radians(axis + 90)
        sign_yaw = (-1)**(axis // 45)
        sign_height = (-1)**(axis // 90)
        yield (sign_yaw * angle, shift * cos(bearing), shift * sin(bearing), .1, axis,
               sign_height * shift)


def replay(profile, run, yaw_deg, dx, dy, tilt_deg, axis, dz):
    # Tilting about the horizontally displaced origin leaves the translation
    # outside the rotation. The board and obstacles stay in world coordinates.
    shifted = fixed.displaced_profile(profile, dx, dy, yaw_deg)
    return {
        "yaw_deg": yaw_deg,
        "offset_xy_mm": [dx, dy],
        **tilt.replay(shifted, run, tilt_deg, axis, dz),
    }


def check_route(task):
    profile, source, target, kind, alternatives = task
    inventory, deposit = yaw.route_inventory(profile, source, target, kind)
    piece = chess.piece_name(kind)
    row = {
        "key": f"{source}-{target}-{piece}", "source": source, "target": target,
        "piece": piece, "scene": "full_deposit" if deposit else "crowded_board",
        "other_pieces": len(inventory) - 1,
    }
    try:
        run = fixed.route_from_parking(profile, source, target, inventory, alternatives)
    except MotionError as error:
        return {**row, "nominal_error": str(error), "checks": []}
    return {
        **row, "nominal_used_alternative": run.used_alternative,
        "checks": [replay(profile, run, *error) for error in perturbations()],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--alternatives", type=int, default=5)
    args = parser.parse_args()
    if args.profile.resolve() == args.out.resolve():
        parser.error("Scegli un file di uscita separato dal profilo.")
    source = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(source))
    if profile.printed_frame is None or profile.mount_correction is not None:
        parser.error("È richiesto un profilo Overhead stampato senza correzione della base.")
    if max(abs(profile.printed_frame.offset_x), abs(profile.printed_frame.offset_y)) > 29.5:
        parser.error("Gli scostamenti superano l'intervallo del profilo Overhead.")

    slots = yaw_screen.screen(profile)["limits"]["deposits"]["outermost_sites"]
    board = product(("d4", "h8"), ("b2", "g7"), (chess.QUEEN, chess.KING))
    deposits = [(a, b, chess.QUEEN) for site in slots for a, b in (("d4", site), (site, "d4"))]
    tasks = {f"{a}-{b}-{chess.piece_name(kind)}": (profile, a, b, kind, args.alternatives)
             for a, b, kind in (*board, *deposits)}
    sources = (Path(__file__), *(Path(module.__file__) for module in (fixed, tilt, yaw, yaw_screen)))
    scope = {
        "profile_sha256": sha256(source).hexdigest(),
        "source_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in sources},
        "alternatives": args.alternatives,
        "axes": ["yaw_deg", "dx_mm", "dy_mm", "tilt_deg", "axis_deg", "dz_mm"],
        "perturbations": list(perturbations()),
        "position_tolerance_mm": profile.position_tolerance_mm,
        "grip_tolerance_deg": profile.grip_tilt_deg,
        "piece_interpretation": "Conditional ideal inventory transitions for sampled collision tests.",
    }
    results = _campaign_results(scope, tasks, check_route, lambda row: row["key"], args.workers, args.checkpoints)
    write_json(args.out, {**scope, "routes": [results[key] for key in tasks]})


if __name__ == "__main__":
    main()
