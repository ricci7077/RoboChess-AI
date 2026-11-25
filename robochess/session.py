"""Coordinamento di una partita simulata con osservazione separata dal motore."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import chess
import numpy as np

from .articulated import ArticulatedRun, JointRun, TrajectoryError, obstacle_check
from .game import Game, GameError
from .kinematics import ArmModel, JointPose
from .geometry import MotionError, Point, number
from .motion import MotionPlan, MotionProfile, Simulator
from .vision import SyntheticCamera, colors, infer_move, observe, render_scene


class SessionError(ValueError):
    """Operazione incompatibile con la fase corrente."""


class Session:
    def __init__(self, game: Game | None = None, profile: MotionProfile | None = None,
                 human_color: chess.Color | None = chess.WHITE):
        self.game = game or Game()
        self.sim = Simulator(self.game.board, profile or MotionProfile())
        self.arm_model = ArmModel.from_profile(self.sim.profile)
        self.arm_pose = self.arm_model.inverse(self.sim.position, grip=self.sim.profile.arm.limits[5][0],
                                               is_clear=obstacle_check(self.sim.profile, self.sim.inventory))
        self.articulated: ArticulatedRun | None = None
        self.joint_run: JointRun | None = None
        self.home_after_open = False
        self.human_color = human_color
        self.paused = False
        self.planned: tuple[Point, ...] = ()
        self.collision_point: Point | None = None
        self.camera = SyntheticCamera(lambda: self.sim.scene)
        self.read_frame: Callable[[], np.ndarray] = self.camera.read
        self.pending: chess.Move | None = None
        self.fault = ""
        self.verify(self.game.board.piece_map())

    @property
    def active(self) -> bool:
        return self.sim.active or self.joint_run is not None

    def idle(self) -> None:
        if self.fault:
            raise SessionError("Ripristina il simulatore prima di continuare.")
        if self.active or self.pending is not None:
            raise SessionError("Il braccio sta completando un movimento.")

    def verify(self, expected: Mapping[int, chess.Piece]) -> None:
        if observe(self.read_frame()) != colors(expected):
            raise SessionError("La posizione osservata differisce da quella prevista.")

    def human_observation(self, observation: dict[int, bool], promotion: int | None = None) -> chess.Move:
        self.idle()
        board = self.game.board
        if self.game.finished or board.turn != self.human_color:
            raise SessionError("Attendi il turno del giocatore.")
        try:
            self.verify(board.piece_map())
        except Exception as exc:
            self.stop(str(exc))
            raise
        move = infer_move(board, observation, promotion=promotion)
        try:
            self.sim.sync_human(board, move)
            expected = board.copy(stack=False)
            expected.push(move)
            self.verify(expected.piece_map())
            self.game.commit(move)
        except Exception as exc:
            self.stop(str(exc))
            raise
        return move

    def human_move(self, move: chess.Move) -> chess.Move:
        # Il clic simula lo spostamento fatto dal giocatore davanti alla webcam.
        self.idle()
        board = self.game.board.copy(stack=False)
        if move not in board.legal_moves:
            raise GameError("Mossa non consentita.")
        board.push(move)
        image = render_scene(board.piece_map())
        return self.human_observation(observe(image), move.promotion)

    def start_robot(self, move: chess.Move) -> None:
        self._robot_ready(move)
        try:
            plan = self.prepare_robot(move)
            self.accept_robot(move, plan, ArticulatedRun(self.sim.profile, plan, self.arm_pose))
        except Exception as exc:
            if isinstance(exc, MotionError):
                self.collision_point = exc.target
            self.stop(str(exc))
            raise

    def _robot_ready(self, move: chess.Move) -> None:
        self.idle()
        board = self.game.board
        if board.turn == self.human_color or self.game.finished or move not in board.legal_moves:
            raise SessionError("Risposta del robot incompatibile con la partita.")

    def prepare_robot(self, move: chess.Move) -> MotionPlan:
        self._robot_ready(move)
        board = self.game.board
        self.verify(board.piece_map())
        if self.arm_pose.joints[5] != self.sim.profile.arm.limits[5][0]:
            raise SessionError("Apri la pinza prima di avviare una mossa.")
        return self.sim.plan(board, move)

    def accept_robot(self, move: chess.Move, plan: MotionPlan, articulated: ArticulatedRun) -> None:
        self._robot_ready(move)
        if articulated.plan is not plan:
            raise SessionError("La sequenza articolare non corrisponde al piano cartesiano.")
        self.sim.start(plan)
        self.planned = plan.waypoints
        self.articulated = articulated
        self.pending = move

    def _start(self, plan: MotionPlan) -> None:
        articulated = ArticulatedRun(self.sim.profile, plan, self.arm_pose)
        self.sim.start(plan)
        self.planned = plan.waypoints
        self.collision_point = None
        self.articulated = articulated

    def tick(self, seconds: float, *, force: bool = False) -> None:
        if self.fault or not self.active or (self.paused and not force):
            return
        try:
            if not number(seconds) or seconds <= 0:
                raise SessionError("Intervallo di simulazione non valido.")
            if self.joint_run is not None:
                self.arm_pose, done = self.joint_run.tick(seconds)
                self.sim.record_manual_pose(self.arm_pose.tcp)
                if done:
                    self.joint_run = None
                    self.verify(self.game.board.piece_map())
                    if self.home_after_open:
                        self.home_after_open = False
                        self.home()
                return
            step = self.sim.next_step
            expected_scene = self.sim.scene
            verify_grip = step is not None and step.kind in ("pick", "place")
            if verify_grip:
                if self.sim.grip_progress == 0.:
                    self.verify(expected_scene)
                if step.site in chess.SQUARE_NAMES:
                    square = chess.parse_square(step.site)
                    if step.kind == "pick":
                        if expected_scene.pop(square, None) != step.piece:
                            raise SessionError("Pezzo assente dal punto di presa previsto.")
                    else:
                        if square in expected_scene or step.piece is None:
                            raise SessionError("L'area di deposito è occupata.")
                        expected_scene[square] = step.piece
            self.sim.tick(seconds)
            completed = self.sim.next_step is not step
            if self.articulated is not None and step is not None:
                self.arm_pose = self.articulated.at(step, self.sim.position,
                                                   1. if completed else self.sim.grip_progress)
            if not self.sim.active:
                self.articulated = None
            if verify_grip and completed:
                self.verify(expected_scene)
            if not self.sim.active and self.pending is not None:
                expected = self.game.board.copy(stack=False)
                expected.push(self.pending)
                if expected.piece_map() != self.sim.scene:
                    raise SessionError("Un pezzo simulato manca o ha raggiunto una casella errata.")
                self.verify(expected.piece_map())
                self.game.commit(self.pending)
                self.pending = None
            elif not self.sim.active:
                self.verify(self.game.board.piece_map())
        except Exception as exc:
            self.stop(str(exc))
            raise

    def manual(self, x: float, y: float, z: float) -> None:
        self.idle()
        try:
            self.verify(self.game.board.piece_map())
        except Exception as exc:
            self.stop(str(exc))
            raise
        try:
            self._start(self.sim.plan_manual(x, y, z))
        except MotionError as exc:
            self.collision_point = exc.target
            raise

    def manual_joints(self, target: JointPose) -> None:
        self.idle()
        try:
            self.verify(self.game.board.piece_map())
            self.joint_run = JointRun(self.sim.profile, self.arm_pose, target, self.sim.inventory)
        except ValueError as exc:
            if isinstance(exc, TrajectoryError):
                self.collision_point = exc.target
            self.stop(str(exc))
            raise
        self.planned = ()

    def home(self) -> None:
        self.idle()
        opened = self.sim.profile.arm.limits[5][0]
        if abs(self.arm_pose.joints[5] - opened) > 1e-8:
            self.manual_joints((*self.arm_pose.joints[:5],opened))
            self.home_after_open = True
        else:
            self.manual(*self.sim.profile.a1[:2], self.sim.profile.safe_z)

    def step(self) -> None:
        self.paused = True
        self.tick(180., force=True)

    def stop(self, reason: str = "Arresto richiesto dall’operatore.") -> None:
        self.sim.stop()
        self.articulated = None
        self.joint_run = None
        self.home_after_open = False
        self.fault = reason

    def recover(self) -> None:
        recovered = Simulator(self.game.board, self.sim.profile)
        pose = self.arm_model.inverse(recovered.position, grip=recovered.profile.arm.limits[5][0],
                                     is_clear=obstacle_check(recovered.profile, recovered.inventory))
        previous = self.sim
        self.sim = recovered
        try:
            self.verify(self.game.board.piece_map())
        except Exception:
            self.sim = previous
            raise
        self.arm_pose = pose
        self.pending = None
        self.fault = ""
        self.collision_point = None
        self.planned = ()
        self.paused = False

    def save(self, path: Path) -> None:
        self.idle()
        self.game.save(path)
