"""Phase 1 P01 geometry, transforms and runtime envelopes for Hybrid simulation."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache, lru_cache
import gzip
import json
from math import isfinite
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ..geometry import MotionProfile, Point


HYBRID = "OVERHEAD_HYBRID"
PRINTED = "OVERHEAD"  # Persisted by released versions and historical reports.
LATERAL = "DESKTOP_LATERAL_500"
CONFIGURATIONS = (
    ("DESKTOP", "Desktop — Configurazione originale"),
    (LATERAL, "Desktop — Laterale 50 cm"),
    (PRINTED, "Overhead — Full 3D Printed"),
    (HYBRID, "Overhead — Hybrid Metal Frame"),
)


def configuration_id(name):
    return PRINTED if name == "OVERHEAD_PRINTED" else name


@cache
def phase1():
    path = Path(__file__).with_name("data") / "hybrid_p01.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


@dataclass(frozen=True)
class HybridFrame:
    height: float = 567.5
    camera: Point = (250., -300., 667.5)
    camera_support: bool = True

    def __post_init__(self):
        if type(self.height) not in (int, float) or self.height not in mount_heights():
            raise ValueError("Altezza Hybrid ammessa da 552,5 a 582,5 mm in passi di 5 mm.")
        if (not isinstance(self.camera, (tuple, list)) or len(self.camera) != 3
                or not all(type(v) in (int, float) and isfinite(v) and abs(v) <= 1500 for v in self.camera)
                or self.camera[2] < 150 or type(self.camera_support) is not bool):
            raise ValueError("Posizione o supporto della webcam virtuale Hybrid non validi.")
        object.__setattr__(self, "camera", tuple(self.camera))


@cache
def mount_heights():
    shim = phase1()["shim"]
    maximum = shim["beam_floor_z"] - shim["plate_thickness"]
    step = shim["shim_step"]
    return tuple(maximum - shim["shim_max"] + index * step
                 for index in range(round(shim["shim_max"] / step) + 1))


def nominal_profile() -> MotionProfile:
    from ..geometry import MotionProfile

    source = phase1()
    return MotionProfile.from_mapping({**source["profile"], "configuration": HYBRID,
                                       "hybrid_frame": HybridFrame(camera=tuple(source["camera"]))})


@dataclass(frozen=True)
class OrientedBox:
    center: Point
    half: Point
    axes: tuple[Point, Point, Point]

    def local(self, point: Point) -> Point:
        delta = [a-b for a, b in zip(point, self.center)]
        return tuple(sum(a*b for a, b in zip(axis, delta)) for axis in self.axes)

    def corners(self):
        return np.asarray(self.center) + (_SIGNS * self.half) @ np.asarray(self.axes)

    def overlaps(self, low, high):
        axes = np.vstack((np.eye(3), self.axes))
        # P01 braces rotate in one vertical plane. The common world/brace axis
        # reduces the separating axes to the normals of the two rectangles.
        center = (np.asarray(low) + high)/2
        half = (np.asarray(high) - low)/2
        distance = np.abs(axes @ (center - self.center))
        radius = np.abs(axes) @ half + np.abs(axes @ np.asarray(self.axes).T) @ self.half
        return bool(np.all(distance < radius - 1e-5))


_SIGNS = np.array([(-1,-1,-1), (1,-1,-1), (1,1,-1), (-1,1,-1),
                   (-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)])


@cache
def oriented_steel():
    return tuple(OrientedBox(tuple(box[0]), tuple(box[1]), tuple(map(tuple, box[2])))
                 for part in phase1()["parts"].values() if (box := part["oriented"]))


def diagonal_collision_checker():
    from ..articulated import _support_collision_checker, _touches_box

    models = oriented_steel()
    cubes = [model.corners() for model in models]
    envelope = _support_collision_checker(tuple((tuple(cube.min(axis=0)), tuple(cube.max(axis=0))) for cube in cubes))

    def collides(start, end, padding):
        rounding = 1e-4  # Cover quantisation of the STEP-derived brace axes.
        expanded = tuple(value + rounding for value in padding) if isinstance(padding, tuple) else padding + rounding
        if not envelope(start, end, expanded):
            return False
        # With the isotropic link padding this is an expanded OBB in brace axes.
        # With anisotropic padding, project the world expansion onto each brace axis.
        return any(_touches_box(model.local(start), model.local(end), tuple(-v for v in model.half),
                                model.half, tuple(sum(abs(a)*v for a, v in zip(axis, expanded)) for axis in model.axes)
                                if isinstance(expanded, tuple) else expanded) for model in models)

    return collides


def _transform(profile, name, left):
    source = phase1()
    if name.startswith("V_"):
        key = "capture_origin" if left else "second_tray_origin"
        origin = getattr(profile, key)
        return np.asarray(origin) - source["profile"][key], 1.
    shim = source["shim"]
    height = profile.hybrid_frame.height
    if name == "M01":
        shift = height - (shim["beam_floor_z"] - shim["plate_thickness"] - shim["shim_total"])
        return np.array((0., 0., shift)), 1.
    if name.startswith("M02_"):
        seat = shim["beam_floor_z"]
        scale = (seat - height - shim["plate_thickness"]) / shim["shim_total"]
        return np.array((0., 0., seat*(1.-scale))), scale
    return np.zeros(3), 1.


def _parts(profile):
    for name, part in phase1()["parts"].items():
        if not profile.hybrid_frame.camera_support and (name == "P05" or name.startswith("S03_webcam")):
            continue
        low, _ = part["boxes"][0] if part["boxes"] else ((0., 0., 0.), None)
        offset, scale = _transform(profile, name, low[0] < 250.)
        if scale:
            yield name, part, offset, np.array((1., 1., scale))


@lru_cache(maxsize=12)
def collision_boxes(profile):
    steel, stands = [], []
    for name, part, offset, scale in _parts(profile):
        if name.startswith("V_") and int(name[2:]) > 12:
            continue  # The pocket surface is handled by MotionProfile.supports.
        target = stands if name.startswith("V_") else steel
        target.extend((tuple(lo * scale + offset), tuple(hi * scale + offset)) for lo, hi in part["boxes"])
    return tuple(steel), tuple(stands)


@lru_cache(maxsize=8)
def scene_triangles(profile):
    scene = []
    for name, part, offset, scale in _parts(profile):
        vertices = np.asarray(part["vertices"]) * scale + offset
        triangles = vertices[np.asarray(part["triangles"])]
        color = ((58, 112, 105) if name.startswith("V_") else (173, 131, 72) if name.startswith("M0")
                 else (151, 110, 93) if name.startswith("D0") else (109, 133, 153))
        scene.append((triangles, color))
    return tuple(scene)


@lru_cache(maxsize=8)
def envelope_vertices(profile):
    return tuple(_SIGNS * (np.subtract(high, low)/2) + (np.add(low, high)/2)
                 for boxes in collision_boxes(profile) for low, high in boxes) + tuple(
                     box.corners() for box in oriented_steel())


def validate_layout(profile):
    """Reject static overlaps after relocating board or deposits."""
    from ..geometry import MotionError

    steel, _ = collision_boxes(profile)
    m = (profile.board_mm/profile.square_mm - 7.)/2
    along = np.subtract(profile.square_xyz(7), profile.a1)/7
    across = np.subtract(profile.square_xyz(56), profile.a1)/7
    corners = np.asarray([profile.a1 + x*along + y*across
                          for x in (-m, 7+m) for y in (-m, 7+m)])
    board = corners.min(axis=0) - (0., 0., profile.board_thickness_mm), corners.max(axis=0)

    def hits(first, second):
        return all(min(hi, end) - max(lo, start) > 1e-5 for lo, hi, start, end in zip(
            *first, *second))

    if any(hits(board, box) for box in steel) or any(
            diagonal.overlaps(*board) for diagonal in oriented_steel()):
        raise MotionError("La scacchiera interseca il telaio Hybrid.")
    plates = []
    for name, part, offset, scale in _parts(profile):
        if name.startswith("V_"):
            low, high = part["boxes"][0]
            envelope = low*scale+offset, high*scale+offset
            if any(hits(envelope, box) for box in (*steel, board)) or any(
                    diagonal.overlaps(*envelope) for diagonal in oriented_steel()):
                raise MotionError("Un deposito interseca la scacchiera o il telaio Hybrid.")
            if int(name[2:]) > 12:
                if any(hits(envelope, plate) for plate in plates):
                    raise MotionError("Due vassoi Hybrid si sovrappongono.")
                plates.append(envelope)
