"""Reproduce four representative Phase 4C failures and compare four bounded checks."""
from __future__ import annotations

import argparse
from dataclasses import replace
from inspect import getclosurevars
import json
from math import cos, degrees, dist, hypot, radians, sin, sqrt
from pathlib import Path
from threading import Event, Timer

import chess

from robochess.articulated import ArticulatedRun, MAX_INCREMENT, TrajectoryError, obstacle_check
from robochess.game import write_json
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.motion import Step, transfer_plan
from robochess.robotics.lateral import lateral_profile
from robochess.teach import TeachController
from scripts.check_lateral_500 import CASES, OUTPUT as HISTORICAL, static_checks

OUTPUT = HISTORICAL.with_name("DIAGNOSI.json")
LIMIT_SECONDS = 12
CASE_INDEXES = (0, 3, 5, 7)


def frame(error, name):
    head = error.__traceback__
    while head:
        if head.tb_frame.f_code.co_name == name:
            return head.tb_frame.f_locals
        head = head.tb_next
    return {}


def reasons(profile, world, pose, site):
    """Split the existing collision predicate using its own component checks."""
    clear = obstacle_check(profile, world)
    if clear(pose, site):
        return []
    parts = getclosurevars(clear).nonlocals
    all_sites = parts["all_sites"]
    mask = parts["excluded"].get(site, all_sites)
    starts = pose.origins[1:-1]
    ends = (*pose.origins[2:-1], tuple(a+.55*(b-a) for a, b in zip(starts[-1], pose.tcp)))
    causes = []
    for i, (start, end, radius) in enumerate(zip(starts, ends, profile.arm.link_radii)):
        if parts["near_surface"](start, end, radius):
            causes.append(f"link {i+1} / superficie")
        if parts["touches_base"](start, end, radius) and i:
            causes.append(f"link {i+1} / base")
        for key in world:
            if parts["touches_pieces"](start, end, radius, ~parts["excluded"][key]):
                causes.append(f"link {i+1} / pezzo {key}")
    tool = profile.tool_radius_mm + profile.clearance_mm
    jaw = profile.arm.jaw_thickness_mm/2
    for key in world:
        if key == site:
            continue
        selected = ~parts["excluded"][key] & mask
        if parts["touches_pieces"](pose.tcp, pose.tcp, tool, selected, vertical_radius=profile.clearance_mm):
            causes.append(f"TCP / pezzo {key}")
        if any(parts["touches_pieces"](a, b, jaw+profile.clearance_mm, selected) for a, b in pose.jaws):
            causes.append(f"ganascia / pezzo {key}")
    if any(parts["near_surface"](a, b, jaw) for a, b in pose.jaws):
        causes.append("ganascia / superficie")
    if any(parts["touches_base"](a, b, jaw) for a, b in pose.jaws):
        causes.append("ganascia / base")
    return causes or ["autocollisione o limite dello spazio di lavoro"]


def held_geometry(profile, world, pose, site, piece):
    radius = profile.radii[piece.piece_type-1]
    grip = profile.grip_heights[piece.piece_type-1]
    axis = tuple((tip-wrist)/profile.arm.tcp for tip, wrist in zip(pose.tcp, pose.origins[-2]))
    bottom = tuple(tip+grip*direction for tip, direction in zip(pose.tcp, axis))
    top = tuple(tip-(profile.heights[piece.piece_type-1]-grip)*direction
                for tip, direction in zip(pose.tcp, axis))
    rim_z = bottom[2] - radius*hypot(*axis[:2])
    gaps = {}
    delta = (top[0]-bottom[0], top[1]-bottom[1])
    length_squared = sum(value**2 for value in delta)
    for location, other in world.items():
        point = profile.site_xyz(location)
        fraction = (sum((a-b)*d for a, b, d in zip(point[:2], bottom[:2], delta))/length_squared
                    if length_squared else 0.)
        near = tuple(a+d*max(0., min(fraction, 1.)) for a, d in zip(bottom[:2], delta))
        gaps[location] = dist(near, point[:2])-radius-profile.radii[other.piece_type-1]-profile.clearance_mm
    surface = profile.site_xyz(site)[2]
    return dict(tool_axis=axis, bottom_center_mm=bottom, crown_center_mm=top, rim_z_mm=rim_z,
                support_z_mm=surface, rim_penetration_mm=max(0., surface-rim_z),
                projected_piece_gap_including_margin_mm=gaps)


def pose_data(model, pose):
    limit_margins = [degrees(min(angle-lo, hi-angle))
                     for angle, (lo, hi) in zip(pose.joints, model.geometry.limits)]
    return dict(tcp_mm=pose.tcp, joints_deg=tuple(map(degrees, pose.joints)), tilt_deg=degrees(pose.tilt),
                joint_margins_deg=limit_margins, singularity_index=model.singularity_margin(pose))


def failure_snapshot(profile, model, error):
    current = frame(error, "__init__")
    world = current.get("inventory", {})
    step = error.step
    result = dict(phase=step.label if step else None, at_mm=error.target,
                  constraints=error.constraints, message=str(error))
    if step is not None and step.kind == "pick" and current.get("held") is not None:
        held, pose = current["held"], current["pose"]
        result.update(pose=pose_data(model, pose), piece_site_mm=profile.site_xyz(step.site),
                      before_carry_collision=reasons(profile, world, pose, step.site),
                      removed_from_inventory=step.site not in world,
                      held=held_geometry(profile, world, pose, step.site, held))
    move = frame(error.__cause__, "_move")
    if step is not None and move and move.get("beam"):
        previous = move["beam"][0][1]
        target = move["target"]
        window = move["pitch_window"](target[2])
        options = model.solutions(target, grip=previous.joints[5], roll=previous.joints[4], pitch_window=window)
        nearest = min(options, key=lambda q: dist(previous.joints[:5], q[:5]), default=None)
        result.update(previous=pose_data(model, previous), pitch_window_deg=degrees(window), ik_options=len(options))
        if nearest is not None:
            pose = model.forward(nearest)
            delta = [degrees(b-a) for a, b in zip(previous.joints, nearest)]
            result.update(nearest=pose_data(model, pose), joint_delta_deg=delta,
                          jump_norm_rad=dist(previous.joints[:5], nearest[:5]), maximum_jump_rad=MAX_INCREMENT,
                          nearest_pose_collisions=reasons(profile, world, pose, step.site))
    return result


def teach_waypoint(profile):
    teacher = TeachController(Path(".local/lateral-diagnostic-teach"))
    robot = teacher.bind(profile)
    robot.set_static_pose((510., 320., profile.safe_z))
    teacher.dispatch("record", {"site": "C1", "stage": "lift"})
    sample = teacher.draft.poses[teacher.key]
    robot.set_static_pose(profile.home_xyz)
    try:
        preview = teacher.dispatch("preview", {})
    except MotionError as error:
        preview = str(error)
    return sample.xyz_mm, preview


def attempt(profile, case, *, guided):
    source, destination, piece, neighbors = case
    world = {key: chess.Piece.from_symbol(value) for key, value in {**neighbors, source: piece}.items()}
    model = ArmModel.from_profile(profile)
    start = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                          is_clear=obstacle_check(profile, world))
    plan = transfer_plan(profile, profile.home_xyz, world, [(source, destination)])
    data = dict(source=source, destination=destination, piece=piece, neighbors=neighbors)
    if guided:
        waypoint, preview = teach_waypoint(profile)
        end = next(i for i, step in enumerate(plan.steps) if step.kind == "place")
        i = end-2
        if plan.steps[i].site or plan.steps[i].kind != "move":
            raise RuntimeError("Il punto Teach richiede un tratto di transito verso la destinazione.")
        q = (*waypoint[:2], profile.safe_z)  # Snap FK roundoff at the exact cruise altitude.
        plan = replace(plan, steps=(*plan.steps[:i], Step("move", q, "Punto intermedio Teach"), *plan.steps[i:]))
        data.update(taught_tcp_mm=q, teach_empty_preview=preview)
    stopped = Event()
    timer = Timer(LIMIT_SECONDS, stopped.set)
    timer.start()
    try:
        run = ArticulatedRun(profile, plan, start, stopped)
        expected = world.copy()
        expected[destination] = expected.pop(source)
        assert dict(run.plan.final_inventory) == expected
        pick_index = next(i for i, step in enumerate(plan.steps) if step.kind == "pick")
        pick = plan.steps[pick_index]
        lift = plan.steps[pick_index+1]
        pose = model.forward(run.samples[id(pick)][-1])
        first_lift = model.forward(run.samples[id(lift)][1])
        data.update(status="verified", samples=sum(map(len, run.samples.values())),
                    pick=pose_data(model, pose), first_lift=pose_data(model, first_lift),
                    at_pick=held_geometry(profile, {key: value for key, value in world.items() if key != source},
                                          pose, source, pick.piece))
    except TrajectoryError as error:
        data.update(status="timeout" if stopped.is_set() else "blocked",
                    failure=failure_snapshot(profile, model, error))
    except MotionError as error:
        if not stopped.is_set():
            raise
        data.update(status="timeout", failure={"message": str(error)})
    finally:
        timer.cancel()
        timer.join()
    print(f"{source} → {destination} · {data['status']} {data.get('failure', {}).get('phase', '')}", flush=True)
    return data


def reach_probe(profile, site, kind):
    model = ArmModel.from_profile(profile)
    geometry = profile.arm
    target = profile.grip_target(site, kind)
    radial = dist(target[:2], profile.arm_origin[:2])
    up = target[2]-profile.arm_origin[2]-geometry.base_height-geometry.shoulder_offset
    links = hypot(*geometry.upper)+geometry.forearm
    window = radians(profile.grip_tilt_deg)
    length, eccentricity = geometry.wrist[0]+geometry.tcp, abs(geometry.wrist[1])
    # Independent extrema give an upper bound even without a discrete IK search.
    max_out = length*sin(window) + eccentricity*cos(window)
    lowest = -hypot(length, eccentricity)
    highest = -length*cos(window) + eccentricity*sin(window)
    vertical_gap = max(0., lowest-up, up-highest)
    envelope = max_out+sqrt(max(0., links**2-vertical_gap**2))
    clear = obstacle_check(profile, {site: chess.Piece(kind, chess.WHITE)})
    angles = model.solutions(target, pitch_window=window)
    vertical = model.solutions(target, pitch_window=0.)
    return dict(site=site, piece=chess.piece_symbol(kind), target_mm=target, distance_mm=radial,
                any_height_horizontal_ceiling_mm=links+max_out,
                extension_ceiling_at_height_mm=envelope, extension_excess_mm=radial-envelope,
                ik_with_joint_limits=len(angles), ik_without_contact_tilt_limit=len(model.solutions(target)),
                vertical_ik=len(vertical), open_collision_free=sum(clear(model.forward(q), site) for q in angles),
                singularity_index_best=max((model.singularity_margin(model.forward(q)) for q in angles),
                                           default=None))


def extra_evidence(evidence):
    evidence["baseline_commit"] = "2d8b141"
    profile = lateral_profile()
    sites = ("a4", "a8", "b4", "c4", "c5", "d4")
    evidence["far_column_probes"] = [reach_probe(profile, site, kind) for site in sites
                                     for kind in (chess.PAWN, chess.KING)]
    different = lateral_profile(50., 9.)
    sentinels = (*sites, "C1", "C16")
    evidence["riser_9mm_static_only"] = {
        "sites": sentinels,
        "nominal": static_checks(profile, sentinels, screen=True),
        "riser": static_checks(different, sentinels, screen=True),
    }

    model = ArmModel.from_profile(profile)
    pawn = chess.Piece(chess.PAWN, chess.WHITE)
    lift = evidence["dopo"][0]
    lift_pose = model.forward(tuple(map(radians, lift["first_lift"]["joints_deg"])))
    lift["first_lift_held"] = held_geometry(profile, {"g2": pawn, "g3": chess.Piece(chess.PAWN, chess.BLACK)},
                                           lift_pose, "h2", pawn)
    descent = evidence["dopo"][1]["failure"]["nearest"]
    pose = model.forward(tuple(map(radians, descent["joints_deg"])))
    a = pose.origins[-2]
    end = tuple(start+.55*(tip-start) for start, tip in zip(a, pose.tcp))
    radius = profile.arm.link_radii[-1]
    king = chess.Piece(chess.KING, chess.WHITE)
    surface = profile.site_xyz("c5")
    vertical_margin = min(a[2], end[2])-radius-(surface[2]+profile.heights[chess.KING-1])
    descent["link_5_vs_king"] = dict(near_tip_end_mm=end, link_radius_mm=radius,
                                    vertical_margin_below_crown_mm=vertical_margin,
                                    endpoint_horizontal_gap_mm=dist(end[:2], surface[:2])-radius
                                    -profile.radii[chess.KING-1],
                                    candidate_clear_with_king=obstacle_check(profile, {"c5": king})(pose, "c5"),
                                    candidate_clear_without_king=obstacle_check(profile, {})(pose, "c5"))

    deposit = evidence["dopo"][3]["failure"]
    previous = tuple(map(radians, deposit["previous"]["joints_deg"]))
    piece = chess.Piece(chess.BISHOP, chess.WHITE)
    obstacles = {"C0": pawn, "C2": chess.Piece(chess.KNIGHT, chess.WHITE)}
    clear = obstacle_check(profile, obstacles)
    closed = model.grip_angle(2*profile.radii[chess.BISHOP-1])
    end_options = model.solutions(profile.grip_target("C1", chess.BISHOP),
                                  grip=closed, roll=previous[4], pitch_window=radians(15.))
    viable = [q for q in end_options if clear(model.forward(q), "C1", piece)]
    jumps = [dist(q[:5], previous[:5]) for q in viable]
    deposit["loaded_endpoint_options"] = len(viable)
    deposit["loaded_endpoint_minimum_jump_rad"] = min(jumps, default=None)
    drop = evidence["dopo"][2]["failure"]["nearest"]
    load = chess.Piece(chess.QUEEN, chess.BLACK)
    pose = model.forward(tuple(map(radians, drop["joints_deg"])))
    world = {"b8": chess.Piece(chess.KNIGHT, chess.BLACK), "a7": chess.Piece(chess.PAWN, chess.BLACK)}
    drop["clear_with_load"] = obstacle_check(profile, world)(pose, "a8", load)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prima", "dopo", "statica"))
    args = parser.parse_args()
    evidence = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    if args.stage == "statica":
        if len(evidence.get("dopo", ())) != len(CASE_INDEXES):
            parser.error("Servono tutti i riscontri della seconda serie.")
        extra_evidence(evidence)
        write_json(OUTPUT, evidence)
        return
    if args.stage in evidence or (args.stage == "dopo" and "prima" not in evidence):
        parser.error("Eseguire ciascuna serie una sola volta, prima e dopo la correzione.")
    if (args.stage == "prima") == hasattr(ArticulatedRun, "_pickup_clearance"):
        parser.error("La serie iniziale richiede il pianificatore 4C e la seconda il pianificatore corretto.")
    if not evidence:
        historical = json.loads(HISTORICAL.read_text(encoding="utf-8"))
        evidence = {"historical": [{"source": entry["source"], "destination": entry["destination"],
                                    "phase": entry.get("stage"), "constraints": entry.get("constraints"),
                                    "status": entry["status"]} for entry in historical["transfers"]],
                    "limit_seconds_per_attempt": LIMIT_SECONDS}
    evidence[args.stage] = []
    for index in CASE_INDEXES:
        evidence[args.stage].append(attempt(lateral_profile(), CASES[index], guided=args.stage == "dopo" and index == 7))
        write_json(OUTPUT, evidence)


if __name__ == "__main__":
    main()
