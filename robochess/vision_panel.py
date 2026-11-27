"""Banco ottico per calibrare su immagini locali e leggere una sequenza."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict
from math import hypot, nextafter
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic

import chess
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSizePolicy, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from .autonomy import RecognitionMode
from .optics import OpticalReading, OpticalStability, OpticalState, Optics, StabilitySettings, TypeModel
from .vision import (AmbiguousMove, Calibration, CameraOptions, ColorModel, FrameAssessment, ImageSequence,
                     VideoCamera, VisionError, colors, infer_move, load_profile, save_profile)
from .virtual_camera import VirtualCameraSettings


class WebcamStream:
    """Il driver della webcam può bloccarsi. Il ciclo Qt interroga la coda senza attendere."""

    def __init__(self, index: int, options: CameraOptions | None = None) -> None:
        self._closed = Event()
        self._request = Event()
        self._results: SimpleQueue[np.ndarray | Exception] = SimpleQueue()
        self._deadline = monotonic() + 5.0
        self._request.set()
        self.unsupported: tuple[str,...] = ()
        Thread(target=self._capture, args=(index,options), daemon=True, name="webcam-robochess").start()

    def _capture(self, index: int, options: CameraOptions | None) -> None:
        camera = None
        try:
            camera = (VideoCamera.from_device(index,authorized=True,options=options) if options else
                      VideoCamera.from_device(index,authorized=True))
            self.unsupported = getattr(camera,"unsupported",())
            while not self._closed.is_set():
                self._request.wait()
                self._request.clear()
                if self._closed.is_set():
                    break
                self._results.put(camera.read())
        except (OSError, ValueError, RuntimeError, cv2.error) as exc:
            self._results.put(exc)
        finally:
            if camera is not None:
                camera.close()

    def read(self) -> np.ndarray | None:
        try:
            result = self._results.get_nowait()
        except Empty:
            if monotonic() >= self._deadline:
                raise VisionError("La webcam non risponde entro il tempo previsto.")
            return None
        if isinstance(result, Exception):
            raise result
        self._request.set()
        self._deadline = monotonic() + 2.0
        return result

    def close(self) -> None:
        self._closed.set()
        self._request.set()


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
        painter.setPen(QPen(QColor("#e7ad4e"), max(2, width / 220)))
        for x, y in self.corners:
            painter.drawEllipse(QPointF(x, y), width*.009, width*.009)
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


class VisionPanel(QWidget):
    MOVE_SETTLE_SECONDS = 0.75

    def __init__(self, accept: Callable[[dict[int, bool]], None], notify: Callable[[str], None],
                 reference: Callable[[], chess.Board | None] | None = None):
        super().__init__()
        self.accept = accept
        self.notify = notify
        self.reference = reference
        self.calibration = None
        self.model = None
        self.empty = None
        self.video = None
        self.live = False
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
        self.previous_frame_time: float | None = None
        self.executor = ThreadPoolExecutor(max_workers=1,thread_name_prefix="robochess-vision")
        self.read_job: Future | None = None
        self.streaming_gate = OpticalStability(StabilitySettings(seconds=0.))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.queue_frame)
        self.original = Preview()
        self.preview = Preview()
        self.preview.corner_added.connect(self.set_corners)
        self.preview.square_selected.connect(self.describe_square)
        self.status = QLabel("Per calibrare, apri una foto della tavola vuota.")
        self.status.setWordWrap(True)
        layout = QVBoxLayout(self)
        views = QSplitter()
        for label,view in (("Immagine originale",self.original),("Immagine rettificata",self.preview)):
            view.setMinimumSize(240,155)
            pane = QWidget()
            box = QVBoxLayout(pane)
            box.setContentsMargins(2,0,2,0)
            box.addWidget(QLabel(label))
            box.addWidget(view,1)
            views.addWidget(pane)
        views.setSizes([500,500])
        layout.addWidget(views,3)
        metrics = QHBoxLayout()
        self.source_metrics = QLabel("Sorgente · —")
        self.quality = QLabel("Caselle classificate · —")
        self.last_detected = QLabel("Ultima mossa · —")
        for indicator in (self.source_metrics,self.quality,self.last_detected):
            indicator.setWordWrap(True)
            indicator.setObjectName("metric")
            metrics.addWidget(indicator,1)
        layout.addLayout(metrics)
        layout.addWidget(self.status)
        self.square_detail = QLabel("Seleziona una casella nella vista rettificata.")
        self.square_detail.setWordWrap(True)
        layout.addWidget(self.square_detail)
        side = QGridLayout()
        layout.addLayout(side)
        actions = [
            ("Tavola vuota…", self.open_empty),
            ("Seleziona i quattro angoli", self.manual_corners),
            ("Ruota orientamento", self.rotate),
            ("Apprendi dalla posizione iniziale…", self.train),
            ("Salva profilo ottico…", self.save),
            ("Carica profilo ottico…", self.load),
            ("Osserva una foto…", self.photo),
            ("Leggi un video…", self.play),
            ("Sequenza di immagini…", self.play_images),
            ("Acquisisci la posizione", self.use),
            ("Impostazioni sorgente…", self.configure_source),
            ("Impostazioni virtuali…", self.configure_virtual),
        ]
        for i,(label, callback) in enumerate(actions):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, fn=callback: self.run(fn))
            side.addWidget(button,i//4,i%4)
        camera_row = QHBoxLayout()
        camera_row.addWidget(QLabel("Webcam"))
        self.camera_index = QSpinBox()
        self.camera_index.setRange(0, 255)
        self.camera_index.setAccessibleName("Indice webcam")
        camera_row.addWidget(self.camera_index)
        camera_button = QPushButton("Apri webcam…")
        camera_button.clicked.connect(lambda: self.run(self.open_camera))
        camera_row.addWidget(camera_button)
        layout.addLayout(camera_row)
        self.stop_button = QPushButton("Chiudi sorgente")
        self.stop_button.clicked.connect(self.close_source)
        self.stop_button.setEnabled(False)
        camera_row.addWidget(self.stop_button)
        self.auto_capture = QCheckBox("Acquisisci automaticamente le mosse del giocatore")
        self.auto_capture.setEnabled(reference is not None)
        self.auto_capture.toggled.connect(self.reset_turn_capture)
        modes = QHBoxLayout()
        modes.addWidget(self.auto_capture)
        self.recognition = QComboBox()
        self.recognition.addItems([mode.value for mode in RecognitionMode])
        self.recognition.setCurrentIndex(2)
        modes.addWidget(self.recognition)
        overlay = QCheckBox("Griglia e caselle occupate")
        overlay.setChecked(True)
        overlay.toggled.connect(self.set_grid)
        modes.addWidget(overlay)
        layout.addLayout(modes)
        self.virtual_controls = QHBoxLayout()
        layout.addLayout(self.virtual_controls)
        self.events = QLabel()
        self.events.setWordWrap(True)
        self.events.setObjectName("metric")
        self.events.hide()
        layout.addWidget(self.events)

    def set_grid(self, enabled: bool):
        self.preview.grid = enabled
        self.preview.redraw()

    def annotate(self, frame: np.ndarray):
        reading = Optics(self.calibration,self.model,self.type_model).read(frame)
        self.display(frame,reading)
        return reading.assessment.require_clear()

    def display(self, frame: np.ndarray, reading: OpticalReading | None = None,
                *, streamed: bool = False):
        self.original.show_frame(frame)
        height,width = frame.shape[:2]
        now = monotonic()
        fps = (f"{1/(now-self.previous_frame_time):.1f}" if streamed and self.previous_frame_time is not None
               and now>self.previous_frame_time else "—")
        self.previous_frame_time = now if streamed else None
        detail = f"{width} × {height} px · {fps} fotogrammi/s"
        if getattr(self.video,"unsupported",()):
            detail += "\nParametri rifiutati: " + ", ".join(self.video.unsupported)
        self.source_metrics.setText(detail)
        self.latest = reading
        if reading is None:
            return
        assessment = reading.assessment
        self.preview.show_frame(reading.rectified,rectified=True,assessment=assessment)
        self.quality.setText(f"Caselle classificate · {64-len(assessment.uncertain)}/64 "
                             f"· {len(assessment.occluded)} coperte\nAnalisi {reading.elapsed_ms:.1f} ms")

    def describe_square(self, square: int):
        if self.latest is None:
            return
        item = self.latest.assessment
        color = item.pieces.get(square)
        label = ("Occlusa" if square in item.occluded else "Incerta" if square in item.uncertain else
                 "Vuota" if color is None else "Bianco" if color else "Nero")
        detected = self.latest.types.get(square)
        kind = " · " + ("pedone","cavallo","alfiere","torre","regina","re")[detected-1] if detected else ""
        self.square_detail.setText(f"{chess.square_name(square)} · {label}{kind} · Indice {item.scores[square]:.2f}")

    def run(self, callback):
        try:
            callback()
        except (ValueError, RuntimeError, OSError, cv2.error) as exc:
            self.status.setText(str(exc))

    def stop(self) -> None:
        self.timer.stop()
        source,self.video = self.video,None
        running,self.read_job = self.read_job,None
        if source is not None:
            if running is not None and not running.done():
                running.add_done_callback(lambda _:source.close())
            else:
                source.close()
        self.stop_button.setEnabled(False)
        self.reset_turn_capture()
        self.live = False
        self.preview.select_corners(False)
        self.preview.last_move = None
        self.quality.setText("Caselle classificate · —")
        self.previous_frame_time = None

    def shutdown(self):
        self.stop()
        self.executor.shutdown(wait=False,cancel_futures=True)

    def close_source(self) -> None:
        self.stop()
        self.status.setText("Sorgente chiusa.")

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
        if not self.auto_capture.isChecked() or self.reference is None:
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
        self.calibration = Calibration.detect(frame)
        self.status.setText("Griglia rilevata. Verifica a8 in alto a sinistra o seleziona gli angoli.")
        self.preview.show_frame(self.calibration.rectify(frame),rectified=True)

    def rotate(self):
        if self.empty is None or self.calibration is None:
            raise VisionError("Rileva prima la scacchiera vuota.")
        self.stop()
        self.calibration = self.calibration.rotated(1)
        self.model = self.type_model = None
        self.preview.show_frame(self.calibration.rectify(self.empty),rectified=True)
        self.status.setText("Orientamento ruotato di 90°. Verifica a8 e apprendi la posizione.")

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
            try:
                self.calibration = Calibration.from_corners(self.empty, self.preview.corners)
            except VisionError as exc:
                self.preview.select_corners(True)
                self.status.setText(f"{exc} Riseleziona a8, h8, h1, a1.")
                return
            self.model = None
            self.preview.select_corners(False)
            self.preview.show_frame(self.calibration.rectify(self.empty),rectified=True)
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
            self.annotate(frame)
            self.status.setText("Modello di occupazione calibrato.")

    def save(self):
        self.require_profile()
        path, _ = QFileDialog.getSaveFileName(self, "Salva profilo ottico", "", "Profilo (*.json)")
        if path:
            save_profile(Path(path), self.calibration, self.model)
            self.status.setText("Profilo ottico salvato.")

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Carica profilo ottico", "", "Profilo (*.json)")
        if path:
            self.stop()
            self.calibration, self.model = load_profile(Path(path))
            self.type_model = None
            self.empty = self.observed = None
            self.status.setText("Profilo ottico caricato.")

    def require_profile(self):
        if self.calibration is None or self.model is None:
            raise VisionError("Calibra la visione oppure carica un profilo ottico.")

    def photo(self):
        self.require_profile()
        frame = self.image_file()
        if frame is not None:
            self.observed = self.annotate(frame)
            self.status.setText(f"Foto analizzata. Pezzi osservati: {len(self.observed)}. Puoi confermare la lettura.")

    def play(self):
        self.require_profile()
        path, _ = QFileDialog.getOpenFileName(self, "Apri video", "", "Video (*.avi *.mp4 *.mov *.mkv)")
        if path:
            self.stop()
            self.video = VideoCamera.from_file(path) if self.options == CameraOptions() else VideoCamera.from_file(path,self.options)
            self.start_stream()

    def play_images(self):
        self.require_profile()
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
                          ("Esposizione","exposure"),("Luminosità","brightness")):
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
        settle = QDoubleSpinBox()
        settle.setRange(0,10)
        settle.setValue(self.MOVE_SETTLE_SECONDS)
        form.addRow("Stabilizzazione in secondi",settle)
        self._dialog_buttons(dialog,form)
        if dialog.exec():
            values = {key:field.text().strip() for key,field in entries.items()}
            options = CameraOptions(int(values["width"] or 0),int(values["height"] or 0),float(values["fps"] or 0),
                                    int(rotation.currentText()),tuple(map(int,roi.text().split(","))) if roi.text().strip() else None,
                                    float(values["exposure"]) if values["exposure"] else None,
                                    float(values["brightness"]) if values["brightness"] else None)
            self.stop()
            self.options = options
            self.MOVE_SETTLE_SECONDS = settle.value()
            self.status.setText("Impostazioni salvate per la prossima acquisizione. Verifica il profilo ottico.")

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
        if dialog.exec():
            self.virtual_settings = VirtualCameraSettings(**{key:field.value() for key,field in fields.items()})
            self.virtual_stability = StabilitySettings(seconds=settle.value())
            self.status.setText("Impostazioni applicate al prossimo avvio della camera virtuale.")

    @staticmethod
    def _dialog_buttons(dialog, form):
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)

    def open_camera(self) -> None:
        index = self.camera_index.value()
        answer = QMessageBox.question(
            self, "Autorizza la webcam",
            f"Aprire la webcam fisica {index} per acquisire immagini in locale?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.stop()
        self.video = WebcamStream(index,self.options if self.options != CameraOptions() else None)
        self.live = True
        self.start_stream()

    def start_stream(self) -> None:
        self.frame_number = 0
        self.stop_button.setEnabled(True)
        self.timer.start(max(15,round(1000/self.options.fps)) if self.options.fps else 45)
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
            frame,reading = self._read(self.video,self.reader())
        except (ValueError, RuntimeError, EOFError, OSError, cv2.error) as exc:
            self.end_stream(exc)
            return
        self.consume(frame,reading,board)

    def reader(self):
        return Optics(self.calibration,self.model,self.type_model) if self.calibration and self.model else None

    @staticmethod
    def _read(source, optics):
        frame = source.read()
        return frame,optics.read(frame) if frame is not None and optics else None

    def queue_frame(self):
        if self.video is None:
            return
        try:
            board = self.current_reference()
        except (ValueError,RuntimeError,OSError) as exc:
            self.halt_capture(str(exc))
            return
        job = self.read_job
        if job is None:
            self.read_job = self.executor.submit(self._read,self.video,self.reader())
        elif job.done():
            self.read_job = None
            try:
                frame,reading = job.result()
                self.consume(frame,reading,board)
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
        if self.auto_capture.isChecked():
            self.notify(reason)

    def consume(self, frame, reading, board):
        if frame is None:
            return
        self.frame_number += 1
        self.display(frame,reading,streamed=True)
        if reading is None:
            self.preview.show_frame(frame)
            self.status.setText("Anteprima webcam. Carica un profilo ottico per riconoscere la posizione.")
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
        if self.observed is None:
            raise VisionError("Serve una foto valida o una posizione stabile nella ripresa.")
        sample = self.observed
        if self.auto_capture.isChecked() and self.video is not None:
            self.submit_stream_sample(sample)
        else:
            self.stop()
            self.accept(sample)
