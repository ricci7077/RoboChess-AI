from dataclasses import replace
from math import dist, nan

import chess
import pytest

from robochess.motion import MotionError, MotionProfile, Simulator


def finish(sim: Simulator) -> None:
    for _ in range(100):
        if sim.tick(1000):
            return
    pytest.fail("Il piano non è terminato")


@pytest.mark.parametrize(("fen", "uci", "transfers"), [
    (chess.STARTING_FEN, "e2e4", 1),
    ("7k/8/8/3p4/4P3/8/8/K7 w - - 0 1", "e4d5", 2),
    ("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", "e5d6", 2),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", 2),
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8", 2),
    ("7k/P7/8/8/8/8/8/7K w - - 0 1", "a7a8q", 2),
    ("1r5k/P7/8/8/8/8/8/7K w - - 0 1", "a7b8n", 3),
    ("k7/8/8/8/8/8/6p1/K7 b - - 0 1", "g2g1b", 2),
])
def test_complete_preflight_and_execution(fen: str, uci: str, transfers: int) -> None:
    board = chess.Board(fen)
    sim = Simulator(board)
    initial_inventory = sim.inventory
    move = chess.Move.from_uci(uci)
    plan = sim.plan(board, move)
    assert sim.inventory == initial_inventory
    assert len([s for s in plan.steps if s.kind == "pick"]) == transfers
    sim.start(plan)
    for step in plan.steps:
        assert sim.next_step == step
        count_before = len(sim.inventory)
        sim.tick(100)
        if step.kind == "pick":
            assert sim.held == step.piece and len(sim.inventory) == count_before - 1
        if step.kind == "place":
            assert sim.inventory[step.site] == step.piece and sim.held is None
        if step.kind == "move":
            assert sim.position == step.target
    board.push(move)
    assert not sim.active
    assert sim.next_step is None
    assert sim.scene == board.piece_map()
    assert len(sim.inventory) == len(initial_inventory)
    assert Simulator(board).inventory == sim.inventory
    assert sim.trajectory[-1][2] == sim.profile.safe_z


def test_advance_is_smooth_and_within_configured_dynamics() -> None:
    sim = Simulator(chess.Board(), MotionProfile(speed_mm_s=60, acceleration_mm_s2=90))
    sim.manual_to(78, 18, sim.profile.safe_z)
    pos = sim.position
    dt = .01
    velocity = 0
    for _ in range(300):
        done = sim.tick(dt)
        speed = dist(sim.position, pos) / dt
        assert speed <= sim.profile.speed_mm_s + 1e-8
        assert abs(speed - velocity) / dt <= sim.profile.acceleration_mm_s2 + 1e-8
        pos, velocity = sim.position, speed
        if done:
            break
    assert not sim.active
    assert sim.position == (78., 18., sim.profile.safe_z)


def test_stopped_mid_pick_keeps_evidence_and_can_reconcile() -> None:
    board = chess.Board()
    sim = Simulator(board)
    plan = sim.plan(board, chess.Move.from_uci("e2e4"))
    sim.start(plan)
    while sim.held is None:
        sim.tick(1000)
    sim.stop()
    assert chess.E2 not in sim.scene and sim.held
    with pytest.raises(MotionError):
        sim.tick(1)
    with pytest.raises(MotionError):
        sim.manual_to(0, 0, 0)
    sim.recover(board)
    assert sim.scene == board.piece_map() and sim.held is None
    with pytest.raises(MotionError, match="scaduto"):
        sim.start(plan)


def test_scene_and_motion_are_independent_and_illegal_moves_atomic() -> None:
    board = chess.Board()
    sim = Simulator(board)
    sim.scene.clear()
    assert len(sim.scene) == 32
    for uci in ("e2e5", "e7e5"):
        with pytest.raises(MotionError, match="legale"):
            sim.plan(board, chess.Move.from_uci(uci))
    # Posizione legale, ma il sensore simulato contiene ancora l'assetto iniziale.
    board.push_uci("e2e4")
    with pytest.raises(MotionError, match="scena"):
        sim.plan(board, chess.Move.from_uci("e7e5"))


def test_capture_storage_replay_and_stale_plan() -> None:
    board = chess.Board()
    sim = Simulator(board)
    stale = sim.plan(board, chess.Move.from_uci("e2e3"))
    for uci in ("e2e4", "d7d5", "e4d5", "d8d5"):
        move = chess.Move.from_uci(uci)
        sim.sync_human(board, move)
        board.push(move)
    assert sim.inventory["C0"] == chess.Piece(chess.PAWN, chess.BLACK)
    assert sim.inventory["C1"] == chess.Piece(chess.PAWN, chess.WHITE)
    assert Simulator(board).inventory == sim.inventory
    with pytest.raises(MotionError, match="scaduto"):
        sim.start(stale)


def test_insufficient_reserve_refuses_whole_promotion() -> None:
    board = chess.Board("1r5k/P7/8/8/8/8/8/7K w - - 0 1")
    sim = Simulator(board, MotionProfile(reserve_per_type=0))
    start = sim.inventory
    with pytest.raises(MotionError, match="riserva"):
        sim.plan(board, chess.Move.from_uci("a7b8q"))
    assert start == sim.inventory and not sim.active


def test_manual_collisions_and_workspace_are_rejected_before_any_motion() -> None:
    sim = Simulator(chess.Board())
    pos = sim.position
    with pytest.raises(MotionError, match="Collisione"):
        sim.manual_to(*sim.profile.square_xyz(chess.A1))
    with pytest.raises(MotionError):
        sim.manual_to(pos[0], pos[1], -50)
    with pytest.raises(MotionError):
        sim.manual_to(sim.profile.high[0], pos[1], pos[2])
    with pytest.raises(MotionError):
        sim.manual_to(nan, pos[1], pos[2])
    assert not sim.active and sim.position == pos
    sim.manual_to(*sim.profile.square_xyz(chess.E4))
    finish(sim)
    assert sim.position == sim.profile.square_xyz(chess.E4)


def test_manual_respects_elevated_empty_capture_tray() -> None:
    sim = Simulator(chess.Board(), MotionProfile(capture_origin=(345., 18., 10.)))
    with pytest.raises(MotionError, match="piano"):
        sim.manual_to(345., 18., 0.)
    assert not sim.active


@pytest.mark.parametrize("change", [
    {"square_mm": -2}, {"board_mm": 250}, {"acceleration_mm_s2": 0},
    {"speed_mm_s": nan}, {"low": (0, nan, 0)}, {"safe_z": 80},
    {"tool_radius_mm": 25}, {"capture_origin": (18, 18, 0)}, {"heights": (2,) * 6},
    {"reserve_per_type": True}, {"safe_z": 220}, {"high": (100., 300., 200.)},
    {"board_mm": 10 ** 600},
])
def test_invalid_profiles(change: dict) -> None:
    with pytest.raises(MotionError):
        MotionProfile(**change)


def test_calibration_and_json_roundtrip(tmp_path) -> None:
    profile = MotionProfile()
    profile = profile.calibrated((20., 25., 1.), (272., 25., 8.), (20., 277., 4.5))
    assert profile.square_xyz(chess.H8) == (272., 277., 11.5)
    path = tmp_path / "banco.json"
    profile.save(path)
    assert MotionProfile.load(path) == profile
    with pytest.raises(MotionError):
        profile.calibrated(profile.a1, profile.square_xyz(chess.H1), profile.square_xyz(chess.G8))
    with pytest.raises(MotionError):
        profile.calibrated(profile.a1, profile.a1, profile.a1)
    rotated = replace(MotionProfile(), a1=(277., 18., 0.), yaw_deg=90)
    assert rotated.square_xyz(chess.H8) == pytest.approx((25,270,0))
    path.write_text('{"square_mm": NaN}')
    with pytest.raises(MotionError):
        MotionProfile.load(path)
