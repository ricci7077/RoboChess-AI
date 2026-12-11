import os
from time import monotonic, sleep
from math import radians

import chess
import chess.pgn
import cv2
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from robochess.autonomy import Phase
from robochess.desktop_state import ChessClock
from robochess.engine import EngineError, SearchCancellation, best_move, locate_engine
from robochess.game import Game
from robochess.gui import MainWindow
from robochess.neural_vision import ChessCamMobileClassifier, NEURAL_MODELS, NeuralFreeOptics
from robochess.optics import OpticalStability, StabilitySettings
from robochess.physical_game import PhysicalPhase
from robochess.session import Session
from robochess.viewport import BenchViewport
from robochess.vision import Calibration, ColorModel, assess, colors, render_scene


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    win = MainWindow(preferences=tmp_path/"preferences.json")
    app.processEvents()
    yield win
    win.close()


def test_settings_restore_and_all_tabs(window):
    window.difficulty.set_choice("custom", 1730)
    window.speed.setCurrentIndex(1)
    window.launch_page.setCurrentIndex(2)
    window.save_preferences()
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        window.refresh()
    # 12 pagine fino alla 0.4.7, più le quattro dell'archivio (0.4.8) e l'analisi completa (0.4.9).
    assert window.tabs.count() == 17
    assert window.tabs.tabText(window.tabs.indexOf(window.analysis.page)) == "Analisi partita"
    assert [window.tabs.tabText(window.tabs.indexOf(page)) for page in window.archive.pages] == [
        "Le mie partite", "Statistiche", "Profili", "Importa"]
    assert window.tabs.tabText(window.tabs.indexOf(window.play_page) + 1) == "Online"
    assert window.tabs.tabText(window.tabs.indexOf(window.coach)) == "Allenatore"
    assert window.tabs.tabText(window.tabs.indexOf(window.voice_panel)) == "Voce"
    assert window.inventory_table.rowCount() == 32
    assert isinstance(window.bench,BenchViewport) and isinstance(window.large_bench,BenchViewport)
    assert window.bench.session is window.large_bench.session is window.session
    assert window.calibration_table.item(63,0).text() == "h8"
    loaded = MainWindow(preferences=window.preferences)
    try:
        assert (loaded.difficulty.level_key(), loaded.difficulty.custom_elo()) == ("custom", 1730)
        assert loaded.speed.currentIndex() == 1
        assert loaded.tabs.currentWidget() is loaded.robot_page
    finally:
        loaded.close()


def test_vision_preferences_survive_a_normal_exit_without_manual_save(tmp_path):
    app = QApplication.instance() or QApplication([])
    preferences = tmp_path / "settings.json"
    first = MainWindow(preferences=preferences, verify_engine=False)
    first.optics.neural_selector.setCurrentText("ChessQ Lite V6")
    first.optics.neural_boxes.setChecked(False)
    first.optics.hybrid_confirmation.setChecked(True)
    first.optics.camera_index.setValue(1)
    first.close()
    app.processEvents()
    restored = MainWindow(preferences=preferences, verify_engine=False)
    try:
        assert restored.optics.neural_selector.currentText() == "ChessQ Lite V6"
        assert not restored.optics.neural_boxes.isChecked()
        assert restored.optics.hybrid_confirmation.isChecked()
        assert restored.optics.camera_index.value() == 1
    finally:
        restored.close()


def test_gui_virtual_optical_cycle_drives_the_shared_session(window,monkeypatch):
    monkeypatch.setattr("robochess.gui.best_move",lambda board,*args:board.parse_uci("e7e5"))
    window.engine_field.setText("stockfish-test")
    window.speed.setCurrentIndex(2)
    window.start_autonomy()

    def await_state(test):
        limit = monotonic()+7
        while not test() and monotonic()<limit:
            QApplication.processEvents()
            sleep(.008)
        assert test(),window.statusBar().currentMessage()

    await_state(lambda:window.autonomy.phase is Phase.WAITING)
    window.uci.setText("e2e4")
    window.submit_text()
    await_state(lambda:len(window.session.game.board.move_stack)==2)
    assert window.session.game.board.peek().uci() == "e7e5"
    assert window.autonomy.last_human.uci() == "e2e4"
    assert window.optics.original.frame is not None
    assert window.optics.preview.assessment.confidence == 1.
    assert window.bench.session is window.autonomy.session


def test_webcam_follows_both_colors_from_an_already_populated_board(window, monkeypatch):
    clock = 10.
    position = chess.Board()
    transform = cv2.getPerspectiveTransform(
        np.float32([(0, 0), (511, 0), (511, 511), (0, 511)]),
        np.float32([(65, 30), (441, 52), (471, 402), (23, 383)]),
    )

    class Frames:
        def read(self):
            frame = cv2.rotate(render_scene(position.piece_map()), cv2.ROTATE_90_CLOCKWISE)
            return cv2.warpPerspective(frame, transform, (512, 432))

        def close(self):
            pass

    def no_engine(*args):
        pytest.fail("Seguire la scacchiera non richiede Stockfish.")

    monkeypatch.setattr("robochess.vision_panel.WebcamStream", lambda *args: Frames())
    monkeypatch.setattr("robochess.vision_panel.monotonic", lambda: clock)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(window, "request_reply", no_engine)
    panel = window.optics
    panel.open_camera()
    panel.timer.stop()
    assert panel.follow_start_requested and panel.empty is None
    assert panel.preview.text() == "In attesa della griglia della scacchiera…"

    def supply(count=10):
        nonlocal clock
        for _ in range(count):
            clock += .12
            panel.next_frame()

    try:
        pawn = position.remove_piece_at(chess.E2)
        clock += 5.
        supply()
        assert window.physical is None
        assert "La ricerca continua." in panel.status.text()
        position.set_piece_at(chess.E2, pawn)
        supply(16)
        assert window.physical and window.physical.mirror
        assert window.physical.phase is PhysicalPhase.HUMAN
        assert panel.latest.assessment.pieces == colors(position.piece_map())
        for uci in ("e2e4", "e7e5", "d2d4", "e5d4"):
            position.push_uci(uci)
            supply()
            assert window.session.game.board.fen() == position.fen()
    finally:
        panel.video = None


def test_hybrid_assisted_setup_uses_the_already_populated_board(window):
    panel = window.optics
    board = chess.Board()
    image = render_scene(board.piece_map())

    class Source:
        def close(self):
            pass

    panel.video = Source()
    panel.calibration = Calibration.from_corners(image, [(0, 0), (511, 0), (511, 511), (0, 511)])
    panel.original.show_frame(image)
    panel.hybrid_confirmation.setChecked(True)
    assert panel.model is None and panel.empty is None
    panel.prepare_hybrid_profile()
    assert panel.model is not None and panel.empty is None
    assert panel.latest.assessment.require_clear() == colors(board.piece_map())


def test_neural_physical_fallback_uses_first_frame_and_suspends_with_the_switch(window, monkeypatch, tmp_path):
    board = chess.Board()
    first = render_scene(board.piece_map())
    calibration = Calibration.from_corners(first, [(0, 0), (511, 0), (511, 511), (0, 511)])
    classifier = object.__new__(ChessCamMobileClassifier)
    reader = NeuralFreeOptics(calibration, NEURAL_MODELS[3], tmp_path)
    clock = 10.

    class Frames:
        def read(self):
            return render_scene(board.piece_map())

    def classify(*_):
        scores = np.zeros((64, 13))
        pieces = board.piece_map()
        if board.move_stack:
            pieces[chess.D3] = chess.Piece(chess.PAWN, chess.WHITE)
        for square in chess.SQUARES:
            piece = pieces.get(square)
            scores[square, classifier.classes.index(piece.symbol() if piece else ".")] = 1.
        return scores

    monkeypatch.setattr(classifier, "classify", classify)
    monkeypatch.setattr(classifier, "classify_rectified", classify)
    monkeypatch.setattr("robochess.neural_vision._free_backend", lambda *_: classifier)
    monkeypatch.setattr("robochess.vision_panel.neural_starting_optics", lambda *_: None)
    monkeypatch.setattr("robochess.vision_panel.start_tracking_optics", lambda *_: reader)
    monkeypatch.setattr("robochess.vision_panel.monotonic", lambda: clock)
    panel = window.optics
    panel.video = Frames()
    panel.live = True
    panel.hybrid_confirmation.setChecked(True)
    panel.physical_gate = OpticalStability(StabilitySettings(seconds=.25))
    try:
        panel.request_starting_position()
        for tick in (10., 10.13, 10.26):
            clock = tick
            panel.next_frame()
        assert window.physical.phase is PhysicalPhase.HUMAN
        assert panel.model is None and panel.reader() is reader
        board.push_uci("e2e4")
        for tick in (10.39, 10.52, 10.65):
            clock = tick
            panel.next_frame()
        assert window.physical.board.peek().uci() == "e2e4"
        board.push_uci("e7e5")
        board.push_uci("d2d4")
        panel.physical_stability = StabilitySettings(seconds=.75)
        panel.physical_gate = OpticalStability(panel.physical_stability)
        for tick in (10.8, 10.93):
            clock = tick
            panel.next_frame()
        assert len(window.physical.board.move_stack) == 1
        clock = 11.06
        panel.next_frame()
        assert window.physical.board.move_stack == board.move_stack
        assert "Mossa ottica recuperata · e7e5" in panel.live_log.text()
        assert "d2d4" in panel.last_detected.text()
        panel.hybrid_confirmation.setChecked(False)
        assert panel.reader() is None and window.physical.board.move_stack == board.move_stack
    finally:
        panel.video = None


def test_assisted_game_from_frames_preserves_pending_reply_and_blocks_simulation(window,monkeypatch,tmp_path):
    clock = 10.
    initial = chess.Board()
    image = render_scene(initial.piece_map())

    class Video:
        def read(self):
            return image
        def close(self):
            pass

    def forbidden(*args):
        raise AssertionError("La partita assistita non deve pianificare traiettorie.")

    monkeypatch.setattr("robochess.gui.best_move", lambda board,*args:board.parse_uci("e7e5"))
    monkeypatch.setattr("robochess.gui.resolve_move", forbidden)
    monkeypatch.setattr("robochess.vision_panel.monotonic",lambda:clock)
    monkeypatch.setattr("robochess.gui.monotonic",lambda:clock)
    panel = window.optics
    empty = render_scene({})
    panel.calibration = Calibration.detect(empty)
    panel.model = ColorModel.fit(empty,image,initial.piece_map(),panel.calibration)
    panel.orientation_confirmed = True
    panel.physical_gate = OpticalStability(StabilitySettings(seconds=.25))
    panel.video = Video()
    window.engine_field.setText("stockfish-doppio")
    window.begin_physical(chess.WHITE)

    def supply(board, count=6):
        nonlocal clock,image
        image = render_scene(board.piece_map()) if isinstance(board,chess.Board) else board
        for _ in range(count):
            clock += .11
            panel.next_frame()

    physical = window.physical
    assert panel.live_mode.currentIndex() == 0
    assert physical.phase is PhysicalPhase.SYNC
    supply(initial)
    assert physical.phase is PhysicalPhase.HUMAN
    moved = initial.copy()
    moved.push_uci("e2e4")
    supply(moved)
    assert window.physical_confirm.isEnabled()
    hand = image.copy()
    hand[45:400,40:380] = (110,160,225)
    supply(hand,1)
    assert not window.physical_confirm.isEnabled() and not physical.board.move_stack
    supply(moved)
    window.confirm_physical()
    deadline = monotonic()+2
    while physical.requested is None and monotonic()<deadline:
        window.on_tick()
        sleep(.005)
    assert physical.requested.uci() == "e7e5"
    assert physical.board.fen() == moved.fen()
    assert "e7 a e5" in panel.live_sync.text()
    assert panel.observed_board.move == physical.requested
    bad = moved.copy()
    bad.push_uci("d7d5")
    supply(bad)
    assert "Replica diversa" in panel.live_sync.text()
    assert len(physical.board.move_stack) == 1
    save = tmp_path/"partita assistita.json"
    monkeypatch.setattr(QFileDialog,"getSaveFileName",lambda *args:(str(save),""))
    window.save_game()
    archived = Game.load(save)
    assert len(archived.board.move_stack) == 1
    assert archived.settings["physical_reply"] == "e7e5"
    monkeypatch.setattr(QFileDialog,"getOpenFileName",lambda *args:(str(save),""))
    monkeypatch.setattr(QMessageBox,"question",lambda *args:QMessageBox.StandardButton.Yes)
    window.open_game()
    physical = window.physical
    assert physical.phase is PhysicalPhase.SYNC
    supply(moved)
    assert physical.phase is PhysicalPhase.REPLY
    moved.push_uci("e7e5")
    supply(moved,12)
    assert len(physical.board.move_stack) == 1
    window.confirm_physical()
    assert physical.board.fen() == moved.fen() and physical.phase is PhysicalPhase.HUMAN
    window.stop_physical()
    assert panel.video is None and physical.paused
    assert physical.board.fen() == moved.fen()


def test_manual_joints_pause_step_and_home(window):
    initial = window.session.arm_pose
    window.move_gripper(True)
    window.toggle_pause()
    window.on_tick()
    assert window.session.arm_pose == initial
    window.step_motion()
    assert window.session.arm_pose.joints[5] == window.session.sim.profile.arm.limits[5][1]
    assert window.session.sim.scene == chess.Board().piece_map()
    window.home()
    assert window.session.active
    window.step_motion()
    while window.session.active:
        window.step_motion()
    assert window.session.arm_pose.joints[5] == 0.
    assert window.session.arm_pose.tcp == pytest.approx(initial.tcp)


def test_hardware_xyz_and_deposit_controls_have_distinct_values(window):
    hardware = window.hardware
    original = window.session.sim.profile
    assert hardware.read() == original
    fields = hardware.fields["arm_origin"].parts
    assert len(fields) == 3
    assert [part.accessibleName().split()[-1] for part in fields] == ["X","Y","Z"]
    fields[1].setValue(original.arm_origin[1]+10)
    changed = hardware.read()
    assert changed.arm_origin == (original.arm_origin[0],original.arm_origin[1]+10,original.arm_origin[2])
    assert len(hardware.tray_cells) == 30
    assert all(cell.isEnabled() and "Libero" in cell.toolTip() for cell in hardware.tray_cells.values())


def test_manual_base_axis_moves_actual_tcp(window):
    session = window.session
    before = session.arm_pose
    endpoint = (before.joints[0]+radians(3),*before.joints[1:])
    session.manual_joints(endpoint)
    session.tick(.08)
    assert before.joints[0] < session.arm_pose.joints[0] < endpoint[0]
    assert session.arm_pose.tcp != before.tcp
    session.step()
    assert session.arm_pose.joints == pytest.approx(endpoint)
    assert session.sim.position == pytest.approx(session.arm_model.forward(endpoint).tcp)


def test_computer_vs_computer_mate_actual_engine(window):
    if not locate_engine():
        pytest.skip("Stockfish non installato")
    game = Game()
    for uci in ("f2f3","e7e5","g2g4"):
        game.commit(chess.Move.from_uci(uci))
    window.replace(Session(game,human_color=None))
    window.search_time.setValue(.1)
    window.request_reply()
    deadline = monotonic()+12.
    while not game.finished and monotonic() < deadline:
        window.on_tick()
        sleep(.005)
    assert game.result == "0-1"
    assert game.board.peek().uci() == "d8h4"


def test_digital_continuation_reuses_blocked_stockfish_move(window,monkeypatch):
    game = Game(chess.Board("7k/P7/8/8/8/8/8/4Q2K w - - 0 1"))
    physical = Session(game,human_color=chess.BLACK)
    blocked = game.board.parse_uci("a7a8q")
    with pytest.raises(ValueError,match="manca il pezzo"):
        physical.start_robot(blocked)
    window.replace(physical)
    dialogs = []

    def confirm(parent,title,message):
        dialogs.append(message)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox,"question",confirm)
    window.continue_digital()
    window.refresh()
    assert "a7a8q" in dialogs[0]
    assert window.session.digital and window.bench.isHidden()
    assert game.board.peek() == blocked
    assert len(game.board.pieces(chess.QUEEN,chess.WHITE)) == 2


def test_black_and_pgn_export(window,tmp_path,monkeypatch):
    profile = window.session.sim.profile
    game = Game()
    game.commit(chess.Move.from_uci("e2e4"))
    window.replace(Session(game,profile,chess.BLACK))
    window.automatic.setChecked(False)
    window.uci.setText("e5")
    window.submit_text()
    assert window.session.game.board.peek().uci() == "e7e5"
    path = tmp_path/"game.pgn"
    monkeypatch.setattr(QFileDialog,"getSaveFileName",lambda *args:(str(path),""))
    window.export_pgn()
    with path.open(encoding="utf8") as stream:
        exported = chess.pgn.read_game(stream)
    assert exported.headers["Black"] == "Giocatore"
    assert [move.uci() for move in exported.mainline_moves()] == ["e2e4","e7e5"]


def test_clock_flags_and_roundtrips(tmp_path):
    clock = ChessClock.from_settings({"clock":60})
    assert not clock.update(chess.WHITE,True,100)
    assert not clock.update(chess.WHITE,True,130)
    assert clock.remaining[chess.WHITE] == 30
    clock.update(chess.WHITE,False,135)
    assert not clock.update(chess.WHITE,True,150)
    assert clock.update(chess.WHITE,True,181)
    game = Game(timeout_color=chess.WHITE,settings={"clock":60,"remaining":clock.remaining})
    path = tmp_path/"game.json"
    game.save(path)
    loaded = Game.load(path)
    assert loaded.result == "0-1" and loaded.finished
    assert ChessClock.from_settings(loaded.settings).remaining == [60,0]


def test_exposure_and_occlusion_assessment():
    board = chess.Board()
    frame = render_scene(board.piece_map())
    brighter = np.clip(frame.astype(np.int16)+13,0,255).astype(np.uint8)
    measured = assess(brighter)
    assert measured.confidence == 1. and measured.pieces == colors(board.piece_map())
    assert 5 < measured.luminance_offset < 18
    brighter[150:340,100:280] = (0,0,255)
    occluded = assess(brighter)
    assert len(occluded.uncertain) > 1
    assert occluded.confidence < 1.


def test_cancelled_engine_refuses_to_start():
    engine = locate_engine()
    if not engine:
        pytest.skip("Stockfish non installato")
    token = SearchCancellation()
    token.cancel()
    with pytest.raises(EngineError,match="annullato"):
        best_move(chess.Board(),engine,seconds=20.,cancellation=token)
