"""Servizio dell'analisi completa: coda locale, un solo lavoratore e un solo processo Stockfish.

Il lavoratore (thread `robochess-analysis`) esegue una posizione alla volta, così può:

- dare precedenza alle richieste brevi («Riprova la mossa») rispetto alle analisi in serie;
- cedere il motore e la CPU quando la partita locale calcola una risposta (`hold`);
- fermarsi subito per pausa, annullamento, chiusura o Fair Play, conservando le posizioni già salvate.

Le letture e scritture del database passano dal servizio dell'archivio (thread `robochess-archive`). Il modulo
non dipende da Qt: gli aggiornamenti arrivano alla interfaccia tramite la funzione `notify`.
"""
from __future__ import annotations

from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
import itertools
from threading import Condition, Thread
import time

import chess

from . import analysis_store as persistence
from .analysis_engine import AnalysisEngine
from .analysis_explain import explain
from .analysis_metrics import GameReport, assess_game, assess_move
from .analysis_model import (
    AnalysisInputError, AnalysisProfile, GameInput, PositionEval, game_hash, params_key, position_key,
)
from .archive_db import ArchiveError
from .engine import EngineError, SearchCancellation
from .fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play

REPORT_INTERVAL_S = .4
STATE_LABELS = {
    "queued": "In attesa", "loading": "Caricamento", "running": "In corso", "waiting": "In attesa del motore",
    "paused": "Sospesa", "suspended": "Sospesa · Fair Play", "completed": "Completata", "already": "Già analizzata",
    "cancelled": "Annullata", "failed": "Errore",
}
FINAL = frozenset(("completed", "already", "cancelled", "failed"))


@dataclass
class RunState:
    token: int
    game_id: int
    profile: AnalysisProfile
    force: bool = False
    origin: str = "manual"
    status: str = "queued"
    message: str = ""
    title: str = ""
    game: GameInput | None = None
    boards: list = field(default_factory=list)
    keys: list = field(default_factory=list)
    positions: list = field(default_factory=list)
    run_id: int | None = None
    params_key: str = ""
    engine: str = ""
    reused: int = 0
    current: int | None = None
    started: float = 0.
    searched: int = 0
    searched_time: float = 0.
    report: GameReport | None = None
    loaded: bool = False

    @property
    def total(self) -> int:
        return len(self.positions)

    @property
    def done(self) -> int:
        return sum(position is not None for position in self.positions)

    def eta(self) -> float | None:
        """Stima del tempo rimanente: solo dopo almeno cinque ricerche reali."""
        missing = sum(position is None for position in self.positions)
        if self.searched < 5 or not missing:
            return None
        return self.searched_time / self.searched * missing

    def snapshot(self) -> dict:
        return {"token": self.token, "game_id": self.game_id, "profile": self.profile.key, "status": self.status,
                "label": STATE_LABELS[self.status], "message": self.message, "title": self.title,
                "done": self.done, "total": self.total,
                "reused": self.reused, "current": self.current, "origin": self.origin, "engine": self.engine,
                "elapsed": time.monotonic() - self.started if self.started else 0., "eta": self.eta(),
                "run_id": self.run_id}


@dataclass(frozen=True)
class RetryResult:
    move: str
    label: str
    reason: str
    accepted: bool
    played: object
    best: object
    position: PositionEval


class AnalysisWorker:
    """Coda di analisi con un lavoratore. Tutti i metodi pubblici sono sicuri fra thread."""

    def __init__(self, service, executable, *, notify=lambda event: None, hold=lambda: False,
                 engine_factory=AnalysisEngine, start: bool = True):
        self.service = service
        self.executable = executable if callable(executable) else (lambda: executable)
        self.notify = notify
        self.hold = hold
        self.engine_factory = engine_factory
        self.engine: AnalysisEngine | None = None
        self.queue: list[RunState] = []
        self.finished: deque[RunState] = deque(maxlen=50)
        self.priority: deque[tuple[callable, Future]] = deque()
        self.paused = False
        self.pause_reason = ""
        self.stopped = False
        self.condition = Condition()
        self.tokens = itertools.count(1)
        self.search: SearchCancellation | None = None
        self.preempted = False
        self.thread = Thread(target=self._loop, name="robochess-analysis", daemon=True)
        if start:
            self.thread.start()

    # Comandi ------------------------------------------------------------------------------------------------
    def enqueue(self, game_id: int, profile: AnalysisProfile, *, force: bool = False, origin: str = "manual",
                title: str = "", first: bool = False) -> int:
        with self.condition:
            for state in self.queue:
                if state.game_id == game_id and state.profile == profile:
                    if first and state is not self.queue[0]:
                        self.queue.remove(state)
                        self.queue.insert(0, state)
                    state.force = state.force or force
                    self.condition.notify_all()
                    token = state.token
                    break
            else:
                state = RunState(next(self.tokens), game_id, profile, force, origin, title=title)
                if first:
                    self._preempt_locked()
                    self.queue.insert(0, state)
                else:
                    self.queue.append(state)
                token = state.token
                self.condition.notify_all()
        self._emit(state, "queued")
        return token

    def move(self, token: int, delta: int) -> None:
        with self.condition:
            index = next((i for i, state in enumerate(self.queue) if state.token == token), None)
            if index is None:
                return
            target = max(0, min(len(self.queue) - 1, index + delta))
            if target == index:
                return
            if 0 in (index, target):
                self._preempt_locked()
            self.queue.insert(target, self.queue.pop(index))
            self.condition.notify_all()
        self.notify({"type": "queue"})

    def cancel(self, token: int) -> None:
        with self.condition:
            state = next((state for state in self.queue if state.token == token), None)
            if state is None:
                return
            if self.queue and self.queue[0] is state:
                self._preempt_locked()
            self.queue.remove(state)
            state.status, state.message = "cancelled", "Annullata dall’utilizzatore. Le posizioni salvate restano."
            self.finished.appendleft(state)
            self.condition.notify_all()
        self._store_status(state, "cancelled", state.message)
        self._emit(state, "state")

    def cancel_all(self) -> None:
        for token in [state.token for state in list(self.queue)]:
            self.cancel(token)

    def pause(self, reason: str = "user") -> None:
        with self.condition:
            self.paused = True
            self.pause_reason = reason
            self._preempt_locked()
            states = list(self.queue)
            for state in states:
                if state.status not in FINAL:
                    state.status = "suspended" if reason == "fair_play" else "paused"
            self.condition.notify_all()
        for state in states:
            if state.run_id is not None:
                message = FAIR_PLAY_MESSAGE if reason == "fair_play" else "Sospesa dall’utilizzatore."
                self._store_status(state, "paused", message)
            self._emit(state, "state")

    def resume(self, reason: str | None = None) -> None:
        """Riprende la coda. Con `reason`, solo se la pausa era dovuta a quel motivo."""
        with self.condition:
            if reason is not None and self.pause_reason != reason:
                return
            self.paused = False
            self.pause_reason = ""
            for state in self.queue:
                if state.status in ("paused", "suspended"):
                    state.status = "queued"
            self.condition.notify_all()
        self.notify({"type": "queue"})

    def evaluate_move(self, board: chess.Board, move: chess.Move, profile: AnalysisProfile,
                      before: PositionEval) -> Future:
        """Valuta una mossa alternativa con gli stessi parametri dell'analisi (priorità sulla coda)."""
        future: Future = Future()
        fair_play.require_local()
        snapshot = board.copy()

        def task():
            return self._evaluate_move(snapshot, move, profile, before)

        with self.condition:
            self._preempt_locked()
            self.priority.append((task, future))
            self.condition.notify_all()
        return future

    def preempt(self) -> None:
        """Interrompe la ricerca in corso: la posizione sarà ricalcolata (usato quando serve il motore)."""
        with self.condition:
            self._preempt_locked()

    def _preempt_locked(self):
        if self.search is not None:
            self.preempted = True
            self.search.cancel()

    def snapshot(self) -> dict:
        with self.condition:
            return {"paused": self.paused, "reason": self.pause_reason,
                    "queue": [state.snapshot() for state in self.queue],
                    "finished": [state.snapshot() for state in self.finished]}

    def state(self, token: int) -> RunState | None:
        with self.condition:
            return next((state for state in itertools.chain(self.queue, self.finished) if state.token == token), None)

    def busy(self) -> bool:
        with self.condition:
            return bool(self.queue) or bool(self.priority)

    def shutdown(self, timeout: float = 5.) -> None:
        with self.condition:
            self.stopped = True
            self._preempt_locked()
            for future in (future for _, future in self.priority):
                future.cancel()
            self.priority.clear()
            self.condition.notify_all()
        if self.thread.is_alive():
            self.thread.join(timeout)
        if self.engine is not None:
            self.engine.close()

    # Lavoratore ----------------------------------------------------------------------------------------------
    def _loop(self):
        while True:
            with self.condition:
                while not self.stopped and not self.priority and not self._runnable():
                    self.condition.wait(.2)
                    if self.engine is not None and not self.priority:
                        self.engine.close_if_idle()
                if self.stopped:
                    return
                task = self.priority.popleft() if self.priority else None
                state = None if task else self.queue[0]
            if task is not None:
                function, future = task
                if future.set_running_or_notify_cancel():
                    try:
                        future.set_result(function())
                    except BaseException as exc:  # noqa: BLE001 - consegnato al chiamante
                        future.set_exception(exc)
                continue
            self._step(state)

    def _runnable(self) -> bool:
        if self.paused or not self.queue or fair_play.active:
            return False
        if self.hold():
            if self.queue[0].status != "waiting":
                self.queue[0].status = "waiting"
                self.notify({"type": "state", **self.queue[0].snapshot()})
            return False
        return True

    def _engine(self) -> AnalysisEngine:
        executable = self.executable()
        if self.engine is None or self.engine.executable != executable:
            if self.engine is not None:
                self.engine.close()
            self.engine = self.engine_factory(executable)
        return self.engine

    def _emit(self, state: RunState, kind: str, **extra):
        self.notify({"type": kind, **state.snapshot(), **extra})

    def _store_status(self, state: RunState, status: str, message: str = ""):
        if state.run_id is None:
            return
        self.service.submit(persistence.set_status, state.run_id, status, message)

    def _finish(self, state: RunState, status: str, message: str = ""):
        with self.condition:
            if state in self.queue:
                self.queue.remove(state)
            state.status, state.message, state.current = status, message, None
            self.finished.appendleft(state)
        self._emit(state, "state", report=state.report)

    def _step(self, state: RunState):
        try:
            if not state.loaded:
                self._load(state)
                return
            missing = next((index for index, position in enumerate(state.positions) if position is None), None)
            if missing is None:
                self._complete(state)
                return
            self._search(state, missing)
        except FairPlayError:
            self.pause("fair_play")
        except (AnalysisInputError, ArchiveError) as exc:
            self._store_status(state, "failed", str(exc))
            self._finish(state, "failed", str(exc))
        except EngineError as exc:
            if fair_play.active:
                self.pause("fair_play")
                return
            if self.preempted or self.stopped:
                return
            self._store_status(state, "failed", str(exc))
            self._finish(state, "failed", str(exc))
        except (TimeoutError, OSError) as exc:
            # Motore che non risponde o processo non avviabile: la partita resta riprendibile, la coda prosegue.
            message = f"Stockfish non risponde: {exc or type(exc).__name__}"
            if self.engine is not None:
                self.engine.close()
            self._store_status(state, "failed", message)
            self._finish(state, "failed", message)
        finally:
            with self.condition:
                self.preempted = False

    def _load(self, state: RunState):
        state.status = "loading"
        state.started = state.started or time.monotonic()
        self._emit(state, "state")
        game = self.service.submit(lambda store: store.game(state.game_id), guarded=True).result(30)
        state.game = GameInput(game["id"], game["initial_fen"], tuple(game["moves"]), game["completion"],
                               game["result"], game["white_name"], game["black_name"])
        state.title = state.title or f"{game['white_name']} – {game['black_name']}"
        if not state.game.moves:
            raise AnalysisInputError("La partita non contiene mosse da analizzare.")
        state.boards = state.game.boards()
        state.keys = [position_key(board) for board in state.boards]
        engine = self._engine()
        identity = engine.identify()
        state.engine = identity.short()
        state.params_key = params_key(identity, state.profile)
        run = self.service.submit(persistence.open_run, state.game_id, game_hash(state.game.initial_fen,
                                  state.game.moves), state.profile, state.params_key, identity, len(state.boards),
                                  force=state.force).result(30)
        state.run_id = run["id"]
        state.positions = [None] * len(state.boards)
        reused = []
        if not state.force:
            linked = self.service.submit(persistence.run_evals, run["id"]).result(30)
            cached = self.service.submit(persistence.cached_evals, state.keys, state.params_key).result(30)
            for index, key in enumerate(state.keys):
                position = linked.get(index) if linked.get(index) is not None and linked[index].key == key else None
                if position is None and key in cached:
                    position = cached[key]
                    reused.append((index, position, True))
                state.positions[index] = position
        if reused:
            self.service.submit(persistence.save_positions, state.run_id, state.params_key, reused)
        state.reused = run["reused_positions"] + len(reused) if not state.force else 0
        state.loaded = True
        state.status = "running"
        already = run["previous_status"] == "completed" and all(position is not None for position in state.positions)
        state.report = assess_game(state.game, state.positions, state.boards)
        if already and not state.force:
            self.service.submit(persistence.set_status, state.run_id, "completed")
            self._finish(state, "already", "Analisi compatibile già disponibile: nessun ricalcolo.")
            return
        self._emit(state, "report", report=state.report)

    def _search(self, state: RunState, index: int):
        state.status = "running"
        state.current = index
        cancellation = SearchCancellation()
        with self.condition:
            if self.stopped or self.paused:
                return
            self.search = cancellation
        try:
            started = time.perf_counter()
            position = self._engine().evaluate(state.boards[index], state.profile, cancellation,
                                               key=state.keys[index], game=("run", state.token))
        finally:
            with self.condition:
                self.search = None
        if position.terminal is None:
            state.searched += 1
            state.searched_time += time.perf_counter() - started
        state.positions[index] = position
        self.service.submit(persistence.save_positions, state.run_id, state.params_key, [(index, position, False)],
                            overwrite=state.force)
        now = time.monotonic()
        last = getattr(state, "_last_report", 0.)
        if now - last >= REPORT_INTERVAL_S:
            state.report = assess_game(state.game, state.positions, state.boards)
            state._last_report = now
            self._emit(state, "report", report=state.report)
        else:
            self._emit(state, "progress")

    def _complete(self, state: RunState):
        state.report = assess_game(state.game, state.positions, state.boards)
        themes = {}
        for move in state.report.moves:
            try:
                themes[move.ply] = [list(item) for item in explain(state.report, move.ply, state.boards).themes]
            except (ValueError, FairPlayError):
                themes[move.ply] = []
        fair_play.require_local()
        self.service.submit(persistence.finish_run, state.run_id, state.report, themes).result(60)
        self._finish(state, "completed", "Analisi completata.")

    def _evaluate_move(self, board: chess.Board, move: chess.Move, profile: AnalysisProfile,
                       before: PositionEval) -> RetryResult:
        if move not in board.legal_moves:
            raise AnalysisInputError("Mossa illegale nella posizione proposta.")
        after = board.copy()
        after.push(move)
        cancellation = SearchCancellation()
        with self.condition:
            self.search = cancellation
        try:
            position = self._engine().evaluate(after, profile, cancellation, game=("retry", id(before)))
        finally:
            with self.condition:
                self.search = None
        verdict = assess_move(board, move, 1, before, position)
        accepted = verdict.label in ("Migliore mossa", "Ottima mossa", "Buona mossa", "Mossa forzata")
        return RetryResult(move.uci(), verdict.label, verdict.reason, accepted, verdict.played_score,
                           verdict.best_score, position)


def profile_for(key: str, custom: AnalysisProfile | None = None) -> AnalysisProfile:
    from .analysis_model import PROFILES

    if key == "custom":
        if custom is None:
            raise AnalysisInputError("Imposta il profilo personalizzato.")
        return replace(custom, key="custom")
    return PROFILES[key]
