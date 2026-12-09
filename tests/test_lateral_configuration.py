from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import os
import re
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.articulated import BASE_HIGH, BASE_LOW
from robochess.geometry import MotionError, MotionProfile
from robochess.gui import MainWindow
from robochess.inventory import PhysicalInventory, move_candidates
from robochess.reachability import _mount_clear, bench_dimensions
from robochess.robotics.hybrid import HYBRID, LATERAL, PRINTED
from robochess.robotics.lateral import lateral_profile
from robochess.robotics.web import RobotWebView
from robochess.teach import PoseKey
from robochess.viewport import bench_mesh
from robochess.virtual_camera import VirtualCamera


def test_nominal_lateral_dimensions_and_geometry():
    profile = lateral_profile()
    assert profile.configuration == LATERAL and not profile.is_overhead
    assert MotionProfile.from_mapping(asdict(profile)) == profile
    assert profile.board_mm == 500 and 8*profile.square_mm == 440
    assert profile.site_xyz("a1") == (57.5, 57.5, 0.)
    assert profile.site_xyz("h8") == (442.5, 442.5, 0.)
    assert profile.arm_origin == pytest.approx((550, 250, -17))
    assert profile.arm_origin[2] + profile.arm.base_height + BASE_LOW[2] == pytest.approx(profile.table_z)
    assert profile.arm_origin[0] - BASE_HIGH[0] > 500 + profile.clearance_mm
    assert profile.arm_yaw_deg == 180
    # DESKTOP-004E: the king grip moved to 60 mm, so the cruise rose from 135 to 158 mm.
    assert profile.home_xyz == (400, 250, 158)
    assert profile.grip_heights[chess.KING-1] == 60.
    assert profile.heights[chess.KING-1] == 95. and profile.radii[chess.KING-1] == 15.
    assert profile.piece_masses_g is None
    assert profile.tray_columns == 3 and profile.tray_pitch_mm == 40
    assert profile.site_xyz("C0") == (530, 320, -9)
    assert profile.site_xyz("C14") == (610, 480, -9)
    assert profile.site_xyz("C15") == (530, 180, -9)
    assert profile.site_xyz("C29") == (610, 20, -9)
    assert _mount_clear(profile) and bench_dimensions(profile) == (630., 500.)
    with pytest.raises(MotionError, match="interseca"):
        lateral_profile(25., 0.)
    labels = {name for name, _ in bench_mesh(profile)[-1]}
    assert {"Bianchi", "Neri"} <= labels
    camera = VirtualCamera(profile)
    assert tuple(camera.position) == (250., 250., 800.)
    assert camera.slots()["C0"].center[1] < camera.slots()["C15"].center[1]


def test_lateral_capture_goes_to_deposit_of_its_color():
    profile = lateral_profile()
    initial = chess.Board()
    assert len(PhysicalInventory.initial(initial, profile).records) == 32
    for history, uci, color in ((("e2e4", "d7d5"), "e4d5", chess.BLACK),
                                (("e2e4", "d7d5", "a2a3"), "d5e4", chess.WHITE)):
        board = chess.Board()
        for move in history:
            board.push_uci(move)
        stock = PhysicalInventory.initial(board, profile)
        plan, final = next(move_candidates(board, chess.Move.from_uci(uci), stock, profile))
        captured = final.at(plan[0].target)
        assert captured.piece.color == color
        assert plan[0].target in profile.deposit_sites_for_color(color)
        board.push_uci(uci)
        restored = PhysicalInventory.initial(board, profile)
        assert sum(piece.site in profile.deposit_sites_for_color(color) for piece in restored.records) == 1
        assert len(restored.records) == 32


def test_simulator_hardware_web_and_saved_profiles_are_synchronized(tmp_path):
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "settings.json"
    window = MainWindow(preferences=path, verify_engine=False)
    bridge = window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    opener = build_opener(ProxyHandler({}))
    try:
        hardware = window.robot_configuration
        simulator = window.simulator_configuration
        assert [simulator.itemData(i) for i in range(simulator.count())] == ["DESKTOP", LATERAL, PRINTED, HYBRID]
        assert simulator.currentData() == hardware.currentData() == "DESKTOP"
        window.bind_teach()
        window.teach.dispatch("record", {"site": "d4"})
        desktop = window.session.sim.profile
        simulator.setCurrentIndex(simulator.findData(LATERAL))
        assert simulator.currentData() == hardware.currentData() == LATERAL
        profile = window.session.sim.profile
        assert profile == lateral_profile()
        assert window.large_bench.session is window.session
        assert window.hardware.active is profile and window.hardware.read() == profile
        assert not window.hardware.preset.isEnabled() and window.hardware.preset.currentIndex() == 0
        assert window.session.arm_pose.tcp == pytest.approx(profile.home_xyz)
        assert not window.bind_teach().sim.inventory and not window.teach.draft.poses
        assert window.guided_state()["configuration"] == LATERAL
        masses = (16., 21., 24., 26., 31., 36.)
        window.hardware.fields["piece_masses_g"].set(masses)
        assert window.hardware.read().piece_masses_g == masses
        window.hardware.set_profile(profile)
        robot = window.teach.robot
        robot.cartesian((400., 250., 140.))
        assert robot.busy
        window.timer.stop()
        simulator.setCurrentIndex(simulator.findData(HYBRID))
        assert simulator.currentData() == hardware.currentData() == LATERAL

        with ThreadPoolExecutor(max_workers=1) as pool:
            def fetch(form=None):
                def request():
                    packet = None if form is None else urlencode(form).encode()
                    headers = {"Origin": bridge.url.rstrip("/")}
                    try:
                        with opener.open(Request(bridge.url, data=packet, headers=headers), timeout=10) as reply:
                            return reply.status, b"".join(iter(lambda: reply.read(8192), b""))
                    except HTTPError as error:
                        return error.code, error.read()
                future = pool.submit(request)
                until = monotonic()+11
                while not future.done() and monotonic() < until:
                    app.processEvents()
                    sleep(.005)
                return future.result(timeout=1)

            status, html = fetch()
            assert status == 200 and b"Attiva: DESKTOP_LATERAL_500" in html
            token = re.search(rb'name="token" value="([^"]+)"', html)[1].decode()
            assert fetch(dict(token=token, mode=HYBRID))[0] == 409
            robot.stop()
            assert fetch(dict(token=token, mode=HYBRID))[0] == 200
            assert simulator.currentData() == hardware.currentData() == HYBRID
            assert window.large_bench.session.sim.profile.hybrid_frame is not None
            assert fetch(dict(token=token, mode="DESKTOP"))[0] == 200
            assert window.session.sim.profile == desktop
            window.bind_teach()
            assert PoseKey("d4", "approach") in window.teach.draft.poses
            window.apply_profile(replace(desktop, arm_yaw_deg=.5))
            hardware.setCurrentIndex(hardware.findData(LATERAL))
            assert simulator.currentData() == hardware.currentData() == LATERAL
    finally:
        window.close()
    reopened = MainWindow(preferences=path, verify_engine=False)
    try:
        assert reopened.session.sim.profile == lateral_profile()
        assert reopened.simulator_configuration.currentData() == LATERAL
        assert reopened.robot_profiles["DESKTOP"].arm_yaw_deg == .5
    finally:
        reopened.close()
