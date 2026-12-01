"""Plan a checked empty-grip connection between a capture's two transfers."""
from __future__ import annotations

from dataclasses import replace
from math import ceil, dist, radians
from random import Random

from ..articulated import ArticulatedRun, _check_cancelled, obstacle_check, plan_route
from ..geometry import MotionError
from ..motion import Step, _inventory_cruise_floor, transfer_plan


def _interpolate(start, end, fraction):
    return tuple(a+(b-a)*fraction for a,b in zip(start,end))


def _subdivisions(start, end, increment):
    return max(1,ceil(max(abs(a-b) for a,b in zip(start,end))/increment))


def _joint_path(profile, start, end, clear, floor, cancelled, model):
    rng = Random(601)
    roots = (start.joints[:5],end.joints[:5])
    trees = [([root],[None]) for root in roots]
    open_grip = start.joints[5]

    def valid(joints):
        pose = model.forward((*joints,open_grip))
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
    for i in range(4096):
        _check_cancelled(cancelled)
        side = i%2
        left,right = trees[side],trees[1-side]
        target = right[0][0] if i%10==0 else tuple(rng.uniform(lo,hi) for lo,hi in profile.arm.limits[:5])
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
                    return path
                break
    raise MotionError("Il raccordo a pinza vuota non è stato trovato entro il limite della ricerca.")


def _bridge(profile, model, start, end, scene, cancelled):
    floor = max(profile.a1[2]+158.,_inventory_cruise_floor(profile,scene,None)+1.)
    path = _joint_path(profile,start,end,obstacle_check(profile,scene),floor,cancelled,model)
    steps,guides = [],{}
    previous = start
    for begin,finish in zip(path,path[1:]):
        count = _subdivisions(begin,finish,radians(.375))
        for i in range(1,count+1):
            _check_cancelled(cancelled)
            pose = model.forward((*_interpolate(begin,finish,i/count),start.joints[5]))
            if dist(pose.tcp,previous.tcp)<=1e-8:
                raise MotionError("Il raccordo richiede una rotazione senza traslazione.")
            step = Step("move",pose.tcp,"Raccordo a pinza vuota dopo la cattura",inventory_clearance=True)
            steps.append(step)
            guides[id(step)] = (previous.joints,pose.joints)
            previous = pose
    return steps,guides


def capture_route(profile, plan, initial, cancelled):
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
    deposit = plan_route(profile,first,initial,cancelled,max_alternatives=4,_retrace=False,
                         _refine_tray_departure=True)
    model = deposit.model
    start = model.forward(deposit.samples[id(deposit.plan.steps[-1])][-1])
    scene = dict(deposit.plan.final_inventory)
    home = model.inverse(profile.home_xyz,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,scene))
    second = transfer_plan(profile,profile.home_xyz,scene,[(actions[2].site,actions[3].site)],cruise_z=altitude)
    finish = plan_route(profile,second,home,cancelled,max_alternatives=8,_retrace=False)
    descent = next(i for i,step in enumerate(finish.plan.steps)
                   if step.kind=="move" and step.site==actions[2].site)
    tail = finish.plan.steps[descent:]
    end = model.forward(finish.samples[id(tail[0])][0])
    bridge,guides = _bridge(profile,model,start,end,scene,cancelled)
    original = iter(actions)

    def preserve(run,steps):
        for step in steps:
            if step.kind=="move":
                guides[id(step)] = run.samples[id(step)]
                yield step
            else:
                action = next(original)
                if (action.kind,action.site,action.target,action.piece)!=(step.kind,step.site,step.target,step.piece):
                    raise MotionError("Il raccordo ha alterato un'azione dell'inventario.")
                yield action

    assembled = replace(plan,steps=(*preserve(deposit,deposit.plan.steps),*bridge,*preserve(finish,tail)))
    accepted = ArticulatedRun(profile,assembled,initial,cancelled,_guided_moves=guides)
    accepted.used_alternative = True
    accepted.alternatives_tested = deposit.alternatives_tested+finish.alternatives_tested+1
    accepted.original_waypoints = plan.waypoints
    return accepted
