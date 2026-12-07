"""RoArm-M3-S read-only diagnostics and local fault simulation."""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
import json
import re
import time

from serial.tools import list_ports

from .kinematics import ArmPose
from .protocol import (ArmFault, Command, Feedback, JOINT_FIELDS, LOAD_SUFFIXES, Transport,
                       _Usb, _permit_connection, positive)

TITLE = "Connessione e diagnostica robot"
MODES = {"emulator": "Emulatore locale", "usb": "USB reale · predisposto"}
SCENARIOS = {"normal": "Normale", "delay": "Risposta ritardata", "timeout": "Timeout",
             "partial": "Risposta incompleta", "loss": "Perdita del collegamento"}
FEEDBACK_REQUEST = 105


def allow_feedback(command: Command) -> None:
    if command.keys() != {"T"} or type(command["T"]) is not int or command["T"] != FEEDBACK_REQUEST:
        raise PermissionError("Il collegamento diagnostico consente solo la lettura T105.")


def com_port(port: str) -> str:
    port = port.strip().upper()
    if not re.fullmatch(r"COM[1-9][0-9]*", port):
        raise ValueError("Seleziona una porta COM.")
    return port


def available_ports() -> tuple[str, ...]:
    # On Windows pyserial enumerates devices through SetupAPI without opening the ports.
    ports = {entry.device.upper() for entry in list_ports.comports()
             if re.fullmatch(r"COM[1-9][0-9]*", entry.device, re.IGNORECASE)}
    return tuple(sorted(ports, key=lambda port: int(port[3:])))


class DiagnosticUsb:
    """Authorized future USB session. Checks every exchange before reaching the wire."""

    def __init__(self, port: str, *, authorized: bool = False, timeout: float = .5):
        _permit_connection(authorized)
        self._wire = _Usb(com_port(port), timeout, deassert_lines=True)
        self._closed = False

    def exchange(self, command: Command) -> bytes:
        allow_feedback(command)
        if self._closed:
            raise OSError("Collegamento USB chiuso.")
        return self._wire.exchange({"T": FEEDBACK_REQUEST})

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._wire.close()


class DiagnosticEmulator:
    """Uses the existing virtual pose to generate a deterministic T1051 frame."""

    def __init__(self, pose: Callable[[], ArmPose], scenario: Callable[[], str], *,
                 timeout: float = .3, wait: Callable[[float], None] = time.sleep):
        self.pose = pose
        self.scenario = scenario
        self.timeout = positive(timeout)
        self.wait = wait
        self.closed = False

    def exchange(self, command: Command) -> bytes:
        allow_feedback(command)
        if self.closed:
            raise OSError("Emulatore scollegato.")
        scenario = self.scenario()
        delay = self.timeout if scenario == "timeout" else .12 if scenario == "delay" else 0.
        if delay:
            self.wait(min(delay, self.timeout))
        if delay >= self.timeout:
            raise TimeoutError("Timeout della telemetria emulata.")
        if scenario == "loss":
            self.close()
            raise OSError("Perdita simulata del collegamento.")
        pose: ArmPose = self.pose()
        frame = {"T": 1051, **dict(zip("xyz", pose.tcp)), "tit": sum(pose.joints[1:4]),
                 **dict(zip(JOINT_FIELDS, pose.joints)), "v": 1200}
        frame.update({f"t{suffix}": 0 for suffix in LOAD_SUFFIXES})
        frame.update({f"torswitch{suffix}": 1 for suffix in LOAD_SUFFIXES})
        data = json.dumps(frame, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
        return data[:len(data)//2] if scenario == "partial" else data

    def close(self) -> None:
        self.closed = True


@dataclass(frozen=True)
class DiagnosticState:
    mode: str
    port: str
    ports: tuple[str, ...]
    scenario: str
    connection: str
    feedback: Feedback | None
    log: tuple[str, ...]

    @property
    def port_options(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(port for port in (*self.ports, self.port) if port))


class RobotDiagnostics:
    """Shared application state. Qt also serializes calls originating from HTTP."""

    def __init__(self, virtual_pose: Callable[[], ArmPose], *, wait: Callable[[float], None] = time.sleep):
        self.virtual_pose = virtual_pose
        self.wait = wait
        self.mode = "emulator"
        self.port = ""
        self.ports: tuple[str, ...] = ()
        self.scenario = "normal"
        self.connection = "Scollegato"
        self.feedback: Feedback | None = None
        self.log: deque[str] = deque(maxlen=50)
        self._transport: Transport | None = None

    def snapshot(self) -> DiagnosticState:
        return DiagnosticState(self.mode, self.port, self.ports, self.scenario,
                               self.connection, self.feedback, tuple(self.log))

    def configure(self, mode: str, port: str, scenario: str) -> None:
        if mode not in MODES or scenario not in SCENARIOS:
            raise ValueError("Modalità o scenario diagnostico sconosciuto.")
        port = com_port(port) if port else ""
        if self._transport and (mode != self.mode or (mode == "usb" and self.port != port)):
            raise ValueError("Scollega il robot prima di cambiare modalità o porta.")
        if mode != self.mode or (mode == "usb" and self.port != port):
            self.connection = "Scollegato"
            self.feedback = None
        self.mode, self.port, self.scenario = mode, port, scenario

    def connect(self, *, usb_authorized: bool = False) -> str:
        if self._transport is not None:
            return "Collegamento già attivo."
        if self.mode == "usb":
            if usb_authorized is not True:
                raise PermissionError("USB reale predisposto per il futuro collaudo autorizzato.")
            link = DiagnosticUsb(self.port, authorized=usb_authorized)
        else:
            link = DiagnosticEmulator(self.virtual_pose, lambda: self.scenario, wait=self.wait)
        self._transport = link
        self.connection = "Collegato"
        message = f"Collegamento attivo · {MODES[self.mode]}."
        self.log.append(message)
        return message

    def disconnect(self) -> None:
        link, self._transport = self._transport, None
        self.feedback = None
        self.connection = "Scollegato"
        if link is not None:
            link.close()
            self.log.append("Collegamento chiuso.")

    def read(self, *, emulated_only: bool = False) -> Feedback:
        try:
            if emulated_only and self.mode != "emulator":
                raise ArmFault("Teach & Playback accetta solo il feedback dell'emulatore.")
            if self._transport is None:
                raise ArmFault("Collega il robot prima di leggere il feedback.")
            data = self._transport.exchange({"T": FEEDBACK_REQUEST})
            if not data.endswith(b"\n"):
                raise ArmFault("Risposta JSON incompleta.")
            self.feedback = Feedback.decode(data)
            return self.feedback
        except (TimeoutError, ArmFault, ValueError) as error:
            self.feedback = None
            self.log.append(f"Errore · {error}")
            raise
        except OSError as error:
            try:
                self.disconnect()
            finally:
                self.connection = "Collegamento perso"
                self.log.append(f"Errore · {error}")
            raise ArmFault(str(error)) from error

    def invalidate_virtual_sample(self) -> None:
        if self.mode == "emulator":
            self.feedback = None

    def dispatch(self, action: str, fields: dict[str, str]) -> str:
        if action == "read":
            self.configure(self.mode, self.port, fields.get("scenario", self.scenario))
            self.read()
            return "Ricevuto feedback T1051."
        try:
            if action == "disconnect":
                self.disconnect()
                return "Scollegato."
            if action == "scan":
                if self._transport is None:
                    self.configure(fields.get("mode", self.mode), fields.get("port", self.port),
                                   fields.get("scenario", self.scenario))
                self.ports = available_ports()
                return f"Porte COM rilevate · {len(self.ports)}."
            if action in ("configure", "connect"):
                self.configure(fields.get("mode", self.mode), fields.get("port", self.port),
                               fields.get("scenario", self.scenario))
                return self.connect() if action == "connect" else "Impostazioni applicate."
            raise ValueError("Operazione diagnostica sconosciuta.")
        except (ValueError, OSError) as error:
            self.log.append(f"Errore · {error}")
            raise
