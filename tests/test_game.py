import json

import chess
import pytest

from robochess.game import Game, GameError


def test_mate_and_no_moves_after_end():
    game = Game()
    for move in ("f2f3", "e7e5", "g2g4", "d8h4"):
        game.commit(chess.Move.from_uci(move))
    assert game.finished and "matto" in game.status
    with pytest.raises(GameError):
        game.commit(chess.Move.from_uci("a2a3"))


def test_castling_ep_promotion_and_replay(tmp_path):
    for fen, sequence in [
        (chess.STARTING_FEN, "e2e4 a7a6 e4e5 d7d5 e5d6"),
        ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1 e8g8"),
        ("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8n"),
    ]:
        game = Game(chess.Board(fen))
        for move in sequence.split():
            game.commit(chess.Move.from_uci(move))
        archive = tmp_path / "partita.json"
        game.save(archive)
        loaded = Game.load(archive)
        assert loaded.board.fen() == game.board.fen()
        assert loaded.board.move_stack == game.board.move_stack


def test_draw_claim_restored(tmp_path):
    game = Game()
    for move in "g1f3 g8f6 f3g1 f6g8".split() * 2:
        game.commit(chess.Move.from_uci(move))
    assert not game.finished
    game.claim_draw()
    archive = tmp_path / "patta.json"
    game.save(archive)
    assert Game.load(archive).draw_claimed


@pytest.mark.parametrize("update", [{"moves": ["e2e5"]}, {"moves": ["0000"]},
                                    {"version": True}, {"draw_claimed": True}, {"initial_fen": "8/8/8/8/8/8/8/8 w - - 0 1"}])
def test_invalid_archive(tmp_path, update):
    path = tmp_path / "bad.json"
    Game().save(path)
    value = json.loads(path.read_text())
    path.write_text(json.dumps(value | update))
    with pytest.raises(GameError):
        Game.load(path)
