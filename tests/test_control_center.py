import os
from time import monotonic, sleep
from math import radians

import chess
import chess.pgn
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from robochess.autonomy import Phase
from robochess.desktop_state import ChessClock
from robochess.engine import EngineError, SearchCancellation, best_move, locate_engine
from robochess.game import Game
from robochess.gui import MainWindow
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
    window.skill.setValue(7)
    window.speed.setCurrentIndex(1)
    window.launch_page.setCurrentIndex(2)
    window.save_preferences()
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        window.refresh()
    assert window.tabs.count() == 9
    assert window.inventory_table.rowCount() == 32
    assert isinstance(window.bench,BenchViewport) and isinstance(window.large_bench,BenchViewport)
    assert window.bench.session is window.large_bench.session is window.session
    assert window.calibration_table.item(63,0).text() == "h8"
    loaded = MainWindow(preferences=window.preferences)
    try:
        assert loaded.skill.value() == 7 and loaded.speed.currentIndex() == 1
        assert loaded.tabs.currentWidget() is loaded.robot_page
    finally:
        loaded.close()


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
