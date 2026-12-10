"""Anteprima 3D del banco nelle schermate di gioco.

L'anteprima non possiede uno stato robotico proprio. Durante la partita locale
legge la stessa `Session` del Simulatore 3D. Il replay riproduce le pose già
calcolate dal simulatore durante l'ultimo movimento. La scena online ricostruisce
soltanto la posizione confermata dal server, con il braccio fermo.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import SimpleNamespace

import chess
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QSizePolicy, QSplitter, QToolButton, QVBoxLayout, QWidget,
)

from .articulated import obstacle_check
from .design import icon
from .geometry import MotionError, Point
from .inventory import InventoryError, PhysicalInventory
from .kinematics import ArmModel, ArmPose
from .motion import MotionProfile
from .robotics.hybrid import CONFIGURATIONS

CLASSIC, ROBOT, EXPANDED = "classic", "robot", "expanded"
VIEW_MODES = ((CLASSIC, "Classica"), (ROBOT, "Digitale + Robot 3D"), (EXPANDED, "Robot 3D esteso"))
VIEW_HINTS = {
    CLASSIC: "Scacchiera grande, cronologia e comandi, senza anteprima robotica",
    ROBOT: "Scacchiera digitale e anteprima del banco robotico accanto alla cronologia",
    EXPANDED: "Anteprima del banco ingrandita, con stato e comandi essenziali della partita",
}
# Frames recorded for the replay. Above the limit the recording halves its density.
MAX_FRAMES = 2400

PREVIEW_ICONS = {
    "perspective": "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    "top": "M4 4h16v16H4zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    "rotate": "M20 12a8 8 0 1 1-2.3-5.7M20 4v4.5h-4.5",
    "zoom_in": "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM20 20l-4.8-4.8M7.5 10.5h6M10.5 7.5v6",
    "zoom_out": "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM20 20l-4.8-4.8M7.5 10.5h6",
    "reset_view": "M12 3v4M12 17v4M3 12h4M17 12h4M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    "expand": "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5",
    "collapse": "M4 9h5V4m6 0v5h5M4 15h5v5m11-5h-5v5",
    "simulator": "M8 21h11m-8 0v-5l-6-4 3-6 7 3m-7-3L6 3m9 6 3-2 3 2m-3-2v5",
    "play": "M7 5l12 7-12 7z",
    "pause": "M8 5v14M16 5v14",
    "stop": "M6 6h12v12H6z",
    "replay": "M4 12a8 8 0 1 0 2.3-5.7M4 4v4.5h4.5M10 9l5 3-5 3z",
}


def configuration_label(configuration: str) -> str:
    return dict(CONFIGURATIONS).get(configuration, configuration)


@dataclass(frozen=True)
class RecordedFrame:
    pose: ArmPose
    inventory: Mapping[str, chess.Piece]
    held: chess.Piece | None
    phase: str


@dataclass(frozen=True)
class Recording:
    """Ultimo movimento eseguito dal simulatore: sole pose già calcolate, nessuna nuova pianificazione."""
    profile: MotionProfile
    frames: tuple[RecordedFrame, ...]
    tcp: tuple[Point, ...]
    planned: tuple[Point, ...]
    original: tuple[Point, ...]
    label: str
    complete: bool
    stride: int


class MotionRecorder:
    """Conserva le pose dell'ultimo movimento della sessione condivisa per un replay separato."""

    def __init__(self, limit: int = MAX_FRAMES):
        self.limit = limit
        self.last: Recording | None = None
        self._reset_current()

    def _reset_current(self) -> None:
        self.recording = False
        self._frames: list[RecordedFrame] = []
        self._tcp: list[Point] = []
        self._stride = 1
        self._skipped = 0
        self._profile = None
        self._planned: tuple[Point, ...] = ()
        self._original: tuple[Point, ...] = ()
        self._label = ""

    def reset(self) -> None:
        """Una nuova sessione rende obsoleta la registrazione precedente."""
        self.last = None
        self._reset_current()

    def observe(self, session) -> None:
        """Da chiamare prima e dopo ogni passo del simulatore. Non modifica la sessione."""
        moving = session.active
        if moving and not self.recording:
            self._reset_current()
            self.recording = True
            self._profile = session.sim.profile
            self._planned = tuple(session.planned)
            self._original = tuple(session.original_waypoints)
            pending = session.pending
            self._label = f"Mossa {pending.uci()}" if pending is not None else "Movimento manuale"
            self._capture(session, force=True)
            return
        if not self.recording:
            return
        if session.sim.profile is not self._profile:
            self._reset_current()
            return
        self._capture(session, force=not moving or bool(session.fault))
        if not moving or session.fault:
            self.last = Recording(self._profile, tuple(self._frames), tuple(self._tcp), self._planned,
                                  self._original, self._label, not session.fault, self._stride)
            self._reset_current()

    def _capture(self, session, *, force: bool = False) -> None:
        pose = session.arm_pose
        sim = session.sim
        if self._frames and self._frames[-1].pose == pose and self._frames[-1].held == sim.held:
            return
        self._skipped += 1
        if not force and self._skipped < self._stride:
            return
        self._skipped = 0
        inventory = sim.inventory
        if self._frames and self._frames[-1].inventory == inventory:
            inventory = self._frames[-1].inventory
        self._frames.append(RecordedFrame(pose, inventory, sim.held, getattr(sim, "phase", "")))
        self._tcp.append(pose.tcp)
        if len(self._frames) > self.limit:
            # Keep the first and last poses while halving the density of the recording.
            self._frames = self._frames[::2] + ([self._frames[-1]] if len(self._frames) % 2 == 0 else [])
            self._tcp = [frame.pose.tcp for frame in self._frames]
            self._stride *= 2


class ReplayScene:
    """Sorgente in sola lettura per `BenchViewport`: riproduce una registrazione senza toccare la partita."""

    collision_point = None
    fault = ""

    def __init__(self, recording: Recording):
        if not recording.frames:
            raise ValueError("Nessun movimento registrato da ripetere.")
        self.recording = recording
        self.index = 0
        self._wait = 0
        self.planned = recording.planned
        self.original_waypoints = recording.original

    @property
    def frame(self) -> RecordedFrame:
        return self.recording.frames[self.index]

    @property
    def arm_pose(self) -> ArmPose:
        return self.frame.pose

    @property
    def sim(self):
        frame = self.frame
        return SimpleNamespace(profile=self.recording.profile, inventory=dict(frame.inventory), held=frame.held,
                               trajectory=self.recording.tcp[:self.index + 1], phase=frame.phase)

    @property
    def finished(self) -> bool:
        return self.index >= len(self.recording.frames) - 1

    def advance(self) -> bool:
        """Avanza al ritmo originale della registrazione. Restituisce False al termine."""
        if self.finished:
            return False
        self._wait += 1
        if self._wait >= self.recording.stride:
            self._wait = 0
            self.index += 1
        return not self.finished

    @property
    def progress(self) -> str:
        return f"{self.index + 1}/{len(self.recording.frames)}"


class ConfirmedScene:
    """Banco della configurazione attiva con la sola posizione confermata e il braccio in servizio.

    Serve alle partite online: nessuna pianificazione, nessun motore, nessun comando al robot.
    """

    collision_point = None
    fault = ""
    planned: tuple[Point, ...] = ()
    original_waypoints: tuple[Point, ...] = ()

    def __init__(self, profile: MotionProfile, board: chess.Board):
        position = chess.Board(board.fen())
        stock = PhysicalInventory.initial(position, profile)
        inventory = stock.occupancy
        model = ArmModel.from_profile(profile)
        self.arm_pose = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                                      is_clear=obstacle_check(profile, inventory))
        self.sim = SimpleNamespace(profile=profile, inventory=inventory, held=None,
                                   trajectory=(profile.home_xyz,), phase="Posizione confermata")
        self.key = profile, position.board_fen()


def confirmed_scene(profile: MotionProfile, board: chess.Board) -> tuple[ConfirmedScene | None, str]:
    """Restituisce la scena oppure il motivo per cui il banco con 32 originali non la rappresenta."""
    try:
        return ConfirmedScene(profile, board), ""
    except (InventoryError, MotionError, ValueError) as exc:
        return None, f"Posizione non rappresentabile sul banco: {exc}"


class CompactSplitter(QSplitter):
    """Divisore che chiede soltanto il proprio minimo: in un'area scorrevole occupa lo spazio libero
    senza aggiungere una barra di scorrimento, e non scende sotto il minimo dei riquadri."""

    def sizeHint(self) -> QSize:
        return self.minimumSizeHint()


def tool(symbol: str, tip: str, callback: Callable[[], None], text: str = "") -> QToolButton:
    control = QToolButton()
    control.setProperty("previewIcon", symbol)
    control.setToolTip(tip)
    control.setAccessibleName(tip)
    control.setIconSize(QSize(18, 18))
    if text:
        control.setText(text)
        control.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    control.clicked.connect(callback)
    return control


class RobotPreviewPanel(QFrame):
    """Riquadro dell'anteprima: intestazione, scena, controlli della vista e della simulazione."""

    def __init__(self, scene: QWidget, viewport, selector: QComboBox, *, expand: Callable[[], None],
                 open_simulator: Callable[[], None], pause: Callable[[], None], stop: Callable[[], None],
                 replay: Callable[[], None], recover: Callable[[], None]):
        super().__init__()
        self.setObjectName("robotPreview")
        self.viewport = viewport
        self._icon_color = "#F1F5F9"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        header = QHBoxLayout()
        header.setSpacing(4)
        title = QLabel("Banco 3D")
        title.setObjectName("previewTitle")
        header.addWidget(title)
        selector.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # The active configuration is always readable in full.
        selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        header.addWidget(selector, 1)
        self.expand_button = tool("expand", "Espandi anteprima", expand)
        header.addWidget(self.expand_button)
        self.simulator_button = tool("simulator", "Apri il simulatore completo", open_simulator)
        header.addWidget(self.simulator_button)
        layout.addLayout(header)
        layout.addWidget(scene, 1)
        tools = QHBoxLayout()
        tools.setSpacing(3)
        self.view_tools = (
            tool("perspective", "Vista prospettica", lambda: viewport.set_view("perspective")),
            tool("top", "Vista dall’alto", lambda: viewport.set_view("top")),
            tool("rotate", "Ruota la visualizzazione di 45°", lambda: viewport.rotate(45.)),
            tool("zoom_out", "Riduci", lambda: viewport.zoom_by(1 / 1.25)),
            tool("zoom_in", "Ingrandisci", lambda: viewport.zoom_by(1.25)),
            tool("reset_view", "Ripristina la visualizzazione", lambda: viewport.set_view("reset")),
        )
        for control in self.view_tools:
            tools.addWidget(control)
        tools.addSpacing(8)
        self.pause_button = tool("pause", "Metti in pausa la simulazione", pause)
        self.stop_button = tool("stop", "Arresta la simulazione (Esc)", stop)
        self.replay_button = tool("replay", "Ripeti l’ultimo movimento come replay virtuale: "
                                  "la partita non cambia", replay)
        self.recover_button = tool("reset_view", "Ripristina la scena confermata dopo l’arresto", recover,
                                   "Ripristina")
        for control in (self.pause_button, self.stop_button, self.replay_button, self.recover_button):
            tools.addWidget(control)
        tools.addStretch()
        layout.addLayout(tools)
        self.state = QLabel()
        self.state.setObjectName("previewState")
        self.state.setWordWrap(True)
        layout.addWidget(self.state)
        self.detail = QLabel()
        self.detail.setObjectName("muted")
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)

    def set_expanded(self, expanded: bool) -> None:
        self.expand_button.setProperty("previewIcon", "collapse" if expanded else "expand")
        text = "Riduci anteprima" if expanded else "Espandi anteprima"
        self.expand_button.setToolTip(text)
        self.expand_button.setAccessibleName(text)
        self.update_icons(self._icon_color)

    def set_paused(self, paused: bool) -> None:
        self.pause_button.setProperty("previewIcon", "play" if paused else "pause")
        tip = "Riprendi la simulazione" if paused else "Metti in pausa la simulazione"
        self.pause_button.setToolTip(tip)
        self.pause_button.setAccessibleName(tip)
        self.update_icons(self._icon_color)

    def set_state(self, text: str, level: str = "") -> None:
        if self.state.text() != text:
            self.state.setText(text)
        if self.state.property("level") != level:
            self.state.setProperty("level", level)
            self.state.style().unpolish(self.state)
            self.state.style().polish(self.state)

    def update_icons(self, color: str) -> None:
        self._icon_color = color
        for control in self.findChildren(QToolButton):
            symbol = control.property("previewIcon")
            if symbol:
                control.setIcon(icon_for(symbol, color))


def icon_for(symbol: str, color: str):
    return icon(symbol, color, PREVIEW_ICONS.get(symbol))
