from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from gzip import decompress
from hashlib import sha256
import os
from pathlib import Path
import re
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.geometry import MotionError, MotionProfile
from robochess.gui import MainWindow
from robochess.kinematics import ArmModel
from robochess.robotics.hybrid import (HYBRID, PRINTED, collision_boxes, diagonal_collision_checker,
                                      mount_heights, nominal_profile, oriented_steel, phase1, scene_triangles)
from robochess.robotics.hybrid_controls import edited_profile, values
from robochess.robotics.overhead import OverheadArmModel, camera_candidates
from robochess.robotics.web import RobotWebView
from robochess.viewport import bench_mesh
from robochess.virtual_camera import VirtualCamera


DISPLAY = (False, True)


def test_p01_step_scene_and_suspended_coordinates():
    profile = nominal_profile()
    root = Path(__file__).resolve().parents[1]
    source = root / "hardware/overhead/hybrid/step/PRELIMINARE_assieme_hybrid.step"
    assert phase1()["step_sha256"] == sha256(source.read_bytes()).hexdigest()
    assert len(phase1()["parts"]) == len(scene_triangles(profile)) == 72
    _, _, extents, labels = bench_mesh(profile)
    assert tuple(np.ptp(extents, axis=0)) == pytest.approx((840., 918., 718.))
    assert len({name for name, _ in labels} & set(profile.deposit_sites)) == 30
    assert profile.arm_origin == (250., 250., 566.5)
    assert profile.home_xyz == (250., 100., 250.)
    assert tuple(profile.site_xyz(site) for site in ("C0", "C14", "C15", "C29")) == pytest.approx(
        np.array(((-20., 172., 75.), (-98., 328., 85.), (520., 172., 75.), (598., 328., 85.))))
    model = ArmModel.from_profile(profile)
    assert isinstance(model, OverheadArmModel)
    assert model.to_world((0., 0., 10.)) == (250., 250., 556.5)
    assert np.allclose(VirtualCamera(profile).position, camera_candidates(profile)[0])


def test_plate_relocation_and_oriented_diagonal_envelopes():
    profile = nominal_profile()
    assert mount_heights() == (552.5, 557.5, 562.5, 567.5, 572.5, 577.5, 582.5)
    model = oriented_steel()[0]
    assert diagonal_collision_checker()(model.center, model.center, 0.)
    low, high = model.corners().min(axis=0), model.corners().max(axis=0)
    unused_corner = (float(low[0]+5), float(model.center[1]), float(high[2]-5))
    assert not diagonal_collision_checker()(unused_corner, unused_corner, 0.)
    assert profile.supports((-20., 172., 75.), 15.) == [75.]
    assert profile.supports((-20., 175., 75.), 15.) == [77.]

    fields = values(profile, DISPLAY)
    fields.update(height="582,5", camera_support=False, left_x=-24., camera_x=251.)
    adjusted, display = edited_profile(profile, DISPLAY, fields)
    assert display == DISPLAY
    assert adjusted.arm_origin == (250., 250., 581.5)
    assert adjusted.site_xyz("C10") == pytest.approx((-102., 172., 85.))
    assert camera_candidates(adjusted)[0] == (251., -300., 667.5)
    steel, stands = collision_boxes(adjusted)
    assert len(scene_triangles(adjusted)) == 65  # three camera parts and four zero-thickness shims
    assert len(stands) == 12
    plate = next(box for box in steel if box[0][0] == 150. and box[0][1] == 155.)
    assert np.asarray(plate) == pytest.approx(np.array(((150., 155., 582.5), (350., 345., 590.5))), abs=.01)
    with pytest.raises(ValueError, match="passi di 5"):
        edited_profile(profile, DISPLAY, {**fields, "height": 581.})
    with pytest.raises(MotionError, match="interseca"):
        edited_profile(profile, DISPLAY, {**fields, "board_x": 52.5, "left_x": -20.})


def test_hybrid_qt_profiles_persist_without_reusing_calibration(tmp_path):
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "preferences.json"
    window = MainWindow(preferences=path, verify_engine=False)
    desktop = window.session.sim.profile
    try:
        window.switch_robot_configuration("OVERHEAD_PRINTED")
        window.apply_profile(replace(window.session.sim.profile, arm_origin=(250., 250., 590.)))
        printed = window.session.sim.profile
        window.robot_configuration.setCurrentIndex(window.robot_configuration.findData(HYBRID))
        assert window.robot_configuration.count() == 3 and not window.hybrid_button.isHidden()
        profile = window.session.sim.profile
        window.apply_profile(replace(profile, yaw_deg=.5, rank_rise_mm=.1))
        window.large_bench.set_planned(((1., 2., 3.),))
        fields = values(window.session.sim.profile, window.hybrid_display)
        fields.update(board_x=59., height=572.5, trajectories=False, envelopes=True)
        window.apply_hybrid_controls(fields)
        configured = window.session.sim.profile
        assert configured.a1 == (59., 57.5, 0.)
        assert configured.yaw_deg == configured.rank_rise_mm == 0.
        assert not window.session.planned and window.large_bench.planned is None
        window.calibrating_robot = True
        with pytest.raises(ValueError, match="calibrazione"):
            window.switch_robot_configuration("DESKTOP")
        with pytest.raises(ValueError, match="calibrazione"):
            window.apply_hybrid_controls({}, reset=True)
        window.calibrating_robot = False
        window.switch_robot_configuration("DESKTOP")
        assert window.session.sim.profile == desktop
        window.switch_robot_configuration(PRINTED)
        assert window.session.sim.profile == printed
        window.switch_robot_configuration(HYBRID)
    finally:
        window.close()
    reopened = MainWindow(preferences=path, verify_engine=False)
    try:
        assert reopened.session.sim.profile == configured
        assert reopened.large_bench.hybrid_display == (True, False)
        assert reopened.robot_profiles[PRINTED] == printed
        reopened.apply_hybrid_controls({}, reset=True)
        assert reopened.session.sim.profile == nominal_profile()
    finally:
        reopened.close()


def test_legacy_overhead_identifier_is_accepted():
    legacy = MotionProfile(configuration=PRINTED, parking_xy=(100., 100.))
    data = asdict(legacy)
    data.pop("hybrid_frame")
    assert MotionProfile.from_mapping(data) == legacy
    assert MotionProfile.from_mapping({**data, "configuration": "OVERHEAD_PRINTED"}) == legacy


def test_hybrid_loopback_applies_same_geometry_and_serves_allowlisted_assets(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "preferences.json", verify_engine=False)
    bridge = window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    opener = build_opener(ProxyHandler({}))
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            def fetch(path="", form=None):
                def request():
                    data = None if form is None else urlencode(form).encode()
                    request = Request(bridge.url + path, data=data, headers={"Origin": bridge.url.rstrip("/"),
                                                                           "Accept-Encoding": "gzip"})
                    try:
                        with opener.open(request, timeout=9) as reply:
                            payload = b"".join(iter(lambda: reply.read(8192), b""))
                            if reply.headers.get("Content-Encoding") == "gzip":
                                payload = decompress(payload)
                            return reply.status, payload
                    except HTTPError as error:
                        return error.code, error.read()
                future = pool.submit(request)
                until = monotonic() + 10
                while not future.done() and monotonic() < until:
                    app.processEvents()
                    sleep(.005)
                return future.result(timeout=1)

            status, html = fetch()
            token = re.search(rb'name="token" value="([^"]+)"', html)[1].decode()
            assert status == 200 and b"Full 3D Printed" in html and HYBRID.encode() in html
            status, html = fetch(form={"mode": HYBRID, "token": token})
            assert status == 200 and b"Pianta Hybrid attiva" in html and b"0/4 angoli liberi" in html
            fields = values(window.session.sim.profile, DISPLAY)
            form = {key: ("1" if value is True else value) for key,value in fields.items() if value is not False}
            form.update(height="577,5", left_y=173, camera_y=-260, hybrid="apply", token=token)
            status, html = fetch(form=form)
            assert status == 200 and b"577,5 mm" in html
            assert window.hardware.read() == window.session.sim.profile
            assert window.session.sim.profile.arm_origin[2] == 576.5
            assert window.session.sim.profile.capture_origin[1] == 173.
            assert fetch("ibrido/struttura")[0] == 200
            code, assembly = fetch("ibrido/assieme")
            assert code == 200 and sha256(assembly).hexdigest() == phase1()["step_sha256"]
            assert fetch("ibrido/non-autorizzato")[0] == 404
            window.calibrating_robot = True
            assert fetch(form={"mode": "DESKTOP", "token": token})[0] == 409
            assert fetch(form={"hybrid": "reset", "token": token})[0] == 409
            window.calibrating_robot = False
            assert fetch(form={"hybrid": "reset", "token": token})[0] == 200
            assert window.session.sim.profile == nominal_profile()
    finally:
        window.close()
