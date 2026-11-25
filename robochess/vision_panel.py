"""Banco ottico per calibrare su immagini locali e leggere una sequenza."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic

import chess
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from .vision import (AmbiguousMove, Calibration, ColorModel, FrameAssessment, StableObserver,
                     VideoCamera, VisionError, assess, colors, infer_move, load_profile, save_profile)


class WebcamStream:
    """Il driver della webcam può bloccarsi. Il ciclo Qt interroga la coda senza attendere."""

    def __init__(self, index: int) -> None:
        self._closed = Event()
        self._request = Event()
        self._results: SimpleQueue[np.ndarray | Exception] = SimpleQueue()
        self._deadline = monotonic() + 5.0
        self._request.set()
        Thread(target=self._capture, args=(index,), daemon=True, name="webcam-robochess").start()

    def _capture(self, index: int) -> None:
        camera = None
        try:
            camera = VideoCamera.from_device(index, authorized=True)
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
                    painter.setBrush(QColor(74,155,222,80))
                    painter.drawRect(QRectF(chess.square_file(square)*sx,(7-chess.square_rank(square))*sy,sx,sy))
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
        if (not self.selecting_corners or self.frame is None or len(self.corners) >= 4
                or event.button() != Qt.MouseButton.LeftButton):
            return
        height, width = self.frame.shape[:2]
        scale = min(self.width()/width, self.height()/height)
        x = (event.position().x() - (self.width()-width*scale)/2)/scale
        y = (event.position().y() - (self.height()-height*scale)/2)/scale
        if 0 <= x < width and 0 <= y < height:
            self.corners.append((x, y))
            self.redraw()
            self.corner_added.emit()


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
        self.stable = StableObserver(required=3)
        self.reference_fen: str | None = None
        self.baseline_seen = False
        self.changed_since: float | None = None
        self.last_read_time: float | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next_frame)
        self.preview = Preview()
        self.preview.corner_added.connect(self.set_corners)
        self.status = QLabel("Per calibrare, apri una foto della tavola vuota.")
        self.status.setWordWrap(True)
        layout = QHBoxLayout(self)
        layout.addWidget(self.preview, 2)
        side = QVBoxLayout()
        layout.addLayout(side, 1)
        title = QLabel("Visione artificiale")
        title.setObjectName("heading")
        side.addWidget(title)
        info = QLabel("Usa la stessa inquadratura per la tavola vuota, la posizione iniziale e le mosse.")
        info.setWordWrap(True)
        side.addWidget(info)
        actions = [
            ("Tavola vuota…", self.open_empty),
            ("Seleziona i quattro angoli", self.manual_corners),
            ("Apprendi dalla posizione iniziale…", self.train),
            ("Salva profilo ottico…", self.save),
            ("Carica profilo ottico…", self.load),
            ("Osserva una foto…", self.photo),
            ("Leggi un video…", self.play),
            ("Acquisisci la posizione", self.use),
        ]
        for label, callback in actions:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, fn=callback: self.run(fn))
            side.addWidget(button)
        camera_row = QHBoxLayout()
        camera_row.addWidget(QLabel("Webcam"))
        self.camera_index = QSpinBox()
        self.camera_index.setRange(0, 255)
        self.camera_index.setAccessibleName("Indice webcam")
        camera_row.addWidget(self.camera_index)
        camera_button = QPushButton("Apri webcam…")
        camera_button.clicked.connect(lambda: self.run(self.open_camera))
        camera_row.addWidget(camera_button)
        side.addLayout(camera_row)
        self.stop_button = QPushButton("Chiudi sorgente")
        self.stop_button.clicked.connect(self.close_source)
        self.stop_button.setEnabled(False)
        side.addWidget(self.stop_button)
        self.auto_capture = QCheckBox("Acquisisci automaticamente le mosse del giocatore")
        self.auto_capture.setEnabled(reference is not None)
        self.auto_capture.toggled.connect(self.reset_turn_capture)
        side.addWidget(self.auto_capture)
        overlay = QCheckBox("Griglia e caselle occupate")
        overlay.setChecked(True)
        overlay.toggled.connect(self.set_grid)
        side.addWidget(overlay)
        self.quality = QLabel("Caselle classificate · —")
        self.quality.setWordWrap(True)
        self.quality.setObjectName("metric")
        side.addWidget(self.quality)
        side.addWidget(self.status)
        side.addStretch()

    def set_grid(self, enabled: bool):
        self.preview.grid = enabled
        self.preview.redraw()

    def annotate(self, frame: np.ndarray):
        image = self.calibration.rectify(frame)
        assessment = assess(frame,self.calibration,self.model)
        self.preview.show_frame(image,rectified=True,assessment=assessment)
        self.quality.setText(f"Caselle classificate · {64-len(assessment.uncertain)}/64 "
                             f"({assessment.confidence:.0%})\nCorrezione luminanza {assessment.luminance_offset:+.1f}")
        return assessment.require_clear()

    def run(self, callback):
        try:
            callback()
        except (ValueError, RuntimeError, OSError, cv2.error) as exc:
            self.status.setText(str(exc))

    def stop(self) -> None:
        self.timer.stop()
        if self.video is not None:
            self.video.close()
            self.video = None
        self.stop_button.setEnabled(False)
        self.reset_turn_capture()
        self.live = False
        self.preview.select_corners(False)
        self.preview.last_move = None
        self.quality.setText("Caselle classificate · —")

    def close_source(self) -> None:
        self.stop()
        self.status.setText("Sorgente chiusa.")

    def reset_turn_capture(self) -> None:
        self.reference_fen = None
        self.baseline_seen = False
        self.reset_reading()

    def reset_reading(self) -> None:
        self.stable.reset()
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
        self.preview.show_frame(frame)
        return frame

    def open_empty(self):
        frame = self.image_file()
        if frame is None:
            return
        self.empty = frame
        self.model = self.calibration = None
        self.calibration = Calibration.detect(frame)
        self.status.setText("Griglia rilevata. Verifica a8 in alto a sinistra o seleziona gli angoli.")
        self.preview.show_frame(self.calibration.rectify(frame),rectified=True)

    def manual_corners(self):
        if self.empty is None:
            raise VisionError("Apri prima la foto della tavola vuota.")
        self.stop()
        self.observed = self.calibration = self.model = None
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
            self.model = ColorModel.fit(self.empty, frame, chess.Board().piece_map(), self.calibration)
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
            self.video = VideoCamera.from_file(path)
            self.start_stream()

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
        self.video = WebcamStream(index)
        self.live = True
        self.start_stream()

    def start_stream(self) -> None:
        self.frame_number = 0
        self.stop_button.setEnabled(True)
        self.timer.start(45)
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
        except (ValueError, RuntimeError, EOFError, OSError, cv2.error) as exc:
            # In un file locale l'ultimo fotogramma decodificato resta selezionabile
            # come foto. Una webcam scollegata invalida immediatamente la lettura.
            last_file_sample = None if self.live else self.observed
            self.stop()
            self.observed = last_file_sample
            detail = (f" Disponibile l'ultima lettura stabile del file (fotogramma {self.frame_number})."
                      if last_file_sample is not None else "")
            reason = f"Lettura terminata. {exc}{detail}"
            self.status.setText(reason)
            if self.auto_capture.isChecked():
                self.notify(reason)
            return
        if frame is None:
            return
        self.frame_number += 1
        if self.calibration is None or self.model is None:
            self.preview.show_frame(frame)
            self.status.setText("Anteprima webcam. Carica un profilo ottico per riconoscere la posizione.")
            return
        try:
            sample = self.annotate(frame)
        except (ValueError, cv2.error) as exc:
            self.reset_reading()
            self.status.setText(str(exc))
            return
        if self.auto_capture.isChecked() and board is None:
            self.status.setText("In attesa del prossimo turno del giocatore.")
            return
        now = monotonic()
        if self.last_read_time is not None and now - self.last_read_time > 0.5:
            self.reset_reading()
        self.last_read_time = now
        if not self.stable.update(sample):
            self.observed = None
            self.changed_since = None
            self.status.setText("In attesa di tre fotogrammi concordi.")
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
            self.preview.redraw()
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
            self.timer.start(45)

    def use(self):
        if self.observed is None:
            raise VisionError("Serve una foto valida o una posizione stabile nella ripresa.")
        sample = self.observed
        if self.auto_capture.isChecked() and self.video is not None:
            self.submit_stream_sample(sample)
        else:
            self.stop()
            self.accept(sample)
