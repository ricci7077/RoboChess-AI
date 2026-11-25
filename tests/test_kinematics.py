from dataclasses import replace
from math import cos, sin, pi

import chess
import numpy as np
import pytest

from robochess.articulated import ArticulatedRun, obstacle_check
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel, LIMITS
from robochess.motion import Simulator
from robochess.session import Session


def rotation(axis, angle):
    matrix = np.eye(4)
    a, b = [(1, 2), (2, 0), (0, 1)][axis]
    matrix[a, a] = matrix[b, b] = cos(angle)
    matrix[a, b], matrix[b, a] = -sin(angle), sin(angle)
    return matrix


@pytest.mark.parametrize("joints", [
    (0., 0., 0., 0., 0., 0.),
    (.7, -.6, 1.8, .5, -.4, .5),
    (-2.1, 1.2, .2, -.3, 2., 1.5),
])
def test_fk_matches_independent_urdf_chain(joints):
    # Origini tratte dal modello ROS, applicando direttamente la convenzione URDF Rz Ry Rx.
    reference = (
        ((0, 0, 70.1), (0, 0, 0), joints[0]),
        ((0, 0, 51.959), (-pi/2, -pi/2, 0), joints[1]),
        ((236.815, 30.002, 0), (0, 0, pi/2), joints[2]),
        ((0, -144.586, 0), (0, 0, 0), joints[3]),
        ((15.147, -53.653, 0), (pi/2, pi/2, 0), joints[4]),
        ((0, 0, 115.428), (pi/2, -pi/2, 0), 0.),
    )
    model = ArmModel((25, -50, 5))
    chain = np.eye(4)
    chain[:3, 3] = model.origin
    expected = [model.origin]
    for xyz, (roll, pitch, yaw), joint in reference:
        transform = rotation(2, yaw) @ rotation(1, pitch) @ rotation(0, roll)
        transform[:3, 3] = xyz
        chain = chain @ transform @ rotation(2, joint)
        expected.append(chain[:3, 3])
    np.testing.assert_allclose(model.forward(joints).origins, expected, atol=1e-8)
    inverse = model.inverse(tuple(map(float, expected[-1])), preferred=sum(joints[1:4]), pitch_window=0.)
    assert inverse.tcp == pytest.approx(expected[-1], abs=1e-6)


def test_reject_out_of_reach_and_joint_limits():
    model = ArmModel()
    with pytest.raises(MotionError, match="portata"):
        model.inverse((1500, 0, 0))
    with pytest.raises(MotionError, match="limiti"):
        model.forward((0., 0., 3.3, 0., 0., 0.))


def test_obstacle_blocks_low_articulated_pose():
    profile = MotionProfile(reserve_per_type=0)
    model = ArmModel(profile.arm_origin)
    target = profile.square_xyz(chess.A1)
    low = model.inverse((target[0], target[1], target[2]+15))
    assert obstacle_check(profile, {})(low)
    assert not obstacle_check(profile, {"a1": chess.Piece(chess.KING, chess.WHITE)})(low)


def test_waypoint_fit_and_gripper_in_actual_session():
    session = Session()
    session.human_move(chess.Move.from_uci("e2e4"))
    session.start_robot(chess.Move.from_uci("d7d5"))
    assert isinstance(session.articulated, ArticulatedRun)
    gripped = False
    animating = False
    while session.sim.active:
        session.tick(.15)
        joints = session.arm_pose.joints
        assert all(lo <= value <= hi for value, (lo, hi) in zip(joints, LIMITS))
        assert session.arm_pose.tcp == pytest.approx(session.sim.position, abs=2.)
        phase = session.sim.next_step
        if phase and phase.kind in ("pick", "place") and session.sim.grip_progress:
            assert 0 < joints[-1] < session.arm_model.grip_angle(2*session.sim.profile.radii[0])
            assert bool(session.sim.held) == (phase.kind == "place")
            animating = True
        else:
            assert bool(joints[-1]) == bool(session.sim.held)
        gripped |= bool(session.sim.held)
    assert gripped
    assert animating
    assert session.game.board.peek().uci() == "d7d5"


def test_far_mount_aborts_before_any_motion():
    profile = replace(MotionProfile(), arm_origin=(-1200, 0, 0))
    with pytest.raises(MotionError, match="portata"):
        Session(profile=profile)
    # Lo stesso profilo resta utilizzabile per la geometria cartesiana indipendente.
    assert Simulator(chess.Board(), profile).scene == chess.Board().piece_map()
