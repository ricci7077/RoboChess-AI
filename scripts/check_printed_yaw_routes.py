"""Verifica percorsi Overhead registrati con imbardata ignota della base."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.reachability import DEPOSIT_OCCUPANCY, _deposit_scenes
from scripts import check_printed_mount_error as fixed
from scripts.check_printed_mount_yaw import screen
from scripts.printed_overhead import _campaign_results


PERTURBATIONS = ((0.,0.,0.), *((yaw,0.,0.) for yaw in (-.5,-.25,.25,.5)),
                 *((yaw,dx,dy) for yaw,(dx,dy) in product((-.25,.25),
                    ((-.5,0.),(.5,0.),(0.,-.5),(0.,.5)))))


def route_inventory(profile, source, target, kind):
    deposit = next((site for site in (source,target) if site in profile.deposit_sites),None)
    if deposit:
        piece, scenes = _deposit_scenes(profile,deposit,kind)
        inventory = scenes[DEPOSIT_OCCUPANCY["full"]] | {source:piece}
    else:
        inventory = fixed.board_inventory(profile,source,target,kind)
    return inventory,deposit


def check_route(task):
    profile, source, target, kind, alternatives = task
    inventory,deposit = route_inventory(profile,source,target,kind)
    evidence = {"key":f"{source}-{target}-{chess.piece_name(kind)}","source":source,"target":target,
                "piece":chess.piece_name(kind),"scene":"full_deposit" if deposit else "crowded_board",
                "other_pieces":len(inventory)-1}
    try:
        run = fixed.route_from_parking(profile,source,target,inventory,alternatives)
    except MotionError as error:
        return {**evidence,"nominal_error":str(error),"checks":[]}
    checks = [{"yaw_deg":yaw,**fixed.replay(profile,run,dx,dy,yaw_deg=yaw)}
              for yaw,dx,dy in PERTURBATIONS]
    return {**evidence,"nominal_used_alternative":run.used_alternative,"checks":checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--checkpoints",type=Path)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--alternatives",type=int,default=5)
    args = parser.parse_args()
    source = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(source))
    if profile.printed_frame is None:
        parser.error("È richiesto un profilo Overhead stampato.")
    if max(abs(profile.printed_frame.offset_x),abs(profile.printed_frame.offset_y))>29.5:
        parser.error("Gli scostamenti superano l'intervallo del profilo Overhead.")
    slots = screen(profile)["limits"]["deposits"]["outermost_sites"]
    board = [(a,b,k) for a,b,k in product(("d4","h8"),("b2","g7"),(chess.QUEEN,chess.KING))]
    deposits = [(a,b,chess.QUEEN) for site in slots for a,b in (("d4",site),(site,"d4"))]
    tasks = {f"{a}-{b}-{chess.piece_name(k)}":(profile,a,b,k,args.alternatives) for a,b,k in (*board,*deposits)}
    scope = {"profile_sha256":sha256(source).hexdigest(),"alternatives":args.alternatives,
             "source_sha256":{p.name:sha256(p.read_bytes()).hexdigest()
                              for p in (Path(__file__),Path(fixed.__file__),Path(__file__).with_name("check_printed_mount_yaw.py"))},
             "perturbations_yaw_xy":PERTURBATIONS,"positions_in_tolerance_mm":profile.position_tolerance_mm,
             "piece_interpretation":"conditional ideal inventory transitions for sampled collision tests"}
    results = _campaign_results(scope,tasks,check_route,lambda row:row.get("key"),args.workers,args.checkpoints)
    rows = [results[key] for key in tasks]
    write_json(args.out,{**scope,"routes":rows})


if __name__ == "__main__":
    main()
