import json
from math import dist, radians
from pathlib import Path

import chess
import pytest

from robochess.articulated import ArticulatedRun, TrajectoryError
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.inventory import PhysicalInventory
from robochess.kinematics import ArmModel
from robochess.session import Session, resolve_move


@pytest.mark.parametrize("uci", ["e1g1", "e1c1", "e8g8", "e8c8"])
def test_castling_validates_both_orders_before_execution(uci):
    color = "w" if uci[1] == "1" else "b"
    board = chess.Board(f"r3k2r/8/8/8/8/8/8/R3K2R {color} KQkq - 0 1")
    session = Session(Game(board), human_color=None)
    move = chess.Move.from_uci(uci)
    request = session.prepare_robot(move)
    first, reverse = tuple(request.plans())
    picks = lambda plan: [step.site for step in plan.steps if step.kind == "pick"]
    assert picks(reverse) == picks(first)[::-1]
    assert first.final_records == reverse.final_records
    assert len(first.final_records.records) == 32
    run = resolve_move(request, session.arm_pose)
    session.accept_robot(move, request, run)
    while session.active:
        session.tick(2)
    assert not session.fault
    assert session.game.board.peek() == move
    assert session.confirmed == first.final_records


def test_v42_01_neutral_roll_clears_d8_without_changing_inventory():
    case = json.loads((Path(__file__).resolve().parents[1] / "reports/v42-01-reconstructed.json").read_text())
    board = chess.Board()
    for san in case["moves"]:
        board.push_san(san)
    assert board.fen() == case["fen"]
    profile = MotionProfile.from_mapping(case["profile"])
    stock = PhysicalInventory.load(case["stock"], board, profile)
    session = Session(Game(board), profile, stock=stock)
    pose = ArmModel.from_profile(profile).forward(tuple(case["joints"]))
    assert dist(pose.tcp, case["tcp"]) < 1e-6
    assert pose.joints[4] == pytest.approx(radians(45))
    session.sim.record_manual_pose(pose.tcp)
    session.arm_pose = pose
    move = chess.Move.from_uci(case["attempted"])
    request = session.prepare_robot(move)
    with pytest.raises(TrajectoryError, match="Discesa su d8") as rejected:
        ArticulatedRun(profile, next(request.plans()), pose)
    assert rejected.value.target == pytest.approx((126., 270., 22.))
    assert rejected.value.piece == chess.Piece(chess.ROOK, chess.BLACK)
    assert "collisione nella posa" in rejected.value.constraints
    assert session.sim.stock == stock and session.game.board.fen() == case["fen"]
    run = resolve_move(request, pose)
    assert run.used_alternative and run.alternatives_tested == 2
    _, margin, phase = run.minimum_joint_clearance()
    assert margin > 0 and phase
    descent = next(step for step in run.plan.steps if step.label == "Discesa su d8")
    assert run.samples[id(descent)][-1][4] == pytest.approx(0.)
    session.accept_robot(move, request, run)
    while session.active:
        session.tick(2)
    assert not session.fault
    assert session.game.board.peek() == move
    assert session.sim.stock.at("c8").identity == "e8"
    assert session.sim.stock.at("d8").identity == "a8"
    assert len(session.sim.stock.records) == 32


def test_side_mounts_consider_all_cardinal_directions_with_clear_footprints():
    from robochess.reachability import _mount_clear, _side_mounts, _side_tray_mounts, reference_profile

    reference = reference_profile(35.)
    candidates = _side_mounts(reference)
    assert {candidate.arm_yaw_deg for candidate in candidates} == {0, 90, 180, -90}
    assert all(_mount_clear(candidate) for candidate in candidates)
    assert all(candidate.grip_heights == reference.grip_heights for candidate in candidates)
    moved_trays = _side_tray_mounts(reference)
    assert len(moved_trays) == 2
    assert all(_mount_clear(candidate) for candidate in moved_trays)
    assert all(candidate.tray_yaw_deg == reference.tray_yaw_deg + 90. for candidate in moved_trays)


def test_campaign_reuses_saved_printed_profile_and_rejects_mismatched_configuration(tmp_path,monkeypatch):
    from dataclasses import replace
    import sys

    from scripts.verify_robotics import main, run_case
    from robochess.robotics.overhead import printed_profile
    from robochess.robotics.printed_frame import Frame

    default = printed_profile(Frame.stepped_tray_candidate())
    profile = replace(default,grip_heights=(*default.grip_heights[:-1],58.),safe_z=250.)
    path = tmp_path/"printed-profile.json"
    profile.save(path)
    loaded = MotionProfile.load(path)
    result = run_case(0,"",500,1,tmp_path,recorded=(),configuration="OVERHEAD",motion_profile=loaded)
    assert result["configuration"]=="OVERHEAD" and result["outcome"]=="recording_end"
    assert MotionProfile.from_mapping(result["profile"])==profile
    output = tmp_path/"mismatched"
    monkeypatch.setattr(sys,"argv",["verify_robotics","--engine","unused","--configuration","DESKTOP",
                                  "--profile",str(path),"--out",str(output)])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code==2
    assert not output.exists()


def test_campaign_preflight_timeout_keeps_the_confirmed_position(tmp_path,monkeypatch):
    from robochess.geometry import MotionError
    from scripts import verify_robotics

    progress = tmp_path/"01-iniziale.progress.json"

    def resolve(request,pose,cancelled):
        snapshot = json.loads(progress.read_text(encoding="utf-8"))
        assert snapshot["pending"]=="e2e4" and snapshot["ply"]==1
        assert cancelled.wait(2)
        raise MotionError("Pianificazione di prova annullata.")

    monkeypatch.setattr(verify_robotics,"resolve_move",resolve)
    report = verify_robotics.run_case(0,"",500,1,tmp_path,recorded=("e2e4",),planning_timeout=.02)
    assert report["outcome"]=="planning_timeout" and report["moves"]==[]
    failure, = report["failures"]
    assert failure["before"]==failure["partial"]==report["final"]
    assert report["planning_timeout_s"]==.02
    assert not progress.exists()
    assert (tmp_path/"01-iniziale.json").is_file()


def test_interrupted_archive_preserves_picked_piece_and_confirmed_board(tmp_path):
    from scripts.verify_robotics import replay

    session = Session(human_color=None)
    move = chess.Move.from_uci("e2e4")
    session.start_robot(move)
    while session.sim.held is None:
        session.tick(2)
    session.stop()
    assert session.sim.held == chess.Piece(chess.PAWN, chess.WHITE)
    assert not session.game.board.move_stack
    path = tmp_path / "interrupted.json"
    session.save_interrupted(path)
    contents = json.loads(path.read_text(encoding="utf-8"))
    interruption = contents["settings"]["robotics_interruption"]["failures"][0]
    assert interruption["move"] == "e2e4"
    assert interruption["before"]["inventory"] != interruption["partial"]["inventory"]
    assert replay(contents)["resolved"]
    restored = Session(Game.load(path), human_color=None)
    assert restored.sim.stock == session.confirmed
    assert restored.sim.held is None
    assert not restored.game.board.move_stack
