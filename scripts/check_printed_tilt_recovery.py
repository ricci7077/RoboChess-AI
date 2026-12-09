"""Ripianifica i rigioghi falliti usando la correzione di base nota."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.robotics.printed_mount import MountCorrection
from scripts import check_printed_mount_error as fixed
from scripts import check_printed_tilt_routes as tilt
from scripts import check_printed_yaw_routes as yaw
from scripts.printed_overhead import _campaign_results


def passes(case):
    return (len(case["contacts"]) == 2 and case["conditional_collision"] is None
            and all(c["in_position"] and c["angle_in_tolerance"] and c.get("nominal_position_in_tolerance", True)
                    for c in case["contacts"]))


def recover(task):
    key, profile, route, case, alternatives, lift = task
    axes = case["tilt_deg"], case["axis_azimuth_deg"], case["height_error_mm"]
    lift = lift if case["tilt_deg"] else 0.
    source, target = route["source"], route["target"]
    inventory, _ = yaw.route_inventory(profile, source, target, chess.PIECE_NAMES.index(route["piece"]))
    evidence = {"key": key, "route": route["key"], "scene": route["scene"], "axes": axes,
                "prior_collision": case["conditional_collision"], "grip_lift_mm": lift}
    try:
        corrected = replace(profile, mount_correction=MountCorrection(*axes, grip_lift_mm=lift))
        run = fixed.route_from_parking(corrected, source, target, inventory, alternatives)
        verification = tilt.replay(profile, run, *axes)
    except MotionError as error:
        return {**evidence, "recovered": False, "cause": str(error)}
    return {**evidence, "recovered": passes(verification), "verification": verification,
            "used_alternative": run.used_alternative}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--replays", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--alternatives", type=int, default=5)
    parser.add_argument("--grip-lift-mm", type=float, default=0., help="Compensazione sperimentale per i casi inclinati.")
    parser.add_argument("--pilot", action="store_true", help="Prova per ogni percorso un caso di quota e uno di inclinazione.")
    args = parser.parse_args()
    if args.out.resolve() in (args.profile.resolve(), args.replays.resolve()):
        parser.error("Scegli un file di uscita separato dagli input.")
    raw_profile = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(raw_profile))
    raw_replay = args.replays.read_bytes()
    previous = json.loads(raw_replay)
    signature = sha256(raw_profile).hexdigest()
    if (profile.printed_frame is None or profile.mount_correction is not None
            or previous["profile_sha256"] != signature):
        parser.error("Serve il profilo nominale originario della campagna Overhead.")
    if not isfinite(args.grip_lift_mm) or not 0. <= args.grip_lift_mm <= profile.position_tolerance_mm:
        parser.error("La compensazione deve essere compresa fra 0 e la tolleranza del profilo.")
    tasks = {}
    for route in previous["routes"]:
        seen = set()
        for index, case in enumerate(route["checks"]):
            if passes(case):
                continue
            group = case["tilt_deg"] != 0.
            if args.pilot and group in seen:
                continue
            seen.add(group)
            key = f"{route['key']}-{index:02d}"
            tasks[key] = (key, profile, route, case, args.alternatives, args.grip_lift_mm)
    if not tasks:
        parser.error("Il rapporto fornito non contiene casi da ripianificare.")
    scope = {
        "profile_sha256": signature, "replays_sha256": sha256(raw_replay).hexdigest(),
        "alternatives": args.alternatives, "pilot": args.pilot, "requested_grip_lift_mm": args.grip_lift_mm,
        "source_sha256": {file.name: sha256(file.read_bytes()).hexdigest()
                          for file in (Path(__file__), Path(fixed.__file__), Path(tilt.__file__), Path(yaw.__file__))},
    }
    results = _campaign_results(scope, tasks, recover, lambda row: row["key"], args.workers, args.checkpoints)
    rows = [results[key] for key in tasks]
    write_json(args.out, {**scope, "tried": len(rows), "recovered": sum(row["recovered"] for row in rows), "cases": rows})


if __name__ == "__main__":
    main()
