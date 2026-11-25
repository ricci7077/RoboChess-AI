from dataclasses import replace
from itertools import islice

import chess
import pytest

from robochess.game import Game
from robochess.geometry import MotionError, MotionProfile
from robochess.inventory import GRIP, ORIGINALS, InventoryError, PhysicalInventory, PieceState
from robochess.inventory import PromotionUnavailable, move_candidates
from robochess.motion import Simulator
from robochess.session import Session


def test_starting_inventory_and_dimensions():
    profile = MotionProfile()
    stock = PhysicalInventory.initial(chess.Board(),profile)
    assert len(stock.records) == 32
    assert {r.identity for r in stock.records} == ORIGINALS.keys()
    assert all(r.state is PieceState.BOARD and r.site == r.identity for r in stock.records)
    assert all(stock.at(site) is None for site in profile.deposit_sites)
    assert stock.at("e2").dimensions(profile) == (profile.heights[0],2*profile.radii[0],profile.grip_heights[0])


@pytest.mark.parametrize("suffix,identity",[("q","d1"),("r","a1"),("b","c1"),("n","b1")])
def test_capture_promotion_uses_an_existing_identity_in_every_phase(suffix,identity):
    board = chess.Board("r6k/1P6/8/8/8/8/8/7K w - - 0 1")
    sim = Simulator(board)
    move = board.parse_uci("b7a8"+suffix)
    plan = sim.plan(board,move)
    captured = sim.stock.at("a8").identity
    pawn = sim.stock.at("b7").identity
    source = plan.final_records.at("a8").identity
    assert sim.stock.at(next(r.site for r in sim.stock.records if r.identity == source)).promotable
    assert ORIGINALS[identity] == ORIGINALS[source]
    sim.start(plan)
    in_grip = []
    while sim.active:
        before = sim.stock.held
        sim.tick(180.)
        assert len(sim.stock.records) == len({r.site for r in sim.stock.records}) == 32
        if before is None and sim.stock.held:
            assert sim.stock.held.site == GRIP
            in_grip.append(sim.stock.held.identity)
    assert in_grip == [captured,pawn,source]
    assert next(r for r in sim.stock.records if r.identity == pawn).state is PieceState.RETIRED
    board.push(move)
    sim.stock.verify(board,sim.profile)


def test_promoted_original_can_be_captured_and_reused(tmp_path):
    profile = replace(MotionProfile(),capture_origin=(18.,338.,0.))
    session = Session(Game(chess.Board("1r5k/P1P5/8/8/8/8/8/7K w - - 0 1")),profile)
    queen = "d1"
    for uci in ("a7a8q","b8a8","c7c8q"):
        session.human_color = session.game.board.turn
        session.human_move(session.game.board.parse_uci(uci))
        queen_record = next(r for r in session.sim.stock.records if r.identity == queen)
        assert queen_record.state is (PieceState.STORED if uci == "b8a8" else PieceState.BOARD)
        assert len(session.sim.stock.records) == 32
    assert session.sim.stock.at("c8").identity == queen
    assert sum(r.state is PieceState.RETIRED for r in session.sim.stock.records) == 2
    path = tmp_path/"partita.json"
    session.save(path)
    restored = Session(Game.load(path))
    assert restored.sim.stock == session.sim.stock
    assert restored.sim.profile == profile
    assert list(restored.game.board.move_stack) == list(session.game.board.move_stack)


def test_choice_is_explicit_for_unavailable_promotion():
    game = Game(chess.Board("7k/P7/8/8/8/8/8/4Q2K w - - 0 1"))
    physical = Session(game)
    move = game.board.parse_uci("a7a8q")
    before = physical.sim.stock
    with pytest.raises(PromotionUnavailable) as exc:
        physical.human_move(move)
    assert {m.promotion for m in exc.value.alternatives} == {chess.ROOK,chess.BISHOP,chess.KNIGHT}
    assert physical.sim.stock == before and not physical.active and not game.board.move_stack
    digital = Session(game,digital=True)
    digital.human_move(move)
    assert len(digital.game.board.pieces(chess.QUEEN,chess.WHITE)) == 2
    assert digital.sim.stock == PhysicalInventory.initial(chess.Board(),digital.sim.profile)


def test_insufficient_slots_blocks_capture_before_modifying_stock():
    board = chess.Board()
    for uci in ("e2e4","d7d5"):
        board.push_uci(uci)
    sim = Simulator(board,replace(MotionProfile(),first_tray_capacity=0,second_tray_capacity=0))
    before = sim.stock
    with pytest.raises(InventoryError,match="esaurito"):
        sim.plan(board,board.parse_uci("e4d5"))
    assert before == sim.stock and not sim.active


def test_compound_candidates_try_alternative_capture_and_pawn_destinations():
    board = chess.Board("r6k/1P6/8/8/8/8/8/7K w - - 0 1")
    sim = Simulator(board)
    candidates = list(islice(move_candidates(board,board.parse_uci("b7a8q"),sim.stock,sim.profile),5))
    assert len({route[0].target for route,_ in candidates}) > 1
    assert len({route[1].target for route,_ in candidates}) > 1


def test_duplicate_and_incompatible_inventory_archives_are_rejected():
    profile,board = MotionProfile(),chess.Board()
    records = PhysicalInventory.initial(board,profile).dump()
    records[0]["site"] = records[1]["site"]
    with pytest.raises(InventoryError,match="archiviato"):
        PhysicalInventory.load(records,board,profile)
    assert len(PhysicalInventory.initial(board,profile).records) == 32


def test_promotion_with_an_unreachable_storage_site_is_atomic():
    board = chess.Board("7k/P7/8/8/8/8/8/7K w - - 0 1")
    profile = replace(MotionProfile(),second_tray_origin=(415.,-78.,0.))
    stock = PhysicalInventory.initial(board,profile)
    stored = next(r for r in stock.records if r.identity == "d1")
    far = max(profile.deposit_sites,key=lambda site:profile.site_xyz(site)[0])
    occupant = stock.at(far)
    entries = tuple(replace(r,site=far) if r == stored else
                    replace(r,site=stored.site) if r == occupant else r for r in stock.records)
    stock = PhysicalInventory(entries)
    session = Session(Game(board),profile,human_color=None,stock=stock)
    original = board.fen()
    with pytest.raises(MotionError,match="Sequenza non eseguibile"):
        session.start_robot(board.parse_uci("a7a8q"))
    assert session.sim.stock == stock and not session.active and board.fen() == original
    session.recover()
    assert session.sim.stock == stock
