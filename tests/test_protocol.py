import json
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import pytest

from robochess import protocol
from robochess.protocol import ArmFault, Feedback, JointArm, JointLimits, SimulatedTransport

START = (0.0, 0.0, 1.57, 0.0, 0.0, 2.0)
TARGET = (0.08, -0.03, 1.55, 0.04, 0.01, 2.05)


class InstrumentedTransport(SimulatedTransport):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.override = {}
        self.disconnected = False
        self.stall = False

    def exchange(self, command):
        self.calls.append(command.copy())
        if self.disconnected:
            raise OSError("Cavo rimosso.")
        if command["T"] == 102 and self.stall:
            return b""
        data = super().exchange(command)
        if command["T"] == 105:
            return json.dumps({**json.loads(data), **self.override}).encode()
        return data


def move(arm, **kwargs):
    params = dict(authorized=True, speed=50, acceleration=5)
    return arm.move_joints(TARGET, **{**params, **kwargs})


def test_common_controller_roundtrip_and_exact_frames():
    wire = InstrumentedTransport()
    result = move(JointArm(wire))
    assert wire.calls == [
        {"T": 105},
        {"T": 102, "base": 0.08, "shoulder": -0.03, "elbow": 1.55, "wrist": 0.04,
         "roll": 0.01, "hand": 2.05, "spd": 50, "acc": 5},
        {"T": 105},
    ]
    assert result.joints_rad == TARGET
    assert result.voltage == 12.0
    assert JointArm().feedback().joints_rad == START


@pytest.mark.parametrize("kwargs", [dict(speed=0), dict(acceleration=0), dict(speed=81),
                                     dict(acceleration=11), dict(speed=True), dict(timeout=float("nan"))])
def test_command_limits_precede_transport(kwargs):
    wire = InstrumentedTransport()
    with pytest.raises(ValueError):
        move(JointArm(wire), **kwargs)
    assert wire.calls == []


def test_permission_precedes_open_or_write(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Tentativo di collegamento inatteso")

    monkeypatch.setattr(protocol.serial, "Serial", unexpected)
    monkeypatch.setattr(protocol.http.client, "HTTPConnection", unexpected)
    limits = JointLimits.virtual()
    with pytest.raises(PermissionError):
        JointArm.usb("COM1", limits)
    with pytest.raises(PermissionError):
        JointArm.wifi("192.0.2.1", limits)
    wire = InstrumentedTransport()
    with pytest.raises(PermissionError):
        move(JointArm(wire), authorized=1)
    assert wire.calls == []


def test_profile_and_actual_increment():
    with pytest.raises(ValueError):
        replace(JointLimits.virtual(), ranges=((-5, 5),) * 6)
    wire = InstrumentedTransport()
    arm = JointArm(wire, replace(JointLimits.virtual(), max_increment=0.05))
    with pytest.raises(ValueError, match="Incremento"):
        move(arm)
    assert wire.calls == [{"T": 105}]
    with pytest.raises(ValueError, match="fuori limite"):
        arm.move_joints((1, 0, -1, 0, 0, 2), speed=10, acceleration=2, authorized=True)
    assert wire.calls == [{"T": 105}]


@pytest.mark.parametrize("fields", [
    {"T": 105}, {"x": False}, {"s": float("nan")}, {"torswitchB": "1"},
    {"torswitchG": 0}, {"tT": -250}, {"v": 500}, {"g": 3.5},
])
def test_bad_observation_latches_until_reconciled(fields):
    wire = InstrumentedTransport()
    arm = JointArm(wire)
    wire.override = fields
    with pytest.raises(ArmFault):
        move(arm)
    assert arm.stopped
    wire.override = {}
    with pytest.raises(ArmFault, match="Arresto"):
        move(arm)
    with pytest.raises(PermissionError):
        arm.recover()
    assert arm.recover(scene_verified=True).joints_rad == START
    assert not arm.stopped and move(arm).joints_rad == TARGET


def test_timeout_disconnection_and_close_never_repeat_commands():
    wire = InstrumentedTransport()
    arm = JointArm(wire)
    wire.stall = True
    with pytest.raises(ArmFault, match="timeout"):
        move(arm, timeout=0.01)
    assert len([cmd for cmd in wire.calls if cmd["T"] == 102]) == 1
    wire.disconnected = True
    with pytest.raises(ArmFault, match="Cavo"):
        arm.recover(scene_verified=True)
    assert arm.stopped
    arm.close()
    with pytest.raises(ArmFault, match="chiuso"):
        arm.feedback()


def test_stop_during_preflight_prevents_dispatch():
    wire = InstrumentedTransport()
    arm = JointArm(wire)
    original = wire.exchange

    def stop_on_read(cmd):
        arm.stop()
        return original(cmd)

    wire.exchange = stop_on_read
    with pytest.raises(ArmFault, match="Arresto"):
        move(arm)
    assert wire.calls == [{"T": 105}]


def test_stop_during_completion_latches():
    wire = InstrumentedTransport()
    arm = JointArm(wire)
    original = wire.exchange

    def stop_on_completion(cmd):
        if wire.joints == TARGET:
            arm.stop()
        return original(cmd)

    wire.exchange = stop_on_completion
    with pytest.raises(ArmFault):
        move(arm)
    assert arm.stopped


@pytest.mark.parametrize("frame", [b"{}", b"[]", b"bad", b"\xff", b" " * 8193])
def test_malformed_feedback(frame):
    with pytest.raises(ArmFault):
        Feedback.decode(frame)


def test_serial_transport_wire_and_noise(monkeypatch):
    wire = SimulatedTransport()

    class Cable:
        def __init__(self, port, baudrate, timeout, write_timeout):
            assert (port, baudrate, timeout, write_timeout) == ("COM-TEST", 115200, 0.2, 0.2)
            self.replies = []
            self.closed = False

        def reset_input_buffer(self):
            self.replies.clear()

        def write(self, data):
            assert data.endswith(b"\n")
            result = wire.exchange(json.loads(data))
            self.replies = iter([b"boot\n", data, result + b"\n"])
            return len(data)

        def read_until(self, delimiter, limit):
            assert delimiter == b"\n" and limit > 100
            return next(self.replies)

        def close(self):
            self.closed = True

    cable = Cable("COM-TEST", 115200, 0.2, 0.2)
    # Evita qualsiasi enumerazione o apertura di porte.
    monkeypatch.setattr(protocol.serial, "Serial", lambda *a, **k: cable)
    arm = JointArm.usb("COM-TEST", JointLimits.virtual(), authorized=True, timeout=0.2)
    assert arm.feedback().joints_rad == START
    arm.close()
    assert cable.closed


@pytest.mark.parametrize("reply, error", [(b"", "Timeout"), (b"{", "troncata")])
def test_serial_timeout_or_partial_line(monkeypatch, reply, error):
    class Cable:
        def reset_input_buffer(self):
            pass

        def write(self, data):
            return len(data)

        def read_until(self, delimiter, limit):
            return reply

    monkeypatch.setattr(protocol.serial, "Serial", lambda *a, **k: Cable())
    arm = JointArm.usb("COM-TEST", JointLimits.virtual(), authorized=True)
    with pytest.raises(ArmFault, match=error):
        arm.feedback()
    assert arm.stopped


def test_http_transport_endpoint_and_failure(monkeypatch):
    wire = SimulatedTransport()
    status = 200
    requests = []
    closed = []

    class LocalHttp:
        def __init__(self, host, timeout):
            assert host == "192.0.2.1" and timeout == 0.2

        def request(self, method, path):
            parts = urlsplit(path)
            assert method == "GET" and parts.path == "/js"
            self.command = json.loads(parse_qs(parts.query)["json"][0])
            requests.append(self.command)

        def getresponse(self):
            self.status = status
            return self

        def read(self, limit):
            return wire.exchange(self.command)

        def close(self):
            closed.append(True)

    monkeypatch.setattr(protocol.http.client, "HTTPConnection", LocalHttp)
    arm = JointArm.wifi("192.0.2.1", JointLimits.virtual(), authorized=True, timeout=0.2)
    assert move(arm).joints_rad == TARGET
    assert [r["T"] for r in requests] == [105, 102, 105]
    status = 301
    with pytest.raises(ArmFault, match="301"):
        arm.feedback()
    assert arm.stopped and len(closed) == len(requests)
