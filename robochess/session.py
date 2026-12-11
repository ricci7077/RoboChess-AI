"""Coordinamento di una partita simulata con osservazione separata dal motore."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict
from itertools import islice
from math import dist
from pathlib import Path
from threading import Event

import chess
import numpy as np

from .articulated import ArticulatedRun, JointRun, TrajectoryError, obstacle_check, plan_route
from .game import Game, GameError
from .kinematics import ArmModel, ArmPose, JointPose
from .geometry import MotionError, Point, number
from .inventory import GRIP, InventoryError, PhysicalInventory, PromotionUnavailable, alternatives, move_candidates
from .motion import MotionPlan, MotionProfile, MoveRequest, Simulator, _planar_segment_distance, raised_tray_profile
from .optics import Optics, TrayOptics
from .robotics.hybrid import LATERAL, configuration_id
from .vision import SyntheticCamera, colors, infer_move, observe, render_scene


class SessionError(ValueError):
    """Operazione incompatibile con la fase corrente."""


def _check_lateral_reach(request: MoveRequest) -> None:
    """Refuse at once a move whose board contacts are outside the lateral arm's reach."""
    from .robotics.lateral import unreachable_grasps

    transfers, _ = next(move_candidates(request.board, request.move, request.stock, request.profile, choices=1))
    world = request.stock.occupancy
    sites = []
    for transfer in transfers:
        kind = world[transfer.source].piece_type
        sites += [(site, kind) for site in (transfer.source, transfer.target) if site in chess.SQUARE_NAMES]
        world[transfer.target] = world.pop(transfer.source)
    notes = unreachable_grasps(request.profile, sites)
    if notes:
        site, kind = next((site, kind) for site, kind in sites if unreachable_grasps(request.profile, [(site, kind)]))
        raise MotionError(f"Sequenza non eseguibile per {request.move.uci()}. Presa fuori dalla portata del "
                          f"montaggio laterale: {'; '.join(notes)}.", target=request.profile.grip_target(site, kind))


def resolve_move(request: MoveRequest, pose: ArmPose, cancelled: Event | None = None) -> ArticulatedRun:
    """Cerca prima uno slot e una sequenza diretta, poi prova le varianti del percorso."""
    failures = []
    direct = []
    profile = request.profile
    if profile.configuration == LATERAL:
        _check_lateral_reach(request)
    staged_capture = (profile.two_level_trays and not request.move.promotion
                      and request.board.is_capture(request.move))

    def try_direct(plans):
        for plan in plans:
            if cancelled is not None and cancelled.is_set():
                raise MotionError("Pianificazione annullata.")
            try:
                return ArticulatedRun(profile, plan, pose, cancelled)
            except MotionError as exc:
                failures.append(exc)
                step_index = exc.step_index if isinstance(exc, TrajectoryError) else None
                direct.append((-1 if step_index is None else step_index, plan))
        return None

    plans = islice(request.plans(), 30)
    deferred = []
    try:
        if staged_capture:
            source_xy = profile.square_xyz(request.move.from_square)[:2]

            def capture_order(plan):
                deposit = next(step for step in plan.steps if step.kind == "place")
                x, y, z = profile.site_xyz(deposit.site)
                return -z, abs(y - profile.arm_origin[1]), dist((x, y), source_xy)

            available = []
            try:
                for plan in plans:
                    available.append(plan)
            except MotionError as exc:
                failures.append(exc)
            # Verify a shortlist before the expensive articulated recovery.
            # Untried direct plans remain available if that recovery fails.
            shortlist = sorted(available, key=capture_order)[:4]
            selected = {id(plan) for plan in shortlist}
            deferred = [plan for plan in available if id(plan) not in selected]
            result = try_direct(shortlist)
        else:
            result = try_direct(plans)
        if result is not None:
            return result
    except PromotionUnavailable:
        raise
    except MotionError as exc:
        failures.append(exc)
    if cancelled is not None and cancelled.is_set():
        raise MotionError("Pianificazione annullata.")
    if direct and staged_capture:
        from .robotics.compound_route import capture_route

        candidates = tuple(direct)
        attempts = [(plan, "either") for _, plan in candidates]
        farthest, advanced = max(candidates, key=lambda candidate: candidate[0])
        deposit_index = next(i for i, step in enumerate(advanced.steps) if step.kind == "place")
        preferred = candidates[0][1]
        if advanced is not preferred and farthest > deposit_index:
            # Give an alternative that already verified the deposit an early
            # attempt from that pose before exhausting the nearest slot.
            attempts[:0] = [(preferred, "parking"), (advanced, "columns")]
        for plan, second_leg in attempts:
            if cancelled is not None and cancelled.is_set():
                raise MotionError("Pianificazione annullata.")
            try:
                return capture_route(profile, plan, pose, cancelled, second_leg=second_leg)
            except MotionError as exc:
                failures.append(exc)
        result = try_direct(deferred)
        if result is not None:
            return result
        original_order = {id(plan): index for index, plan in enumerate(available)}
        direct.sort(key=lambda candidate: original_order[id(candidate[1])])
    if (direct and profile.two_level_trays
            and request.board.piece_type_at(request.move.from_square) == chess.KING
            and not request.board.is_capture(request.move) and not request.board.is_castling(request.move)):
        from .robotics.compound_route import board_king_corridor_route

        try:
            return board_king_corridor_route(profile, direct[0][1], pose, cancelled)
        except MotionError as exc:
            failures.append(exc)
    if direct and profile.two_level_trays and request.board.is_castling(request.move):
        from .robotics.compound_route import castling_route

        king_first = next((plan for _,plan in direct
                           if next(step for step in plan.steps if step.kind=="pick").piece.piece_type==chess.KING),
                          None)
        if king_first is not None:
            try:
                return castling_route(profile,king_first,pose,cancelled)
            except MotionError as exc:
                failures.append(exc)
    if direct and profile.two_level_trays and request.move.promotion:
        from .robotics.compound_route import promotion_route

        source_xy = profile.square_xyz(request.move.from_square)[:2]
        capture = request.board.is_capture(request.move)

        def promotion_order(candidate):
            deposits = [step for step in candidate[1].steps if step.kind=="place"]
            x,y,_ = profile.site_xyz(deposits[-2].site)
            # Quiet promotions can prefer the lateral plates with verified two-way paths.
            outside = 0. if capture else -abs(x-profile.arm_origin[0])
            return abs(y-profile.arm_origin[1]),outside,dist((x,y),source_xy)

        for _,plan in sorted(direct,key=promotion_order)[:4]:
            if cancelled is not None and cancelled.is_set():
                raise MotionError("Pianificazione annullata.")
            try:
                return promotion_route(profile,plan,pose,cancelled)
            except MotionError as exc:
                failures.append(exc)
    if (direct and profile.two_level_trays
            and not request.board.is_capture(request.move) and not request.board.is_castling(request.move)
            and not request.move.promotion):
        failed_index, plan = direct[0]
        pick_index = next(i for i, step in enumerate(plan.steps) if step.kind == "pick")
        if 0 <= failed_index < pick_index and not plan.steps[failed_index].site:
            start = plan.steps[failed_index - 1].target if failed_index else plan.start_xyz
            target = plan.steps[failed_index].target
            axis_gap = _planar_segment_distance(profile.arm_origin, start, target)
            if axis_gap > profile.tool_radius_mm + profile.clearance_mm:
                from .robotics.compound_route import contact_column_route

                # Preserve quick Cartesian routes and their final poses. Across
                # the central axis the normal planner already prioritizes detours.
                try:
                    return plan_route(profile, plan, pose, cancelled, max_alternatives=4, _retrace=False)
                except MotionError as exc:
                    failures.append(exc)
                try:
                    return contact_column_route(profile, plan, pose, cancelled)
                except MotionError as exc:
                    failures.append(exc)
    retries = [(plan,16) for _,plan in direct[:5]]
    if request.move.promotion and raised_tray_profile(request.profile):
        # Give the retry budget to plans that have already verified more of the compound move.
        preferred = sorted(direct,key=lambda failed: failed[0],reverse=True)
        retries = [(plan,4) for _,plan in preferred[:5]] + retries
    for plan,budget in retries:
        if cancelled is not None and cancelled.is_set():
            raise MotionError("Pianificazione annullata.")
        try:
            return plan_route(request.profile,plan,pose,cancelled,max_alternatives=budget)
        except MotionError as exc:
            failures.append(exc)
    if failures:
        cause = failures[-1]
        note = ""
        if request.move.promotion:
            choices = alternatives(request.board,request.move,request.stock)
            note = " Promozioni con pezzo presente: " + (", ".join(m.uci() for m in choices) or "nessuna") + "."
        raise MotionError(f"Sequenza non eseguibile per {request.move.uci()}. {cause}{note}",target=cause.target) from cause
    raise MotionError("Nessuna sequenza fisica candidata.")


class Session:
    def __init__(self, game: Game | None = None, profile: MotionProfile | None = None,
                 human_color: chess.Color | None = chess.WHITE, *, digital: bool | None = None,
                 stock: PhysicalInventory | None = None):
        self.game = game or Game()
        self.digital = self.game.settings.get("digital",False) if digital is None else digital
        if type(self.digital) is not bool:
            raise SessionError("Modalità archiviata non valida.")
        if profile is None and not self.digital and self.game.physical_profile is not None:
            try:
                profile = MotionProfile.from_mapping(self.game.physical_profile)
            except (TypeError,ValueError) as exc:
                raise InventoryError(f"Profilo fisico archiviato non valido. {exc}") from exc
        profile = profile or MotionProfile()
        if (not self.digital and self.game.physical_profile is not None
                and configuration_id(self.game.physical_profile.get("configuration", "DESKTOP")) != profile.configuration):
            raise SessionError("La partita appartiene a una diversa configurazione robotica.")
        # Partita digitale: solo regole degli scacchi e Stockfish. Simulatore, inventario e cinematica del banco
        # nascono soltanto se un'altra funzione li richiede esplicitamente (per esempio il pannello robotico).
        self._profile = profile
        self._stock = stock
        self._sim: Simulator | None = None
        self._confirmed: PhysicalInventory | None = None
        self._arm_model: ArmModel | None = None
        self._arm_pose: ArmPose | None = None
        if not self.digital:
            archived = self.game.physical
            if stock is None and archived is not None:
                self._stock = PhysicalInventory.load(archived,self.game.board,profile)
            self._build_robotics(self.game.board)
        self.articulated: ArticulatedRun | None = None
        self.joint_run: JointRun | None = None
        self.home_after_open = False
        self.human_color = human_color
        self.paused = False
        self.planned: tuple[Point, ...] = ()
        self.original_waypoints: tuple[Point, ...] = ()
        self.robot_preflight_state: dict | None = None
        self.robot_path_margin: tuple[str, float, str] | None = None
        self.robot_path_failure: dict | None = None
        self.collision_point: Point | None = None
        self.camera = SyntheticCamera(lambda: self.sim.scene)
        self.read_frame: Callable[[], np.ndarray] = self.camera.read
        self.optics: Optics | None = None
        self.tray_optics: TrayOptics | None = None
        self.on_robot_verify: Callable[[],None] | None = None
        self.pending: chess.Move | None = None
        self.failed_robot_move: chess.Move | None = None
        self.fault = ""
        if not self.digital:
            self.verify(self.game.board.piece_map())

    def _build_robotics(self, board: chess.Board) -> None:
        self._sim = Simulator(board,self._profile,self._stock)
        self._confirmed = self._sim.stock
        self._arm_model = ArmModel.from_profile(self._sim.profile)
        self._arm_pose = self._arm_model.inverse(self._sim.position, grip=self._sim.profile.arm.limits[5][0],
                                                 is_clear=obstacle_check(self._sim.profile, self._sim.inventory))

    @property
    def robotics_ready(self) -> bool:
        """Vero quando simulatore e cinematica del banco sono stati creati."""
        return self._sim is not None

    @property
    def sim(self) -> Simulator:
        if self._sim is None:
            self._build_robotics(chess.Board())
        return self._sim

    @sim.setter
    def sim(self, value: Simulator) -> None:
        self._sim = value

    @property
    def profile(self) -> MotionProfile:
        """Profilo robotico associato, senza creare il simulatore."""
        return self._sim.profile if self._sim is not None else self._profile

    @property
    def confirmed(self) -> PhysicalInventory:
        if self._confirmed is None:
            self.sim
        return self._confirmed

    @confirmed.setter
    def confirmed(self, value: PhysicalInventory) -> None:
        self._confirmed = value

    @property
    def arm_model(self) -> ArmModel:
        if self._arm_model is None:
            self.sim
        return self._arm_model

    @arm_model.setter
    def arm_model(self, value: ArmModel) -> None:
        self._arm_model = value

    @property
    def arm_pose(self) -> ArmPose:
        if self._arm_pose is None:
            self.sim
        return self._arm_pose

    @arm_pose.setter
    def arm_pose(self, value: ArmPose) -> None:
        self._arm_pose = value

    @property
    def scene(self) -> dict[int,chess.Piece]:
        return self.game.board.piece_map() if self.digital else self.sim.scene

    @property
    def active(self) -> bool:
        return (self._sim is not None and self._sim.active) or self.joint_run is not None

    def idle(self) -> None:
        if self.fault:
            raise SessionError("Ripristina il simulatore prima di continuare.")
        if self.active or self.pending is not None:
            raise SessionError("Il braccio sta completando un movimento.")

    def verify(self, expected: Mapping[int, chess.Piece], *,
               inventory: Mapping[str,chess.Piece] | None = None) -> None:
        frame = self.read_frame()
        reading = self.optics.read(frame) if self.optics else None
        if reading is not None and reading.sharpness < 25.:
            raise SessionError("Riscontro della telecamera sfocato. Stabilizzare l’immagine e ripetere la verifica.")
        observed = reading.assessment.require_clear() if reading else observe(frame)
        target = colors(expected)
        changed = {chess.square_name(square) for square in target.keys() | observed.keys()
                   if target.get(square) != observed.get(square)}
        if self.tray_optics:
            target_inventory = self.sim.inventory if inventory is None else inventory
            changed.update(self.tray_optics.differences(frame,target_inventory))
        if changed:
            if self.sim.stock.held:
                changed.add(GRIP)
            self.sim.stock = self.sim.stock.mark_uncertain(changed)
            sites = ", ".join(sorted(changed))
            raise SessionError(f"La posizione osservata differisce da quella prevista in {sites}. "
                               "Verificare l’inquadratura e ripristinare la scena confermata.")

    def human_observation(self, observation: dict[int, bool], promotion: int | None = None) -> chess.Move:
        self.idle()
        board = self.game.board
        if self.game.finished or board.turn != self.human_color:
            raise SessionError("Attendi il turno del giocatore.")
        if self.digital:
            raise SessionError("Le mosse digitali si inseriscono dalla scacchiera o in notazione.")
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
            self.confirmed = self.sim.stock
        except Exception as exc:
            self.stop(str(exc))
            raise
        return move

    def human_move(self, move: chess.Move) -> chess.Move:
        # Il clic simula lo spostamento fatto dal giocatore davanti alla webcam.
        self.idle()
        if self.digital:
            if self.game.board.turn != self.human_color:
                raise SessionError("Attendi il turno del giocatore.")
            self.game.commit(move)
            return move
        board = self.game.board.copy(stack=False)
        if move not in board.legal_moves:
            raise GameError("Mossa non consentita.")
        board.push(move)
        image = render_scene(board.piece_map())
        return self.human_observation(observe(image), move.promotion)

    def start_robot(self, move: chess.Move) -> None:
        self._robot_ready(move)
        if self.digital:
            self.game.commit(move)
            return
        try:
            request = self.prepare_robot(move)
            self.accept_robot(move,request,resolve_move(request,self.arm_pose))
        except Exception as exc:
            self.record_robot_error(exc)
            self.stop(str(exc),robot_move=move)
            raise

    def _robot_ready(self, move: chess.Move) -> None:
        self.idle()
        board = self.game.board
        if board.turn == self.human_color or self.game.finished or move not in board.legal_moves:
            raise SessionError("Risposta del robot incompatibile con la partita.")

    def prepare_robot(self, move: chess.Move) -> MoveRequest:
        self._robot_ready(move)
        self.robot_preflight_state = self.robot_state()
        self.robot_path_margin = self.robot_path_failure = None
        board = self.game.board
        self.verify(board.piece_map())
        if self.arm_pose.joints[5] != self.sim.profile.arm.limits[5][0]:
            raise SessionError("Apri la pinza prima di avviare una mossa.")
        return self.sim.prepare(board,move)

    def accept_robot(self, move: chess.Move, request: MoveRequest, articulated: ArticulatedRun) -> None:
        self._robot_ready(move)
        plan = articulated.plan
        if request.move != move or plan.final_records is None:
            raise SessionError("La sequenza articolare non corrisponde alla mossa.")
        expected = self.game.board.copy(stack=False)
        expected.push(move)
        plan.final_records.verify(expected,self.sim.profile)
        if self.optics:
            self.verify(self.game.board.piece_map(),inventory=dict(plan.start_inventory))
        self.sim.start_verified(request,plan)
        self.planned = plan.waypoints
        self.original_waypoints = articulated.original_waypoints
        self.robot_path_margin = articulated.minimum_joint_clearance()
        self.collision_point = None
        self.articulated = articulated
        self.pending = move

    def _start(self, plan: MotionPlan) -> None:
        articulated = plan_route(self.sim.profile, plan, self.arm_pose)
        self.sim.start_manual_route(plan,articulated.plan)
        self.planned = articulated.plan.waypoints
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
            expected_inventory = self.sim.inventory if self.tray_optics else None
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
                if expected_inventory is not None:
                    if step.kind == "pick":
                        expected_inventory.pop(step.site,None)
                    elif step.piece is not None:
                        expected_inventory[step.site] = step.piece
            self.sim.tick(seconds)
            completed = self.sim.next_step is not step
            if self.articulated is not None and step is not None:
                self.arm_pose = self.articulated.at(step, self.sim.position,
                                                   1. if completed else self.sim.grip_progress)
            if not self.sim.active:
                self.articulated = None
            if verify_grip and completed:
                self.verify(expected_scene,inventory=expected_inventory)
            if not self.sim.active and self.pending is not None:
                if self.on_robot_verify:
                    self.on_robot_verify()
                expected = self.game.board.copy(stack=False)
                expected.push(self.pending)
                if expected.piece_map() != self.sim.scene:
                    raise SessionError("Un pezzo simulato manca o ha raggiunto una casella errata.")
                self.verify(expected.piece_map())
                self.game.commit(self.pending)
                self.confirmed = self.sim.stock
                self.pending = None
            elif not self.sim.active:
                self.verify(self.game.board.piece_map())
        except Exception as exc:
            self.stop(str(exc))
            raise

    def manual(self, x: float, y: float, z: float) -> None:
        self.idle()
        if self.digital:
            raise SessionError("Movimentazione sospesa durante la partita digitale.")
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
        if self.digital:
            raise SessionError("Movimentazione sospesa durante la partita digitale.")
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
            self.manual(*self.sim.profile.home_xyz)

    def step(self) -> None:
        self.paused = True
        self.tick(180., force=True)

    def stop(self, reason: str = "Arresto richiesto dall’operatore.", *,
             robot_move: chess.Move | None = None) -> None:
        if self._sim is not None:
            self._sim.stop()
        self.articulated = None
        self.joint_run = None
        self.home_after_open = False
        self.failed_robot_move = robot_move or self.pending or self.failed_robot_move
        self.fault = reason

    def recover(self) -> None:
        if self.digital and self._sim is None:
            self.pending = self.failed_robot_move = None
            self.fault = ""
            self.paused = False
            return
        board = chess.Board() if self.digital else self.game.board
        recovered = Simulator(board,self.sim.profile,self.confirmed)
        pose = self.arm_model.inverse(recovered.position, grip=recovered.profile.arm.limits[5][0],
                                     is_clear=obstacle_check(recovered.profile, recovered.inventory))
        previous = self.sim
        self.sim = recovered
        try:
            if not self.digital:
                self.verify(self.game.board.piece_map())
        except Exception:
            self.sim = previous
            raise
        self.arm_pose = pose
        self.pending = None
        self.failed_robot_move = None
        self.fault = ""
        self.collision_point = None
        self.planned = ()
        self.original_waypoints = ()
        self.robot_preflight_state = None
        self.robot_path_margin = self.robot_path_failure = None
        self.paused = False

    def record_robot_error(self, error: BaseException) -> None:
        self.collision_point = getattr(error, "target", None)
        source = error
        while source is not None:
            if isinstance(source, TrajectoryError) and source.step is not None:
                self.robot_path_failure = {
                    "fase": source.step.label, "sito": source.step.site,
                    "pezzo": source.piece.symbol() if source.piece else None,
                    "vincoli": source.constraints,
                }
                break
            source = source.__cause__

    def robot_state(self) -> dict:
        return {"configuration": self.sim.profile.configuration,
                "fen": self.game.board.fen(), "inventory": self.sim.stock.dump(),
                "joints": self.arm_pose.joints, "tcp": self.sim.position}

    def robot_interruption(self) -> dict | None:
        if not self.fault or self.digital:
            return None
        move = self.failed_robot_move
        return {"profile": asdict(self.sim.profile), "failures": [{
            "message": self.fault, "target": self.collision_point, "move": move.uci() if move else None,
            "before": self.robot_preflight_state if move else None, "partial": self.robot_state(),
            "trajectory": self.robot_path_failure,
        }]}

    def save(self, path: Path) -> None:
        self.idle()
        self._write_archive(path, None if self.digital else self.sim.stock)

    def save_interrupted(self, path: Path) -> None:
        interruption = self.robot_interruption()
        if interruption is None or self.active:
            raise SessionError("Arresta la simulazione prima di salvare lo stato parziale.")
        self._write_archive(path, self.confirmed, interruption)

    def _write_archive(self, path: Path, stock: PhysicalInventory | None, interruption: dict | None = None) -> None:
        self.game.settings["digital"] = self.digital
        if interruption:
            self.game.settings["robotics_interruption"] = interruption
        else:
            self.game.settings.pop("robotics_interruption", None)
        self.game.physical = None if self.digital else stock.dump()
        self.game.physical_profile = None if self.digital else asdict(self.sim.profile)
        self.game.save(path)
