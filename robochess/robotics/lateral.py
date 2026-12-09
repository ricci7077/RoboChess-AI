"""Experimental 500 mm board and right-side Desktop mounting."""
from __future__ import annotations

from .hybrid import LATERAL
from ..articulated import BASE_HIGH, BASE_LOW
from ..geometry import MotionError, MotionProfile

BOARD_MM = 500.
SQUARE_MM = 55.
BOARD_THICKNESS_MM = 18.  # Planning assumption until measured.
TRAY_PITCH_MM = 40.
TRAY_PLATE_MM = 9.
MOUNTINGS = tuple((offset, lift) for offset in (50., 65., 75.) for lift in (0., 18.))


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
        low=(-50., -100., table_z), high=(800., 600., 260.), safe_z=135.,
        heights=(*original.heights[:-1], 95.), radii=(*original.radii[:-1], 15.),
        capture_origin=(530., 320., table_z+TRAY_PLATE_MM),
        second_tray_origin=(530., 180., table_z+TRAY_PLATE_MM),
        tray_columns=3, tray_pitch_mm=TRAY_PITCH_MM,
        arm_origin=(base_x, BOARD_MM/2, base_z), arm_yaw_deg=180.,
        parking_xy=(400., 250.),
    )
