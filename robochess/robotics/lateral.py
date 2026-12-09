"""Experimental 500 mm board and right-side Desktop mounting."""
from __future__ import annotations

from functools import lru_cache
from math import atan2, pi, radians

import chess

from .hybrid import LATERAL
from ..articulated import BASE_HIGH, BASE_LOW
from ..geometry import MotionError, MotionProfile

BOARD_MM = 500.
SQUARE_MM = 55.
BOARD_THICKNESS_MM = 18.  # Planning assumption until measured.
TRAY_PITCH_MM = 40.
TRAY_PLATE_MM = 9.
KING_HEIGHT_MM = 95.
# Planning assumption until measured. With the 35 mm Desktop value the gripper body
# (fifth link envelope, from 39.94 mm above the TCP) would enter the 95 mm king.
# 60 mm keeps that clearance with the ±3 mm grip tolerance of the coverage campaign.
KING_GRIP_MM = 60.
MOUNTINGS = tuple((offset, lift) for offset in (50., 65., 75.) for lift in (0., 18.))


@lru_cache(maxsize=4096)
def grasp_reach(profile: MotionProfile, site: str, kind: int) -> str:
    """Kinematic class of a contact pose without obstacles: ok, inclinazione or estensione.

    The carried piece must stay vertical at contact. Near the far files the vertical pose
    exists only with the base turned by 180° and the arm reaching back. Below the 260 mm
    ceiling that family is connected to the cruise only near the base axis and at full
    extension, so those poses cannot be reached with a continuous motion: ``inclinazione``.
    """
    from ..kinematics import ArmModel

    model = ArmModel.from_profile(profile)
    target = profile.grip_target(site, kind)
    bearing = atan2(target[1]-profile.arm_origin[1], target[0]-profile.arm_origin[0]) - radians(profile.arm_yaw_deg)
    if any(abs((joints[0]-bearing+pi) % (2*pi) - pi) < 1e-6 for joints in model.solutions(target, pitch_window=0.)):
        return "ok"
    if model.solutions(target, pitch_window=radians(profile.grip_tilt_deg)):
        return "inclinazione"
    return "estensione"


PIECE_NAMES = {chess.PAWN: "pedone", chess.KNIGHT: "cavallo", chess.BISHOP: "alfiere",
               chess.ROOK: "torre", chess.QUEEN: "donna", chess.KING: "re"}
REACH_NOTES = {"inclinazione": "la presa verticale richiesta dal pezzo agganciato non è raggiungibile",
               "estensione": "la casella è oltre la portata del braccio"}


def unreachable_grasps(profile: MotionProfile, sites) -> list[str]:
    """Board contacts outside the arm's reach, as Italian notes for the operator."""
    notes = []
    for site, kind in sites:
        reach = grasp_reach(profile, site, kind)
        if reach != "ok":
            notes.append(f"{site} ({PIECE_NAMES[kind]}): {REACH_NOTES[reach]}")
    return notes


def lateral_profile(offset_mm: float = 50., riser_mm: float = 0.) -> MotionProfile:
    """Axes X toward h and Y toward rank 8, zero Z at the playing surface."""
    center = (BOARD_MM - 7*SQUARE_MM)/2
    table_z = -BOARD_THICKNESS_MM
    base_x = BOARD_MM + offset_mm
    # The ROS base mesh is in the first rotating joint's frame.
    original = MotionProfile()
    if offset_mm < BASE_HIGH[0] + original.clearance_mm or riser_mm < 0:
        raise MotionError("La base laterale interseca l'ingombro della tavola o del banco.")
    base_z = table_z + riser_mm - original.arm.base_height - BASE_LOW[2]
    return MotionProfile(
        configuration=LATERAL,
        board_mm=BOARD_MM, square_mm=SQUARE_MM, a1=(center, center, 0.),
        table_z=table_z, board_thickness_mm=BOARD_THICKNESS_MM,
        # The cruise clears a king while carrying a king, as the profile validation requires.
        low=(-50., -100., table_z), high=(800., 600., 260.), safe_z=KING_HEIGHT_MM+KING_GRIP_MM+original.clearance_mm,
        heights=(*original.heights[:-1], KING_HEIGHT_MM), radii=(*original.radii[:-1], 15.),
        grip_heights=(*original.grip_heights[:-1], KING_GRIP_MM),
        capture_origin=(530., 320., table_z+TRAY_PLATE_MM),
        second_tray_origin=(530., 180., table_z+TRAY_PLATE_MM),
        tray_columns=3, tray_pitch_mm=TRAY_PITCH_MM,
        arm_origin=(base_x, BOARD_MM/2, base_z), arm_yaw_deg=180.,
        parking_xy=(400., 250.),
    )
