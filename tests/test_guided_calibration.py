from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from gzip import decompress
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

from robochess import protocol
from robochess.geometry import MotionError, MotionProfile
from robochess.gui import MainWindow
from robochess.guided_calibration import (CENTERS, CORNERS, REFERENCE_HEIGHT_MM, GuidedCalibration,
                                         Measurement, estimate_board)
from robochess.robot_diagnostics import RobotDiagnostics
from robochess.robotics.hybrid import HYBRID, PRINTED, nominal_profile
from robochess.robotics.lateral import lateral_profile
from robochess.robotics.overhead import profile as overhead_profile
from robochess.robotics.web import RobotWebView
from robochess.teach import PoseKey, TeachController


def build(directory, profile=None):
    diagnostics = RobotDiagnostics(lambda: teach.robot.arm_pose, wait=lambda _: None)
    teach = TeachController(directory / "teach", emulated_feedback=lambda: diagnostics.read(emulated_only=True))
    teach.bind(profile or MotionProfile())
    return GuidedCalibration(directory / "calibration", teach, diagnostics.connect), diagnostics


def finish(robot):
    for _ in range(600):
        if not robot.busy:
            return
        robot.tick(.05)
    pytest.fail("Movimento virtuale non terminato")


def enter_references(wizard):
    for action in ("start", "next", "confirm", "next", "confirm", "next"):
        wizard.dispatch(action, {})
    assert wizard.draft.step == 3


def capture_stage(wizard):
    for site in wizard.step_sites():
        wizard.dispatch("static", {"site": site})
        wizard.dispatch("record", {"site": site})
    wizard.dispatch("next", {})


@pytest.mark.parametrize("profile_factory", (MotionProfile, overhead_profile, nominal_profile, lateral_profile))
def test_virtual_reference_workflow_generates_candidates_from_emulator(tmp_path, profile_factory):
    profile = profile_factory()
    wizard, diagnostics = build(tmp_path, profile)
    enter_references(wizard)
    assert diagnostics.connection == "Collegato"
    with pytest.raises(MotionError, match="Riferimenti mancanti"):
        wizard.dispatch("next", {})
    with pytest.raises(MotionError, match="troppo distante"):
        wizard.dispatch("record", {"site": "h8"})
    assert not wizard.draft.recorded
    wizard.dispatch("references", {"corners": "a1 h1 a8 h8", "centers": "d4 e5"})
    capture_stage(wizard)
    capture_stage(wizard)
    wizard.dispatch("fit", {})
    state = wizard.snapshot()
    board = [row for row in state["rows"] if row["site"] in chess.SQUARE_NAMES]
    assert len(board) == 64 and len(state["rows"]) == 96
    assert sum(row["source"] == "registrata" for row in board) == 6
    assert sum(row["source"] == "calcolata" for row in board) == 58
    assert not any(row["check"] == "" for row in state["rows"])
    assert state["fit"]["square_mm"] == pytest.approx(profile.square_mm)
    assert state["fit"]["rms_mm"] < 1e-6
    assert state["report"]["unrecorded_deposits"] == list(profile.deposit_sites)
    assert not wizard.teach.draft.poses
    for _ in range(3):
        wizard.dispatch("next", {})
    assert wizard.draft.step == 8
    wizard.dispatch("static", {"site": "C0"})
    assert wizard.teach.robot.arm_pose.tcp == pytest.approx(wizard.nominal("C0"))
    if profile.configuration == PRINTED:
        with pytest.raises(MotionError, match="portata"):
            wizard.dispatch("static", {"site": "C29"})
        assert "C29" in wizard.snapshot()["report"]["invalid"]
    else:
        wizard.dispatch("static", {"site": "C29"})
        assert wizard.teach.robot.arm_pose.tcp == pytest.approx(wizard.nominal("C29"))


def test_fit_reconstructs_pose_and_rejects_bad_geometry():
    nominal = MotionProfile()
    rotated = replace(nominal, a1=(20., 19., 2.), yaw_deg=2., file_rise_mm=.2, rank_rise_mm=-.1)
    references = {}
    for site in (*CORNERS, *CENTERS):
        x, y, z = rotated.site_xyz(site)
        references[site] = Measurement((x, y, z+REFERENCE_HEIGHT_MM), (0.,)*6)
    result = estimate_board(nominal, references)
    assert result.board.site_xyz("g7") == pytest.approx(rotated.site_xyz("g7"))
    assert result.board.yaw_deg == pytest.approx(2.)
    x, y, z = references["e5"].tcp_mm
    incompatible = {**references, "e5": replace(references["e5"], tcp_mm=(x, y, z+12))}
    with pytest.raises(MotionError, match="piano stimato"):
        estimate_board(nominal, incompatible)
    with pytest.raises(MotionError, match="scala"):
        estimate_board(nominal, {site: replace(sample, tcp_mm=tuple(value*1.25 for value in sample.tcp_mm))
                                 for site, sample in references.items()})


def test_restoring_progress_is_isolated_and_requires_confirmation(tmp_path):
    wizard, diagnostics = build(tmp_path)
    enter_references(wizard)
    with pytest.raises(MotionError, match="quadrante"):
        wizard.dispatch("references", {"corners": "a1 a2 a8 h8"})
    wizard.dispatch("references", {"centers": "c3,f6,d4"})
    wizard.dispatch("static", {"site": "a1"})
    wizard.dispatch("record", {"site": "a1"})
    wizard.dispatch("save-progress", {})
    progress = wizard.folder / "progresso.json"
    old_pose = wizard.draft.recorded["a1"]
    assert progress.is_file()
    wizard.dispatch("static", {"site": "h1"})
    wizard.dispatch("record", {"site": "h1"})
    with pytest.raises(MotionError, match="sostituzione"):
        wizard.dispatch("resume", {})
    wizard.dispatch("resume", {"replace": "1"})
    assert wizard.draft.recorded == {"a1": old_pose}

    reopened, _ = build(tmp_path)
    reopened.dispatch("resume", {})
    assert reopened.draft.step == 3 and reopened.draft.centers == ("c3", "f6", "d4")
    assert reopened.draft.recorded["a1"] == old_pose
    reopened.teach.bind(overhead_profile())
    with pytest.raises(MotionError, match="Nessun progresso"):
        reopened.dispatch("resume", {})
    assert reopened.draft.recorded == {}
    reopened.teach.bind(replace(MotionProfile(), yaw_deg=.5))
    with pytest.raises(MotionError, match="geometria"):
        reopened.dispatch("resume", {})
    assert progress.is_file()
    reopened.teach.bind(MotionProfile())
    reopened.dispatch("resume", {})
    assert reopened.draft.recorded["a1"] == old_pose
    diagnostics.dispatch("disconnect", {})
    with pytest.raises(MotionError, match="Collega"):
        wizard.dispatch("record", {"site": "h1"})


def test_individual_correction_deposit_home_and_review(tmp_path, monkeypatch):
    wizard, _ = build(tmp_path)
    enter_references(wizard)
    capture_stage(wizard)
    capture_stage(wizard)
    wizard.dispatch("fit", {})
    wizard.dispatch("next", {})
    robot = wizard.teach.robot
    wizard.dispatch("verify", {"site": "c4"})
    row = next(row for row in wizard.rows() if row["site"] == "c4")
    assert row["source"] == "calcolata" and row["check"] == "" and not robot.busy
    with monkeypatch.context() as patch:
        def blocked(*targets):
            raise MotionError("Collisione virtuale del percorso")

        patch.setattr(robot, "plan_cartesian", blocked)
        with pytest.raises(MotionError, match="Collisione"):
            wizard.dispatch("verify", {"site": "b4"})
    assert "b4" in wizard.snapshot()["report"]["invalid"]
    wizard.dispatch("next", {})
    wizard.dispatch("static", {"site": "c4"})
    wizard.dispatch("xyz:x:+", {"mm": "2"})
    finish(robot)
    wizard.dispatch("correct", {"site": "c4"})
    corrected = wizard.draft.corrected["c4"]
    assert corrected.tcp_mm[0] == pytest.approx(wizard.profile.site_xyz("c4")[0]+2)
    assert "c4" not in wizard.draft.checks
    with pytest.raises(MotionError, match="Conferma"):
        wizard.dispatch("correct", {"site": "c4"})
    wizard.dispatch("correct", {"site": "c4", "replace": "1"})
    wizard.dispatch("next", {})
    wizard.dispatch("static", {"site": "C0"})
    wizard.dispatch("correct", {"site": "C0"})
    assert "C0" not in wizard.snapshot()["report"]["unrecorded_deposits"]
    assert "C29" in wizard.snapshot()["report"]["unrecorded_deposits"]
    wizard.dispatch("next", {})
    wizard.dispatch("static", {"site": "home"})
    wizard.dispatch("record", {"site": "home"})
    wizard.dispatch("static", {"site": "parking"})
    wizard.dispatch("record", {"site": "parking"})
    wizard.dispatch("next", {})
    with pytest.raises(MotionError, match="Salva"):
        wizard.dispatch("next", {})
    wizard.dispatch("save-profile", {})
    wizard.dispatch("save-profile", {})
    wizard.dispatch("next", {})
    exported = wizard.mapping(calibrated=True)
    files = list(wizard.folder.glob("profilo-*.json"))
    assert len(files) == 2 and wizard.draft.step == 11
    assert json.loads(files[0].read_text(encoding="utf-8"))["fit"] is not None
    assert exported["source"] == "virtual" and exported["physical_calibrated"] is False
    assert len(exported["positions"]) == 96 and exported["report"]["precision"]["robot_repeatability_mm"] is None
    assert PoseKey("c4", "approach") not in wizard.teach.draft.poses


def test_guided_qt_and_loopback_share_state_and_export(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    monkeypatch.setattr(protocol.serial, "Serial", lambda *a, **k: pytest.fail("Apertura seriale reale"))
    bridge = window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    opener = build_opener(ProxyHandler({}))
    try:
        window.open_guided_calibration()
        dialog = window.guided_dialog
        dialog.controls["start"].click()
        assert "1/12" in dialog.step_label.text()
        assert window.robot_diagnostics.mode == "emulator"
        with ThreadPoolExecutor(max_workers=1) as pool:
            def fetch(path="calibrazione", form=None):
                def request():
                    data = None if form is None else urlencode(form).encode()
                    headers = {"Origin": bridge.url.rstrip("/"), "Accept-Encoding": "gzip"}
                    try:
                        with opener.open(Request(bridge.url + path, data=data, headers=headers), timeout=10) as reply:
                            body = b"".join(iter(lambda: reply.read(8192), b""))
                            if reply.headers.get("Content-Encoding") == "gzip":
                                body = decompress(body)
                            return reply.status, body
                    except HTTPError as error:
                        return error.code, error.read()
                future = pool.submit(request)
                until = monotonic()+11
                while not future.done() and monotonic() < until:
                    app.processEvents()
                    sleep(.005)
                return future.result(timeout=1)

            status, html = fetch()
            assert status == 200 and b"1/12" in html
            token = re.search(rb'name="token" value="([^"]+)"', html)[1].decode()
            signature = re.search(rb'name="signature" value="([^"]+)"', html)[1].decode()
            form = dict(token=token, signature=signature)
            for action in ("next", "confirm", "next", "confirm", "next"):
                assert fetch(form={**form, "action": action})[0] == 200
            dialog.refresh()
            assert "4/12" in dialog.step_label.text()
            assert dialog.squares["a1"].isEnabled() and not dialog.squares["c4"].isEnabled()
            dialog.controls["static"].click()
            assert fetch(form={**form, "action": "record", "site": "a1"})[0] == 200
            dialog.refresh()
            assert dialog.squares["a1"].text() == "a1 R"
            status, payload = fetch(f"calibrazione/export?token={token}")
            assert status == 200 and json.loads(payload)["recorded"]["a1"]["joints_rad"]
            status, html = fetch(form={**form, "action": "configuration", "configuration": HYBRID})
            assert status == 200 and HYBRID.encode() in html
            assert fetch(form={**form, "action": "start"})[0] == 409
            dialog.refresh()
            assert dialog.mode.currentData() == HYBRID and not window.guided.draft.recorded
    finally:
        window.close()
