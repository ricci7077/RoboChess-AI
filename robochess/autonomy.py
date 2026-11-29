"""Turno autonomo da immagini, preflight e verifica prima del commit."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from threading import Event
from time import monotonic

import chess

from .articulated import ArticulatedRun
from .inventory import PhysicalInventory, move_candidates
from .motion import MoveRequest
from .optics import OpticalReading, OpticalStability, OpticalState, Optics, SlotState, StabilitySettings
from .session import Session, SessionError, resolve_move
from .virtual_camera import VirtualCamera, VirtualCameraSettings
from .vision import AmbiguousMove, Frame, VisionError, colors, infer_move


class Phase(StrEnum):
    STARTING = "Inizializzazione"
    CONFIGURATION = "Verifica della configurazione"
    CALIBRATING = "Calibrazione ottica"
    INITIAL = "Verifica della posizione iniziale"
    WAITING = "Attesa della mossa del giocatore"
    MOVEMENT = "Movimento nell’inquadratura"
    SETTLING = "Attesa di stabilizzazione"
    ANALYSIS = "Analisi della posizione"
    VALIDATION = "Validazione della mossa"
    CONFIRMATION = "Conferma manuale"
    ENGINE = "Calcolo della risposta Stockfish"
    INVENTORY = "Verifica dell’inventario"
    PLANNING = "Pianificazione della traiettoria"
    COLLISIONS = "Verifica delle collisioni"
    EXECUTION = "Movimentazione simulata"
    VERIFY = "Verifica della posizione risultante"
    COMMIT = "Mossa robotica confermata"
    ERROR = "Errore"
    PAUSED = "Pausa"
    STOPPED = "Arresto"
    FINISHED = "Fine della partita"


class RecognitionMode(StrEnum):
    MANUAL = "Conferma ogni mossa"
    CONFIRM_UNCERTAIN = "Conferma se incerta"
    AUTO = "Automatico"


@dataclass(frozen=True)
class EventRecord:
    number: int
    phase: Phase
    detail: str


@dataclass(frozen=True)
class Proposal:
    moves: tuple[chess.Move, ...]
    observation: dict[int,bool]
    fen: str
    score: float
    detail: str
    trays: dict[str,SlotState]


class AutonomousGame:
    """Usa istantanee del banco per renderizzare la telecamera e legge solo immagini."""
    def __init__(self, session: Session, settings: VirtualCameraSettings | None = None, *,
                 mode: RecognitionMode = RecognitionMode.AUTO,
                 stability: StabilitySettings | None = None) -> None:
        session.idle()
        if session.digital or session.human_color is None:
            raise SessionError("Il ciclo ottico richiede una partita simulata contro una persona.")
        if session.paused:
            raise SessionError("Riprendi la simulazione prima di avviare il ciclo ottico.")
        self.session = session
        self.mode = mode
        self.gate = OpticalStability(stability)
        self.phase = Phase.STARTING
        self.events = [EventRecord(1,self.phase,"")]
        self.proposal: Proposal | None = None
        self.last_human: chess.Move | None = None
        self.last_robot: chess.Move | None = None
        self.latest: OpticalReading | None = None
        self.initial_verified = False
        self._paused_from: Phase | None = None
        self._camera_baseline = session.read_frame,session.optics,session.tray_optics
        self._verify_baseline = session.on_robot_verify
        self._record(Phase.CONFIGURATION)
        session.sim.stock.verify(session.game.board,session.sim.profile)
        # L'acquisizione di controllo usa una visuale virtuale libera. La scena con braccio
        # è disponibile come fonte indipendente per i test di occlusione.
        if settings and settings.overlay_arm:
            raise VisionError("Usare un'inquadratura libera per il ciclo ottico autonomo.")
        self.camera = VirtualCamera(session.sim.profile,settings,lambda:session.sim.inventory)
        self._record(Phase.CALIBRATING)
        self.optics,self.trays = self.camera.calibrate(training=True)
        self._record(Phase.INITIAL)
        session.read_frame,session.optics,session.tray_optics = (
            self.camera.read,Optics(self.optics.calibration,self.optics.model),self.trays
        )
        try:
            session.verify(session.game.board.piece_map())
        except (ValueError,RuntimeError,OSError):
            session.read_frame,session.optics,session.tray_optics = self._camera_baseline
            session.sim.stock = session.confirmed
            raise
        session.on_robot_verify = lambda:self._record(Phase.VERIFY,"Acquisizione finale del banco")

    def _record(self, phase: Phase, detail: str = "") -> None:
        if self.phase != phase or detail:
            self.phase = phase
            self.events.append(EventRecord(self.events[-1].number+1,phase,detail))
            self.events = self.events[-300:]

    def _accepting_frames(self) -> None:
        if self.phase not in (Phase.INITIAL,Phase.WAITING,Phase.MOVEMENT,Phase.SETTLING,Phase.CONFIRMATION):
            raise SessionError("La visione di turno è sospesa in questa fase.")

    def feed(self, frame: Frame, now: float | None = None) -> chess.Move | None:
        self._accepting_frames()
        try:
            return self._analyse_frame(frame,monotonic() if now is None else now)
        except (ValueError,RuntimeError,OSError) as exc:
            self.fail(str(exc))
            raise

    def _analyse_frame(self, frame: Frame, now: float) -> chess.Move | None:
        reading = self.latest = self.optics.read(frame)
        condition = self.gate.update(reading,now)
        if condition is not OpticalState.STABLE:
            self.proposal = None
            state = Phase.MOVEMENT if condition in (OpticalState.OCCLUDED,OpticalState.MOTION) else Phase.SETTLING
            if self.phase is not state:
                self._record(state,condition.value)
            return None
        board = self.session.game.board
        sample = reading.assessment.require_clear()
        if not self.initial_verified:
            if sample != colors(board.piece_map()) or self.trays.differences(frame,self.session.sim.inventory):
                raise VisionError("Posizione iniziale o inventario osservato incoerente.")
            self.initial_verified = True
            self._record(Phase.FINISHED if self.session.game.finished else
                         Phase.WAITING if board.turn == self.session.human_color else Phase.ENGINE)
            return None
        reference = colors(board.piece_map())
        if sample == reference:
            slots = self.trays.differences(frame,self.session.sim.inventory)
            if slots:
                raise VisionError("Inventario osservato incoerente nei vassoi: " + ", ".join(slots))
            self.proposal = None
            self._record(Phase.WAITING)
            return None
        if self.proposal is not None and sample == self.proposal.observation and board.fen() == self.proposal.fen:
            return None
        self._record(Phase.ANALYSIS)
        try:
            matches = (infer_move(board,sample),)
        except AmbiguousMove as exc:
            matches = exc.candidates
        self._record(Phase.VALIDATION," · ".join(move.uci() for move in matches))
        changed = {sq for sq in range(64) if sample.get(sq) != reference.get(sq)}
        score = min(reading.assessment.scores[s] for s in changed)
        self.proposal = Proposal(matches,sample.copy(),board.fen(),score,"Successori legali compatibili",
                                 self.trays.read(frame))
        threshold = .30 if self.mode is RecognitionMode.AUTO else .52
        if self.mode is RecognitionMode.MANUAL or len(matches)!=1 or matches[0].promotion or score<threshold:
            self._record(Phase.CONFIRMATION,f"Indice ottico {score:.2f}")
            return None
        return self.confirm(matches[0])

    def confirm(self, move: chess.Move) -> chess.Move:
        proposal,before = self.proposal,self.session.game.board.fen()
        if proposal is None or move not in proposal.moves or before != proposal.fen:
            raise SessionError("La proposta non è più valida. Acquisire una nuova posizione.")
        try:
            stock = self.projected_stock(move).occupancy
            mismatches = [site for site,state in proposal.trays.items()
                          if state is not (SlotState.WHITE if site in stock and stock[site].color else
                                           SlotState.BLACK if site in stock else SlotState.EMPTY)]
            if mismatches:
                raise VisionError("Inventario osservato incoerente nei vassoi: " + ", ".join(mismatches))
            accepted = self.session.human_observation(proposal.observation,move.promotion)
        except (ValueError,RuntimeError,OSError) as exc:
            self.fail(str(exc))
            raise
        self.last_human = accepted
        self.proposal = None
        self.gate.reset()
        self._record(Phase.FINISHED if self.session.game.finished else Phase.ENGINE,accepted.uci())
        return accepted

    def simulated_input(self, move: chess.Move) -> Frame:
        """Immagine di una mossa eseguita sul banco prima di confermarla alla partita."""
        self._accepting_frames()
        return self.camera.render(self.projected_stock(move).occupancy)

    def projected_stock(self, move: chess.Move) -> PhysicalInventory:
        _,stock = next(move_candidates(self.session.game.board,move,self.session.sim.stock,
                                       self.session.sim.profile,choices=1))
        return stock

    def prepare(self, move: chess.Move) -> MoveRequest:
        if self.phase is not Phase.ENGINE:
            raise SessionError("Il ciclo ottico non attende una risposta del motore.")
        self._record(Phase.INVENTORY,move.uci())
        try:
            request = self.session.prepare_robot(move)
        except (ValueError,RuntimeError,OSError) as exc:
            self.fail(str(exc),move)
            raise
        self._record(Phase.PLANNING)
        return request

    def start(self, move: chess.Move, request: MoveRequest, run: ArticulatedRun) -> None:
        if self.phase is not Phase.PLANNING:
            raise SessionError("Il piano non appartiene alla fase corrente.")
        self._record(Phase.COLLISIONS,"Percorso verificato dal pianificatore")
        try:
            self.session.accept_robot(move,request,run)
        except (ValueError,RuntimeError,OSError) as exc:
            self.fail(str(exc),move)
            raise
        self._record(Phase.EXECUTION,move.uci())

    def reply(self, engine: Callable[[chess.Board],chess.Move], cancelled: Event | None = None) -> chess.Move:
        move = None
        try:
            if self.phase is not Phase.ENGINE:
                raise SessionError("Il ciclo non attende Stockfish.")
            move = engine(self.session.game.board.copy())
            request = self.prepare(move)
            run = resolve_move(request,self.session.arm_pose,cancelled)
            self.start(move,request,run)
        except (ValueError,RuntimeError,OSError) as exc:
            if self.phase is not Phase.ERROR:
                self.fail(str(exc),move)
            raise
        return move

    def tick(self, seconds: float, *, force: bool = False) -> None:
        stepping = force and self.phase is Phase.PAUSED and self._paused_from is Phase.EXECUTION
        if self.phase is not Phase.EXECUTION and not stepping:
            return
        move = self.session.pending
        try:
            self.session.tick(seconds,force=force)
        except (ValueError,RuntimeError,OSError) as exc:
            self.fail(str(exc),move)
            raise
        if not self.session.active:
            self.last_robot = move
            self._record(Phase.COMMIT,move.uci())
            next_phase = Phase.FINISHED if self.session.game.finished else Phase.WAITING
            if stepping and next_phase is Phase.WAITING:
                self._paused_from = next_phase
                self._record(Phase.PAUSED)
            else:
                self._record(next_phase)

    def pause(self) -> None:
        if self.phase is Phase.PAUSED:
            self.session.paused = False
            phase,self._paused_from = self._paused_from or Phase.WAITING,None
            self._record(phase)
        elif self.phase in (Phase.WAITING,Phase.INITIAL,Phase.SETTLING,Phase.EXECUTION):
            self._paused_from = self.phase
            self.session.paused = True
            self.gate.reset()
            self._record(Phase.PAUSED)
        else:
            raise SessionError("Attendere la fine dell’operazione in corso.")

    def step(self) -> None:
        if self.phase is Phase.EXECUTION:
            self.pause()
        if self.phase is not Phase.PAUSED or self._paused_from is not Phase.EXECUTION:
            raise SessionError("Non c'è un movimento simulato da avanzare.")
        self.tick(180.,force=True)

    def finish(self) -> None:
        if not self.session.game.finished:
            raise SessionError("La partita è ancora in corso.")
        self.proposal = None
        self._record(Phase.FINISHED)

    def fail(self, reason: str, move: chess.Move | None = None) -> None:
        self.session.stop(reason,robot_move=move)
        self.proposal = None
        self._record(Phase.ERROR,reason)

    def stop(self) -> None:
        self.session.stop()
        self.proposal = None
        self._record(Phase.STOPPED)

    def recover(self, *, confirmed: bool = False) -> None:
        if confirmed is not True or self.phase not in (Phase.ERROR,Phase.STOPPED):
            raise SessionError("Serve conferma per ripristinare la scena.")
        self.session.recover()
        self.proposal = None
        self.initial_verified = False
        self.gate.reset()
        self._record(Phase.INITIAL)

    def close(self) -> None:
        if self.session.active:
            self.stop()
        self.session.read_frame,self.session.optics,self.session.tray_optics = self._camera_baseline
        self.session.on_robot_verify = self._verify_baseline
        self.camera.close()
