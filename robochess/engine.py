"""Adattatore UCI al binario Stockfish installato localmente."""
from __future__ import annotations

import os
import random
import shutil
from pathlib import Path
from threading import Event, Lock
from contextlib import contextmanager

import chess
import chess.engine

from .difficulty import (EXPERIMENTAL, GAME_HASH_MB, GAME_THREADS, NATIVE, SKILL, UNLIMITED, DifficultyError,
                         EngineCaps, Strength, choose_experimental, experimental_plan)
from .fair_play import FairPlayError, fair_play

BUNDLED_STOCKFISH = Path(".local/stockfish/stockfish/stockfish-windows-x86-64-universal.exe")


class EngineError(RuntimeError):
    """Il motore locale non è disponibile o ha fornito un risultato inatteso."""


class SearchCancellation:
    """Interrompe il processo UCI della richiesta, anche dopo l'avvio del calcolo."""
    def __init__(self):
        self.event = Event()
        self._lock = Lock()
        self._engine = None

    def cancel(self):
        self.event.set()
        with self._lock:
            if self._engine is not None:
                self._engine.close()

    @contextmanager
    def attached(self, engine):
        with self._lock:
            if self.event.is_set():
                raise EngineError("Calcolo Stockfish annullato.")
            self._engine = engine
        try:
            yield
        finally:
            with self._lock:
                self._engine = None


def locate_engine() -> str:
    configured = os.environ.get("ROBOCHESS_STOCKFISH")
    if configured:
        return configured
    executable = shutil.which("stockfish")
    if executable:
        return executable
    for root in (Path.cwd(), Path(__file__).resolve().parents[1]):
        bundled = root / BUNDLED_STOCKFISH
        if bundled.is_file():
            return str(bundled)
    return ""


def probe_engine(executable: str, cancellation: SearchCancellation) -> str:
    if not executable:
        raise EngineError("Percorso Stockfish assente.")
    if cancellation.event.is_set():
        raise EngineError("Verifica annullata.")
    try:
        with (fair_play.calculation(cancellation.cancel),
              chess.engine.SimpleEngine.popen_uci(executable, timeout=4) as engine,
              cancellation.attached(engine)):
            name = engine.id.get("name","")
            if "stockfish" not in name.lower():
                raise EngineError("L'eseguibile UCI non si identifica come Stockfish.")
            engine.ping()
            return name
    except (OSError, TimeoutError, chess.engine.EngineError, FairPlayError) as exc:
        raise EngineError(f"Verifica Stockfish fallita: {exc}") from exc


_CAPS: dict[tuple, EngineCaps] = {}


def engine_capabilities(executable: str, cancellation: SearchCancellation | None = None) -> EngineCaps:
    """Opzioni di forza dichiarate dall'eseguibile, lette con il protocollo UCI e conservate per file."""
    if not executable:
        raise EngineError("Percorso Stockfish assente.")
    try:
        stat = Path(executable).stat()
        key = (str(Path(executable).resolve()), stat.st_mtime_ns, stat.st_size)
    except OSError:
        key = (executable, None, None)
    if key in _CAPS:
        return _CAPS[key]
    cancellation = cancellation or SearchCancellation()
    try:
        with (fair_play.calculation(cancellation.cancel),
              chess.engine.SimpleEngine.popen_uci(executable, timeout=8) as engine,
              cancellation.attached(engine)):
            name = engine.id.get("name", "")
            if "stockfish" not in name.lower():
                raise EngineError("L'eseguibile UCI non si identifica come Stockfish.")
            caps = EngineCaps.from_options(name, engine.options)
    except (OSError, TimeoutError, chess.engine.EngineError, FairPlayError) as exc:
        raise EngineError(f"Lettura delle opzioni di Stockfish non riuscita: {exc}") from exc
    _CAPS[key] = caps
    return caps


def strength_options(strength: Strength, options) -> dict:
    """Opzioni UCI della forza richiesta, solo se dichiarate dal motore e nei limiti dichiarati."""
    def has(name):
        return name in options

    chosen = {}
    if has("Threads"):
        chosen["Threads"] = GAME_THREADS
    if has("Hash"):
        chosen["Hash"] = GAME_HASH_MB
    if strength.kind == NATIVE:
        if not (has("UCI_LimitStrength") and has("UCI_Elo")):
            raise EngineError("Il motore non dichiara UCI_LimitStrength e UCI_Elo: Elo nativo non disponibile.")
        low, high = options["UCI_Elo"].min, options["UCI_Elo"].max
        if not low <= strength.elo <= high:
            raise EngineError(f"{strength.elo} Elo è fuori dall'intervallo del motore ({low}–{high}).")
        chosen.update({"UCI_LimitStrength": True, "UCI_Elo": strength.elo})
    else:
        # Forza piena nella ricerca: UCI_LimitStrength prevale su Skill Level, quindi va disattivato.
        if has("UCI_LimitStrength"):
            chosen["UCI_LimitStrength"] = False
        if strength.kind == SKILL:
            if not has("Skill Level"):
                raise EngineError("Il motore non dichiara Skill Level.")
            chosen["Skill Level"] = strength.skill
        elif has("Skill Level"):
            chosen["Skill Level"] = 20
        if strength.kind == EXPERIMENTAL and not has("MultiPV"):
            raise EngineError("Il motore non dichiara MultiPV: livelli sperimentali non disponibili.")
    return chosen


def best_move(board: chess.Board, executable: str, seconds: float = 0.25, skill: int | Strength = 20,
              cancellation: SearchCancellation | None = None, *, nodes: int | None = None,
              rng: random.Random | None = None) -> chess.Move:
    """Risposta dell'avversario. `skill` è la forza della partita (`Strength`) oppure, per compatibilità,
    il livello 0–20 delle versioni precedenti, applicato come allora."""
    if not executable:
        raise EngineError("Seleziona l’eseguibile locale di Stockfish nelle impostazioni.")
    if not 0.01 <= seconds <= 30:
        raise EngineError("Il tempo di analisi deve essere compreso tra 0,01 e 30 secondi.")
    if board.is_game_over():
        raise EngineError("La partita è terminata.")
    legacy = not isinstance(skill, Strength)
    if legacy and (type(skill) is not int or not 0 <= skill <= 20):
        raise EngineError("La difficoltà deve essere compresa tra 0 e 20.")
    if nodes is not None and (type(nodes) is not int or nodes < 1):
        raise EngineError("Il numero di nodi deve essere un intero positivo.")
    cancellation = cancellation or SearchCancellation()
    if cancellation.event.is_set():
        raise EngineError("Calcolo Stockfish annullato.")
    try:
        with (fair_play.calculation(cancellation.cancel),
              chess.engine.SimpleEngine.popen_uci(executable, timeout=8) as engine,
              cancellation.attached(engine)):
            if "stockfish" not in engine.id.get("name", "").lower():
                raise EngineError("L’eseguibile UCI selezionato non si identifica come Stockfish.")
            limit = chess.engine.Limit(time=seconds) if nodes is None else chess.engine.Limit(nodes=nodes)
            if legacy:
                move = engine.play(board, limit, options={"Skill Level":skill} if skill != 20 else {}).move
            elif skill.kind == EXPERIMENTAL:
                engine.configure(strength_options(skill, engine.options))
                plan = experimental_plan(skill.elo)
                limit = (chess.engine.Limit(time=seconds, depth=plan.depth) if nodes is None
                         else chess.engine.Limit(nodes=nodes, depth=plan.depth))
                infos = engine.analyse(board, limit, multipv=plan.multipv)
                move = choose_experimental(board, infos, skill.elo, rng or random.Random())
            else:
                engine.configure(strength_options(skill, engine.options))
                move = engine.play(board, limit).move
            if move not in board.legal_moves:
                raise EngineError("Stockfish ha restituito una risposta illegale o vuota.")
            return move
    except DifficultyError as exc:
        raise EngineError(str(exc)) from exc
    except (OSError, TimeoutError, chess.engine.EngineError, FairPlayError) as exc:
        if cancellation.event.is_set():
            raise EngineError("Calcolo Stockfish annullato.") from exc
        raise EngineError(f"Comunicazione con Stockfish interrotta: {exc}") from exc
