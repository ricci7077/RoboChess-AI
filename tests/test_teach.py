from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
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

from robochess.geometry import MotionError, MotionProfile
from robochess.gui import MainWindow
from robochess.robotics.hybrid import HYBRID, PRINTED, nominal_profile
from robochess.robotics.overhead import profile as overhead_profile
from robochess.robotics.web import RobotWebView
from robochess.teach import PoseKey, TeachController


def finish(robot):
    for _ in range(600):
        if not robot.busy:
            return
        robot.tick(.05)
    pytest.fail("Movimento virtuale non terminato")


@pytest.mark.parametrize("profile_factory", (MotionProfile, overhead_profile, nominal_profile))
def test_virtual_teach_jog_record_preview_and_play(profile_factory, tmp_path):
    controller = TeachController(tmp_path)
    profile = profile_factory()
    robot = controller.bind(profile)
    assert len(chess.SQUARE_NAMES) + len(profile.deposit_sites) + 2 == 96
    for site in ("a1", "h8", "C0", "C14", "C15", "C29", "home", "parking"):
        controller.dispatch("select", {"site": site})
    controller.dispatch("record", {})
    parked = controller.draft.poses[controller.key]
    assert parked.key == PoseKey("parking", "reference")
    assert parked.source == "virtual" and parked.configuration == profile.configuration
    controller.dispatch("queue", {})

    controller.dispatch("xyz:z:+", {"mm": "3,5"})
    assert robot.busy
    finish(robot)
    assert robot.arm_pose.tcp == pytest.approx((parked.xyz_mm[0], parked.xyz_mm[1], parked.xyz_mm[2]+3.5))
    controller.dispatch("joint:4:+", {"deg": 3})
    finish(robot)
    controller.dispatch("close", {})
    finish(robot)
    controller.dispatch("record", {"site": "d4", "stage": "grasp", "piece": "n"})
    closed = controller.draft.poses[controller.key]
    assert closed.opening_mm < parked.opening_mm
    assert closed.jaw_axis != parked.jaw_axis
    controller.dispatch("queue", {})
    controller.dispatch("open", {})
    finish(robot)
    opening = controller.snapshot()["pose"]["opening_mm"]
    assert opening == pytest.approx(parked.opening_mm)
    before = robot.arm_pose
    assert "2 pose" in controller.dispatch("preview", {})
    assert robot.arm_pose == before and not robot.busy and len(robot.planned) > 2
    controller.dispatch("play", {})
    finish(robot)
    assert robot.arm_pose.joints == closed.joints_rad
    controller.dispatch("recall", {"site": "parking"})
    finish(robot)
    assert robot.arm_pose.joints == parked.joints_rad
    controller.dispatch("update", {"site": "d4", "stage": "grasp", "piece": "n"})
    assert controller.draft.poses[closed.key].joints_rad == parked.joints_rad
    controller.dispatch("delete", {})
    assert closed.key not in controller.draft.poses and controller.queue == [parked.key]


def test_hybrid_reference_lifts_before_traversing_away_from_contact(tmp_path):
    profile = nominal_profile()
    controller = TeachController(tmp_path)
    robot = controller.bind(profile)
    controller.dispatch("contact", {"site": "d4", "stage": "grasp", "piece": "n"})
    assert max(p[2] for p in robot.planned) == pytest.approx(profile.safe_z)
    finish(robot)
    assert robot.arm_pose.tcp == pytest.approx(profile.grip_target("d4", chess.KNIGHT))
    controller.dispatch("reference", {"site": "parking"})
    assert robot.planned[0] == pytest.approx(profile.grip_target("d4", chess.KNIGHT))
    assert robot.planned[-1] == pytest.approx(profile.home_xyz)
    finish(robot)
    assert robot.arm_pose.tcp == pytest.approx(profile.home_xyz)


def test_profiles_are_independent_and_import_is_atomic(tmp_path):
    controller = TeachController(tmp_path)
    desktop = MotionProfile()
    printed = overhead_profile()
    controller.bind(desktop)
    controller.dispatch("record", {"site": "home"})
    controller.dispatch("save", {})
    desktop_json = controller.export()
    controller.bind(printed)
    assert not controller.draft.poses
    with pytest.raises(MotionError, match="altra configurazione"):
        controller.import_profile(desktop_json)
    controller.dispatch("record", {"site": "C29", "stage": "release", "piece": "k"})
    controller.dispatch("save", {})
    printed_json = controller.export()
    data = json.loads(printed_json)
    data["configuration"] = data["poses"][0]["configuration"] = "OVERHEAD_PRINTED"
    controller.import_profile(json.dumps(data))
    assert controller.export() == printed_json and controller.profile.configuration == PRINTED

    for field, value in (("source", "measured"), ("xyz_mm", [0, 0, 0]), ("joints_rad", [99]*6)):
        corrupt = json.loads(printed_json)
        corrupt["poses"][0][field] = value
        with pytest.raises(MotionError):
            controller.import_profile(json.dumps(corrupt))
        assert controller.export() == printed_json
    controller.bind(nominal_profile())
    assert not controller.draft.poses
    controller.bind(desktop)
    assert controller.export() == desktop_json
    controller.bind(replace(desktop, yaw_deg=.5))
    assert not controller.draft.poses
    with pytest.raises(MotionError, match="geometria"):
        controller.dispatch("load", {})
    reopened = TeachController(tmp_path)
    reopened.bind(desktop)
    reopened.dispatch("load", {})
    assert reopened.export() == desktop_json


def test_geometric_limits_reject_without_moving_or_recording(tmp_path):
    controller = TeachController(tmp_path)
    robot = controller.bind(nominal_profile())
    initial = robot.arm_pose
    with pytest.raises(MotionError, match="limiti articolari"):
        controller.dispatch("joint:5:-", {})
    with pytest.raises(MotionError):
        robot.cartesian((initial.tcp[0], initial.tcp[1], -10.))
    assert robot.arm_pose == initial and not robot.busy and not controller.draft.poses
    collision = robot.model.inverse((250., 250., 0.))
    robot.sim.profile.check_bounds(collision.tcp)
    assert not robot.clear(collision)
    with pytest.raises(MotionError, match="ollisione"):
        robot.joint_routes([collision.joints])
    assert robot.arm_pose == initial and not robot.busy
    robot.arm_pose = collision
    with pytest.raises(MotionError, match="collisione"):
        controller.dispatch("record", {})
    assert not controller.draft.poses


def test_qt_and_loopback_share_teaching_and_protect_configuration(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    bridge = window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    opener = build_opener(ProxyHandler({}))
    try:
        window.open_teach()
        dialog = window.teach_dialog
        dialog.squares["e4"].click()
        dialog.actions["record"].click()
        assert "e4 ✓" == dialog.squares["e4"].text()
        assert "1/96" in dialog.coverage.text()

        with ThreadPoolExecutor(max_workers=1) as pool:
            def fetch(path="teach", form=None, origin=None):
                def request():
                    data = None if form is None else urlencode(form).encode()
                    headers = {"Origin": origin or bridge.url.rstrip("/")}
                    try:
                        with opener.open(Request(bridge.url + path, data=data, headers=headers), timeout=10) as reply:
                            return reply.status, b"".join(iter(lambda: reply.read(8192), b""))
                    except HTTPError as error:
                        return error.code, error.read()
                future = pool.submit(request)
                until = monotonic() + 11
                while not future.done() and monotonic() < until:
                    app.processEvents()
                    sleep(.005)
                return future.result(timeout=1)

            status, html = fetch()
            assert status == 200 and b"1/96" in html and "e4 ✓".encode() in html
            token = re.search(rb'name="token" value="([^"]+)"', html)[1].decode()
            signature = re.search(rb'name="signature" value="([^"]+)"', html)[1].decode()
            form = dict(token=token, signature=signature, site="e4", stage="approach", piece="")
            assert fetch(form={**form, "action": "preview"}, origin="https://invalid.example")[0] == 403
            status, html = fetch(form={**form, "action": "preview"})
            assert status == 200 and b"Proiezione XZ" in html
            assert window.teach.robot.planned
            status, exported = fetch(f"teach/export?token={token}")
            assert status == 200 and json.loads(exported)["poses"][0]["key"]["site"] == "e4"
            assert fetch(form={**form, "action": "delete"})[0] == 200
            dialog.refresh()
            assert dialog.squares["e4"].text() == "e4"
            assert fetch(form={**form, "action": "import", "payload": exported.decode()})[0] == 200
            assert fetch(form={**form, "action": "xyz:z:+", "mm": "30"})[0] == 200
            assert window.teach.robot.busy
            with pytest.raises(ValueError, match="Teach & Playback"):
                window.switch_robot_configuration(HYBRID)
            assert fetch(form={**form, "action": "stop"})[0] == 200
            window.switch_robot_configuration(HYBRID)
            assert fetch(form={**form, "action": "record"})[0] == 409
            status, html = fetch()
            assert status == 200 and b"0/96" in html and HYBRID.encode() in html
    finally:
        window.close()
