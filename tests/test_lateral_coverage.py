"""Representative cases from the Desktop Lateral coverage campaign (DESKTOP-004E)."""
from dataclasses import replace
from math import atan2, pi
import os

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from robochess.articulated import MAX_INCREMENT, ArticulatedRun
from robochess.game import Game
from robochess.kinematics import ArmModel
from robochess.robotics.lateral import grasp_reach, lateral_profile
from robochess.session import Session, resolve_move
from scripts.check_lateral_coverage import _replay, contact_pose, execute, perturbed, robustness_check

# Positions recorded by the baseline campaign of 9 December 2026. They failed before DESKTOP-004E.
REGRESSIONS = (
    # B/cattura/e6/k: the king grip at 35 mm put the gripper body inside the 95 mm king.
    ("4nnb1/5P2/4k3/8/8/8/8/K7 b - - 0 1", "e6f7"),
    # C/en-passant/e5f6: capture, deposit and board contacts in one sequence.
    ("k7/8/8/4Pp2/8/8/8/K7 w - f6 0 1", "e5f6"),
    # C/promozione/h7h8q: pawn retired to the deposit, queen recovered from it.
    ("k7/7P/8/8/8/8/8/K7 w - - 0 1", "h7h8q"),
)


def play(fen, uci, profile=None):
    session = Session(Game(chess.Board(fen)), profile or lateral_profile(), human_color=None)
    return session, execute(session, chess.Move.from_uci(uci), 60., False)


@pytest.mark.parametrize(("fen", "uci"), REGRESSIONS)
def test_reachable_lateral_moves_complete_through_the_session(fen, uci):
    session, record = play(fen, uci)
    assert record["status"] == "riuscito", record
    expected = chess.Board(fen)
    expected.push_uci(uci)
    assert session.game.board.board_fen() == expected.board_fen()
    assert session.sim.stock.board_view == expected.piece_map()
    assert len(session.sim.stock.records) == 32


def test_far_contacts_are_refused_at_once_with_their_geometric_cause():
    profile = lateral_profile()
    for site in ("a1", "a8", "b4", "b5"):
        for kind in chess.PIECE_TYPES:
            assert grasp_reach(profile, site, kind) == "estensione"
    # Column c is reached only with the tool tilted: the carried piece would enter the board.
    assert grasp_reach(profile, "c2", chess.PAWN) == "inclinazione"
    # On d7 the vertical grasp exists only with the base turned by 180 degrees and the arm reaching back.
    model = ArmModel.from_profile(profile)
    target = profile.grip_target("d7", chess.PAWN)
    bearing = atan2(target[1]-profile.arm_origin[1], target[0]-profile.arm_origin[0]) - pi
    vertical = model.solutions(target, pitch_window=0.)
    assert vertical and all(abs((joints[0]-bearing+pi) % (2*pi) - pi) > 3. for joints in vertical)
    assert grasp_reach(profile, "d7", chess.PAWN) == "inclinazione"
    for fen, uci, category in (("4k3/8/8/8/8/8/1P6/4K3 w - - 0 1", "b2b4", "estensione"),
                               ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1", "d7d5",
                                "inclinazione")):
        session, record = play(fen, uci)
        assert record["status"] == "respinto" and record["category"] == category, record
        assert record["message"].startswith(f"Sequenza non eseguibile per {uci}. Presa fuori dalla portata")
        assert record["seconds"] < 2.
        assert session.fault and session.game.board.fen() == fen


def test_king_needs_a_grip_above_the_gripper_body():
    profile = lateral_profile()
    king = chess.Piece(chess.KING, chess.WHITE)
    grip = profile.grip_heights[chess.KING-1]
    assert contact_pose(profile, {"f2": king}, "f2", king, "pick")["category"] is None
    lowered = replace(profile, grip_heights=(*profile.grip_heights[:-1], 35.))
    assert contact_pose(lowered, {"f2": king}, "f2", king, "pick")["category"] == "collisione-braccio"
    # The 3 mm grip tolerance of level E keeps the gripper body above the crown.
    for delta in (-3., 3.):
        shifted = replace(profile, grip_heights=(*profile.grip_heights[:-1], grip+delta),
                          safe_z=profile.safe_z+max(0., delta))
        assert contact_pose(shifted, {"f2": king}, "f2", king, "pick")["category"] is None


def test_safety_parameters_are_unchanged():
    profile = lateral_profile()
    assert MAX_INCREMENT == .55
    assert profile.grip_tilt_deg == 15. and profile.clearance_mm == 3. and profile.tool_radius_mm == 9.
    assert profile.heights == (40., 49., 55., 46., 64., 95.)
    assert profile.radii == (11., 13., 13., 13., 14., 15.)
    assert profile.arm.link_radii == (10., 22., 14., 12., 12.)
    assert profile.high[2] == 260.


def test_layered_fallback_keeps_the_checks_of_the_beam(monkeypatch):
    profile = lateral_profile()
    session = Session(Game(chess.Board("4nnb1/5P2/4k3/8/8/8/8/K7 b - - 0 1")), profile, human_color=None)
    request = session.prepare_robot(chess.Move.from_uci("e6f7"))
    used = []
    original = ArticulatedRun._layered_move

    def spy(self, *args, **options):
        samples = original(self, *args, **options)
        used.append(samples)
        return samples

    monkeypatch.setattr(ArticulatedRun, "_layered_move", spy)
    run = resolve_move(request, session.arm_pose)
    assert used, "il caso deve passare dalla ricerca a strati"
    model = run.model
    for step in run.plan.steps:
        samples = run.samples[id(step)]
        for before, after in zip(samples, samples[1:]):
            if step.kind == "move":
                assert sum((a-b)**2 for a, b in zip(before[:5], after[:5]))**.5 <= MAX_INCREMENT + 1e-12
    pick = next(step for step in run.plan.steps if step.kind == "pick")
    assert model.forward(run.samples[id(pick)][-1]).tilt < 1e-9


def test_robustness_replays_the_accepted_joints_in_perturbed_scenes():
    profile = lateral_profile()
    session = Session(Game(chess.Board("4k3/8/8/8/8/8/6P1/4K3 w - - 0 1")), profile, human_color=None)
    request = session.prepare_robot(chess.Move.from_uci("g2g3"))
    run = resolve_move(request, session.arm_pose)
    result = robustness_check(profile, run)
    assert result["robusto"], result
    # A yaw error well beyond the declared 1 degree moves the gripper off the pawn.
    assert "disallineata" in _replay(perturbed(profile, yaw=6.), profile, run, 0.)


def test_castling_cases_try_both_transfer_orders():
    # The case board must survive the session: the order check needs the position before castling.
    from scripts.check_lateral_coverage import run_move, variant_profile

    case = dict(id="C/arrocco/e1g1", level="C", group="arrocco", fen="4k3/8/8/8/8/8/8/4K2R w K - 0 1",
                move="e1g1", orders=True)
    record = run_move(variant_profile("rialzo-vassoi:50"), case, 60., False)
    assert record["status"] == "riuscito", record
    assert set(record["ordini"]) == {"re prima", "torre prima"}
    assert all(order["status"] == "riuscito" for order in record["ordini"].values())
