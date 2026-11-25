"""Adattatore UCI al binario Stockfish installato localmente."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import chess
import chess.engine


class EngineError(RuntimeError):
    """Il motore locale non è disponibile o ha fornito un risultato inatteso."""


def locate_engine() -> str:
    configured = os.environ.get("ROBOCHESS_STOCKFISH")
    if configured:
        return configured
    executable = shutil.which("stockfish")
    if executable:
        return executable
    for root in (Path.cwd(), Path(__file__).resolve().parents[1]):
        bundled = root / ".local" / "stockfish" / "stockfish" / "stockfish-windows-x86-64-universal.exe"
        if bundled.is_file():
            return str(bundled)
    return ""


def best_move(board: chess.Board, executable: str, seconds: float = 0.25) -> chess.Move:
    if not executable:
        raise EngineError("Seleziona l’eseguibile locale di Stockfish nelle impostazioni.")
    if not 0.01 <= seconds <= 30:
        raise EngineError("Il tempo di analisi deve essere compreso tra 0,01 e 30 secondi.")
    if board.is_game_over():
        raise EngineError("La partita è terminata.")
    try:
        with chess.engine.SimpleEngine.popen_uci(executable, timeout=8) as engine:
            if "stockfish" not in engine.id.get("name", "").lower():
                raise EngineError("L’eseguibile UCI selezionato non si identifica come Stockfish.")
            result = engine.play(board, chess.engine.Limit(time=seconds))
            if result.move not in board.legal_moves:
                raise EngineError("Stockfish ha restituito una risposta illegale o vuota.")
            return result.move
    except (OSError, TimeoutError, chess.engine.EngineError) as exc:
        raise EngineError(f"Comunicazione con Stockfish interrotta: {exc}") from exc
