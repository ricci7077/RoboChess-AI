"""Campagna geometrica riproducibile per confrontare configurazioni di banco."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from math import cos, degrees, dist, radians, sin
from threading import Event

import chess

from .articulated import BASE_HIGH, BASE_LOW, obstacle_check, plan_route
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
    recoverable: bool = False
    deposit_checks: tuple[tuple[str,bool,bool],...] = ()
    rerouted: int = 0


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
        capture_origin=(start,width+32.,0.), second_tray_origin=(start,-35.,0.),
        tray_pitch_mm=max(35., pitch), grip_tilt_deg=VERTICAL_LIMIT,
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
        pitch = profile.tray_pitch_mm if site in profile.deposit_sites else profile.square_mm
        gap = pitch-radius-max(profile.radii)-profile.clearance_mm
        if gap < profile.arm.jaw_thickness_mm:
            return "Spazio laterale insufficiente fra il pezzo e i vicini."
    return ""


def check_cell(profile: MotionProfile, model: ArmModel, site: str, destination: str, *,
               move_check: bool = True, cancelled: Event | None = None,
               max_alternatives: int = 5, crowded: bool = True, from_parking: bool = False) -> CellResult:
    x, y, plane = profile.site_xyz(site)
    away = (x,y,profile.safe_z)
    neighbors = _neighbors(site, profile) if crowded else {}
    if site not in profile.deposit_sites:
        notes = ["Scenario affollato con vicini delle dimensioni del re." if crowded else
                 "Prova su tavola libera con il solo pezzo movimentato."]
    else:
        notes = ["Vassoio con slot adiacenti occupati."]
        for other in profile.deposit_sites:
            if other != site and dist(profile.site_xyz(other), (x,y,plane)) <= profile.tray_pitch_mm*1.45:
                neighbors[other] = chess.Piece(chess.KING, chess.BLACK)
    if move_check and from_parking:
        notes.append("Trasferimento dalla posa di parcheggio.")
    pose = None
    picks = 0
    margins = []
    scores = []
    representative = chess.Piece(chess.KING, chess.WHITE)
    evidence = []
    opened = profile.arm.limits[5][0]
    clear = obstacle_check(profile, neighbors)
    upright_overhead = (profile.is_overhead
                        and (profile.mount_correction is None or profile.mount_correction.tilt_deg == 0.))
    max_tilt = 0. if upright_overhead else radians(min(VERTICAL_LIMIT, profile.grip_tilt_deg))

    def clear_grasp(pose):
        return pose.tilt <= max_tilt + 1.e-8 and clear(pose)
    try:
        above = model.inverse(away, grip=opened, is_clear=clear)
    except MotionError as exc:
        return CellResult(site, (x,y,plane), "red", 0, False, None, None, None,
                          None, False, (*notes, str(exc)))
    for index, kind in enumerate(chess.PIECE_TYPES):
        piece = chess.Piece(kind, chess.WHITE)
        target = profile.grip_target(site, kind)
        # La presa statica verifica l'IK e gli ostacoli anche a quote diverse.
        try:
            grasp = model.inverse(target, previous=above, grip=opened, pitch_window=max_tilt, is_clear=clear_grasp)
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
    rerouted = 0
    if pose is not None:
        target = pose.tcp
        robust = all(any(clear_grasp(model.forward(q)) for q in model.solutions(
            (target[0]+dx, target[1]+dy, target[2]+dz), grip=opened, pitch_window=max_tilt, increments=8))
            for dx,dy,dz in ((SENSITIVITY_MM,0,0),(-SENSITIVITY_MM,0,0),(0,SENSITIVITY_MM,0),
                             (0,-SENSITIVITY_MM,0),(0,0,SENSITIVITY_MM),(0,0,-SENSITIVITY_MM)))
        if move_check and evidence:
            completed = 0
            for piece, grip_target, _, cause in evidence:
                if cause:
                    continue
                inv = neighbors | {site: piece}
                if crowded:
                    inv |= {key: value for key,value in _neighbors(destination, profile).items() if key != site}
                inv.pop(destination, None)
                try:
                    start, initial = away, above
                    if from_parking:
                        start = profile.home_xyz
                        initial = model.inverse(start, grip=opened, is_clear=obstacle_check(profile, inv))
                    plan = transfer_plan(profile, start, inv, [(site, destination)])
                    run = plan_route(profile, plan, initial, cancelled, max_alternatives=max_alternatives)
                    contact = next(step for step in run.plan.steps if step.kind == "pick")
                    if run.at(contact, grip_target).tilt > max_tilt + 1e-8:
                        raise MotionError("L'inclinazione durante la presa supera la tolleranza.")
                except MotionError as exc:
                    notes.append(f"{PIECES[piece.piece_type-1].capitalize()} · {exc}")
                else:
                    completed += 1
                    rerouted += run.used_alternative
                    if not path or piece == representative:
                        path = run.plan.waypoints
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
                      degrees(pose.tilt) if pose else None, margin, condition, robust, tuple(notes),path,
                      rerouted=rerouted)


DEPOSIT_OCCUPANCY = {"empty":"Vuoto","partial":"Parziale","full":"Pieno"}


def _deposit_scenes(profile, site, piece_type):
    if piece_type not in chess.PIECE_TYPES[:-1]:
        raise MotionError("Tipo di pezzo non valido per un deposito.")
    piece = chess.Piece(piece_type,chess.WHITE)
    others = [chess.Piece(kind,color) for color in chess.COLORS
              for kind,count in ((chess.PAWN,8),(chess.KNIGHT,2),(chess.BISHOP,2),(chess.ROOK,2),(chess.QUEEN,1))
              for _ in range(count)]
    others.remove(piece)
    others.sort(key=lambda item:profile.radii[item.piece_type-1],reverse=True)
    available = sorted((item for item in profile.deposit_sites if item != site),
                       key=lambda item:dist(profile.site_xyz(item),profile.site_xyz(site)))
    capacities = (0,len(available)//2,len(available))
    return piece, {label:dict(zip(available[:count],others))
                   for label,count in zip(DEPOSIT_OCCUPANCY.values(),capacities)}


def _deposit_transfer(profile, model, world, source, target, from_parking, cancelled, alternatives):
    start = profile.home_xyz if from_parking else (*profile.site_xyz(source)[:2],profile.safe_z)
    above = model.inverse(start,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,world))
    plan = transfer_plan(profile,start,world,[(source,target)])
    return plan_route(profile,plan,above,cancelled,max_alternatives=alternatives)


def check_deposit_direction(profile, model, site, *, occupancy, direction,
                            board_site="d4", from_parking=False, piece_type=chess.QUEEN,
                            max_alternatives=4):
    """Run one case of the same bidirectional deposit campaign."""
    if site not in profile.deposit_sites or board_site not in chess.SQUARE_NAMES:
        raise MotionError("Casella di collegamento o sede di deposito non valida.")
    if occupancy not in DEPOSIT_OCCUPANCY or direction not in ("store","retrieve"):
        raise MotionError("Occupazione o direzione del deposito non valida.")
    piece, scenes = _deposit_scenes(profile,site,piece_type)
    occupied = scenes[DEPOSIT_OCCUPANCY[occupancy]]
    source,target = (board_site,site) if direction=="store" else (site,board_site)
    evidence = {"site":site,"occupancy":occupancy,"direction":direction,"source":source,
                "target":target,"other_pieces":len(occupied)}
    try:
        run = _deposit_transfer(profile,model,occupied|{source:piece},source,target,
                                from_parking,None,max_alternatives)
    except MotionError as exc:
        return {**evidence,"complete":False,"cause":str(exc)}
    return {**evidence,"complete":True,"used_alternative":run.used_alternative,
            "steps":len(run.plan.steps),"end_xyz":run.plan.steps[-1].target}


def check_deposit(profile: MotionProfile, model: ArmModel, site: str, *,
                  cancelled: Event | None = None, max_alternatives: int = 4,
                  board_site: str = "d4", from_parking: bool = False,
                  piece_type: int = chess.QUEEN) -> CellResult:
    """Prova bidirezionale tra una casella e un deposito con un pezzo originale."""
    piece, scenes = _deposit_scenes(profile,site,piece_type)
    static = check_cell(profile,model,site,"",move_check=False)
    notes = []
    results, path, rerouted = [], (), 0
    for label,occupied in scenes.items():
        if cancelled and cancelled.is_set():
            raise MotionError("Analisi di raggiungibilità annullata.")
        directions = []
        for source,target in ((board_site,site),(site,board_site)):
            world = occupied|{source:piece}
            try:
                run = _deposit_transfer(profile,model,world,source,target,from_parking,
                                        cancelled,max_alternatives)
            except MotionError as exc:
                directions.append(False)
                notes.append(f"{label} · {source} → {target} · {exc}")
            else:
                directions.append(True)
                rerouted += run.used_alternative
                path = run.plan.waypoints
        results.append((label,*directions))
    stored = all(value[1] for value in results)
    retrieved = all(value[2] for value in results)
    flag = "red"
    if stored and retrieved:
        flag = "green" if static.robust and (static.margin_deg or 0.) >= 8. else "yellow"
    return replace(static,status=flag,transfer=stored,recoverable=retrieved,path=path,
                   notes=(*notes,f"Pezzo originale movimentato · {PIECES[piece_type-1]}"),
                   deposit_checks=tuple(results),rerouted=rerouted)


def survey(profile: MotionProfile, *, full: bool = True,
           cancelled: Event | None = None,
           progress: Callable[[int,int], None] | None = None,
           max_alternatives: int = 5, crowded: bool = True,
           include_deposits: bool = True) -> Survey:
    model = ArmModel.from_profile(profile)
    tasks = tuple(chess.SQUARE_NAMES) + (profile.deposit_sites if include_deposits else ())
    results = []
    for index, site in enumerate(tasks, 1):
        if cancelled and cancelled.is_set():
            raise MotionError("Analisi di raggiungibilità annullata.")
        if site in chess.SQUARE_NAMES:
            sq = chess.parse_square(site)
            col, row = chess.square_file(sq), chess.square_rank(sq)
            # Volo lungo verso il quadrante opposto, fuori dal blocco di vicini.
            destination = chess.square_name(chess.square(7 if col < 4 else 0, 7 if row < 4 else 0))
            results.append(check_cell(profile,model,site,destination,move_check=full,
                                      cancelled=cancelled,max_alternatives=max_alternatives,crowded=crowded))
        elif full:
            results.append(check_deposit(profile,model,site,cancelled=cancelled,max_alternatives=max_alternatives))
        else:
            results.append(check_cell(profile,model,site,"",move_check=False))
        if progress:
            progress(index, len(tasks))
    return Survey(profile, tuple(results[:64]), tuple(results[64:]),
                  ("Voli verso quadranti opposti e deposito/recupero tra d4 e ogni sito.",
                   "Tavola affollata." if crowded else "Tavola libera.",
                   "Vassoi vuoti, a metà capacità e pieni con un insieme di originali non-re.",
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
            if site in chess.SQUARE_NAMES:
                complete += check_cell(candidate,model,site,target,max_alternatives=0).transfer
            elif site in candidate.deposit_sites:
                result_deposit = check_deposit(candidate,model,site,max_alternatives=0)
                complete += result_deposit.transfer and result_deposit.recoverable
        result.append((complete,valid,candidate))
    return sorted(result, key=lambda item: item[:2], reverse=True)


def _footprints(profile: MotionProfile) -> tuple[tuple[tuple[float, float], ...], ...]:
    angle = radians(profile.yaw_deg)
    c, s = cos(angle), sin(angle)
    edge = (profile.board_mm - 7*profile.square_mm)/2
    board = tuple((profile.a1[0]+c*x-s*y, profile.a1[1]+s*x+c*y)
                  for x in (-edge, 7*profile.square_mm+edge) for y in (-edge, 7*profile.square_mm+edge))
    trays = []
    for origin, _, count, columns, sign in profile.trays:
        rows = (count+columns-1)//columns
        trays.append(tuple(profile.tray_xyz(origin, x, y, sign)[:2]
                           for x in (-.5, columns-.5) for y in (-.5, rows-.5)))
    angle = radians(profile.arm_yaw_deg)
    c, s = cos(angle), sin(angle)
    base = tuple((profile.arm_origin[0]+c*x-s*y, profile.arm_origin[1]+s*x+c*y)
                 for x in (BASE_LOW[0], BASE_HIGH[0]) for y in (BASE_LOW[1], BASE_HIGH[1]))
    return (board, *trays, base)


def bench_dimensions(profile: MotionProfile) -> tuple[float,float]:
    """Ingombro XY di tavola, vassoi e base da STL. Esclude cablaggi e corsa del braccio."""
    footprints = _footprints(profile)
    if profile.is_overhead:
        from .robotics.overhead import support_boxes

        footprints += tuple((lo[:2], hi[:2]) for lo, hi in support_boxes(profile))
    if profile.hybrid_frame is not None:
        from .robotics.hybrid import oriented_steel

        footprints += tuple(box.corners()[:, :2] for box in oriented_steel())
    xs, ys = zip(*(point for footprint in footprints for point in footprint))
    return max(xs)-min(xs), max(ys)-min(ys)


def _mount_clear(profile: MotionProfile) -> bool:
    *obstacles, base = _footprints(profile)
    # Il rettangolo d'ingombro globale è conservativo per figure ruotate.
    padding = profile.clearance_mm
    return all(any(max(a)+padding <= min(b) or max(b)+padding <= min(a)
                   for a, b in zip(zip(*base), zip(*footprint))) for footprint in obstacles)


def _side_mounts(profile: MotionProfile) -> tuple[MotionProfile, ...]:
    board_center = tuple((a+b)/2 for a, b in zip(profile.square_xyz(chess.A1), profile.square_xyz(chess.H8)))
    origin_z = profile.arm_origin[2]
    spacing = profile.board_mm/2 + BASE_HIGH[0] + profile.clearance_mm + 12.
    profiles = []
    for heading in (0, 90, 180, -90):
        yaw = profile.yaw_deg + heading
        angle = radians(yaw)
        outward = max(cos(angle)*(board_center[0]-x) + sin(angle)*(board_center[1]-y)
                      for footprint in _footprints(profile)[:-1] for x, y in footprint)
        outside_trays = outward + BASE_HIGH[0] + profile.clearance_mm + 1.
        for lateral, elevation in ((0., 0.), (-2*profile.square_mm, 20.), (2*profile.square_mm, -20.)):
            for distance in (spacing, outside_trays, outside_trays+profile.square_mm):
                x = board_center[0] - cos(angle)*distance - sin(angle)*lateral
                y = board_center[1] - sin(angle)*distance + cos(angle)*lateral
                candidate = replace(profile, arm_origin=(x, y, origin_z+elevation), arm_yaw_deg=yaw)
                if _mount_clear(candidate):
                    profiles.append(candidate)
                    break
    return tuple(profiles)


def _side_tray_mounts(profile: MotionProfile) -> tuple[MotionProfile, ...]:
    """Per un braccio a nord o a sud, sposta la coppia di vassoi sugli altri due lati."""
    a1, h8 = profile.square_xyz(chess.A1), profile.square_xyz(chess.H8)
    x, y = ((a+b)/2 for a, b in zip(a1[:2], h8[:2]))

    def rotate_tray(origin: Point) -> Point:
        return (x + y - origin[1], y + origin[0] - x, origin[2])

    # Two compact rows leave the outside workspace for the arm.
    try:
        rotated = replace(profile, capture_origin=rotate_tray(profile.capture_origin),
                          second_tray_origin=rotate_tray(profile.second_tray_origin),
                          tray_columns=max(8, profile.tray_columns),
                          tray_yaw_deg=profile.tray_yaw_deg+90.)
    except MotionError:
        return ()
    by_side = {}
    for candidate in _side_mounts(rotated):
        if candidate.arm_yaw_deg in (profile.yaw_deg+90., profile.yaw_deg-90.):
            by_side.setdefault(candidate.arm_yaw_deg, candidate)
    return tuple(by_side.values())


@dataclass(frozen=True)
class LayoutRank:
    profile: MotionProfile
    board_probes: int
    depot_probes: int
    static_probes: int
    angular_margin: float
    travel_mm: float
    extent: tuple[float,float]

    @property
    def score(self) -> tuple:
        return (self.profile.is_overhead or _mount_clear(self.profile), self.board_probes,self.depot_probes,self.static_probes,self.angular_margin,
                -self.extent[0]*self.extent[1],-self.travel_mm)


def layout_candidates(profile: MotionProfile) -> tuple[MotionProfile,...]:
    """Ricerca locale deterministica con quote dei pezzi preservate."""
    if profile.hybrid_frame is not None:
        return (profile,)
    x,y,z = profile.arm_origin
    if profile.printed_frame is not None:
        f = profile.printed_frame
        return (profile, *(replace(profile, printed_frame=replace(f,height=h,camera_z=h+100.),
                                   arm_origin=(x,y,h-1.), high=(*profile.high[:2],max(profile.high[2],h)))
                           for h in (525.,537.5,550.,562.5,567.5,575.,587.5,600.) if h != f.height))
    if profile.configuration == "OVERHEAD":
        return (profile, *(replace(profile, arm_origin=(x, y, h), high=(*profile.high[:2], max(profile.high[2], h)))
                           for h in (500., 525., 550., 575., 600., 625., 650.) if h != z))
    pitch = profile.square_mm
    variants = [
        {"arm_origin":(x-18.,y,z),"arm_yaw_deg":12.},
        {"arm_origin":(x-18.,y,z-18.),"safe_z":profile.safe_z+12.},
        {"arm_origin":(x,y,z-22.),"safe_z":profile.safe_z+8.},
        {"arm_origin":(x-12.,y+pitch,z)},
        {"arm_origin":(x-12.,y-pitch,z)},
        {"arm_origin":(x-12.,y,z+20.),"arm_yaw_deg":-15.},
        {"arm_origin":(x-18.,y,z),"yaw_deg":5.},
        {"arm_origin":(x-18.,y,z),"yaw_deg":-5.},
    ]
    for columns,offset,yaw,raise_mm,pitch_offset in (
        (5,-28.,0.,0.,0.),(3,-16.,0.,0.,0.),(5,-35.,-8.,0.,0.),(5,-22.,8.,8.,0.),
        (5,-20.,0.,-12.,0.),(6,-30.,0.,0.,0.),(6,-26.,0.,0.,-2.),(5,-24.,10.,0.,3.),
    ):
        first,second = profile.capture_origin,profile.second_tray_origin
        variants.append({"arm_origin":(x-12.,y,z-10.),"tray_columns":columns,"tray_yaw_deg":yaw,
                         "tray_pitch_mm":profile.tray_pitch_mm+pitch_offset,
                         "capture_origin":(first[0]+offset,first[1]+abs(yaw)*2,first[2]+raise_mm),
                         "second_tray_origin":(second[0]+offset,second[1]-abs(yaw)*2,second[2]+raise_mm)})
    candidates = [profile, *_side_mounts(profile), *_side_tray_mounts(profile)]
    for changes in variants:
        try:
            variant = replace(profile,**changes)
        except MotionError:
            continue
        if variant not in candidates:
            candidates.append(variant)
    return tuple(candidates)


def optimize_layout(profile: MotionProfile, cancelled: Event | None = None) -> list[LayoutRank]:
    """Classifica con i portafogli di prove sentinella prima dell'analisi integrale."""
    order = []
    sentinels = (("a1","h8"),("h1","a8"),("a8","h1"),("h8","a1"),("h4","a8"),
                 ("d4","h8"),("e2","a8"),("f3","a8"),("e6","a1"),("f7","a1"))
    for candidate in layout_candidates(profile):
        model = ArmModel.from_profile(candidate)
        complete, static, stored, length = 0,0,0,0.
        margins = []
        for site,target in sentinels:
            if cancelled and cancelled.is_set():
                raise MotionError("Ottimizzazione annullata.")
            cell = check_cell(candidate,model,site,target,max_alternatives=2,cancelled=cancelled)
            complete += cell.transfer
            static += cell.static
            if cell.margin_deg is not None and cell.transfer:
                margins.append(cell.margin_deg)
            length += sum(dist(a,b) for a,b in zip(cell.path,cell.path[1:]))
        slots = candidate.deposit_sites
        indices = sorted({0,len(slots)//4,len(slots)//2,3*len(slots)//4,len(slots)-1}) if slots else []
        for index in indices:
            cell = check_deposit(candidate,model,slots[index],max_alternatives=1,cancelled=cancelled)
            stored += cell.transfer and cell.recoverable
            length += sum(dist(a,b) for a,b in zip(cell.path,cell.path[1:]))
        order.append(LayoutRank(candidate,complete,stored,static,min(margins,default=0.),
                                length,bench_dimensions(candidate)))
    return sorted(order,key=lambda rank:rank.score,reverse=True)
