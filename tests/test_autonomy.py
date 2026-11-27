import chess
import pytest

from robochess.autonomy import AutonomousGame, Phase, RecognitionMode
from robochess.game import Game
from robochess.session import Session, SessionError
from robochess.vision import VisionError


def feed(game,frame,start):
    for index in range(4):
        if game.phase in (Phase.ENGINE,Phase.FINISHED):
            break
        result = game.feed(frame.copy(),start+index*.15)
        if result is not None:
            return result
    return None


def start(game=None,mode=RecognitionMode.AUTO):
    cycle = AutonomousGame(Session(game),mode=mode)
    feed(cycle,cycle.camera.read(),0.)
    assert cycle.phase is Phase.WAITING
    return cycle


def test_full_optical_turn_commit_modes_pause_and_stock():
    cycle = start(mode=RecognitionMode.MANUAL)
    board = cycle.session.game.board
    frame = cycle.simulated_input(board.parse_uci("e2e4"))
    feed(cycle,frame,1.)
    assert len(board.move_stack)==0 and cycle.phase is Phase.CONFIRMATION
    cycle.confirm(board.parse_uci("e2e4"))
    cycle.reply(lambda b:b.parse_uci("e7e5"))
    assert len(board.move_stack)==1 and cycle.phase is Phase.EXECUTION
    cycle.pause()
    before = cycle.session.arm_pose
    cycle.tick(2.)
    assert cycle.session.arm_pose == before and cycle.phase is Phase.PAUSED
    while cycle.session.active:
        cycle.step()
    assert cycle.last_robot == chess.Move.from_uci("e7e5")
    assert cycle.phase is Phase.PAUSED
    cycle.pause()
    assert cycle.phase is Phase.WAITING
    cycle.session.sim.stock.verify(board,cycle.session.sim.profile)
    assert len(cycle.session.sim.stock.records) == 32
    phases = [entry.phase for entry in cycle.events]
    assert phases.index(Phase.INVENTORY)<phases.index(Phase.PLANNING)<phases.index(Phase.COLLISIONS)
    assert phases.index(Phase.EXECUTION)<phases.index(Phase.VERIFY)<phases.index(Phase.COMMIT)


def test_illegal_change_fails_before_engine_and_requires_explicit_recovery():
    cycle = start()
    modified = cycle.session.sim.inventory
    modified["b5"] = modified.pop("b2")
    with pytest.raises(VisionError,match="mossa legale"):
        feed(cycle,cycle.camera.render(modified),1.)
    assert cycle.phase is Phase.ERROR
    assert cycle.session.fault and not cycle.session.game.board.move_stack
    with pytest.raises(SessionError,match="conferma"):
        cycle.recover()
    cycle.recover(confirmed=True)
    feed(cycle,cycle.camera.read(),2.)
    assert cycle.phase is Phase.WAITING


def test_optical_tray_mismatch_blocks_a_legal_move():
    cycle = start()
    board = cycle.session.game.board
    observed = cycle.projected_stock(board.parse_uci("e2e4")).occupancy
    observed["C0"] = chess.Piece.from_symbol("p")
    with pytest.raises(VisionError,match="C0"):
        feed(cycle,cycle.camera.render(observed),1.)
    assert cycle.phase is Phase.ERROR and not board.move_stack


def test_robot_checks_changed_other_piece_after_pick_and_retains_committed_board():
    cycle = start()
    session, board = cycle.session,cycle.session.game.board
    feed(cycle,cycle.simulated_input(board.parse_uci("e2e4")),1.)
    cycle.reply(lambda current:current.parse_uci("e7e5"))

    def misplaced():
        scene = session.sim.inventory
        if session.sim.stock.held:
            scene["a3"] = scene.pop("a2")
        return cycle.camera.render(scene)

    session.read_frame = misplaced
    with pytest.raises(SessionError,match="a2, a3"):
        while session.active:
            cycle.tick(3.)
    assert cycle.phase is Phase.ERROR and session.failed_robot_move == chess.Move.from_uci("e7e5")
    assert len(board.move_stack) == 1
    assert len(session.sim.stock.records) == 32
    session.read_frame = cycle.camera.read
    cycle.recover(confirmed=True)
    assert not session.sim.held


def test_closed_camera_prevents_motion_and_can_be_detached():
    cycle = start()
    board = cycle.session.game.board
    feed(cycle,cycle.simulated_input(board.parse_uci("e2e4")),1.)
    cycle.camera.close()
    with pytest.raises(VisionError,match="disconnessa"):
        cycle.reply(lambda b:b.parse_uci("e7e5"))
    assert cycle.phase is Phase.ERROR and not cycle.session.active and len(board.move_stack)==1
    cycle.close()
    assert cycle.session.optics is None


def test_interrupted_robot_result_remains_uncommitted_at_stop():
    cycle = start()
    board = cycle.session.game.board
    feed(cycle,cycle.simulated_input(board.parse_uci("d2d4")),1.)
    cycle.reply(lambda b:b.parse_uci("d7d5"))
    for _ in range(12):
        cycle.tick(3.)
        if cycle.session.sim.held:
            break
    assert cycle.session.sim.held
    cycle.stop()
    assert cycle.phase is Phase.STOPPED and len(board.move_stack)==1
    cycle.recover(confirmed=True)
    assert not cycle.session.sim.held


def test_stockfish_promotion_without_original_stops_without_substitution():
    position = Game(chess.Board("7k/P7/8/8/8/8/8/4Q2K w - - 0 1"))
    cycle = AutonomousGame(Session(position,human_color=chess.BLACK))
    feed(cycle,cycle.camera.read(),0.)
    assert cycle.phase is Phase.ENGINE
    intended = position.board.parse_uci("a7a8q")
    with pytest.raises(ValueError,match="manca il pezzo"):
        cycle.reply(lambda _: intended)
    assert cycle.phase is Phase.ERROR and cycle.session.failed_robot_move == intended
    assert len(position.board.move_stack) == 0
