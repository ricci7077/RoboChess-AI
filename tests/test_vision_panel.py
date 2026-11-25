import os
from threading import Event
from time import monotonic, sleep

import chess
import cv2
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton

from robochess.vision import SyntheticCamera, VideoCamera, VisionError, colors, render_scene
from robochess.vision_panel import VisionPanel, WebcamStream


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panel(app):
    samples = []
    widget = VisionPanel(samples.append, lambda _message: None)
    widget.resize(880, 680)
    widget.show()
    app.processEvents()
    yield widget, samples
    widget.stop()
    widget.close()
    widget.deleteLater()
    app.processEvents()


def click(panel, label):
    button = next(b for b in panel.findChildren(QPushButton) if b.text() == label)
    assert button.isEnabled()
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def wait_until(predicate):
    deadline = monotonic() + 2
    while not predicate() and monotonic() < deadline:
        QApplication.processEvents()
        sleep(0.005)
    assert predicate()


def image(path, pieces):
    ok, data = cv2.imencode(".png", render_scene(pieces))
    assert ok
    data.tofile(path)
    return path


def select_file(monkeypatch, path, *, saving=False):
    method = "getSaveFileName" if saving else "getOpenFileName"
    monkeypatch.setattr(QFileDialog, method, lambda *args: (str(path), ""))


def calibrate(panel, tmp_path, monkeypatch):
    blank = image(tmp_path / "tavola più chiara 棋.png", {})
    initial = image(tmp_path / "pezzi iniziali.png", chess.Board().piece_map())
    select_file(monkeypatch, blank)
    click(panel, "Tavola vuota…")
    assert panel.calibration and not panel.model
    select_file(monkeypatch, initial)
    click(panel, "Apprendi dalla posizione iniziale…")
    assert panel.model is not None


def test_full_photo_workflow(panel, monkeypatch, tmp_path):
    widget, samples = panel
    calibrate(widget, tmp_path, monkeypatch)
    saved = tmp_path / "camera à.json"
    select_file(monkeypatch, saved, saving=True)
    click(widget, "Salva profilo ottico…")
    assert saved.is_file()
    widget.calibration = widget.model = None
    select_file(monkeypatch, saved)
    click(widget, "Carica profilo ottico…")
    board = chess.Board()
    board.push_uci("e2e4")
    select_file(monkeypatch, image(tmp_path / "mossa è.png", board.piece_map()))
    click(widget, "Osserva una foto…")
    assert widget.observed == colors(board.piece_map())
    QTest.mouseClick(widget.preview, Qt.MouseButton.LeftButton, pos=widget.preview.rect().center())
    assert not widget.preview.corners
    click(widget, "Acquisisci la posizione")
    click(widget, "Acquisisci la posizione")
    assert samples == [colors(board.piece_map())]
    assert widget.observed is None


def test_manual_corner_selection_and_invalid_image(panel, tmp_path, monkeypatch):
    widget, _ = panel
    select_file(monkeypatch, image(tmp_path / "vuota.png", {}))
    click(widget, "Tavola vuota…")
    click(widget, "Seleziona i quattro angoli")
    view = widget.preview
    width = min(view.width(), view.height())
    x = (view.width() - width) // 2 + 1
    y = (view.height() - width) // 2 + 1
    delta = width - 4
    points = [QPoint(x, y), QPoint(x+delta, y), QPoint(x+delta, y+delta), QPoint(x, y+delta)]
    for point in [points[0]]*4:
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=point)
    assert view.selecting_corners and not view.corners
    for point in points:
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=point)
    assert widget.calibration
    assert not view.selecting_corners and not view.corners
    corrupt = tmp_path / "vuoto.png"
    corrupt.write_bytes(b"")
    select_file(monkeypatch, corrupt)
    click(widget, "Tavola vuota…")
    assert "illeggibile" in widget.status.text()
    assert widget.observed is None


def test_local_video_keeps_last_stable_snapshot(panel, tmp_path, monkeypatch):
    widget, samples = panel
    calibrate(widget, tmp_path, monkeypatch)
    board = chess.Board()
    board.push_uci("d2d4")
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (512, 512))
    assert writer.isOpened()
    try:
        for _ in range(3):
            writer.write(render_scene(board.piece_map()))
    finally:
        writer.release()
    select_file(monkeypatch, path)
    click(widget, "Leggi un video…")
    assert widget.timer.isActive()
    for _ in range(4):
        widget.next_frame()
    assert not widget.timer.isActive() and widget.video is None
    assert "fotogramma 3" in widget.status.text()
    click(widget, "Acquisisci la posizione")
    assert samples == [colors(board.piece_map())]


def test_webcam_consent_preview_recognition_and_disconnect(panel, tmp_path, monkeypatch):
    widget, samples = panel
    board = chess.Board()
    board.push_uci("c2c4")
    opened = []
    disconnected = Event()

    class TestCamera(SyntheticCamera):
        def read(self):
            if disconnected.is_set():
                raise VisionError("Sorgente scollegata.")
            return super().read()

    def open_device(index, *, authorized=False):
        assert authorized is True
        opened.append(index)
        return TestCamera(board.piece_map)

    monkeypatch.setattr(VideoCamera, "from_device", open_device)
    widget.camera_index.setValue(2)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    click(widget, "Apri webcam…")
    assert not opened and not widget.timer.isActive()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    click(widget, "Apri webcam…")
    wait_until(lambda: widget.frame_number >= 1)
    assert widget.observed is None
    assert "Anteprima" in widget.status.text()
    click(widget, "Chiudi sorgente")
    assert not widget.timer.isActive() and widget.video is None

    calibrate(widget, tmp_path, monkeypatch)
    click(widget, "Apri webcam…")
    wait_until(lambda: widget.observed is not None)
    assert widget.observed == colors(board.piece_map())
    disconnected.set()
    wait_until(lambda: widget.video is None)
    assert widget.observed is None and widget.video is None
    click(widget, "Acquisisci la posizione")
    assert not samples
    assert opened == [2, 2]


def test_webcam_driver_stall_leaves_ui_responsive(monkeypatch):
    entered, release, closed = Event(), Event(), Event()
    class StalledCamera:
        def read(self):
            entered.set()
            release.wait(2)
            return render_scene({})
        def close(self):
            closed.set()
    monkeypatch.setattr(VideoCamera, "from_device", lambda *args, **kwargs: StalledCamera())
    stream = WebcamStream(0)
    try:
        assert entered.wait(1)
        assert stream.read() is None
        stream._deadline = 0
        with pytest.raises(VisionError, match="tempo previsto"):
            stream.read()
        stream.close()
    finally:
        release.set()
    assert closed.wait(1)


def test_video_with_uncertain_last_frame_cannot_be_accepted(panel, tmp_path, monkeypatch):
    widget, samples = panel
    calibrate(widget, tmp_path, monkeypatch)
    frames = iter([render_scene({})]*3 + [np.zeros((512, 512, 3), dtype=np.uint8)])
    class FileSource:
        def read(self):
            try:
                return next(frames)
            except StopIteration:
                raise VisionError("Fine del file.")
        def close(self):
            pass
    monkeypatch.setattr(VideoCamera, "from_file", lambda _path: FileSource())
    select_file(monkeypatch, tmp_path / "sequenza.avi")
    click(widget, "Leggi un video…")
    for _ in range(5):
        widget.next_frame()
    click(widget, "Acquisisci la posizione")
    assert widget.observed is None and not samples
