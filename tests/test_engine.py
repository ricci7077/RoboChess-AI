import chess
import pytest

from robochess.engine import best_move, EngineError, locate_engine


def test_missing_engine():
    with pytest.raises(EngineError):
        best_move(chess.Board(), "")


def test_actual_stockfish():
    executable = locate_engine()
    if not executable:
        pytest.skip("Impostare ROBOCHESS_STOCKFISH per la prova con il motore reale.")
    board = chess.Board()
    move = best_move(board, executable, seconds=0.05)
    assert move in board.legal_moves
    assert not board.move_stack
