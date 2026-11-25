"""Coordinamento di una partita simulata con osservazione separata dal motore."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import chess
import numpy as np

from .articulated import ArticulatedRun, obstacle_check
from .game import Game, GameError
from .kinematics import ArmModel
from .motion import MotionPlan, MotionProfile, Simulator
from .vision import SyntheticCamera, colors, infer_move, observe, render_scene


class SessionError(ValueError):
    """Operazione incompatibile con la fase corrente."""


class Session:
    def __init__(self, game: Game | None = None, profile: MotionProfile | None = None):
        self.game = game or Game()
        self.sim = Simulator(self.game.board, profile or MotionProfile())
        self.arm_model = ArmModel(self.sim.profile.arm_origin)
        self.arm_pose = self.arm_model.inverse(self.sim.position,
                                               is_clear=obstacle_check(self.sim.profile, self.sim.inventory))
        self.articulated: ArticulatedRun | None = None
        self.camera = SyntheticCamera(lambda: self.sim.scene)
        self.read_frame: Callable[[], np.ndarray] = self.camera.read
        self.pending: chess.Move | None = None
        self.fault = ""
        self.verify(self.game.board.piece_map())

    def idle(self) -> None:
        if self.fault:
            raise SessionError("Ripristina il simulatore prima di continuare.")
        if self.sim.active or self.pending is not None:
            raise SessionError("Il braccio sta completando un movimento.")

    def verify(self, expected: Mapping[int, chess.Piece]) -> None:
        if observe(self.read_frame()) != colors(expected):
            raise SessionError("La posizione osservata differisce da quella prevista.")

    def human_observation(self, observation: dict[int, bool], promotion: int | None = None) -> chess.Move:
        self.idle()
        board = self.game.board
        if self.game.finished or board.turn != chess.WHITE:
            raise SessionError("Attendi il turno del Bianco.")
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
        self.idle()
        board = self.game.board
        if board.turn != chess.BLACK or self.game.finished or move not in board.legal_moves:
            raise SessionError("Risposta del robot incompatibile con la partita.")
        try:
            self.verify(board.piece_map())
            self._start(self.sim.plan(board, move))
            self.pending = move
        except Exception as exc:
            self.stop(str(exc))
            raise

    def _start(self, plan: MotionPlan) -> None:
        articulated = ArticulatedRun(self.sim.profile, plan, self.arm_pose)
        self.sim.start(plan)
        self.articulated = articulated

    def tick(self, seconds: float) -> None:
        if self.fault or not self.sim.active:
            return
        try:
            step = self.sim.next_step
            expected_scene = self.sim.scene
            verify_grip = step is not None and step.kind in ("pick", "place")
            if verify_grip:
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
            if self.articulated is not None and step is not None:
                self.arm_pose = self.articulated.at(step, self.sim.position)
            if not self.sim.active:
                self.articulated = None
            if verify_grip:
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
        self._start(self.sim.plan_manual(x, y, z))

    def stop(self, reason: str = "Arresto richiesto dall’operatore.") -> None:
        self.sim.stop()
        self.articulated = None
        self.fault = reason

    def recover(self) -> None:
        recovered = Simulator(self.game.board, self.sim.profile)
        pose = self.arm_model.inverse(recovered.position,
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

    def save(self, path: Path) -> None:
        self.idle()
        self.game.save(path)
