"""Rigioca traiettorie Overhead fisse con errori orizzontali della base."""
from __future__ import annotations

import argparse
from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
from math import ceil, dist
from pathlib import Path

import chess

from robochess.articulated import INTERPOLATION_INCREMENT, obstacle_check, plan_route
from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel
from robochess.motion import _grip, transfer_plan
from robochess.reachability import _neighbors
from robochess.robotics.overhead import printed_profile
from scripts.printed_overhead import _campaign_results


OFFSETS = ((0.,0.), *((d,0.) for d in (-1.,1.,-2.,2.,-5.,5.)),
           *((0.,d) for d in (-1.,1.,-2.,2.,-5.,5.)), *product((-1.,1.),repeat=2))


def joint_samples(joints, move):
    yield joints[0]
    for first,last in zip(joints,joints[1:]):
        delta = tuple(b-a for a,b in zip(first,last,strict=True))
        count = max(2 if move else 1,ceil(max(map(abs,delta))/INTERPOLATION_INCREMENT))
        for step in range(1,count+1):
            yield tuple(a+d*step/count for a,d in zip(first,delta,strict=True))


def displaced_profile(profile, dx, dy, yaw_deg):
    geometry = profile.printed_frame
    shifted = replace(geometry,offset_x=geometry.offset_x+dx,offset_y=geometry.offset_y+dy,
                      arm_yaw_deg=profile.arm_yaw_deg+yaw_deg)
    return replace(profile,printed_frame=shifted,arm_origin=printed_profile(shifted).arm_origin,
                   arm_yaw_deg=shifted.arm_yaw_deg)


def replay(profile, run, dx, dy, *, yaw_deg=0.):
    """Keep the joint commands and the board fixed, moving only the robot base."""
    altered = displaced_profile(profile,dx,dy,yaw_deg)
    model = ArmModel.from_profile(altered)
    return {"offset_xy_mm":[dx,dy],
            **replay_sequence(profile,run,model.forward,lambda scene: obstacle_check(altered,scene))}


def replay_sequence(profile, run, forward, make_collision_check):
    inventory = dict(run.plan.start_inventory)
    held = None
    clear = make_collision_check(inventory)
    collision = None
    contacts = []
    checked = 0
    for step in run.plan.steps:
        joints = run.samples[id(step)]
        move = step.kind=="move"
        if collision is None:
            for angles in joint_samples(joints,move):
                pose = forward(angles)
                checked += 1
                if not clear(pose,step.site,held):
                    collision = {"phase":step.label,"tcp_mm":pose.tcp,"scene":"before_update"}
                    break
        if move:
            continue
        pose = forward(joints[-1])
        error = dist(pose.tcp,step.target)
        contacts.append({"site":step.site,"action":step.kind,"error_mm":round(error,8),
                         "in_position":error<=profile.position_tolerance_mm+1e-8})
        # An ideal contact transition lets us inspect removal/deposition independently of placement error.
        held = _grip(inventory,held,step)
        clear = make_collision_check(inventory)
        if collision is None:
            checked += 1
            if not clear(pose,step.site):
                collision = {"phase":step.label,"tcp_mm":pose.tcp,"scene":"after_update"}
    return {"contacts":contacts,"conditional_collision":collision,
            "pose_samples_checked":checked}


def board_inventory(profile, source, target, kind):
    piece = chess.Piece(kind,chess.WHITE)
    inventory = _neighbors(source,profile) | {source:piece}
    inventory.update({site:p for site,p in _neighbors(target,profile).items() if site!=source})
    inventory.pop(target,None)
    return inventory


def route_from_parking(profile, source, target, inventory, alternatives):
    model = ArmModel.from_profile(profile)
    start = model.inverse(profile.home_xyz,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,inventory))
    nominal = transfer_plan(profile,profile.home_xyz,inventory,[(source,target)])
    return plan_route(profile,nominal,start,max_alternatives=alternatives)


def check_route(task):
    profile,source,target,kind,alternatives = task
    inventory = board_inventory(profile,source,target,kind)
    name = f"{source}-{target}-{chess.piece_name(kind)}"
    try:
        run = route_from_parking(profile,source,target,inventory,alternatives)
    except MotionError as error:
        return {"key":name,"nominal_error":str(error),"checks":[]}
    return {"key":name,"nominal_used_alternative":run.used_alternative,
            "checks":[replay(profile,run,dx,dy) for dx,dy in OFFSETS]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--checkpoints",type=Path)
    parser.add_argument("--workers",type=int,default=2)
    parser.add_argument("--alternatives",type=int,default=5)
    parser.add_argument("--square",action="append",choices=chess.SQUARE_NAMES)
    parser.add_argument("--destination",action="append",choices=chess.SQUARE_NAMES)
    args = parser.parse_args()
    profile_source = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(profile_source))
    if profile.printed_frame is None:
        parser.error("È richiesto un profilo Overhead stampato.")
    origin = profile.printed_frame
    if any(max(abs(origin.offset_x+dx),abs(origin.offset_y+dy))>30. for dx,dy in OFFSETS):
        parser.error("Gli scostamenti superano l'intervallo del profilo Overhead.")
    pairs = product(args.square or ("d4","h8"),args.destination or ("b2","g7"))
    tasks = {f"{a}-{b}-{chess.piece_name(k)}":(profile,a,b,k,args.alternatives)
             for a,b in pairs if a!=b for k in chess.PIECE_TYPES}
    if not tasks:
        parser.error("Specificare almeno una coppia distinta.")
    scope = {"scenario":"fixed joint replay from parking, crowded board", "profile_sha256":sha256(profile_source).hexdigest(),
             "script_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),"offsets_xy_mm":OFFSETS,
             "piece_interpretation":"conditional ideal inventory transitions for sampled collision tests",
             "position_tolerance_mm":profile.position_tolerance_mm,"alternatives":args.alternatives}
    results = _campaign_results(scope,tasks,check_route,lambda row:row.get("key"),args.workers,args.checkpoints)
    per_offset = []
    for index,offset in enumerate(OFFSETS):
        checks = [r["checks"][index] for r in results.values() if r["checks"]]
        positioned = [c for c in checks if all(p["in_position"] for p in c["contacts"])]
        per_offset.append({"offset_xy_mm":offset,"replayed":len(checks),"both_contacts_in_tolerance":len(positioned),
                           "conditional_collision_free":sum(c["conditional_collision"] is None for c in checks),
                           "in_tolerance_and_collision_free":sum(c["conditional_collision"] is None for c in positioned)})
    write_json(args.out,{**scope,"nominal_routes":len(tasks),"summary":per_offset,
                         "routes":[results[key] for key in tasks]})


if __name__=="__main__":
    main()
