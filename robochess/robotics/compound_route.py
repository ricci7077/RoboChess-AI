"""Plan checked joint-space connections for transfers and compound moves."""
from __future__ import annotations

from dataclasses import replace
from itertools import islice, product
from math import ceil, dist, radians
from random import Random

import chess

from ..articulated import ArticulatedRun, _check_cancelled, obstacle_check, plan_route
from ..geometry import MotionError
from ..motion import (
    Step, _clear_segment, _inventory_cruise_floor, _planar_segment_distance,
    _segment_inventory, raised_tray_profile, transfer_plan,
)


def _interpolate(start, end, fraction):
    return tuple(a+(b-a)*fraction for a,b in zip(start,end))


def _subdivisions(start, end, increment):
    return max(1,ceil(max(abs(a-b) for a,b in zip(start,end))/increment))


def _joint_path(profile, start, end, clear, floor, cancelled, model, *,
                focus_near_ends=False, can_shortcut=None, direct_first=False):
    rng = Random(601)
    roots = (start.joints[:5],end.joints[:5])
    trees = [([root],[None]) for root in roots]
    grip = start.joints[5]

    def valid(joints):
        pose = model.forward((*joints,grip))
        return pose.tcp[2]>=floor and clear(pose)

    def edge(first,last,count):
        for i in range(1,count+1):
            _check_cancelled(cancelled)
            if not valid(_interpolate(first,last,i/count)):
                return False
        return True

    def extend(tree,target):
        nodes,parents = tree
        parent = min(range(len(nodes)),key=lambda i:dist(nodes[i],target))
        first = nodes[parent]
        distance = dist(first,target)
        if distance<1e-8:
            return parent,True
        reaches_target = distance<=.28
        last = target if reaches_target else _interpolate(first,target,.28/distance)
        if not edge(first,last,_subdivisions(first,last,radians(4.))):
            return None,False
        nodes.append(last)
        parents.append(parent)
        return len(nodes)-1,reaches_target

    def ancestry(tree,index):
        nodes,parents = tree
        path = []
        while index is not None:
            path.append(nodes[index])
            index = parents[index]
        return path

    if not all(valid(root) for root in roots):
        raise MotionError("Gli estremi del raccordo non rispettano la quota o la scena del transito.")
    if direct_first:
        first, last = roots
        if (edge(first, last, 2 * _subdivisions(first, last, radians(.375)))
                and (can_shortcut is None or can_shortcut(first, last))):
            return [first, last]
    budget = 16000 if focus_near_ends else 4096
    for i in range(budget):
        _check_cancelled(cancelled)
        side = i%2
        left,right = trees[side],trees[1-side]
        if i%10==0:
            target = right[0][0]
        elif focus_near_ends and i%3!=0:
            # Keep some global samples so a narrow usable path can also leave
            # the neighbourhood of its endpoints.
            centre = _interpolate(*roots,rng.random())
            spread = (.20,.45,.65,.55,.60)
            target = tuple(max(lo,min(hi,rng.gauss(value,delta))) for value,delta,(lo,hi) in
                           zip(centre,spread,profile.arm.limits))
        else:
            target = tuple(rng.uniform(lo,hi) for lo,hi in profile.arm.limits[:5])
        if not valid(target):
            continue
        tip,_ = extend(left,target)
        if tip is None:
            continue
        while True:
            other,connected = extend(right,left[0][tip])
            if other is None:
                break
            if connected:
                path = ancestry(left,tip)[::-1]+ancestry(right,other)[1:]
                if side:
                    path.reverse()
                if all(edge(a,b,2*_subdivisions(a,b,radians(.375))) for a,b in zip(path,path[1:])):
                    if can_shortcut is None:
                        return path
                    compact = [path[0]]
                    cursor = 0
                    while cursor < len(path)-1:
                        for index in range(min(cursor+5,len(path)-1),cursor+1,-1):
                            begin,finish = path[cursor],path[index]
                            if (edge(begin,finish,_subdivisions(begin,finish,radians(4.)))
                                    and edge(begin,finish,2*_subdivisions(begin,finish,radians(.375)))
                                    and can_shortcut(begin,finish)):
                                break
                        else:
                            index = cursor+1
                        compact.append(path[index])
                        cursor = index
                    return compact
                break
    raise MotionError("Il raccordo articolare non è stato trovato entro il limite della ricerca.")


def _bridge(profile, model, start, end, scene, cancelled, *, held=None,
            minimum_height=158., label="Raccordo a pinza vuota dopo la cattura",
            reverse_search=False, focus_near_ends=False, corridor=None):
    nearby = _segment_inventory(profile, scene, held, *corridor) if corridor else scene
    floor = max(profile.a1[2]+minimum_height,_inventory_cruise_floor(profile,nearby,held)+1.)
    clear = obstacle_check(profile,scene)

    def clear_grip(pose):
        if corridor and _planar_segment_distance(pose.tcp, *corridor[:2]) > corridor[2]:
            return False
        return clear(pose,"",held)

    def poses(begin,finish):
        count = _subdivisions(begin,finish,radians(.375))
        for i in range(1,count+1):
            _check_cancelled(cancelled)
            yield model.forward((*_interpolate(begin,finish,i/count),start.joints[5]))

    def can_shortcut(begin,finish):
        previous = model.forward((*begin,start.joints[5]))
        try:
            for pose in poses(begin,finish):
                if dist(pose.tcp,previous.tcp)<=1e-8:
                    return False
                step = Step("move", pose.tcp, label, inventory_clearance=True, segment_clearance=corridor is not None)
                _clear_segment(profile,previous.tcp,step,scene,held)
                previous = pose
        except MotionError:
            _check_cancelled(cancelled)
            return False
        return True

    search_from,search_to = (end,start) if reverse_search else (start,end)
    try:
        path = _joint_path(profile,search_from,search_to,clear_grip,floor,cancelled,model,
                           focus_near_ends=focus_near_ends,can_shortcut=can_shortcut,
                           direct_first=corridor is not None)
    except MotionError:
        _check_cancelled(cancelled)
        if held is None or focus_near_ends:
            raise
        path = _joint_path(profile,search_from,search_to,clear_grip,floor,cancelled,model,
                           focus_near_ends=True,can_shortcut=can_shortcut)
    if reverse_search:
        path.reverse()
    steps,guides = [],{}
    previous = start
    for begin,finish in zip(path,path[1:]):
        for pose in poses(begin,finish):
            if dist(pose.tcp,previous.tcp)<=1e-8:
                raise MotionError("Il raccordo richiede una rotazione senza traslazione.")
            step = Step("move", pose.tcp, label, inventory_clearance=True, segment_clearance=corridor is not None)
            steps.append(step)
            guides[id(step)] = (previous.joints,pose.joints)
            previous = pose
    return steps,guides


def capture_route(profile, plan, initial, cancelled, *, second_leg="either"):
    """Verify both transfers and the connecting trajectory before accepting the move."""
    frame = profile.printed_frame
    actions = [step for step in plan.steps if step.kind!="move"]
    if (frame is None or frame.outer_tray_z is None or len(actions)!=4
            or [step.kind for step in actions]!=["pick","place","pick","place"]
            or actions[1].site not in profile.deposit_sites
            or any(actions[i].site in profile.deposit_sites for i in (0,2,3))):
        raise MotionError("Il raccordo richiede una cattura in due trasferimenti con vassoi a due quote.")
    altitude = frame.tray_z+155.
    if altitude>=profile.safe_z:
        raise MotionError("La quota delle piastre interne non è inferiore al transito ordinario.")
    first = transfer_plan(profile,plan.start_xyz,dict(plan.start_inventory),
                          [(actions[0].site,actions[1].site)],cruise_z=altitude)
    try:
        deposit = plan_route(profile,first,initial,cancelled,max_alternatives=4,_retrace=False,
                             _refine_tray_departure=True)
    except MotionError:
        _check_cancelled(cancelled)
        deposit = contact_column_route(profile,first,initial,cancelled)
    model = deposit.model
    start = model.forward(deposit.samples[id(deposit.plan.steps[-1])][-1])
    scene = dict(deposit.plan.final_inventory)
    transfer = [(actions[2].site,actions[3].site)]
    if second_leg != "columns":
        try:
            home = model.inverse(profile.home_xyz,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,scene))
            second = transfer_plan(profile,profile.home_xyz,scene,transfer,cruise_z=altitude)
            finish = plan_route(profile,second,home,cancelled,max_alternatives=3 if second_leg == "parking" else 8,
                                _retrace=False)
            descent = next(i for i,step in enumerate(finish.plan.steps)
                           if step.kind=="move" and step.site==actions[2].site)
            tail = finish.plan.steps[descent:]
            end = model.forward(finish.samples[id(tail[0])][0])
            bridge,guides = _bridge(profile,model,start,end,scene,cancelled)
        except MotionError:
            _check_cancelled(cancelled)
            if second_leg == "parking":
                raise
            second_leg = "columns"
    if second_leg == "columns":
        second = transfer_plan(profile,start.tcp,scene,transfer,cruise_z=altitude)
        finish = contact_column_route(profile,second,start,cancelled)
        tail = finish.plan.steps
        bridge,guides = (),{}
    guides.update({id(step): run.samples[id(step)] for run, steps in
                   ((deposit,deposit.plan.steps),(finish,tail)) for step in steps if step.kind=="move"})
    accepted = _checked_actions(profile,plan,initial,cancelled,
                                 (*deposit.plan.steps,*bridge,*tail),guides)
    accepted.used_alternative = True
    accepted.alternatives_tested = deposit.alternatives_tested+finish.alternatives_tested+1
    accepted.original_waypoints = plan.waypoints
    return accepted


def _checked_actions(profile, plan, initial, cancelled, steps, guides):
    actions = [step for step in plan.steps if step.kind!="move"]
    proposed = [step for step in steps if step.kind!="move"]
    if [(s.kind,s.site,s.target,s.piece) for s in actions] != [
            (s.kind,s.site,s.target,s.piece) for s in proposed]:
        raise MotionError("Il raccordo ha alterato un'azione dell'inventario.")
    original = iter(actions)
    assembled = replace(plan,steps=tuple(s if s.kind=="move" else next(original) for s in steps))
    return ArticulatedRun(profile,assembled,initial,cancelled,_guided_moves=guides)


def _transfer_columns(profile, reference, down, up, empty_scene, carrying_scene, piece, cancelled, *,
                      beam_width=4, contact_bearings=None):
    model = reference.model
    opened = profile.arm.limits[5][0]
    grip = model.grip_angle(2*profile.radii[piece.piece_type-1])
    empty_clear = obstacle_check(profile,empty_scene)
    carrying_clear = obstacle_check(profile,carrying_scene)
    window = reference._pitch_window(profile, down, up.target)(down.target[2])
    for roll in (0,-45,45,-90,90,-135,135,-180,180):
        for joints in sorted(set(model.solutions(down.target,grip=opened,roll=radians(roll),pitch_window=window))):
            _check_cancelled(cancelled)
            if contact_bearings and all(abs(joints[0] - bearing) >= .65 for bearing in contact_bearings):
                continue
            open_pose = model.forward(joints)
            held_pose = model.forward((*joints[:5],grip))
            if open_pose.tilt > window + 1.e-8 or not empty_clear(open_pose,up.site) or not carrying_clear(held_pose,up.site,piece):
                continue
            try:
                empty = reference._move(profile,up,down.target,open_pose,empty_clear,None,cancelled,
                                   search=True,roll_hint=None,beam_width=beam_width)
                loaded = reference._move(profile,up,down.target,held_pose,carrying_clear,piece,cancelled,
                                    search=True,roll_hint=None,beam_width=beam_width)
            except MotionError:
                _check_cancelled(cancelled)
                continue
            yield empty,loaded


def _castling_rook_tail(profile, model, inventory, source, target, altitude, cancelled):
    home = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                         is_clear=obstacle_check(profile, inventory))
    plan = transfer_plan(profile, profile.home_xyz, inventory, [(source, target)], cruise_z=altitude)
    rook = plan_route(profile, plan, home, cancelled, max_alternatives=4)
    descent = next(i for i, step in enumerate(rook.plan.steps)
                   if step.kind == "move" and step.site == source)
    tail = rook.plan.steps[descent:]
    start = model.forward(rook.samples[id(tail[0])][0])
    return rook, tail, start


def _castling_corridor_route(profile, plan, initial, cancelled, sites, altitude):
    king_source, king_target, rook_source, rook_target = sites
    king_plan = transfer_plan(profile, plan.start_xyz, dict(plan.start_inventory), [(king_source, king_target)])
    king = board_king_corridor_route(profile, king_plan, initial, cancelled)
    model = king.model
    king_end = model.forward(king.samples[id(king.plan.steps[-1])][-1])
    arrived = dict(king.plan.final_inventory)
    rook, tail, rook_start = _castling_rook_tail(
        profile, model, arrived, rook_source, rook_target, altitude, cancelled,
    )
    exit_steps, guides = _bridge(
        profile, model, king_end, rook_start, arrived, cancelled,
        minimum_height=135., label="Raccordo d'arrocco verso la torre",
    )
    guides.update({id(step): run.samples[id(step)] for run, steps in ((king, king.plan.steps), (rook, tail))
                   for step in steps if step.kind == "move"})
    result = _checked_actions(profile, plan, initial, cancelled, (*king.plan.steps, *exit_steps, *tail), guides)
    result.used_alternative = True
    result.alternatives_tested = king.alternatives_tested + rook.alternatives_tested + 1
    result.original_waypoints = plan.waypoints
    return result


def castling_route(profile, plan, initial, cancelled):
    """Connect verified king columns to the rook transfer in a stepped-tray model."""
    actions = [s for s in plan.steps if s.kind!="move"]
    if (len(actions)!=4 or actions[0].piece.piece_type!=chess.KING
            or actions[2].piece.piece_type!=chess.ROOK):
        raise MotionError("Il raccordo d'arrocco richiede prima il trasferimento del re.")
    king_source, king_target, rook_source, rook_target = (s.site for s in actions)
    nominal_approach = profile.a1[2]+170.
    flight_z = min(profile.safe_z, profile.a1[2]+230.)
    scene = dict(plan.start_inventory)
    king = scene[king_source]
    carrying_scene = {site:piece for site,piece in scene.items() if site!=king_source}
    arrived = carrying_scene | {king_target:king}
    approach_z = min(profile.safe_z,max(nominal_approach,
                                        _inventory_cruise_floor(profile,carrying_scene,king)+2.))
    # A higher column needs more pitch branches before it reaches the transit.
    beam_width = 20 if approach_z>nominal_approach else 4

    # Plan the safe approach independently of the narrow king columns. Each
    # column is evaluated in both gripper states and then replayed end-to-end.
    king_plan = transfer_plan(profile,plan.start_xyz,scene,[(king_source,king_target)],cruise_z=approach_z)
    source_down,pick,source_up,_,target_down,place,target_up = king_plan.steps[-7:]
    prefix = transfer_plan(profile,plan.start_xyz,scene,[(king_source,king_target)],cruise_z=flight_z)
    lead_plan = replace(prefix,steps=prefix.steps[:-7],final_inventory=prefix.start_inventory)
    lead = plan_route(profile,lead_plan,initial,cancelled,max_alternatives=4)
    model = lead.model
    start = model.forward(lead.samples[id(lead.plan.steps[-1])][-1])

    sources = tuple(islice(_transfer_columns(profile,lead,source_down,source_up,scene,
                                          carrying_scene,king,cancelled,beam_width=beam_width),2))
    targets = tuple(islice(_transfer_columns(profile,lead,target_down,target_up,arrived,
                                          carrying_scene,king,cancelled,beam_width=beam_width),2))
    if not sources or not targets:
        try:
            return _castling_corridor_route(
                profile, plan, initial, cancelled,
                (king_source, king_target, rook_source, rook_target), flight_z,
            )
        except MotionError as exc:
            _check_cancelled(cancelled)
            raise MotionError(f"La presa configurata non offre colonne verificate per l'arrocco. {exc}",
                              target=source_down.target if not sources else target_down.target) from exc

    rook, tail, rook_start = _castling_rook_tail(
        profile, model, arrived, rook_source, rook_target, flight_z, cancelled,
    )
    fixed_guides = {id(s): run.samples[id(s)] for run, steps in
                    ((lead,lead.plan.steps),(rook,tail)) for s in steps if s.kind=="move"}
    options = 0
    failure = None
    for empty_source, loaded_source in sources:
        for empty_target, loaded_target in targets:
            _check_cancelled(cancelled)
            options += 1
            try:
                entry,guides = _bridge(profile,model,start,model.forward(empty_source[-1]),scene,cancelled,
                                       minimum_height=135.,label="Raccordo d'arrocco verso il re")
                carry,carry_guides = _bridge(profile,model,model.forward(loaded_source[-1]),
                                             model.forward(loaded_target[-1]),carrying_scene,cancelled,
                                             held=king,label="Trasferimento articolare del re")
                exit_steps,exit_guides = _bridge(profile,model,model.forward(empty_target[-1]),rook_start,
                                                 arrived,cancelled,minimum_height=135.,
                                                 label="Raccordo d'arrocco verso la torre")
                guides.update(fixed_guides)
                guides.update(carry_guides)
                guides.update(exit_guides)
                guides.update({id(source_down):empty_source[::-1],id(source_up):loaded_source,
                               id(target_down):loaded_target[::-1],id(target_up):empty_target})
                steps = (*lead.plan.steps,*entry,source_down,pick,source_up,*carry,
                         target_down,place,target_up,*exit_steps,*tail)
                result = _checked_actions(profile,plan,initial,cancelled,steps,guides)
            except MotionError as exc:
                _check_cancelled(cancelled)
                failure = exc
                continue
            result.used_alternative = True
            result.alternatives_tested = options+lead.alternatives_tested+rook.alternatives_tested
            result.original_waypoints = plan.waypoints
            return result
    raise MotionError(f"Nessun raccordo d'arrocco verificato. {failure}",target=failure.target) from failure


def board_king_corridor_route(profile, plan, initial, cancelled):
    """Connect nearby king columns without a change of base branch in flight."""
    pick, place = (step for step in plan.steps if step.kind != "move")
    stock = dict(plan.start_inventory)
    king = stock[pick.site]
    carrying = {site: piece for site, piece in stock.items() if site != pick.site}
    arrived = carrying | {place.site: king}
    corridor = (pick.target, place.target, 20.)
    local = _segment_inventory(profile, carrying, king, *corridor)
    local_floor = _inventory_cruise_floor(profile, local, king) + 2.
    global_floor = _inventory_cruise_floor(profile, carrying, king) + 2.
    if not raised_tray_profile(profile) or global_floor <= max(local_floor, profile.a1[2] + 175.):
        raise MotionError("Il trasferimento del re non richiede un corridoio locale.")

    reference = ArticulatedRun(profile, replace(
        plan, steps=(Step("move", plan.start_xyz, "Posa iniziale del trasferimento"),),
        final_inventory=plan.start_inventory, final_records=plan.start_records,
    ), initial, cancelled)
    model = reference.model
    bearings = {q[0] for q in model.solutions(place.target, pitch_window=0.)}
    if not bearings:
        raise MotionError("Nessuna posa di contatto trovata per l'arrivo del re.")

    source_down = Step("move", pick.target, "Discesa del re", pick.site)
    target_down = Step("move", place.target, "Discesa del re", place.site)
    attempts = 0
    last_failure = MotionError("Nessuna coppia di colonne compatibili trovata per il re.")
    for altitude in dict.fromkeys(max(local_floor, profile.a1[2] + z) for z in (175., 165.)):
        if altitude >= min(profile.safe_z, global_floor):
            continue
        source_up = Step("move", (*pick.target[:2], altitude), "Risalita del re", pick.site)
        target_up = Step("move", (*place.target[:2], altitude), "Risalita del re", place.site)
        sources = tuple(islice(_transfer_columns(
            profile, reference, source_down, source_up, stock, carrying, king, cancelled,
            beam_width=20, contact_bearings=bearings,
        ), 2))
        if not sources:
            continue
        targets = tuple(islice(_transfer_columns(
            profile, reference, target_down, target_up, arrived, carrying, king, cancelled,
            beam_width=20,
        ), 2))
        pairs = sorted(product(sources, targets), key=lambda pair: dist(pair[0][1][-1], pair[1][1][-1]))
        for (empty_source, loaded_source), (empty_target, loaded_target) in pairs:
            start, end = model.forward(loaded_source[-1]), model.forward(loaded_target[-1])
            if abs(start.joints[0] - end.joints[0]) >= .65:
                continue
            attempts += 1
            try:
                carry, carry_guides = _bridge(
                    profile, model, start, end, carrying, cancelled, held=king,
                    label="Trasferimento del re nel corridoio", corridor=corridor,
                )
                entry, entry_guides = _bridge(
                    profile, model, model.forward(initial.joints), model.forward(empty_source[-1]),
                    stock, cancelled, minimum_height=135., label="Raccordo verso la colonna di presa",
                )
                guides = entry_guides | carry_guides | {
                    id(source_down): empty_source[::-1], id(source_up): loaded_source,
                    id(target_down): loaded_target[::-1], id(target_up): empty_target,
                }
                steps = (*entry, source_down, pick, source_up, *carry, target_down, place, target_up)
                result = _checked_actions(profile, plan, initial, cancelled, steps, guides)
            except MotionError as exc:
                _check_cancelled(cancelled)
                last_failure = exc
                continue
            result.used_alternative = True
            result.alternatives_tested = attempts
            result.original_waypoints = plan.waypoints
            return result
    raise last_failure


def contact_column_route(profile, plan, initial, cancelled):
    """Plan one transfer from both contact poses and join the columns aloft."""
    pick,place = (step for step in plan.steps if step.kind!="move")
    into_tray = place.site in profile.deposit_sites
    from_tray = pick.site in profile.deposit_sites
    deposit = from_tray or into_tray
    searches = (True,False) if into_tray else (False,)
    label = ("Trasferimento articolare del deposito" if deposit
             else "Trasferimento articolare sulla scacchiera")
    stock = dict(plan.start_inventory)
    piece = stock[pick.site]
    carrying_scene = {site:obstacle for site,obstacle in stock.items() if site!=pick.site}
    arrived = carrying_scene | {place.site:piece}
    reference = ArticulatedRun(profile,replace(plan,
                               steps=(Step("move",plan.start_xyz,"Posa iniziale del trasferimento"),),
                               final_inventory=plan.start_inventory,final_records=plan.start_records),
                               initial,cancelled)
    model = reference.model
    start = model.forward(initial.joints)
    from_parking = dist(start.tcp,profile.home_xyz)<=1e-6
    reverse_empty_recovery = (from_tray and from_parking and len(stock)==1
                              and piece.piece_type in (chess.BISHOP,chess.ROOK))
    focused_recovery = (from_tray and from_parking and len(stock)>1 and piece.piece_type==chess.KNIGHT)
    floor = _inventory_cruise_floor(profile,carrying_scene,piece)+2.
    plane = profile.a1[2]
    heights = dict.fromkeys((max(floor,plane+165.),max(floor,plane+195.),
                             profile.safe_z,max(floor,plane+175.)))
    attempts = 0
    last_failure = MotionError("La scena non offre due colonne libere alla quota di transito.",target=pick.target)
    for altitude in heights:
        _check_cancelled(cancelled)
        if altitude>profile.safe_z or altitude<floor:
            continue
        try:
            candidate = transfer_plan(profile,plan.start_xyz,stock,[(pick.site,place.site)],cruise_z=altitude)
        except MotionError as exc:
            last_failure = exc
            continue
        source_down,_,source_up,_,target_down,_,target_up = candidate.steps[-7:]
        sources = tuple(islice(_transfer_columns(profile,reference,source_down,source_up,stock,
                                                carrying_scene,piece,cancelled),2))
        if not sources:
            continue
        targets = tuple(islice(_transfer_columns(profile,reference,target_down,target_up,arrived,
                                                carrying_scene,piece,cancelled),2))
        if not targets:
            continue
        for empty_source,loaded_source in sources:
            entry_target = model.forward(empty_source[-1])
            above_source = (dist(start.tcp[:2],entry_target.tcp[:2])<=1e-6
                            and start.tcp[2]>entry_target.tcp[2]+1e-6)
            reverse_first = (not deposit and above_source) or reverse_empty_recovery or focused_recovery
            entry_searches = (True,False) if reverse_first else (False,)
            for reverse_entry in entry_searches:
                try:
                    entry,guides = _bridge(profile,model,start,entry_target,stock,cancelled,
                                           minimum_height=135.,label="Raccordo verso la colonna di presa",
                                           reverse_search=reverse_entry,
                                           focus_near_ends=reverse_entry and focused_recovery)
                except MotionError as exc:
                    _check_cancelled(cancelled)
                    last_failure = exc
                    continue
                for reverse,(empty_target,loaded_target) in product(searches,targets):
                    attempts += 1
                    try:
                        carry,carry_guides = _bridge(profile,model,model.forward(loaded_source[-1]),
                                                     model.forward(loaded_target[-1]),carrying_scene,cancelled,
                                                     held=piece,label=label,reverse_search=reverse)
                        movement_guides = guides | carry_guides | {
                            id(source_down):empty_source[::-1], id(source_up):loaded_source,
                            id(target_down):loaded_target[::-1], id(target_up):empty_target,
                        }
                        steps = (*entry,source_down,pick,source_up,*carry,target_down,place,target_up)
                        result = _checked_actions(profile,plan,initial,cancelled,steps,movement_guides)
                    except MotionError as exc:
                        _check_cancelled(cancelled)
                        last_failure = exc
                        continue
                    result.used_alternative = True
                    result.alternatives_tested = attempts
                    result.original_waypoints = plan.waypoints
                    return result
    raise MotionError(f"Colonne del trasferimento non raccordate. {last_failure}",
                      target=last_failure.target) from last_failure


def promotion_route(profile, plan, initial, cancelled):
    """Build the promotion as complete transfers, then verify the original move."""
    actions = [step for step in plan.steps if step.kind!="move"]
    count = len(actions)//2
    if count not in (2,3) or [step.kind for step in actions]!=["pick","place"]*count:
        raise MotionError("La promozione richiede una sequenza completa di prese e depositi.")
    scene = dict(plan.start_inventory)
    position,pose = plan.start_xyz,initial
    steps,guides = [],{}
    alternatives = 0
    for pick,place in zip(actions[::2],actions[1::2]):
        _check_cancelled(cancelled)
        if sum(step.site in profile.deposit_sites for step in (pick,place))!=1:
            raise MotionError("Ogni trasferimento della promozione deve collegare tavola e vassoio.")
        transfer = transfer_plan(profile,position,scene,[(pick.site,place.site)])
        part = contact_column_route(profile,transfer,pose,cancelled)
        steps.extend(part.plan.steps)
        guides.update(part.samples)
        last = part.plan.steps[-1]
        position = last.target
        pose = part.model.forward(part.samples[id(last)][-1])
        scene = dict(part.plan.final_inventory)
        alternatives += part.alternatives_tested
    result = _checked_actions(profile,plan,initial,cancelled,steps,guides)
    result.used_alternative = True
    result.alternatives_tested = alternatives
    result.original_waypoints = plan.waypoints
    return result


# Keep the existing entry point used by deposit campaign scripts.
deposit_transfer_route = contact_column_route
