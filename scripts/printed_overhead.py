"""Esportazione e analisi riproducibili del telaio Overhead stampato."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from itertools import product
from pathlib import Path

import chess

from robochess.articulated import obstacle_check
from robochess.game import write_json
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.reachability import check_cell, check_deposit, survey
from robochess.robotics.overhead import camera_visibility, printed_profile
from robochess.robotics.printed_cad import export_project, layout_summary
from robochess.robotics.printed_frame import Frame


def full_site(task):
    frame, site, alternatives = task
    p = printed_profile(frame)
    model = ArmModel.from_profile(p)
    if site in chess.SQUARE_NAMES:
        sq = chess.parse_square(site)
        col, row = chess.square_file(sq), chess.square_rank(sq)
        goal = chess.square_name(chess.square(7 if col < 4 else 0, 7 if row < 4 else 0))
        return check_cell(p,model,site,goal,max_alternatives=alternatives)
    return check_deposit(p,model,site,max_alternatives=alternatives)


def deposit_from(task):
    frame, slot, anchor, alternatives = task
    profile = printed_profile(frame)
    return check_deposit(profile, ArmModel.from_profile(profile), slot,
                         max_alternatives=alternatives, board_site=anchor)


def empty_deposit_contacts(frame):
    """Verify vertical contact with a queen at rest and in the closed gripper."""
    profile = printed_profile(frame)
    model = ArmModel.from_profile(profile)
    queen = chess.Piece(chess.QUEEN,chess.WHITE)
    kind = queen.piece_type-1
    opened = profile.arm.limits[5][0]
    closed = model.grip_angle(2*profile.radii[kind])
    carry_clear = obstacle_check(profile,{})
    slots = []
    for site in profile.deposit_sites:
        x,y,z = profile.site_xyz(site)
        target = (x,y,z+profile.grip_heights[kind])
        pick_clear = obstacle_check(profile,{site:queen})
        pick = sum(pick_clear(model.forward(joints),site) for joints in
                   model.solutions(target,grip=opened,pitch_window=0.))
        place = sum(carry_clear(model.forward(joints),site,queen) for joints in
                    model.solutions(target,grip=closed,pitch_window=0.))
        slots.append({"site":site,"plane_mm":(x,y,z),"pick_solutions":pick,"place_solutions":place})
    return {"geometry":asdict(frame),"slots":slots}


def elevated_deposit_screen(frame):
    rows = []
    for height,deck,distance,y in product((550.,562.5,567.5,575.),(0.,25.,50.,75.,100.,125.),
                                          (20.,27.,40.),(150.,172.,190.)):
        candidate = replace(frame,height=height,tray_z=deck,tray_distance=distance,tray_y=y)
        result = empty_deposit_contacts(candidate)
        sites = [slot["site"] for slot in result["slots"] if slot["pick_solutions"] and slot["place_solutions"]]
        rows.append({"height_mm":height,"deck_mm":deck,"distance_mm":distance,"first_y_mm":y,
                     "contact_sites":sites})
    return {"reference":asdict(frame),"cases":rows}


def deposit_anchors(frame, pool, alternatives):
    slots = ("C0", "C7", "C21", "C29")
    anchors = ("a1", "a8", "h1", "h8", "e4", "d4")
    pairs = [(anchor, slot) for anchor in anchors for slot in slots]
    checks = pool.map(deposit_from, ((frame, slot, anchor, alternatives) for anchor, slot in pairs))
    return {"geometry": asdict(frame), "alternatives": alternatives,
            "results": [{"anchor": anchor, "slot": slot, "result": asdict(result)}
                        for (anchor, slot), result in zip(pairs, checks, strict=True)]}


def tray_layouts(frame, pool, alternatives):
    """Compare deposit envelopes by moving the same two CAD trays."""
    sites = ("C0", "C7", "C21", "C29")
    candidates = [replace(frame, tray_distance=distance, tray_z=height)
                  for distance in (20., 40., 60.) for height in (0., 17.5, 35.)]
    checks = iter(pool.map(full_site, ((candidate, site, alternatives)
                                      for candidate in candidates for site in sites)))
    results = []
    for candidate in candidates:
        deposits = [asdict(next(checks)) for _ in sites]
        directions = [direction for deposit in deposits
                      for _, out, back in deposit["deposit_checks"] for direction in (out, back)]
        results.append({"distance_mm": candidate.tray_distance, "height_mm": candidate.tray_z,
                        "checks": len(directions), "successful_directions": sum(directions),
                        "complete_slots": sum(d["transfer"] and d["recoverable"] for d in deposits),
                        "deposits": deposits})
    return {"geometry": asdict(frame), "alternatives": alternatives, "layouts": results}


def measure(task, full_results=None):
    frame, complete, alternatives = task
    p = printed_profile(frame)
    model = ArmModel.from_profile(p)
    try:
        parked = model.inverse(p.home_xyz, is_clear=obstacle_check(p,{}))
    except MotionError:
        visibility = None
    else:
        visibility = camera_visibility(p,parked,frame.camera)
    if complete:
        if full_results is None:
            check = survey(p, max_alternatives=alternatives)
            cells, deposits = check.cells, check.deposits
        else:
            cells, deposits = full_results[:64], full_results[64:]
    else:
        corners = {chess.A1:chess.H8, chess.H8:chess.A1, chess.D4:chess.H8,
                   chess.E5:chess.A1, chess.E2:chess.H8, chess.D7:chess.A1}
        cells = [check_cell(p,model,chess.square_name(i),
                            chess.square_name(corners[i]) if i in corners else "",
                            move_check=i in corners,max_alternatives=alternatives) for i in chess.SQUARES]
        deposits = [check_deposit(p,model,s,max_alternatives=alternatives) for s in ("C0","C7","C21","C29")]
    static = [c for c in cells if c.static == 6]
    return {"geometry":asdict(frame),"complete":complete,"alternatives":alternatives,
            "static":len(static),"central_static":sum(c.site in ("d4","d5","e4","e5") for c in static),
            "minimum_static_joint_deg":min((c.margin_deg for c in static),default=None),
            "minimum_static_condition":min((c.conditioning for c in static),default=None),
            "static_robust":sum(c.robust for c in static),"park_visibility":visibility,
            "tested_transfer_sites":len(cells) if complete else len(corners),
            "complete_transfer_sites":sum(c.transfer for c in cells),
            "slots_tested":len(deposits),"slots_both":sum(d.transfer and d.recoverable for d in deposits),
            "cells":[asdict(c) for c in cells],"deposits":[asdict(d) for d in deposits]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation",choices=("export","heights","full","structure","sensitivity","trays","anchors",
                                         "deposit-contacts","deposit-elevations","deposits"))
    cli.add_argument("--config",type=Path)
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--height",type=float,action="append")
    cli.add_argument("--alternatives",type=int,default=0)
    cli.add_argument("--workers",type=int,default=4)
    cli.add_argument("--anchor",choices=chess.SQUARE_NAMES,default="d4")
    args=cli.parse_args()
    frame=Frame(**json.loads(args.config.read_text(encoding="utf-8"))) if args.config else Frame()
    if args.operation=="export":
        print(json.dumps(export_project(frame,args.out),ensure_ascii=False,indent=2))
    elif args.operation=="structure":
        write_json(args.out,layout_summary(frame))
    elif args.operation=="trays":
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            write_json(args.out, tray_layouts(frame, pool, args.alternatives))
    elif args.operation=="anchors":
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            write_json(args.out, deposit_anchors(frame, pool, args.alternatives))
    elif args.operation=="deposit-contacts":
        write_json(args.out,empty_deposit_contacts(frame))
    elif args.operation=="deposit-elevations":
        write_json(args.out,elevated_deposit_screen(frame))
    elif args.operation=="deposits":
        sites = printed_profile(frame).deposit_sites
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            results = pool.map(deposit_from,((frame,site,args.anchor,args.alternatives) for site in sites))
            write_json(args.out,{"geometry":asdict(frame),"anchor":args.anchor,"alternatives":args.alternatives,
                                 "slots":[asdict(result) for result in results]})
    else:
        heights=args.height or ([frame.height] if args.operation=="full" else list(range(250,601,25)))
        tasks=[(replace(frame,height=h,camera_z=h+100.),args.operation=="full",args.alternatives) for h in heights]
        if args.operation == "sensitivity":
            tasks=[(replace(frame,offset_x=x,offset_y=y),False,args.alternatives)
                   for x,y in ((-5.,0.),(5.,0.),(0.,-5.),(0.,5.))]
        args.out.mkdir(parents=True,exist_ok=True)
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            if args.operation=="full":
                results = (measure(task,list(pool.map(full_site,((task[0],site,task[2])
                           for site in (*chess.SQUARE_NAMES,*printed_profile(task[0]).deposit_sites)))))
                           for task in tasks)
            else:
                results = pool.map(measure,tasks)
            for result in results:
                h=result["geometry"]["height"]
                g=result["geometry"]
                tag = f"H{h:g}" if args.operation!="sensitivity" else f"X{g['offset_x']:+g}-Y{g['offset_y']:+g}"
                write_json(args.out/f"{tag}.json",result)
                print(h,result["static"],result["complete_transfer_sites"],result["slots_both"],flush=True)


if __name__=="__main__":
    main()
