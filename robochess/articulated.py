"""Preflight e riproduzione della catena cinematica sul banco virtuale."""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from functools import cache
from math import atan2, ceil, cos, degrees, dist, hypot, pi, radians, sin, sqrt
from threading import Event
from typing import Protocol

import chess
import numpy as np

from .geometry import MotionError, MotionProfile, Point
from .kinematics import ArmModel, ArmPose, JointPose
from .motion import MotionPlan, Step, _clear_segment, _grip, inventory_cruise_plans, raised_tray_profile
from .robotics.hybrid import LATERAL

SAMPLE_MM = 12.
MAX_INCREMENT = .55
INTERPOLATION_INCREMENT = radians(5.)
# Lateral fallback search: gripper rolls around the current one and edges re-checked after a rejection.
LAYERED_ROLL_INCREMENT = radians(15.)
LAYERED_ROLL_STEPS = 6
LAYERED_EDGE_RETRIES = 64
# Support sets up to this size are prefiltered with plain Python comparisons instead of NumPy.
SMALL_BOX_SET = 16
JOINT_LABELS = ("Base", "Spalla", "Gomito", "Polso", "Rotazione pinza")
# Inviluppo dei vertici di base_link.stl, Waveshare roarm_ws @ 40dbd84, mm.
# L'origine della mesh coincide con il primo giunto, non con il piano del banco.
BASE_LOW = (-56., -40.8, -71.1)
BASE_HIGH = (42.522, 40.8, 1.5)


class TrajectoryError(MotionError):
    def __init__(self, cause: str, target: Point, *, step_index: int | None = None,
                 step: Step | None = None, piece: chess.Piece | None = None,
                 constraints: tuple[str, ...] = ()):
        super().__init__(cause, target=target)
        self.step_index = step_index
        self.step = step
        self.piece = piece
        self.constraints = constraints


class _PlanningCancelled(MotionError):
    pass


class PoseCheck(Protocol):
    def __call__(self, pose: ArmPose, contact: str = "", held: chess.Piece | None = None) -> bool: ...


def _check_cancelled(cancelled: Event | None) -> None:
    if cancelled is not None and cancelled.is_set():
        raise _PlanningCancelled("Pianificazione annullata.")


def _touches_box(start: Point, end: Point, low: Point, high: Point, padding: float | Point) -> bool:
    first, last = 0., 1.
    paddings = padding if isinstance(padding,tuple) else (padding,)*3
    for a, b, lo, hi, pad in zip(start, end, low, high, paddings):
        lo, hi = lo - pad, hi + pad
        if abs(b - a) < 1e-9:
            if not lo <= a <= hi:
                return False
            continue
        left, right = sorted(((lo - a) / (b - a), (hi - a) / (b - a)))
        first, last = max(first, left), min(last, right)
        if first > last:
            return False
    return True


def _support_collision_checker(boxes: tuple[tuple[Point, Point], ...]):
    coordinates = np.asarray(boxes,dtype=float).reshape(-1,2,3)
    bottom = min((low[2] for low,_ in boxes),default=float("inf"))
    top = max((high[2] for _,high in boxes),default=-float("inf"))

    few = len(boxes) <= SMALL_BOX_SET

    @cache
    def expanded(radius: float):
        return coordinates[:,0]-radius,coordinates[:,1]+radius

    @cache
    def expanded_boxes(radius: float):
        # The same float64 bounds as expanded(), as Python floats for the short scalar loop.
        low, high = expanded(radius)
        return tuple(zip(map(tuple, low.tolist()), map(tuple, high.tolist()), boxes))

    def collides(start: Point, end: Point, padding: float | Point) -> bool:
        z_pad = padding[2] if isinstance(padding,tuple) else padding
        if min(start[2],end[2])>top+z_pad or max(start[2],end[2])<bottom-z_pad:
            return False
        if few and not isinstance(padding,tuple):
            # Same comparisons as the vectorised prefilter below; for a few boxes NumPy's
            # per-call overhead dominates. Boundary contacts still use the exact test.
            x1, y1, z1 = (max(a,b) for a,b in zip(start,end))
            x0, y0, z0 = (min(a,b) for a,b in zip(start,end))
            return any(x1>=low[0] and y1>=low[1] and z1>=low[2]
                       and x0<=high[0] and y0<=high[1] and z0<=high[2]
                       and _touches_box(start,end,*box,padding)
                       for low,high,box in expanded_boxes(padding))
        # The carried piece's projected padding changes with pose. Cache only the fixed radii.
        low,high = ((coordinates[:,0]-padding,coordinates[:,1]+padding)
                    if isinstance(padding,tuple) else expanded(padding))
        # A disjoint axis rules out the segment. Boundary contacts still use the exact test.
        candidates = ((np.maximum(start,end)>=low) & (np.minimum(start,end)<=high)).all(axis=1).nonzero()[0]
        return any(_touches_box(start,end,*boxes[index],padding) for index in candidates)

    return collides


def _capsules_overlap(a: Point, b: Point, c: Point, d: Point, clearance: float) -> bool:
    """Minimo analitico della distanza dei segmenti, inclusi i quattro bordi."""
    # An axis gap lower-bounds the distance between segments. Keep near-boundary
    # pairs in the analytical test to avoid changing floating-point decisions.
    separation = abs(clearance) + 1e-9
    for first_a, last_a, first_b, last_b in zip(a,b,c,d):
        gap = max(min(first_a,last_a)-max(first_b,last_b),min(first_b,last_b)-max(first_a,last_a))
        if gap > separation:
            return False
    u = tuple(y - x for x, y in zip(a, b))
    v = tuple(y - x for x, y in zip(c, d))
    w = tuple(x - y for x, y in zip(a, c))
    uu = sum(x*x for x in u)
    vv = sum(x*x for x in v)
    uv = sum(x*y for x, y in zip(u, v))
    uw = sum(x*y for x, y in zip(u, w))
    vw = sum(x*y for x, y in zip(v, w))
    det = uu * vv - uv * uv
    candidates = [
        (0., vw / vv if vv else 0.),
        (1., (vw + uv) / vv if vv else 0.),
        (-uw / uu if uu else 0., 0.),
        ((uv - uw) / uu if uu else 0., 1.),
    ]
    if det > 1e-9:
        s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
        if 0. <= s <= 1. and 0. <= t <= 1.:
            candidates.append((s, t))
    distance_sq = clearance * clearance
    for s, t in candidates:
        s, t = max(0., min(1., s)), max(0., min(1., t))
        if sum((x + s*y - t*z)**2 for x, y, z in zip(w, u, v)) < distance_sq:
            return True
    return False


def obstacle_check(profile: MotionProfile, inventory: Mapping[str, chess.Piece], *,
                   to_nominal_arm: Callable[[Point], Point] | None = None) -> PoseCheck:
    """Prepara un controllo riutilizzabile dei solidi a scena costante."""
    if to_nominal_arm is None and profile.mount_correction is not None:
        _, to_nominal_arm = profile.mount_correction.transforms(profile.arm_origin)
    sites = tuple(inventory)
    centers = np.asarray([profile.site_xyz(site) for site in sites], dtype=float).reshape(-1, 3)
    heights = np.asarray([profile.heights[piece.piece_type-1] for piece in inventory.values()])
    radii = np.asarray([profile.radii[piece.piece_type-1] for piece in inventory.values()])
    all_sites = np.ones(len(sites), dtype=bool)
    indices = np.arange(len(sites))
    excluded = {site: indices != index for index, site in enumerate(sites)}
    board_margin = (profile.board_mm / profile.square_mm - 7) / 2
    tray_lip = 2. if profile.hybrid_frame is not None else 0.
    top = max(*(origin[2] + tray_lip for origin in profile.deposit_origins),
              profile.table_z if profile.table_z is not None else -float("inf"),
              profile.a1[2] + max(-board_margin * profile.file_rise_mm,
                                  (7 + board_margin) * profile.file_rise_mm)
              + max(-board_margin * profile.rank_rise_mm,
                    (7 + board_margin) * profile.rank_rise_mm))

    angle = radians(profile.arm_yaw_deg)
    cosine, sine = cos(angle), sin(angle)
    overhead = profile.is_overhead
    base_origin = (*profile.arm_origin[:2], profile.arm_origin[2] + (-1 if overhead else 1)*profile.arm.base_height)
    base_low = BASE_LOW
    if profile.configuration == LATERAL and profile.table_z is not None:
        base_low = (*BASE_LOW[:2], min(BASE_LOW[2], profile.table_z-base_origin[2]))
    support = ()
    stands = ()
    if overhead:
        from .robotics.overhead import raised_tray_support_boxes, support_boxes

        support = support_boxes(profile,include_raised_trays=False)
        stands = raised_tray_support_boxes(profile)
    if profile.hybrid_frame is not None:
        from .robotics.hybrid import diagonal_collision_checker

        diagonals = diagonal_collision_checker()
    else:
        diagonals = None
    frame_boxes = _support_collision_checker(support)
    touches_stands = _support_collision_checker(stands)

    def touches_frame(start, end, radius):
        return frame_boxes(start, end, radius) or (diagonals is not None and diagonals(start, end, radius))

    touches_support = (_support_collision_checker(support + stands) if diagonals is None else
                       lambda a, b, r: touches_frame(a, b, r) or touches_stands(a, b, r))
    occupied_top = float(np.max(centers[:, 2] + heights)) if len(sites) else -float("inf")

    def in_base_frame(xyz: Point) -> Point:
        if to_nominal_arm is not None:
            xyz = to_nominal_arm(xyz)
        x, y, z = (a - b for a, b in zip(xyz, base_origin))
        return (cosine*x + sine*y, sine*x - cosine*y, -z) if overhead else (cosine*x + sine*y, -sine*x + cosine*y, z)

    def touches_base(start: Point, end: Point, radius: float) -> bool:
        if profile.arm.name != "RoArm-M3-S" or not overhead and min(start[2], end[2]) > base_origin[2] + BASE_HIGH[2] + radius:
            return False
        return _touches_box(in_base_frame(start), in_base_frame(end), base_low, BASE_HIGH, radius)

    def near_surface(start: Point, end: Point, radius: float, *, under: float | None = None) -> bool:
        bottom = radius if under is None else under
        if min(start[2], end[2]) >= top + bottom:
            return False
        count = max(1, ceil(dist(start, end) / 6.))
        delta = tuple(b-a for a, b in zip(start, end))
        for index in range(count + 1):
            xyz = tuple(a + x*index/count for a, x in zip(start, delta))
            if any(xyz[2] - bottom < surface - 1e-6 for surface in profile.supports(xyz, radius)):
                return True
        return False

    def touches_pieces(start: Point, end: Point, radius: float, mask: np.ndarray,
                       *, vertical_radius: float | None = None) -> bool:
        padding = radius if vertical_radius is None else vertical_radius
        if min(start[2], end[2]) > occupied_top + padding or not len(centers):
            return False
        delta = np.subtract(end, start)
        lower = centers[:, 2] - padding
        upper = centers[:, 2] + heights + padding
        spans_z = mask & (max(start[2], end[2]) >= lower) & (min(start[2], end[2]) <= upper)
        if not spans_z.any():
            return False
        center = centers[spans_z, :2] - start[:2]
        if abs(delta[2]) > 1e-9:
            a = (lower[spans_z] - start[2]) / delta[2]
            b = (upper[spans_z] - start[2]) / delta[2]
            left, right = np.maximum(0., np.minimum(a,b)), np.minimum(1., np.maximum(a,b))
        else:
            left, right = 0., 1.
        length_sq = delta[:2] @ delta[:2]
        nearest = (center @ delta[:2])/length_sq if length_sq else 0.
        closest = np.clip(nearest, left, right)[..., None] * delta[:2]
        squared_radii = np.square(radius + radii[spans_z])
        return bool((np.square(center-closest).sum(axis=1) < squared_radii).any())

    def clear(pose: ArmPose, contact: str = "", held: chess.Piece | None = None) -> bool:
        tool = profile.tool_radius_mm
        if any(value - tool < lo - 1e-6 or value + tool > hi + 1e-6
               for value, lo, hi in zip(pose.tcp[:2], profile.low[:2], profile.high[:2])):
            return False
        if not profile.low[2] - 1e-6 <= pose.tcp[2] <= profile.high[2] + 1e-6:
            return False
        starts = pose.origins[1:-1]
        ends = (*pose.origins[2:-1], tuple(a + .55*(b-a) for a, b in zip(starts[-1], pose.tcp)))
        radii_links = profile.arm.link_radii
        for index, (start, end, radius) in enumerate(zip(starts, ends, radii_links)):
            if (near_surface(start, end, radius) or touches_pieces(start, end, radius, all_sites)
                    or overhead and touches_support(start, end, radius)):
                return False
            if index > 0 and touches_base(start, end, radius):
                return False
        # Le strutture a contatto presso lo stesso giunto sono escluse.
        for first, last in ((0, 2), (0, 3), (0, 4), (1, 4), (2, 4)):
            margin = radii_links[first] + radii_links[last] - 3.
            if margin > 0. and _capsules_overlap(starts[first], ends[first], starts[last], ends[last], margin):
                return False
        jaw_radius = profile.arm.jaw_thickness_mm / 2
        mask = excluded.get(contact, all_sites)
        if touches_pieces(pose.tcp, pose.tcp, tool + profile.clearance_mm, mask,
                          vertical_radius=profile.clearance_mm):
            return False
        for start, end in pose.jaws:
            if (near_surface(start, end, jaw_radius) or touches_base(start, end, jaw_radius)
                    or overhead and touches_support(start, end, jaw_radius)):
                return False
            if touches_pieces(start, end, jaw_radius + profile.clearance_mm, mask):
                return False
        if held is not None:
            index = held.piece_type - 1
            radius = profile.radii[index]
            beneath = profile.grip_heights[index]
            above = profile.heights[index] - beneath
            axis = tuple((a - b) / profile.arm.tcp for a, b in zip(pose.tcp, pose.origins[-2]))
            bottom = tuple(a + x*beneath for a, x in zip(pose.tcp, axis))
            crown = tuple(a - x*above for a, x in zip(pose.tcp, axis))
            vertical_radius = radius * min(1., hypot(*axis[:2]))
            if near_surface(bottom, crown, radius, under=vertical_radius) or touches_base(bottom, crown, radius):
                return False
            if overhead and touches_frame(bottom,crown,radius):
                return False
            if stands:
                # A finite cylinder has no radial thickness along its own axis.
                pad = tuple(radius * sqrt(max(0.,1.-value*value)) for value in axis)
                if touches_stands(bottom,crown,pad):
                    return False
            if any(min(a, b) - radius < lo or max(a, b) + radius > hi
                   for a, b, lo, hi in zip(bottom[:2], crown[:2], profile.low[:2], profile.high[:2])):
                return False
            if min(bottom[2], crown[2]) - vertical_radius < profile.low[2] - 1e-6 \
                    or max(bottom[2], crown[2]) + vertical_radius > profile.high[2] + 1e-6:
                return False
            if touches_pieces(bottom, crown, radius + profile.clearance_mm, all_sites,
                              vertical_radius=vertical_radius + profile.clearance_mm):
                return False
        return True

    return clear


class ArticulatedRun:
    """Allinea ogni campione del piano cartesiano a una posa di giunto verificata."""

    def __init__(self, profile: MotionProfile, plan: MotionPlan, initial: ArmPose,
                 cancelled: Event | None = None, *,
                 _search_steps: Mapping[int, float | None] | None = None,
                 _guided_moves: Mapping[int, tuple[JointPose, ...]] | None = None,
                 _refine_tray_departure: bool = False):
        _check_cancelled(cancelled)
        if plan.configuration != profile.configuration:
            raise MotionError("Traiettoria di una configurazione robotica diversa.")
        self.plan = plan
        self.model = ArmModel.from_profile(profile)
        self.samples: dict[int, tuple[JointPose, ...]] = {}
        self.origins: dict[int, Point] = {}
        self.used_alternative = False
        self.alternatives_tested = 0
        self.original_waypoints: tuple[Point, ...] = ()
        search_steps = _search_steps or {}
        guided_moves = _guided_moves or {}
        position = plan.start_xyz
        pose = self.model.forward(initial.joints)
        inventory = dict(plan.start_inventory)
        if len(inventory) != len(plan.start_inventory) or len(dict(plan.final_inventory)) != len(plan.final_inventory):
            raise MotionError("Il piano prevede più pezzi nella stessa postazione.")
        if not plan.steps or len({id(step) for step in plan.steps}) != len(plan.steps):
            raise MotionError("Le fasi del piano devono essere presenti e distinte.")
        clear = obstacle_check(profile, inventory)
        held = None
        if dist(pose.tcp, position) > 1e-5 or not clear(pose):
            raise MotionError("La posa iniziale del braccio virtuale non è libera o non coincide con il piano.")
        for index, step in enumerate(plan.steps):
            _check_cancelled(cancelled)
            try:
                if step.kind == "move":
                    _clear_segment(profile, position, step, inventory, held)
                    self.origins[id(step)] = position
                    next_step = plan.steps[index+1] if index+1 < len(plan.steps) else None
                    final_pose_ok = None
                    if (profile.configuration == LATERAL and next_step is not None and next_step.kind == "pick"
                            and next_step.target == step.target and next_step.site == step.site):
                        final_pose_ok = self._pickup_clearance(profile, inventory, held, next_step)
                    if id(step) in guided_moves:
                        samples = self._validate_guide(profile,step,position,pose,clear,held,cancelled,
                                                       guided_moves[id(step)])
                        if final_pose_ok is not None and not final_pose_ok(self.model.forward(samples[-1])):
                            raise MotionError("Il pezzo agganciato interferisce nella posa finale del rigioco.")
                    else:
                        try:
                            samples = self._move(profile, step, position, pose, clear, held, cancelled,
                                                 search=index in search_steps, roll_hint=search_steps.get(index),
                                                 final_pose_ok=final_pose_ok)
                        except TrajectoryError:
                            if profile.configuration == LATERAL:
                                # The beam keeps few candidates per sample. Search every checked pose instead.
                                samples = self._layered_move(profile, step, position, pose, clear, held, cancelled,
                                                             final_pose_ok=final_pose_ok)
                            elif (not _refine_tray_departure or held is not None or not index
                                    or plan.steps[index-1].kind!="place" or step.site not in profile.deposit_sites
                                    or step.target[2]<=position[2]):
                                raise
                            else:
                                samples = self._move(profile,step,position,pose,clear,held,cancelled,
                                                     search=True,roll_hint=None,sampling_mm=SAMPLE_MM/2,
                                                     final_pose_ok=final_pose_ok)
                    self.samples[id(step)] = samples
                    pose = self.model.forward(samples[-1])
                    position = step.target
                    continue
                if step.kind not in ("pick", "place") or position != step.target or step.piece is None:
                    raise MotionError("Pinza fuori posizione o pezzo non specificato.")
                piece_index = step.piece.piece_type - 1
                if dist(position, profile.grip_target(step.site, step.piece.piece_type)) > 1e-6:
                    raise MotionError("La quota di contatto non corrisponde alla presa configurata.")
                if pose.tilt > radians(profile.grip_tilt_deg) + 1e-8:
                    raise MotionError("Inclinazione della pinza oltre la tolleranza di presa.")
                grip = profile.arm.limits[5][0]
                if step.kind == "pick":
                    diameter = 2 * profile.radii[piece_index]
                    if not profile.arm.jaw_closed_mm <= diameter <= profile.arm.jaw_open_mm:
                        raise MotionError("Il diametro del pezzo eccede la corsa della pinza.")
                    grip = self.model.grip_angle(diameter)
                before = pose
                count = max(1, ceil(abs(before.joints[5] - grip) / INTERPOLATION_INCREMENT))
                for fraction in range(count + 1):
                    _check_cancelled(cancelled)
                    angle = before.joints[5] + (grip - before.joints[5]) * fraction / count
                    pose = self.model.forward((*before.joints[:5], angle))
                    if not clear(pose, step.site, held):
                        raise MotionError("Collisione durante la manovra delle dita.")
                self.samples[id(step)] = (before.joints, pose.joints)
                held = _grip(inventory, held, step)
                clear = obstacle_check(profile, inventory)
                include_held = profile.hybrid_frame is not None or profile.configuration == LATERAL
                if not clear(pose, step.site, held if include_held else None):
                    raise MotionError("Collisione con la scena aggiornata.")
            except _PlanningCancelled:
                raise
            except MotionError as exc:
                piece = step.piece or held or inventory.get(step.site)
                raise TrajectoryError(f"{step.label}: {exc}", exc.target or step.target,
                                      step_index=index, step=step, piece=piece,
                                      constraints=getattr(exc, "constraints", ())) from exc
        if held is not None or dict(plan.final_inventory) != inventory:
            raise MotionError("Il piano articolare è incoerente con la scena finale.")

    def _pickup_clearance(self, profile, inventory, held, step):
        # Test the closed, loaded configuration in a copy of the scene before choosing the descent endpoint.
        after = inventory.copy()
        piece = _grip(after, held, step)
        clear_loaded = obstacle_check(profile, after)
        grip = self.model.grip_angle(2*profile.radii[piece.piece_type-1])

        def acceptable(pose):
            closed = self.model.forward((*pose.joints[:5], grip))
            return clear_loaded(closed, step.site, piece)

        return acceptable

    def _move(self, profile: MotionProfile, step: Step, start: Point, initial: ArmPose, clear: PoseCheck,
              held: chess.Piece | None, cancelled: Event | None, *, search: bool,
              roll_hint: float | None, sampling_mm: float = SAMPLE_MM,
              beam_width: int = 4, final_pose_ok: Callable[[ArmPose], bool] | None = None) -> tuple[JointPose, ...]:
        length = dist(start, step.target)
        if length < 1e-8:
            if not clear(initial, step.site, held):
                raise TrajectoryError("Posa senza traslazione in collisione.", step.target,
                                      constraints=("collisione nella posa",))
            if final_pose_ok is not None and not final_pose_ok(initial):
                raise TrajectoryError("Interferenza del pezzo agganciato al contatto.", step.target,
                                      constraints=("ingombro del pezzo al contatto",))
            return (initial.joints,)
        count = max(1, ceil(length / sampling_mm))
        overhead = profile.is_overhead
        beam = [(0., initial, (initial.joints,))]
        candidate_limit = max(4,beam_width//2) if search else 2 if overhead else 1
        pitch_window = self._pitch_window(profile,step,start)

        for tick in range(1, count + 1):
            _check_cancelled(cancelled)
            target = tuple(a + (b-a)*tick/count for a, b in zip(start, step.target))
            window = pitch_window(target[2])
            next_beam = {}
            candidate_exists = False
            constraints = set()

            @cache
            def inverse_solutions(grip: float, roll: float) -> tuple[JointPose, ...]:
                return tuple(self.model.solutions(target,grip=grip,roll=roll,pitch_window=window))

            @cache
            def sample_pose(joints: JointPose) -> tuple[ArmPose, str]:
                pose = self.model.forward(joints)
                if not clear(pose,step.site,held):
                    return pose,"collisione nella posa"
                if tick == count and final_pose_ok is not None and not final_pose_ok(pose):
                    return pose,"ingombro del pezzo al contatto"
                if dist(pose.tcp,target) > 1e-5:
                    return pose,"residuo cartesiano"
                if profile.mount_correction is not None and pose.tilt > window + 1.e-8:
                    return pose,"inclinazione della pinza"
                return pose,""

            for cost, previous, path in beam:
                candidates = self._candidates(previous, inverse_solutions, search, roll_hint)
                candidate_exists |= bool(candidates)
                accepted = 0
                for score, joints in candidates:
                    _check_cancelled(cancelled)
                    if joints in next_beam and next_beam[joints][0] <= cost + score:
                        continue
                    if dist(previous.joints[:5], joints[:5]) > MAX_INCREMENT:
                        constraints.add("continuità articolare")
                        continue
                    candidate, constraint = sample_pose(joints)
                    if constraint:
                        constraints.add(constraint)
                        continue
                    if not self._clear_between(profile, previous, candidate, pitch_window, clear, step.site, held):
                        constraints.add("vincolo lungo l’interpolazione")
                        continue
                    next_beam[joints] = (cost + score, candidate, (*path, joints))
                    accepted += 1
                    if accepted >= candidate_limit:
                        break
            if not next_beam:
                reason = ("Nessun assetto articolare continuo e libero" if candidate_exists
                          else "Utensile fuori dalla portata del modello articolato")
                raise TrajectoryError(f"{reason} per {target}.", target,
                                      constraints=tuple(sorted(constraints)) or ("cinematica inversa",))
            beam = sorted(next_beam.values(), key=lambda entry: entry[0])[:beam_width]
        return beam[0][2]

    def _layered_move(self, profile: MotionProfile, step: Step, start: Point, initial: ArmPose, clear: PoseCheck,
                      held: chess.Piece | None, cancelled: Event | None, *,
                      final_pose_ok: Callable[[ArmPose], bool] | None = None) -> tuple[JointPose, ...]:
        """Search every checked pose of each sample for a continuous sequence.

        Samples, pose checks, continuity and interpolation checks are those of ``_move``.
        Only the number of retained candidates differs.
        """
        length = dist(start, step.target)
        count = max(1, ceil(length / SAMPLE_MM))
        pitch_window = self._pitch_window(profile, step, start)
        grip = initial.joints[5]
        low, high = self.model.geometry.limits[4]
        # The roll can change inside a contact column; transit keeps the current roll.
        span = LAYERED_ROLL_STEPS if step.site else 0
        rolls = sorted({min(high, max(low, initial.joints[4] + LAYERED_ROLL_INCREMENT*k))
                        for k in range(-span, span + 1)})
        targets = [tuple(a + (b-a)*tick/count for a, b in zip(start, step.target)) for tick in range(count + 1)]
        # Over a vertical column the base cannot turn: the other IK family needs a separate approach.
        column = dist(start[:2], step.target[:2]) < 1e-8
        layers: list[tuple[list[JointPose], list[ArmPose]]] = [([initial.joints], [initial])]*(count + 1)
        # The contact sample is the most constrained: check it first.
        for tick in range(count, 0, -1):
            _check_cancelled(cancelled)
            target = targets[tick]
            window = pitch_window(target[2])
            joints_list, poses = [], []
            exists = False
            for roll in rolls:
                for joints in self.model.solutions(target, grip=grip, roll=roll, pitch_window=window):
                    exists = True
                    if column and abs(joints[0] - initial.joints[0]) > 1e-6:
                        continue
                    pose = self.model.forward(joints)
                    if (dist(pose.tcp, target) > 1e-5 or not clear(pose, step.site, held)
                            or tick == count and final_pose_ok is not None and not final_pose_ok(pose)):
                        continue
                    joints_list.append(joints)
                    poses.append(pose)
            if not joints_list:
                if column and exists:
                    raise TrajectoryError(f"Nessun assetto articolare continuo e libero per {target}.", target,
                                          constraints=("continuità articolare",))
                raise TrajectoryError(f"Nessun assetto articolare libero per {target}.", target,
                                      constraints=("collisione nella posa",) if exists else ("cinematica inversa",))
            layers[tick] = (joints_list, poses)
        banned: set[tuple[int, int, int]] = set()
        for _ in range(LAYERED_EDGE_RETRIES):
            _check_cancelled(cancelled)
            path = self._layered_path(layers, banned)
            if path is None:
                break
            for tick in range(count):
                before, after = layers[tick][1][path[tick]], layers[tick+1][1][path[tick+1]]
                if not self._clear_between(profile, before, after, pitch_window, clear, step.site, held):
                    banned.add((tick, path[tick], path[tick+1]))
                    break
            else:
                return tuple(layers[tick][0][path[tick]] for tick in range(count + 1))
        raise TrajectoryError(f"Nessun assetto articolare continuo e libero per {step.target}.", step.target,
                              constraints=("continuità articolare",))

    def _layered_path(self, layers, banned) -> list[int] | None:
        """Least-cost path through the layers with joint steps within ``MAX_INCREMENT``."""
        costs = np.zeros(1)
        parents = []
        for tick in range(len(layers) - 1):
            a = np.asarray([joints[:5] for joints in layers[tick][0]])
            b = np.asarray([joints[:5] for joints in layers[tick+1][0]])
            jump = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
            pitch = np.asarray([self.model.down_error(joints) for joints in layers[tick+1][0]])
            total = costs[:, None] + 3.*jump + pitch[None, :]
            total[jump > MAX_INCREMENT] = np.inf
            for at, first, second in banned:
                if at == tick:
                    total[first, second] = np.inf
            parent = np.argmin(total, axis=0)
            costs = total[parent, np.arange(len(parent))]
            if not np.isfinite(costs).any():
                return None
            parents.append(parent)
        index = int(np.argmin(costs))
        path = [index]
        for parent in reversed(parents):
            index = int(parent[index])
            path.append(index)
        return path[::-1]

    @staticmethod
    def _pitch_window(profile: MotionProfile, step: Step, start: Point) -> Callable[[float],float]:
        if not step.site:
            return lambda z: pi
        if profile.is_overhead:
            contact_z = min(start[2],step.target[2])
            correction = profile.mount_correction
            minimum = radians(min(correction.tilt_deg, profile.grip_tilt_deg)) if correction is not None else 0.
            return lambda z: min(pi,max(minimum,radians(max(0.,z-contact_z)*1.3)))
        site_z = profile.site_xyz(step.site)[2]
        tilt = radians(profile.grip_tilt_deg)
        return lambda z: min(pi,tilt+radians(max(0.,z-site_z-45.)))

    def _validate_guide(self, profile, step, start, initial, clear, held, cancelled, samples):
        if not samples or dist(samples[0],initial.joints)>1e-8:
            raise MotionError("Il rigioco parte da una posa articolare diversa.")
        if dist(start,step.target)<1e-8:
            if len(samples)!=1 or not clear(initial,step.site,held):
                raise MotionError("La fase di rigioco senza traslazione è incoerente.")
            return samples
        if len(samples)<2:
            raise MotionError("Campioni insufficienti nel tratto di rigioco.")
        window = self._pitch_window(profile,step,start)
        previous = None
        for index,joints in enumerate(samples):
            _check_cancelled(cancelled)
            target = tuple(a+(b-a)*index/(len(samples)-1) for a,b in zip(start,step.target))
            pose = self.model.forward(joints)
            if (abs(joints[5]-initial.joints[5])>1e-8 or dist(pose.tcp,target)>1e-5
                    or pose.tilt>window(target[2])+1e-8 or not clear(pose,step.site,held)):
                raise MotionError("Campione del rigioco fuori vincolo.")
            if previous is not None and (dist(previous.joints[:5],joints[:5])>MAX_INCREMENT
                    or not self._clear_between(profile,previous,pose,window,clear,step.site,held)):
                raise MotionError("Interpolazione del rigioco fuori vincolo.")
            previous = pose
        return samples

    def _candidates(self, previous: ArmPose,
                    inverse_solutions: Callable[[float, float], tuple[JointPose, ...]], search: bool,
                    roll_hint: float | None) -> list[tuple[float, JointPose]]:
        roll = previous.joints[4]
        rolls = [roll]
        if search and roll_hint is not None:
            roll_step = radians(14.)
            difference = roll_hint - roll
            neighbor = roll + max(-roll_step, min(roll_step, difference))
            if abs(neighbor - roll) > 1e-8:
                rolls.insert(0, neighbor)
        choices = {joints for r in rolls for joints in inverse_solutions(previous.joints[5],r)}
        ranked = []
        for joints in sorted(choices):
            pitch = self.model.down_error(joints)
            score = pitch * (8. if previous.down_pitch == 0. else 1.) + 3. * dist(previous.joints[:5], joints[:5])
            if search:
                elbow = joints[2] - atan2(self.model.geometry.upper[1], self.model.geometry.upper[0])
                score += .12 / (.1 + self.model.joint_margin(joints)) + .12 / (.15 + abs(sin(elbow)))
                if roll_hint is not None:
                    score += 4. * abs(joints[4] - roll_hint)
            ranked.append((score, joints))
        return sorted(ranked)

    def _clear_between(self, profile: MotionProfile, start: ArmPose, end: ArmPose,
                       pitch_window: Callable[[float], float], clear: PoseCheck, site: str,
                       held: chess.Piece | None) -> bool:
        count = max(2, ceil(max(abs(a-b) for a, b in zip(start.joints, end.joints)) / INTERPOLATION_INCREMENT))
        for tick in range(1, count):
            fraction = tick/count
            middle = self.model.forward(tuple(a + (b-a)*fraction for a, b in zip(start.joints, end.joints)))
            expected = tuple(a + (b-a)*fraction for a, b in zip(start.tcp, end.tcp))
            if (dist(middle.tcp, expected) > profile.position_tolerance_mm
                    or middle.tilt > pitch_window(expected[2]) + 1e-8 or not clear(middle, site, held)):
                return False
        return True

    def minimum_joint_clearance(self) -> tuple[str, float, str]:
        """Margine in gradi ai limiti dei cinque assi sul piano accettato."""
        limits = self.model.geometry.limits[:5]
        margin, index, phase = min(
            (min(angle - lo, hi - angle), index, step.label)
            for step in self.plan.steps for pose in self.samples[id(step)]
            for index, (angle, (lo, hi)) in enumerate(zip(pose, limits))
        )
        return JOINT_LABELS[index], degrees(margin), phase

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


def _travel_variants(profile: MotionProfile, start: Point, end: Point, *, inventory_clearance: bool = False) -> Iterator[tuple[Point, ...]]:
    """Grafo locale di voli sopra la quota sicura, ordinato per estensione."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    width = hypot(dx, dy)
    if width < 1e-6 or (not inventory_clearance and min(start[2], end[2]) < profile.safe_z):
        return
    middle = ((start[0] + end[0])/2, (start[1] + end[1])/2)
    normal = (-dy/width, dx/width)
    low = min(start[2], end[2])
    high = max(start[2], end[2])
    for excursion in (.5, 1., 1.75, 2.5):
        offset = excursion * profile.square_mm
        heights = (low + offset, low) if high == low else (low + offset, low, high + offset)
        for height in heights:
            points = [(middle[0] + side*normal[0]*offset, middle[1] + side*normal[1]*offset, height)
                      for side in (-1., 1.)]
            points.sort(key=lambda item: -dist(item[:2], profile.arm_origin[:2]))
            if height == low + offset:
                points.insert(0, (*middle, height))
            for point in points:
                if all(lo <= v <= hi for lo, v, hi in zip(profile.low, point, profile.high)):
                    yield (point,)
        ceiling = high + offset
        if ceiling <= profile.high[2]:
            yield ((*start[:2], ceiling), (*end[:2], ceiling))


def _route_variants(profile: MotionProfile, plan: MotionPlan, index: int,
                    retained: Mapping[int, float | None], initial_roll: float) -> Iterator[tuple[MotionPlan, dict[int, float | None], int]]:
    steps = plan.steps
    startpoints = (plan.start_xyz,) + tuple(step.target for step in steps)
    travels = [i for i in range(index, -1, -1) if steps[i].kind == "move" and not steps[i].site
               and dist(startpoints[i][:2], steps[i].target[:2]) > 1e-8]
    previous = travels[0] if travels else 0
    if profile.is_overhead and travels and not retained:
        from .robotics.overhead import center_detours

        travel = travels[0]
        local = steps[travel].inventory_clearance
        for points in center_detours(profile, startpoints[travel], steps[travel].target,inventory_clearance=local):
            insert = tuple(Step("move", point, "Aggiramento asse sospeso",inventory_clearance=local) for point in points)
            alternate = replace(plan, steps=(*steps[:travel], *insert, *steps[travel:]))
            yield alternate, dict.fromkeys(range(travel, index + len(insert)+1)), index + len(insert)
    angles = (None, 45., -45.)
    if abs(initial_roll) > 1e-8 or any(retained.values()):
        # Test the neutral tool orientation before widening the Cartesian path.
        angles = (None, 0., 45., -45.)
    for angle in angles:
        hint = None if angle is None else radians(angle)
        yield plan, {**retained, **dict.fromkeys(range(previous, index + 1), hint)}, index
    if travels:
        travel = travels[0]
        local = steps[travel].inventory_clearance
        for points in _travel_variants(profile,startpoints[travel],steps[travel].target,inventory_clearance=local):
            insert = tuple(Step("move", point, "Passaggio alternativo",inventory_clearance=local) for point in points)
            alternate = replace(plan, steps=(*steps[:travel], *insert, *steps[travel:]))
            shifted = {i if i < travel else i + len(insert): roll for i, roll in retained.items()}
            yield alternate, shifted, index + len(insert)
    for angle in (90., -90., 135., -135., 180.):
        yield plan, {**retained, **dict.fromkeys(range(previous, index + 1), radians(angle))}, index


def plan_route(profile: MotionProfile, plan: MotionPlan, initial: ArmPose, cancelled: Event | None = None,
               *, max_alternatives: int = 24, _retrace: bool = True, _refine_tray_departure: bool = False) -> ArticulatedRun:
    """Try the standard budget, then a bounded set of checked scene-dependent heights."""
    if type(max_alternatives) is not int or max_alternatives < 0:
        raise MotionError("Numero di alternative non valido.")
    try:
        return ArticulatedRun(profile,plan,initial,cancelled,_refine_tray_departure=_refine_tray_departure)
    except TrajectoryError as direct:
        if max_alternatives == 0 or direct.step_index is None:
            raise
        first_failure = direct

    visited = 0
    last_failure = first_failure
    has_recovery = (_retrace and raised_tray_profile(profile)
                    and any(step.kind=="pick" and step.site in profile.deposit_sites for step in plan.steps))
    if has_recovery:
        from .robotics.raised_recovery import recovery_route

        visited += 1
        try:
            run = recovery_route(profile,plan,initial,cancelled,max_alternatives)
        except _PlanningCancelled:
            raise
        except MotionError as exc:
            last_failure = exc
        else:
            run.used_alternative = True
            run.alternatives_tested = visited
            run.original_waypoints = plan.waypoints
            return run
    frames = [_route_variants(profile, plan, first_failure.step_index, {}, initial.joints[4])]
    tried = set()
    while frames and visited < max_alternatives:
        _check_cancelled(cancelled)
        item = next(frames[-1], None)
        if item is None:
            frames.pop()
            continue
        candidate, branch_steps, solved_index = item
        key = (candidate.steps, tuple(sorted(branch_steps.items())))
        if key in tried:
            continue
        tried.add(key)
        visited += 1
        try:
            run = ArticulatedRun(profile,candidate,initial,cancelled,_search_steps=branch_steps,
                                 _refine_tray_departure=_refine_tray_departure)
        except TrajectoryError as exc:
            last_failure = exc
            if exc.step_index is not None and exc.step_index > solved_index:
                frames.append(_route_variants(profile, candidate, exc.step_index, branch_steps, initial.joints[4]))
        else:
            run.used_alternative = True
            run.alternatives_tested = visited
            run.original_waypoints = plan.waypoints
            return run
    cruise_attempts = 0
    if _retrace:
        for candidate, staged in inventory_cruise_plans(profile,plan):
            if cruise_attempts>=max_alternatives:
                break
            _check_cancelled(cancelled)
            cruise_attempts += 1
            try:
                # The staged cruise matches an explicitly planned flight, including the
                # recovery order and one more branch. The candidate cannot generate more cruises.
                budget = 4 if staged and max_alternatives >= 4 else 3
                try:
                    run = plan_route(profile,candidate,initial,cancelled,max_alternatives=budget,_retrace=staged)
                except _PlanningCancelled:
                    raise
                except MotionError:
                    if staged or not has_recovery:
                        raise
                    run = recovery_route(profile,candidate,initial,cancelled,3)
            except _PlanningCancelled:
                raise
            except MotionError as exc:
                last_failure = exc
            else:
                run.used_alternative = True
                run.alternatives_tested = visited+cruise_attempts
                run.original_waypoints = plan.waypoints
                return run
    if (_retrace and profile.two_level_trays
            and not any(step.inventory_clearance for step in plan.steps)):
        actions = [step for step in plan.steps if step.kind!="move"]
        sites = {step.site for step in actions}
        one_deposit = sum(step.site in profile.deposit_sites for step in actions)==1
        # A Cartesian transit can fail before the first tagged contact column.
        # The articulated recovery also plans that approach from the confirmed pose.
        board_transfer = (sites.issubset(chess.SQUARE_NAMES) and first_failure.step is not None
                          and first_failure.step.kind=="move")
        if [step.kind for step in actions]==["pick","place"] and (one_deposit or board_transfer):
            from .robotics.compound_route import contact_column_route

            try:
                run = contact_column_route(profile,plan,initial,cancelled)
            except _PlanningCancelled:
                raise
            except MotionError as exc:
                last_failure = exc
                visited += 1
            else:
                run.alternatives_tested += visited+cruise_attempts
                return run
    raise TrajectoryError(f"{first_failure} Ricerca terminata dopo {visited+cruise_attempts} alternative. "
                          f"Ultimo impedimento: {last_failure}", first_failure.target,
                          step_index=first_failure.step_index, step=first_failure.step, piece=first_failure.piece,
                          constraints=first_failure.constraints) from first_failure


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
