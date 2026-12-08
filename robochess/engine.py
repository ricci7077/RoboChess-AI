"""Adattatore UCI al binario Stockfish installato localmente."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from threading import Event, Lock
from contextlib import contextmanager

import chess
import chess.engine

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


def best_move(board: chess.Board, executable: str, seconds: float = 0.25, skill: int = 20,
              cancellation: SearchCancellation | None = None, *, nodes: int | None = None) -> chess.Move:
    if not executable:
        raise EngineError("Seleziona l’eseguibile locale di Stockfish nelle impostazioni.")
    if not 0.01 <= seconds <= 30:
        raise EngineError("Il tempo di analisi deve essere compreso tra 0,01 e 30 secondi.")
    if board.is_game_over():
        raise EngineError("La partita è terminata.")
    if type(skill) is not int or not 0 <= skill <= 20:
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
            result = engine.play(board, limit,
                                 options={"Skill Level":skill} if skill != 20 else {})
            if result.move not in board.legal_moves:
                raise EngineError("Stockfish ha restituito una risposta illegale o vuota.")
            return result.move
    except (OSError, TimeoutError, chess.engine.EngineError, FairPlayError) as exc:
        if cancellation.event.is_set():
            raise EngineError("Calcolo Stockfish annullato.") from exc
        raise EngineError(f"Comunicazione con Stockfish interrotta: {exc}") from exc
