import chess
import pytest

from robochess.game import Game
from robochess.session import Session, SessionError
from robochess.vision import colors, render_scene


def finish(session):
    for _ in range(1000):
        if not session.sim.active:
            return
        session.tick(1)
    pytest.fail("Movimento bloccato")


def test_complete_game_archive(tmp_path):
    session = Session()
    for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
        move = chess.Move.from_uci(uci)
        if session.game.board.turn:
            session.human_move(move)
        else:
            session.start_robot(move)
            finish(session)
    assert session.game.finished and session.game.board.result() == "0-1"
    archive = tmp_path / "matto.json"
    session.save(archive)
    restored = Session(Game.load(archive))
    assert restored.sim.inventory == session.sim.inventory
    assert restored.game.board.move_stack == session.game.board.move_stack


@pytest.mark.parametrize(("fen", "uci"), [
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"),
    ("7k/8/8/8/3pP3/8/8/K7 b - e3 0 1", "d4e3"),
    ("7k/8/8/8/8/8/1p6/R6K b - - 0 1", "b2a1n"),
])
def test_optically_verified_special_move_and_inventory_restore(tmp_path, fen, uci):
    session = Session(Game(chess.Board(fen)))
    move = chess.Move.from_uci(uci)
    session.start_robot(move)
    assert not session.game.board.move_stack
    finish(session)
    assert session.game.board.peek() == move
    path = tmp_path / "salvata.json"
    session.save(path)
    assert Session(Game.load(path)).sim.inventory == session.sim.inventory


def test_stop_while_holding_and_recover(tmp_path):
    session = Session()
    session.human_move(chess.Move.from_uci("e2e4"))
    saved = session.sim.inventory
    session.start_robot(chess.Move.from_uci("e7e5"))
    for _ in range(30):
        session.tick(10)
        if session.sim.held:
            break
    assert session.sim.held
    session.stop()
    with pytest.raises(SessionError):
        session.save(tmp_path / "pending.json")
    session.tick(1)
    assert len(session.game.board.move_stack) == 1
    session.recover()
    assert not session.sim.held and session.sim.inventory == saved
    session.start_robot(chess.Move.from_uci("e7e5"))
    finish(session)
    assert len(session.game.board.move_stack) == 2


def test_stale_frame_after_pick_latches_fault():
    session = Session()
    session.human_move(chess.Move.from_uci("d2d4"))
    session.start_robot(chess.Move.from_uci("d7d5"))
    snapshot = render_scene(session.sim.scene)
    session.read_frame = lambda: snapshot
    with pytest.raises(SessionError, match="osservata"):
        finish(session)
    assert session.fault and len(session.game.board.move_stack) == 1
    assert session.sim.stock.held is not None
    assert session.sim.stock.held.state.value == "Posizione incerta"
    session.read_frame = session.camera.read
    session.recover()
    assert session.sim.scene == session.game.board.piece_map()


def test_manual_jog_and_turn_guards():
    session = Session()
    with pytest.raises(SessionError):
        session.start_robot(chess.Move.from_uci("e2e4"))
    x, y, z = session.sim.position
    session.manual(x, y, z + 5)
    with pytest.raises(SessionError):
        session.human_observation(colors(session.sim.scene))
    finish(session)
    assert session.sim.position == (x, y, z + 5)
