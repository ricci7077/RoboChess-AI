"""Linear elastic 3D frame screening with ideal fixed supports and rigid nodes."""
from __future__ import annotations

from dataclasses import replace
from math import dist

import numpy as np

from .printed_frame import MATERIAL_DENSITY, axes


def centerlines(frame):
    """Axes of the complete structure. Diagonals belong to the conceptual lattice."""
    x, y, top = axes(frame)
    bottom = -frame.board_thickness
    portal = frame.architecture=="Portale"
    lines = [((a,b,bottom),(a,b,top)) for a in x for b in ((250.,) if portal else y)]
    lines.append(((x[0],250.,top),(x[1],250.,top)))
    if not portal:
        lines.extend(((x[0],b,top),(x[1],b,top)) for b in y)
        lines.extend(((a,first,top),(a,second,top)) for a in x
                     for first,second in ((y[0],250.),(250.,y[1])))
    if frame.architecture=="Reticolare":
        mid = bottom + (top-bottom)/2
        # Split the posts at their diagonal nodes so the lattice is connected.
        posts,top_lines = lines[:4],lines[4:]
        lines = [line for low,high in posts for middle in ((low[0],low[1],mid),)
                 for line in ((low,middle),(middle,high))]
        lines += top_lines
        lines += [((x[0],b,mid),(x[1],b,top)) for b in y]
        lines += [((a,y[0],mid),(a,y[1],top)) for a in x]
    return lines


def element(a, b, e, g, area, inertia, torsion):
    direction = np.subtract(b,a)
    length = np.linalg.norm(direction)
    ex = direction/length
    reference = (0.,0.,1.) if abs(ex[2]) < .9 else (0.,1.,0.)
    ey = np.cross(reference,ex)
    ey /= np.linalg.norm(ey)
    orientation = np.stack((ex,ey,np.cross(ex,ey)))
    rotate = np.kron(np.eye(4),orientation)
    stiffness = np.zeros((12,12))
    simple = np.array([[1.,-1.],[-1.,1.]])
    stiffness[np.ix_((0,6),(0,6))] = e*area/length*simple
    stiffness[np.ix_((3,9),(3,9))] = g*torsion/length*simple
    l = length
    bending = (e*inertia/l**3)*np.array([[12,6*l,-12,6*l],[6*l,4*l*l,-6*l,2*l*l],
                                        [-12,-6*l,12,-6*l],[6*l,2*l*l,-6*l,4*l*l]])
    stiffness[np.ix_((1,5,7,11),(1,5,7,11))] = bending
    handed = np.array([1.,-1.,1.,-1.])
    stiffness[np.ix_((2,4,8,10),(2,4,8,10))] = bending*handed[:,None]*handed[None,:]
    return rotate.T@stiffness@rotate,length


def solve(frame, elements_per_member, point_force=(0.,0.,-9.5468), *, self_weight=True):
    if elements_per_member < 2 or elements_per_member % 2:
        raise ValueError("Usa almeno due elementi per asta e un numero pari.")
    points = {}
    segments = []
    lines = centerlines(frame)
    for a,b in lines:
        stations = [tuple(round(u+(v-u)*i/elements_per_member,8) for u,v in zip(a,b))
                    for i in range(elements_per_member+1)]
        for xyz in stations:
            if xyz not in points:
                points[xyz]=len(points)
        segments.extend(zip(stations,stations[1:]))

    inertia = (frame.section**4-(frame.section-2*frame.wall)**4)/12.
    area = frame.section**2-(frame.section-2*frame.wall)**2
    torsion = frame.wall*(frame.section-frame.wall)**3
    density = MATERIAL_DENSITY[frame.material]/1e6
    e,nu = 1000.,.35
    g = e/(2*(1+nu))
    n = len(points)*6
    matrix, force = np.zeros((n,n)), np.zeros(n)
    for a,b in segments:
        local,length = element(a,b,e,g,area,inertia,torsion)
        i,j = points[a]*6,points[b]*6
        dofs = [*range(i,i+6),*range(j,j+6)]
        matrix[np.ix_(dofs,dofs)] += local
        if self_weight:
            weight = area*length*density*9.80665
            force[[i+2,j+2]] -= weight/2
    top = round(axes(frame)[-1],8)
    base_axis = points[(250.,250.,top)]*6
    force[base_axis:base_axis+3] += point_force
    floor = {index*6+dof for xyz,index in points.items() if xyz[2] == -frame.board_thickness for dof in range(6)}
    free = [i for i in range(n) if i not in floor]
    result = np.zeros(n)
    result[free] = np.linalg.solve(matrix[np.ix_(free,free)],force[free])
    reaction = matrix@result-force
    return {"elements":len(segments),"rigid_nodes":len(points),"total_member_mm":sum(dist(a,b) for a,b in lines),
            "mount_delta_mm":result[base_axis:base_axis+3].tolist(),
            "support_force_n":reaction.reshape((-1,6))[:,:3].sum(axis=0).tolist(),
            "loaded_force_n":force.reshape((-1,6))[:,:3].sum(axis=0).tolist()}


def study(frame):
    alt = [{"architecture":kind,
            "samples":[solve(replace(frame,architecture=kind),n,(0.,3.,-9.5468)) for n in (2,4,8)]}
           for kind in ("Portale","Quattro montanti","Reticolare")]
    return {"height_mm":frame.height,"material_scenario":"E=1000 MPa, nu=.35, homogeneous shell",
            "fixed_feet":True,"rigid_joints":True,"loads":"9.5468 N vertical, 3 N hypothetical lateral and shell self-weight",
            "architectures":alt}
