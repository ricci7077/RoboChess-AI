from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
import re
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.geometry import MotionError, MotionProfile
from robochess.gui import MainWindow
from robochess import protocol
from robochess.protocol import ArmFault, Feedback
from robochess.robot_diagnostics import DiagnosticEmulator, DiagnosticUsb, RobotDiagnostics, list_ports
from robochess.robotics.hybrid import HYBRID, nominal_profile
from robochess.robotics.overhead import profile as overhead_profile
from robochess.robotics.web import RobotWebView
from robochess.teach import PoseKey, TeachController


def finish(robot):
    for _ in range(600):
        if not robot.busy:
            return
        robot.tick(.05)
    pytest.fail("Movimento virtuale non terminato")


def test_diagnostic_emulator_uses_teach_pose_and_reproduces_faults(tmp_path):
    teach = TeachController(tmp_path)
    robot = teach.bind(MotionProfile())
    elapsed = []
    diagnostics = RobotDiagnostics(lambda: robot.arm_pose, wait=elapsed.append)
    assert diagnostics.snapshot().connection == "Scollegato"
    with pytest.raises(ArmFault, match="Collega"):
        diagnostics.read()
    diagnostics.dispatch("connect", {})
    assert diagnostics.snapshot().connection == "Collegato"
    first = diagnostics.read()
    assert first.xyz_mm == robot.arm_pose.tcp and first.joints_rad == robot.arm_pose.joints
    assert first.voltage == 12 and first.loads == (0,)*6 and all(first.torque_on)
    assert first.tilt_rad == pytest.approx(sum(first.joints_rad[1:4]))
    assert diagnostics.read() == first and not elapsed

    diagnostics.dispatch("read", {"scenario": "delay"})
    assert diagnostics.feedback == first and elapsed == [.12]
    with pytest.raises(TimeoutError, match="Timeout"):
        diagnostics.dispatch("read", {"scenario": "timeout"})
    assert elapsed == [.12, .3]
    assert diagnostics.feedback is None and diagnostics.connection == "Collegato"
    with pytest.raises(ArmFault, match="incompleta"):
        diagnostics.dispatch("read", {"scenario": "partial"})
    assert diagnostics.feedback is None and diagnostics.connection == "Collegato"
    with pytest.raises(ArmFault, match="Perdita simulata"):
        diagnostics.dispatch("read", {"scenario": "loss"})
    assert diagnostics.connection == "Collegamento perso" and diagnostics.feedback is None
    assert "Perdita simulata" in "\n".join(diagnostics.log)
    diagnostics.dispatch("connect", {"scenario": "normal"})
    assert diagnostics.read() == first
    diagnostics.dispatch("disconnect", {})
    assert diagnostics.connection == "Scollegato" and diagnostics.feedback is None


def test_roarm_feedback_decodes_documented_fields_and_rejects_bad_json(tmp_path):
    robot = TeachController(tmp_path).bind(MotionProfile())
    emulator = DiagnosticEmulator(lambda: robot.arm_pose, lambda: "normal")
    frame = emulator.exchange({"T": 105})
    assert frame.endswith(b"\n")
    data = json.loads(frame)
    data.update(tit=-.125, tG=-20, torswitchG=0, v=1210)
    sample = Feedback.decode(json.dumps(data).encode())
    assert sample.loads[-1] == -20 and not sample.torque_on[-1]
    assert sample.tilt_rad == -.125 and sample.voltage == 12.1
    for bad in (b"{", b"[]", b'{"T":1051}', json.dumps({**data, "T": 1051.0}).encode(),
                json.dumps({**data, "g": float("nan")}).encode(), json.dumps({**data, "tit": True}).encode()):
        with pytest.raises(ArmFault):
            Feedback.decode(bad)
    with pytest.raises(PermissionError):
        emulator.exchange({"T": 102})


def test_usb_discovery_permission_allowlist_and_disconnect_use_only_fake_serial(monkeypatch, tmp_path):
    monkeypatch.setattr(list_ports, "comports", lambda: [
        SimpleNamespace(device=port) for port in ("COM13", "COM2", "com2", "/dev/tty0")])
    lazy = TeachController(tmp_path)
    controller = RobotDiagnostics(lambda: lazy.bind(MotionProfile()).arm_pose)
    events = []
    emulate = DiagnosticEmulator(controller.virtual_pose, lambda: "normal")

    class FakeSerial:
        def __init__(self, port, baudrate, timeout, write_timeout):
            assert (port, baudrate, timeout, write_timeout) == (None, 115200, .5, .5)
            events.append("created")
            self.port = port
            self.failed = False

        def open(self):
            assert self.port == "COM2" and self.dtr is self.rts is False
            events.append("opened")

        def reset_input_buffer(self):
            if self.failed:
                raise OSError("Cavo finto scollegato")

        def write(self, data):
            events.append(data)
            return len(data)

        def read_until(self, delimiter, limit):
            assert delimiter == b"\n" and limit > 100
            return emulate.exchange({"T": 105})

        def close(self):
            events.append("closed")

    serial_instances = []

    def factory(*args, **kwargs):
        cable = FakeSerial(*args, **kwargs)
        serial_instances.append(cable)
        return cable

    monkeypatch.setattr(protocol.serial, "Serial", factory)
    controller.dispatch("scan", {"mode": "usb"})
    assert controller.ports == ("COM2", "COM13")
    with pytest.raises(PermissionError, match="predisposto"):
        controller.dispatch("connect", {"port": "COM2", "usb_authorized": "true"})
    with pytest.raises(PermissionError, match="esplicitamente"):
        DiagnosticUsb("COM2")
    assert events == []

    usb = DiagnosticUsb("COM2", authorized=True)
    for cmd in ({"T": 102}, {"T": 210, "cmd": 0}, {"T": 223}, {"T": 105, "extra": 0}, {"T": 105.0}, {}):
        with pytest.raises(PermissionError, match="T105"):
            usb.exchange(cmd)
    assert events == ["created", "opened"]
    assert Feedback.decode(usb.exchange({"T": 105})).voltage == 12
    assert events[-1] == b'{"T":105}\n'
    usb.close()
    assert events[-1] == "closed"

    controller.connect(usb_authorized=True)
    with pytest.raises(ArmFault, match="solo il feedback"):
        controller.read(emulated_only=True)
    assert events[-1] == "opened"
    assert controller.read().voltage == 12
    serial_instances[-1].failed = True
    with pytest.raises(ArmFault, match="scollegato"):
        controller.read()
    assert controller.connection == "Collegamento perso" and controller.feedback is None and events[-1] == "closed"


@pytest.mark.parametrize("profile_factory", (MotionProfile, overhead_profile, nominal_profile))
def test_teaching_uses_fresh_emulated_feedback_and_preserves_virtual_provenance(profile_factory, tmp_path):
    diagnostics = RobotDiagnostics(lambda: teach.robot.arm_pose, wait=lambda _: None)
    teach = TeachController(tmp_path, emulated_feedback=lambda: diagnostics.read(emulated_only=True))
    robot = teach.bind(profile_factory())
    with pytest.raises(MotionError, match="Collega"):
        teach.dispatch("record-feedback", {})
    diagnostics.dispatch("connect", {})
    first = diagnostics.read()
    teach.dispatch("xyz:z:+", {"mm": "3"})
    finish(robot)
    teach.dispatch("record-feedback", {})
    key = PoseKey("a1", "approach")
    pose = teach.draft.poses[key]
    assert pose.xyz_mm == robot.arm_pose.tcp != first.xyz_mm
    assert pose.joints_rad == robot.arm_pose.joints and pose.configuration == teach.profile.configuration
    assert pose.source == "virtual" and pose.capture_method == "roarm-emulator"
    teach.dispatch("save", {})
    teach.dispatch("delete", {})
    teach.dispatch("load", {})
    assert teach.draft.poses[key] == pose
    legacy = json.loads(teach.export())
    legacy["poses"][0].pop("capture_method")
    teach.import_profile(json.dumps(legacy))
    assert teach.draft.poses[key].capture_method == "simulator"
    legacy["poses"][0].update(source="measured")
    with pytest.raises(MotionError, match="Origine"):
        teach.import_profile(json.dumps(legacy))

    diagnostics.dispatch("configure", {"scenario": "partial"})
    stored = teach.draft.poses[key]
    with pytest.raises(MotionError, match="incompleta"):
        teach.dispatch("update-feedback", {})
    assert teach.draft.poses[key] == stored
    teach.emulated_feedback = lambda: replace(first, xyz_mm=(0., 0., 0.))
    with pytest.raises(MotionError, match="incoerente"):
        teach.dispatch("update-feedback", {})
    teach.dispatch("xyz:z:+", {"mm": "3"})
    finish(robot)
    teach.dispatch("recall", {})
    finish(robot)
    assert robot.arm_pose.joints == stored.joints_rad


def test_qt_and_loopback_share_diagnostics_and_teach(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    monkeypatch.setattr(protocol.serial, "Serial", lambda *a, **k: pytest.fail("Apertura seriale reale"))
    bridge = window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    opener = build_opener(ProxyHandler({}))
    try:
        window.open_robot_diagnostics()
        dialog = window.diagnostics_dialog
        dialog.actions["connect"].click()
        dialog.actions["read"].click()
        assert "12.00 V" in dialog.feedback.toPlainText()
        assert "Emulato" in dialog.feedback.toPlainText()

        with ThreadPoolExecutor(max_workers=1) as pool:
            def fetch(path, form=None, origin=None):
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

            status, html = fetch("diagnostica")
            assert status == 200 and b"Ultimo campione T1051" in html
            token = re.search(rb'name="token" value="([^"]+)"', html)[1].decode()
            status, html = fetch("teach")
            signature = re.search(rb'name="signature" value="([^"]+)"', html)[1].decode()
            form = dict(token=token, signature=signature, site="e4", stage="approach", piece="")
            status, html = fetch("teach", {**form, "action": "record-feedback"})
            assert status == 200 and b"registrata da feedback emulato" in html
            window.open_teach()
            assert "registrata da feedback emulato" in window.teach_dialog.selected.text()
            window.switch_robot_configuration(HYBRID, persist=False)
            assert window.robot_diagnostics.feedback is None
            window.teach_dialog.refresh()
            assert "0/96" in window.teach_dialog.coverage.text()

            assert fetch("diagnostica", dict(token=token, action="disconnect"),
                         origin="https://invalid.example")[0] == 403
            assert fetch("diagnostica", dict(token=token, action="read", scenario="loss"))[0] == 409
            dialog.refresh()
            assert "Collegamento perso" in dialog.status.text()
            assert "Perdita simulata" in dialog.log.toPlainText()
            status, html = fetch("diagnostica", dict(token=token, action="connect", mode="usb",
                                                   port="COM3", usb_authorized="true"))
            assert status == 409 and b"collaudo autorizzato" in html
            dialog.refresh()
            assert dialog.mode.currentData() == "usb" and dialog.port.currentData() == "COM3"
            dialog.actions["connect"].click()
            assert "collaudo autorizzato" in dialog.status.text()
            assert window.robot_diagnostics.connection == "Scollegato"
    finally:
        window.close()
