"""Esportazione e analisi riproducibili del telaio Overhead stampato."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
from hashlib import sha256
import json
from itertools import product
from math import ceil, dist, pi, radians
from pathlib import Path
import sys

import chess
import numpy as np

from robochess.articulated import INTERPOLATION_INCREMENT, JointRun, obstacle_check, plan_route
from robochess.game import write_json
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.motion import _clear_segment, _grip, transfer_plan
from robochess.reachability import DEPOSIT_OCCUPANCY, check_cell, check_deposit, check_deposit_direction, survey
from robochess.robotics.overhead import camera_visibility, printed_profile
from robochess.robotics.printed_cad import export_project, layout_summary
from robochess.robotics.printed_frame import Frame
from robochess.robotics.printed_spaceframe import directional_splice_study, member_action_study, splice_study, study


def full_site(task):
    frame, site, alternatives = task
    return _reach_site(printed_profile(frame),site,alternatives)


def _opposite_corner(site):
    square = chess.parse_square(site)
    col, row = chess.square_file(square), chess.square_rank(square)
    return chess.square_name(chess.square(7 if col < 4 else 0, 7 if row < 4 else 0))


def _reach_site(p, site, alternatives):
    model = ArmModel.from_profile(p)
    if site in chess.SQUARE_NAMES:
        return check_cell(p, model, site, _opposite_corner(site), max_alternatives=alternatives)
    return check_deposit(p,model,site,max_alternatives=alternatives)


def _board_matrix_result(task):
    return asdict(_reach_site(*task))


def _board_pair_result(task):
    profile, site, destination, alternatives, from_parking = task
    result = check_cell(profile, ArmModel.from_profile(profile), site, destination,
                        max_alternatives=alternatives, from_parking=from_parking)
    return {**asdict(result), "destination": destination}


def _board_pair_key(result):
    return f"{result.get('site')}-{result.get('destination')}"


def board_matrix(frame, sites, alternatives, workers, checkpoints=None, *,
                 king_grip_mm=None, transit_mm=None, destinations=None, from_parking=False):
    profile = printed_profile(frame)
    if king_grip_mm is not None or transit_mm is not None:
        grip = profile.grip_heights[-1] if king_grip_mm is None else king_grip_mm
        transit = profile.safe_z if transit_mm is None else transit_mm
        profile = replace(profile,grip_heights=(*profile.grip_heights[:-1],grip),safe_z=transit)
    scope = {"geometry":asdict(frame), "alternatives":alternatives,
             "scenario":"crowded, opposite corner", "granularity":"board square",
             "king_grip_mm":profile.grip_heights[-1], "transit_mm":profile.safe_z}
    if destinations is None and not from_parking:
        tasks = {site: (profile, site, alternatives) for site in sites}
        results = _campaign_results(scope, tasks, _board_matrix_result, lambda row: row.get("site"),
                                    workers, checkpoints)
    else:
        scope["granularity"] = "ordered board pair"
        if destinations is None:
            pairs = ((site, _opposite_corner(site)) for site in sites)
        else:
            scope["scenario"] = "crowded, selected destinations"
            pairs = product(sites, destinations)
        if from_parking:
            scope.update(from_parking=True, start_mm=profile.home_xyz)
        tasks = {f"{site}-{destination}": (profile, site, destination, alternatives, from_parking)
                 for site, destination in pairs if site != destination}
        if not tasks:
            raise MotionError("La matrice richiede almeno una coppia di caselle distinte.")
        results = _campaign_results(scope, tasks, _board_pair_result, _board_pair_key, workers, checkpoints)
    cells = [results[key] for key in tasks]
    return {**scope, "cells":cells, "all_grasps_static":sum(cell["static"]==6 for cell in cells),
            "all_transfers_complete":sum(cell["transfer"] for cell in cells)}


def deposit_from(task):
    frame, slot, anchor, alternatives, from_parking, piece_type = task
    profile = printed_profile(frame)
    return check_deposit(profile, ArmModel.from_profile(profile), slot,
                         max_alternatives=alternatives, board_site=anchor, from_parking=from_parking,
                         piece_type=piece_type)


def _deposit_slot_result(task):
    return asdict(deposit_from(task))


def _deposit_direction_result(task):
    frame,site,anchor,alternatives,parking,kind,occupancy,direction = task
    profile = printed_profile(frame)
    return check_deposit_direction(profile,ArmModel.from_profile(profile),site,
                                   occupancy=occupancy,direction=direction,board_site=anchor,
                                   from_parking=parking,piece_type=kind,max_alternatives=alternatives)


def _direction_key(result):
    return "-".join(str(result.get(key,"")) for key in ("site","occupancy","direction"))


def _campaign_results(scope, tasks, worker, result_key, workers, checkpoints):
    if checkpoints is None:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            return dict(zip(tasks,pool.map(worker,tasks.values())))

    root = Path(__file__).resolve().parents[1]
    digest = sha256(json.dumps(scope,sort_keys=True).encode("utf-8"))
    digest.update(repr((sys.platform,sys.version,chess.__version__,np.__version__)).encode("utf-8"))
    for path in (Path(__file__).resolve(),*sorted((root/"robochess").rglob("*.py"))):
        digest.update(path.relative_to(root).as_posix().encode("utf-8")+bytes(1)+sha256(path.read_bytes()).digest())
    fingerprint = digest.hexdigest()
    checkpoints.mkdir(parents=True,exist_ok=True)
    results = {}
    for key in tasks:
        marker = checkpoints/f"{key}.json"
        if marker.exists():
            saved = json.loads(marker.read_text(encoding="utf-8"))
            result = saved.get("result") if isinstance(saved,dict) else None
            if not isinstance(result,dict) or result_key(result)!=key or saved.get("fingerprint")!=fingerprint:
                raise ValueError(f"Risultato non compatibile con la campagna: {marker}.")
            results[key] = result
    pending = tasks.keys()-results.keys()
    if pending:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            jobs = {pool.submit(worker,tasks[key]):key for key in tasks if key in pending}
            for job in as_completed(jobs):
                key = jobs[job]
                result = job.result()
                write_json(checkpoints/f"{key}.json",{"fingerprint":fingerprint,"result":result})
                results[key] = result
    return results


def _deposit_scope(frame, anchor, alternatives, from_parking, piece):
    return {"geometry":asdict(frame),"anchor":anchor,"alternatives":alternatives,
            "from_parking":from_parking,"piece":piece}


def deposit_campaign(frame, sites, anchor, alternatives, from_parking, piece, workers, checkpoints=None):
    kind = chess.PIECE_NAMES.index(piece)
    scope = _deposit_scope(frame,anchor,alternatives,from_parking,piece)
    tasks = {site:(frame,site,anchor,alternatives,from_parking,kind) for site in sites}
    results = _campaign_results(scope,tasks,_deposit_slot_result,lambda row:row.get("site"),workers,checkpoints)
    return {**scope,"slots":[results[site] for site in sites]}


def deposit_direction_campaign(frame, sites, anchor, alternatives, from_parking, piece, workers,
                               checkpoints=None, *, occupancy=None, direction=None):
    kind = chess.PIECE_NAMES.index(piece)
    scope = {**_deposit_scope(frame,anchor,alternatives,from_parking,piece),"granularity":"direction"}
    occupancies = (occupancy,) if occupancy else tuple(DEPOSIT_OCCUPANCY)
    directions = (direction,) if direction else ("store","retrieve")
    tasks = {f"{site}-{state}-{way}":(frame,site,anchor,alternatives,from_parking,kind,state,way)
             for site,state,way in product(sites,occupancies,directions)}
    results = _campaign_results(scope,tasks,_deposit_direction_result,_direction_key,workers,checkpoints)
    return {**scope,"transfers":[results[key] for key in tasks]}


def empty_deposit_contacts(frame, kind=chess.QUEEN):
    """Verify vertical contact with the selected piece in both grasp states."""
    profile = printed_profile(frame)
    model = ArmModel.from_profile(profile)
    piece = chess.Piece(kind,chess.WHITE)
    index = kind-1
    opened = profile.arm.limits[5][0]
    closed = model.grip_angle(2*profile.radii[index])
    carry_clear = obstacle_check(profile,{})
    slots = []
    for site in profile.deposit_sites:
        x,y,z = profile.site_xyz(site)
        target = (x,y,z+profile.grip_heights[index])
        pick_clear = obstacle_check(profile,{site:piece})
        pick = sum(pick_clear(model.forward(joints),site) for joints in
                   model.solutions(target,grip=opened,pitch_window=0.))
        place = sum(carry_clear(model.forward(joints),site,piece) for joints in
                    model.solutions(target,grip=closed,pitch_window=0.))
        slots.append({"site":site,"plane_mm":(x,y,z),"pick_solutions":pick,"place_solutions":place})
    return {"geometry":asdict(frame),"piece":chess.piece_name(kind),"slots":slots}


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


def retrace_deposit(profile, anchor, slot, alternatives):
    """Recheck recorded joint samples in reverse from the exact seating posture."""
    model = ArmModel.from_profile(profile)
    queen = chess.Piece(chess.QUEEN,chess.WHITE)
    world = {anchor:queen}
    start = (*profile.site_xyz(anchor)[:2],profile.safe_z)
    initial = model.inverse(start,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,world))
    run = plan_route(profile,transfer_plan(profile,start,world,[(anchor,slot)]),initial,
                     max_alternatives=alternatives)
    scene = dict(run.plan.final_inventory)
    held = None
    xyz = run.plan.steps[-1].target
    clear = obstacle_check(profile,scene)
    nominal = model.inverse(xyz,grip=profile.arm.limits[5][0],is_clear=clear)
    witness = model.forward(run.samples[id(run.plan.steps[-1])][-1])
    try:
        raised = (*xyz[:2],xyz[2]+1.)
        lifted = []
        for pose in (nominal,witness):
            candidates = model.solutions(raised,grip=pose.joints[5],roll=pose.joints[4],
                                         preferred=pi-sum(pose.joints[1:4]),pitch_window=0.)
            options = (model.forward(j) for j in sorted(candidates,key=lambda j:dist(j,pose.joints)))
            next_pose = next((value for value in options if clear(value)),None)
            if next_pose is None:
                raise MotionError("Nessuna posa di raccordo al rialzo campionato.")
            lifted.append(next_pose)
        stages = (nominal,*lifted,witness)
        joins = [JointRun(profile,a,b.joints,scene) for a,b in zip(stages,stages[1:])]
        minimum = min(join.pose(i/100).tcp[2] for join in joins for i in range(101))
        if minimum < profile.safe_z-1e-6:
            raise MotionError("Il raccordo scende sotto la quota di sicurezza.")
    except MotionError as error:
        approach = {"verified":False,"error":str(error)}
    else:
        approach = {"verified":True,"minimum_z_mm":minimum,"duration_s":sum(j.duration for j in joins),
                    "z_samples":303,"lift_mm":1.}
    checked = 0
    for previous in reversed(run.plan.steps):
        joints = run.samples[id(previous)][::-1]
        clear = obstacle_check(profile,scene)
        try:
            if previous.kind == "move":
                target = run.origins[id(previous)]
                step = replace(previous,target=target)
                _clear_segment(profile,xyz,step,scene,held)
                contact_z = min(xyz[2],target[2])

                def window(z):
                    return min(pi,radians(max(0.,z-contact_z)*1.3)) if step.site else pi

                poses = [model.forward(j) for j in joints]
                checked += len(poses)
                if any(p.tilt > window(p.tcp[2])+1e-8 or not clear(p,step.site,held) for p in poses):
                    raise MotionError("Campione di posa non valido nel ritorno.")
                if any(not run._clear_between(profile,a,b,window,clear,step.site,held)
                       for a,b in zip(poses,poses[1:])):
                    raise MotionError("Interpolazione non valida nel ritorno.")
                xyz = target
            else:
                step = replace(previous,kind="pick" if previous.kind=="place" else "place")
                before,after = joints
                samples = max(1,ceil(abs(after[-1]-before[-1])/INTERPOLATION_INCREMENT))
                for i in range(samples+1):
                    pose = model.forward((*before[:5],before[-1]+(after[-1]-before[-1])*i/samples))
                    checked += 1
                    if not clear(pose,step.site,held):
                        raise MotionError("Interferenza nella manovra delle dita al ritorno.")
                held = _grip(scene,held,step)
                if not obstacle_check(profile,scene)(pose,step.site):
                    raise MotionError("Interferenza nella scena aggiornata al ritorno.")
        except MotionError as error:
            return {"slot":slot,"approach":approach,"retrace":False,"pose_samples":checked,
                    "stopped_at":previous.label,"error":str(error)}
    return {"slot":slot,"approach":approach,"retrace":scene==world and held is None and xyz==start,
            "pose_samples":checked}


def deposit_anchors(frame, pool, alternatives):
    slots = ("C0", "C7", "C21", "C29")
    anchors = ("a1", "a8", "h1", "h8", "e4", "d4")
    pairs = [(anchor, slot) for anchor in anchors for slot in slots]
    checks = pool.map(deposit_from, ((frame,slot,anchor,alternatives,False,chess.QUEEN) for anchor,slot in pairs))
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
    cli.add_argument("operation",choices=("export","heights","full","structure","joint-sensitivity","joint-directional","member-actions","sensitivity","trays","anchors",
                                         "deposit-contacts","deposit-elevations","deposits","deposit-direction","deposit-matrix","deposit-retrace",
                                         "board-matrix"))
    cli.add_argument("--config",type=Path)
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--height",type=float,action="append")
    cli.add_argument("--joint-reference",type=float,help="Rigidezza di riferimento per gli studi dei manicotti, in N mm/rad.")
    cli.add_argument("--alternatives",type=int,default=0)
    cli.add_argument("--workers",type=int,default=4)
    cli.add_argument("--anchor",choices=chess.SQUARE_NAMES,default="d4")
    cli.add_argument("--slot",choices=tuple(f"C{i}" for i in range(30)),action="append")
    cli.add_argument("--square",choices=chess.SQUARE_NAMES,action="append")
    cli.add_argument("--destination",choices=chess.SQUARE_NAMES,action="append",
                     help="Destinazione esplicita per board-matrix. Ripetibile.")
    cli.add_argument("--king-grip-mm",type=float,help="Quota sintetica di presa del re per board-matrix.")
    cli.add_argument("--transit-mm",type=float,help="Quota nominale di transito per board-matrix.")
    cli.add_argument("--from-parking",action="store_true",
                     help="Partenza dal parcheggio per le matrici della tavola e dei depositi.")
    cli.add_argument("--piece",choices=chess.PIECE_NAMES[1:6],default="queen")
    cli.add_argument("--checkpoints",type=Path,help="Salva e riprendi i risultati per sede o per direzione.")
    cli.add_argument("--occupancy",choices=tuple(DEPOSIT_OCCUPANCY))
    cli.add_argument("--direction",choices=("store","retrieve"))
    args=cli.parse_args()
    if args.joint_reference is not None and args.operation not in ("joint-sensitivity","joint-directional","member-actions"):
        cli.error("--joint-reference richiede joint-sensitivity, joint-directional o member-actions")
    if args.operation=="deposit-direction":
        if len(args.slot or ())!=1 or args.occupancy is None or args.direction is None:
            cli.error("deposit-direction richiede una sola --slot, --occupancy e --direction")
    elif args.operation!="deposit-matrix" and (args.occupancy is not None or args.direction is not None):
        cli.error("--occupancy e --direction richiedono deposit-direction o deposit-matrix")
    if args.checkpoints is not None and args.operation not in ("deposits","deposit-matrix","board-matrix"):
        cli.error("--checkpoints richiede deposits, deposit-matrix o board-matrix")
    if args.operation!="board-matrix" and any(value is not None for value in (args.square,args.destination,args.king_grip_mm,args.transit_mm)):
        cli.error("--square, --destination, --king-grip-mm e --transit-mm richiedono board-matrix")
    frame=Frame(**json.loads(args.config.read_text(encoding="utf-8"))) if args.config else Frame()
    if args.operation=="export":
        print(json.dumps(export_project(frame,args.out),ensure_ascii=False,indent=2))
    elif args.operation=="structure":
        result = layout_summary(frame)
        result["spaceframe"] = study(frame)
        write_json(args.out,result)
    elif args.operation=="joint-sensitivity":
        write_json(args.out,{"frame":asdict(frame),**splice_study(frame,args.joint_reference)})
    elif args.operation=="joint-directional":
        write_json(args.out,{"frame":asdict(frame),**directional_splice_study(frame,args.joint_reference)})
    elif args.operation=="member-actions":
        write_json(args.out,{"frame":asdict(frame),**member_action_study(frame,args.joint_reference)})
    elif args.operation=="trays":
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            write_json(args.out, tray_layouts(frame, pool, args.alternatives))
    elif args.operation=="anchors":
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            write_json(args.out, deposit_anchors(frame, pool, args.alternatives))
    elif args.operation=="deposit-contacts":
        write_json(args.out,empty_deposit_contacts(frame,chess.PIECE_NAMES.index(args.piece)))
    elif args.operation=="deposit-elevations":
        write_json(args.out,elevated_deposit_screen(frame))
    elif args.operation=="board-matrix":
        try:
            result = board_matrix(frame,args.square or chess.SQUARE_NAMES,args.alternatives,
                                  args.workers,args.checkpoints,king_grip_mm=args.king_grip_mm,
                                  transit_mm=args.transit_mm,destinations=args.destination,
                                  from_parking=args.from_parking)
        except MotionError as exc:
            cli.error(str(exc))
        write_json(args.out,result)
    elif args.operation=="deposits":
        sites = args.slot or printed_profile(frame).deposit_sites
        write_json(args.out,deposit_campaign(frame,sites,args.anchor,args.alternatives,args.from_parking,
                                             args.piece,args.workers,args.checkpoints))
    elif args.operation=="deposit-matrix":
        sites = args.slot or printed_profile(frame).deposit_sites
        write_json(args.out,deposit_direction_campaign(frame,sites,args.anchor,args.alternatives,args.from_parking,
                           args.piece,args.workers,args.checkpoints,occupancy=args.occupancy,direction=args.direction))
    elif args.operation=="deposit-direction":
        profile = printed_profile(frame)
        result = check_deposit_direction(profile,ArmModel.from_profile(profile),args.slot[0],
                           occupancy=args.occupancy,direction=args.direction,board_site=args.anchor,
                           from_parking=args.from_parking,piece_type=chess.PIECE_NAMES.index(args.piece),
                           max_alternatives=args.alternatives)
        write_json(args.out,{"geometry":asdict(frame),"piece":args.piece,"anchor":args.anchor,
                             "from_parking":args.from_parking,"alternatives":args.alternatives,"result":result})
    elif args.operation=="deposit-retrace":
        profile = printed_profile(frame)
        results = []
        for slot in args.slot or ("C12","C27"):
            try:
                results.append(retrace_deposit(profile,args.anchor,slot,args.alternatives))
            except MotionError as error:
                results.append({"slot":slot,"retrace":False,"stopped_at":"Deposito iniziale","error":str(error)})
        write_json(args.out,{"geometry":asdict(frame),"anchor":args.anchor,"alternatives":args.alternatives,
                             "slots":results})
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
