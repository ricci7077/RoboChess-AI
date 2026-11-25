"""Preflight e riproduzione della catena cinematica sul banco virtuale."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from math import ceil, dist, pi

import chess
import numpy as np

from .geometry import MotionError, MotionProfile, Point
from .kinematics import ArmModel, ArmPose, JointPose
from .motion import MotionPlan, Step

SAMPLE_MM = 12.
LINK_RADII = (10., 22., 14., 12., 12.)
MAX_INCREMENT = .55


def obstacle_check(profile: MotionProfile, inventory: Mapping[str, chess.Piece]) -> Callable[[ArmPose], bool]:
    """Usa cilindri dei pezzi e inviluppi semplificati delle aste mobili."""
    sites = [(profile.site_xyz(site), piece) for site, piece in inventory.items()]
    centers = np.asarray([pos for pos, _ in sites], dtype=float).reshape(-1, 3)
    heights = np.asarray([profile.heights[piece.piece_type-1] for _, piece in sites])
    radii = np.asarray([profile.radii[piece.piece_type-1] for _, piece in sites])
    board_margin = (profile.board_mm / profile.square_mm - 7) / 2
    top = max(profile.capture_origin[2], profile.reserve_origin[2],
              profile.a1[2] + max(-board_margin * profile.file_rise_mm,
                                  (7 + board_margin) * profile.file_rise_mm)
              + max(-board_margin * profile.rank_rise_mm,
                    (7 + board_margin) * profile.rank_rise_mm))

    def clear(pose: ArmPose) -> bool:
        starts = np.asarray(pose.origins[1:-1])
        ends = np.asarray(pose.origins[2:])
        # L'ultimo volume termina sopra il TCP. Il controllo cartesiano
        # verifica separatamente pinza e pezzo trasportato fino al TCP.
        ends[-1] -= .45 * (ends[-1] - starts[-1])
        for start, end, radius in zip(starts, ends, LINK_RADII):
            delta = end - start
            if min(start[2], end[2]) < top + radius:
                for fraction in np.linspace(0, 1, 1 + max(1, ceil(np.linalg.norm(delta)/8))):
                    xyz = start + fraction * delta
                    if any(xyz[2] - radius < surface - 1e-6
                           for surface in profile.supports(tuple(xyz), radius)):
                        return False
            if not len(centers):
                continue
            # Limita il segmento all'intervallo di Z del cilindro dilatato.
            lower = centers[:, 2] - radius
            upper = centers[:, 2] + heights + radius
            spans_z = (max(start[2], end[2]) >= lower) & (min(start[2], end[2]) <= upper)
            if not spans_z.any():
                continue
            center = centers[spans_z, :2]
            if abs(delta[2]) > 1e-9:
                a = (lower[spans_z] - start[2]) / delta[2]
                b = (upper[spans_z] - start[2]) / delta[2]
                left, right = np.maximum(0., np.minimum(a,b)), np.minimum(1., np.maximum(a,b))
            else:
                left, right = 0., 1.
            length_sq = delta[:2] @ delta[:2]
            nearest = ((center-start[:2]) @ delta[:2])/length_sq if length_sq else 0.
            nearest = np.clip(nearest, left, right)
            closest = start[:2] + np.asarray(nearest)[..., None]*delta[:2]
            if (np.linalg.norm(center-closest, axis=1) < radius + radii[spans_z]).any():
                return False
        # Aste non contigue: campionamento degli inviluppi lungo ciascuna asta.
        # Le strutture a contatto presso lo stesso giunto sono escluse.
        for first, last in ((0, 2), (0, 3), (0, 4), (1, 4), (2, 4)):
            a = np.linspace(starts[first], ends[first], 12)
            b = np.linspace(starts[last], ends[last], 12)
            separation = np.linalg.norm(a[:, None] - b, axis=2)
            if separation.min() < LINK_RADII[first] + LINK_RADII[last] - 3.:
                return False
        return True

    return clear


class ArticulatedRun:
    """Allinea ogni campione del piano cartesiano a una posa di giunto verificata."""

    def __init__(self, profile: MotionProfile, plan: MotionPlan, initial: ArmPose):
        self.model = ArmModel(profile.arm_origin)
        self.samples: dict[int, tuple[JointPose, ...]] = {}
        self.origins: dict[int, Point] = {}
        position = plan.start_xyz
        pose = initial
        inventory = dict(plan.start_inventory)
        clear = obstacle_check(profile, inventory)
        if dist(pose.tcp, position) > 1e-5 or not clear(pose):
            raise MotionError("La posa iniziale del braccio virtuale non è libera o non coincide con il piano.")
        for step in plan.steps:
            if step.kind == "move":
                self.origins[id(step)] = position
                n = max(1, ceil(dist(position, step.target) / SAMPLE_MM))
                joints = [pose.joints]
                for index in range(1, n + 1):
                    t = index/n
                    target = tuple(a + (b-a)*t for a,b in zip(position, step.target))
                    def safe(candidate: ArmPose) -> bool:
                        return (dist(pose.joints[:5], candidate.joints[:5]) <= MAX_INCREMENT
                                and clear(candidate)
                                and clear(self.model.forward(tuple(
                                    (a+b)/2 for a,b in zip(pose.joints,candidate.joints)))))
                    try:
                        pose = self.model.inverse(target, previous=pose, grip=pose.joints[5],
                                                  preferred=pi, is_clear=safe)
                    except MotionError as exc:
                        raise MotionError(f"{step.label}: {exc}") from exc
                    joints.append(pose.joints)
                self.samples[id(step)] = tuple(joints)
                position = step.target
            else:
                grip = 1.5 if step.kind == "pick" else 0.
                pose = self.model.forward((*pose.joints[:5], grip))
                self.samples[id(step)] = (pose.joints,)
                if step.kind == "pick":
                    del inventory[step.site]
                else:
                    if step.piece is None:
                        raise MotionError("Deposito privo di un pezzo previsto.")
                    inventory[step.site] = step.piece
                clear = obstacle_check(profile, inventory)
                if not clear(pose):
                    raise MotionError(f"{step.label}: collisione con la scena aggiornata.")

    def at(self, step: Step, position: Point) -> ArmPose:
        samples = self.samples[id(step)]
        if len(samples) == 1:
            return self.model.forward(samples[0])
        start = self.origins[id(step)]
        length = dist(start, step.target)
        if not length:
            return self.model.forward(samples[-1])
        cursor = min(len(samples)-1, (len(samples)-1) * dist(start, position)/length)
        index = min(int(cursor), len(samples)-2)
        weight = cursor-index
        return self.model.forward(tuple(a+(b-a)*weight for a,b in zip(samples[index], samples[index+1])))
