from math import dist, pi, radians

import chess
import pytest

from robochess.articulated import ArticulatedRun, TrajectoryError, obstacle_check
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.motion import MotionPlan, Step
from robochess.robotics.lateral import lateral_profile


def test_pickup_prep_rejects_tilted_payload_and_keeps_a_continuous_vertical_candidate(monkeypatch):
    profile = lateral_profile()
    model = ArmModel.from_profile(profile)
    pawn = chess.Piece(chess.PAWN, chess.WHITE)
    site = "h2"
    world = {site: pawn, "g2": pawn, "g3": chess.Piece(chess.PAWN, chess.BLACK)}
    clear = obstacle_check(profile, world)
    target = profile.grip_target(site, pawn.piece_type)
    open_tilted = model.inverse(target, preferred=pi+radians(15), pitch_window=0.,
                                is_clear=lambda pose: clear(pose, site))
    assert clear(open_tilted, site)
    pick = Step("pick", target, "Presa", site, pawn)
    down = Step("move", target, "Discesa", site)
    world_snapshot = tuple(sorted(world.items()))

    run = object.__new__(ArticulatedRun)
    run.model = model
    acceptable = run._pickup_clearance(profile, world, None, pick)
    assert not acceptable(open_tilted)
    start = (*target[:2], 30.6)
    initial = model.inverse(start, previous=open_tilted, preferred=pi+radians(15), pitch_window=0.,
                            is_clear=lambda pose: clear(pose, site))
    unrestricted = run._move(profile, down, start, initial, clear, None, None, search=False, roll_hint=None)
    checked = run._move(profile, down, start, initial, clear, None, None, search=False, roll_hint=None,
                        final_pose_ok=acceptable)
    assert not acceptable(model.forward(unrestricted[-1]))
    terminal = model.forward(checked[-1])
    assert acceptable(terminal) and terminal.tilt == pytest.approx(0.)
    assert dist(terminal.tcp, target) < 1e-6
    assert tuple(sorted(world.items())) == world_snapshot

    def inspect_descent(self, profile, step, start, initial, clear, held, cancelled, *, final_pose_ok, **options):
        assert step is down and held is None
        assert not final_pose_ok(open_tilted) and final_pose_ok(terminal)
        raise MotionError("Fine della verifica della discesa")

    monkeypatch.setattr(ArticulatedRun, "_move", inspect_descent)
    safe = (*target[:2], profile.safe_z)
    above = model.inverse(safe, is_clear=clear)
    plan = MotionPlan((down, pick), safe, world_snapshot, world_snapshot, configuration=profile.configuration)
    with pytest.raises(TrajectoryError, match="Fine della verifica") as rejected:
        ArticulatedRun(profile, plan, above)
    assert rejected.value.step is down


def test_carried_piece_still_collides_with_a_standing_piece_below_the_tool():
    profile = lateral_profile()
    model = ArmModel.from_profile(profile)
    pawn = chess.Piece(chess.PAWN, chess.WHITE)
    target = (*profile.site_xyz("g2")[:2], 50.)
    closed = model.grip_angle(2*profile.radii[chess.PAWN-1])
    pose = model.inverse(target, grip=closed, pitch_window=0.)
    clear = obstacle_check(profile, {"g2": pawn})
    assert clear(pose, "h2")
    assert not clear(pose, "h2", pawn)
