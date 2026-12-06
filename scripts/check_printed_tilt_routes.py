"""Rigioca traiettorie Overhead con inclinazione e quota di base ignote al planner."""
import argparse
from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
from math import atan2, cos, degrees, dist, hypot, radians, sin
from pathlib import Path

import chess

from robochess.articulated import obstacle_check
from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel
from scripts import check_printed_mount_error as fixed
from scripts import check_printed_yaw_routes as yaw
from scripts.check_printed_mount_yaw import screen
from scripts.printed_overhead import _campaign_results


PERTURBATIONS = (
    (0., 0, 0.), (0., 0, -.5), (0., 0, .5),
    *((.1, direction, dz) for direction, dz in product(range(0, 360, 45), (0., -.5, .5))),
    *((.2, direction, 0.) for direction in range(0, 360, 45)),
)


def base_transform(origin, tilt_deg, azimuth_deg, dz):
    """Return world-to-world perturbation and its inverse around the nominal mount."""
    ox, oy, oz = origin
    c, s = cos(radians(azimuth_deg)), sin(radians(azimuth_deg))
    ct, st = cos(radians(tilt_deg)), sin(radians(tilt_deg))

    def rotate(point, z_before, z_after, sine):
        x, y, z = point
        x, y, z = x - ox, y - oy, z - z_before
        parallel = c*x + s*y
        normal = -s*x + c*y
        rotated = ct*normal - sine*z
        return ox + c*parallel - s*rotated, oy + s*parallel + c*rotated, z_after + sine*normal + ct*z

    return (lambda point: rotate(point, oz, oz + dz, st),
            lambda point: rotate(point, oz + dz, oz, -st))


def replay(profile, run, tilt_deg, azimuth_deg, dz):
    transform, inverse = base_transform(profile.arm_origin, tilt_deg, azimuth_deg, dz)
    model = ArmModel.from_profile(profile)
    nominal = tilt_deg == dz == 0.

    def forward(joints):
        pose = model.forward(joints)
        if nominal:
            return pose
        return replace(pose, origins=tuple(map(transform, pose.origins)),
                       jaws=tuple(tuple(map(transform, jaw)) for jaw in pose.jaws))

    result = fixed.replay_sequence(
        profile, run, forward, lambda scene: obstacle_check(profile, scene, to_nominal_arm=None if nominal else inverse)
    )
    grips = (step for step in run.plan.steps if step.kind != "move")
    for step, contact in zip(grips, result["contacts"], strict=True):
        pose = forward(run.samples[id(step)][-1])
        x, y, z = (end - start for end, start in zip(pose.tcp, pose.origins[-2], strict=True))
        angle = degrees(atan2(hypot(x, y), -z))
        nominal_error = dist(pose.tcp, profile.grip_target(step.site, step.piece.piece_type))
        contact.update(grip_angle_deg=round(angle, 8), angle_in_tolerance=angle <= profile.grip_tilt_deg + 1.e-8,
                       nominal_error_mm=round(nominal_error, 8),
                       nominal_position_in_tolerance=nominal_error <= profile.position_tolerance_mm + 1.e-8)
    return {"tilt_deg": tilt_deg, "axis_azimuth_deg": azimuth_deg, "height_error_mm": dz, **result}


def check_route(task):
    profile, source, target, kind, alternatives = task
    inventory, deposit = yaw.route_inventory(profile, source, target, kind)
    piece = chess.piece_name(kind)
    row = {"key": f"{source}-{target}-{piece}", "source": source, "target": target,
           "piece": piece, "scene": "full_deposit" if deposit else "crowded_board"}
    try:
        run = fixed.route_from_parking(profile, source, target, inventory, alternatives)
    except MotionError as error:
        return {**row, "nominal_error": str(error), "checks": []}
    return {**row, "checks": [replay(profile, run, *axes) for axes in PERTURBATIONS]}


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
    if profile.printed_frame is None:
        parser.error("È richiesto un profilo Overhead stampato.")
    slots = screen(profile)["limits"]["deposits"]["outermost_sites"]
    board = product(("d4", "h8"), ("b2", "g7"), (chess.QUEEN, chess.KING))
    deposits = [(a, b, chess.QUEEN) for site in slots for a, b in (("d4", site), (site, "d4"))]
    tasks = {f"{a}-{b}-{chess.piece_name(kind)}": (profile, a, b, kind, args.alternatives)
             for a, b, kind in (*board, *deposits)}
    sources = (Path(__file__), Path(fixed.__file__), Path(yaw.__file__),
               Path(__file__).with_name("check_printed_mount_yaw.py"))
    scope = {
        "profile_sha256": sha256(source).hexdigest(),
        "source_sha256": {file.name: sha256(file.read_bytes()).hexdigest() for file in sources},
        "perturbations_tilt_azimuth_height": PERTURBATIONS,
        "alternatives": args.alternatives,
        "position_tolerance_mm": profile.position_tolerance_mm,
        "grip_tolerance_deg": profile.grip_tilt_deg,
        "piece_interpretation": "Conditional ideal inventory transitions for sampled collision tests.",
    }
    results = _campaign_results(scope, tasks, check_route, lambda row: row["key"], args.workers, args.checkpoints)
    write_json(args.out, {**scope, "routes": [results[key] for key in tasks]})


if __name__ == "__main__":
    main()
