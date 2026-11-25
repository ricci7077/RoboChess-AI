"""Campagna geometrica riproducibile per confrontare configurazioni di banco."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from math import degrees, dist, radians
from threading import Event

import chess

from .articulated import ArticulatedRun, obstacle_check
from .geometry import ArmGeometry, MotionError, MotionProfile, Point
from .kinematics import ArmModel, JointPose
from .motion import transfer_plan

SQUARE_SIZES = (25., 30., 31.25, 32., 33., 35., 36., 40., 45., 50.)
PIECES = ("pedone", "cavallo", "alfiere", "torre", "donna", "re")
VERTICAL_LIMIT = 15.
SENSITIVITY_MM = 5.


@dataclass(frozen=True)
class CellResult:
    site: str
    xyz: Point
    status: str
    static: int
    transfer: bool
    joints: JointPose | None
    tilt_deg: float | None
    margin_deg: float | None
    conditioning: float | None
    robust: bool
    notes: tuple[str, ...]
    path: tuple[Point, ...] = ()


@dataclass(frozen=True)
class Survey:
    profile: MotionProfile
    cells: tuple[CellResult, ...]
    deposits: tuple[CellResult, ...]
    transit: tuple[str, ...]

    @property
    def score(self) -> tuple[int, int, int]:
        return (sum(cell.status == "green" for cell in self.cells),
                sum(cell.transfer for cell in self.cells),
                sum(cell.static for cell in self.cells))


def reference_profile(pitch: float, model: str = "") -> MotionProfile:
    """I valori dei profili A e B sono forniti dall'utilizzatore, gli altri sono scenari."""
    if pitch not in SQUARE_SIZES:
        raise MotionError("Dimensione di riferimento sconosciuta.")
    width = 300. if model == "A" else 310. if model == "B" else 8*pitch+22.
    frame = (width-8*pitch)/2
    start = frame+pitch/2
    scale = min(1.25, pitch/36)
    radii = tuple(round(value*scale, 2) for value in (8., 9., 9.3, 9.5, 11., 12.5))
    top = 60. if model == "A" else 64. if model == "B" else round(64*scale, 2)
    heights = tuple(round(top*value, 2) for value in (.60, .75, .81, .69, .90, 1.))
    grips = tuple(round(value*.53, 2) for value in heights)
    safe = max(142., top+max(grips)+12.)
    return MotionProfile(
        square_mm=pitch, board_mm=width, a1=(start,start,0.),
        heights=heights, radii=radii, grip_heights=grips, tool_radius_mm=8.,
        clearance_mm=2., safe_z=safe, arm_origin=(-26.,width/2,-55.), table_z=-85.,
        capture_origin=(start,width+32.,0.), reserve_origin=(start,-35.,0.),
        tray_pitch_mm=max(35., pitch), reserve_per_type=1, grip_tilt_deg=VERTICAL_LIMIT,
        arm=ArmGeometry(jaw_closed_mm=10.),
        low=(-110., -480., -85.), high=(850.,850.,safe+100.),
    )


def _neighbors(site: str, profile: MotionProfile) -> dict[str, chess.Piece]:
    if site not in chess.SQUARE_NAMES:
        return {}
    sq = chess.parse_square(site)
    row, col = chess.square_rank(sq), chess.square_file(sq)
    return {chess.square_name(s): chess.Piece(chess.KING, chess.BLACK)
            for s in chess.SQUARES
            if s != sq and abs(chess.square_rank(s)-row) <= 1 and abs(chess.square_file(s)-col) <= 1}


def _interference(profile: MotionProfile, site: str, piece: chess.Piece, neighbor: bool) -> str:
    radius = profile.radii[piece.piece_type-1]
    if not profile.arm.jaw_closed_mm < 2*radius <= profile.arm.jaw_open_mm:
        return "Diametro di presa fuori dalla corsa ideale della pinza."
    if neighbor:
        gap = profile.square_mm-radius-max(profile.radii)-profile.clearance_mm
        if gap < profile.arm.jaw_thickness_mm:
            return "Spazio laterale insufficiente fra il pezzo e i vicini."
    return ""


def check_cell(profile: MotionProfile, model: ArmModel, site: str, destination: str, *,
               move_check: bool = True) -> CellResult:
    x, y, plane = profile.site_xyz(site)
    away = (x,y,profile.safe_z)
    neighbors = _neighbors(site, profile)
    if not site.startswith("C") and not site.startswith("R"):
        notes = ["Scenario affollato con vicini delle dimensioni del re."]
    else:
        notes = ["Vassoio con slot adiacenti occupati."]
        category = site[0]
        slots = 48 if category == "C" else 8 * profile.reserve_per_type
        for index in range(slots):
            other = f"{category}{index}"
            if other != site and dist(profile.site_xyz(other), (x,y,plane)) <= profile.tray_pitch_mm*1.45:
                neighbors[other] = chess.Piece(chess.KING, chess.BLACK)
    pose = None
    picks = 0
    margins = []
    scores = []
    representative = chess.Piece(chess.KING, chess.WHITE)
    evidence = []
    opened = profile.arm.limits[5][0]
    clear = obstacle_check(profile, neighbors)
    max_tilt = radians(min(VERTICAL_LIMIT, profile.grip_tilt_deg))
    try:
        above = model.inverse(away, grip=opened, is_clear=clear)
    except MotionError as exc:
        return CellResult(site, (x,y,plane), "red", 0, False, None, None, None,
                          None, False, (*notes, str(exc)))
    for index, kind in enumerate(chess.PIECE_TYPES):
        piece = chess.Piece(kind, chess.WHITE)
        target = (x,y,plane+profile.grip_heights[index])
        # La presa statica verifica l'IK e gli ostacoli anche a quote diverse.
        try:
            grasp = model.inverse(target, previous=above, grip=opened, pitch_window=max_tilt, is_clear=clear)
        except MotionError as exc:
            notes.append(f"{PIECES[index].capitalize()} · {exc}")
            continue
        picks += 1
        margins.append(degrees(model.joint_margin(grasp.joints)))
        scores.append(model.singularity_margin(grasp))
        cause = _interference(profile, site, piece, bool(neighbors))
        if cause:
            notes.append(f"{PIECES[index].capitalize()} · {cause}")
        evidence.append((piece, target, grasp, cause))
        if piece == representative:
            pose = grasp
    moving = False
    robust = False
    path = ()
    if pose is not None:
        target = pose.tcp
        robust = all(any(clear(model.forward(q)) for q in model.solutions(
            (target[0]+dx, target[1]+dy, target[2]+dz), grip=opened, pitch_window=max_tilt, increments=8))
            for dx,dy,dz in ((SENSITIVITY_MM,0,0),(-SENSITIVITY_MM,0,0),(0,SENSITIVITY_MM,0),
                             (0,-SENSITIVITY_MM,0),(0,0,SENSITIVITY_MM),(0,0,-SENSITIVITY_MM)))
        if move_check and evidence:
            completed = 0
            for piece, grip_target, _, cause in evidence:
                if cause:
                    continue
                inv = neighbors | {site: piece}
                inv |= {key: value for key,value in _neighbors(destination, profile).items() if key != site}
                inv.pop(destination, None)
                try:
                    plan = transfer_plan(profile, away, inv, [(site, destination)])
                    run = ArticulatedRun(profile, plan, above)
                    contact = next(step for step in plan.steps if step.kind == "pick")
                    if run.at(contact, grip_target).tilt > max_tilt + 1e-8:
                        raise MotionError("L'inclinazione durante la presa supera la tolleranza.")
                except MotionError as exc:
                    notes.append(f"{PIECES[piece.piece_type-1].capitalize()} · {exc}")
                else:
                    completed += 1
                    if not path or piece == representative:
                        path = plan.waypoints
            moving = completed == 6
            notes.append(f"Sequenze complete verso {destination}: {completed}/6.")
    margin = min(margins, default=None)
    condition = min(scores, default=None)
    if not move_check:
        status = "gray"
        notes.append("Solo preanalisi statica.")
    elif not moving:
        status = "red"
    else:
        status = "green" if robust and margin >= 8. and condition >= .12 else "yellow"
    return CellResult(site, (x,y,plane), status, picks, moving, pose.joints if pose else None,
                      degrees(pose.tilt) if pose else None, margin, condition, robust, tuple(notes), path)


def survey(profile: MotionProfile, *, full: bool = True,
           cancelled: Event | None = None,
           progress: Callable[[int,int], None] | None = None) -> Survey:
    model = ArmModel.from_profile(profile)
    tasks = tuple(chess.SQUARE_NAMES) + tuple(f"C{i}" for i in range(48))
    tasks += tuple(f"R{i}" for i in range(profile.reserve_per_type*8))
    results = []
    for index, site in enumerate(tasks, 1):
        if cancelled and cancelled.is_set():
            raise MotionError("Analisi di raggiungibilità annullata.")
        if site in chess.SQUARE_NAMES:
            sq = chess.parse_square(site)
            col, row = chess.square_file(sq), chess.square_rank(sq)
            # Volo lungo verso il quadrante opposto, fuori dal blocco di vicini.
            destination = chess.square_name(chess.square(7 if col < 4 else 0, 7 if row < 4 else 0))
        else:
            destination = "d4"
        results.append(check_cell(profile, model, site, destination, move_check=full))
        if progress:
            progress(index, len(tasks))
    return Survey(profile, tuple(results[:64]), tuple(results[64:]),
                  ("Voli rappresentativi verso quadranti opposti e dai depositi a d4.",
                   "Presa entro 15° dalla verticale e sensibilità statica ±5 mm."))


def candidate_mounts(profile: MotionProfile) -> tuple[MotionProfile, ...]:
    x,y,z = profile.arm_origin
    return tuple(replace(profile, arm_origin=p) for p in (
        (x,y,z), (x-18.,y,z), (x,y,z-25.), (x,y,z+25.), (x,y-profile.square_mm,z),
        (x,y+profile.square_mm,z),
    ))


def rank_mounts(profile: MotionProfile, cancelled: Event | None = None) -> list[tuple[int, int, MotionProfile]]:
    """Ordina per sequenze critiche completate e copertura statica sulle 64 caselle."""
    result = []
    probes = (("a1","h8"),("h1","a8"),("a8","h1"),("h8","a1"),("h4","a8"),("h5","a1"),
              ("d4","h8"),("C0","d4"),("C7","d4"),("C16","d4"),("C24","d4"))
    for candidate in candidate_mounts(profile):
        model = ArmModel.from_profile(candidate)
        valid = complete = 0
        for square in chess.SQUARE_NAMES:
            if cancelled and cancelled.is_set():
                raise MotionError("Analisi di raggiungibilità annullata.")
            cell = check_cell(candidate, model, square, "", move_check=False)
            valid += cell.static
        for site, target in probes:
            if cancelled and cancelled.is_set():
                raise MotionError("Analisi di raggiungibilità annullata.")
            complete += check_cell(candidate,model,site,target).transfer
        result.append((complete,valid,candidate))
    return sorted(result, key=lambda item: item[:2], reverse=True)
