"""Configurazione sperimentale del RoArm capovolto, soltanto per simulazione."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from math import atan2, ceil, cos, hypot, pi, radians, sin

from ..geometry import MotionProfile, Point
from ..kinematics import ArmModel, ArmPose, JointPose, rotate
from .printed_mount import MountCorrection
from .printed_frame import (
    TRAY_BASE_BELOW_SEAT, TRAY_PLATE_LENGTH, TRAY_PLATE_THICKNESS, TRAY_PLATE_WIDTH,
    TRAY_STAND_LENGTH, TRAY_STAND_SPACING, TRAY_STAND_WIDTH, Frame, bounds,
)


HEIGHTS = (250, 300, 350, 400, 450, 500, 550, 600)


@dataclass(frozen=True)
class OverheadArmModel(ArmModel):
    """Applica Rz(imbardata) Rx(pi) alla catena espressa nel riferimento locale."""

    mount_correction: MountCorrection | None = None

    @cached_property
    def mount_transform(self):
        return self.mount_correction.transforms(self.origin) if self.mount_correction is not None else None

    def to_world(self, point: Point) -> Point:
        x, y = rotate(point[0], -point[1], radians(self.yaw_deg))
        a, b, c = self.origin
        nominal = (a + x, b + y, c - point[2])
        return self.mount_transform[0](nominal) if self.mount_transform is not None else nominal

    def to_local(self, point: Point) -> Point:
        if self.mount_transform is not None:
            point = self.mount_transform[1](point)
        x, y = rotate(point[0] - self.origin[0], point[1] - self.origin[1], -radians(self.yaw_deg))
        return (x, -y, self.origin[2] - point[2])

    @cached_property
    def local_down(self) -> Point:
        x, y, z = self.to_world((0., 0., 0.))
        return self.to_local((x, y, z - 1.))

    def forward(self, joints: JointPose) -> ArmPose:
        local = ArmModel((0., 0., 0.), self.geometry).forward(joints)
        tilt = self.pitch_error(joints, pi) if self.mount_transform is not None else None
        return ArmPose(joints, tuple(map(self.to_world, local.origins)),
                       tuple(tuple(map(self.to_world, jaw)) for jaw in local.jaws), 0., tilt)

    def solutions(self, target: Point, *, grip: float = 0., roll: float = 0.,
                  preferred: float = pi, pitch_window: float = pi,
                  increments: int = 36) -> list[JointPose]:
        local = ArmModel((0., 0., 0.), self.geometry)
        point = self.to_local(target)
        standard = local.solutions(point, grip=grip, roll=roll, preferred=pi-preferred,
                                   pitch_window=pitch_window, increments=increments)
        if self.mount_correction is None or self.mount_correction.tilt_deg == 0. or preferred != pi:
            return standard
        x, y, z = self.local_down
        bearing = atan2(point[1], point[0])
        pitch = atan2(x*cos(bearing) + y*sin(bearing), z)
        aligned = [joints for value in (pitch, -pitch)
                   for joints in local.solutions(point, grip=grip, roll=roll, preferred=value, pitch_window=0.)
                   if self.pitch_error(joints, preferred) <= pitch_window + 1.e-8]
        return list(dict.fromkeys((*aligned, *standard)))

    def pitch_error(self, joints: JointPose, preferred: float) -> float:
        if self.mount_correction is not None and self.mount_correction.tilt_deg != 0. and preferred == pi:
            bearing, pitch = joints[0], sum(joints[1:4])
            forward = (cos(bearing)*sin(pitch), sin(bearing)*sin(pitch), cos(pitch))
            a, b, c = self.local_down
            x, y, z = forward
            return atan2(hypot(y*c-z*b, z*a-x*c, x*b-y*a), x*a+y*b+z*c)
        return super().pitch_error(joints, pi-preferred)


def profile(height: float = 575., *, board_offset: float = 0., tray_z: float = 0.,
            tray_distance: float = 40., tray_columns: int = 5,
            tray_start_y: float = 150.) -> MotionProfile:
    # Solo altezza e base del re, lato della tavola e passo sono misurati.
    # Le sagome sintetiche sostituibili consentono una prima campagna ripetibile.
    return MotionProfile(configuration="OVERHEAD", square_mm=55., board_mm=500.,
                         a1=(57.5, 57.5, 0.), low=(-210., -100., -25.),
                         high=(700., 600., max(320., height)), safe_z=max(158., tray_z + 155.),
                         heights=(40., 49., 55., 46., 64., 95.),
                         radii=(11., 13., 13., 13., 14., 15.),
                         grip_heights=(19., 26., 27., 22., 32., 45.),
                         capture_origin=(-tray_distance, tray_start_y, tray_z),
                         second_tray_origin=(500.+tray_distance, tray_start_y, tray_z),
                         tray_pitch_mm=39., tray_columns=tray_columns, tray_yaw_deg=90.,
                         arm_origin=(250.+board_offset, 250., height), parking_xy=(250., 100.))


def support_boxes(profile: MotionProfile, *, include_raised_trays: bool = True) -> tuple[tuple[Point, Point], ...]:
    """Ingombri virtuali nel riferimento della tavola, in millimetri."""
    if profile.hybrid_frame is not None:
        from .hybrid import collision_boxes

        steel, stands = collision_boxes(profile)
        return steel + stands if include_raised_trays else steel
    if profile.printed_frame is not None:
        boxes = bounds(profile.printed_frame)
        return boxes + raised_tray_support_boxes(profile) if include_raised_trays else boxes
    z = profile.arm_origin[2] + 3.
    base_z = -profile.board_thickness_mm
    width = profile.support_width_mm
    center = profile.arm_origin[1]
    y0, y1 = center-width/2, center+width/2
    return (
        ((-165.-width/2, y0, base_z), (-165.+width/2, y1, z+width)),
        ((665.-width/2, y0, base_z), (665.+width/2, y1, z+width)),
        ((-165.-width/2, y0, z), (665.+width/2, y1, z+width)),
    )


def tray_plate_centers(profile: MotionProfile):
    """Six five-pocket plates, with the pocket floor on the deposit plane."""
    plates = []
    sites = profile.deposit_sites
    for start in range(0, len(sites), 5):
        x, y, z = profile.site_xyz(sites[start + 2])
        plates.append(((x,y,z-TRAY_BASE_BELOW_SEAT+TRAY_PLATE_THICKNESS/2),sites[start:start+5]))
    return plates


def tray_plate_surfaces(profile: MotionProfile):
    """Top of each printed plate, with its own CAD elevation and sites."""
    dx,dy = TRAY_PLATE_WIDTH/2,TRAY_PLATE_LENGTH/2
    for (x,y,z),sites in tray_plate_centers(profile):
        top = z+TRAY_PLATE_THICKNESS/2
        yield ((x-dx,y-dy,top),(x+dx,y-dy,top),(x+dx,y+dy,top),(x-dx,y+dy,top)),sites


def tray_stands(profile: MotionProfile):
    floor = -profile.printed_frame.board_thickness
    stands = []
    for (x,y,mid),_ in tray_plate_centers(profile):
        underside = mid-TRAY_PLATE_THICKNESS/2
        height = underside-floor
        for offset in (-TRAY_STAND_SPACING,TRAY_STAND_SPACING):
            stands.append(((x,y+offset,floor+height/2),height))
    return stands


def raised_tray_support_boxes(profile: MotionProfile) -> tuple[tuple[Point, Point], ...]:
    if profile.hybrid_frame is not None:
        from .hybrid import collision_boxes

        return collision_boxes(profile)[1]
    if profile.printed_frame is None or profile.printed_frame.tray_z == 0:
        return ()
    return tuple(((x-TRAY_STAND_WIDTH/2,y-TRAY_STAND_LENGTH/2,z-height/2),
                  (x+TRAY_STAND_WIDTH/2,y+TRAY_STAND_LENGTH/2,z+height/2))
                 for (x,y,z),height in tray_stands(profile))


def tray_support_conflicts(profile: MotionProfile):
    """Report plates whose conservative envelope intersects printed supports."""
    boxes = support_boxes(profile)
    conflicts = []
    for center, sites in tray_plate_centers(profile):
        half = (TRAY_PLATE_WIDTH/2,TRAY_PLATE_LENGTH/2,TRAY_PLATE_THICKNESS/2)
        if any(all(a < c+h and b > c-h for a,b,c,h in zip(low,high,center,half)) for low,high in boxes):
            conflicts.append(sites)
    return conflicts

def camera_candidates(profile: MotionProfile) -> tuple[Point, ...]:
    """Posizioni ipotetiche della camera, orientata verso il centro di gioco."""
    height = profile.arm_origin[2] + 100.
    if profile.hybrid_frame is not None:
        return (profile.hybrid_frame.camera,)
    if profile.printed_frame is not None:
        return (profile.printed_frame.camera, (500., -160., height), (-140., 250., height))
    return ((250., -300., height), (500., -160., height), (-140., 250., height))


def camera_visibility(profile: MotionProfile, pose: ArmPose, camera: Point) -> dict[str, bool]:
    """Visibilità geometrica dei quattro centri agli angoli, raggi contro solidi."""
    import chess
    from ..articulated import _capsules_overlap, _touches_box
    from .hybrid import diagonal_collision_checker

    links = tuple(zip(pose.origins[1:-1], pose.origins[2:], profile.arm.link_radii))
    boxes = support_boxes(profile)
    diagonals = diagonal_collision_checker() if profile.hybrid_frame is not None else None
    return {
        chess.square_name(corner): not (
            any(_touches_box(camera, target, low, high, 0.) for low, high in boxes)
            or (diagonals is not None and diagonals(camera, target, 0.))
            or any(_capsules_overlap(camera, target, a, b, radius) for a, b, radius in links)
            or any(_capsules_overlap(camera, target, a, b, profile.arm.jaw_thickness_mm/2)
                   for a, b in pose.jaws)
        ) for corner in (chess.A1, chess.H1, chess.A8, chess.H8)
        for target in (profile.square_xyz(corner),)
    }


def center_detours(profile: MotionProfile, start: Point, end: Point, *, inventory_clearance: bool = False):
    """Archi alla quota di trasporto per attraversare la zona vicina all'asse."""
    x, y, _ = profile.arm_origin
    a = atan2(start[1]-y, start[0]-x)
    b = atan2(end[1]-y, end[0]-x)
    short = (b-a+pi) % (2*pi) - pi
    if abs(short)<radians(20.) or (not inventory_clearance and min(start[2],end[2])<profile.safe_z):
        return
    sweep = (short, short-2*pi if short > 0 else short+2*pi)
    radius = max(85., min(hypot(start[0]-x, start[1]-y), hypot(end[0]-x, end[1]-y)))
    for arc in sweep:
        pieces = ceil(abs(arc) / radians(24.))
        if pieces < 2:
            continue
        z = max(start[2], end[2])
        points = tuple((x + radius*cos(a + arc*i/pieces), y + radius*sin(a + arc*i/pieces), z)
                       for i in range(pieces+1))
        if all(all(lo <= v <= hi for lo,v,hi in zip(profile.low,p,profile.high)) for p in points):
            yield tuple(p for p in points if p not in (start,end))


def printed_profile(frame: Frame) -> MotionProfile:
    """L'altezza H è riferita al piano di gioco e alla faccia di appoggio virtuale."""
    from dataclasses import replace
    from ..geometry import MotionError

    p = profile(frame.height, board_offset=frame.offset_x, tray_z=frame.tray_z,
                tray_distance=frame.tray_distance, tray_start_y=frame.tray_y)
    return replace(p, board_thickness_mm=frame.board_thickness, printed_frame=frame,
                   arm_yaw_deg=frame.arm_yaw_deg,
                   safe_z=max(p.safe_z,(frame.outer_tray_z or frame.tray_z)+155.),
                   arm_origin=(250.+frame.offset_x,250.+frame.offset_y,frame.height-1.))
