"""Pianificazione cartesiana e simulazione del volume occupato da utensile e pezzo."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from math import dist, hypot, sqrt
from typing import Literal, Protocol

import chess

from .geometry import MotionError, MotionProfile, Point, number, point
from .inventory import GRIP, PhysicalInventory, PieceState, move_candidates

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
    identity: str = ""


@dataclass(frozen=True)
class MotionPlan:
    steps: tuple[Step, ...]
    start_xyz: Point
    start_inventory: tuple[tuple[str, chess.Piece], ...]
    final_inventory: tuple[tuple[str, chess.Piece], ...]
    start_records: PhysicalInventory | None = None
    final_records: PhysicalInventory | None = None
    configuration: str = "DESKTOP"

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
    return MotionPlan(tuple(steps), start, _snapshot(inventory), _snapshot(scene), configuration=profile.configuration)


@dataclass(frozen=True)
class MoveRequest:
    board: chess.Board
    move: chess.Move
    profile: MotionProfile
    start: Point
    stock: PhysicalInventory

    def plans(self):
        failure = None
        for transfers,final in move_candidates(self.board,self.move,self.stock,self.profile,choices=30):
            # In standard chess the two castling transfers have disjoint sites.
            orders = (transfers, transfers[::-1]) if self.board.is_castling(self.move) else (transfers,)
            for route in orders:
                try:
                    plan = transfer_plan(self.profile,self.start,self.stock.occupancy,
                                         [(item.source,item.target) for item in route])
                except MotionError as exc:
                    failure = exc
                    continue
                ledger, steps = self.stock, []
                for step in plan.steps:
                    if step.kind == "pick":
                        identity = ledger.at(step.site).identity
                        ledger = ledger.move(step.site,GRIP,PieceState.TRANSIT)
                        step = replace(step,identity=identity)
                    elif step.kind == "place":
                        record = final.at(step.site)
                        ledger = ledger.move(GRIP,step.site,record.state)
                        step = replace(step,identity=record.identity)
                    steps.append(step)
                if ledger != final:
                    raise MotionError("Il preflight non conserva le identità dei pezzi.")
                yield replace(plan,steps=tuple(steps),start_records=self.stock,final_records=final)
        if failure is not None:
            raise failure


class Simulator:
    """Scena indipendente, con una fase osservabile per ogni chiamata a tick."""

    def __init__(self, board: chess.Board, profile: MotionProfile | None = None,
                 stock: PhysicalInventory | None = None) -> None:
        self.profile = profile or MotionProfile()
        self._trail: deque[Point] = deque(maxlen=2000)
        self._plan: MotionPlan | None = None
        self._issued: MotionPlan | None = None
        self._request: MoveRequest | None = None
        self._index = 0
        self._elapsed = 0.0
        self.recover(board,stock)

    @property
    def scene(self) -> dict[int, chess.Piece]:
        return self.stock.board_view

    @property
    def inventory(self) -> Inventory:
        return self.stock.occupancy

    @property
    def held(self) -> chess.Piece | None:
        record = self.stock.held
        return record.piece if record else None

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
        self._request = None

    def _ready(self) -> None:
        if self.stopped or self.active or self.held:
            raise MotionError("Braccio occupato o arrestato. Verificare e ripristinare la scena.")

    def stop(self) -> None:
        self._plan = self._issued = None
        self._request = None
        self.stopped = True
        self.phase = "Arrestato"

    def recover(self, board: chess.Board, stock: PhysicalInventory | None = None) -> None:
        """Riporta solo il banco virtuale all'ultima posizione confermata, inclusi i vassoi."""
        root = board.root()
        if root.chess960 or not root.is_valid():
            raise MotionError("Posizione iniziale non valida per il banco virtuale.")
        if stock is None:
            stock = PhysicalInventory.initial(root,self.profile)
            for move in board.move_stack:
                _,stock = next(move_candidates(root,move,stock,self.profile,choices=1))
                root.push(move)
        stock.verify(board,self.profile)
        self.stock = stock
        self._plan = self._issued = None
        self._request = None
        self.position: Point = self.profile.home_xyz
        self._trail.clear()
        self._trail.append(self.position)
        self.stopped = False
        self.phase = "Pronto"

    def sync_human(self, board: chess.Board, move: chess.Move) -> None:
        """Aggiorna la scena dopo un movimento esterno convalidato, senza muovere il TCP."""
        self._ready()
        _, self.stock = next(move_candidates(board,move,self.stock,self.profile,choices=1))
        self._issued = None
        self._request = None

    def prepare(self, board: chess.Board, move: chess.Move) -> MoveRequest:
        self._ready()
        self._request = MoveRequest(board.copy(stack=False),move,self.profile,self.position,self.stock)
        return self._request

    def plan(self, board: chess.Board, move: chess.Move) -> MotionPlan:
        self._issued = next(self.prepare(board,move).plans())
        return self._issued

    def start_verified(self, request: MoveRequest, plan: MotionPlan) -> None:
        if self._request is not request or request.stock != self.stock or plan.start_records != self.stock:
            raise MotionError("Piano scaduto. Ripetere la verifica preventiva.")
        self._issued = plan
        self.start(plan)

    def start_manual_route(self, original: MotionPlan, route: MotionPlan) -> None:
        if (original is not self._issued or any(step.kind != "move" for step in route.steps)
                or not route.steps or route.steps[-1].target != original.steps[-1].target
                or replace(route,steps=original.steps) != original):
            raise MotionError("Il percorso manuale non corrisponde al piano verificato.")
        self.start(self._preflight(list(route.steps),self.inventory))

    def _preflight(self, steps: list[Step], final: Inventory) -> MotionPlan:
        scene = self.inventory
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
        plan = MotionPlan(tuple(steps), self.position, _snapshot(self.inventory), _snapshot(final),
                          self.stock,self.stock,self.profile.configuration)
        self._issued = plan
        return plan

    def start(self, plan: MotionPlan) -> None:
        self._ready()
        if (plan is not self._issued or self.position != plan.start_xyz or
                self.stock != plan.start_records or _snapshot(self.inventory) != plan.start_inventory):
            raise MotionError("Piano scaduto. Ripetere la verifica preventiva.")
        self._issued = None
        self._request = None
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
        return self._preflight(steps, self.inventory)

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
                    _clear_segment(self.profile, self.position, step, self.inventory, self.held)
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
                if step.kind == "pick":
                    record = self.stock.at(step.site)
                    if record is None or record.identity != step.identity:
                        raise MotionError("Identità inattesa al prelievo.")
                    self.stock = self.stock.move(step.site,GRIP,PieceState.TRANSIT)
                else:
                    record = plan.final_records.at(step.site)
                    if record is None or record.identity != step.identity or (
                        self.stock.held is None or self.stock.held.identity != record.identity
                    ):
                        raise MotionError("Identità inattesa al deposito.")
                    self.stock = self.stock.move(GRIP,step.site,record.state)
            self._elapsed = 0.0
            self._segment_start = self.position
            self._index += 1
            if self._index == len(plan.steps):
                if self.stock != plan.final_records or self.held:
                    raise MotionError("Verifica finale del movimento fallita.")
                self._plan = None
                self.phase = "Pronto"
                return True
        except MotionError:
            self.stop()
            raise
        return False
