from dataclasses import replace
from math import cos, dist, pi, sin

import chess
import numpy as np
import pytest

from robochess.articulated import ArticulatedRun, obstacle_check
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel
from robochess.motion import transfer_plan
from robochess.robotics.overhead import camera_candidates, camera_visibility, profile
from robochess.session import Session


@pytest.mark.parametrize("yaw", [0., pi/3, -pi/4])
def test_overhead_rigid_transform_ik_and_gravity(yaw):
    p = replace(profile(), arm_yaw_deg=float(np.degrees(yaw)))
    model = ArmModel.from_profile(p)
    joints = (.4, .3, .8, -1.1, .65, .4)
    source = ArmModel((0., 0., 0.)).forward(joints)
    matrix = np.array(((cos(yaw), sin(yaw), 0), (sin(yaw), -cos(yaw), 0), (0, 0, -1)))
    assert np.linalg.det(matrix) == pytest.approx(1.)
    pose = model.forward(joints)
    np.testing.assert_allclose(pose.origins, np.array(source.origins) @ matrix.T + p.arm_origin)
    np.testing.assert_allclose(pose.jaws, np.array(source.jaws) @ matrix.T + p.arm_origin)
    assert np.allclose(model.to_local(pose.tcp), source.tcp)
    assert pose.tilt == pytest.approx(0.)
    assert model.to_local((p.arm_origin[0], p.arm_origin[1], p.arm_origin[2]-1.)) == (0., 0., 1.)
    assert dist(model.inverse(pose.tcp, pitch_window=0.).tcp, pose.tcp) < 1e-6


def test_overhead_board_home_and_complete_move():
    p = profile()
    assert p.board_mm == 500 and p.square_mm == 55
    assert dist(p.arm_origin[:2], p.square_xyz(chess.A1)[:2]) == pytest.approx(272.236, abs=.01)
    session = Session(profile=p, human_color=None)
    assert session.sim.position == p.home_xyz
    move = chess.Move.from_uci("e2e4")
    session.start_robot(move)
    while session.active:
        session.tick(2)
    assert not session.fault
    assert session.game.board.peek() == move
    assert len(session.confirmed.records) == 32


def test_ceiling_rejects_segments_and_desktop_plan():
    p = profile()
    m = ArmModel.from_profile(p)
    clear = obstacle_check(p, {})
    assert clear(m.inverse(p.home_xyz, is_clear=clear))
    # TCP e segmenti sopra il piano della traversa.
    pose = m.forward((0., pi/2, 2.5, .2, 0., 0.))
    assert not clear(pose)
    desktop = Session()
    plan = transfer_plan(MotionProfile(), desktop.sim.position, desktop.sim.inventory, (("e2","e4"),))
    with pytest.raises(MotionError, match="configurazione"):
        ArticulatedRun(p, plan, m.inverse(p.home_xyz))


def test_camera_candidates_measure_corner_occlusion():
    p = profile()
    model = ArmModel.from_profile(p)
    parked = model.inverse(p.home_xyz)
    results = [camera_visibility(p, parked, camera) for camera in camera_candidates(p)]
    assert all(set(corners) == {"a1", "a8", "h1", "h8"} for corners in results)
    assert max(sum(corners.values()) for corners in results) == 4
