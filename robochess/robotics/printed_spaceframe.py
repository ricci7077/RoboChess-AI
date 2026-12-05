"""Linear elastic 3D frame screening with fixed supports and optional splice springs."""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
from math import ceil, dist, inf, isfinite, pi

import numpy as np

from .printed_braces import BRACE_OFFSET, BRACE_THICKNESS, BRACE_WIDTH, add, brace_layout
from .printed_frame import MATERIAL_DENSITY, axes, runs, splice_centers


ROBOT_MASS_KG = .9735
GRAVITY = 9.80665
YOUNG_MODULUS_MPA = 1000.


@dataclass(frozen=True)
class SpliceStiffness:
    """Independent bending and twisting stiffness around the member axes in N mm/rad."""

    bending: float
    twisting: float

    def __post_init__(self):
        if any(not isfinite(value) or value<=0. for value in (self.bending,self.twisting)):
            raise ValueError("Le rigidezze a flessione e torsione devono essere finite e positive.")

    def along_axis(self, axis):
        values = [self.bending]*3
        values[axis] = self.twisting
        return np.diag(values)


class SpliceAtMountError(ValueError):
    """The concentrated mount load cannot be assigned to one side of a splice."""


def _mount_station(frame):
    return (round(250.+frame.offset_x,8),250.,round(axes(frame)[-1],8))


def _check_splice_mount(mount, splices):
    if mount in splices:
        raise SpliceAtMountError("La staffa centrale coincide con una giunzione. Il modello richiede un attacco distribuito.")


def centerlines(frame):
    """Frame axes with diagonal attachments projected onto the post axes."""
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
        braces = brace_layout(frame)
        low,high = braces[0].start[2],braces[0].end[2]
        posts,top_lines = lines[:4],lines[4:]
        lines = []
        for start,end in posts:
            lower,upper = (*start[:2],low),(*start[:2],high)
            lines.extend(((start,lower),(lower,upper),(upper,end)))
        lines += top_lines
        offset = frame.section/2 + BRACE_OFFSET
        lines += [(add(brace.start,brace.normal,-offset),add(brace.end,brace.normal,-offset)) for brace in braces]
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


def _condensed_stiffness(matrix, retained, free):
    eliminated = np.setdiff1d(free,retained)
    cross = matrix[np.ix_(retained,eliminated)]
    stiffness = matrix[np.ix_(retained,retained)] - cross@np.linalg.solve(
        matrix[np.ix_(eliminated,eliminated)],cross.T)
    return (stiffness+stiffness.T)/2


def lowest_modes(matrix, free, nodal_mass, mount_node, offset_y=0.):
    translation = np.array([dof for dof in free if dof < 6*len(nodal_mass) and dof%6 < 3])
    nodes = translation//6
    at_mount = nodes==mount_node
    arm_translation = np.eye(len(translation))[at_mount]
    retained = translation
    if offset_y:
        mount_dof = 6*mount_node
        retained = np.r_[translation,mount_dof+3,mount_dof+5]
        # For a lever along Y, theta X moves the point along Z and theta Z along -X.
        lever = np.array([[0.,-offset_y],[0.,0.],[offset_y,0.]])
        arm_translation = np.column_stack((arm_translation,lever))
    stiffness = _condensed_stiffness(matrix,retained,free)
    if offset_y:
        flexibility = np.linalg.solve(stiffness,np.eye(len(retained)))
        shell_mass = np.diag(np.r_[nodal_mass[nodes],0.,0.])/1000.
    modes = []
    for payload in (0.,.05):
        arm_mass = ROBOT_MASS_KG+payload
        # Newtons and millimetres use kg / 1000 as the compatible mass unit.
        if offset_y:
            mass = shell_mass + arm_mass/1000.*(arm_translation.T@arm_translation)
            factor = np.linalg.cholesky(mass)
            weighted = factor.T@flexibility@factor
            inverse_squared,vectors = np.linalg.eigh((weighted+weighted.T)/2)
            if inverse_squared[-4] <= 0.:
                raise ValueError("Il modello modale eccentrico ha una frequenza non valida.")
            squared = 1./inverse_squared[-1:-5:-1]
            shapes = flexibility@factor@vectors[:,-1:-5:-1]
        else:
            scale = np.sqrt((nodal_mass[nodes] + arm_mass*at_mount)/1000.)
            squared,vectors = np.linalg.eigh(stiffness/scale[:,None]/scale[None,:])
            squared = squared[:4]
            shapes = vectors[:,:4]/scale[:,None]
        if squared[0] <= 0.:
            raise ValueError("Il modello modale ideale ha un modo senza rigidezza positiva.")
        displacements = shapes[:len(translation)]
        peak = np.linalg.norm(displacements.reshape(-1,3,4),axis=1).max(axis=0)
        mount = np.linalg.norm(arm_translation@shapes,axis=0)
        peak = np.maximum(peak,mount)
        modes.append({"hypothetical_payload_kg":payload,
                      "frequencies_hz":(np.sqrt(squared)/(2*pi)).tolist(),
                      "mount_to_max_displacement":(mount/peak).tolist()})
    return modes


def solve(frame, elements_per_member, point_force=(0.,0.,-9.5468), *,
          self_weight=True, modal=False, point_moment=(0.,0.,0.), splice_stiffness=None):
    return _solve_cases(frame,elements_per_member,((point_force,point_moment,self_weight),),
                        modal=modal,splice_stiffness=splice_stiffness)[0]


def _solve_cases(frame, elements_per_member, cases, *, modal, splice_stiffness=None):
    if elements_per_member < 2 or elements_per_member % 2:
        raise ValueError("Usa almeno due elementi per asta e un numero pari.")
    if splice_stiffness is not None and not isinstance(splice_stiffness,SpliceStiffness) and not splice_stiffness>0.:
        raise ValueError("La rigidezza rotazionale delle giunzioni deve essere positiva.")
    points = {}
    segments = []
    lines = centerlines(frame)
    mount = _mount_station(frame)
    eccentricity = np.array([0.,round(frame.offset_y,8),0.])
    load_point = np.asarray(mount)+eccentricity
    splices = {tuple(round(value,8) for value in position):axis
               for position,axis in splice_centers(frame)} if splice_stiffness is not None else {}
    for a,b in lines:
        changing = [axis for axis in range(3) if a[axis] != b[axis]]
        axis = changing[0]
        locations = {tuple(round(value,8) for value in a),tuple(round(value,8) for value in b)}
        line_coordinates = tuple(round(value,8) for key,value in enumerate(a) if key!=axis)
        if changing==[0] and line_coordinates==mount[1:] and a[0]<mount[0]<b[0]:
            locations.add(mount)
        if len(changing)==1:
            locations.update(point for point,splice_axis in splices.items() if splice_axis==axis
                             and a[axis] < point[axis] < b[axis]
                             and tuple(point[key] for key in range(3) if key!=axis)==line_coordinates)
        anchors = sorted(locations,key=lambda point: point[axis],reverse=a[axis]>b[axis])
        # Subdivide each interval between connections so a splice cannot create a sliver element.
        target_length = dist(a,b)/elements_per_member
        ordered = [anchors[0]]
        for start,end in zip(anchors,anchors[1:]):
            count = max(1,ceil(dist(start,end)/target_length-1e-8))
            ordered.extend(tuple(round(u+(v-u)*index/count,8) for u,v in zip(start,end))
                           for index in range(1,count+1))
        for xyz in ordered:
            if xyz not in points:
                points[xyz]=len(points)
        diagonal = len(changing)>1
        segments.extend((first,second,diagonal,axis) for first,second in zip(ordered,ordered[1:]))
    if not splices.keys() <= points.keys():
        raise ValueError("Una giunzione CAD non ricade sugli assi del modello FEM.")

    inertia = (frame.section**4-(frame.section-2*frame.wall)**4)/12.
    area = frame.section**2-(frame.section-2*frame.wall)**2
    torsion = frame.wall*(frame.section-frame.wall)**3
    w,t = BRACE_WIDTH,BRACE_THICKNESS
    brace_section = (w*t, w*t**3/12, w*t**3*(1/3-.21*(t/w)*(1-(t/w)**4/12)))
    density = MATERIAL_DENSITY[frame.material]/1e6
    e,nu = YOUNG_MODULUS_MPA,.35
    g = e/(2*(1+nu))
    physical_dofs = len(points)*6
    # Translations are shared. The higher-coordinate half has independent rotations.
    extra = {}
    if splice_stiffness not in (None,inf):
        extra = {point:physical_dofs+3*index for index,point in enumerate(splices)}
    n = physical_dofs+3*len(extra)
    matrix = np.zeros((n,n))
    nodal_mass = np.zeros(len(points))
    element_lengths = []
    for a,b,diagonal,axis in segments:
        a_section,i_section,j_section = brace_section if diagonal else (area,inertia,torsion)
        local,length = element(a,b,e,g,a_section,i_section,j_section)
        element_lengths.append(length)
        i,j = points[a]*6,points[b]*6
        dofs = [*range(i,i+6),*range(j,j+6)]
        if not diagonal and a in extra and splices[a]==axis:
            dofs[3:6] = range(extra[a],extra[a]+3)
        matrix[np.ix_(dofs,dofs)] += local
        half_mass = a_section*length*density/2
        nodal_mass[[points[a],points[b]]] += half_mass
    for point,split in extra.items():
        shared = points[point]*6+3
        rotation_pair = [*range(shared,shared+3),*range(split,split+3)]
        stiffness = (splice_stiffness.along_axis(splices[point]) if isinstance(splice_stiffness,SpliceStiffness)
                     else splice_stiffness*np.eye(3))
        matrix[np.ix_(rotation_pair,rotation_pair)] += np.kron([[1.,-1.],[-1.,1.]],stiffness)
    _check_splice_mount(mount, extra)
    base_axis = points[mount]*6
    loads = np.zeros((n,len(cases)))
    for column,(force,moment,self_weight) in enumerate(cases):
        if self_weight:
            loads[2:physical_dofs:6,column] = -nodal_mass*GRAVITY
        loads[base_axis:base_axis+3,column] += force
        loads[base_axis+3:base_axis+6,column] += moment+np.cross(eccentricity,force)
    floor = {index*6+dof for xyz,index in points.items() if xyz[2] == -frame.board_thickness for dof in range(6)}
    free = [i for i in range(n) if i not in floor]
    displacements = np.zeros_like(loads)
    # LAPACK factors the constrained matrix once for all load vectors.
    displacements[free] = np.linalg.solve(matrix[np.ix_(free,free)],loads[free])
    reactions = matrix@displacements-loads
    reactions[free] = 0.
    arms = np.asarray(list(points)) - load_point
    total_length = sum(dist(a,b) for a,b in lines)

    def resultant_moment(load):
        nodal = load.reshape((-1,6))
        return (nodal[:,3:] + np.cross(arms,nodal[:,:3])).sum(axis=0).tolist()

    reports = []
    for displacement,reaction,load in zip(displacements.T,reactions[:physical_dofs].T,loads[:physical_dofs].T):
        reports.append({
            "elements":len(segments),"rigid_nodes":len(points),"total_member_mm":total_length,
            "minimum_element_mm":min(element_lengths),
            "beam_load_node_mm":list(mount),"mount_load_point_mm":load_point.tolist(),
            "mount_delta_mm":(displacement[base_axis:base_axis+3] +
                              np.cross(displacement[base_axis+3:base_axis+6],eccentricity)).tolist(),
            "mount_rotation_rad":displacement[base_axis+3:base_axis+6].tolist(),
            "support_force_n":reaction.reshape((-1,6))[:,:3].sum(axis=0).tolist(),
            "loaded_force_n":load.reshape((-1,6))[:,:3].sum(axis=0).tolist(),
            "support_moment_about_mount_nmm":resultant_moment(reaction),
            "loaded_moment_about_mount_nmm":resultant_moment(load),
        })
        if splice_stiffness is not None:
            joint_response = []
            for point,split in extra.items():
                shared = points[point]*6+3
                relative = displacement[split:split+3]-displacement[shared:shared+3]
                joint_response.append({"center_mm":point,"axis":splices[point],
                                       "relative_rotation_rad":relative.tolist(),
                                       "norm_rad":float(np.linalg.norm(relative))})
            reports[-1].update(splices=len(splices),splice_rotations=joint_response,
                               max_splice_rotation_rad=max((joint["norm_rad"] for joint in joint_response),default=0.))
    if modal:
        reports[0]["modal"] = lowest_modes(matrix,free,nodal_mass,base_axis//6,eccentricity[1])
    return reports


def study(frame):
    alt = []
    for kind in ("Portale","Quattro montanti","Reticolare"):
        candidate = replace(frame,architecture=kind)
        service_load = (0.,3.,-9.5468)
        samples = [solve(candidate,n,service_load,modal=True) for n in (2,4)]
        moments = ((1000.,0.,0.),(0.,1000.,0.),(0.,0.,1000.))
        cases = ((service_load,(0.,0.,0.),True),*(((0.,0.,0.),moment,False) for moment in moments))
        service, *torque = _solve_cases(candidate,8,cases,modal=True)
        samples.append(service)
        alt.append({"architecture":kind,"samples":samples,"unit_moments":torque})
    return {"height_mm":frame.height,"material_scenario":"E=1000 MPa, nu=.35, homogeneous shell",
            "diagonals":"Solid rectangular weak-axis screen, reduced laps and eccentric anchors not modeled",
            "modal_scenario":{"nominal_robot_kg":ROBOT_MASS_KG,
                              "material_density_kg_m3":MATERIAL_DENSITY[frame.material]*1000.,
                              "scope":"Undamped; beam mass at nodes and nominal arm mass at the virtual mount; intrinsic arm inertia, compliant joints and motor excitation omitted"},
            "unit_moment_scenario":"1 N m about each global axis in isolation at the central mount; no force or self-weight",
            "fixed_feet":True,"rigid_joints":True,"loads":"9.5468 N vertical, 3 N hypothetical lateral and shell self-weight",
            "architectures":alt}


def _splice_reference(frame, reference_stiffness):
    if reference_stiffness is None:
        inertia = (frame.section**4-(frame.section-2*frame.wall)**4)/12.
        reference_stiffness = YOUNG_MODULUS_MPA*inertia/runs(frame)[-1].length
    if not isfinite(reference_stiffness) or reference_stiffness<=0.:
        raise ValueError("La rigidezza di riferimento deve essere finita e positiva.")
    return reference_stiffness


def splice_study(frame, reference_stiffness=None):
    """Sweep idealized internal splices on one configuration, with unchanged fixed feet."""
    locations = [point for point,_ in splice_centers(frame)]
    _check_splice_mount(_mount_station(frame), {tuple(round(value,8) for value in point) for point in locations})
    moment = (0.,0.,1000.)
    cases = (((0.,3.,-9.5468),(0.,0.,0.),True),((0.,0.,0.),moment,False))
    central_span = runs(frame)[-1].length
    reference_stiffness = _splice_reference(frame,reference_stiffness)
    configurations = []
    for ratio in (None,10.,1.,.1):
        stiffness = inf if ratio is None else ratio*reference_stiffness
        samples = []
        for elements in (4,8):
            service,twist = _solve_cases(frame,elements,cases,modal=True,splice_stiffness=stiffness)
            samples.append({"subdivisions_per_centerline":elements,"service":service,"unit_torsion":twist})
        configurations.append({"stiffness_ratio":ratio,
                               "stiffness_nmm_rad":None if ratio is None else stiffness,"samples":samples})
    return {"architecture":frame.architecture,"height_mm":frame.height,"central_span_mm":central_span,
            "mount_offset_xy_mm":[frame.offset_x,frame.offset_y],
            "reference_nmm_rad":reference_stiffness,"splice_centers_mm":locations,
            "scope":"Hypothetical linear rotational springs at CAD splices; continuous translations, rigid corner joints and fixed feet. The load point follows X and Y offsets at beam-axis elevation.",
            "scenarios":configurations}


_SERVICE_FORCE = (0., 3., -9.5468)
_UNIT_MOMENTS = ((1000., 0., 0.), (0., 1000., 0.), (0., 0., 1000.))


def directional_splice_response(frame, stiffness):
    """Solve the same service and unit moment cases for a chosen stiffness pair."""
    cases = ((_SERVICE_FORCE, (0., 0., 0.), True),
             *(((0., 0., 0.), moment, False) for moment in _UNIT_MOMENTS))
    samples = []
    for elements in (4,8):
        service,*unit_moments = _solve_cases(frame,elements,cases,modal=True,splice_stiffness=stiffness)
        balance = []
        for result in (service,*unit_moments):
            force = np.add(result["support_force_n"],result["loaded_force_n"])
            moment = np.add(result["support_moment_about_mount_nmm"],result["loaded_moment_about_mount_nmm"])
            balance.append((max(map(abs,force)),max(map(abs,moment))))
        samples.append({"subdivisions_per_centerline":elements,"mount_delta_mm":service["mount_delta_mm"],
                        "minimum_element_mm":service["minimum_element_mm"],
                        "frequencies_hz":service["modal"][0]["frequencies_hz"],
                        "unit_moment_mount_rotation_rad":[row["mount_rotation_rad"] for row in unit_moments],
                        "max_force_residual_n":max(row[0] for row in balance),
                        "max_moment_residual_nmm":max(row[1] for row in balance)})
    return {"service_force_n": _SERVICE_FORCE, "unit_moment_cases_nmm": _UNIT_MOMENTS,
            "samples": samples}


def directional_splice_study(frame, reference_stiffness=None):
    """Screen the independently adjustable effective spring constants at CAD splices."""
    reference = _splice_reference(frame, reference_stiffness)
    configurations = []
    for bending, twisting in product((.1, 1., 10.), repeat=2):
        stiffness = SpliceStiffness(bending * reference, twisting * reference)
        response = directional_splice_response(frame, stiffness)
        configurations.append({"bending_ratio": bending, "twisting_ratio": twisting,
                               "samples": response["samples"]})
    return {"reference_nmm_rad": reference, "height_mm": frame.height, "splices": len(splice_centers(frame)),
            "scope": "Hypothetical spring stiffness separately along and across each member axis; fixed feet and rigid corner nodes.",
            "service_force_n": _SERVICE_FORCE, "unit_moment_cases_nmm": _UNIT_MOMENTS,
            "scenarios": configurations}
