"""Pianificazione cartesiana e simulazione del volume occupato da utensile e pezzo."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import dist, hypot, sqrt
from typing import Literal, Protocol

import chess

from .geometry import MotionError, MotionProfile, Point, number, point

Inventory = dict[str, chess.Piece]
Kind = Literal["move", "pick", "place"]
GRIP_SECONDS = .24


@dataclass(frozen=True)
class Step:
    kind: Kind
    target: Point
    label: str
    site: str = ""
    piece: chess.Piece | None = None


@dataclass(frozen=True)
class MotionPlan:
    steps: tuple[Step, ...]
    start_xyz: Point
    start_inventory: tuple[tuple[str, chess.Piece], ...]
    final_inventory: tuple[tuple[str, chess.Piece], ...]

    @property
    def waypoints(self) -> tuple[Point, ...]:
        return (self.start_xyz,) + tuple(step.target for step in self.steps if step.kind == "move")


class Robot(Protocol):
    """Porta di esecuzione non bloccante di un piano cartesiano."""

    def start(self, plan: MotionPlan) -> None: ...
    def tick(self, dt_seconds: float) -> bool: ...
    def stop(self) -> None: ...


def _snapshot(inventory: Inventory) -> tuple[tuple[str, chess.Piece], ...]:
    return tuple(sorted(inventory.items()))


def _initial(board: chess.Board, profile: MotionProfile) -> Inventory:
    inventory = {chess.square_name(s): p for s, p in board.piece_map().items()}
    types = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
    for group, (color, kind) in enumerate((color, kind) for color in chess.COLORS for kind in types):
        for i in range(profile.reserve_per_type):
            inventory[f"R{i * 8 + group}"] = chess.Piece(kind, color)
    return inventory


def _board_view(inventory: Inventory) -> dict[int, chess.Piece]:
    return {chess.parse_square(site): piece for site, piece in inventory.items()
            if site[0].islower()}


def _transfers(board: chess.Board, move: chess.Move, inventory: Inventory) -> list[tuple[str, str]]:
    if board.chess960 or not board.is_valid() or move not in board.legal_moves:
        raise MotionError("Occorre una mossa legale di scacchi standard.")
    if _board_view(inventory) != board.piece_map():
        raise MotionError("La scena osservata non coincide con la partita.")
    transfers: list[tuple[str, str]] = []
    scene = inventory.copy()

    def transfer(source: str, target: str) -> None:
        if source not in scene or target in scene:
            raise MotionError("Prelievo o deposito incompatibile con l'inventario.")
        scene[target] = scene.pop(source)
        transfers.append((source, target))

    def store_piece(source: str) -> None:
        target = next((f"C{i}" for i in range(48) if f"C{i}" not in scene), None)
        if target is None:
            raise MotionError("Deposito dei pezzi pieno.")
        transfer(source, target)

    source, target = chess.square_name(move.from_square), chess.square_name(move.to_square)
    if board.is_capture(move):
        square = move.to_square
        if board.is_en_passant(move):
            square += -8 if board.turn == chess.WHITE else 8
        store_piece(chess.square_name(square))
    if move.promotion:
        promoted = chess.Piece(move.promotion, board.turn)
        reserve = next((s for s, p in scene.items() if s.startswith(("R", "C")) and p == promoted), None)
        if reserve is None:
            raise MotionError("Pezzo di promozione assente dalla riserva e dal deposito.")
        store_piece(source)
        transfer(reserve, target)
    else:
        transfer(source, target)
    if board.is_castling(move):
        rank = source[1]
        rook_source, rook_target = ("h", "f") if board.is_kingside_castling(move) else ("a", "d")
        transfer(rook_source + rank, rook_target + rank)
    expected = board.copy(stack=False)
    expected.push(move)
    if expected.piece_map() != _board_view(scene):
        raise MotionError("La posizione finale prevista è incompatibile con la regola scacchistica.")
    return transfers


def _clear_segment(profile: MotionProfile, start: Point, step: Step, inventory: Inventory,
                   held: chess.Piece | None) -> None:
    """Interseca l'intero segmento con i cilindri verticali dilatati per la pinza."""
    target = step.target
    profile.check_bounds(target)
    radius = profile.tool_radius_mm
    below = above = 0.0
    if held:
        index = held.piece_type - 1
        below = profile.grip_heights[index]
        above = profile.heights[index] - below
        radius = max(radius, profile.radii[index])
    for position in (start, target):
        if any(position[i] - radius < profile.low[i] or position[i] + radius > profile.high[i]
               for i in (0, 1)):
            raise MotionError("Ingombro dell'utensile fuori dallo spazio di lavoro.")
        if (position[2] + above > profile.high[2] or
                position[2] - below < max(profile.low[2], profile.surface_z(position)) - 1e-8):
            raise MotionError("Interferenza con il piano o con i limiti verticali.")
    dx, dy, dz = (b - a for a, b in zip(start, target))
    if abs(dx) + abs(dy) > 1e-8:
        if min(start[2], target[2]) < profile.safe_z or step.site:
            raise MotionError("Traslazione laterale sotto la quota di sicurezza.")
    if step.site and dist(profile.site_xyz(step.site)[:2], target[:2]) > 1e-8:
        raise MotionError("La colonna di avvicinamento è disallineata.")
    for site, piece in inventory.items():
        if site == step.site:
            continue
        x, y, z = profile.site_xyz(site)
        lower = z - above - profile.clearance_mm
        upper = z + profile.heights[piece.piece_type - 1] + below + profile.clearance_mm
        if max(start[2], target[2]) < lower or min(start[2], target[2]) > upper:
            continue
        t0, t1 = 0.0, 1.0
        if dz:
            first, last = sorted(((lower - start[2]) / dz, (upper - start[2]) / dz))
            t0, t1 = max(t0, first), min(t1, last)
        planar_length_sq = dx * dx + dy * dy
        nearest = ((x - start[0]) * dx + (y - start[1]) * dy) / planar_length_sq if planar_length_sq else 0
        t = min(t1, max(t0, nearest))
        if hypot(start[0] + t * dx - x, start[1] + t * dy - y) < (
                radius + profile.radii[piece.piece_type - 1] + profile.clearance_mm):
            predicted = tuple(a+(b-a)*t for a,b in zip(start,target))
            raise MotionError(f"Collisione prevista con il pezzo in {site}.",target=predicted)


def _grip(inventory: Inventory, held: chess.Piece | None, step: Step) -> chess.Piece | None:
    if step.kind == "pick":
        if held or step.piece is None or inventory.get(step.site) != step.piece:
            raise MotionError("Verifica di presa fallita.")
        return inventory.pop(step.site)
    if held is None or step.piece != held or step.site in inventory:
        raise MotionError("Verifica di deposito fallita.")
    inventory[step.site] = held
    return None


def transfer_plan(profile: MotionProfile, start: Point, inventory: Inventory,
                  transfers: list[tuple[str, str]]) -> MotionPlan:
    scene = inventory.copy()
    steps: list[Step] = []
    if start[2] != profile.safe_z:
        steps.append(Step("move", (*start[:2], profile.safe_z), "Salita in sicurezza"))
    held = None
    current = start
    for src, dst in transfers:
        if src not in scene or dst in scene or src == dst:
            raise MotionError("Origine o destinazione del trasferimento non valida.")
        piece = scene[src]
        grip_z = profile.grip_heights[piece.piece_type - 1]
        radius = profile.radii[piece.piece_type - 1]
        if not profile.arm.jaw_closed_mm <= 2*radius <= profile.arm.jaw_open_mm:
            raise MotionError(f"Corsa della pinza insufficiente per il pezzo in {src}.")
        for site, action in ((src, "pick"), (dst, "place")):
            x, y, z = profile.site_xyz(site)
            for other, obstacle in scene.items():
                if other == site:
                    continue
                xyz = profile.site_xyz(other)
                required = radius + profile.radii[obstacle.piece_type-1] + profile.clearance_mm
                if abs(z-xyz[2]) < profile.heights[obstacle.piece_type-1] and (
                    dist((x,y),xyz[:2]) < required + profile.arm.jaw_thickness_mm - 1e-8
                ):
                    raise MotionError(f"Spazio per le dita insufficiente fra {site} e {other}.",
                                      target=(x,y,z+grip_z))
            safe = (x, y, profile.safe_z)
            grip = (x, y, z + grip_z)
            for step in (Step("move", safe, f"Trasferimento sopra {site}"),
                         Step("move", grip, f"Discesa su {site}", site),
                         Step(action, grip, f"{'Presa' if action == 'pick' else 'Deposito'} in {site}", site, piece),
                         Step("move", safe, f"Risalita da {site}", site)):
                if step.kind == "move":
                    _clear_segment(profile, current, step, scene, held)
                else:
                    held = _grip(scene, held, step)
                steps.append(step)
                current = step.target
    return MotionPlan(tuple(steps), start, _snapshot(inventory), _snapshot(scene))


class Simulator:
    """Scena indipendente, con una fase osservabile per ogni chiamata a tick."""

    def __init__(self, board: chess.Board, profile: MotionProfile | None = None) -> None:
        self.profile = profile or MotionProfile()
        self._inventory: Inventory = {}
        self._trail: deque[Point] = deque(maxlen=2000)
        self._plan: MotionPlan | None = None
        self._issued: MotionPlan | None = None
        self._index = 0
        self._elapsed = 0.0
        self.recover(board)

    @property
    def scene(self) -> dict[int, chess.Piece]:
        return _board_view(self._inventory)

    @property
    def inventory(self) -> Inventory:
        return self._inventory.copy()

    @property
    def trajectory(self) -> tuple[Point, ...]:
        return tuple(self._trail)

    @property
    def active(self) -> bool:
        return self._plan is not None

    @property
    def next_step(self) -> Step | None:
        """Fase che il prossimo tick eseguirà o continuerà."""
        return self._plan.steps[self._index] if self._plan is not None else None

    @property
    def grip_progress(self) -> float:
        return min(1., self._elapsed / GRIP_SECONDS)

    def record_manual_pose(self, position: Point) -> None:
        self._ready()
        self.position = position
        self._trail.append(position)
        self._issued = None

    def _ready(self) -> None:
        if self.stopped or self.active or self.held:
            raise MotionError("Braccio occupato o arrestato. Verificare e ripristinare la scena.")

    def stop(self) -> None:
        self._plan = self._issued = None
        self.stopped = True
        self.phase = "Arrestato"

    def recover(self, board: chess.Board) -> None:
        """Riporta solo il banco virtuale all'ultima posizione confermata, inclusi i vassoi."""
        root = board.root()
        if root.chess960 or not root.is_valid():
            raise MotionError("Posizione iniziale non valida per il banco virtuale.")
        inventory = _initial(root, self.profile)
        for move in board.move_stack:
            for src, dst in _transfers(root, move, inventory):
                inventory[dst] = inventory.pop(src)
            root.push(move)
        self._inventory = inventory
        self._plan = self._issued = None
        self.held: chess.Piece | None = None
        self.position: Point = (*self.profile.a1[:2], self.profile.safe_z)
        self._trail.clear()
        self._trail.append(self.position)
        self.stopped = False
        self.phase = "Pronto"

    def sync_human(self, board: chess.Board, move: chess.Move) -> None:
        """Aggiorna la scena dopo un movimento esterno convalidato, senza muovere il TCP."""
        self._ready()
        for src, dst in _transfers(board, move, self._inventory):
            self._inventory[dst] = self._inventory.pop(src)
        self._issued = None

    def plan(self, board: chess.Board, move: chess.Move) -> MotionPlan:
        self._ready()
        transfers = _transfers(board, move, self._inventory)
        self._issued = transfer_plan(self.profile, self.position, self._inventory, transfers)
        return self._issued

    def _preflight(self, steps: list[Step], final: Inventory) -> MotionPlan:
        scene = self._inventory.copy()
        held = self.held
        current = self.position
        for step in steps:
            if step.kind == "move":
                _clear_segment(self.profile, current, step, scene, held)
            else:
                if current != step.target:
                    raise MotionError("Pinza fuori posizione.")
                held = _grip(scene, held, step)
            current = step.target
        if held or scene != final:
            raise MotionError("Piano incoerente con la scena finale.")
        plan = MotionPlan(tuple(steps), self.position, _snapshot(self._inventory), _snapshot(final))
        self._issued = plan
        return plan

    def start(self, plan: MotionPlan) -> None:
        self._ready()
        if (plan is not self._issued or self.position != plan.start_xyz or
                _snapshot(self._inventory) != plan.start_inventory):
            raise MotionError("Piano scaduto. Ripetere la verifica preventiva.")
        self._issued = None
        self._plan = plan
        self._index = 0
        self._elapsed = 0.0
        self._segment_start = self.position
        self.phase = plan.steps[0].label
        self._trail.clear()
        self._trail.append(self.position)

    def plan_manual(self, x: float, y: float, z: float) -> MotionPlan:
        self._ready()
        goal = point((x, y, z))
        steps: list[Step] = []
        if goal[:2] != self.position[:2]:
            steps.append(Step("move", (*self.position[:2], self.profile.safe_z), "Salita manuale"))
            steps.append(Step("move", (*goal[:2], self.profile.safe_z), "Trasferimento manuale"))
        steps.append(Step("move", goal, "Posizionamento manuale"))
        return self._preflight(steps, self._inventory)

    def manual_to(self, x: float, y: float, z: float) -> None:
        self.start(self.plan_manual(x, y, z))

    def tick(self, dt_seconds: float) -> bool:
        """Avanza al massimo di una fase. Restituisce True dopo l'ultima fase."""
        if self.stopped:
            raise MotionError("Arresto attivo.")
        if not number(dt_seconds) or dt_seconds <= 0:
            raise MotionError("Intervallo di simulazione non valido.")
        plan = self._plan
        if plan is None:
            return True
        step = plan.steps[self._index]
        self.phase = step.label
        try:
            if step.kind == "move":
                if self._elapsed == 0:
                    _clear_segment(self.profile, self.position, step, self._inventory, self.held)
                length = dist(self._segment_start, step.target)
                # Interpolazione cubica con velocità nulla ai due estremi.
                duration = max(1.5 * length / self.profile.speed_mm_s,
                               sqrt(6 * length / self.profile.acceleration_mm_s2))
                self._elapsed += dt_seconds
                if self._elapsed < duration:
                    u = self._elapsed / duration
                    s = u * u * (3 - 2 * u)
                    a, b = self._segment_start, step.target
                    self.position = tuple(a[i] + s * (b[i] - a[i]) for i in range(3))
                    self._trail.append(self.position)
                    return False
                self.position = step.target
                self._trail.append(self.position)
            else:
                self._elapsed += dt_seconds
                if self._elapsed < GRIP_SECONDS:
                    return False
                self.held = _grip(self._inventory, self.held, step)
            self._elapsed = 0.0
            self._segment_start = self.position
            self._index += 1
            if self._index == len(plan.steps):
                if _snapshot(self._inventory) != plan.final_inventory or self.held:
                    raise MotionError("Verifica finale del movimento fallita.")
                self._plan = None
                self.phase = "Pronto"
                return True
        except MotionError:
            self.stop()
            raise
        return False
