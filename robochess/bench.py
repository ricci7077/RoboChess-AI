"""Qualifica offline del raccordo tra un piano cartesiano e pose articolari insegnate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import chess

from .geometry import MotionProfile, Point, point
from .motion import Inventory, MotionPlan, Simulator, Step
from .protocol import ArmFault, JointArm, JointLimits, SimulatedTransport

JointPose = tuple[float, ...]
Observation = tuple[Inventory, chess.Piece | None]


def _signature(plan: MotionPlan, profile: MotionProfile) -> str:
    def inventory(entries: tuple) -> dict[str, str]:
        return {key: piece.symbol() for key, piece in entries}

    fingerprint = {
        "profile": asdict(profile),
        "start": plan.start_xyz,
        "before": inventory(plan.start_inventory),
        "after": inventory(plan.final_inventory),
        "steps": [(s.kind, s.target, s.site, s.piece.symbol() if s.piece else None)
                  for s in plan.steps],
    }
    encoded = json.dumps(fingerprint, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Segment:
    label: str
    xyz_mm: Point
    samples: tuple[JointPose, ...]
    accepted: bool = False


@dataclass(frozen=True)
class TeachingTable:
    signature: str
    initial: JointPose
    segments: tuple[Segment, ...]
    speed: int
    acceleration: int

    @classmethod
    def template(cls, plan: MotionPlan, profile: MotionProfile) -> TeachingTable:
        """Produce una bozza con campioni sintetici, tutti da sostituire o esaminare."""
        initial = (0.0, 0.0, 1.57, 0.0, 0.0, 2.0)
        previous = initial
        hand = initial[-1]
        segments: list[Segment] = []
        for step in plan.steps:
            if step.kind == "pick":
                hand = 2.10
            elif step.kind == "place":
                hand = 2.0
            dx, dy, dz = (v - ref for v, ref in zip(step.target, plan.start_xyz))
            target = (dx / 1000, dy / 1000, 1.57 + dz / 1000, 0.0, 0.0, hand)
            count = max(1, math.ceil(max(abs(a-b) for a, b in zip(previous, target)) / 0.1))
            samples = tuple(tuple(a + (b-a) * j / count for a, b in zip(previous, target))
                            for j in range(1, count)) + (target,)
            segments.append(Segment(step.label, step.target, samples))
            previous = target
        return cls(_signature(plan, profile), initial, tuple(segments), 40, 4)

    def save_new(self, path: Path) -> None:
        with path.open("x", encoding="utf-8") as out:
            json.dump({"version": 1, **asdict(self)}, out, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: Path) -> TeachingTable:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or raw.get("version") != 1:
                raise ValueError("Versione della tabella sconosciuta.")
            segments = tuple(Segment(item["label"], point(item["xyz_mm"]), tuple(map(tuple, item["samples"])),
                                     item["accepted"]) for item in raw["segments"])
            return cls(raw["signature"], tuple(raw["initial"]), segments,
                       raw["speed"], raw["acceleration"])
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError("Tabella di insegnamento non valida.") from exc

    def validate(self, plan: MotionPlan, profile: MotionProfile, limits: JointLimits) -> None:
        if self.signature != _signature(plan, profile) or len(self.segments) != len(plan.steps):
            raise ValueError("La tabella appartiene a un altro piano o profilo.")
        for value, limit in [(self.speed, limits.max_speed), (self.acceleration, limits.max_acceleration)]:
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError("Velocità o accelerazione fuori dal profilo.")
        limits.check_joints(self.initial)
        previous = self.initial
        previous_xyz = plan.start_xyz
        for segment, step in zip(self.segments, plan.steps):
            if (segment.label != step.label or segment.xyz_mm != step.target
                    or segment.accepted is not True or not segment.samples):
                raise ValueError(f"Segmento senza calibrazione accettata. {step.label}")
            initial = previous
            for sample in segment.samples:
                limits.check_joints(sample)
                if any(abs(a-b) > limits.max_increment for a, b in zip(previous, sample)):
                    raise ValueError(f"Campioni articolari troppo distanti. {step.label}")
                if step.kind == "move" and sample[-1] != previous[-1]:
                    raise ValueError("Il trasferimento modificherebbe l'apertura della pinza.")
                if step.kind != "move":
                    if sample[:5] != previous[:5]:
                        raise ValueError("La presa o il deposito modificherebbe la posa del braccio.")
                    if ((step.kind == "pick" and sample[-1] < previous[-1]) or
                            (step.kind == "place" and sample[-1] > previous[-1])):
                        raise ValueError("La direzione della pinza è incompatibile con la fase.")
                previous = sample
            if step.kind != "move" and abs(previous[-1] - initial[-1]) <= limits.tolerance_rad:
                raise ValueError("Escursione della pinza insufficiente per verificare la fase.")
            if step.kind == "move" and previous_xyz != step.target and previous[:5] == initial[:5]:
                raise ValueError("Trasferimento cartesiano privo di spostamento articolare.")
            previous_xyz = step.target


class BenchRun:
    """Unica destinazione: banco virtuale. advance esegue esattamente un campione."""

    def __init__(self, scene: Simulator, plan: MotionPlan, table: TeachingTable, *,
                 observe: Callable[[], Observation] | None = None,
                 limits: JointLimits | None = None) -> None:
        limits = limits or JointLimits.virtual()
        table.validate(plan, scene.profile, limits)
        self._scene = scene
        self._observe = observe or (lambda: (scene.inventory, scene.held))
        self._plan = plan
        self._table = table
        self._expected = dict(plan.start_inventory)
        self._held: chess.Piece | None = None
        self.segment = 0
        self.sample = 0
        wire = SimulatedTransport()
        wire.joints = table.initial
        self._arm = JointArm(wire, limits)
        self._verify_scene()
        scene.start(plan)

    @property
    def finished(self) -> bool:
        return self.segment == len(self._plan.steps)

    @property
    def stopped(self) -> bool:
        return self._arm.stopped

    @property
    def joints(self) -> JointPose:
        return self._arm.feedback().joints_rad

    @property
    def phase(self) -> str:
        return "Completato" if self.finished else self._plan.steps[self.segment].label

    def _verify_scene(self) -> None:
        if self._observe() != (self._expected, self._held):
            raise ArmFault("La scena osservata o la pinza differisce dal piano insegnato.")

    def stop(self) -> None:
        self._arm.stop()
        self._scene.stop()

    def _finish_segment(self, step: Step) -> None:
        # Il banco cartesiano evolve indipendentemente dal modello di osservazione.
        # Il tick normale ha un limite di una fase; il tempo basta per tutta la tratta.
        profile = self._scene.profile
        length = math.dist(self._scene.position, step.target)
        duration = max(1.5 * length / profile.speed_mm_s,
                       math.sqrt(6 * length / profile.acceleration_mm_s2))
        self._scene.tick(duration + 1.0)
        if self._scene.position != step.target:
            raise ArmFault("Il banco virtuale non ha raggiunto il punto cartesiano.")
        if step.kind == "pick":
            if self._held is not None or self._expected.get(step.site) != step.piece:
                raise ArmFault("Prelievo incompatibile con il piano.")
            self._held = self._expected.pop(step.site)
        elif step.kind == "place":
            if self._held is None or self._held != step.piece or step.site in self._expected:
                raise ArmFault("Deposito incompatibile con il piano.")
            self._expected[step.site] = self._held
            self._held = None
        self._verify_scene()
        if self.segment + 1 == len(self._plan.steps):
            if self._expected != dict(self._plan.final_inventory) or self._held:
                raise ArmFault("Verifica finale della sequenza fallita.")
        self.segment += 1
        self.sample = 0

    def advance(self, *, confirmed: bool = False) -> None:
        if confirmed is not True:
            raise PermissionError("Confermare il singolo campione del banco virtuale.")
        if self.stopped or self.finished:
            raise ArmFault("Sequenza bloccata o già completata.")
        try:
            self._verify_scene()
            segment = self._table.segments[self.segment]
            if self.sample:
                previous = segment.samples[self.sample-1]
            elif self.segment:
                previous = self._table.segments[self.segment-1].samples[-1]
            else:
                previous = self._table.initial
            if any(abs(a-b) > self._arm.limits.tolerance_rad for a, b in zip(self.joints, previous)):
                raise ArmFault("La posa articolare iniziale differisce da quella insegnata.")
            self._arm.move_joints(segment.samples[self.sample], speed=self._table.speed,
                                  acceleration=self._table.acceleration, authorized=True)
            self.sample += 1
            if self.sample == len(segment.samples):
                self._finish_segment(self._plan.steps[self.segment])
            else:
                self._verify_scene()
        except Exception:
            self.stop()
            raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica un piano insegnato sul solo banco virtuale.")
    parser.add_argument("move", help="mossa legale in formato UCI")
    parser.add_argument("--fen", default=chess.STARTING_FEN, help="posizione iniziale")
    parser.add_argument("--profile", type=Path, help="profilo geometrico JSON")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--template", type=Path, help="crea una bozza di calibrazione")
    action.add_argument("--table", type=Path, help="riproduce la tabella un campione alla volta")
    action.add_argument("--demo", action="store_true", help="esegue un esempio sintetico completo")
    args = parser.parse_args()
    try:
        board = chess.Board(args.fen)
        profile = MotionProfile.load(args.profile) if args.profile else MotionProfile()
        scene = Simulator(board, profile)
        plan = scene.plan(board, board.parse_uci(args.move))
        table = TeachingTable.template(plan, profile)
        if args.template:
            table.save_new(args.template)
            print(f"Creata bozza sintetica con {len(table.segments)} segmenti.")
            return 0
        if args.demo:
            table = replace(table, segments=tuple(replace(s, accepted=True) for s in table.segments))
        else:
            table = TeachingTable.load(args.table)
        bench = BenchRun(scene, plan, table)
        while not bench.finished:
            label = f"{bench.phase} · campione {bench.sample + 1}"
            if args.demo:
                print(label)
            elif input(f"{label}. Conferma con s, altro per arrestare: ").strip().lower() != "s":
                bench.stop()
                print("Banco virtuale arrestato.")
                return 1
            bench.advance(confirmed=True)
        print("Sequenza completata in simulazione.")
        return 0
    except (ValueError, OSError, ArmFault, EOFError) as exc:
        parser.exit(2, f"Verifica interrotta. {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
