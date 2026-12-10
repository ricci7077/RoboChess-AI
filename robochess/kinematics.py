"""Catena del RoArm-M3-S nel riferimento ROS, in millimetri e radianti."""
from __future__ import annotations

from dataclasses import dataclass, field
from collections.abc import Callable
from math import acos, atan2, cos, dist, hypot, pi, radians, sin

import numpy as np

from .geometry import ArmGeometry, MotionError, MotionProfile, Point, ROS_LIMITS, number, point

# Origini e assi di roarm_m3.xacro, Waveshare roarm_ws @ 40dbd84.
# Le rotazioni nominali di 90° sono espresse con pi/2.
UPPER = (236.815, 30.002)
FOREARM = 144.586
WRIST = (53.653, 15.147)
TCP_OFFSET = 115.428
BASE_HEIGHT = 70.1
SHOULDER_HEIGHT = BASE_HEIGHT + 51.959
LIMITS = ROS_LIMITS
JointPose = tuple[float, float, float, float, float, float]


def rotate(x: float, y: float, angle: float) -> tuple[float, float]:
    c, s = cos(angle), sin(angle)
    return c*x-s*y, s*x+c*y


@dataclass(frozen=True)
class ArmPose:
    joints: JointPose
    origins: tuple[Point, ...]
    jaws: tuple[tuple[Point, Point], tuple[Point, Point]]
    down_pitch: float = pi
    world_tilt_rad: float | None = None

    @property
    def tcp(self) -> Point:
        return self.origins[-1]

    @property
    def tilt(self) -> float:
        """Errore angolare rispetto alla verticale orientata verso il basso."""
        if self.world_tilt_rad is not None:
            return self.world_tilt_rad
        return abs((sum(self.joints[1:4]) - self.down_pitch + pi) % (2*pi) - pi)


@dataclass(frozen=True)
class ArmModel:
    """Catena equivalente al modello ROS. Il montaggio è una posa virtuale."""
    origin: Point = (-29., 145., -55.)
    geometry: ArmGeometry = field(default_factory=ArmGeometry)
    yaw_deg: float = 0.

    def __post_init__(self) -> None:
        object.__setattr__(self, "origin", point(self.origin))
        if not number(self.yaw_deg):
            raise MotionError("Orientamento della base non valido.")

    @classmethod
    def from_profile(cls, profile: MotionProfile) -> ArmModel:
        if profile.is_overhead:
            from .robotics.overhead import OverheadArmModel

            return OverheadArmModel(profile.arm_origin, profile.arm, profile.arm_yaw_deg, profile.mount_correction)
        return cls(profile.arm_origin, profile.arm, profile.arm_yaw_deg)

    def pitch_error(self, joints: JointPose, preferred: float) -> float:
        return abs((sum(joints[1:4])-preferred+pi)%(2*pi)-pi)

    def down_error(self, joints: JointPose) -> float:
        return self.pitch_error(joints, pi)

    def joint_margin(self, joints: JointPose) -> float:
        return min(min(value-lo, hi-value) for value, (lo, hi) in zip(joints[:5], self.geometry.limits))

    def singularity_margin(self, pose: ArmPose) -> float:
        """Determinante normalizzato del problema a pitch fissato (0 = singolare)."""
        horizontal = hypot(pose.tcp[0]-self.origin[0], pose.tcp[1]-self.origin[1])
        elbow = pose.joints[2] - atan2(self.geometry.upper[1], self.geometry.upper[0])
        return min(1., horizontal / 50.) * abs(sin(elbow))

    def grip_angle(self, gap_mm: float) -> float:
        g = self.geometry
        lo, hi = g.limits[5]
        ratio = (g.jaw_open_mm-gap_mm)/(g.jaw_open_mm-g.jaw_closed_mm)
        return lo + (hi-lo)*max(0., min(1., ratio))

    def forward(self, joints: JointPose) -> ArmPose:
        geometry = self.geometry
        if len(joints) != 6 or any(not lo <= value <= hi for value, (lo, hi) in zip(joints, geometry.limits)):
            raise MotionError("Assetto esterno ai limiti articolari del modello ROS.")
        base, shoulder, elbow, wrist, roll, grip = joints
        planar = shoulder + elbow
        pitch = planar + wrist
        up1, out1 = rotate(*geometry.upper, shoulder)
        up2, out2 = rotate(geometry.forearm, 0., planar)
        up3, out3 = rotate(*geometry.wrist, pitch)
        up4, out4 = rotate(geometry.tcp, 0., pitch)
        x, y, z = self.origin
        bearing = base + radians(self.yaw_deg)
        c, s = cos(bearing), sin(bearing)
        shoulder_height = geometry.base_height + geometry.shoulder_offset

        def world(up: float, out: float) -> Point:
            return (x + c*out, y + s*out, z + up)

        origins = (
            self.origin, world(geometry.base_height, 0.), world(shoulder_height, 0.),
            world(shoulder_height + up1, out1),
            world(shoulder_height + up1 + up2, out1 + out2),
            world(shoulder_height + up1 + up2 + up3, out1 + out2 + out3),
            world(shoulder_height + up1 + up2 + up3 + up4, out1 + out2 + out3 + out4),
        )
        tip = np.asarray(origins[-1])
        a0, a1, a2 = c*sin(pitch), s*sin(pitch), cos(pitch)
        b0, b1, b2 = -s, c, 0.
        axis = np.asarray((a0, a1, a2))
        transverse = np.asarray((b0, b1, b2))
        # np.cross(axis, transverse) with NumPy's own operation order (bit-identical), without the
        # per-call overhead of the general routine: this runs for every sampled pose of the planner.
        binormal = np.asarray((a1*b2 - a2*b1, a2*b0 - a0*b2, a0*b1 - a1*b0))
        normal = transverse*cos(roll) + binormal*sin(roll)
        # Segmenti grafici delle ganasce, apertura sintetica.
        lo, hi = geometry.limits[5]
        fraction = (grip-lo)/(hi-lo)
        width = (geometry.jaw_open_mm*(1-fraction)+geometry.jaw_closed_mm*fraction)/2
        jaws = tuple((tuple(tip - geometry.jaw_length_mm*axis + side*geometry.jaw_open_mm/2*normal),
                      tuple(tip + side*width*normal))
                     for side in (-1., 1.))
        return ArmPose(joints, origins, jaws)

    def solutions(self, target: Point, *, grip: float = 0., roll: float = 0.,
                  preferred: float = pi, pitch_window: float = pi,
                  increments: int = 36) -> list[JointPose]:
        """Esplora il pitch e risolve analiticamente i due rami spalla-gomito."""
        x, y, z = (a-b for a,b in zip(point(target), self.origin))
        x, y = rotate(x, y, -radians(self.yaw_deg))
        geometry = self.geometry
        radius = hypot(x, y)
        base = atan2(y, x)
        up = z - geometry.base_height - geometry.shoulder_offset
        upper_length = hypot(*geometry.upper)
        correction = atan2(geometry.upper[1], geometry.upper[0])
        forearm = geometry.forearm
        result = []
        # Anelli attorno all'orientamento richiesto, incluse le due rappresentazioni del pitch.
        pitches = [preferred]
        for index in range(1, increments+1 if pitch_window else 1):
            offset = pitch_window * index / increments
            pitches.extend((preferred-offset, preferred+offset))
        for yaw, radial in ((base, radius), (atan2(-y, -x), -radius)):
            for pitch in pitches:
                delta_up, delta_out = rotate(geometry.wrist[0]+geometry.tcp, geometry.wrist[1], pitch)
                a, b = up-delta_up, radial-delta_out
                cosine = (a*a+b*b-upper_length**2-forearm**2)/(2*upper_length*forearm)
                if abs(cosine) > 1. + 1e-10:
                    continue
                bend = acos(max(-1., min(1., cosine)))
                for elbow_bend in (bend, -bend):
                    theta = atan2(b, a) - atan2(forearm*sin(elbow_bend),
                                                upper_length + forearm*cos(elbow_bend))
                    shoulder = (theta-correction+pi)%(2*pi)-pi
                    elbow = elbow_bend + correction
                    wrist = (pitch-shoulder-elbow+pi)%(2*pi)-pi
                    joints = (yaw, shoulder, elbow, wrist, roll, grip)
                    if all(lo <= value <= hi for value,(lo,hi) in zip(joints,geometry.limits)):
                        result.append(joints)
        return result

    def inverse(self, target: Point, *, previous: ArmPose | None = None, grip: float = 0.,
                preferred: float = pi, pitch_window: float = pi,
                is_clear: Callable[[ArmPose], bool] | None = None) -> ArmPose:
        candidates = self.solutions(target, grip=grip, preferred=preferred, pitch_window=pitch_window)
        if not candidates:
            raise MotionError(f"Utensile fuori dalla portata del modello articolato: {target}.")

        def rank(joints: JointPose) -> float:
            error = self.pitch_error(joints, preferred)
            continuity = dist(previous.joints[:5], joints[:5]) if previous else 0.
            return error + 3.*continuity

        for joints in sorted(candidates, key=rank):
            pose = self.forward(joints)
            if dist(pose.tcp, target) <= 1e-5 and (is_clear is None or is_clear(pose)):
                return pose
        raise MotionError(f"Nessun assetto articolare libero per {target}.")
