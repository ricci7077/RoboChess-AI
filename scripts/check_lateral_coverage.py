"""Coverage campaign for the 500 mm lateral Desktop mounting (levels A–E, plus R).

Every move case runs through ``Session`` and ``resolve_move``, the GUI path.
Results are synthetic. The checkpoint is a JSON Lines file under ``.local``.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
import json
from math import atan2, ceil, degrees, dist, pi, radians
import os
from pathlib import Path
import random
import sys
from threading import Event, Timer
from time import monotonic
import traceback

import chess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from robochess.articulated import INTERPOLATION_INCREMENT, TrajectoryError, obstacle_check, plan_route  # noqa: E402
from robochess.game import Game, write_json  # noqa: E402
from robochess.geometry import MotionError, MotionProfile  # noqa: E402
from robochess.inventory import InventoryError, PromotionUnavailable, alternatives, move_candidates  # noqa: E402
from robochess.kinematics import ArmModel  # noqa: E402
from robochess.motion import _grip, transfer_plan  # noqa: E402
from robochess.robotics.lateral import grasp_reach, lateral_profile  # noqa: E402
from robochess.session import Session, resolve_move  # noqa: E402

OUTPUT = ROOT / "hardware/desktop/lateral_500/COPERTURA.json"
CHECKPOINTS = ROOT / ".local/lateral_coverage"
BUDGET_SECONDS = 30.
GAMES = 20
GAME_PLIES = 160
CATEGORIES = ("estensione", "inclinazione", "continuità", "collisione-braccio",
              "collisione-pezzo-trasportato", "vassoio/base", "budget/timeout", "difetto-pianificatore")
GEOMETRIC = ("estensione", "inclinazione")
ROLLS = tuple(radians(angle) for angle in range(0, 180, 15))
NAMES = {chess.PAWN: "P", chess.KNIGHT: "N", chess.BISHOP: "B", chess.ROOK: "R", chess.QUEEN: "Q", chess.KING: "K"}
LIMITS = {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1, chess.KING: 1}
# Level E: one factor at a time, both signs. Base error is uncompensated by calibration.
PERTURBATIONS = (("base x +5 mm", dict(dx=5.)), ("base x -5 mm", dict(dx=-5.)),
                 ("base y +5 mm", dict(dy=5.)), ("base y -5 mm", dict(dy=-5.)),
                 ("base +1°", dict(yaw=1.)), ("base -1°", dict(yaw=-1.)),
                 ("pezzi ±3 mm", dict(pieces=3.)),
                 ("tavola +2 mm", dict(board=2.)), ("tavola -2 mm", dict(board=-2.)),
                 ("presa +3 mm", dict(dz=3.)), ("presa -3 mm", dict(dz=-3.)))


# ---------------------------------------------------------------- profiles

def variant_profile(name: str = "nominale") -> MotionProfile:
    """Nominal profile and separate, uncalibrated mounting variants for Phase 3."""
    if name == "nominale":
        return lateral_profile()
    kind, _, value = name.partition(":")
    if kind == "rialzo":
        return lateral_profile(50., float(value))
    if kind == "distanza":
        return lateral_profile(float(value), 0.)
    if kind == "rialzo-vassoi":
        # Base and both trays on the same riser plate, the board on the bench.
        lift = float(value)
        base = lateral_profile(50., lift)
        return replace(base, capture_origin=(*base.capture_origin[:2], base.capture_origin[2]+lift),
                       second_tray_origin=(*base.second_tray_origin[:2], base.second_tray_origin[2]+lift),
                       safe_z=base.safe_z+lift)
    if kind == "compatta":
        # Smallest clear offset and a riser carrying base and trays.
        lift = float(value)
        base = lateral_profile(46., lift)
        return replace(base, capture_origin=(*base.capture_origin[:2], base.capture_origin[2]+lift),
                       second_tray_origin=(*base.second_tray_origin[:2], base.second_tray_origin[2]+lift),
                       safe_z=base.safe_z+lift)
    if kind == "lungo-lato":
        # Base moved along the right edge by the given amount, still facing the board.
        base = lateral_profile()
        x, y, z = base.arm_origin
        return replace(base, arm_origin=(x, y+float(value), z))
    if kind == "imbardata":
        base = lateral_profile()
        return replace(base, arm_yaw_deg=180.+float(value))
    raise SystemExit(f"Variante sconosciuta: {name}")


# ---------------------------------------------------------------- geometry

def forward_family(profile: MotionProfile, target, joints) -> bool:
    """True for the IK family with the base turned toward the target.

    Within the 260 mm ceiling the other family is connected to the cruise only near the
    base axis and at full extension, so its contact poses cannot be reached continuously.
    """
    bearing = atan2(target[1]-profile.arm_origin[1], target[0]-profile.arm_origin[0]) - radians(profile.arm_yaw_deg)
    return abs((joints[0]-bearing+pi) % (2*pi) - pi) < 1e-6


def contact_reach(profile: MotionProfile, site: str, kind: int, model: ArmModel | None = None) -> str:
    """Kinematic class of the contact pose, shared with the planner's lateral precheck."""
    return grasp_reach(profile, site, kind)


def _finger_sweep(model, joints, start, end, check):
    return all(check(model.forward((*joints[:5], start+(end-start)*i/6))) for i in range(7))


def contact_pose(profile: MotionProfile, world: dict[str, chess.Piece], site: str, piece: chess.Piece,
                 action: str, model: ArmModel | None = None) -> dict:
    """Static contact with open and closed fingers. Pick expects the piece in ``world``."""
    model = model or ArmModel.from_profile(profile)
    reach = contact_reach(profile, site, piece.piece_type, model)
    target = profile.grip_target(site, piece.piece_type)
    result = dict(target_mm=_round(target), category=reach if reach != "ok" else None)
    if reach != "ok":
        return result
    opened = profile.arm.limits[5][0]
    closed = model.grip_angle(2*profile.radii[piece.piece_type-1])
    before = dict(world)
    after = dict(world)
    if action == "pick":
        after.pop(site)
    else:
        before.pop(site, None)
        after[site] = piece
    empty = obstacle_check(profile, {})
    clear_before, clear_after = obstacle_check(profile, before), obstacle_check(profile, after)
    held_before = piece if action == "place" else None
    held_after = piece if action == "pick" else None
    start, end = (opened, closed) if action == "pick" else (closed, opened)
    rank, best = -1, "collisione-braccio"
    for roll in ROLLS:
        for joints in model.solutions(target, grip=start, roll=roll, pitch_window=0.):
            if not forward_family(profile, target, joints):
                continue
            first = model.forward(joints)
            if not empty(model.forward((*joints[:5], opened))):
                stage, category = 0, "vassoio/base"
            elif not clear_before(first, site, held_before):
                stage, category = 1, ("collisione-pezzo-trasportato" if held_before and clear_before(first, site)
                                      else "collisione-braccio")
            elif not _finger_sweep(model, joints, start, end, lambda pose: clear_before(pose, site, held_before)):
                stage, category = 2, "collisione-braccio"
            elif not clear_after(model.forward((*joints[:5], end)), site, held_after):
                held_only = held_after is not None and clear_after(model.forward((*joints[:5], end)), site)
                stage, category = 3, "collisione-pezzo-trasportato" if held_only else "collisione-braccio"
            else:
                result.update(category=None, joints_deg=_degrees(joints), roll_deg=round(degrees(roll), 1))
                return result
            if stage > rank:
                rank, best = stage, category
                result["joints_deg"] = _degrees(joints)
    result["category"] = best
    return result


def transit_pose(profile, world, site, held, model):
    x, y, _ = profile.site_xyz(site)
    clear = obstacle_check(profile, world)
    try:
        pose = model.inverse((x, y, profile.safe_z), grip=profile.arm.limits[5][0],
                             is_clear=lambda candidate: clear(candidate, "", held))
    except MotionError:
        return None
    return _degrees(pose.joints)


def _round(values, digits=2):
    return None if values is None else [round(float(value), digits) for value in values]


def _degrees(joints):
    return None if joints is None else [round(degrees(value), 2) for value in joints]


# ---------------------------------------------------------------- level A

def neighbors(profile: MotionProfile, site: str) -> dict[str, chess.Piece]:
    """Eight tallest, widest neighbors: kings on the board and queens in the trays."""
    if site in chess.SQUARE_NAMES:
        square = chess.parse_square(site)
        sites = [chess.square_name(other) for other in chess.SQUARES
                 if other != square and chess.square_distance(other, square) == 1]
        return {other: chess.Piece(chess.KING, index % 2 == 0) for index, other in enumerate(sites)}
    color = site in profile.deposit_sites_for_color(chess.WHITE)
    center = profile.site_xyz(site)
    near = [other for other in profile.deposit_sites_for_color(color)
            if other != site and dist(profile.site_xyz(other)[:2], center[:2]) < 1.5*profile.tray_pitch_mm]
    return {other: chess.Piece(chess.QUEEN, color) for other in near}


def level_a_cases(profile: MotionProfile) -> list[dict]:
    cases = []
    for site in (*chess.SQUARE_NAMES, *profile.deposit_sites):
        kinds = chess.PIECE_TYPES if site in chess.SQUARE_NAMES else chess.PIECE_TYPES[:-1]
        for kind in kinds:
            for scene in ("vuota", "affollata"):
                cases.append(dict(id=f"A/{scene}/{site}/{NAMES[kind]}", level="A", site=site, kind=kind, scene=scene))
    return cases


def run_static(profile: MotionProfile, case: dict) -> dict:
    model = ArmModel.from_profile(profile)
    site, kind = case["site"], case["kind"]
    color = site not in profile.deposit_sites or site in profile.deposit_sites_for_color(chess.WHITE)
    piece = chess.Piece(kind, color)
    world = neighbors(profile, site) if case["scene"] == "affollata" else {}
    pick = contact_pose(profile, {**world, site: piece}, site, piece, "pick", model)
    place = contact_pose(profile, world, site, piece, "place", model)
    above = transit_pose(profile, world, site, None, model)
    loaded = transit_pose(profile, world, site, piece, model)
    ok = pick["category"] is None and place["category"] is None and above is not None and loaded is not None
    category = pick["category"] or place["category"] or (None if ok else "collisione-braccio")
    return dict(id=case["id"], level="A", site=site, piece=NAMES[kind], scene=case["scene"],
                status="riuscito" if ok else "respinto", category=category,
                phase=None if ok else "presa" if pick["category"] else "rilascio" if place["category"] else "transito",
                target_mm=pick["target_mm"], joints_deg=pick.get("joints_deg") or place.get("joints_deg"),
                transit=above is not None, transit_loaded=loaded is not None)


# ---------------------------------------------------------------- positions

KING_SPOTS = ("a1", "a8", "b1", "b8", "a4", "a5", "h1", "h8", "a2", "a7", "b4", "b5", "e1", "e8", "d1", "d8")


def make_board(pieces: dict[str, chess.Piece], turn: chess.Color, avoid=()) -> chess.Board | None:
    """Add both kings away from the given pieces and return a legal, valid board."""
    have = {piece.color for piece in pieces.values() if piece.piece_type == chess.KING}
    for white in ([None] if chess.WHITE in have else KING_SPOTS):
        for black in ([None] if chess.BLACK in have else KING_SPOTS):
            board = chess.Board(None)
            for site, piece in pieces.items():
                board.set_piece_at(chess.parse_square(site), piece)
            spots = [(white, chess.WHITE), (black, chess.BLACK)]
            if any(spot in pieces or spot in avoid for spot, _ in spots if spot):
                continue
            if white and black and chess.square_distance(chess.parse_square(white), chess.parse_square(black)) < 2:
                continue
            for spot, color in spots:
                if spot:
                    board.set_piece_at(chess.parse_square(spot), chess.Piece(chess.KING, color))
            board.turn = turn
            if board.is_valid():
                return board
    return None


def _counts_ok(board: chess.Board) -> bool:
    return all(len(board.pieces(kind, color)) <= LIMITS[kind] for kind in LIMITS for color in chess.COLORS)


def add_neighbors(board: chess.Board, move: chess.Move, rng: random.Random, count: int = 3) -> chess.Board:
    """Realistic neighbors next to source and destination that keep the move legal."""
    line = set(chess.SquareSet(chess.between(move.from_square, move.to_square)))
    spots = sorted({other for square in (move.from_square, move.to_square) for other in chess.SQUARES
                    if chess.square_distance(other, square) == 1} - line - {move.from_square, move.to_square})
    rng.shuffle(spots)
    added = 0
    for square in spots:
        if added == count or board.piece_at(square):
            continue
        kind = rng.choice((chess.PAWN, chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))
        if kind == chess.PAWN and chess.square_rank(square) in (0, 7):
            kind = chess.KNIGHT
        trial = board.copy(stack=False)
        trial.set_piece_at(square, chess.Piece(kind, rng.random() < .5))
        if trial.is_valid() and move in trial.legal_moves and _counts_ok(trial):
            board, added = trial, added+1
    return board


def level_b_cases() -> list[dict]:
    cases = []
    for square in chess.SQUARES:
        name = chess.square_name(square)
        for kind in chess.PIECE_TYPES:
            if kind == chess.PAWN and chess.square_rank(square) in (0, 7):
                continue
            for color in chess.COLORS:
                mover = chess.Piece(kind, color)
                board = make_board({name: mover}, color)
                if board is None:
                    continue
                own = [move for move in board.legal_moves if move.from_square == square and not move.promotion]
                if not own:
                    continue
                ordered = sorted(own, key=lambda move: (chess.square_distance(square, move.to_square),
                                                        dist(divmod(square, 8), divmod(move.to_square, 8)), move.uci()))
                tag = f"{name}/{mover.symbol()}"
                rng = random.Random(f"B/{tag}")
                selected = [("vicina", ordered[0]), ("lontana", ordered[-1])]
                for label, move in selected:
                    final = add_neighbors(board, move, random.Random(f"B/{tag}/{label}"))
                    cases.append(dict(id=f"B/{label}/{tag}", level="B", group=label,
                                      fen=final.fen(), move=move.uci()))
                # Capture toward the opponent's deposit with a varying victim.
                victims = [chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]
                victim = victims[(square+kind) % 5]
                for move in reversed(ordered):
                    target = move.to_square
                    if kind == chess.PAWN:
                        file = chess.square_file(square) + (1 if chess.square_file(square) < 7 else -1)
                        target = chess.square(file, chess.square_rank(square) + (1 if color else -1))
                        if chess.square_rank(target) in (0, 7):
                            break
                    if victim == chess.PAWN and chess.square_rank(target) in (0, 7):
                        victim = chess.KNIGHT
                    trial = make_board({name: mover, chess.square_name(target): chess.Piece(victim, not color)}, color)
                    capture = chess.Move(square, target)
                    if trial is not None and capture in trial.legal_moves:
                        final = add_neighbors(trial, capture, rng)
                        cases.append(dict(id=f"B/cattura/{tag}", level="B", group="cattura",
                                          fen=final.fen(), move=capture.uci()))
                        break
    return cases


def level_c_cases() -> list[dict]:
    cases = []
    castle = "r3k2r/pppqbppp/2npbn2/4p3/4P3/2NPBN2/PPPQBPPP/R3K2R {} KQkq - 0 1"
    for color, moves in (("w", ("e1g1", "e1c1")), ("b", ("e8g8", "e8c8"))):
        for uci in moves:
            cases.append(dict(id=f"C/arrocco/{uci}", level="C", group="arrocco", fen=castle.format(color),
                              move=uci, orders=True))
    for color in chess.COLORS:
        rank = 4 if color else 3
        for file in range(8):
            for side in (-1, 1):
                other = file+side
                if not 0 <= other < 8:
                    continue
                pieces = {chess.square_name(chess.square(file, rank)): chess.Piece(chess.PAWN, color),
                          chess.square_name(chess.square(other, rank)): chess.Piece(chess.PAWN, not color)}
                board = make_board(pieces, color)
                if board is None:
                    continue
                board.ep_square = chess.square(other, rank + (1 if color else -1))
                move = chess.Move(chess.square(file, rank), board.ep_square)
                if move in board.legal_moves:
                    cases.append(dict(id=f"C/en-passant/{move.uci()}", level="C", group="en passant",
                                      fen=board.fen(en_passant="fen"), move=move.uci()))
    for color in chess.COLORS:
        rank = 6 if color else 1
        last = 7 if color else 0
        for file in range(8):
            source = chess.square(file, rank)
            for capture in (False, True):
                pieces = {chess.square_name(source): chess.Piece(chess.PAWN, color)}
                target = chess.square(file, last)
                if capture:
                    other = file + (1 if file < 7 else -1)
                    target = chess.square(other, last)
                    pieces[chess.square_name(target)] = chess.Piece(chess.ROOK, not color)
                board = make_board(pieces, color, avoid=(chess.square_name(target),))
                if board is None:
                    continue
                for kind in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
                    move = chess.Move(source, target, promotion=kind)
                    if move in board.legal_moves:
                        group = "promozione con cattura" if capture else "promozione"
                        cases.append(dict(id=f"C/{group}/{move.uci()}", level="C", group=group,
                                          fen=board.fen(), move=move.uci()))
    # The deposit lacks a second queen: physical mode refuses, digital mode plays the move.
    for fen, uci in (("4k3/P7/8/8/8/8/8/3QK3 w - - 0 1", "a7a8q"), ("3qk3/8/8/8/8/8/6p1/4K3 b - - 0 1", "g2g1q")):
        cases.append(dict(id=f"C/digitale/{uci}", level="C", group="modalità digitale", fen=fen, move=uci,
                          digital=True))
    for color in chess.COLORS:
        for attacker in chess.PIECE_TYPES:
            for victim in chess.PIECE_TYPES[:-1]:
                rng = random.Random(f"C/cattura/{attacker}/{victim}/{color}")
                for _ in range(200):
                    source = rng.choice(chess.SQUARES)
                    mover = chess.Piece(attacker, color)
                    board = make_board({chess.square_name(source): mover}, color)
                    if board is None or (attacker == chess.PAWN and chess.square_rank(source) in (0, 7)):
                        continue
                    options = [move for move in chess.Board.generate_pseudo_legal_moves(board)
                               if move.from_square == source and not move.promotion]
                    if attacker == chess.PAWN:
                        options = [chess.Move(source, source + (7 if color else -9) + delta)
                                   for delta in (0, 2) if 0 <= source + (7 if color else -9) + delta < 64
                                   and abs(chess.square_file(source + (7 if color else -9) + delta)
                                           - chess.square_file(source)) == 1]
                    rng.shuffle(options)
                    found = None
                    for move in options:
                        if victim == chess.PAWN and chess.square_rank(move.to_square) in (0, 7):
                            continue
                        if chess.square_rank(move.to_square) in (0, 7) and attacker == chess.PAWN:
                            continue
                        trial = make_board({chess.square_name(source): mover,
                                            chess.square_name(move.to_square): chess.Piece(victim, not color)}, color)
                        if trial is not None and move in trial.legal_moves:
                            found = add_neighbors(trial, move, rng), move
                            break
                    if found:
                        name = f"{mover.symbol()}x{chess.piece_symbol(victim)}"
                        cases.append(dict(id=f"C/coppia/{name}", level="C", group="catture per coppia",
                                          fen=found[0].fen(), move=found[1].uci()))
                        break
    return cases


HISTORICAL = (
    ("h2", "h3", "P", {"g2": "P", "g3": "p"}), ("h7", "h6", "p", {"g7": "p", "h8": "r"}),
    ("d4", "e5", "N", {"c4": "r", "f5": "B"}), ("c5", "d5", "K", {"b6": "p", "e6": "p"}),
    ("a1", "c3", "R", {"b1": "N", "b2": "P"}), ("e5", "a8", "q", {"b8": "n", "a7": "p"}),
    ("h6", "C1", "B", {"C0": "P", "C2": "N"}), ("C1", "g6", "B", {"C0": "P", "C2": "N"}),
    ("g3", "C16", "q", {"C15": "p", "C17": "n"}), ("C16", "g3", "q", {"C15": "p", "C17": "n"}),
    ("f6", "h5", "k", {"f7": "p", "g5": "P"}), ("h4", "C29", "p", {"C28": "b", "g4": "P"}),
)


def level_r_cases() -> list[dict]:
    return [dict(id=f"R/{source}-{destination}", level="R", group="campagna 4C", source=source,
                 destination=destination, piece=piece, neighbors=near)
            for source, destination, piece, near in HISTORICAL]


def level_d_cases(games: int = GAMES) -> list[dict]:
    return [dict(id=f"D/partita-{seed:02d}", level="D", group="partita sintetica", seed=seed)
            for seed in range(1, games+1)]


# ---------------------------------------------------------------- moves

def _frames(error):
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        head = error.__traceback__
        while head:
            yield head.tb_frame
            head = head.tb_next
        error = error.__cause__ or error.__context__


def stop_pose(error):
    """J1–J6 of the last verified pose where the planner stopped, if available."""
    pose = None
    for frame in _frames(error):
        local = frame.f_locals
        if frame.f_code.co_name == "_move" and local.get("beam"):
            pose = local["beam"][0][1]
        elif frame.f_code.co_name == "__init__" and "pose" in local and hasattr(local["pose"], "joints"):
            pose = pose or local["pose"]
    return None if pose is None else _degrees(pose.joints)


def trajectory_error(error):
    while error is not None:
        if isinstance(error, TrajectoryError) and error.step is not None:
            return error
        error = error.__cause__
    return None


def move_sites(board, move, stock, profile):
    transfers, _ = next(move_candidates(board, move, stock, profile, choices=1))
    world = stock.occupancy
    sites = []
    for item in transfers:
        piece = world[item.source]
        sites += [(item.source, piece, "pick"), (item.target, piece, "place")]
        world[item.target] = world.pop(item.source)
    return sites


def classify(profile, board, move, stock, error, cancelled) -> tuple[str, dict]:
    detail = {}
    if cancelled.is_set():
        return "budget/timeout", detail
    try:
        sites = move_sites(board, move, stock, profile)
    except MotionError:
        sites = []
    model = ArmModel.from_profile(profile)
    unreachable = [(site, piece.symbol(), contact_reach(profile, site, piece.piece_type, model))
                   for site, piece, _ in sites]
    unreachable = [item for item in unreachable if item[2] != "ok"]
    if unreachable:
        detail["siti_irraggiungibili"] = [f"{site} {symbol} ({reason})" for site, symbol, reason in unreachable]
        return ("estensione" if any(item[2] == "estensione" for item in unreachable) else "inclinazione"), detail
    failure = trajectory_error(error)
    text = str(error)
    if failure is not None:
        step = failure.step
        detail.update(phase=step.label, site=step.site or None, constraints=list(failure.constraints))
        if step.site:
            world = stock.occupancy
            for site, piece, action in sites:
                if site == step.site:
                    static = contact_pose(profile, world if action == "pick" else
                                          {key: value for key, value in world.items() if key != site},
                                          site, piece, action, model)
                    if static["category"]:
                        detail["contatto_statico"] = static["category"]
                        return static["category"], detail
                    break
        constraints = set(failure.constraints)
        if "continuità articolare" in constraints:
            return "continuità", detail
        if "ingombro del pezzo al contatto" in constraints or "scena aggiornata" in text:
            return "collisione-pezzo-trasportato", detail
        if constraints & {"collisione nella posa", "vincolo lungo l’interpolazione"} or "dita" in text:
            return "collisione-braccio", detail
        if "cinematica inversa" in constraints:
            return "estensione", detail
    if "Spazio per le dita" in text:
        return "collisione-braccio", detail
    return "difetto-pianificatore", detail


def execute(session: Session, move: chess.Move, budget: float, robustness: bool) -> dict:
    """Plan through the GUI path, run the simulated move and verify the final scene."""
    board = session.game.board.copy(stack=False)
    stock = session.sim.stock
    cancelled = Event()
    timer = Timer(budget, cancelled.set)
    started = monotonic()
    record = dict(move=move.uci(), fen=board.fen())
    timer.start()
    try:
        request = session.prepare_robot(move)
        run = resolve_move(request, session.arm_pose, cancelled)
        session.accept_robot(move, request, run)
        while session.active:
            session.tick(180., force=True)
        record.update(status="riuscito", alternatives=run.alternatives_tested,
                      samples=sum(map(len, run.samples.values())), **joint_rates(session.sim.profile, run))
        if robustness:
            record["robustezza"] = robustness_check(session.sim.profile, run)
    except PromotionUnavailable as error:
        record.update(status="non disponibile", detail=str(error))
        session.stop(str(error))
    except (MotionError, InventoryError) as error:
        category, detail = classify(session.sim.profile, board, move, stock, error, cancelled)
        target = getattr(error, "target", None)
        record.update(status="timeout" if category == "budget/timeout" else "respinto", category=category,
                      message=str(error)[:600], target_mm=_round(target), joints_deg=stop_pose(error), **detail)
        session.stop(str(error), robot_move=move)
    except Exception as error:  # A planner defect must be counted, not hidden.
        record.update(status="respinto", category="difetto-pianificatore",
                      message=f"{type(error).__name__}: {error}"[:600], trace=traceback.format_exc(limit=4))
        session.stop(str(error), robot_move=move)
    finally:
        timer.cancel()
    record["seconds"] = round(monotonic()-started, 3)
    return record


def joint_rates(profile: MotionProfile, run) -> dict:
    """Largest joint step and the joint speed it implies at the simulator's nominal speed.

    The simulator moves the TCP with a cubic profile whose peak speed is 1.5 times the mean.
    Servo speed limits are not modelled: the value is compared with the manufacturer's data.
    """
    largest_step, largest_rate, tilt = 0., 0., 0.
    model = run.model
    position = run.plan.start_xyz
    held = False
    for step in run.plan.steps:
        samples = run.samples[id(step)]
        if step.kind != "move":
            held = step.kind == "pick"
            continue
        length = dist(position, step.target)
        position = step.target
        if held:
            tilt = max(tilt, *(model.forward(joints).tilt for joints in samples))
        if len(samples) < 2 or length < 1e-9:
            continue
        spacing = length/(len(samples)-1)
        for before, after in zip(samples, samples[1:]):
            jump = max(abs(a-b) for a, b in zip(before[:5], after[:5]))
            largest_step = max(largest_step, jump)
            largest_rate = max(largest_rate, jump/spacing*profile.speed_mm_s*1.5)
    return dict(salto_max_rad=round(largest_step, 4), velocita_max_rad_s=round(largest_rate, 2),
                inclinazione_max_in_presa_deg=round(degrees(tilt), 1))


def resume_after(session: Session, move: chess.Move) -> None:
    """Continue the synthetic game as if an operator moved the piece, keeping the inventory."""
    session.recover()
    session.sim.sync_human(session.game.board, move)
    session.game.commit(move)
    session.confirmed = session.sim.stock


def run_move(profile: MotionProfile, case: dict, budget: float, robustness: bool) -> dict:
    board = chess.Board(case["fen"])
    move = chess.Move.from_uci(case["move"])
    base = dict(id=case["id"], level=case["level"], group=case["group"])
    if case.get("digital"):
        session = Session(Game(board.copy()), profile, human_color=None)
        physical = execute(session, move, budget, False)
        digital = Session(Game(board.copy()), profile, human_color=None, digital=True)
        digital.start_robot(move)
        ok = physical["status"] == "non disponibile" and digital.game.board.peek() == move
        return {**base, **physical, "status": "riuscito" if ok else "respinto",
                "category": None if ok else "difetto-pianificatore", "digitale": "mossa registrata"}
    # The session plays the move on its own board: the case keeps the position for the order check.
    session = Session(Game(board.copy()), profile, human_color=None)
    record = {**base, **execute(session, move, budget, robustness)}
    if case.get("orders") and record.get("category") in GEOMETRIC:
        record["ordini"] = "non provati: casella fuori portata"
    elif case.get("orders") and board.is_castling(move):
        record["ordini"] = castling_orders(profile, board, move, budget)
    return record


def castling_orders(profile, board, move, budget):
    """Both transfer orders of the first castling candidate, each with the retry budget."""
    session = Session(Game(board.copy()), profile, human_color=None)
    request = session.prepare_robot(move)
    plans = []
    for plan in request.plans():
        plans.append(plan)
        if len(plans) == 2:
            break
    result = {}
    for plan in plans:
        first = next(step for step in plan.steps if step.kind == "pick")
        label = "re prima" if first.piece.piece_type == chess.KING else "torre prima"
        cancelled = Event()
        timer = Timer(budget, cancelled.set)
        timer.start()
        started = monotonic()
        try:
            plan_route(profile, plan, session.arm_pose, cancelled, max_alternatives=16)
            result[label] = dict(status="riuscito")
        except MotionError as error:
            category, detail = classify(profile, board, move, session.sim.stock, error, cancelled)
            result[label] = dict(status="timeout" if cancelled.is_set() else "respinto", category=category, **detail)
        finally:
            timer.cancel()
        result[label]["seconds"] = round(monotonic()-started, 3)
    return result


def run_game(profile: MotionProfile, case: dict, budget: float, robustness: bool, plies: int = GAME_PLIES) -> dict:
    rng = random.Random(case["seed"])
    session = Session(Game(), profile, human_color=None)
    moves = []
    while len(moves) < plies and not session.game.finished:
        board = session.game.board
        legal = sorted(board.legal_moves, key=chess.Move.uci)
        # A player chooses a promotion only with a captured original of that type in the deposit.
        playable = [move for move in legal
                    if not move.promotion or move in alternatives(board, move, session.sim.stock)] or legal
        captures = [move for move in playable if board.is_capture(move)]
        move = rng.choice(captures if captures and rng.random() < .5 else playable)
        record = execute(session, move, budget, robustness)
        record["ply"] = len(moves)
        if record["status"] == "non disponibile":
            moves.append(record)
            break
        if record["status"] != "riuscito":
            resume_after(session, move)
        moves.append(record)
    return dict(id=case["id"], level="D", group=case["group"], seed=case["seed"],
                pgn=" ".join(move["move"] for move in moves), moves=moves,
                status="riuscito" if all(move["status"] == "riuscito" for move in moves) else "respinto")


def run_historical(profile: MotionProfile, case: dict, budget: float) -> dict:
    """Phase 4C transfers, with the same direct planner entry point and three alternatives."""
    contents = {site: chess.Piece.from_symbol(symbol) for site, symbol in
                {**case["neighbors"], case["source"]: case["piece"]}.items()}
    model = ArmModel.from_profile(profile)
    record = dict(id=case["id"], level="R", group=case["group"], move=f"{case['source']}-{case['destination']}")
    cancelled = Event()
    timer = Timer(budget, cancelled.set)
    timer.start()
    started = monotonic()
    try:
        initial = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                                is_clear=obstacle_check(profile, contents))
        plan = transfer_plan(profile, profile.home_xyz, contents, [(case["source"], case["destination"])])
        plan_route(profile, plan, initial, cancelled, max_alternatives=3)
        record.update(status="riuscito")
    except MotionError as error:
        piece = contents[case["source"]]
        reach = [contact_reach(profile, site, piece.piece_type, model) for site in (case["source"], case["destination"])]
        failure = trajectory_error(error)
        category = ("budget/timeout" if cancelled.is_set() else next((item for item in reach if item != "ok"), None)
                    or ("continuità" if failure and "continuità articolare" in failure.constraints
                        else "collisione-braccio"))
        record.update(status="timeout" if cancelled.is_set() else "respinto", category=category,
                      message=str(error)[:400], joints_deg=stop_pose(error),
                      phase=failure.step.label if failure else None)
    finally:
        timer.cancel()
    record["seconds"] = round(monotonic()-started, 3)
    return record


# ---------------------------------------------------------------- level E

def perturbed(profile: MotionProfile, dx=0., dy=0., yaw=0., pieces=0., board=0., dz=0.) -> MotionProfile:
    x, y, z = profile.arm_origin
    changes = dict(arm_origin=(x+dx, y+dy, z+dz), arm_yaw_deg=profile.arm_yaw_deg+yaw)
    if pieces:
        # Envelope of a piece displaced up to the given distance in any direction.
        changes["radii"] = tuple(radius+pieces for radius in profile.radii)
    if board:
        # The cruise altitude only enters the profile validation: the replay keeps the planned joints.
        changes.update(a1=(*profile.a1[:2], profile.a1[2]+board),
                       board_thickness_mm=profile.board_thickness_mm+board,
                       safe_z=profile.safe_z+max(0., board))
    return replace(profile, **changes)


def robustness_check(profile: MotionProfile, run) -> dict:
    """Replay the accepted joint samples in perturbed scenes. Collisions use the unchanged predicate."""
    result = {}
    for label, options in PERTURBATIONS:
        try:
            world_profile = perturbed(profile, **options)
            result[label] = _replay(world_profile, profile, run, options.get("pieces", 0.))
        except MotionError as error:  # Counted as not robust, never as a failed move.
            result[label] = f"scena perturbata non valida: {error}"
    failed = sorted(label for label, value in result.items() if value != "ok")
    return dict(robusto=not failed, falliti=failed, dettaglio={label: result[label] for label in failed})


def _replay(world: MotionProfile, nominal: MotionProfile, run, slack_extra: float) -> str:
    model = ArmModel.from_profile(world)
    plan = run.plan
    inventory = dict(plan.start_inventory)
    held = None
    grip_heights = list(world.grip_heights)

    def checker():
        # Only the carried piece's anchor changes. The cruise altitude enters the profile
        # validation alone, since the replay keeps the planned joints.
        tallest = max(world.site_xyz(site)[2] for site in (*chess.SQUARE_NAMES, *world.deposit_sites))
        floor = tallest + max(world.heights) + max(grip_heights) + world.clearance_mm
        scene = replace(world, grip_heights=tuple(grip_heights), safe_z=max(world.safe_z, floor))
        return obstacle_check(scene, inventory)

    clear = checker()
    previous = None
    for step in plan.steps:
        samples = run.samples[id(step)]
        if step.kind == "move":
            for joints in samples:
                pose = model.forward(joints)
                if not clear(pose, step.site, held):
                    return f"collisione: {step.label}"
                if previous is not None:
                    count = max(2, ceil(max(abs(a-b) for a, b in zip(previous, joints))/INTERPOLATION_INCREMENT))
                    for tick in range(1, count):
                        middle = tuple(a+(b-a)*tick/count for a, b in zip(previous, joints))
                        if not clear(model.forward(middle), step.site, held):
                            return f"collisione nell'interpolazione: {step.label}"
                previous = joints
            continue
        before, after = samples
        pose = model.forward(after)
        site = world.site_xyz(step.site)
        index = step.piece.piece_type-1
        slack = (world.arm.jaw_open_mm - 2*nominal.radii[index])/2
        offset = dist(pose.tcp[:2], site[:2]) + slack_extra
        grasp = pose.tcp[2]-site[2]
        if step.kind == "pick":
            if offset > slack + 1e-6:
                return f"presa disallineata di {offset:.1f} mm in {step.site} (gioco {slack:.1f} mm)"
            if not world.clearance_mm <= grasp <= world.heights[index]-world.clearance_mm:
                return f"quota di presa fuori dal pezzo in {step.site}"
            grip_heights[index] = grasp
        for fraction in range(7):
            angle = before[5] + (after[5]-before[5])*fraction/6
            if not clear(model.forward((*before[:5], angle)), step.site, held):
                return f"collisione durante la manovra delle dita: {step.label}"
        held = _grip(inventory, held, step)
        if step.kind == "place":
            grip_heights[index] = world.grip_heights[index]
        clear = checker()
        if not clear(pose, step.site, held):
            return f"collisione con la scena aggiornata: {step.label}"
        previous = after
    return "ok"


# ---------------------------------------------------------------- campaign

def run_case(profile_name: str, case: dict, budget: float, robustness: bool) -> dict:
    profile = variant_profile(profile_name)
    started = monotonic()
    try:
        if case["level"] == "A":
            result = run_static(profile, case)
        elif case["level"] == "D":
            result = run_game(profile, case, budget, robustness)
        elif case["level"] == "R":
            result = run_historical(profile, case, budget)
        else:
            result = run_move(profile, case, budget, robustness)
    except Exception as error:
        result = dict(id=case["id"], level=case["level"], status="respinto", category="difetto-pianificatore",
                      message=f"{type(error).__name__}: {error}"[:600], trace=traceback.format_exc(limit=6))
    result.setdefault("seconds", round(monotonic()-started, 3))
    return result


def build_cases(levels: str, games: int) -> list[dict]:
    profile = lateral_profile()
    cases = []
    if "A" in levels:
        cases += level_a_cases(profile)
    if "R" in levels:
        cases += level_r_cases()
    if "B" in levels:
        cases += level_b_cases()
    if "C" in levels:
        cases += level_c_cases()
    if "D" in levels:
        cases += level_d_cases(games)
    return cases


def summary(records: list[dict]) -> dict:
    result = {}
    for level in "ARBCD":
        rows = [row for row in records if row["level"] == level]
        if not rows:
            continue
        units = [move for row in rows for move in row["moves"]] if level == "D" else rows
        counts = Counter(unit["status"] for unit in units)
        causes = Counter(unit.get("category") for unit in units if unit["status"] in ("respinto", "timeout"))
        groups = {}
        for row in rows:
            group = row.get("group") or row.get("scene")
            members = row["moves"] if level == "D" else [row]
            entry = groups.setdefault(group, Counter())
            entry.update(member["status"] for member in members)
        item = dict(casi=len(units), esiti=dict(counts), cause={key: causes[key] for key in CATEGORIES if causes[key]},
                    gruppi={key: dict(value) for key, value in groups.items()})
        seconds = sorted(unit.get("seconds", 0.) for unit in units)
        if seconds:
            item["secondi"] = dict(mediana=seconds[len(seconds)//2], massimo=seconds[-1],
                                   p95=seconds[min(len(seconds)-1, int(.95*len(seconds)))])
        rates = sorted(unit["velocita_max_rad_s"] for unit in units if "velocita_max_rad_s" in unit)
        if rates:
            item["cinematica_dei_piani"] = dict(
                salto_max_rad=max(unit["salto_max_rad"] for unit in units if "salto_max_rad" in unit),
                velocita_max_rad_s=rates[-1], velocita_p95_rad_s=rates[min(len(rates)-1, int(.95*len(rates)))],
                inclinazione_max_in_presa_deg=max(unit["inclinazione_max_in_presa_deg"] for unit in units
                                                  if "inclinazione_max_in_presa_deg" in unit))
        robust = [unit["robustezza"] for unit in units if "robustezza" in unit]
        if robust:
            failures = Counter(label for value in robust for label in value["falliti"])
            item["robustezza"] = dict(verificati=len(robust), robusti=sum(value["robusto"] for value in robust),
                                      perturbazioni_fallite=dict(failures.most_common()))
        if level == "A":
            for scene in ("vuota", "affollata"):
                scoped = [row for row in rows if row["scene"] == scene]
                board = {}
                for row in scoped:
                    board.setdefault(row["site"], []).append(row["status"] == "riuscito")
                item[scene] = dict(
                    caselle_tutti_i_tipi=sum(all(v) for k, v in board.items() if k in chess.SQUARE_NAMES),
                    depositi_tutti_i_tipi=sum(all(v) for k, v in board.items() if k not in chess.SQUARE_NAMES),
                    caselle_almeno_un_tipo=sum(any(v) for k, v in board.items() if k in chess.SQUARE_NAMES))
        if level in "BCD":
            geometric = sum(causes[key] for key in GEOMETRIC)
            item["esclusi_per_geometria"] = geometric
            item["riusciti_su_raggiungibili"] = f"{counts['riuscito']}/{len(units)-geometric}"
        result[level] = item
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--levels", default="ARBCD", help="Livelli da eseguire, per esempio ABC")
    parser.add_argument("--profile", default="nominale", help="nominale, rialzo:95, distanza:65, lungo-lato:40…")
    parser.add_argument("--budget", type=float, default=BUDGET_SECONDS, help="Secondi per mossa")
    parser.add_argument("--games", type=int, default=GAMES)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)-2))
    parser.add_argument("--no-robustness", action="store_true", help="Salta il livello E")
    parser.add_argument("--checkpoint", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None, help="File JSON dei risultati")
    parser.add_argument("--label", default="corrente", help="Chiave della campagna nel file di uscita")
    parser.add_argument("--only", default="", help="Esegue solo i casi il cui ID contiene questo testo")
    args = parser.parse_args()
    cases = [case for case in build_cases(args.levels.upper(), args.games) if args.only in case["id"]]
    name = args.profile.replace(":", "_")
    checkpoint = args.checkpoint or CHECKPOINTS / f"{args.label}-{name}.jsonl"
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if checkpoint.exists():
        for line in checkpoint.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                done[row["id"]] = row
    pending = [case for case in cases if case["id"] not in done]
    print(f"{len(cases)} casi, {len(done)} già nel checkpoint, {len(pending)} da eseguire", flush=True)
    started = monotonic()
    robustness = not args.no_robustness
    with checkpoint.open("a", encoding="utf-8") as stream, ProcessPoolExecutor(args.workers) as pool:
        futures = {pool.submit(run_case, args.profile, case, args.budget, robustness): case for case in pending}
        for index, future in enumerate(as_completed(futures), 1):
            row = future.result()
            done[row["id"]] = row
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            if index % 100 == 0 or row["level"] == "D":
                print(f"{index}/{len(pending)} · {monotonic()-started:.0f} s · {row['id']} {row['status']}", flush=True)
    records = sorted((done[case["id"]] for case in cases), key=lambda row: row["id"])
    report = dict(profilo=args.profile, livelli=args.levels.upper(), budget_s_per_mossa=args.budget,
                  processi=args.workers, durata_s=round(monotonic()-started, 1),
                  perturbazioni=[label for label, _ in PERTURBATIONS] if robustness else [],
                  sintesi=summary(records), esiti=records)
    print(json.dumps(report["sintesi"], ensure_ascii=False, indent=1), flush=True)
    if args.output:
        existing = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
        existing[args.label] = report
        write_json(args.output, existing)


if __name__ == "__main__":
    main()
