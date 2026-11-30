"""Use a revalidated reverse witness for simulated recovery from raised deposits."""
from __future__ import annotations

from dataclasses import replace
from math import ceil, dist, pi, radians

from ..articulated import ArticulatedRun, _PlanningCancelled, _check_cancelled, obstacle_check, plan_route
from ..geometry import MotionError
from ..kinematics import ArmModel
from ..motion import Step, _grip, transfer_plan


def _nearest_clear(model, target, previous, pitch, roll, clear):
    candidates = model.solutions(target,grip=previous.joints[5],roll=roll,
                                 preferred=pi-pitch,pitch_window=0.)
    ordered = (model.forward(j) for j in sorted(candidates,key=lambda j:dist(j,previous.joints)))
    pose = next((option for option in ordered if clear(option)),None)
    if pose is None:
        raise MotionError("Nessuna posa per il raccordo sopra il deposito.")
    return pose


def _bridge_steps(model, stages, altitude, local, cancelled):
    steps, guides = [],{}
    position = stages[0].tcp
    for a,b in zip(stages,stages[1:]):
        count = max(1,ceil(max(abs(x-y) for x,y in zip(a.joints,b.joints))/radians(1.)))
        previous = a.joints
        for index in range(1,count+1):
            _check_cancelled(cancelled)
            joints = b.joints if index==count else tuple(x+(y-x)*index/count for x,y in zip(a.joints,b.joints))
            x,y,z = model.forward(joints).tcp
            if z < altitude-1e-8:
                raise MotionError("Il raccordo scende sotto la quota di sicurezza.")
            target = (x,y,max(z,altitude))
            if dist(target,position)<1e-8:
                raise MotionError("Il raccordo richiede una rotazione senza traslazione.")
            step = Step("move",target,"Raccordo articolare del recupero",inventory_clearance=local)
            steps.append(step)
            guides[id(step)] = (previous,joints)
            position,previous = target,joints
    return steps,guides


def _bridge(model, profile, start, end, world, cancelled):
    if dist(start.joints,end.joints)<=1e-8:
        return [],{}
    if dist(start.tcp,end.tcp)>1e-5:
        raise MotionError("La posa di raccordo è fuori dalla colonna del deposito.")
    clear = obstacle_check(profile,world)
    altitude = round(end.tcp[2],8)
    raised = (*end.tcp[:2],altitude+1.)
    first_pitch,last_pitch = (sum(pose.joints[1:4]) for pose in (start,end))
    first_roll,last_roll = start.joints[4],end.joints[4]
    above_start = _nearest_clear(model,raised,start,first_pitch,first_roll,clear)
    above_end = _nearest_clear(model,raised,end,last_pitch,last_roll,clear)
    return _bridge_steps(model,(start,above_start,above_end,end),altitude,altitude<profile.safe_z,cancelled)


def _prefix(profile, plan, steps, world, initial, cancelled, alternatives):
    candidate = replace(plan,steps=steps,final_inventory=tuple(sorted(world.items())),final_records=None)
    run = plan_route(profile,candidate,initial,cancelled,max_alternatives=min(3,alternatives),_retrace=False)
    steps = list(run.plan.steps)
    guides = {id(step):run.samples[id(step)] for step in steps if step.kind=="move"}
    pose = run.model.forward(run.samples[id(steps[-1])][-1])
    return steps,guides,pose


def _via_witness(profile, plan, before_hover, world, initial, witness, pick, cancelled, alternatives):
    actions = witness.plan.steps
    pickup = next(i for i,step in enumerate(actions) if step.kind=="pick")
    delivery = next(i for i,step in enumerate(actions) if step.kind=="place")
    flight = actions[pickup+2:delivery-1]
    if not flight:
        raise MotionError("Il percorso di deposito non contiene un transito riutilizzabile.")
    open_grip = profile.arm.limits[5][0]
    model = witness.model
    guide = lambda step: tuple((*pose[:5],open_grip) for pose in witness.samples[id(step)])
    target = witness.origins[id(flight[0])]
    entrance = Step("move",target,"Avvicinamento al transito del recupero",inventory_clearance=flight[0].inventory_clearance)
    steps,guides,current = _prefix(profile,plan,(*before_hover,entrance),world,initial,cancelled,alternatives)
    before_flight = model.forward(guide(flight[0])[0])
    start_bridge,start_guides = _bridge(model,profile,current,before_flight,world,cancelled)
    guides.update(start_guides)
    steps.extend(start_bridge)
    for recorded in flight:
        step = replace(recorded,label="Transito guidato a pinza vuota")
        steps.append(step)
        guides[id(step)] = guide(recorded)
    descent = actions[delivery-1]
    step = replace(descent,label=f"Discesa guidata su {pick.site}")
    steps.extend((step,pick))
    guides[id(step)] = guide(descent)
    return steps,guides,actions[:delivery]


def _assemble(profile, plan, initial, cancelled, witness, pickup, delivery, steps, guides, recorded, suffix):
    for step in reversed(recorded):
        if step.kind=="move":
            inverse = replace(step,target=witness.origins[id(step)],label=f"Recupero da {pickup.site} · {step.label}")
            steps.append(inverse)
            guides[id(inverse)] = witness.samples[id(step)][::-1]
        else:
            steps.append(pickup if step.kind=="place" else delivery)
    assembled = replace(plan,steps=(*steps,*suffix))
    return ArticulatedRun(profile,assembled,initial,cancelled,_guided_moves=guides)


def _deposit_witness(profile, model, inventory, source, target, altitude, cancelled, alternatives, *, from_parking):
    above_source = (*profile.site_xyz(source)[:2],altitude)
    start = profile.home_xyz if from_parking else above_source
    pose = model.inverse(start,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,inventory))
    plan = transfer_plan(profile,start,inventory,[(source,target)],cruise_z=altitude)
    witness = plan_route(profile,plan,pose,cancelled,max_alternatives=min(4 if from_parking else 3,alternatives),
                         _retrace=False)
    if from_parking:
        descent = next((i for i,step in enumerate(witness.plan.steps) if step.kind=="move" and step.site==source),None)
        if descent is None or dist(witness.origins[id(witness.plan.steps[descent])],above_source)>1e-8:
            raise MotionError("La riproduzione dal parcheggio non raggiunge la colonna di destinazione.")
        # Reverse only the transfer, keeping the final pose above the board square.
        witness.plan = replace(witness.plan,start_xyz=above_source,steps=witness.plan.steps[descent:])
    return witness


def recovery_route(profile, plan, initial, cancelled, alternatives):
    picks = [i for i,s in enumerate(plan.steps) if s.kind=="pick" and s.site in profile.deposit_sites]
    if len(picks)!=1:
        raise MotionError("Il rigioco richiede un solo recupero dal deposito per piano.")
    pick_index = picks[0]
    place_index = pick_index+4
    if pick_index<2 or place_index+1>=len(plan.steps):
        raise MotionError("La sequenza di recupero è incompleta.")
    pick,place = plan.steps[pick_index],plan.steps[place_index]
    if place.kind!="place" or place.site in profile.deposit_sites or pick.piece!=place.piece:
        raise MotionError("La destinazione del recupero non è una casella di gioco.")
    hover,descent,lift = plan.steps[pick_index-2],plan.steps[pick_index-1],plan.steps[place_index+1]
    if (hover.kind!="move" or hover.site or descent.kind!="move" or descent.site!=pick.site
            or lift.kind!="move" or lift.site!=place.site):
        raise MotionError("Il recupero richiede le colonne di avvicinamento e di uscita.")
    prefix = plan.steps[:pick_index-1]
    world = dict(plan.start_inventory)
    held = None
    for step in prefix:
        if step.kind!="move":
            held = _grip(world,held,step)
    if held is not None or world.get(pick.site)!=pick.piece or place.site in world:
        raise MotionError("L'inventario prima del recupero non corrisponde al piano.")
    deposited = dict(world)
    del deposited[pick.site]
    deposited[place.site] = pick.piece
    altitude = hover.target[2]
    model = ArmModel.from_profile(profile)
    suffix = plan.steps[place_index+2:]

    def replay(witness):
        ending = model.forward(witness.samples[id(witness.plan.steps[-1])][-1])
        try:
            steps,guides,current = _prefix(profile,plan,prefix,world,initial,cancelled,alternatives)
            bridge,bridge_guides = _bridge(model,profile,current,ending,world,cancelled)
            guides.update(bridge_guides)
            steps.extend(bridge)
            return _assemble(profile,plan,initial,cancelled,witness,pick,place,steps,guides,witness.plan.steps,suffix)
        except _PlanningCancelled:
            raise
        except MotionError:
            steps,guides,recorded = _via_witness(profile,plan,prefix[:-1],world,initial,witness,pick,cancelled,alternatives)
        return _assemble(profile,plan,initial,cancelled,witness,pick,place,steps,guides,recorded,suffix)

    try:
        return replay(_deposit_witness(profile,model,deposited,place.site,pick.site,altitude,cancelled,
                                       alternatives,from_parking=False))
    except _PlanningCancelled:
        raise
    except MotionError:
        frame = profile.printed_frame
        if frame is None or frame.outer_tray_z is None or altitude>=profile.safe_z or alternatives<4:
            raise
    return replay(_deposit_witness(profile,model,deposited,place.site,pick.site,altitude,cancelled,
                                   alternatives,from_parking=True))
