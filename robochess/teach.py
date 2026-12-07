"""Reusable teaching profiles and checked playback on an independent virtual bench."""
from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from math import degrees, dist, isfinite, radians
from pathlib import Path
import re

import chess

from .articulated import ArticulatedRun, JointRun, obstacle_check
from .game import write_json
from .geometry import MotionError, MotionProfile, Point, number, point
from .kinematics import ArmModel, ArmPose, JointPose
from .motion import MotionPlan, Step
from .protocol import ArmFault
from .robotics.hybrid import configuration_id


TITLE = "Apprendimento manuale del robot — Teach & Playback"
STAGES = {"approach": "Avvicinamento", "grasp": "Presa", "lift": "Sollevamento",
          "release": "Rilascio", "reference": "Riferimento"}
PIECES = {"": "Generico", "p": "Pedone", "n": "Cavallo", "b": "Alfiere",
          "r": "Torre", "q": "Donna", "k": "Re"}
REFERENCES = {"home": "Home", "parking": "Parcheggio"}
JOINTS = ("Base", "Spalla", "Gomito", "Polso", "Rotazione pinza", "Apertura pinza")
MAX_PROFILE_BYTES = 4_000_000
MAX_QUEUE = 96


def deposit_label(site, first):
    index = int(site[1:])
    return f"{site} · {'Bianchi' if index < first else 'Neri'} {1 + (index if index < first else index-first)}"


def describe_pose(pose):
    xyz = " / ".join(f"{value:.2f}" for value in pose["xyz_mm"])
    joints = " / ".join(f"{degrees(angle):.1f}°" for angle in pose["joints_rad"])
    tool = " / ".join(f"{value:.2f}" for value in pose["tool_axis"])
    jaw = " / ".join(f"{value:.2f}" for value in pose["jaw_axis"])
    return (f"TCP X/Y/Z · {xyz} mm\nArticolazioni J1–J6 · {joints}\n"
            f"Asse utensile · {tool}\nAsse ganasce · {jaw}\nApertura · {pose['opening_mm']:.2f} mm")


def fingerprint(profile: MotionProfile) -> str:
    scene = asdict(profile)
    for key in ("speed_mm_s", "acceleration_mm_s2"):
        scene.pop(key)
    if scene["hybrid_frame"] is not None:
        scene["hybrid_frame"].pop("camera")  # Optical viewpoint, not the metal boom.
    return sha256(json.dumps(scene, sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class PoseKey:
    site: str
    stage: str
    piece: str = ""

    def validate(self, profile: MotionProfile) -> None:
        if self.site in REFERENCES:
            if self.stage != "reference" or self.piece:
                raise MotionError("Home e Parcheggio richiedono una posa di riferimento generica.")
        elif self.site not in (*chess.SQUARE_NAMES, *profile.deposit_sites):
            raise MotionError("Postazione non disponibile nella configurazione attiva.")
        elif self.stage not in STAGES or self.stage == "reference" or self.piece not in PIECES:
            raise MotionError("Fase o tipo di pezzo non valido.")

    @property
    def label(self) -> str:
        return f"{REFERENCES.get(self.site, self.site)} · {STAGES[self.stage]} · {PIECES[self.piece]}"


@dataclass(frozen=True)
class TaughtPose:
    key: PoseKey
    joints_rad: JointPose
    xyz_mm: Point
    tool_axis: Point
    jaw_axis: Point
    opening_mm: float
    configuration: str
    source: str = "virtual"
    capture_method: str = "simulator"

    @classmethod
    def capture(cls, key: PoseKey, pose: ArmPose, profile: MotionProfile,
                *, method: str = "simulator") -> TaughtPose:
        arm = profile.arm
        axis = tuple((tip - wrist) / arm.tcp for tip, wrist in zip(pose.tcp, pose.origins[-2]))
        ends = pose.jaws[0][1], pose.jaws[1][1]
        gap = dist(*ends)
        jaw = tuple((right - left) / gap for left, right in zip(*ends))
        return cls(key, pose.joints, pose.tcp, axis, jaw, gap, profile.configuration, capture_method=method)


def checked_pose(model, profile, joints, clear):
    if not isinstance(joints, (tuple, list)) or len(joints) != 6 or not all(map(number, joints)):
        raise MotionError("Servono sei angoli articolari finiti.")
    pose = model.forward(tuple(joints))
    profile.check_bounds(pose.tcp)
    if not clear(pose) or pose.tcp[2] < profile.surface_z(pose.tcp) - 1e-8:
        raise MotionError("Posa fuori ingombro o in collisione.", target=pose.tcp)
    return pose


@dataclass
class TeachingProfile:
    configuration: str
    scene_signature: str
    poses: dict[PoseKey, TaughtPose] = field(default_factory=dict)

    def mapping(self):
        return {"version": 1, "configuration": self.configuration, "scene_signature": self.scene_signature,
                "source": "virtual", "poses": [asdict(self.poses[key]) for key in
                                              sorted(self.poses, key=lambda k: (k.site, k.stage, k.piece))]}

    @classmethod
    def parse(cls, raw: str, profile: MotionProfile) -> TeachingProfile:
        if len(raw.encode("utf-8")) > MAX_PROFILE_BYTES:
            raise MotionError("Profilo Teach troppo grande.")
        try:
            data = json.loads(raw)
            if type(data["version"]) is not int or data["version"] != 1 or data["source"] != "virtual":
                raise MotionError("Formato o origine del profilo Teach non supportati.")
            if configuration_id(data["configuration"]) != profile.configuration:
                raise MotionError("Il profilo Teach appartiene a un’altra configurazione robotica.")
            signature = fingerprint(profile)
            if data["scene_signature"] != signature:
                raise MotionError("La geometria è cambiata. Seleziona un profilo Teach coerente con il banco attivo.")
            model = ArmModel.from_profile(profile)
            clear = obstacle_check(profile, {})
            result = cls(profile.configuration, signature)
            items = data["poses"]
            if not isinstance(items, list):
                raise TypeError
            for item in items:
                key = PoseKey(**item["key"])
                key.validate(profile)
                if key in result.poses:
                    raise MotionError("Il profilo contiene una posa duplicata.")
                if item["source"] != "virtual" or configuration_id(item["configuration"]) != profile.configuration:
                    raise MotionError("Origine o configurazione della posa incoerente.")
                pose = checked_pose(model, profile, item["joints_rad"], clear)
                method = item.get("capture_method", "simulator")
                if method not in ("simulator", "roarm-emulator"):
                    raise MotionError("Metodo di acquisizione della posa non supportato.")
                recorded = TaughtPose.capture(key, pose, profile, method=method)
                if (dist(point(item["xyz_mm"]), recorded.xyz_mm) > .001
                        or dist(point(item["tool_axis"]), recorded.tool_axis) > 1e-5
                        or dist(point(item["jaw_axis"]), recorded.jaw_axis) > 1e-5
                        or not number(item["opening_mm"]) or abs(item["opening_mm"] - recorded.opening_mm) > .001):
                    raise MotionError("Coordinate, orientamento o apertura incoerenti con gli angoli registrati.")
                result.poses[key] = recorded
        except MotionError:
            raise
        except (KeyError, TypeError, RecursionError, ValueError, OverflowError) as error:
            raise MotionError("Profilo Teach JSON non valido.") from error
        return result


@dataclass
class VirtualTeachingScene:
    profile: MotionProfile
    inventory: dict[str, chess.Piece] = field(default_factory=dict)
    held: None = None
    trajectory: deque = field(default_factory=lambda: deque(maxlen=1500))


class VirtualTeachingRobot:
    """Simulation adapter. Implements checked motion and the 3D viewport's scene interface."""

    def __init__(self, profile: MotionProfile):
        self.sim = VirtualTeachingScene(profile)
        self.model = ArmModel.from_profile(profile)
        self.clear = obstacle_check(profile, self.sim.inventory)
        self.arm_pose = self.model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                                           is_clear=self.clear)
        self.planned: tuple[Point, ...] = ()
        self.original_waypoints: tuple[Point, ...] = ()
        self.collision_point: Point | None = None
        self.fault = ""
        self._motions = deque()
        self._cartesian_elapsed = 0.

    @property
    def busy(self):
        return bool(self._motions)

    def joint_routes(self, targets):
        routes = []
        cursor = self.arm_pose
        for target in targets:
            route = JointRun(self.sim.profile, cursor, target, self.sim.inventory)
            routes.append(route)
            cursor = route.pose(1.)
        return routes

    def approach_targets(self, target):
        start = self.arm_pose.tcp
        floor = self.sim.profile.safe_z
        targets = []
        if dist(start[:2], target[:2]) > 1e-8:
            if start[2] < floor - 1e-8:
                targets.append((*start[:2], floor))
            if target[2] < floor:
                targets.append((*target[:2], floor))
        return (*targets, target)

    def plan_cartesian(self, *targets):
        scene = self.sim
        pieces = tuple(sorted(scene.inventory.items()))
        start = self.arm_pose.tcp
        floor = scene.profile.safe_z
        if abs(start[2] - floor) <= 1e-8:
            start = (*start[:2], floor)  # Keep a nominal cruise pose despite FK roundoff.
        steps = tuple(Step("move", target, "Movimento didattico XYZ") for target in targets)
        plan = MotionPlan(steps, start, pieces, pieces, configuration=scene.profile.configuration)
        return ArticulatedRun(scene.profile, plan, self.arm_pose)

    def cartesian(self, *targets):
        run = self.plan_cartesian(*targets)
        steps = run.plan.steps
        self._cartesian_elapsed = 0.
        self.planned = tuple(run.model.forward(q).tcp for step in steps for q in run.samples[id(step)])
        self._motions.extend((run, step) for step in steps)

    def set_static_pose(self, target):
        if self.busy:
            raise MotionError("Arresta il movimento virtuale prima di impostare la posa.")
        profile = self.sim.profile
        profile.check_bounds(target)
        pose = self.model.inverse(target, previous=self.arm_pose, grip=self.arm_pose.joints[5],
                                  is_clear=self.clear)
        self.arm_pose = checked_pose(self.model, profile, pose.joints, self.clear)
        self.stop()
        self.sim.trajectory.clear()

    @staticmethod
    def route_points(routes):
        return tuple(route.pose(i/12).tcp for route in routes for i in range(13))

    def start_routes(self, routes):
        self.planned = self.route_points(routes)
        self._motions.extend(routes)

    def stop(self):
        self._motions.clear()
        self.planned = ()

    def tick(self, dt):
        if not self.busy:
            return
        motion = self._motions[0]
        if isinstance(motion, JointRun):
            self.arm_pose, done = motion.tick(dt)
        else:
            move, step = motion
            initial = move.origins[id(step)]
            self._cartesian_elapsed += dt
            length = dist(initial, step.target)
            profile = self.sim.profile
            duration = max(.24, 1.5*length/profile.speed_mm_s, (6*length/profile.acceleration_mm_s2)**.5)
            fraction = min(1., self._cartesian_elapsed/duration)
            fraction_smooth = fraction*fraction*(3.-2.*fraction)
            xyz = tuple(a+(b-a)*fraction_smooth for a,b in zip(initial,step.target))
            self.arm_pose = move.at(step, xyz)
            done = fraction == 1.
        self.sim.trajectory.append(self.arm_pose.tcp)
        if done:
            self._motions.popleft()
            self._cartesian_elapsed = 0.


class TeachController:
    """UI-independent state and actions shared by Qt and HTTP on the GUI thread."""

    def __init__(self, directory: Path, *, emulated_feedback=None):
        self.directory = directory
        self.emulated_feedback = emulated_feedback
        self.robot: VirtualTeachingRobot | None = None
        self._active_profile: MotionProfile | None = None
        self._drafts: dict[str, TeachingProfile] = {}
        self.signature = ""
        self.queue: list[PoseKey] = []
        self.key = PoseKey("a1", "approach")
        self.mm = 5.
        self.deg = 5.

    def bind(self, profile: MotionProfile):
        if self._active_profile is profile:
            return self.robot
        signature = fingerprint(profile)
        if signature != self.signature:
            self.robot = VirtualTeachingRobot(profile)
            self.signature = signature
            self.queue.clear()
            self._drafts.setdefault(signature, TeachingProfile(profile.configuration, signature))
            self.key = PoseKey("a1", "approach")
        else:
            self.robot.sim.profile = profile
        self._active_profile = profile
        return self.robot

    @property
    def draft(self):
        return self._drafts[self.signature]

    @property
    def profile(self):
        return self.robot.sim.profile

    def snapshot(self):
        p = self.profile
        pose = TaughtPose.capture(self.key, self.robot.arm_pose, p)
        return {"configuration": p.configuration, "site": self.key.site, "stage": self.key.stage,
                "piece": self.key.piece, "mm": self.mm, "deg": self.deg, "first": p.first_tray_capacity,
                "deposits": p.deposit_sites, "pose": asdict(pose), "busy": self.robot.busy,
                "signature": self.signature, "planned": self.robot.planned,
                "queue": tuple(key.label for key in self.queue),
                "keys": tuple(self.draft.poses),
                "capture_method": (self.draft.poses[self.key].capture_method
                                   if self.key in self.draft.poses else None)}

    def _select(self, site, stage, piece):
        key = PoseKey(site, stage, piece) if site not in REFERENCES else PoseKey(site, "reference")
        if key.stage == "reference" and site not in REFERENCES:
            key = PoseKey(site, "approach", piece)
        key.validate(self.profile)
        self.key = key

    def _step_value(self, text, maximum):
        try:
            value = float(str(text).replace(",", "."))
        except ValueError as error:
            raise MotionError("Inserisci un incremento numerico.") from error
        if not isfinite(value) or not .1 <= value <= maximum:
            raise MotionError(f"Incremento ammesso da 0,1 a {maximum:g}.")
        return value

    def _path(self):
        return self.directory / f"{self.profile.configuration.lower()}.json"

    def export(self):
        return json.dumps(self.draft.mapping(), ensure_ascii=False, indent=2, allow_nan=False)

    def import_profile(self, payload):
        profile = TeachingProfile.parse(payload, self.profile)
        self._drafts[self.signature] = profile
        self.queue.clear()
        self.robot.planned = ()

    def read_emulated_pose(self):
        robot = self.robot
        if robot.busy:
            raise MotionError("Attendi il completamento del movimento prima di acquisire la posa.")
        if self.emulated_feedback is None:
            raise MotionError("Feedback emulato non disponibile.")
        try:
            feedback = self.emulated_feedback()
        except (ArmFault, OSError) as error:
            raise MotionError(str(error)) from error
        pose = checked_pose(robot.model, self.profile, feedback.joints_rad, robot.clear)
        if dist(pose.tcp, feedback.xyz_mm) > .001:
            raise MotionError("Il feedback emulato è incoerente con la posa del banco attivo.")
        return pose

    def dispatch(self, action, fields, *, routed_jog=False):
        robot = self.robot
        if action == "stop":
            robot.stop()
            return "Simulazione didattica arrestata."
        if robot.busy:
            raise MotionError("Attendi il completamento del movimento o premi Arresta.")
        if "site" in fields:
            self._select(fields["site"], fields.get("stage", self.key.stage), fields.get("piece", self.key.piece))
        if "mm" in fields or "deg" in fields:
            mm = self._step_value(fields.get("mm", self.mm), 50)
            deg = self._step_value(fields.get("deg", self.deg), 30)
            self.mm, self.deg = mm, deg
        if action == "select":
            return self.key.label
        if re.fullmatch(r"(?:xyz:[xyz]|joint:[0-5]):[+-]", action):
            kind, axis, direction = action.split(":")
            sign = {"-": -1, "+": 1}[direction]
            if kind == "xyz":
                target = list(robot.arm_pose.tcp)
                target["xyz".index(axis)] += sign*self.mm
                destination = tuple(target)
                robot.cartesian(*(robot.approach_targets(destination) if routed_jog else (destination,)))
            else:
                target = list(robot.arm_pose.joints)
                target[int(axis)] += sign*radians(self.deg)
                robot.start_routes(robot.joint_routes([tuple(target)]))
            return "Movimento virtuale in corso."
        if action in ("open", "close"):
            opened, closed = self.profile.arm.limits[5]
            target = (*robot.arm_pose.joints[:5], closed if action == "close" else opened)
            robot.start_routes(robot.joint_routes([target]))
            return "Movimento virtuale della pinza in corso."
        if action in ("reference", "contact"):
            site = self.key.site
            safe_z = self.profile.safe_z
            if site == "home":
                target = self.profile.home_xyz
            elif site == "parking":
                target = (*(self.profile.parking_xy or self.profile.home_xyz[:2]), safe_z)
            else:
                xyz = self.profile.site_xyz(site)
                if action == "contact":
                    if not self.key.piece:
                        raise MotionError("Seleziona un tipo di pezzo per raggiungere la quota di presa.")
                    target = self.profile.grip_target(site, chess.Piece.from_symbol(self.key.piece).piece_type)
                else:
                    target = (*xyz[:2], safe_z)
            robot.cartesian(*robot.approach_targets(target))
            return "Avvicinamento virtuale avviato."
        poses, key = self.draft.poses, self.key
        if action in ("record", "update", "record-feedback", "update-feedback"):
            if action in ("record", "record-feedback") and key in poses:
                raise MotionError("Posa già registrata. Usa Aggiorna per sostituirla.")
            if action in ("update", "update-feedback") and key not in poses:
                raise MotionError("Registra prima una posa per questo riferimento.")
            emulated = action.endswith("-feedback")
            pose = (self.read_emulated_pose() if emulated else
                    checked_pose(robot.model, self.profile, robot.arm_pose.joints, robot.clear))
            method = "roarm-emulator" if emulated else "simulator"
            poses[key] = TaughtPose.capture(key, pose, self.profile, method=method)
            robot.planned = ()
            return ("Posa virtuale registrata dal feedback emulato."
                    if emulated else "Posa virtuale registrata nel profilo.")
        if action == "delete":
            if key not in poses:
                raise MotionError("Posa selezionata mancante.")
            del poses[key]
            self.queue = [entry for entry in self.queue if entry != key]
            robot.planned = ()
            return "Posa eliminata."
        if action == "queue":
            if key not in poses or len(self.queue) >= MAX_QUEUE:
                raise MotionError(f"Seleziona una posa registrata. La sequenza può contenere fino a {MAX_QUEUE} pose.")
            self.queue.append(key)
            robot.planned = ()
            return "Posa aggiunta alla sequenza."
        if action == "clear":
            self.queue.clear()
            robot.planned = ()
            return "Sequenza svuotata."
        if action in ("preview", "play", "recall"):
            keys = self.queue if self.queue and action != "recall" else [key]
            if any(item not in poses for item in keys):
                raise MotionError("La posa selezionata non è registrata.")
            routes = robot.joint_routes([poses[item].joints_rad for item in keys])
            count = f"{len(keys)} {'posa' if len(keys) == 1 else 'pose'}"
            if action == "preview":
                robot.planned = robot.route_points(routes)
                return f"Anteprima verificata · {count}."
            robot.start_routes(routes)
            return f"Riproduzione virtuale avviata · {count}."
        if action == "save":
            path = self._path()
            path.parent.mkdir(parents=True, exist_ok=True)
            write_json(path, self.draft.mapping())
            return "Profilo locale salvato."
        if action == "load":
            path = self._path()
            if not path.is_file():
                raise MotionError("Nessun profilo locale per la configurazione attiva.")
            with path.open(encoding="utf-8") as file:
                self.import_profile(file.read(MAX_PROFILE_BYTES + 1))
            return "Profilo locale caricato."
        if action == "import":
            self.import_profile(fields["payload"])
            return "Profilo importato nella configurazione attiva."
        raise MotionError("Operazione Teach sconosciuta.")
