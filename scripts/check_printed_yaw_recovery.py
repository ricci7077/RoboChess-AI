"""Ripianifica i casi Overhead falliti quando lo scostamento è noto al modello."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from scripts import check_printed_mount_error as fixed
from scripts import check_printed_yaw_routes as yaw_routes
from scripts.printed_overhead import _campaign_results


def recover(task):
    key, profile, route, case, alternatives = task
    source,target = route["source"],route["target"]
    kind = chess.PIECE_NAMES.index(route["piece"])
    dx,dy = case["offset_xy_mm"]
    configured = fixed.displaced_profile(profile,dx,dy,case["yaw_deg"])
    inventory,_ = yaw_routes.route_inventory(configured,source,target,kind)
    evidence = {"key":key,"route":route["key"],"scene":route["scene"],"yaw_deg":case["yaw_deg"],
                "offset_xy_mm":[dx,dy],"prior_collision":case["conditional_collision"],
                "prior_contacts_in_tolerance":all(c["in_position"] for c in case["contacts"])}
    try:
        run = fixed.route_from_parking(configured,source,target,inventory,alternatives)
        verified = fixed.replay(configured,run,0.,0.)
    except MotionError as error:
        return {**evidence,"recovered":False,"cause":str(error)}
    return {**evidence,"recovered":verified["conditional_collision"] is None
            and all(c["in_position"] for c in verified["contacts"]),
            "new_used_alternative":run.used_alternative,"verification":verified}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--replays",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--checkpoints",type=Path)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--alternatives",type=int,default=5)
    args = parser.parse_args()
    profile_bytes = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(profile_bytes))
    raw = args.replays.read_bytes()
    previous = json.loads(raw)
    signature = sha256(profile_bytes).hexdigest()
    if profile.printed_frame is None or previous["profile_sha256"]!=signature:
        parser.error("Il profilo e il rapporto di rigioco devono riferirsi allo stesso Overhead.")
    failed = [(index,route,case) for route in previous["routes"] for index,case in enumerate(route["checks"])
              if case["conditional_collision"] is not None or not all(c["in_position"] for c in case["contacts"])]
    if not failed:
        parser.error("Il rapporto fornito non contiene casi da ripianificare.")
    failed.sort(key=lambda item:(item[1]["scene"]!="full_deposit", bool(any(item[2]["offset_xy_mm"])),
                                  abs(item[2]["yaw_deg"])))
    tasks = {}
    for index,route,case in failed:
        key = f"{route['key']}-{index:02d}"
        tasks[key] = (key,profile,route,case,args.alternatives)
    scope = {"profile_sha256":signature,"replays_sha256":sha256(raw).hexdigest(),
             "alternatives":args.alternatives,"scope":"replan each fixed-replay failure with the known virtual base transform",
             "source_sha256":{p.name:sha256(p.read_bytes()).hexdigest()
                              for p in (Path(__file__),Path(fixed.__file__),Path(yaw_routes.__file__))}}
    results = _campaign_results(scope,tasks,recover,lambda row:row.get("key"),args.workers,args.checkpoints)
    rows = [results[key] for key in tasks]
    write_json(args.out,{**scope,"tried":len(rows),"recovered":sum(row["recovered"] for row in rows),"cases":rows})


if __name__ == "__main__":
    main()
