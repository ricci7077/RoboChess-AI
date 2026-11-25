"""Preflight e riproduzione della catena cinematica sul banco virtuale."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from math import ceil, dist, pi, radians, sqrt
from threading import Event

import chess
import numpy as np

from .geometry import MotionError, MotionProfile, Point
from .kinematics import ArmModel, ArmPose, JointPose
from .motion import MotionPlan, Step, _clear_segment

SAMPLE_MM = 12.
LINK_RADII = (10., 22., 14., 12., 12.)
MAX_INCREMENT = .55


class TrajectoryError(MotionError):
    def __init__(self, cause: str, target: Point):
        super().__init__(cause)
        self.target = target


def obstacle_check(profile: MotionProfile, inventory: Mapping[str, chess.Piece]) -> Callable[[ArmPose], bool]:
    """Usa cilindri dei pezzi e inviluppi semplificati delle aste mobili."""
    sites = [(profile.site_xyz(site), piece) for site, piece in inventory.items()]
    centers = np.asarray([pos for pos, _ in sites], dtype=float).reshape(-1, 3)
    heights = np.asarray([profile.heights[piece.piece_type-1] for _, piece in sites])
    radii = np.asarray([profile.radii[piece.piece_type-1] for _, piece in sites])
    board_margin = (profile.board_mm / profile.square_mm - 7) / 2
    top = max(profile.capture_origin[2], profile.reserve_origin[2],
              profile.table_z if profile.table_z is not None else -float("inf"),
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
        for start, end, radius in zip(starts, ends, profile.arm.link_radii):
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
            if separation.min() < profile.arm.link_radii[first] + profile.arm.link_radii[last] - 3.:
                return False
        return True

    return clear


class ArticulatedRun:
    """Allinea ogni campione del piano cartesiano a una posa di giunto verificata."""

    def __init__(self, profile: MotionProfile, plan: MotionPlan, initial: ArmPose,
                 cancelled: Event | None = None):
        self.plan = plan
        self.model = ArmModel.from_profile(profile)
        self.samples: dict[int, tuple[JointPose, ...]] = {}
        self.origins: dict[int, Point] = {}
        position = plan.start_xyz
        pose = initial
        inventory = dict(plan.start_inventory)
        clear = obstacle_check(profile, inventory)
        if dist(pose.tcp, position) > 1e-5 or not clear(pose):
            raise MotionError("La posa iniziale del braccio virtuale non è libera o non coincide con il piano.")
        for step in plan.steps:
            if cancelled is not None and cancelled.is_set():
                raise MotionError("Pianificazione annullata.")
            if step.kind == "move":
                self.origins[id(step)] = position
                n = max(1, ceil(dist(position, step.target) / SAMPLE_MM))
                joints = [pose.joints]
                for index in range(1, n + 1):
                    if cancelled is not None and cancelled.is_set():
                        raise MotionError("Pianificazione annullata.")
                    t = index/n
                    target = tuple(a + (b-a)*t for a,b in zip(position, step.target))
                    def safe(candidate: ArmPose) -> bool:
                        if dist(pose.joints[:5], candidate.joints[:5]) > MAX_INCREMENT or not clear(candidate):
                            return False
                        midpoint = self.model.forward(tuple((a+b)/2 for a,b in zip(pose.joints,candidate.joints)))
                        expected = tuple((a+b)/2 for a,b in zip(pose.tcp,target))
                        return clear(midpoint) and dist(midpoint.tcp,expected) <= profile.position_tolerance_mm
                    try:
                        height_room = max(0., target[2] - profile.site_xyz(step.site)[2] - 45.) if step.site else 1000.
                        window = min(pi, radians(profile.grip_tilt_deg + height_room))
                        pose = self.model.inverse(target, previous=pose, grip=pose.joints[5],
                                                  preferred=pi, pitch_window=window, is_clear=safe)
                    except MotionError as exc:
                        raise TrajectoryError(f"{step.label}: {exc}", target) from exc
                    joints.append(pose.joints)
                self.samples[id(step)] = tuple(joints)
                position = step.target
            else:
                grip = profile.arm.limits[5][0]
                if step.kind == "pick":
                    diameter = 2 * profile.radii[step.piece.piece_type-1]
                    if not profile.arm.jaw_closed_mm <= diameter <= profile.arm.jaw_open_mm:
                        raise MotionError(f"{step.label}: il diametro del pezzo eccede la corsa della pinza.")
                    grip = self.model.grip_angle(diameter)
                before = pose.joints
                pose = self.model.forward((*before[:5], grip))
                self.samples[id(step)] = (before, pose.joints)
                if step.kind == "pick":
                    del inventory[step.site]
                else:
                    if step.piece is None:
                        raise MotionError("Deposito privo di un pezzo previsto.")
                    inventory[step.site] = step.piece
                clear = obstacle_check(profile, inventory)
                if not clear(pose):
                    raise MotionError(f"{step.label}: collisione con la scena aggiornata.")

    def at(self, step: Step, position: Point, grip_progress: float = 1.) -> ArmPose:
        samples = self.samples[id(step)]
        if step.kind != "move":
            before, after = samples
            fraction = grip_progress * grip_progress * (3 - 2 * grip_progress)
            return self.model.forward((*before[:5], before[5] + (after[5]-before[5])*fraction))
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


class JointRun:
    """Interpolazione cubica sincrona validata prima della riproduzione."""

    def __init__(self, profile: MotionProfile, current: ArmPose, target: JointPose,
                 inventory: Mapping[str, chess.Piece]):
        self.model = ArmModel.from_profile(profile)
        self.start = current.joints
        self.target = target
        self.elapsed = 0.
        self.model.forward(target)
        clear = obstacle_check(profile, inventory)
        angular = max(abs(a-b) for a,b in zip(self.start, target))
        self.duration = max(.24, 1.5*angular/radians(45), sqrt(6*angular/radians(110)))
        # La stessa curva è verificata ogni 1° al massimo in spazio dei giunti.
        count = max(1, ceil(angular / radians(1)))
        previous = current
        for index in range(count+1):
            pose = self.pose(index/count)
            profile.check_bounds(pose.tcp)
            if not clear(pose) or pose.tcp[2] < profile.surface_z(pose.tcp):
                raise TrajectoryError(f"Collisione nell'interpolazione articolare ({index}/{count}).",pose.tcp)
            # L'envelope cartesiana dell'utensile vale anche nel controllo diretto.
            step = Step("move", pose.tcp, "Controllo articolare")
            if min(previous.tcp[2], pose.tcp[2]) >= profile.safe_z:
                _clear_segment(profile, previous.tcp, step, inventory, None)
            elif dist(previous.tcp, pose.tcp) > 1e-6:
                _clear_segment(profile, pose.tcp, step, inventory, None)
            previous = pose

    def pose(self, fraction: float) -> ArmPose:
        return self.model.forward(tuple(a+(b-a)*fraction for a,b in zip(self.start,self.target)))

    def tick(self, seconds: float) -> tuple[ArmPose, bool]:
        self.elapsed += seconds
        t = min(1., self.elapsed/self.duration)
        return self.pose(t*t*(3-2*t)), t == 1.
