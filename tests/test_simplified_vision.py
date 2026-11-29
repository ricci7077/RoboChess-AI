"""Regressioni per la schermata semplificata e la lettura fisica assistita."""
from dataclasses import replace

import chess
import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QDialog

from robochess import gui, neural_vision, vision_panel
from robochess.optics import OpticalReading, OpticalState
from robochess.physical_game import PhysicalPhase
from robochess.vision import FrameAssessment, colors, render_scene


@pytest.fixture
def window(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = gui.MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    app.processEvents()
    yield window
    window.close()


def test_normal_assisted_flow_requires_optical_evidence_and_replays_stockfish(window, monkeypatch):
    board = chess.Board()
    stamp = 100.
    frames = []

    class Camera:
        def __init__(self, index, options):
            frames.append(index)

        def read(self):
            frame = render_scene(board.piece_map())
            return cv2.copyMakeBorder(frame, 20, 22, 25, 26, cv2.BORDER_CONSTANT, value=(18, 23, 31))

        def close(self):
            frames.append("closed")

    # Feed the same frame into the ordinary neural decoder and deliberately
    # expose an occluded source and destination for one physical turn.
    classifier = object.__new__(neural_vision.ChessQLiteClassifier)
    model_requests = []
    hand = False

    def probabilities(frame):
        probabilities = np.zeros((64, 13))
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            symbol = piece.symbol() if piece else "."
            probabilities[square, classifier.classes.index(symbol)] = 1.
        if hand:
            probabilities[[chess.E2, chess.E4]] = 1/13.
        return probabilities

    classifier.classify = probabilities

    def backend(name, models):
        model_requests.append(name)
        return classifier

    engine_requests = []
    def request_reply():
        engine_requests.append(window.physical.board.peek().uci())
        window.physical.request(chess.Move.from_uci("e7e5"))

    monkeypatch.setattr(neural_vision, "_free_backend", backend)
    monkeypatch.setattr(neural_vision, "neural_starting_optics", lambda *args: None)
    monkeypatch.setattr(neural_vision, "start_tracking_optics", lambda *args: None)
    monkeypatch.setattr(vision_panel, "WebcamStream", Camera)
    monkeypatch.setattr(vision_panel, "monotonic", lambda: stamp)
    monkeypatch.setattr(gui, "monotonic", lambda: stamp)
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(window, "request_reply", request_reply)
    window.engine_field.setText("stockfish-test")
    panel = window.optics
    assert frames == []
    assert panel.neural_selector.currentText() == "ChessQ Lite V6"
    assert not window.physical_start.isEnabled()

    window.tabs.setCurrentWidget(panel)
    window.show()
    assert panel.camera_devices.isVisible() and panel.camera_scan.isVisible()
    panel.camera_devices.setCurrentIndex(panel.camera_devices.findData(2))
    panel.show_devices([(0, "DSHOW"), (2, "MSMF")])
    assert panel.camera_devices.currentData() == 2
    assert panel.camera_devices.currentText() == "Webcam 2 · MSMF"
    assert frames == []
    panel.camera_button.click()
    panel.timer.stop()
    assert frames == [2]
    assert panel.camera_button.text() == "Disattiva webcam"
    assert not panel.camera_devices.isEnabled()
    assert window.physical is None

    def supply(count):
        nonlocal stamp
        for _ in range(count):
            stamp += .22
            panel.next_frame()

    pawn = board.remove_piece_at(chess.E2)
    supply(6)
    assert not window.physical_start.isEnabled()
    board.set_piece_at(chess.E2, pawn)
    supply(9)
    assert window.physical_start.isEnabled()
    assert panel.latest.assessment.pieces == colors(board.piece_map())
    assert window.physical is None
    assert "ChessQ Lite V6" in model_requests
    window.physical_start.click()
    supply(7)
    assert window.physical.phase is PhysicalPhase.HUMAN

    hand = True
    board.push_uci("e2e4")
    supply(9)
    assert not window.physical.board.move_stack
    hand = False
    supply(8)
    assert engine_requests == ["e2e4"]
    assert window.physical.phase is PhysicalPhase.REPLY
    assert "e7 a e5" in panel.live_sync.text()
    board.push_uci("e7e5")
    supply(8)
    assert window.physical.board.fen() == board.fen()

    panel.neural_selector.setCurrentText("CrispChess MobileNetV3")
    assert window.physical.phase is PhysicalPhase.SYNC
    assert panel.latest is None and panel.stable_at is None
    supply(9)
    assert "CrispChess MobileNetV3" in model_requests
    assert window.physical.phase is PhysicalPhase.HUMAN
    assert window.physical.board.fen() == board.fen()
    window.restore_vision_defaults()
    assert panel.neural_selector.currentText() == "ChessQ Lite V6"
    assert window.physical.phase is PhysicalPhase.SYNC
    panel.camera_button.click()
    assert frames == [2, "closed"]
    assert panel.camera_devices.isEnabled()
    assert window.physical.board.fen() == board.fen()

def test_analysis_profiles_measure_stability_and_clear_pending_evidence(window):
    panel = window.optics
    selector = panel.analysis_selector
    assert selector.currentText() == "Default"
    assert not panel.camera_button.icon().isNull()
    assert not window.physical_start.icon().isNull()
    pieces = chess.Board().piece_map()
    image = render_scene(pieces)
    clear = OpticalReading(image, FrameAssessment(colors(pieces), (), 0.), {}, 1., 100.)
    blocked = replace(clear, assessment=replace(clear.assessment, occluded=(chess.E2,)))
    first_stable = {}
    panel.assisted_camera = True
    for profile in ("Default", "Rapida", "Prudente"):
        panel.set_ready(10.)
        panel.stable_at = 10.
        generation = panel.generation
        selector.setCurrentText(profile)
        if profile != "Default":
            assert panel.ready_at is None and panel.stable_at is None
            assert panel.generation > generation
        assert panel.ready_gate.settings == panel.assisted_gate.settings
        gate = panel.assisted_gate
        for stamp in (10., 10.2, 10.401, 10.6, 10.8, 11., 11.201, 11.4):
            if gate.update(clear, stamp) is OpticalState.STABLE:
                first_stable[profile] = stamp
                break
        assert gate.update(blocked, 12.) is OpticalState.OCCLUDED
        assert gate.update(clear, 12.2) is OpticalState.SETTLING
    assert first_stable == {"Default": 10.8, "Rapida": 10.401, "Prudente": 11.201}
    restored = gui.MainWindow(preferences=window.preferences, verify_engine=False)
    try:
        assert restored.optics.analysis_selector.currentText() == "Prudente"
        restored.restore_vision_defaults()
        assert restored.optics.analysis_selector.currentText() == "Default"
        assert restored.optics.assisted_gate.settings == vision_panel.ASSISTED_STABILITY
    finally:
        restored.close()


def test_camera_menu_keeps_manual_index_when_a_scan_does_not_find_it(window):
    panel = window.optics
    panel.camera_index.setValue(8)
    panel.show_devices([(0, "DSHOW"), (3, "MSMF")])
    assert panel.camera_devices.currentData() == 8
    assert panel.camera_index.value() == 8
    panel.camera_devices.setCurrentIndex(panel.camera_devices.findData(3))
    assert panel.camera_index.value() == 3
    assert panel.video is None
    restored = gui.MainWindow(preferences=window.preferences, verify_engine=False)
    try:
        assert restored.optics.camera_devices.currentData() == 3
    finally:
        restored.close()
