"""Banco ottico per calibrare su immagini locali e leggere una sequenza."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, replace
import json
from math import hypot, nextafter
from os import cpu_count
from pathlib import Path
from collections import deque
from threading import Event, Lock, Thread
from time import monotonic, process_time

import chess
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QTabWidget,
                               QVBoxLayout, QWidget)

from .autonomy import RecognitionMode
from .design import Disclosure
from .game import write_json
from .live_vision import (detect_board, detect_starting_board, grid_alignment, light_home_corner,
                          load_geometry, load_live_profile, observed_fen, save_geometry, save_live_profile,
                          starting_optics)
from .neural_vision import (DETECTION_MODELS, Detection, HYBRID_MODEL, NEURAL_MODELS, NeuralFreeOptics,
                            assisted_starting_reader, guard_tracking_reading, hybrid_reading,
                            neural_starting_optics, recover_tracking_reading, start_tracking_optics)
from .optics import OpticalReading, OpticalStability, OpticalState, Optics, StabilitySettings, TypeModel
from .physical_game import PIECE_NAMES

from .vision import (AmbiguousMove, Calibration, CameraOptions, ColorModel, FrameAssessment, ImageSequence,
                     VideoCamera, VisionError, colors, infer_move)
from .virtual_camera import VirtualCameraSettings


ASSISTED_STABILITY = StabilitySettings(seconds=.75)
ANALYSIS_PROFILES = {
    "Default": (ASSISTED_STABILITY, "3 letture concordanti · attesa minima 0,75 s"),
    "Rapida": (StabilitySettings(seconds=.40), "3 letture concordanti · attesa minima 0,40 s"),
    "Prudente": (StabilitySettings(frames=5, seconds=1.2), "5 letture concordanti · attesa minima 1,20 s"),
}
DEFAULT_MODEL = NEURAL_MODELS[2]
CLASSIC_MODEL = "Visione classica"


def vision_action_icon(camera: bool) -> QIcon:
    icon = QIcon()
    for size in (20, 40):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 20, size / 20)
        color = QColor("#f1f5fc")
        painter.setPen(QPen(color, 1.55))
        if camera:
            painter.drawRoundedRect(QRectF(2, 5.5, 16, 12), 2.4, 2.4)
            painter.drawEllipse(QPointF(10, 11.5), 3, 3)
            painter.drawLine(QPointF(7, 3), QPointF(13, 3))
        else:
            painter.drawEllipse(QPointF(10, 10), 8, 8)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPolygon(QPolygonF([QPointF(8, 6), QPointF(14, 10), QPointF(8, 14)]))
        painter.end()
        pixmap.setDevicePixelRatio(size / 20)
        icon.addPixmap(pixmap)
    return icon


class WebcamStream:
    """Acquisizione continua con un solo fotogramma in attesa di analisi."""

    def __init__(self, index: int, options: CameraOptions | None = None) -> None:
        self._closed = Event()
        self.released = Event()
        self._lock = Lock()
        self._latest = None
        self._error: Exception | None = None
        self._deadline = monotonic() + 5.0
        self._times: deque[float] = deque(maxlen=90)
        self.unsupported: tuple[str,...] = ()
        self.backend = ""
        Thread(target=self._capture, args=(index,options), daemon=True, name="webcam-robochess").start()

    def _capture(self, index: int, options: CameraOptions | None) -> None:
        camera = None
        try:
            camera = (VideoCamera.from_device(index,authorized=True,options=options) if options else
                      VideoCamera.from_device(index,authorized=True))
            self.unsupported = getattr(camera,"unsupported",())
            self.backend = getattr(camera,"backend","")
            missing = 0
            while not self._closed.is_set():
                started = monotonic()
                try:
                    image = camera.read()
                except VisionError:
                    missing += 1
                    if missing == 4:
                        raise VisionError("Fotogrammi assenti. Verifica se la webcam è stata scollegata.")
                    self._closed.wait(.05)
                    continue
                missing = 0
                with self._lock:
                    self._latest = image
                    now = monotonic()
                    self._times.append(now)
                    self._deadline = now + 2.0
                self._closed.wait(max(0., 1/240 - (monotonic()-started)))
        except (OSError, ValueError, RuntimeError, cv2.error) as exc:
            with self._lock:
                self._error = exc
        finally:
            try:
                if camera is not None:
                    camera.close()
            finally:
                self.released.set()

    def read(self) -> np.ndarray | None:
        with self._lock:
            if self._error is not None:
                raise self._error
            if monotonic() >= self._deadline:
                raise VisionError("La webcam non risponde entro il tempo previsto.")
            result, self._latest = self._latest, None
            return result

    @property
    def measured_fps(self) -> float | None:
        with self._lock:
            if len(self._times) > 1 and self._times[-1] > self._times[0]:
                return (len(self._times)-1)/(self._times[-1]-self._times[0])
        return None

    def close(self) -> None:
        self._closed.set()


class Preview(QLabel):
    corner_added = Signal()
    square_selected = Signal(int)

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(280, 220)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setText("Apri una ripresa della scacchiera")
        self.frame: np.ndarray | None = None
        self.corners: list[tuple[float, float]] = []
        self.selecting_corners = False
        self.grid = True
        self.rectified = False
        self.assessment: FrameAssessment | None = None
        self.last_move: chess.Move | None = None
        self.capture_square: int | None = None
        self.board_corners: tuple | None = None
        self.detections: tuple[Detection, ...] = ()

    def select_corners(self, enabled: bool) -> None:
        self.selecting_corners = enabled
        self.corners.clear()
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)
        self.redraw()

    def show_frame(self, image: np.ndarray, *, rectified: bool = False,
                   assessment: FrameAssessment | None = None) -> None:
        self.frame = image
        self.rectified = rectified
        self.assessment = assessment
        self.redraw()

    def redraw(self) -> None:
        if self.frame is None:
            return
        frame = np.ascontiguousarray(self.frame)
        height, width = frame.shape[:2]
        full_width,full_height = width,height
        if not self.rectified and not self.selecting_corners:
            ratio = min(1., self.width()/width, self.height()/height)
            if ratio < .9:
                frame = cv2.resize(frame,(max(1,int(width*ratio)),max(1,int(height*ratio))),interpolation=cv2.INTER_AREA)
                height,width = frame.shape[:2]
        pixmap = QPixmap.fromImage(QImage(frame.data, width, height, frame.strides[0],
                                          QImage.Format.Format_BGR888))
        painter = QPainter(pixmap)
        if self.grid and self.rectified:
            sx,sy = width/8,height/8
            painter.setPen(Qt.PenStyle.NoPen)
            if self.assessment is not None:
                for square in self.assessment.pieces:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor(53,213,138,200),1.5))
                    painter.drawRoundedRect(QRectF(chess.square_file(square)*sx+2,
                                                    (7-chess.square_rank(square))*sy+2,sx-4,sy-4),3,3)
                painter.setPen(Qt.PenStyle.NoPen)
                for square in self.assessment.uncertain:
                    painter.setBrush(QColor(220,93,85,120))
                    painter.drawRect(QRectF(chess.square_file(square)*sx,(7-chess.square_rank(square))*sy,sx,sy))
            if self.last_move is not None:
                painter.setBrush(QColor(242,184,65,120))
                for square in (self.last_move.from_square,self.last_move.to_square):
                    painter.drawRect(QRectF(chess.square_file(square)*sx,(7-chess.square_rank(square))*sy,sx,sy))
            if self.capture_square is not None:
                square = self.capture_square
                painter.setBrush(QColor(215,90,94,140))
                painter.drawRect(QRectF(chess.square_file(square)*sx,(7-chess.square_rank(square))*sy,sx,sy))
            painter.setPen(QPen(QColor(164,195,231,160),1))
            for n in range(9):
                painter.drawLine(QPointF(n*sx,0),QPointF(n*sx,height))
                painter.drawLine(QPointF(0,n*sy),QPointF(width,n*sy))
            if self.last_move is not None:
                source,target = (QPointF((chess.square_file(square)+.5)*sx,(7.5-chess.square_rank(square))*sy)
                                 for square in (self.last_move.from_square,self.last_move.to_square))
                direction = target-source
                length = hypot(direction.x(),direction.y())
                if length:
                    unit = direction/length
                    wing = QPointF(-unit.y(),unit.x())*4
                    painter.setPen(QPen(QColor("#56e5a1"),2))
                    painter.drawLine(source,target)
                    painter.drawLine(target,target-unit*7+wing)
                    painter.drawLine(target,target-unit*7-wing)
        if self.grid and not self.rectified:
            painter.setPen(QPen(QColor("#56e5a1"), 1.5))
            for detection in self.detections:
                square = detection.square
                if square is None:
                    continue
                x1, y1, x2, y2 = detection.box
                x, y = x1*width/full_width, y1*height/full_height
                box = QRectF(x, y, (x2-x1)*width/full_width, (y2-y1)*height/full_height)
                painter.drawRect(box)
                label = PIECE_NAMES[detection.piece.piece_type-1]
                color = "B" if detection.piece.color else "N"
                painter.drawText(QPointF(x, max(12, y-2)),
                                 f"{chess.square_name(square)} {label} {color} {detection.confidence:.0%}")
        painter.setPen(QPen(QColor("#e7ad4e"), max(2, width / 220)))
        for x, y in self.corners:
            painter.drawEllipse(QPointF(x, y), width*.009, width*.009)
        if self.board_corners:
            for a,b in zip(self.board_corners,self.board_corners[1:]+self.board_corners[:1]):
                painter.drawLine(QPointF(a[0]*width/full_width,a[1]*height/full_height),
                                 QPointF(b[0]*width/full_width,b[1]*height/full_height))
        painter.end()
        self.setPixmap(pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        self.redraw()
        super().resizeEvent(event)

    def mousePressEvent(self, event):
        if self.frame is None or event.button() != Qt.MouseButton.LeftButton:
            return
        height, width = self.frame.shape[:2]
        scale = min(self.width()/width, self.height()/height)
        x = (event.position().x() - (self.width()-width*scale)/2)/scale
        y = (event.position().y() - (self.height()-height*scale)/2)/scale
        if 0 <= x < width and 0 <= y < height:
            if self.selecting_corners and len(self.corners) < 4:
                self.corners.append((x, y))
                self.redraw()
                self.corner_added.emit()
            elif self.rectified:
                self.square_selected.emit(chess.square(int(8*x/width),7-int(8*y/height)))


class ObservedBoard(QWidget):
    """Vista delle sole osservazioni, con indicazione esplicita dei tipi dedotti."""

    def __init__(self):
        super().__init__()
        self.reading: OpticalReading | None = None
        self.deduced: dict[int,chess.Piece] = {}
        self.move: chess.Move | None = None
        self.capture: int | None = None
        self.setMinimumSize(205,160)
        self.setAccessibleName("Scacchiera digitale osservata")

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = max(1,min(self.width(),self.height())-29)
        tile = side/8
        left, top = (self.width()-side)/2, (self.height()-side)/2-3
        reading = self.reading
        for square in chess.SQUARES:
            col,rank = chess.square_file(square),chess.square_rank(square)
            box = QRectF(left+col*tile,top+(7-rank)*tile,tile,tile)
            fill = "#d3be9b" if (col+rank)%2 else "#876b50"
            if self.move and square in (self.move.from_square,self.move.to_square):
                fill = "#b6a355"
            if square == self.capture or reading and square in reading.assessment.uncertain:
                fill = "#a35156"
            painter.fillRect(box,QColor(fill))
            if reading and square in reading.assessment.pieces:
                color = reading.assessment.pieces[square]
                kind = reading.types.get(square)
                inferred = self.deduced.get(square)
                guessed = kind is None and inferred is not None and inferred.color == color
                if guessed:
                    kind = inferred.piece_type
                symbol = chess.Piece(kind,color).unicode_symbol() if kind else "●"
                font = painter.font()
                font.setFamily("Segoe UI Symbol")
                font.setPixelSize(int(tile*.78))
                painter.setFont(font)
                painter.setPen(QColor("#fffae8" if color else "#182022"))
                painter.drawText(box,Qt.AlignmentFlag.AlignCenter,symbol)
                if guessed:
                    painter.setPen(QColor("#2a5eab"))
                    painter.drawText(box,Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,"·")
        painter.setPen(QColor("#adbcd0"))
        font = painter.font()
        font.setPixelSize(10)
        painter.setFont(font)
        for i in range(8):
            painter.drawText(QRectF(left+i*tile,top+side,tile,15),Qt.AlignmentFlag.AlignCenter,chr(97+i))
            painter.drawText(QRectF(left-15,top+i*tile,14,tile),Qt.AlignmentFlag.AlignCenter,str(8-i))
        painter.end()


class VisionPanel(QWidget):
    MOVE_SETTLE_SECONDS = 0.75

    preferences_changed = Signal()

    def __init__(self, accept: Callable[[dict[int, bool]], None], notify: Callable[[str], None],
                 reference: Callable[[], chess.Board | None] | None = None):
        super().__init__()
        self.accept = accept
        self.notify = notify
        self.reference = reference
        self.calibration = None
        self.model = None
        self.tracking_optics: NeuralFreeOptics | None = None
        self.empty = None
        self.video = None
        self.live = False
        self.active_device: tuple[int,CameraOptions] | None = None
        self.profile_device: tuple[int,CameraOptions] | None = None
        self.physical_active = False
        self.online_observer = None
        self.on_physical: Callable[[OpticalReading | None, OpticalReading | None, float], None] | None = None
        self.refine_physical: Callable[[OpticalReading], OpticalReading] | None = None
        self.physical_alignment_reference: Callable[[], np.ndarray | None] | None = None
        self.physical_neural_reference: Callable[[], dict[int, chess.Piece] | None] | None = None
        self.can_follow_start: Callable[[], bool] | None = None
        self.on_starting_position: Callable[[], None] | None = None
        self.follow_start_requested = False
        self.follow_start_since = 0.
        self.free = False
        self.assisted_camera = False
        self.assisted_reader: Optics | NeuralFreeOptics | None = None
        self.ready_at: float | None = None
        self.on_assisted_state: Callable[[], None] | None = None
        self.on_model_changed: Callable[[], None] | None = None
        self.profile_pointer: Path | None = None
        self.orientation_confirmed = False
        self.live_setup = False
        self.calibration_frame: np.ndarray | None = None
        self.candidate: Calibration | None = None
        self.geometry_hits = 0
        self.geometry_lost = False
        self.geometry_jobs = 0.
        self.generation = 0
        self.job_generation = 0
        self.pending_frame = None
        self.next_analysis = 0.
        self.analysis_times: deque[float] = deque(maxlen=20)
        self.last_capture_time: float | None = None
        self.live_messages: deque[str] = deque(maxlen=2)
        self.physical_stability = StabilitySettings(seconds=.75)
        self.physical_gate = OpticalStability(self.physical_stability)
        self.ready_gate = OpticalStability(ASSISTED_STABILITY)
        self.assisted_gate = OpticalStability(ASSISTED_STABILITY)
        self.stable_at: float | None = None
        self.scan_job: Future | None = None
        self.scan_cancel = Event()
        self.stopping_camera: WebcamStream | None = None
        self.frame_number = 0
        self.observed = None
        self.reference_fen: str | None = None
        self.baseline_seen = False
        self.changed_since: float | None = None
        self.last_read_time: float | None = None
        self.options = CameraOptions()
        self.virtual_settings = VirtualCameraSettings()
        self.virtual_stability = StabilitySettings()
        self.type_model = None
        self.latest: OpticalReading | None = None
        self.executor = ThreadPoolExecutor(max_workers=1,thread_name_prefix="robochess-vision")
        self.read_job: Future | None = None
        self.streaming_gate = OpticalStability(StabilitySettings(seconds=0.))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.queue_frame)
        self.original = Preview()
        self.preview = Preview()
        self.observed_board = ObservedBoard()
        self.preview.corner_added.connect(self.set_corners)
        self.preview.square_selected.connect(self.describe_square)
        self.status = QLabel("Attiva la webcam e inquadra tutti i 32 pezzi nella posizione iniziale.")
        self.status.setWordWrap(True)
        self.status.setObjectName("metric")
        self.original.setText("Webcam disattivata.")
        layout = QVBoxLayout(self)
        views = QSplitter()
        camera = QWidget()
        camera_layout = QVBoxLayout(camera)
        camera_layout.setContentsMargins(2, 0, 2, 0)
        camera_layout.addWidget(QLabel("Webcam in diretta"))
        camera_layout.addWidget(self.original, 1)
        self.board_views = QTabWidget()
        self.board_views.addTab(self.observed_board, "Scacchiera riconosciuta")
        for view in (self.original, self.observed_board):
            view.setMinimumSize(220, 150)
        views.addWidget(self.board_views)
        views.addWidget(camera)
        views.setStretchFactor(0, 5)
        views.setStretchFactor(1, 3)
        views.setSizes([500, 500])
        layout.addWidget(views, 1)
        self.show_camera_preview = QCheckBox("Mostra anteprima webcam")
        self.show_camera_preview.setChecked(True)
        self.show_camera_preview.toggled.connect(camera.setVisible)
        layout.addWidget(self.show_camera_preview)
        layout.addWidget(self.status)
        self.live_sync = QLabel()
        self.live_sync.setWordWrap(True)
        self.live_sync.hide()
        layout.addWidget(self.live_sync)
        self.physical_move_status = QLabel()
        self.physical_move_status.hide()
        layout.addWidget(self.physical_move_status)
        self.last_detected = QLabel("Ultima mossa · —")
        layout.addWidget(self.last_detected)

        footer = QWidget()
        footer.setMaximumWidth(1120)
        footer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(8)
        footer_row = QHBoxLayout()
        footer_row.addStretch(1)
        footer_row.addWidget(footer, 12)
        footer_row.addStretch(1)
        layout.addLayout(footer_row)
        selection = QWidget()
        selection.setObjectName("visionSelection")
        profiles = QGridLayout(selection)
        profiles.setContentsMargins(14, 10, 14, 10)
        profiles.setHorizontalSpacing(16)
        profiles.setColumnStretch(0, 3)
        profiles.setColumnStretch(1, 2)
        self.neural_selector = QComboBox()
        self.neural_selector.addItems((DEFAULT_MODEL, *(name for name in NEURAL_MODELS if name != DEFAULT_MODEL),
                                       CLASSIC_MODEL))
        self.neural_selector.setAccessibleName("Modello di intelligenza artificiale")
        self.neural_selector.currentIndexChanged.connect(self.select_neural_model)
        profiles.addWidget(QLabel("Modello IA"), 0, 0)
        profiles.addWidget(self.neural_selector, 1, 0)

        self.analysis_selector = QComboBox()
        self.analysis_selector.addItems(ANALYSIS_PROFILES)
        self.analysis_selector.setAccessibleName("Qualità di analisi")
        self.analysis_selector.setToolTip("Default · " + ANALYSIS_PROFILES["Default"][1])
        for index, (_, detail) in enumerate(ANALYSIS_PROFILES.values()):
            self.analysis_selector.setItemData(index, detail, Qt.ItemDataRole.ToolTipRole)
        self.analysis_selector.currentTextChanged.connect(self.select_analysis_profile)
        profiles.addWidget(QLabel("Qualità di analisi"), 0, 1)
        profiles.addWidget(self.analysis_selector, 1, 1)
        self.analysis_detail = QLabel(ANALYSIS_PROFILES["Default"][1])
        self.analysis_detail.setObjectName("visionProfileDetail")
        self.analysis_detail.setWordWrap(True)
        profiles.addWidget(self.analysis_detail, 2, 1)
        self.acquisition_settings = Disclosure("Modello e webcam", selection, expanded=True)
        footer_layout.addWidget(self.acquisition_settings)

        self.live_controls = QGridLayout()
        self.live_controls.setHorizontalSpacing(10)
        for column in range(4):
            self.live_controls.setColumnStretch(column, 1)
        footer_layout.addLayout(self.live_controls)
        self.camera_button = QPushButton(vision_action_icon(camera=True), "Attiva webcam")
        self.camera_button.setObjectName("visionCamera")
        self.camera_button.clicked.connect(lambda: self.run(self.toggle_camera))
        self.live_controls.addWidget(self.camera_button, 0, 0, 1, 2)

        self.camera_devices = QComboBox()
        self.camera_devices.setAccessibleName("Seleziona webcam")
        self.camera_devices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.camera_devices.setMinimumContentsLength(16)
        self.camera_devices.setToolTip("Scegli la webcam prima di avviare l’anteprima.")
        for index in range(6):
            self.camera_devices.addItem(f"Webcam {index}", index)
        self.camera_devices.currentIndexChanged.connect(self.choose_device)
        self.camera_scan = QPushButton("Cerca videocamere…")
        self.camera_scan.clicked.connect(lambda: self.run(self.find_devices))
        camera_label = QLabel("Webcam")
        camera_label.setBuddy(self.camera_devices)
        camera_selection = QHBoxLayout()
        camera_selection.addWidget(camera_label)
        camera_selection.addWidget(self.camera_devices, 1)
        camera_selection.addWidget(self.camera_scan)
        profiles.addLayout(camera_selection, 3, 0, 1, 2)

        self.camera_tools = QWidget(self)
        self.camera_tools.hide()
        camera_row = QHBoxLayout(self.camera_tools)
        self.camera_index = QSpinBox()
        self.camera_index.setRange(0, 255)
        self.camera_index.setAccessibleName("Indice webcam")
        self.camera_index.valueChanged.connect(self.sync_device_selection)
        camera_row.addWidget(QLabel("Indice webcam"))
        camera_row.addWidget(self.camera_index)
        options = QPushButton("Impostazioni webcam…")
        options.clicked.connect(lambda: self.run(self.configure_source))
        camera_row.addWidget(options)
        legacy_open = QPushButton("Webcam · segui entrambi i colori…")
        legacy_open.clicked.connect(lambda: self.run(self.open_camera))
        self.stop_button = QPushButton("Chiudi sorgente")
        self.stop_button.clicked.connect(self.close_source)
        self.stop_button.setEnabled(False)

        self.calibration_tools = QWidget(self)
        self.calibration_tools.hide()
        calibration_layout = QVBoxLayout(self.calibration_tools)
        calibration_actions = QGridLayout()
        calibration_layout.addLayout(calibration_actions)
        for i, (label, callback) in enumerate((
            ("Rileva griglia", self.auto_calibrate),
            ("Seleziona i quattro angoli", self.select_manual_corners),
            ("Orienta la scacchiera…", self.orient_live),
            ("Salva profilo ottico…", self.save),
            ("Carica profilo ottico…", self.load),
            ("Esporta geometria…", self.export_geometry),
            ("Importa geometria…", self.import_geometry),
        )):
            self.live_action(label, callback, i // 3, i % 3, grid=calibration_actions)
        self.classic_tools = QWidget()
        classic_layout = QGridLayout(self.classic_tools)
        for i, (label, callback) in enumerate((
            ("Acquisisci tavola vuota", self.capture_empty),
            ("Tavola vuota…", self.open_empty),
            ("Apprendi i pezzi", self.train_live),
            ("Apprendi dalla posizione iniziale…", self.train),
            ("Aggiungi foto pezzo…", self.add_piece_photo),
        )):
            self.live_action(label, callback, i // 3, i % 3, grid=classic_layout)
        self.classic_tools.hide()
        calibration_layout.addWidget(self.classic_tools)
        self.preview.setMinimumHeight(160)
        self.preview.setMaximumHeight(270)
        # With a vertical "Ignored" policy the height-for-width layout counted the preview as 0 px,
        # squashing the buttons and covering the labels below it.
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        calibration_layout.addWidget(self.preview)
        self.calibration_state = QLabel("Calibrazione · da eseguire")
        calibration_layout.addWidget(self.calibration_state)
        self.square_detail = QLabel("Seleziona una casella nella vista rettificata per i dettagli.")
        self.square_detail.setWordWrap(True)
        calibration_layout.addWidget(self.square_detail)

        self.diagnostic_tools = QWidget(self)
        self.diagnostic_tools.hide()
        diagnostic_layout = QVBoxLayout(self.diagnostic_tools)
        actions = QGridLayout()
        diagnostic_layout.addLayout(actions)
        for i, (label, callback) in enumerate((
            ("Riconoscimento libero", self.toggle_free), ("Osserva una foto…", self.photo),
            ("Leggi un video…", self.play), ("Sequenza di immagini…", self.play_images),
            ("Acquisisci la posizione", self.use), ("Esporta FEN…", self.export_fen),
        )):
            self.live_action(label, callback, i // 3, i % 3, grid=actions)
        actions.addWidget(self.stop_button, 2, 0)
        self.neural_boxes = QCheckBox("Riquadri e punteggi neurali")
        self.neural_boxes.setChecked(True)
        self.neural_boxes.toggled.connect(self.set_neural_boxes)
        actions.addWidget(self.neural_boxes, 2, 1)
        self.hybrid_confirmation = QCheckBox("Conferma ibrida nei flussi precedenti")
        self.hybrid_confirmation.toggled.connect(self.set_hybrid_confirmation)
        actions.addWidget(self.hybrid_confirmation, 2, 2)
        actions.addWidget(legacy_open, 3, 0)
        self.auto_capture = QCheckBox("Acquisisci automaticamente le mosse del giocatore")
        self.auto_capture.setEnabled(reference is not None)
        self.auto_capture.toggled.connect(self.reset_turn_capture)
        diagnostic_layout.addWidget(self.auto_capture)
        self.recognition = QComboBox()
        self.recognition.addItems([mode.value for mode in RecognitionMode])
        self.recognition.setCurrentIndex(2)
        diagnostic_layout.addWidget(self.recognition)
        self.neural_state = QLabel("ChessQ Lite V6 · Default")
        self.runtime_status = QLabel(f"CPU logiche rilevate: {cpu_count() or '—'}")
        self.resource_time = (monotonic(), process_time())
        self.technical_status = QLabel()
        self.technical_status.setWordWrap(True)
        diagnostic_layout.addWidget(self.runtime_status)
        diagnostic_layout.addWidget(self.technical_status)
        self.source_metrics = QLabel("Sorgente · —")
        self.quality = QLabel("Caselle classificate · —")
        self.live_log = QLabel("Registro visione · —")
        self.events = QLabel()
        self.events.hide()
        for indicator in (self.neural_state, self.source_metrics, self.quality, self.live_log, self.events):
            indicator.setWordWrap(True)
            diagnostic_layout.addWidget(indicator)

        self.virtual_controls = QVBoxLayout()
        virtual_settings = QPushButton("Impostazioni camera virtuale…")
        virtual_settings.clicked.connect(lambda: self.run(self.configure_virtual))
        self.virtual_controls.addWidget(virtual_settings)
        self.live_mode = QComboBox(self)
        self.live_mode.addItems([mode.value for mode in RecognitionMode])
        self.assisted_confirmation = RecognitionMode.AUTO
        self.live_mode.hide()

    def live_action(self, label, callback, row, column, *, grid=None):
        control = QPushButton(label)
        control.clicked.connect(lambda: self.run(callback))
        (self.live_controls if grid is None else grid).addWidget(control,row,column)
        return control

    def log_live(self, message: str):
        if not self.live_messages or self.live_messages[-1] != message:
            self.live_messages.append(message)
            self.live_log.setText("Registro visione\n" + "\n".join(self.live_messages))

    def set_neural_boxes(self, enabled: bool) -> None:
        self.original.grid = enabled
        self.original.redraw()

    def set_hybrid_confirmation(self, enabled: bool) -> None:
        if self.physical_active and self.tracking_optics is not None and self.model is None and not enabled:
            self.neural_state.setText("Lettura neurale sospesa")
            self.invalidate_live("Riattiva la conferma ibrida per riprendere da questa posizione.")
            return
        if not self.free:
            self.neural_state.setText(f"{HYBRID_MODEL} · pronta per la partita" if enabled else "Visione classica")
        self.invalidate_live(None)

    def annotate(self, frame: np.ndarray):
        reading = Optics(self.calibration,self.model,self.type_model).read(frame)
        self.display(frame,reading)
        return reading.assessment.require_clear()

    def display(self, frame: np.ndarray, reading: OpticalReading | None = None,
                *, streamed: bool = False, original: bool = True):
        self.original.detections = reading.detections if reading else ()
        if original or reading is not None and self.pairs_source_with_detections():
            self.original.show_frame(frame)
        height,width = frame.shape[:2]
        now = monotonic()
        if streamed:
            self.analysis_times.append(now)
        times = self.analysis_times
        fps = (f"{(len(times)-1)/(times[-1]-times[0]):.1f}" if streamed and len(times)>1 and times[-1]>times[0] else "—")
        acquired = getattr(self.video,"measured_fps",None)
        input_rate = f"{acquired:.1f}" if acquired is not None else "—"
        detail = f"{width} × {height} px"
        if streamed:
            detail += f" · Acquisizione {input_rate}/s · Analisi {fps}/s"
        backend = getattr(self.video,"backend","")
        if backend:
            detail += f" · {backend}"
        if getattr(self.video,"unsupported",()):
            detail += "\nParametri rifiutati: " + ", ".join(self.video.unsupported)
        self.source_metrics.setText(detail)
        if now - self.resource_time[0] >= 1.:
            cpu_time = process_time()
            cores = (cpu_time - self.resource_time[1]) / (now - self.resource_time[0])
            self.runtime_status.setText(f"CPU logiche: {cpu_count() or '—'} · Processo: {cores:.2f} CPU equivalenti")
            self.resource_time = (now, cpu_time)
        if reading is not None and streamed and len(times) > 1 and times[-1] - times[-2] > 1.8:
            self.technical_status.setText("Inferenza lenta. Mantieni ferma la posizione oppure prova un altro modello.")
        else:
            self.technical_status.clear()
        self.show_calibration_state()
        self.latest = reading
        self.observed_board.reading = reading
        self.observed_board.update()
        if reading is None:
            self.quality.setText("Caselle analizzate · —")
            return
        assessment = reading.assessment
        if reading.model_name:
            runtime = ("LiteRT · CPU" if reading.model_name == NEURAL_MODELS[3] else
                       "ONNX Runtime · CPUExecutionProvider")
            version = " · 644 × 644 · int8 r1" if reading.model_name == DEFAULT_MODEL else ""
            profile = self.analysis_selector.currentText() if self.assisted_camera and not self.free else "Default"
            self.neural_state.setText(f"{reading.model_name}{version} · Profilo {profile} · {runtime}")
        elif self.assisted_camera:
            self.neural_state.setText(f"Visione classica · Profilo {self.analysis_selector.currentText()} · OpenCV CPU")
        elif self.physical_active and self.hybrid_confirmation.isChecked():
            self.neural_state.setText(f"{HYBRID_MODEL} · in attesa di una casella incerta")
        self.preview.show_frame(reading.rectified,rectified=True,assessment=assessment)
        self.quality.setText(f"Caselle analizzate 64/64 · {len(assessment.pieces)} pezzi · "
                             f"{len(assessment.uncertain)} incerte\nAnalisi {reading.elapsed_ms:.1f} ms")

    def pairs_source_with_detections(self) -> bool:
        return (self.free and self.calibration is not None and self.neural_boxes.isChecked()
                and self.neural_selector.currentText() in DETECTION_MODELS)

    def describe_square(self, square: int):
        if self.latest is None:
            return
        item = self.latest.assessment
        color = item.pieces.get(square)
        label = ("Occlusa" if square in item.occluded else "Incerta" if square in item.uncertain else
                 "Vuota" if color is None else "Bianco" if color else "Nero")
        detected = self.latest.types.get(square)
        inferred = self.observed_board.deduced.get(square)
        if detected:
            kind = f" · {PIECE_NAMES[detected-1]} (visivo)"
        elif inferred and inferred.color == color and square not in item.uncertain:
            kind = f" · {PIECE_NAMES[inferred.piece_type-1]} (dedotto)"
        else:
            kind = ""
        self.square_detail.setText(f"{chess.square_name(square)} · {label}{kind} · Indice {item.scores[square]:.2f}")

    def run(self, callback):
        try:
            callback()
        except (ValueError, RuntimeError, OSError, cv2.error) as exc:
            self.status.setText(str(exc))
            # The tools also live in Calibrazione and Diagnostica, where this label is not visible.
            self.notify(str(exc))

    def stop(self) -> None:
        self.follow_start_requested = False
        self.timer.stop()
        was_live = self.live
        source,self.video = self.video,None
        running,self.read_job = self.read_job,None
        if source is not None:
            if isinstance(source,WebcamStream):
                source.close()
                self.stopping_camera = source
            elif running is not None and not running.done():
                running.add_done_callback(lambda _:source.close())
            else:
                source.close()
        self.stop_button.setEnabled(False)
        self.reset_turn_capture()
        self.live = False
        self.assisted_camera = False
        self.assisted_reader = None
        self.camera_button.setText("Attiva webcam")
        self.camera_devices.setEnabled(True)
        self.camera_scan.setEnabled(self.scan_job is None)
        self.active_device = None
        self.pending_frame = None
        self.original.board_corners = None
        self.original.detections = ()
        self.last_capture_time = None
        self.invalidate_live(None)
        self.preview.select_corners(False)
        self.preview.last_move = None
        self.quality.setText("Caselle classificate · —")
        if was_live:
            self.last_detected.setText("Ultima mossa · —")
            for view in (self.original,self.preview):
                view.frame = None
                view.setText("Webcam arrestata.")

    def shutdown(self):
        self.stop()
        self.scan_cancel.set()
        self.executor.shutdown(wait=False,cancel_futures=True)

    def toggle_camera(self) -> None:
        if self.live:
            self.close_source()
        else:
            self.open_camera(assisted=True)

    def select_analysis_profile(self, name: str) -> None:
        settings, detail = ANALYSIS_PROFILES[name]
        self.analysis_detail.setText(detail)
        self.analysis_selector.setToolTip(f"{detail}. Si applica alla webcam nella partita assistita.")
        self.ready_gate = OpticalStability(settings)
        self.assisted_gate = OpticalStability(settings)
        if self.assisted_camera:
            self.invalidate_live("Qualità aggiornata. Attendi la verifica della posizione.")

    def set_ready(self, instant: float | None) -> None:
        changed = (self.ready_at is None) != (instant is None)
        self.ready_at = instant
        if changed:
            self.status.setProperty("ready", instant is not None)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
            if self.on_assisted_state:
                self.on_assisted_state()

    def close_source(self) -> None:
        was_live = self.live
        self.stop()
        self.status.setText("Webcam disattivata. Attivala per inquadrare la scacchiera." if was_live
                            else "Sorgente chiusa.")

    def reset_turn_capture(self) -> None:
        self.reference_fen = None
        self.baseline_seen = False
        self.reset_reading()

    def reset_reading(self) -> None:
        self.streaming_gate.reset()
        self.changed_since = None
        self.last_read_time = None
        self.observed = None

    def current_reference(self) -> chess.Board | None:
        if self.physical_active or self.free or not self.auto_capture.isChecked() or self.reference is None:
            return None
        board = self.reference()
        if board is not None and board.is_game_over():
            raise VisionError("Partita conclusa. Acquisizione terminata.")
        fen = board.fen() if board is not None else None
        if fen != self.reference_fen:
            self.reset_turn_capture()
            self.reference_fen = fen
        return board

    def halt_capture(self, reason: str) -> None:
        self.stop()
        self.status.setText(reason)
        self.notify(reason)

    def image_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Apri immagine", "", "Immagini (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return None
        self.stop()
        data = np.fromfile(path, dtype=np.uint8)
        frame = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
        if frame is None:
            raise VisionError("Immagine illeggibile.")
        frame = self.options.apply(frame)
        self.display(frame)
        self.preview.show_frame(frame)
        return frame

    def open_empty(self):
        frame = self.image_file()
        if frame is None:
            return
        self.empty = frame
        self.model = self.calibration = None
        self.type_model = None
        self.live_setup = self.orientation_confirmed = self.geometry_lost = False
        self.profile_device = None
        self.calibration = Calibration.detect(frame)
        self.status.setText("Griglia rilevata. Verifica a8 in alto a sinistra o seleziona gli angoli.")
        self.preview.show_frame(self.calibration.rectify(frame),rectified=True)

    def manual_corners(self):
        if self.empty is None:
            raise VisionError("Apri prima la foto della tavola vuota.")
        self.stop()
        self.observed = self.calibration = self.model = None
        self.type_model = None
        self.preview.select_corners(True)
        self.preview.show_frame(self.empty)
        self.status.setText("Clicca i vertici esterni dell'area di gioco in ordine a8, h8, h1, a1.")

    def set_corners(self):
        if self.preview.selecting_corners and len(self.preview.corners) == 4:
            source = self.calibration_frame if self.live_setup else self.empty
            try:
                self.calibration = Calibration.from_corners(source, self.preview.corners)
            except VisionError as exc:
                self.preview.select_corners(True)
                message = f"{exc} Riseleziona a8, h8, h1, a1."
                self.status.setText(message)
                self.calibration_state.setText(message)
                return
            self.model = None
            self.preview.select_corners(False)
            warped = self.calibration.rectify(source)
            self.preview.show_frame(warped,rectified=True)
            if self.live_setup:
                self.calibration_frame = None
                self.orientation_confirmed = light_home_corner(warped)
                self.geometry_lost = False
                if self.orientation_confirmed:
                    self.remember_geometry()
                self.invalidate_live("Angoli acquisiti. Verifica della scacchiera in corso." if self.assisted_camera
                                     else "Angoli acquisiti. Acquisisci la tavola vuota.")
                if not self.orientation_confirmed:
                    self.calibration_state.setText("Verifica l’ordine degli angoli. In questa ripresa h1 risulta scura.")
            else:
                self.status.setText("Geometria impostata. Apri la foto della posizione iniziale.")

    def train(self):
        if self.calibration is None or self.empty is None:
            raise VisionError("Calibra prima la foto della tavola vuota.")
        frame = self.image_file()
        if frame is not None:
            self.model = None
            position = chess.Board().piece_map()
            self.model = ColorModel.fit(self.empty,frame,position,self.calibration)
            self.type_model = TypeModel.fit([(frame,position)],self.calibration,self.model)
            self.orientation_confirmed = True
            self.annotate(frame)
            self.status.setText("Modello di occupazione calibrato.")

    def save(self):
        self.require_profile()
        path, _ = QFileDialog.getSaveFileName(self, "Salva profilo ottico", "", "Profilo (*.json)")
        if path:
            save_live_profile(Path(path), Optics(self.calibration, self.model, self.type_model),
                              self.options, self.camera_index.value())
            self.remember_profile(Path(path))
            self.status.setText("Profilo ottico salvato.")

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Carica profilo ottico", "", "Profilo (*.json)")
        if path:
            self.apply_live_profile(Path(path))
            self.remember_profile(Path(path))

    def remember_profile(self,path: Path):
        if self.profile_pointer:
            self.profile_pointer.parent.mkdir(parents=True,exist_ok=True)
            location, settings = path.resolve(), self.profile_pointer.parent.resolve()
            if location.is_relative_to(settings):
                location = location.relative_to(settings)
            write_json(self.profile_pointer,{"path":str(location)})

    def restore_profile(self):
        if self.profile_pointer and self.profile_pointer.is_file():
            try:
                value = json.loads(self.profile_pointer.read_text(encoding="utf-8"))
                self.apply_live_profile(self.profile_pointer.parent / value["path"])
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.log_live(f"Ultimo profilo ottico indisponibile. {exc}")

    def apply_live_profile(self,path: Path):
        optics,options,index = load_live_profile(path)
        if self.active_device is not None and self.active_device != (index,options):
            self.stop()
        if self.physical_active:
            self.orientation_confirmed = False
            self.invalidate_live(None)
        self.calibration,self.model,self.type_model = optics.calibration,optics.model,optics.type_model
        self.assisted_reader = self.tracking_optics = None
        self.options = options
        self.camera_index.setValue(index)
        self.profile_device = (index,options)
        self.empty = self.observed = None
        self.live_setup = False
        self.orientation_confirmed = True
        self.geometry_lost = False
        self.original.board_corners = None
        self.reset_turn_capture()
        self.invalidate_live("Profilo caricato. Verifica orientamento e posizione prima di giocare.")

    def invalidate_live(self, message: str | None):
        self.generation += 1
        self.physical_gate.reset()
        self.assisted_gate.reset()
        self.ready_gate.reset()
        self.set_ready(None)
        self.stable_at = None
        self.latest = None
        self.observed_board.reading = None
        self.observed_board.update()
        self.show_calibration_state()
        if self.physical_active and self.on_physical:
            self.on_physical(None, None, monotonic())
        if self.online_observer:
            self.online_observer(None, None)
        if message:
            self.status.setText(message)
            self.log_live(message)

    def show_calibration_state(self):
        if self.preview.selecting_corners:
            return
        status = ("griglia persa o coperta" if self.geometry_lost else
                  "da eseguire" if self.calibration is None else
                  "orientamento da confermare" if not self.orientation_confirmed else
                  "profilo neurale pronto" if self.tracking_reader() is not None else
                  "geometria pronta" if self.assisted_camera or self.free and self.neural_selector.currentText() != CLASSIC_MODEL else
                  "apprendimento da completare" if self.model is None else
                  "profilo pronto")
        self.calibration_state.setText(f"Calibrazione · {status}")

    def live_frame(self):
        if self.video is None or self.original.frame is None:
            raise VisionError("Avvia la webcam o apri un flusso locale prima di procedere.")
        if self.live and (self.last_capture_time is None or monotonic()-self.last_capture_time > .55):
            raise VisionError("Attendi un nuovo fotogramma dalla webcam.")
        return self.original.frame.copy()

    def auto_calibrate(self):
        self.live_frame()
        self.begin_live_setup()
        self.status.setText("Ricerca della scacchiera 8×8. Tieni ferma la ripresa.")

    def request_starting_position(self):
        if self.video is None:
            raise VisionError("Apri la webcam e inquadra i 32 pezzi nella posizione iniziale.")
        if self.physical_active:
            raise VisionError("Usa Risincronizza per seguire la partita aperta.")
        if self.can_follow_start is None or not self.can_follow_start():
            raise VisionError("Apri una nuova partita per seguire la posizione iniziale dalla webcam.")
        self.preview.select_corners(False)
        self.free = False
        self.follow_start_requested = True
        self.follow_start_since = monotonic()
        self.geometry_jobs = 0.
        self.invalidate_live("Ricerca della posizione iniziale. Tieni visibili tutti i pezzi.")

    def begin_live_setup(self):
        self.follow_start_requested = False
        self.live_setup = True
        self.calibration = self.model = self.empty = self.type_model = None
        self.assisted_reader = None
        self.tracking_optics = None
        self.calibration_frame = self.candidate = None
        self.profile_device = None
        self.geometry_lost = self.orientation_confirmed = False
        self.geometry_hits = 0
        self.geometry_jobs = 0.
        self.preview.select_corners(False)
        self.invalidate_live(None)

    def select_manual_corners(self) -> None:
        if self.video is None and self.empty is not None:
            self.manual_corners()
        else:
            self.manual_live()

    def manual_live(self):
        frame = self.live_frame()
        self.begin_live_setup()
        self.calibration_frame = frame
        self.preview.select_corners(True)
        self.preview.show_frame(frame)
        instructions = "Seleziona a8, h8, h1, a1 nella vista qui sotto."
        self.status.setText(instructions)
        self.calibration_state.setText(instructions)

    def orient_live(self):
        self.follow_start_requested = False
        if self.calibration is None:
            raise VisionError("Rileva prima la griglia.")
        choices = ["a8 in alto a sinistra","a8 in alto a destra","a8 in basso a destra","a8 in basso a sinistra"]
        choice, ok = QInputDialog.getItem(self,"Orientamento","Dov’è a8 nel quadrilatero dell’immagine?",
                                          choices,0,False)
        if ok:
            self.accept_orientation(self.live_frame(), choices.index(choice))

    def accept_orientation(self, frame, turns: int):
        # Il candidato automatico parte dall'angolo in alto a sinistra.
        # Anche un profilo già ruotato può essere confermato o corretto.
        calibration = self.candidate or self.calibration
        if calibration is None:
            raise VisionError("Rileva prima la griglia.")
        corners = np.asarray(calibration.corners)
        start = int(np.argmin(corners.sum(axis=1)))
        calibration = calibration.rotated(start+turns)
        warped = calibration.rectify(frame)
        if not light_home_corner(warped):
            raise VisionError("Con questo orientamento h1 risulta scura o il contrasto è insufficiente. Controlla a8.")
        if calibration != self.calibration:
            self.empty = self.model = self.type_model = None
        self.calibration = calibration
        self.assisted_reader = None
        self.orientation_confirmed = True
        self.remember_geometry()
        self.preview.show_frame(warped,rectified=True)
        self.invalidate_live("Orientamento confermato. Verifica della scacchiera in corso."
                             if self.assisted_camera or self.online_observer
                             else "Orientamento confermato. Acquisisci la tavola vuota.")

    def export_geometry(self) -> None:
        if self.calibration is None or not self.orientation_confirmed:
            raise VisionError("Conferma la geometria e l’orientamento prima di esportarli.")
        path, _ = QFileDialog.getSaveFileName(self, "Esporta geometria", "", "Profilo (*.json)")
        if path:
            index, options = self.active_device or (self.camera_index.value(), self.options)
            save_geometry(Path(path), self.calibration, options, index)
            self.log_live("Geometria esportata.")

    def import_geometry(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importa geometria", "", "Profilo (*.json)")
        if not path:
            return
        calibration, options, index = load_geometry(Path(path))
        if self.active_device is not None and self.active_device != (index, options):
            self.stop()
        self.options = options
        self.camera_index.setValue(index)
        self.calibration = calibration
        self.profile_device = (index, options)
        self.orientation_confirmed = True
        self.geometry_lost = False
        self.assisted_reader = self.tracking_optics = None
        self.model = self.type_model = None
        self.preview.select_corners(False)
        self.invalidate_live("Geometria importata. Verifica l’inquadratura sulla scacchiera.")
        if self.profile_pointer:
            save_geometry(self.profile_pointer.with_name("live-geometry.json"), calibration, options, index)
        self.preferences_changed.emit()

    def remember_geometry(self) -> None:
        if self.profile_pointer and self.calibration is not None and self.active_device is not None:
            index, options = self.active_device
            try:
                save_geometry(self.profile_pointer.with_name("live-geometry.json"), self.calibration, options, index)
            except OSError as exc:
                self.log_live(f"Profilo geometrico non salvato. {exc}")

    def restore_neural_geometry(self) -> None:
        if not ((self.assisted_camera or self.free or self.online_observer) and self.profile_pointer
                and self.calibration is None and self.active_device is not None):
            return
        path = self.profile_pointer.with_name("live-geometry.json")
        if not path.is_file():
            return
        try:
            calibration, options, index = load_geometry(path)
        except VisionError as exc:
            self.log_live(str(exc))
            return
        if self.active_device == (index, options):
            self.calibration = calibration
            self.orientation_confirmed = True
            self.live_setup = False

    def prepare_hybrid_profile(self) -> None:
        """Prepara la lettura fisica dalla posizione iniziale già schierata."""
        if not self.hybrid_confirmation.isChecked() or self.model is not None:
            return
        frame = self.live_frame()
        optics = None
        if self.calibration is not None:
            try:
                optics = starting_optics(frame, self.calibration)
            except VisionError:
                pass
        if optics is None:
            geometry = self.calibration if self.orientation_confirmed else None
            optics = start_tracking_optics(frame, Path(".local/model-evaluation"), geometry)
            if optics is None:
                raise VisionError("Inquadra i 32 pezzi nella posizione iniziale e lascia visibili tutti i bordi.")
        self.adopt_starting_reader(optics)
        self.invalidate_live("Posizione iniziale riconosciuta. Puoi avviare la partita assistita.")
        self.display(frame, optics.read(frame))

    def adopt_starting_reader(self, optics: Optics | NeuralFreeOptics) -> None:
        same_geometry = self.calibration == optics.calibration
        self.calibration = optics.calibration
        if isinstance(optics, Optics):
            self.model, self.type_model = optics.model, optics.type_model
            self.tracking_optics = None
        else:
            if not self.assisted_camera or not same_geometry:
                self.model = self.type_model = None
            self.tracking_optics = optics
        self.orientation_confirmed = True
        self.live_setup = False
        self.geometry_lost = False
        self.profile_device = self.active_device
        self.remember_geometry()

    def capture_empty(self):
        self.follow_start_requested = False
        frame = self.live_frame()
        if self.calibration is None or not self.orientation_confirmed:
            raise VisionError("Rileva i quattro angoli e conferma l'orientamento.")
        if grid_alignment(self.calibration.rectify(frame)) < .36:
            raise VisionError("Allineamento incerto. Libera la scacchiera e ricontrolla gli angoli.")
        self.empty = frame
        self.invalidate_live("Tavola vuota acquisita. Disponi i 32 pezzi nella posizione iniziale e apprendi.")

    def train_live(self):
        frame = self.live_frame()
        if self.empty is None or self.calibration is None or not self.orientation_confirmed:
            raise VisionError("Conferma l'orientamento e acquisisci la tavola vuota prima di apprendere.")
        position = chess.Board().piece_map()
        model = ColorModel.fit(self.empty,frame,position,self.calibration)
        types = TypeModel.fit([(frame,position)],self.calibration,model)
        reading = Optics(self.calibration,model,types).read(frame)
        reading.assessment.require_clear()
        self.model,self.type_model = model,types
        self.profile_device = self.active_device
        self.live_setup = False
        self.geometry_lost = False
        self.live_mode.setCurrentIndex(0)
        self.invalidate_live("Posizione iniziale verificata su 64 caselle. Salva il profilo o avvia la partita.")
        self.display(frame,reading)

    def add_piece_photo(self):
        self.require_profile()
        choices = ["Foto locale","Fotogramma corrente"]
        source,ok = QInputDialog.getItem(self,"Campione aggiuntivo","Sorgente dell'immagine",choices,0,False)
        if not ok:
            return
        if source == choices[0]:
            path,_ = QFileDialog.getOpenFileName(self,"Foto nello stesso orientamento","",
                                                "Immagini (*.png *.jpg *.jpeg *.bmp)")
            if not path:
                return
            image = self.options.apply(cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR))
        else:
            image = self.live_frame()
        name,ok = QInputDialog.getItem(self,"Casella del pezzo","Casella",chess.SQUARE_NAMES,0,False)
        if not ok:
            return
        square = chess.parse_square(name)
        labels = {f"{kind.capitalize()} · {'Bianco' if color else 'Nero'}":chess.Piece(i+1,color)
                  for color in (chess.WHITE,chess.BLACK) for i,kind in enumerate(PIECE_NAMES)}
        label,ok = QInputDialog.getItem(self,"Tipo e colore","Pezzo visibile nella casella",list(labels),0,False)
        if not ok:
            return
        optical = self.reader()
        reading = optical.read(image)
        piece = labels[label]
        if (grid_alignment(reading.rectified) < .36 or square in reading.assessment.uncertain
                or reading.assessment.pieces.get(square) != piece.color):
            raise VisionError("Foto incompatibile con la casella, il colore o l'inquadratura del profilo.")
        extra = TypeModel.fit([(image,{square:piece})],self.calibration,self.model)
        current = self.type_model
        self.type_model = (TypeModel(np.concatenate((current.samples,extra.samples)),
                                   np.concatenate((current.colors,extra.colors)),
                                   np.concatenate((current.labels,extra.labels))) if current else extra)
        self.invalidate_live("Campione appreso. Salva il profilo per conservarlo.")

    def toggle_free(self):
        if self.physical_active:
            raise VisionError("Arresta la partita fisica prima di usare il riconoscimento libero.")
        self.free = not self.free
        if self.free:
            self.restore_neural_geometry()
        self.invalidate_live(None)
        self.reset_turn_capture()
        self.observed_board.deduced = {}
        self.live_sync.setText("Riconoscimento libero · partita separata" if self.free else "Sincronizzazione · —")
        self.log_live("Riconoscimento libero attivo." if self.free else "Riconoscimento libero chiuso.")

    def select_neural_model(self, index: int) -> None:
        name = self.neural_selector.itemText(index)
        self.classic_tools.setVisible(name == CLASSIC_MODEL)
        self.follow_start_requested = False
        self.observed_board.deduced = {}
        self.neural_state.setText(f"{name} · Default · in attesa di inferenza")
        if self.assisted_camera:
            self.assisted_reader = None
            self.pending_frame = None
            self.geometry_jobs = 0.
            self.follow_start_since = monotonic()
            self.invalidate_live("Cambio modello. Attendi una nuova verifica della posizione.")
            if self.physical_active and self.on_model_changed:
                self.on_model_changed()
        elif self.physical_active:
            self.invalidate_live("Verifica la posizione confermata prima di riprendere.")
        elif self.free:
            self.restore_neural_geometry()
            self.invalidate_live(None)

    def export_fen(self):
        if not self.free or self.latest is None:
            raise VisionError("Attiva il riconoscimento libero e inquadra una posizione leggibile.")
        reading = self.latest
        pieces = reading.assessment.require_clear()
        dialog = QDialog(self)
        dialog.setWindowTitle("Metadati della posizione FEN")
        form = QFormLayout(dialog)
        turn = QComboBox()
        turn.addItems(["Seleziona il turno","Bianco","Nero"])
        form.addRow("Turno",turn)
        fields = [QLineEdit() for _ in range(4)]
        for title,field,hint in zip(("Arrocco","En passant","Semimosse","Numero mossa"),fields,
                                    ("KQkq oppure -","es. e3 oppure -","es. 0","es. 1")):
            field.setPlaceholderText(hint)
            form.addRow(title,field)
        self._dialog_buttons(dialog,form)
        accepted = dialog.exec()
        values = [field.text().strip() for field in fields]
        turn_index = turn.currentIndex()
        dialog.deleteLater()
        if not accepted:
            return
        if not turn_index or not all(values):
            raise VisionError("Specifica tutti i metadati FEN.")
        fen = observed_fen(pieces,reading.types,turn_index==1,values[0],values[1],
                           int(values[2]),int(values[3]))
        path,_ = QFileDialog.getSaveFileName(self,"Esporta FEN","","Posizione (*.fen)")
        if path:
            Path(path).write_text(fen+"\n",encoding="utf-8")
            self.log_live("Posizione osservata esportata.")

    def require_profile(self):
        if self.calibration is None or self.model is None:
            raise VisionError("Calibra la visione oppure carica un profilo ottico.")

    def require_file_profile(self) -> None:
        if self.free and self.neural_selector.currentText() != CLASSIC_MODEL:
            if self.calibration is None:
                raise VisionError("Calibra una sorgente della stessa risoluzione prima dell’analisi neurale.")
        else:
            self.require_profile()

    def photo(self):
        self.require_file_profile()
        frame = self.image_file()
        if frame is not None:
            if self.free:
                reader = self.reader()
                if frame.shape[:2] != (reader.calibration.height, reader.calibration.width):
                    raise VisionError("La foto e il profilo geometrico hanno risoluzioni diverse.")
                self.display(frame, reader.read(frame))
                self.log_live("Foto analizzata in riconoscimento libero.")
                return
            self.observed = self.annotate(frame)
            self.status.setText(f"Foto analizzata. Pezzi osservati: {len(self.observed)}. Puoi confermare la lettura.")

    def play(self):
        self.require_file_profile()
        path, _ = QFileDialog.getOpenFileName(self, "Apri video", "", "Video (*.avi *.mp4 *.mov *.mkv)")
        if path:
            self.stop()
            self.video = VideoCamera.from_file(path) if self.options == CameraOptions() else VideoCamera.from_file(path,self.options)
            self.start_stream()

    def play_images(self):
        self.require_file_profile()
        names,_ = QFileDialog.getOpenFileNames(self,"Apri sequenza","", "Immagini (*.png *.jpg *.jpeg *.bmp)")
        if names:
            self.stop()
            self.video = ImageSequence(tuple(sorted(map(Path,names))),self.options)
            self.start_stream()

    def configure_source(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Impostazioni della sorgente")
        form = QFormLayout(dialog)
        current = self.options
        entries = {}
        for label,key in (("Larghezza px","width"),("Altezza px","height"),("Fotogrammi/s","fps"),
                          ("Esposizione","exposure"),("Luminosità","brightness"),("Fuoco manuale","focus")):
            value = getattr(current,key)
            field = QLineEdit("" if value is None else str(value))
            field.setPlaceholderText("Predefinito")
            entries[key] = field
            form.addRow(label,field)
        rotation = QComboBox()
        rotation.addItems(["0","90","180","270"])
        rotation.setCurrentText(str(current.rotation))
        form.addRow("Rotazione °",rotation)
        roi = QLineEdit("" if current.roi is None else ",".join(map(str,current.roi)))
        roi.setPlaceholderText("X, Y, larghezza, altezza")
        form.addRow("Area di interesse px",roi)
        backend = QComboBox()
        for name,code in (("Automatico",cv2.CAP_ANY),("DirectShow",cv2.CAP_DSHOW),("Media Foundation",cv2.CAP_MSMF)):
            backend.addItem(name,code)
        backend.setCurrentIndex(backend.findData(current.backend))
        form.addRow("Backend",backend)
        settle = QDoubleSpinBox()
        settle.setRange(0,10)
        settle.setValue(self.MOVE_SETTLE_SECONDS)
        form.addRow("Stabilizzazione in secondi",settle)
        frames = QSpinBox()
        frames.setRange(2,60)
        frames.setValue(self.physical_stability.frames)
        form.addRow("Fotogrammi stabili minimi",frames)
        self._dialog_buttons(dialog,form)
        try:
            if dialog.exec():
                values = {key:field.text().strip() for key,field in entries.items()}
                options = CameraOptions(int(values["width"] or 0),int(values["height"] or 0),float(values["fps"] or 0),
                                        int(rotation.currentText()),tuple(map(int,roi.text().split(","))) if roi.text().strip() else None,
                                        float(values["exposure"]) if values["exposure"] else None,
                                        float(values["brightness"]) if values["brightness"] else None,
                                        float(values["focus"]) if values["focus"] else None,backend.currentData())
                self.stop()
                self.options = options
                self.MOVE_SETTLE_SECONDS = settle.value()
                self.physical_stability = StabilitySettings(frames.value(), settle.value())
                self.physical_gate = OpticalStability(self.physical_stability)
                self.status.setText("Impostazioni applicate alla prossima acquisizione. Verifica il profilo ottico.")
                self.preferences_changed.emit()
        finally:
            dialog.deleteLater()

    def configure_virtual(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Telecamera virtuale")
        form = QFormLayout(dialog)
        values = asdict(self.virtual_settings)
        fields = {}
        for label,key,low,high in (
            ("Larghezza px","width",320,3840),("Altezza px","height",240,2160),
            ("Altezza ottica mm","altitude",150,2500),("Spostamento X mm","x_offset",-400,400),
            ("Spostamento Y mm","y_offset",-400,400),("Rotazione °","roll",-180,180),
            ("Campo diagonale °","diagonal_fov",25,110),("Illuminazione","light",.35,1.7),
            ("Rumore","noise",0,25),("Sfocatura","blur",0,20),
            ("Riflesso","glare",0,1),("Ombra","shadow",0,1),("Tonalità del legno","wood",0,1),
        ):
            field = QSpinBox() if key in ("width","height") else QDoubleSpinBox()
            field.setRange(low,high)
            field.setValue(values[key])
            fields[key] = field
            form.addRow(label,field)
        settle = QDoubleSpinBox()
        settle.setRange(0.,10.)
        settle.setValue(self.virtual_stability.seconds)
        form.addRow("Stabilizzazione in secondi",settle)
        self._dialog_buttons(dialog,form)
        try:
            if dialog.exec():
                self.virtual_settings = VirtualCameraSettings(**{key:field.value() for key,field in fields.items()})
                self.virtual_stability = StabilitySettings(seconds=settle.value())
                self.status.setText("Impostazioni applicate al prossimo avvio della camera virtuale.")
        finally:
            dialog.deleteLater()

    @staticmethod
    def _dialog_buttons(dialog, form):
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)

    def open_camera(self, *, assisted: bool = False) -> None:
        self.require_released_camera()
        if self.live:
            raise VisionError("La webcam è già attiva. Arrestala prima di cambiare dispositivo.")
        index = self.camera_index.value()
        if not assisted:
            answer = QMessageBox.question(
                self, "Autorizza la webcam",
                f"Aprire la webcam fisica {index} per acquisire immagini in locale?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        if self.scan_job is not None:
            raise VisionError("Attendi la fine della ricerca delle videocamere.")
        self.stop()
        self.video = WebcamStream(index,self.options if self.options != CameraOptions() else None)
        self.live = True
        self.assisted_camera = assisted
        self.free = False
        self.camera_button.setText("Disattiva webcam")
        self.camera_devices.setEnabled(False)
        self.camera_scan.setEnabled(False)
        self.active_device = (index,self.options)
        if self.profile_device is not None and self.active_device != self.profile_device:
            self.begin_live_setup()
            self.log_live("Sorgente o impostazioni cambiate. È richiesta una calibrazione.")
        self.restore_neural_geometry()
        self.start_stream()
        if assisted:
            self.follow_start_since = monotonic()
            self.geometry_jobs = 0.
            self.status.setText("Ricerca della scacchiera. Inquadra tutti e quattro gli angoli.")
        elif not self.online_observer and not self.free and self.can_follow_start is not None and self.can_follow_start():
            self.request_starting_position()

    def require_released_camera(self):
        if self.stopping_camera is not None:
            if not self.stopping_camera.released.is_set():
                raise VisionError("Attendi il rilascio della webcam da parte del driver.")
            self.stopping_camera = None

    def choose_device(self):
        index = self.camera_devices.currentData()
        if index is not None:
            self.camera_index.setValue(index)

    def sync_device_selection(self, index: int) -> None:
        row = self.camera_devices.findData(index)
        with QSignalBlocker(self.camera_devices):
            if row < 0:
                row = self.camera_devices.count()
                self.camera_devices.addItem(f"Webcam {index}", index)
            self.camera_devices.setCurrentIndex(row)

    def find_devices(self):
        self.require_released_camera()
        if self.video is not None or self.scan_job is not None:
            raise VisionError("Chiudi la sorgente e attendi eventuali ricerche in corso.")
        answer = QMessageBox.question(self,"Ricerca webcam",
                                      "Verificare l’apertura degli indici da 0 a 5 senza acquisire immagini?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.scan_cancel.clear()
        self.scan_job = Future()
        self.camera_scan.setEnabled(False)
        Thread(target=self.scan_in_background,args=(self.scan_job,self.options),daemon=True,
               name="robochess-camera-list").start()
        self.status.setText("Ricerca delle videocamere…")
        QTimer.singleShot(60,self.poll_devices)

    def scan_in_background(self, job, options):
        try:
            job.set_result(self.scan_devices(options,self.scan_cancel))
        except Exception as exc:
            job.set_exception(exc)

    @staticmethod
    def scan_devices(options, cancelled):
        devices = []
        for index in range(6):
            if cancelled.is_set():
                break
            try:
                camera = VideoCamera.from_device(index,authorized=True,options=CameraOptions(backend=options.backend))
            except (VisionError, OSError, cv2.error):
                continue
            try:
                devices.append((index,getattr(camera,"backend","")))
            finally:
                camera.close()
        return devices

    def poll_devices(self):
        if self.scan_job is None or self.scan_cancel.is_set():
            return
        if not self.scan_job.done():
            QTimer.singleShot(60,self.poll_devices)
            return
        job,self.scan_job = self.scan_job,None
        self.camera_scan.setEnabled(not self.live)
        self.run(lambda: self.show_devices(job.result()))

    def show_devices(self, devices):
        with QSignalBlocker(self.camera_devices):
            self.camera_devices.clear()
            for index, backend in devices:
                suffix = f" · {backend}" if backend else ""
                self.camera_devices.addItem(f"Webcam {index}{suffix}", index)
            if not devices:
                for index in range(6):
                    self.camera_devices.addItem(f"Webcam {index}", index)
        self.sync_device_selection(self.camera_index.value())
        if devices:
            self.status.setText(f"Videocamere trovate: {len(devices)}. Scegline una dal menu Webcam.")
        else:
            self.status.setText("Nessuna videocamera rilevata. Controlla il collegamento e riprova.")

    def start_stream(self) -> None:
        self.frame_number = 0
        self.analysis_times.clear()
        self.next_analysis = 0.
        self.pending_frame = None
        self.original.frame = None
        self.original.setText("Attesa del primo fotogramma…")
        if self.live:
            self.preview.frame = None
            self.preview.setText("In attesa della griglia della scacchiera…")
        self.stop_button.setEnabled(True)
        self.timer.start(25 if self.live else max(15,round(1000/self.options.fps)) if self.options.fps else 45)
        self.status.setText("Attesa del primo fotogramma…")

    def next_frame(self):
        if self.video is None:
            return
        try:
            board = self.current_reference()
        except (ValueError, RuntimeError, OSError) as exc:
            self.halt_capture(str(exc))
            return
        try:
            frame = self.video.read()
            result = self.process_frame(frame,*self.analysis_arguments())
        except (ValueError, RuntimeError, EOFError, OSError, cv2.error) as exc:
            self.end_stream(exc)
            return
        self.consume_result(result,board)

    def reader(self):
        if self.physical_active and (tracking := self.tracking_reader()) is not None:
            return tracking
        if self.free and self.calibration and self.neural_selector.currentText() != CLASSIC_MODEL:
            return NeuralFreeOptics(self.calibration, self.neural_selector.currentText(), Path(".local/model-evaluation"))
        return Optics(self.calibration,self.model,self.type_model) if self.calibration and self.model else None

    def tracking_reader(self) -> NeuralFreeOptics | None:
        current = self.tracking_optics
        if (current is not None and self.hybrid_confirmation.isChecked()
                and self.calibration == current.calibration):
            return current
        return None

    def continue_with_neural_tracking(self) -> None:
        if self.model is None or self.latest is None:
            return
        geometry = self.latest.rectified_calibration or self.calibration
        if geometry is not None:
            self.calibration = geometry
            self.tracking_optics = NeuralFreeOptics(geometry, NEURAL_MODELS[3], Path(".local/model-evaluation"))
            self.show_calibration_state()

    def check_alignment(self):
        return self.live or self.physical_active or self.live_setup or self.free

    def wants_detection(self):
        now = monotonic()
        if (self.follow_start_requested or
                ((self.live or self.live_setup) and self.calibration is None and not self.preview.selecting_corners)):
            if now >= self.geometry_jobs:
                self.geometry_jobs = now + .6
                return True
        return False

    def analysis_arguments(self):
        if self.online_observer:
            calibration = self.calibration
            reader = (NeuralFreeOptics(calibration, DEFAULT_MODEL, Path(".local/model-evaluation"),
                                      orient_chessq=True)
                      if calibration and self.orientation_confirmed and not self.preview.selecting_corners else None)
            return reader, True, self.wants_detection()
        if self.assisted_camera and not self.free:
            now = monotonic()
            detect = (not self.preview.selecting_corners and self.assisted_reader is None and
                      (not self.physical_active or self.orientation_confirmed) and now >= self.geometry_jobs)
            if detect:
                self.geometry_jobs = now + .6
            geometry = self.calibration if self.orientation_confirmed else None
            return (self.assisted_reader, True, detect, False, geometry,
                    None, None, None, None, None,
                    (self.neural_selector.currentText(), Path(".local/model-evaluation"), self.physical_active,
                     Optics(geometry, self.model, self.type_model) if geometry and self.model else None))
        detect = self.wants_detection()
        follow_start = self.follow_start_requested and detect
        models = Path(".local/model-evaluation")
        reference = self.physical_alignment_reference() if self.physical_active and self.physical_alignment_reference else None
        hybrid = self.physical_active and self.hybrid_confirmation.isChecked()
        confirmed = self.physical_neural_reference() if hybrid and self.physical_neural_reference else None
        return (self.reader(), self.check_alignment(), detect,
                follow_start, self.calibration, reference,
                models if hybrid else None,
                models if follow_start else None,
                models if follow_start and self.hybrid_confirmation.isChecked() else None,
                confirmed)

    @staticmethod
    def process_frame(frame, optics, aligned, detect, follow_start=False, calibration=None,
                      alignment_reference=None, hybrid_models=None, startup_models=None, tracking_models=None,
                      neural_reference=None, assisted=None):
        if frame is None:
            return None,None,None,None,None
        reading = candidate = score = starting = None
        if assisted is not None:
            name, models, playing, classical = assisted
            if optics is None and detect:
                starting, reading = assisted_starting_reader(frame, name, models, calibration, playing, classical)
                if starting is not None:
                    score = grid_alignment(reading.rectified)
            elif optics is not None:
                geometry = optics.calibration
                if frame.shape[:2] != (geometry.height, geometry.width):
                    score = 0.
                else:
                    score = grid_alignment(geometry.rectify(frame))
                    if score >= .36:
                        reading = optics.read(frame)
            return frame, reading, score, None, starting
        usable = (follow_start and calibration is not None
                  and frame.shape[:2] == (calibration.height, calibration.width)
                  and grid_alignment(calibration.rectify(frame)) >= .36)
        if usable:
            try:
                starting = starting_optics(frame, calibration, optics)
            except VisionError:
                pass
        if follow_start and starting is None:
            if startup_models is not None:
                starting = neural_starting_optics(frame, startup_models)
            if starting is None and tracking_models is not None:
                starting = start_tracking_optics(frame, tracking_models)
            if starting is None:
                candidate, starting = detect_starting_board(frame)
            else:
                candidate = starting.calibration
        elif detect and not follow_start:
            try:
                candidate = detect_board(frame)
            except VisionError:
                pass
        if optics:
            calibration = optics.calibration
            if aligned and frame.shape[:2] != (calibration.height,calibration.width):
                score = 0.
            else:
                reading = optics.read(frame)
                if aligned:
                    score = grid_alignment(reading.rectified)
                    if (alignment_reference is not None and isinstance(optics, Optics) and optics.model.foreground
                            and (score < .60 or len(reading.assessment.uncertain) >= 4)):
                        corrected = optics.reread_aligned(frame, reading, alignment_reference)
                        if corrected is not None:
                            corrected_score = grid_alignment(corrected.rectified)
                            if (corrected_score >= max(.55, score + .10)
                                    and len(corrected.assessment.uncertain) <= len(reading.assessment.uncertain)):
                                reading, score = corrected, corrected_score
                    if hybrid_models is not None and score >= .55 and isinstance(optics, Optics):
                        geometry = reading.rectified_calibration or calibration
                        reading = hybrid_reading(frame, geometry, reading, optics.model, hybrid_models)
                        if alignment_reference is not None and neural_reference is not None:
                            reading = recover_tracking_reading(frame, geometry, reading, alignment_reference,
                                                               neural_reference, hybrid_models)
                    elif (isinstance(optics, NeuralFreeOptics) and optics.name == NEURAL_MODELS[3]
                          and score >= .55 and alignment_reference is not None and neural_reference is not None):
                        reading = guard_tracking_reading(reading, alignment_reference, neural_reference, optics.models,
                                                         frame=frame, calibration=calibration)
        return frame,reading,score,candidate,starting

    @staticmethod
    def process_source(source, *arguments):
        return VisionPanel.process_frame(source.read(),*arguments)

    def queue_frame(self):
        if self.video is None:
            return
        try:
            board = None if self.online_observer else self.current_reference()
        except (ValueError,RuntimeError,OSError) as exc:
            self.halt_capture(str(exc))
            return
        job = self.read_job
        try:
            if self.live:
                new_frame = self.video.read()
                if new_frame is not None:
                    self.pending_frame = new_frame
                    self.last_capture_time = monotonic()
                    if not self.pairs_source_with_detections():
                        self.original.show_frame(new_frame)
                elif self.last_capture_time is not None and monotonic()-self.last_capture_time > .55:
                    if self.online_observer:
                        self.invalidate_live("Fotogrammi in ritardo. Attendi una lettura stabile.")
                        self.last_capture_time = None  # Invalida una volta fino alla prossima lettura.
                    elif self.stable_at is not None:
                        self.invalidate_live("Fotogrammi in ritardo. Attendi una lettura stabile.")
                    elif self.ready_at is not None:
                        self.invalidate_live("Fotogrammi in ritardo. Attendi una lettura stabile.")
            if job is not None and job.done():
                self.read_job = None
                result = job.result()
                if self.job_generation == self.generation:
                    self.consume_result(result,board,original=not self.live)
            if self.read_job is not None or self.video is None:
                return
            if self.live and (self.pending_frame is None or monotonic() < self.next_analysis):
                return
            arguments = self.analysis_arguments()
            self.job_generation = self.generation
            if self.live:
                frame,self.pending_frame = self.pending_frame,None
                self.next_analysis = monotonic() + .075
                self.read_job = self.executor.submit(self.process_frame,frame,*arguments)
            else:
                self.read_job = self.executor.submit(self.process_source,self.video,*arguments)
        except (ValueError,RuntimeError,EOFError,OSError,cv2.error) as exc:
            self.end_stream(exc)

    def end_stream(self, exc):
        last_sample = None if self.live or self.auto_capture.isChecked() else self.observed
        self.stop()
        self.observed = last_sample
        detail = (f" Disponibile l'ultima lettura stabile del file (fotogramma {self.frame_number})."
                  if last_sample is not None else "")
        reason = f"Lettura terminata. {exc}{detail}"
        self.status.setText(reason)
        self.log_live(reason)
        if self.auto_capture.isChecked() or self.physical_active:
            self.notify(reason)

    def consume_result(self, result, board, *, original=True):
        frame,reading,score,detected,starting = result
        if self.assisted_camera and not self.free and starting is not None:
            self.assisted_reader = starting
            self.adopt_starting_reader(starting)
            self.log_live("Geometria e orientamento verificati.")
        if starting is not None and self.follow_start_requested:
            self.follow_start_requested = False
            if self.can_follow_start and self.can_follow_start() and self.on_starting_position:
                self.adopt_starting_reader(starting)
                self.on_starting_position()
                self.consume(frame,starting.read(frame),board,original=original)
                return
        if detected is not None and self.calibration is None:
            self.accept_detection(detected,frame)
        if score is not None and score < .36:
            newly_lost = not self.geometry_lost
            self.geometry_lost = True
            self.original.board_corners = None
            if self.assisted_camera and not self.physical_active:
                self.assisted_reader = None
                self.orientation_confirmed = False
                self.follow_start_since = monotonic()
            if newly_lost:
                self.invalidate_live("Griglia coperta o disallineata. Libera il campo e verifica l'inquadratura.")
            self.display(frame,streamed=True,original=original)
            return
        if self.geometry_lost and reading is not None:
            self.geometry_lost = False
            self.log_live("Griglia nuovamente allineata. Verifica la posizione.")
        if reading is not None and self.calibration and self.live:
            self.original.board_corners = (reading.rectified_calibration or self.calibration).corners
        self.consume(frame,reading,board,original=original)

    def accept_detection(self, detected, frame):
        if self.candidate is None or np.max(np.abs(np.asarray(self.candidate.corners)-detected.corners)) > 5:
            self.geometry_hits = 0
        self.candidate = detected
        self.geometry_hits += 1
        if self.geometry_hits >= 2:
            self.calibration = detected
            self.live_setup = True
            self.original.board_corners = detected.corners
            self.preview.show_frame(detected.rectify(frame),rectified=True)
            self.log_live("Griglia 8×8 rilevata. Conferma l’orientamento.")

    def consume(self, frame, reading, board, *, original=True):
        if frame is None:
            return
        if original and self.live:
            self.last_capture_time = monotonic()
        self.frame_number += 1
        if self.online_observer:
            self.display(frame, reading, streamed=True, original=original)
            self.online_observer(reading, frame)
            return
        if reading is not None and self.physical_active and self.refine_physical:
            reading = self.refine_physical(reading)
        self.display(frame,reading,streamed=True,original=original)
        if self.assisted_camera and not self.free and not self.physical_active:
            self.consume_ready(reading)
            return
        if self.follow_start_requested:
            message = ("Posizione iniziale da verificare. Inquadra i 32 pezzi e lascia visibili le caselle."
                       if self.calibration else "Ricerca della scacchiera con i pezzi schierati.")
            if monotonic() - self.follow_start_since >= 5.:
                message = ("Posizione iniziale non verificata. Controlla che ci siano tutti i pezzi e alza un po’ la webcam."
                           if self.calibration else
                           "Griglia non rilevata. Alza o centra la webcam e mostra tutti e quattro gli angoli.")
                message += " La ricerca continua."
            self.status.setText(message)
            return
        if reading is None:
            if self.physical_active and self.on_physical:
                self.on_physical(None, None, monotonic())
            if not self.live_setup and self.calibration is None:
                self.preview.show_frame(frame)
                self.status.setText("Anteprima webcam. Ricerca automatica o calibrazione manuale.")
            elif self.calibration and not self.orientation_confirmed:
                self.status.setText("Griglia rilevata. Conferma l’orientamento prima dell’apprendimento.")
            return
        if self.physical_active:
            self.consume_physical(reading)
            return
        if self.free:
            self.status.setText("Riconoscimento libero · osservazioni dal fotogramma.")
            return
        if self.auto_capture.isChecked() and board is None:
            self.status.setText("In attesa del prossimo turno del giocatore.")
            return
        now = monotonic()
        if self.last_read_time is not None and now - self.last_read_time > 0.5:
            self.reset_reading()
        self.last_read_time = now
        previous = self.streaming_gate.last_time
        # Su Windows 3.12 due letture distinte possono condividere lo stesso tick.
        instant = nextafter(previous,float("inf")) if previous is not None and 0 <= previous-now < 1e-6 else now
        gate = self.streaming_gate.update(reading,instant)
        sample = reading.assessment.pieces
        if gate is not OpticalState.STABLE:
            self.observed = None
            self.changed_since = None
            self.status.setText(gate.value)
        elif board is None:
            self.observed = sample
            self.status.setText("Posizione stabile. Puoi acquisire la mossa.")
        else:
            self.track_turn(board, sample)

    def consume_ready(self, reading: OpticalReading | None) -> None:
        if reading is None:
            self.ready_gate.reset()
            self.set_ready(None)
            if not self.preview.selecting_corners:
                if self.follow_start_since and monotonic() - self.follow_start_since >= 8.:
                    self.status.setText("Posizione iniziale da verificare. Inquadra tutti i pezzi e riduci i riflessi. "
                                        "Se la ricerca continua, usa la scheda Calibrazione.")
                else:
                    self.status.setText("Ricerca della posizione iniziale. Inquadra i 32 pezzi e tutti e quattro gli angoli.")
            return
        now = monotonic()
        previous = self.ready_gate.last_time
        if previous is not None and now <= previous:
            now = nextafter(previous, float("inf"))
        gate = self.ready_gate.update(reading, now)
        initial = chess.Board().piece_map()
        exact_types = {square: piece.piece_type for square, piece in initial.items()}
        types_match = (reading.types == exact_types if reading.model_name else
                       all(exact_types.get(square) == kind for square, kind in reading.types.items()))
        ready = (gate is OpticalState.STABLE and reading.assessment.pieces == colors(initial) and types_match)
        self.set_ready(now if ready else None)
        if ready:
            self.status.setText("Scacchiera riconosciuta · Pronto per giocare")
        elif gate is OpticalState.STABLE:
            self.status.setText("Ripristina la posizione iniziale con tutti i 32 pezzi.")
        else:
            warnings = self.technical_status.text()
            self.status.setText(f"{gate.value} · {warnings}" if warnings else gate.value)

    def consume_physical(self, reading):
        if self.on_physical is None:
            return
        now = monotonic()
        stability = self.assisted_gate if self.assisted_camera else self.physical_gate
        previous = stability.last_time
        if previous is not None and now-previous > (2. if self.assisted_camera else .55):
            stability.reset()
        elif previous is not None and now <= previous:
            now = nextafter(previous,float("inf"))
        if self.assisted_camera and reading.model_name:
            # Require the observed piece types to stay stable as well as occupancy.
            reading = replace(reading, neural_support=tuple(sorted(reading.types)))
        gate = stability.update(reading,now)
        warnings = self.technical_status.text()
        self.status.setText(f"{gate.value} · {warnings}" if warnings else gate.value)
        self.stable_at = now if gate is OpticalState.STABLE else None
        self.on_physical(reading if self.stable_at is not None else None, reading, now)

    def track_turn(self, board: chess.Board, sample: dict[int, bool]) -> None:
        if sample == colors(board.piece_map()):
            self.baseline_seen = True
            self.changed_since = None
            self.observed = None
            self.status.setText("Posizione di partenza verificata. Esegui la tua mossa.")
            return
        if not self.baseline_seen:
            self.status.setText("Mostra la posizione corrente prima di eseguire la mossa.")
            return
        if self.changed_since is None:
            self.changed_since = monotonic()
        if monotonic() - self.changed_since < self.MOVE_SETTLE_SECONDS:
            self.status.setText("Verifica della posizione dopo la mossa…")
            return
        try:
            move = infer_move(board, sample)
        except AmbiguousMove:
            if self.observed is None:
                self.notify("Promozione da confermare nella scheda Visione.")
            self.observed = sample
            self.status.setText("Promozione. Controlla tipo e colore del pezzo, poi acquisisci la posizione.")
        except VisionError as exc:
            self.observed = None
            self.status.setText(str(exc))
        else:
            self.status.setText(f"Mossa riconosciuta: {move.uci()}.")
            self.preview.last_move = move
            self.last_detected.setText(f"Ultima mossa · {move.uci()} · legale")
            self.preview.redraw()
            changed = [s for s in (move.from_square,move.to_square)]
            score = min(self.latest.assessment.scores[s] for s in changed)
            mode = tuple(RecognitionMode)[self.recognition.currentIndex()]
            if mode is RecognitionMode.MANUAL or score < (.52 if mode is RecognitionMode.CONFIRM_UNCERTAIN else .30):
                self.observed = sample
                self.status.setText(f"Conferma {move.uci()} · indice {score:.2f}")
                return
            self.reset_turn_capture()
            self.submit_stream_sample(sample)

    def submit_stream_sample(self, sample: dict[int, bool]) -> None:
        # I dialoghi Qt avviano un ciclo eventi annidato. Sospendere il timer
        # impedisce a un nuovo fotogramma di inviare la stessa mossa due volte.
        self.timer.stop()
        try:
            self.accept(sample)
            self.current_reference()
        except (ValueError, RuntimeError, OSError) as exc:
            self.halt_capture(str(exc))
            return
        if self.video is not None:
            self.timer.start()

    def use(self):
        if self.physical_active or self.free:
            raise VisionError("Usa i controlli della modalità dal vivo per confermare o esportare la posizione.")
        if self.observed is None:
            raise VisionError("Serve una foto valida o una posizione stabile nella ripresa.")
        sample = self.observed
        if self.auto_capture.isChecked() and self.video is not None:
            self.submit_stream_sample(sample)
        else:
            self.stop()
            self.accept(sample)
