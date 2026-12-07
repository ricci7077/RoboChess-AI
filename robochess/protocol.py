"""Interfaccia articolare RoArm-M3-S. Nessun accesso ai dispositivi all'import."""

from __future__ import annotations

import http.client
import ipaddress
import json
import math
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

import serial

JOINT_NAMES = ("base", "shoulder", "elbow", "wrist", "roll", "hand")
JOINT_FIELDS = tuple("bsetrg")
LOAD_SUFFIXES = tuple("BSETRG")
# Escursioni della tabella Waveshare in radianti per la configurazione con pinza.
CATALOG_RANGES = (
    (-3.14, 3.14), (-1.57, 1.57), (0.0, 3.14),
    (-1.57, 1.57), (-3.14, 3.14), (1.08, 3.14),
)
MAX_FRAME = 8192
Command = dict[str, int | float]


class ArmFault(RuntimeError):
    """La sessione deve essere riconciliata prima del prossimo comando."""


def number(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Il profilo e la telemetria richiedono numeri finiti.")
    return float(value)


def positive(value: float) -> float:
    if number(value) <= 0:
        raise ValueError("Il limite deve essere positivo.")
    return value


@dataclass(frozen=True)
class JointLimits:
    """Valori impostati dall'operatore. Le soglie di carico usano unità firmware."""

    ranges: tuple[tuple[float, float], ...]
    max_loads: tuple[float, ...]
    max_speed: int
    max_acceleration: int
    max_increment: float
    tolerance_rad: float
    minimum_voltage: float

    def __post_init__(self) -> None:
        # Accetta anche liste da JSON e impedisce modifiche a posteriori.
        object.__setattr__(self, "ranges", tuple(tuple(pair) for pair in self.ranges))
        object.__setattr__(self, "max_loads", tuple(self.max_loads))
        if len(self.ranges) != 6 or len(self.max_loads) != 6:
            raise ValueError("Servono limiti per sei articolazioni.")
        for (low, high), (outer_low, outer_high) in zip(self.ranges, CATALOG_RANGES):
            if not outer_low <= number(low) < number(high) <= outer_high:
                raise ValueError("Escursione articolare fuori catalogo.")
        for value in (*self.max_loads, self.max_increment, self.tolerance_rad, self.minimum_voltage):
            positive(value)
        if type(self.max_speed) is not int or not 1 <= self.max_speed <= 32767:
            raise ValueError("Velocità fuori intervallo applicativo.")
        if type(self.max_acceleration) is not int or not 1 <= self.max_acceleration <= 254:
            raise ValueError("Accelerazione fuori intervallo.")
        if self.tolerance_rad >= self.max_increment:
            raise ValueError("La tolleranza deve essere inferiore al passo massimo.")

    def check_joints(self, values: Sequence[float]) -> None:
        if len(values) != len(self.ranges):
            raise ValueError("Sono richieste sei coordinate articolari.")
        for name, value, (low, high) in zip(JOINT_NAMES, values, self.ranges):
            if not low <= number(value) <= high:
                raise ValueError(f"Articolazione {name} fuori limite.")

    @classmethod
    def virtual(cls) -> JointLimits:
        """Profilo del banco sintetico, privo di validazione fisica."""
        return cls(CATALOG_RANGES, (240.0,) * 6, 80, 10, 0.15, 0.01, 10.5)


@dataclass(frozen=True)
class Feedback:
    xyz_mm: tuple[float, ...]
    joints_rad: tuple[float, ...]
    loads: tuple[float, ...]
    torque_on: tuple[bool, ...]
    voltage: float
    tilt_rad: float | None = None

    @classmethod
    def decode(cls, data: bytes) -> Feedback:
        if len(data) > MAX_FRAME:
            raise ArmFault("Telemetria troppo grande.")
        try:
            frame = json.loads(data)
            if not isinstance(frame, dict) or type(frame.get("T")) is not int or frame["T"] != 1051:
                raise ValueError("Tipo di telemetria inatteso.")
            switches = tuple(frame["torswitch" + s] for s in LOAD_SUFFIXES)
            if any(type(s) is not int or s not in (0, 1) for s in switches):
                raise ValueError("Stato di coppia inatteso.")
            return cls(tuple(number(frame[k]) for k in "xyz"),
                       tuple(number(frame[k]) for k in JOINT_FIELDS),
                       tuple(number(frame["t" + s]) for s in LOAD_SUFFIXES),
                       tuple(bool(s) for s in switches), number(frame["v"]) / 100,
                       number(frame["tit"]) if "tit" in frame else None)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
            raise ArmFault("Telemetria RoArm-M3 incompleta o non valida.") from exc


class Transport(Protocol):
    def exchange(self, command: Command) -> bytes: ...
    def close(self) -> None: ...


class SimulatedTransport:
    """Emula T102/T105 in memoria. XYZ sintetiche, prive di cinematica fisica."""

    def __init__(self) -> None:
        self.joints = (0.0, 0.0, 1.57, 0.0, 0.0, 2.0)
        self.closed = False

    def exchange(self, command: Command) -> bytes:
        if self.closed:
            raise OSError("Simulatore scollegato.")
        if command["T"] == 102:
            self.joints = tuple(command[name] for name in JOINT_NAMES)
            return b""
        if command["T"] != 105:
            raise ValueError("Comando sconosciuto al simulatore.")
        frame = {"T": 1051, "x": 200, "y": 0, "z": 150, "v": 1200}
        frame.update(zip(JOINT_FIELDS, self.joints))
        frame.update({"t" + k: 0 for k in LOAD_SUFFIXES})
        frame.update({"torswitch" + k: 1 for k in LOAD_SUFFIXES})
        return json.dumps(frame).encode("ascii")

    def close(self) -> None:
        self.closed = True


def _permit_connection(authorized: bool) -> None:
    if authorized is not True:
        raise PermissionError("Occorre autorizzare esplicitamente il collegamento.")


class _Usb:
    def __init__(self, port: str, timeout: float, *, deassert_lines: bool = False) -> None:
        self.timeout = positive(timeout)
        if deassert_lines:
            self.link = serial.Serial(None, 115200, timeout=timeout, write_timeout=timeout)
            self.link.rts = self.link.dtr = False
            self.link.port = port
            self.link.open()
        else:
            self.link = serial.Serial(port, 115200, timeout=timeout, write_timeout=timeout)

    def exchange(self, command: Command) -> bytes:
        data = json.dumps(command, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
        # Elimina campioni e messaggi precedenti alla richiesta.
        self.link.reset_input_buffer()
        if self.link.write(data) != len(data):
            raise OSError("Scrittura seriale incompleta.")
        if command["T"] != 105:
            return b""
        deadline = time.monotonic() + self.timeout
        while (remaining := deadline - time.monotonic()) > 0:
            self.link.timeout = remaining
            line = self.link.read_until(b"\n", MAX_FRAME + 1)
            if not line:
                break
            if len(line) > MAX_FRAME or not line.endswith(b"\n"):
                raise ArmFault("Trama seriale troncata.")
            # L'eco, i log e i messaggi d'avvio non sono risposte T1051.
            try:
                frame = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(frame, dict) and type(frame.get("T")) is int and frame["T"] == 1051:
                return line
        raise TimeoutError("Timeout della telemetria USB.")

    def close(self) -> None:
        self.link.close()


class _Wifi:
    def __init__(self, address: str, timeout: float) -> None:
        # IP esplicito e collegamento diretto: niente proxy, DNS o reindirizzamenti.
        self.address = str(ipaddress.ip_address(address))
        self.timeout = positive(timeout)
        self.closed = False

    def exchange(self, command: Command) -> bytes:
        if self.closed:
            raise OSError("Collegamento chiuso.")
        query = urlencode({"json": json.dumps(command, allow_nan=False, separators=(",", ":"))})
        link = http.client.HTTPConnection(self.address, timeout=self.timeout)
        try:
            link.request("GET", "/js?" + query)
            response = link.getresponse()
            if response.status != 200:
                raise ArmFault(f"Il controller ha risposto HTTP {response.status}.")
            result = response.read(MAX_FRAME + 1)
            if len(result) > MAX_FRAME:
                raise ArmFault("Risposta HTTP troppo grande.")
            return result
        finally:
            link.close()

    def close(self) -> None:
        self.closed = True


class JointArm:
    """Controller comune per telemetria e un passo supervisionato alla volta.

    La fabbrica predefinita simula; USB e Wi-Fi si aprono solo dietro consenso.
    Un arresto inibisce ulteriori invii. Un target ricevuto dall'ESP32 potrebbe
    continuare: l'operatore deve poter intervenire sull'arresto fisico.
    """

    def __init__(self, transport: Transport | None = None, limits: JointLimits | None = None):
        self._transport = transport if transport is not None else SimulatedTransport()
        self.limits = limits if limits is not None else JointLimits.virtual()
        self._stopped = threading.Event()
        self._operation = threading.Lock()
        self._closed = False

    @classmethod
    def usb(cls, port: str, limits: JointLimits, *, authorized: bool = False,
            timeout: float = 1.0) -> JointArm:
        _permit_connection(authorized)
        if not isinstance(limits, JointLimits):
            raise ValueError("Fornire il profilo articolare del banco.")
        return cls(_Usb(port, timeout), limits)

    @classmethod
    def wifi(cls, address: str, limits: JointLimits, *, authorized: bool = False,
             timeout: float = 1.0) -> JointArm:
        _permit_connection(authorized)
        if not isinstance(limits, JointLimits):
            raise ValueError("Fornire il profilo articolare del banco.")
        return cls(_Wifi(address, timeout), limits)

    @property
    def stopped(self) -> bool:
        return self._stopped.is_set()

    def _exchange(self, command: Command) -> bytes:
        if self._closed:
            raise ArmFault("Collegamento chiuso.")
        try:
            return self._transport.exchange(command)
        except (OSError, http.client.HTTPException, ArmFault) as exc:
            self._stopped.set()
            raise ArmFault(f"Comunicazione RoArm interrotta. {exc}") from exc

    def _feedback(self) -> Feedback:
        try:
            feedback = Feedback.decode(self._exchange({"T": 105}))
            self.limits.check_joints(feedback.joints_rad)
            if not all(feedback.torque_on):
                raise ArmFault("Coppia disabilitata su un servomotore.")
            if feedback.voltage < self.limits.minimum_voltage:
                raise ArmFault("Tensione sotto il limite del profilo.")
            for name, load, limit in zip(JOINT_NAMES, feedback.loads, self.limits.max_loads):
                if abs(load) > limit:
                    raise ArmFault(f"Carico eccessivo sul servomotore {name}.")
            return feedback
        except (ValueError, ArmFault) as exc:
            self._stopped.set()
            raise ArmFault(str(exc)) from exc

    def feedback(self) -> Feedback:
        with self._operation:
            return self._feedback()

    def move_joints(self, target: Sequence[float], *, speed: int, acceleration: int,
                    authorized: bool = False, timeout: float = 3.0) -> Feedback:
        if authorized is not True:
            raise PermissionError("Occorre autorizzare il singolo movimento.")
        target = tuple(target)
        self.limits.check_joints(target)
        if type(speed) is not int or not 1 <= speed <= self.limits.max_speed:
            raise ValueError("Velocità fuori dal profilo.")
        if type(acceleration) is not int or not 1 <= acceleration <= self.limits.max_acceleration:
            raise ValueError("Accelerazione fuori dal profilo.")
        positive(timeout)
        # Scarta richieste concorrenti: nessuna coda di movimenti da riprodurre.
        if not self._operation.acquire(blocking=False):
            raise ArmFault("Operazione sul braccio già in corso.")
        try:
            if self.stopped:
                raise ArmFault("Arresto attivo.")
            before = self._feedback()
            if any(abs(a-b) > self.limits.max_increment for a, b in zip(before.joints_rad, target)):
                raise ValueError("Incremento articolare eccessivo per un passo.")
            if self.stopped:
                raise ArmFault("Arresto attivo.")
            self._exchange({"T": 102, **dict(zip(JOINT_NAMES, target)),
                            "spd": speed, "acc": acceleration})
            deadline = time.monotonic() + timeout
            while not self.stopped and time.monotonic() < deadline:
                after = self._feedback()
                reached = all(abs(a-b) <= self.limits.tolerance_rad
                              for a, b in zip(after.joints_rad, target))
                if reached and not self.stopped and time.monotonic() <= deadline:
                    return after
                self._stopped.wait(min(0.05, max(0.0, deadline - time.monotonic())))
            self._stopped.set()
            raise ArmFault("Movimento interrotto o posizione non raggiunta entro il timeout.")
        finally:
            self._operation.release()

    def stop(self) -> None:
        self._stopped.set()

    def recover(self, *, scene_verified: bool = False) -> Feedback:
        if scene_verified is not True:
            raise PermissionError("Confermare la riconciliazione della scena.")
        with self._operation:
            if not self.stopped:
                raise ArmFault("Nessun arresto da ripristinare.")
            # Rimuove il vecchio arresto prima della lettura: uno stop sopraggiunto
            # durante la telemetria rimane attivo.
            self._stopped.clear()
            return self._feedback()

    def close(self) -> None:
        self.stop()
        with self._operation:
            self._closed = True
            self._transport.close()
