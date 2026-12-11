"""Scacchiera 3D prospettica: pezzi, inquadratura fissa, selezione delle 64 caselle, interazione, ripiego sul 2D."""
from __future__ import annotations

import ast
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import chess
import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

import robochess.board3d as board3d
import robochess.gui as gui_module
import robochess.session as session_module
from robochess.board_render import BOARD_THEMES, QUALITIES, VIEW_2D, VIEW_3D, GraphicsSettings
from robochess.game import Game
from robochess.gui import MainWindow
from robochess.piece_models import HEIGHTS, piece_solid
from robochess.session import Session
from robochess.views import BoardView

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]
MIDDLEGAME = "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 9"


def pixels(image) -> np.ndarray:
    image = image.convertToFormat(image.Format.Format_RGBA8888)
    return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)[
        :, :image.width(), :3].copy()


@pytest.fixture
def view():
    board = BoardView(Session(Game(chess.Board()), digital=True))
    board.resize(640, 520)
    board.set_view_mode(VIEW_3D)
    board.show()
    QTest.qWaitForWindowExposed(board)
    board.grab()
    yield board
    board.close()


# Modelli dei pezzi -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", chess.PIECE_TYPES)
@pytest.mark.parametrize("quality", QUALITIES)
def test_piece_solids_are_closed_lit_meshes(kind, quality):
    solid = piece_solid(kind, quality)
    assert solid.faces.ndim == 3 and solid.faces.shape[1:] == (4, 3) and len(solid.faces) > 40
    assert np.isfinite(solid.faces).all() and np.isfinite(solid.normals).all()
    assert np.allclose(np.linalg.norm(solid.normals, axis=1), 1., atol=1e-6)
    assert solid.faces[:, :, 2].min() >= -1e-9          # nessuna parte sotto la scacchiera
    assert abs(solid.faces[:, :, 0].mean()) < .05         # centrato sulla casella


def test_staunton_proportions_and_six_distinct_sprites():
    assert HEIGHTS[chess.PAWN] < HEIGHTS[chess.ROOK] < HEIGHTS[chess.BISHOP] < HEIGHTS[chess.QUEEN]
    seen = {}
    for color in chess.COLORS:
        for kind in chess.PIECE_TYPES:
            sprite = board3d.sprite(kind, color, 50., 60, "medium", False, 0.)
            alpha = pixels(sprite.mask.convertToFormat(sprite.mask.Format.Format_ARGB32))
            assert sprite.image.width() > 10 and sprite.image.height() > 10
            seen[color, kind] = (sprite.image.width(), sprite.image.height())
    # Il re è il pezzo più alto, il pedone il più basso, in entrambi i colori.
    for color in chess.COLORS:
        heights = {kind: seen[color, kind][1] for kind in chess.PIECE_TYPES}
        assert heights[chess.KING] == max(heights.values()) and heights[chess.PAWN] == min(heights.values())
    white = board3d.sprite(chess.QUEEN, True, 50., 60, "medium", False, 0.)
    black = board3d.sprite(chess.QUEEN, False, 50., 60, "medium", False, 0.)
    assert pixels(white.image).mean() > pixels(black.image).mean() + 40


def test_three_d_modules_never_import_robotics():
    forbidden = ("robotics", "viewport", "kinematics", "planner", "simulator", "vision", "camera", "serial")
    for name in ("board3d.py", "board_render.py", "piece_models.py", "board_animation.py", "graphics_qt.py"):
        tree = ast.parse((ROOT / "robochess" / name).read_text(encoding="utf-8"))
        modules = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        modules += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        assert not [module for module in modules if any(word in module for word in forbidden)], name


# Inquadratura fissa ---------------------------------------------------------------------------------------------

def test_camera_is_fixed_frontal_and_symmetric(view):
    renderer = view.renderer
    camera = renderer.camera
    assert 45 <= camera.elevation_deg <= 60
    polygon = renderer.board_polygon()
    near_left, near_right, far_right, far_left = (polygon[i] for i in range(4))
    centre = view.width() / 2
    assert near_left.x() + near_right.x() == pytest.approx(2 * centre, abs=1.)
    assert far_left.x() + far_right.x() == pytest.approx(2 * centre, abs=1.)
    assert near_right.x() - near_left.x() > far_right.x() - far_left.x()   # prospettiva: il lato vicino è più largo
    before = polygon
    event = QWheelEvent(QPointF(320, 260), QPointF(320, 260), QPoint(0, 0), QPoint(0, 240),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(view, event)
    view.grab()
    assert renderer.board_polygon() == before and camera.elevation_deg == board3d.ELEVATION_DEG
    assert not hasattr(renderer, "orbit") and not hasattr(camera, "rotate")


@pytest.mark.parametrize("size", [(320, 240), (640, 520), (900, 500), (500, 900), (1600, 1000)])
def test_auto_fit_keeps_board_and_pieces_inside_any_window(view, size):
    view.resize(*size)
    view.grab()
    polygon = view.renderer.board_polygon().boundingRect()
    assert polygon.left() >= 0 and polygon.right() <= size[0]
    assert polygon.top() >= 0 and polygon.bottom() <= size[1]
    for _square, rect, _sprite in view.renderer._hits:
        assert rect.top() >= -1 and rect.left() >= -1 and rect.right() <= size[0] + 1
    # Stessa prospettiva a ogni dimensione: cambia soltanto la scala.
    assert view.renderer.camera.elevation_deg == board3d.ELEVATION_DEG


def test_orientation_follows_white_and_black_sides(view):
    view.orientation = chess.WHITE
    view.grab()
    a1, h8 = view.square_center(chess.A1), view.square_center(chess.H8)
    assert a1.x() < h8.x() and a1.y() > h8.y()          # a1 vicino a sinistra
    view.orientation = chess.BLACK
    view.grab()
    a1, h8 = view.square_center(chess.A1), view.square_center(chess.H8)
    assert a1.x() > h8.x() and a1.y() < h8.y()          # col Nero in basso, a1 lontano a destra


# Selezione delle caselle ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("fen", [chess.STARTING_FEN, MIDDLEGAME, "8/8/8/8/8/8/8/8 w - - 0 1"])
@pytest.mark.parametrize("white_bottom", [True, False])
def test_all_64_squares_are_selectable(view, fen, white_bottom):
    board = chess.Board(fen)
    view.analysis_board = board          # anche la scacchiera vuota (non è una partita valida)
    view.orientation = white_bottom
    view.grab()
    plane = view.renderer.plane_transform(white_bottom)
    for square in chess.SQUARES:
        if board.piece_at(square) or not board.piece_map():
            # Il centro di una casella occupata seleziona sempre il proprio pezzo.
            assert view._square_at(view.square_center(square)) == square, chess.square_name(square)
        # Ogni casella ha una parte ben visibile che la seleziona (prospettiva e pezzi davanti compresi).
        hits = 0
        for u in (.15, .325, .5, .675, .85):
            for v in (.15, .325, .5, .675, .85):
                point = plane.map(QPointF(chess.square_file(square) + u, chess.square_rank(square) + v))
                hits += view._square_at(point) == square
        assert hits >= 10, (chess.square_name(square), hits)


def test_clicking_a_partly_hidden_capture_target_selects_the_target(view):
    board = chess.Board("4k3/8/8/8/3p4/4K3/8/8 w - - 0 1")   # il re in e3 può catturare in d4
    view.session.game = Game(board)
    view.selected = chess.E3
    view.grab()
    prefer = view._prefer()
    assert chess.D4 in prefer
    assert view._square_at(view.square_center(chess.D4), prefer) == chess.D4


def test_outside_the_board_selects_nothing(view):
    assert view._square_at(QPointF(2, 2)) is None
    assert view._square_at(QPointF(view.width() - 2, view.height() - 2)) is None


# Disegno ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("theme", BOARD_THEMES)
def test_every_palette_renders_with_pieces_coordinates_and_highlights(view, theme):
    view.board_theme = BOARD_THEMES[theme]
    plain = pixels(view.grab().toImage())
    assert len(view.renderer._hits) == 32
    view.selected = chess.E2
    selected = pixels(view.grab().toImage())
    centre = view.square_center(chess.E3)   # punto delle mosse legali
    ratio = plain.shape[1] / view.width()
    x, y = round(centre.x() * ratio), round(centre.y() * ratio)
    assert np.abs(plain[y - 2:y + 3, x - 2:x + 3].astype(int) - selected[y - 2:y + 3, x - 2:x + 3]).sum() > 100


def test_arrows_are_projected_on_the_board_plane(view):
    plain = pixels(view.grab().toImage())
    view.show_arrows([(chess.Move.from_uci("e2e4"), "#2f8f5b", False)])
    arrow = pixels(view.grab().toImage())
    middle = view.renderer.plane_transform(True).map(QPointF(4.5, 2.6))
    ratio = plain.shape[1] / view.width()
    x, y = round(middle.x() * ratio), round(middle.y() * ratio)
    patch = arrow[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3).astype(int)
    assert (patch[:, 1] > patch[:, 0] + 25).any()          # verde della freccia sul piano
    assert np.abs(plain.astype(int) - arrow).sum() > 0


@pytest.mark.parametrize("quality", QUALITIES)
@pytest.mark.parametrize("shadows", [True, False])
def test_quality_levels_and_shadows(view, quality, shadows):
    settings = GraphicsSettings(view=VIEW_3D, quality=quality, shadows=shadows)
    view.apply_graphics(settings)
    image = pixels(view.grab().toImage())
    assert image.std() > 10 and len(view.renderer._hits) == 32


def test_check_and_mate_marks_are_drawn_on_the_king_square(view):
    board = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    view.session.game = Game(board)
    frame = view.frame()
    assert frame.check == chess.E1 and frame.mate
    view.grab()


def test_static_layer_is_reused_while_idle(view):
    view.grab()
    layer = view.renderer._static
    count = view.paint_count
    view.grab()
    assert view.renderer._static is layer and view.paint_count == count + 1


# Ripiego automatico sul 2D ----------------------------------------------------------------------------------------

def test_unavailable_3d_falls_back_to_2d_with_a_message(monkeypatch):
    board = BoardView(Session(Game(), digital=True))
    messages = []
    board.view_fallback.connect(messages.append)
    monkeypatch.setattr(board3d, "three_d_support", lambda: (False, "Scacchiera 3D non disponibile: prova."))
    board.set_view_mode(VIEW_3D)
    assert board.view_mode == VIEW_2D and messages == ["Scacchiera 3D non disponibile: prova."]


def test_render_error_in_3d_falls_back_to_2d_without_crashing(view, monkeypatch):
    messages = []
    view.view_fallback.connect(messages.append)

    def broken(*_args):
        raise RuntimeError("errore simulato")

    monkeypatch.setattr(board3d.Renderer3D, "paint", broken)
    view.update()
    view.grab()
    assert view.view_mode == VIEW_2D and messages and "2D" in messages[0]
    view.grab()


# Finestra principale: partita senza robot in 3D ------------------------------------------------------------------

@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    win = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False, startup_from_preferences=True)
    win.automatic.setChecked(False)
    win.resize(1366, 768)
    win.show()
    APP.processEvents()
    yield win
    win.close()
    APP.processEvents()


@pytest.fixture
def no_robotics(monkeypatch):
    calls = []

    def forbidden(name):
        def call(*args, **kwargs):
            calls.append(name)
            raise AssertionError(f"robotica invocata dalla vista 3D: {name}")
        return call

    monkeypatch.setattr(session_module, "Simulator", forbidden("Simulator"))
    monkeypatch.setattr(session_module.ArmModel, "inverse", forbidden("ArmModel.inverse"))
    monkeypatch.setattr(session_module, "resolve_move", forbidden("resolve_move"))
    monkeypatch.setattr(gui_module, "resolve_move", forbidden("resolve_move"))
    monkeypatch.setattr(session_module, "plan_route", forbidden("plan_route"))
    monkeypatch.setattr(session_module, "obstacle_check", forbidden("obstacle_check"))
    return calls


def to_3d(window):
    window.tabs.setCurrentWidget(window.play_page)
    window.board_view_toggle.buttons[VIEW_3D].click()
    APP.processEvents()
    window.board.grab()
    assert window.board.view_mode == VIEW_3D


def point(board, square):
    centre = board.square_center(square)
    return QPoint(round(centre.x()), round(centre.y()))


def test_two_clicks_drag_and_keyboard_in_3d_without_robotics(window, no_robotics):
    window.replace(Session(Game(), digital=True))
    to_3d(window)
    board = window.board
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.E2))
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.E4))
    assert window.session.game.board.peek().uci() == "e2e4"
    window.session.game.board.push_uci("e7e5")   # risposta dell'avversario, senza motore
    board.update()
    board.grab()
    # Trascinamento: il pezzo segue il puntatore e la mossa parte al rilascio.
    QTest.mousePress(board, Qt.MouseButton.LeftButton, pos=point(board, chess.G1))
    QTest.mouseMove(board, point(board, chess.G2))
    QTest.mouseMove(board, point(board, chess.F3))
    assert board.frame().drag is not None
    QTest.mouseRelease(board, Qt.MouseButton.LeftButton, pos=point(board, chess.F3))
    assert window.session.game.board.peek().uci() == "g1f3"
    window.session.game.board.push_uci("b8c6")
    board.update()
    # Tastiera: frecce, Invio, Esc.
    board.setFocus()
    QTest.keyClick(board, Qt.Key.Key_Up)          # il cursore compare in e2 (bianco in basso)
    for key in (Qt.Key.Key_Right, Qt.Key.Key_Right, Qt.Key.Key_Right, Qt.Key.Key_Left, Qt.Key.Key_Left,
                Qt.Key.Key_Down):
        QTest.keyClick(board, key)
    assert board.cursor_square == chess.F1
    QTest.keyClick(board, Qt.Key.Key_Return)
    assert board.selected == chess.F1
    QTest.keyClick(board, Qt.Key.Key_Backspace)   # Esc resta l'arresto software della finestra
    assert board.selected is None
    assert not window.session.fault
    QTest.keyClick(board, Qt.Key.Key_Return)
    for _ in range(4):
        QTest.keyClick(board, Qt.Key.Key_Up)
        QTest.keyClick(board, Qt.Key.Key_Left)
    assert board.cursor_square == chess.B5
    QTest.keyClick(board, Qt.Key.Key_Return)
    assert window.session.game.board.peek().uci() == "f1b5"
    assert no_robotics == [] and not window.session.robotics_ready


def test_selected_piece_can_be_dragged_or_deselected(window):
    window.replace(Session(Game(), digital=True))
    to_3d(window)
    board = window.board
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.D2))
    assert board.selected == chess.D2
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.D2))   # secondo clic: deseleziona
    assert board.selected is None
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.D2))
    QTest.mousePress(board, Qt.MouseButton.LeftButton, pos=point(board, chess.D2))   # già selezionato: trascina
    QTest.mouseMove(board, point(board, chess.D3))
    QTest.mouseMove(board, point(board, chess.D4))
    QTest.mouseRelease(board, Qt.MouseButton.LeftButton, pos=point(board, chess.D4))
    assert window.session.game.board.peek().uci() == "d2d4"


def test_invalid_move_in_3d_leaves_the_position_unchanged(window):
    window.replace(Session(Game(), digital=True))
    to_3d(window)
    board = window.board
    fen = window.session.game.board.fen()
    QTest.mousePress(board, Qt.MouseButton.LeftButton, pos=point(board, chess.E2))
    QTest.mouseMove(board, point(board, chess.E3))
    QTest.mouseMove(board, point(board, chess.E5))
    QTest.mouseRelease(board, Qt.MouseButton.LeftButton, pos=point(board, chess.E5))
    assert window.session.game.board.fen() == fen
    assert board.frame().drag is None and board.frame().pieces == window.session.game.board.piece_map()


@pytest.mark.parametrize("name, kind", [("Donna", chess.QUEEN), ("Torre", chess.ROOK), ("Alfiere", chess.BISHOP),
                                        ("Cavallo", chess.KNIGHT)])
def test_promotion_selector_in_3d(window, monkeypatch, name, kind):
    monkeypatch.setattr(QInputDialog, "getItem", lambda *_: (name, True))
    window.replace(Session(Game(chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")), digital=True))
    to_3d(window)
    board = window.board
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.A7))
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=point(board, chess.A8))
    assert window.session.game.board.peek() == chess.Move(chess.A7, chess.A8, kind)


def test_view_switch_keeps_game_clock_engine_and_preferences(window):
    window.replace(Session(Game(settings={"clock": 300}), digital=True))
    window.tabs.setCurrentWidget(window.play_page)
    window.uci.setText("e4")
    window.action(window.submit_text)
    snapshot = lambda: (window.session.game.board.fen(), list(window.session.game.board.move_stack),  # noqa: E731
                        window.session.human_color, window.session.game.settings.get("clock"),
                        window.session.game.settings.get("opponent"), window.difficulty.level_key(),
                        window.session.game.finished)
    state = snapshot()
    for mode in (VIEW_3D, VIEW_2D, VIEW_3D):
        window.board_view_toggle.buttons[mode].click()
        APP.processEvents()
        assert all(board.view_mode == mode for board in window.all_boards())
        assert snapshot() == state
    assert window.graphics_panel.view.currentData() == VIEW_3D
    restored = MainWindow(preferences=window.preferences, verify_engine=False)
    try:
        assert restored.graphics.view == VIEW_3D and restored.board.view_mode == VIEW_3D
        assert restored.board_view_toggle.mode() == VIEW_3D
    finally:
        restored.close()


def test_graphics_settings_persist_and_tolerate_bad_values(window):
    panel = window.graphics_panel
    panel.speed.setCurrentIndex(panel.speed.findData("custom"))
    panel.custom_ms.setValue(450)
    panel.reduced_motion.setChecked(True)
    panel.quality.setCurrentIndex(panel.quality.findData("high"))
    panel.shadows.setChecked(False)
    panel.highlight_legal.setChecked(False)
    assert window.board.animator.settings.duration_ms == 450 and window.board.graphics.quality == "high"
    saved = GraphicsSettings.from_preferences(
        __import__("json").loads(window.preferences.read_text(encoding="utf-8"))["graphics"])
    assert (saved.animation.duration_ms, saved.animation.reduced_motion, saved.quality, saved.shadows,
            saved.highlight_legal) == (450, True, "high", False, False)
    tolerant = GraphicsSettings.from_preferences({"view": "4d", "duration_ms": -5, "quality": 3, "shadows": "sì",
                                                  "speed": "fast"})
    assert (tolerant.view, tolerant.animation.duration_ms, tolerant.quality, tolerant.shadows) == (
        VIEW_2D, 100, "medium", True)
    assert GraphicsSettings.from_preferences(None) == GraphicsSettings()


def test_new_installation_defaults_to_2d(tmp_path):
    window = MainWindow(preferences=tmp_path / "nuova.json", verify_engine=False)
    try:
        assert window.graphics.view == VIEW_2D and window.board.view_mode == VIEW_2D
        assert window.board_view_toggle.mode() == VIEW_2D
        assert window.graphics.animation.duration_ms == 200
    finally:
        window.close()
