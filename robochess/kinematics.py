"""Catena del RoArm-M3-S nel riferimento ROS, in millimetri e radianti."""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable
from math import acos, atan2, cos, dist, hypot, pi, sin

import numpy as np

from .geometry import MotionError, Point, point

# Origini e assi di roarm_m3.xacro, Waveshare roarm_ws @ 40dbd84.
# Le rotazioni nominali di 90° sono espresse con pi/2.
UPPER = (236.815, 30.002)
FOREARM = 144.586
WRIST = (53.653, 15.147)
TCP_OFFSET = 115.428
BASE_HEIGHT = 70.1
SHOULDER_HEIGHT = BASE_HEIGHT + 51.959
LIMITS = ((-pi, pi), (-pi/2, pi/2), (-1., 2.95), (-pi/2, pi/2), (-pi, pi), (0., 1.5))
JointPose = tuple[float, float, float, float, float, float]


def rotate(x: float, y: float, angle: float) -> tuple[float, float]:
    c, s = cos(angle), sin(angle)
    return c*x-s*y, s*x+c*y


@dataclass(frozen=True)
class ArmPose:
    joints: JointPose
    origins: tuple[Point, ...]
    jaws: tuple[tuple[Point, Point], tuple[Point, Point]]

    @property
    def tcp(self) -> Point:
        return self.origins[-1]


@dataclass(frozen=True)
class ArmModel:
    """Catena equivalente al modello ROS. Il montaggio è una posa virtuale."""
    origin: Point = (-29., 145., -55.)

    def __post_init__(self) -> None:
        object.__setattr__(self, "origin", point(self.origin))

    def forward(self, joints: JointPose) -> ArmPose:
        if len(joints) != 6 or any(not lo <= value <= hi for value, (lo, hi) in zip(joints, LIMITS)):
            raise MotionError("Assetto esterno ai limiti articolari del modello ROS.")
        base, shoulder, elbow, wrist, roll, grip = joints
        planar = shoulder + elbow
        pitch = planar + wrist
        up1, out1 = rotate(*UPPER, shoulder)
        up2, out2 = rotate(FOREARM, 0., planar)
        up3, out3 = rotate(*WRIST, pitch)
        up4, out4 = rotate(TCP_OFFSET, 0., pitch)
        x, y, z = self.origin
        c, s = cos(base), sin(base)

        def world(up: float, out: float) -> Point:
            return (x + c*out, y + s*out, z + up)

        origins = (
            self.origin, world(BASE_HEIGHT, 0.), world(SHOULDER_HEIGHT, 0.),
            world(SHOULDER_HEIGHT + up1, out1),
            world(SHOULDER_HEIGHT + up1 + up2, out1 + out2),
            world(SHOULDER_HEIGHT + up1 + up2 + up3, out1 + out2 + out3),
            world(SHOULDER_HEIGHT + up1 + up2 + up3 + up4, out1 + out2 + out3 + out4),
        )
        tip = np.asarray(origins[-1])
        axis = np.asarray((c*sin(pitch), s*sin(pitch), cos(pitch)))
        transverse = np.asarray((-s, c, 0.))
        normal = transverse*cos(roll) + np.cross(axis, transverse)*sin(roll)
        # Segmenti grafici delle ganasce, apertura sintetica.
        width = 20. - 8.*grip
        jaws = tuple((tuple(tip - 28.*axis + side*20.*normal), tuple(tip + side*width*normal))
                     for side in (-1., 1.))
        return ArmPose(joints, origins, jaws)

    def solutions(self, target: Point, *, grip: float = 0., roll: float = 0.,
                  preferred: float = pi, pitch_window: float = pi) -> list[JointPose]:
        """Esplora il pitch e risolve analiticamente i due rami spalla-gomito."""
        x, y, z = (a-b for a,b in zip(point(target), self.origin))
        radius = hypot(x, y)
        base = atan2(y, x)
        up = z - SHOULDER_HEIGHT
        upper_length = hypot(*UPPER)
        correction = atan2(UPPER[1], UPPER[0])
        result = []
        # Anelli attorno all'orientamento richiesto, incluse le due rappresentazioni del pitch.
        pitches = [preferred]
        for index in range(1, 37):
            offset = pitch_window * index / 36
            pitches.extend((preferred-offset, preferred+offset))
        for yaw, radial in ((base, radius), (atan2(-y, -x), -radius)):
            for pitch in pitches:
                delta_up, delta_out = rotate(WRIST[0]+TCP_OFFSET, WRIST[1], pitch)
                a, b = up-delta_up, radial-delta_out
                cosine = (a*a+b*b-upper_length**2-FOREARM**2)/(2*upper_length*FOREARM)
                if abs(cosine) > 1. + 1e-10:
                    continue
                bend = acos(max(-1., min(1., cosine)))
                for elbow_bend in (bend, -bend):
                    theta = atan2(b, a) - atan2(FOREARM*sin(elbow_bend),
                                                upper_length + FOREARM*cos(elbow_bend))
                    shoulder = (theta-correction+pi)%(2*pi)-pi
                    elbow = elbow_bend + correction
                    wrist = (pitch-shoulder-elbow+pi)%(2*pi)-pi
                    joints = (yaw, shoulder, elbow, wrist, roll, grip)
                    if all(lo <= value <= hi for value,(lo,hi) in zip(joints,LIMITS)):
                        result.append(joints)
        return result

    def inverse(self, target: Point, *, previous: ArmPose | None = None, grip: float = 0.,
                preferred: float = pi, pitch_window: float = pi,
                is_clear: Callable[[ArmPose], bool] | None = None) -> ArmPose:
        candidates = self.solutions(target, grip=grip, preferred=preferred, pitch_window=pitch_window)
        if not candidates:
            raise MotionError(f"Utensile fuori dalla portata del modello articolato: {target}.")

        def rank(joints: JointPose) -> float:
            pitch = sum(joints[1:4])
            error = abs((pitch-preferred+pi)%(2*pi)-pi)
            continuity = dist(previous.joints[:5], joints[:5]) if previous else 0.
            return error + 3.*continuity

        for joints in sorted(candidates, key=rank):
            pose = self.forward(joints)
            if dist(pose.tcp, target) <= 1e-5 and (is_clear is None or is_clear(pose)):
                return pose
        raise MotionError(f"Nessun assetto articolare libero per {target}.")
