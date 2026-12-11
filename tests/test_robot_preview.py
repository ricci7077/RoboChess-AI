"""Anteprima 3D del banco nella Partita locale e nella partita Lichess.

Le traiettorie sono pianificate ed eseguite dal simulatore reale; solo la scelta della
mossa di Stockfish è sostituita, perché le prove non richiedono il motore installato.
"""
import json
import os
from time import monotonic, sleep

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QDialog, QApplication, QMessageBox, QPushButton

from collaudo_support import build_window, dispose, guarded
from robochess.fair_play import fair_play
from robochess.game import Game
from robochess.robot_preview import CLASSIC, EXPANDED, ROBOT, ConfirmedScene, MotionRecorder, ReplayScene
from robochess.robotics.hybrid import CONFIGURATIONS, HYBRID, LATERAL, PRINTED
from robochess.session import Session
from robochess.viewport import BenchViewport
from test_online import account, open_game, state


@pytest.fixture
def window(tmp_path):
    with guarded() as guard:
        win, transport = build_window(tmp_path)
        win.transport = transport
        win.guard = guard
        try:
            yield win
        finally:
            dispose(win)
    assert not guard.problems(), guard.problems()


def wait(condition, seconds=60.):
    limit = monotonic() + seconds
    while not condition() and monotonic() < limit:
        QApplication.processEvents()
        sleep(.005)
    assert condition()


def new_game_button(window):
    return next(b for b in window.play_page.findChildren(QPushButton) if b.text() == "Nuova partita")


def start_new_game(window, monkeypatch):
    """«Nuova partita» apre la finestra di configurazione: qui la si conferma con le scelte proposte."""
    from robochess.new_game_qt import NewGameDialog

    monkeypatch.setattr(NewGameDialog, "exec", lambda dialog: QDialog.DialogCode.Accepted)
    new_game_button(window).click()


def robochess_motion_error(text):
    from robochess.geometry import MotionError
    return MotionError(text)


def engine_reply(monkeypatch, window, uci):
    monkeypatch.setattr("robochess.gui.best_move", lambda board, *args: board.parse_uci(uci))
    window.engine_field.setText("stockfish-test")
    window.speed.setCurrentIndex(2)


def play_and_reply(window, human, reply_count):
    window.tabs.setCurrentWidget(window.play_page)
    window.uci.setText(human)
    window.action(window.submit_text)
    window.action(window.request_reply)
    wait(lambda: len(window.session.game.board.move_stack) >= reply_count or bool(window.session.fault))


def test_preview_is_visible_by_default_and_the_checkbox_hides_it(window):
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    assert not window.session.digital
    assert window.play_view == ROBOT and window.scene_toggle.isChecked()
    assert window.robot_preview.isVisible() and window.bench.isVisible()
    assert window.bench.session is window.large_bench.session is window.session
    assert window.bench.height() >= 160 and window.log.isVisible() and window.uci.isVisible()
    window.scene_toggle.setChecked(False)
    assert window.play_view == CLASSIC and not window.robot_preview.isVisible()
    assert window.play_view_selector.currentData() == CLASSIC
    window.scene_toggle.setChecked(True)
    assert window.play_view == ROBOT and window.robot_preview.isVisible()
    window.play_view_selector.setCurrentIndex(window.play_view_selector.findData(EXPANDED))
    QApplication.processEvents()
    assert window.play_view == EXPANDED and window.robot_preview.isVisible()
    assert window.robot_preview.parentWidget() is window.play_stage, "esteso: colonna dedicata"
    assert window.bench.height() > 400
    window.robot_preview.expand_button.click()
    QApplication.processEvents()
    assert window.play_view == ROBOT and window.robot_preview.parentWidget() is window.play_side


def test_board_keeps_its_size_and_stays_square_with_the_preview(window):
    window.tabs.setCurrentWidget(window.play_page)
    for size in ((1280, 720), (1366, 768), (1920, 1080)):
        window.resize(*size)
        QApplication.processEvents()
        window.set_play_view(CLASSIC)
        QApplication.processEvents()
        QApplication.processEvents()
        classic = window.board.geometry_cells()[2]
        window.set_play_view(ROBOT)
        QApplication.processEvents()
        QApplication.processEvents()
        robot = window.board.geometry_cells()[2]
        assert robot >= classic * .97, (size, classic, robot)
        rail = window.play_rail
        assert rail.verticalScrollBar().maximum() == 0, f"la colonna destra scorre a {size}"
        assert rail.horizontalScrollBar().maximum() == 0, size


def test_two_clicks_drag_and_keyboard_play_with_the_preview_visible(window, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from test_desktop_ux import square_position

    window.tabs.setCurrentWidget(window.play_page)
    window.speed.setCurrentIndex(2)
    QApplication.processEvents()
    assert window.robot_preview.isVisible() and not window.session.digital
    board, replies = window.board, iter(("e7e5", "b8c6", "g8f6"))
    monkeypatch.setattr("robochess.gui.best_move", lambda position, *args: position.parse_uci(next(replies)))
    window.engine_field.setText("stockfish-test")

    def reply(count):
        window.action(window.request_reply)
        wait(lambda: len(window.session.game.board.move_stack) >= count and not window.session.sim.active)
        assert not window.session.fault

    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.E2))
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.E4))
    assert window.session.game.board.peek().uci() == "e2e4", "due clic"
    reply(2)
    QTest.mousePress(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.G1))
    QTest.mouseRelease(board, Qt.MouseButton.LeftButton, pos=square_position(board, chess.F3))
    assert window.session.game.board.peek().uci() == "g1f3", "trascinamento"
    reply(4)
    window.uci.setFocus()
    QTest.keyClicks(window.uci, "Bc4")
    QTest.keyClick(window.uci, Qt.Key.Key_Return)
    assert window.session.game.board.peek().uci() == "f1c4", "tastiera SAN"
    reply(6)
    assert [move.uci() for move in window.session.game.board.move_stack] == [
        "e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"]
    assert window.robot_preview.isVisible() and window.recorder.last is not None


def test_digital_games_never_show_or_compute_the_preview(window):
    window.replace(Session(Game(settings={"digital": True}), digital=True))
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    assert window.play_view == ROBOT, "la preferenza resta salvata"
    assert window.effective_play_view() == CLASSIC
    assert not window.robot_preview.isVisible() and window.bench.isHidden()
    assert not window.scene_toggle.isEnabled() and "simulate" in window.scene_toggle.toolTip()
    assert not window.play_view_selector.model().item(1).isEnabled()
    window.action(lambda: window.set_play_view(EXPANDED))
    assert window.effective_play_view() == CLASSIC
    assert "partite simulate" in window.statusBar().currentMessage()


def test_preview_is_complete_on_the_first_frame_after_a_digital_game(window):
    """Il passaggio da partita digitale a simulata, a pagina nascosta, non schiaccia la scena alla comparsa."""
    window.replace(Session(Game(), digital=True))
    account(window.online.controller, window.transport)
    window.replace(Session(Game()))
    for _ in range(2):
        window.resize(853, 480)
        QApplication.processEvents()
    window.tabs.setCurrentWidget(window.tabs.widget(0))
    QApplication.processEvents()
    window.grab()
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    assert window.robot_preview.isVisible() and window.bench.height() >= 160
    assert window.robot_preview.height() >= window.robot_preview.minimumSizeHint().height()
    assert window.play_rail.horizontalScrollBar().maximum() == 0


def test_hidden_preview_is_not_painted_while_the_simulation_runs(window, monkeypatch):
    paints = []
    original = BenchViewport.paintEvent
    monkeypatch.setattr(BenchViewport, "paintEvent", lambda view, event: paints.append(view) or original(view, event))
    engine_reply(monkeypatch, window, "e7e5")
    window.set_play_view(CLASSIC)
    play_and_reply(window, "e2e4", 2)
    assert window.bench not in paints
    assert window.recorder.last is not None, "il movimento resta registrato anche con l'anteprima nascosta"
    window.set_play_view(ROBOT)
    QApplication.processEvents()
    window.bench.repaint()
    assert window.bench in paints


def test_robot_move_animates_preview_and_replay_leaves_the_game_unchanged(window, monkeypatch):
    engine_reply(monkeypatch, window, "e7e5")
    states, poses = set(), set()
    original_refresh = window.refresh_robot_preview

    def observe():
        original_refresh()
        states.add(window.robot_preview.state.text().split(" · ")[0])
        poses.add(window.bench.session.arm_pose.tcp)

    monkeypatch.setattr(window, "refresh_robot_preview", observe)
    play_and_reply(window, "e2e4", 2)
    assert [move.uci() for move in window.session.game.board.move_stack] == ["e2e4", "e7e5"]
    assert "In movimento" in states and len(poses) > 10
    recording = window.recorder.last
    assert recording.complete and recording.label == "Mossa e7e5"
    held = {frame.held for frame in recording.frames}
    assert chess.Piece(chess.PAWN, chess.BLACK) in held and None in held, "presa e rilascio"
    assert recording.frames[0].inventory.get("e7") and recording.frames[-1].inventory.get("e5")
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    assert window.robot_preview.replay_button.isEnabled()
    fen, clock = window.session.game.board.fen(), window.clock.label(chess.WHITE)
    window.robot_preview.replay_button.click()
    assert isinstance(window.bench.session, ReplayScene)
    assert window.bench.session.sim.inventory.get("e7"), "il replay riparte dalla posa iniziale"
    assert "Replay virtuale" in window.robot_preview.state.text()
    window.robot_preview.pause_button.click()
    index = window.replay.index
    QApplication.processEvents()
    sleep(.1)
    QApplication.processEvents()
    assert window.replay.index == index, "pausa del replay"
    window.robot_preview.pause_button.click()
    wait(lambda: window.replay is None, 30)
    assert window.bench.session is window.session
    assert window.session.game.board.fen() == fen and len(window.session.game.board.move_stack) == 2
    assert window.clock.label(chess.WHITE) == clock and not window.session.fault
    window.robot_preview.replay_button.click()
    window.robot_preview.stop_button.click()
    assert window.replay is None and not window.session.fault, "Arresta chiude solo il replay"


def test_capture_moves_the_captured_piece_to_a_deposit(window, monkeypatch):
    game = Game(chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"))
    window.replace(Session(game, window.session.sim.profile, chess.BLACK))
    engine_reply(monkeypatch, window, "e4d5")
    window.tabs.setCurrentWidget(window.play_page)
    window.action(window.request_reply)
    wait(lambda: window.session.game.board.move_stack or bool(window.session.fault))
    assert not window.session.fault
    assert window.session.game.board.peek().uci() == "e4d5"
    stored = {site: piece for site, piece in window.session.sim.inventory.items() if site.startswith("C")}
    assert chess.Piece(chess.PAWN, chess.BLACK) in stored.values()
    held = [frame.held for frame in window.recorder.last.frames if frame.held]
    assert held[0] == chess.Piece(chess.PAWN, chess.BLACK) and held[-1] == chess.Piece(chess.PAWN, chess.WHITE)
    assert "Catturati  ♟" in window.captured_text.text()


def test_unplannable_move_is_reported_and_never_committed(window, monkeypatch):
    window.action(lambda: window.switch_robot_configuration(LATERAL))
    engine_reply(monkeypatch, window, "d7d5")
    play_and_reply(window, "e2e4", 2)
    assert window.session.fault and [m.uci() for m in window.session.game.board.move_stack] == ["e2e4"]
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    panel = window.robot_preview
    assert panel.state.property("level") == "error"
    assert panel.state.text().startswith("Movimento non eseguito") and "d7d5" in panel.state.text()
    assert panel.recover_button.isVisible() and not panel.replay_button.isEnabled()
    panel.recover_button.click()
    assert not window.session.fault and len(window.session.game.board.move_stack) == 1


def test_new_game_resets_after_an_unplannable_move(window, monkeypatch):
    """BUG-015: dopo un rifiuto del pianificatore, Nuova partita riparte senza dover prima ripristinare."""
    window.action(lambda: window.switch_robot_configuration(LATERAL))
    engine_reply(monkeypatch, window, "d7d5")
    play_and_reply(window, "e2e4", 2)
    assert window.session.fault
    questions = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args: questions.append(args[2]) or QMessageBox.StandardButton.Yes)
    start_new_game(window, monkeypatch)
    assert questions and "interrott" in questions[0]
    assert not window.session.fault and not window.session.game.board.move_stack
    assert window.session.sim.profile.configuration == LATERAL
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    assert window.robot_preview.state.text().startswith("Braccio fermo")
    assert window.statusBar().currentMessage().startswith("Nuova partita")


def test_new_game_cancels_a_long_trajectory_search(window, monkeypatch):
    """BUG-015: una ricerca della traiettoria in corso non impedisce di iniziare una nuova partita."""
    from threading import Event

    started, finished = Event(), Event()

    def slow(request, pose, cancelled=None):
        started.set()
        cancelled.wait(30)
        finished.set()
        raise robochess_motion_error("Pianificazione annullata.")

    monkeypatch.setattr("robochess.gui.resolve_move", slow)
    engine_reply(monkeypatch, window, "e7e5")
    window.tabs.setCurrentWidget(window.play_page)
    window.uci.setText("e2e4")
    window.action(window.submit_text)
    window.action(window.request_reply)
    wait(lambda: started.is_set() and window.preflight is not None)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    start_new_game(window, monkeypatch)
    assert finished.wait(5), "la ricerca annullata termina"
    assert window.preflight is None and window.future is None and not window.session.fault
    assert not window.session.game.board.move_stack
    for _ in range(10):
        QApplication.processEvents()
    assert not window.session.game.board.move_stack and not window.session.fault, "il risultato annullato è ignorato"


def test_new_game_can_be_declined_while_the_arm_is_blocked(window, monkeypatch):
    window.action(lambda: window.switch_robot_configuration(LATERAL))
    engine_reply(monkeypatch, window, "d7d5")
    play_and_reply(window, "e2e4", 2)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    start_new_game(window, monkeypatch)
    assert window.session.fault and [m.uci() for m in window.session.game.board.move_stack] == ["e2e4"]


def test_configuration_selectors_stay_synchronised_and_are_locked_during_motion(window, monkeypatch):
    selectors = (window.preview_configuration, window.simulator_configuration, window.robot_configuration)
    for key, _label in CONFIGURATIONS:
        window.preview_configuration.setCurrentIndex(window.preview_configuration.findData(key))
        assert window.session.sim.profile.configuration == key
        assert window.bench.session is window.session
        assert {selector.currentData() for selector in selectors} == {key}
    window.preview_configuration.setCurrentIndex(window.preview_configuration.findData("DESKTOP"))
    engine_reply(monkeypatch, window, "e7e5")
    window.tabs.setCurrentWidget(window.play_page)
    window.uci.setText("e2e4")
    window.action(window.submit_text)
    window.action(window.request_reply)
    wait(lambda: window.session.active)
    QApplication.processEvents()
    assert not window.preview_configuration.isEnabled()
    window.action(lambda: window.switch_robot_configuration(HYBRID))
    assert window.session.sim.profile.configuration == "DESKTOP"
    assert "Attendi" in window.statusBar().currentMessage()
    wait(lambda: not window.session.active and len(window.session.game.board.move_stack) == 2)


@pytest.mark.parametrize("configuration", ["DESKTOP", LATERAL, PRINTED, HYBRID])
def test_validated_move_plays_in_the_preview_for_each_configuration(window, monkeypatch, configuration):
    window.action(lambda: window.switch_robot_configuration(configuration))
    assert window.session.sim.profile.configuration == configuration
    assert window.preview_configuration.currentData() == configuration
    engine_reply(monkeypatch, window, "e7e5")
    play_and_reply(window, "e2e4", 2)
    assert not window.session.fault, window.session.fault
    assert window.session.sim.scene.get(chess.E5) == chess.Piece(chess.PAWN, chess.BLACK)
    recording = window.recorder.last
    assert recording.profile is window.session.sim.profile and recording.complete and len(recording.frames) > 10
    window.tabs.setCurrentWidget(window.play_page)
    QApplication.processEvents()
    image = window.bench.grab().toImage()
    assert len({image.pixel(x, y) for x in range(0, image.width(), 9) for y in range(0, image.height(), 9)}) > 40


def test_view_mode_sizes_and_automatic_preview_are_saved(tmp_path):
    with guarded() as guard:
        first, _ = build_window(tmp_path)
        try:
            first.tabs.setCurrentWidget(first.play_page)
            first.set_play_view(EXPANDED)
            QApplication.processEvents()
            first.play_split.setSizes([300, 500, 400])
            first.remember_play_split()
            first.auto_preview.setChecked(False)
            saved = first.play_split.sizes()
        finally:
            dispose(first)
        stored = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))["play_view"]
        assert stored["mode"] == EXPANDED and stored["auto"] is False and stored["sizes"]["expanded"] == saved
        second, _ = build_window(tmp_path)
        try:
            second.tabs.setCurrentWidget(second.play_page)
            QApplication.processEvents()
            assert second.play_view == EXPANDED and not second.auto_preview.isChecked()
            restored = second.play_split.sizes()
            assert all(abs(a / sum(restored) - b / sum(saved)) < .01 for a, b in zip(restored, saved)), (restored, saved)
            second.set_play_view(CLASSIC)
            second.action(second.new_game)
            assert second.play_view == CLASSIC, "senza visualizzazione automatica la vista resta classica"
            second.auto_preview.setChecked(True)
            second.action(second.new_game)
            assert second.play_view == EXPANDED, "nuova partita simulata: torna l'ultima vista robotica"
        finally:
            dispose(second)
    assert not guard.problems()


def test_invalid_view_preferences_fall_back_without_losing_other_settings(tmp_path):
    preferences = tmp_path / "settings.json"
    with guarded():
        first, _ = build_window(tmp_path)
        first.difficulty.set_choice("expert", 1500)
        dispose(first)
        data = json.loads(preferences.read_text(encoding="utf-8"))
        data["play_view"] = {"mode": "galleggiante", "auto": "sì", "sizes": {"robot": [1, "x"], "altro": [1, 2, 3]}}
        preferences.write_text(json.dumps(data), encoding="utf-8")
        second, _ = build_window(tmp_path)
        try:
            assert second.play_view == ROBOT and second.auto_preview.isChecked() and second.play_sizes == {}
            assert second.difficulty.level_key() == "expert"
            assert not list(tmp_path.glob("settings.illeggibile-*.json"))
        finally:
            dispose(second)


def test_focus_mode_and_compact_menu_keep_the_preview(window):
    window.tabs.setCurrentWidget(window.play_page)
    window.toggle_focus_mode()
    QApplication.processEvents()
    try:
        assert window.robot_preview.isVisible() and window.board.isVisible() and window.reply_button.isVisible()
        assert not window.scene_toggle.isVisible() and window.play_view_selector.isVisible()
    finally:
        window.toggle_focus_mode()
    window.toggle_sidebar()
    QApplication.processEvents()
    assert window.robot_preview.isVisible() and window.sidebar.width() == 58
    window.toggle_sidebar()


def test_recorder_keeps_frame_limit_and_closes_interrupted_motion():
    from robochess.kinematics import ArmModel
    from robochess.motion import MotionProfile

    profile = MotionProfile()
    model = ArmModel.from_profile(profile)

    class Fake:
        def __init__(self):
            self.active, self.fault, self.pending = True, "", chess.Move.from_uci("e7e5")
            self.planned = self.original_waypoints = ()
            self.sim = type("Sim", (), {"profile": profile, "inventory": {}, "held": None, "phase": "Prova"})()
            self.z = 150.

        @property
        def arm_pose(self):
            return model.inverse((150., 150., self.z), grip=profile.arm.limits[5][0])

    recorder = MotionRecorder(limit=40)
    fake = Fake()
    for step in range(200):
        fake.z = 150. - step * .2
        recorder.observe(fake)
    assert recorder.recording and len(recorder._frames) <= 41 and recorder._stride >= 4
    fake.fault = "Collisione simulata"
    recorder.observe(fake)
    assert recorder.last is not None and not recorder.last.complete and not recorder.recording
    replay = ReplayScene(recorder.last)
    steps = 0
    while replay.advance():
        steps += 1
    assert replay.finished and steps >= len(recorder.last.frames) - 1


def test_online_bench_shows_only_server_confirmed_moves(window, monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("L'anteprima online non usa Stockfish.")

    monkeypatch.setattr("robochess.gui.best_move", forbidden)
    panel = window.online
    built = []
    original = ConfirmedScene.__init__
    monkeypatch.setattr(ConfirmedScene, "__init__", lambda scene, *args: built.append(args) or original(scene, *args))
    window.tabs.setCurrentWidget(panel)
    account(panel.controller, window.transport)
    stream = open_game(panel.controller, window.transport, "e2e4", black=True)
    QApplication.processEvents()
    assert fair_play.active and not built, "nessuna scena finché la scheda Banco 3D è chiusa"
    panel.match_details.setCurrentWidget(panel.bench_tab)
    QApplication.processEvents()
    scene = panel.bench_view.session
    assert isinstance(scene, ConfirmedScene) and scene.sim.inventory.get("e4") == chess.Piece(chess.PAWN, chess.WHITE)
    assert scene.sim.profile is window.session.sim.profile and scene.planned == ()
    assert window.session.game.board.move_stack == [], "la partita locale non cambia"
    panel.select(chess.E7)
    panel.select(chess.E5)
    QApplication.processEvents()
    assert panel.controller.pending is not None
    assert panel.bench_view.session.sim.inventory.get("e7"), "la mossa in attesa non compare prima della conferma"
    stream.record(state("e2e4 e7e5"))
    QApplication.processEvents()
    assert panel.bench_view.session.sim.inventory.get("e5") == chess.Piece(chess.PAWN, chess.BLACK)
    notice = panel.bench_tab.findChildren(type(panel.bench_status))[-1]
    assert "Lichess" in panel.bench_status.text() and "robot reale disabilitato" in notice.text()
    assert "collaudo hardware" in notice.toolTip()
    assert fair_play.active and len(built) == 2
