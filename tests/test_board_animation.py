"""Animazioni dei pezzi: pianificazione delle transizioni, durata nel tempo, nessuna coda, sincronizzazione."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import chess
import pytest
from PySide6.QtCore import QElapsedTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from robochess.board_animation import (
    KNIGHT_LIFT, REDUCED_MOTION_MS, SPEEDS, AnimationSettings, Animator, plan,
)
from robochess.board_render import VIEW_2D, VIEW_3D, GraphicsSettings
from robochess.fair_play import fair_play
from robochess.game import Game
from robochess.session import Session
from robochess.views import BoardView

APP = QApplication.instance() or QApplication([])


def wait_until(condition, timeout_ms=3000):
    clock = QElapsedTimer()
    clock.start()
    while not condition() and clock.elapsed() < timeout_ms:
        QTest.qWait(10)
    return condition()


def transition(fen: str, uci: str, dropped=None):
    before = chess.Board(fen)
    after = before.copy()
    after.push_uci(uci)
    return plan(before.piece_map(), before, after.piece_map(), after, dropped)


def ends(result):
    return {track.square: (track.start, track.end) for track in result.tracks if track.square is not None}


def test_normal_move_slides_one_piece_and_hides_its_destination():
    result = transition(chess.STARTING_FEN, "e2e4")
    assert [track.piece for track in result.tracks] == [chess.Piece(chess.PAWN, chess.WHITE)]
    assert ends(result) == {chess.E4: ((4.5, 1.5), (4.5, 3.5))}
    assert result.hidden == {chess.E4}
    assert not result.backward


def test_capture_fades_the_victim_under_the_moving_piece():
    result = transition("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2", "e4d5")
    victim = next(track for track in result.tracks if track.square is None)
    assert victim.piece == chess.Piece(chess.PAWN, chess.BLACK)
    assert victim.fade == (1., 0.) and victim.layer == 0
    assert victim.start == victim.end == (3.5, 4.5)
    # A metà percorso il pezzo catturato è ancora visibile, alla fine è scomparso.
    assert victim.at(.3, reduced=False)[0][4] == pytest.approx(1.)
    assert victim.at(1., reduced=False)[0][4] == pytest.approx(0.)


@pytest.mark.parametrize("fen, uci, king, rook", [
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", (chess.G1, (4.5, .5), (6.5, .5)), (chess.F1, (7.5, .5), (5.5, .5))),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1", (chess.C1, (4.5, .5), (2.5, .5)), (chess.D1, (.5, .5), (3.5, .5))),
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8g8", (chess.G8, (4.5, 7.5), (6.5, 7.5)), (chess.F8, (7.5, 7.5), (5.5, 7.5))),
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8", (chess.C8, (4.5, 7.5), (2.5, 7.5)), (chess.D8, (.5, 7.5), (3.5, 7.5))),
])
def test_castling_moves_king_and_rook_together(fen, uci, king, rook):
    result = transition(fen, uci)
    assert ends(result) == {king[0]: king[1:], rook[0]: rook[1:]}
    assert result.hidden == {king[0], rook[0]}
    assert len(result.tracks) == 2   # un'unica transizione: re e torre insieme


def test_castling_written_as_king_takes_rook_uses_the_real_rook():
    before = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    move = before.parse_uci("e1h1")   # notazione Chess960 normalizzata da python-chess
    after = before.copy()
    after.push(move)
    result = plan(before.piece_map(), before, after.piece_map(), after)
    assert set(ends(result)) == {chess.G1, chess.F1}


def test_en_passant_removes_the_victim_from_its_real_square():
    result = transition("rnbqkbnr/pp1ppppp/8/2pP4/8/8/PPP1PPPP/RNBQKBNR w KQkq c6 0 3", "d5c6")
    victim = next(track for track in result.tracks if track.square is None)
    assert victim.start == (2.5, 4.5)       # c5, non la casella di arrivo c6
    assert ends(result) == {chess.C6: ((3.5, 4.5), (2.5, 5.5))}


@pytest.mark.parametrize("promotion", [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT])
def test_every_promotion_cross_fades_pawn_into_the_chosen_piece(promotion):
    uci = "b7b8" + chess.piece_symbol(promotion)
    result = transition("8/1P4k1/8/8/8/8/8/K7 w - - 0 1", uci)
    track = result.tracks[0]
    assert track.piece == chess.Piece(chess.PAWN, chess.WHITE)
    assert track.becomes == chess.Piece(promotion, chess.WHITE)
    start = {piece: opacity for piece, *_rest, opacity in track.at(0., reduced=False)}
    end = {piece: opacity for piece, *_rest, opacity in track.at(1., reduced=False)}
    assert start.get(chess.Piece(chess.PAWN, chess.WHITE)) == pytest.approx(1.)
    assert end.get(chess.Piece(promotion, chess.WHITE)) == pytest.approx(1.)
    assert end.get(chess.Piece(chess.PAWN, chess.WHITE), 0.) == pytest.approx(0.)


def test_promotion_with_capture_fades_the_captured_piece():
    result = transition("r6k/1P6/8/8/8/8/8/K7 w - - 0 1", "b7a8q")
    assert any(track.square is None and track.piece.piece_type == chess.ROOK for track in result.tracks)


def test_knight_jumps_with_a_short_lift_that_lands_on_the_board():
    track = transition(chess.STARTING_FEN, "g1f3").tracks[0]
    assert track.lift
    lifts = [track.at(t, reduced=False)[0][3] for t in (0., .5, 1.)]
    assert lifts[0] == pytest.approx(0.) and lifts[2] == pytest.approx(0., abs=1e-9)
    assert lifts[1] == pytest.approx(KNIGHT_LIFT)


def test_dragged_piece_does_not_slide_back_from_its_origin():
    result = transition(chess.STARTING_FEN, "e2e4", dropped=(chess.E2, chess.E4))
    assert ends(result) == {chess.E4: ((4.5, 3.5), (4.5, 3.5))}


def test_backward_navigation_animates_the_move_in_reverse():
    before = chess.Board()
    before.push_uci("e2e4")
    after = before.copy()
    after.pop()
    result = plan(before.piece_map(), before, after.piece_map(), after)
    assert result.backward
    assert ends(result) == {chess.E2: ((4.5, 3.5), (4.5, 1.5))}


def test_backward_capture_brings_the_victim_back():
    before = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
    before.push_uci("e4d5")
    after = before.copy()
    after.pop()
    result = plan(before.piece_map(), before, after.piece_map(), after)
    victim = next(track for track in result.tracks if track.fade == (0., 1.))
    assert victim.square == chess.D5


def test_positions_differing_by_more_than_one_move_snap_without_animation():
    before = chess.Board()
    after = chess.Board()
    for uci in ("e2e4", "e7e5"):
        after.push_uci(uci)
    assert plan(before.piece_map(), before, after.piece_map(), after) is None
    assert plan(before.piece_map(), before, before.piece_map(), before) is None
    # Pezzi mostrati diversi dalla mossa (banco simulato a metà trasferimento): nessuna animazione.
    moved = chess.Board()
    moved.push_uci("e2e4")
    partial = moved.piece_map()
    del partial[chess.E4]
    assert plan(before.piece_map(), before, partial, moved) is None


def test_speed_presets_reduced_motion_and_caps():
    settings = AnimationSettings()
    assert settings.effective_ms() == SPEEDS["normal"] == 200
    assert (SPEEDS["off"], SPEEDS["fast"], SPEEDS["smooth"]) == (0, 100, 350)
    settings.duration_ms = 350
    assert settings.effective_ms(cap=80) == 80
    settings.reduced_motion = True
    assert settings.effective_ms() == REDUCED_MOTION_MS
    settings.enabled = False
    assert settings.effective_ms() == 0
    settings.enabled, settings.reduced_motion, settings.duration_ms = True, False, 5000
    assert settings.effective_ms() == 1000


def test_reduced_motion_never_moves_pieces():
    track = transition(chess.STARTING_FEN, "g1f3").tracks[0]
    positions = {(round(x, 3), round(y, 3)) for t in (0., .3, .7, 1.)
                 for _piece, x, y, _lift, _opacity in track.at(t, reduced=True)}
    assert positions == {(5.5, 2.5)}


# Animator: tempo reale, nessuna coda ---------------------------------------------------------------------------

def make_animator(duration=200):
    frames = []
    animator = Animator(None, lambda: frames.append(1))
    animator.settings.duration_ms = duration
    return animator, frames


def test_animator_is_time_based_and_non_blocking():
    animator, frames = make_animator(200)
    clock = QElapsedTimer()
    clock.start()
    animator.start(transition(chess.STARTING_FEN, "e2e4"))
    assert animator.running() and clock.elapsed() < 50   # start() ritorna subito
    assert wait_until(lambda: not animator.running())
    assert not animator.running()
    assert clock.elapsed() >= 180
    assert animator.completed == 1 and frames


def test_new_transition_finishes_the_previous_one_without_queueing():
    animator, _ = make_animator(350)
    for uci in ("e2e4", "d2d4", "g1f3", "b1c3"):
        animator.start(transition(chess.STARTING_FEN, uci))
        assert animator.transition is not None and len(animator.transition.tracks) == 1
    assert animator.started == 4 and animator.interrupted == 3
    animator.finish()
    assert not animator.running() and animator.frame().moving == []


def test_disabled_animations_and_speed_change():
    animator, _ = make_animator(0)
    animator.start(transition(chess.STARTING_FEN, "e2e4"))
    assert not animator.running() and animator.started == 0
    animator.duration_ms = 100
    assert animator.settings.enabled
    animator.start(transition(chess.STARTING_FEN, "e2e4"))
    assert animator.running() and animator._animation.duration() == 100
    animator.finish()
    animator.cap_ms = 60
    animator.start(transition(chess.STARTING_FEN, "e2e4"))
    assert animator._animation.duration() == 60
    animator.finish()


def test_capture_animation_can_be_disabled():
    animator, _ = make_animator(200)
    animator.settings.captures = False
    animator.start(transition("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2", "e4d5"))
    assert all(track.square is not None for track in animator.transition.tracks)
    animator.finish()


# Scacchiera: le animazioni rappresentano soltanto lo stato confermato ------------------------------------------

@pytest.fixture
def view():
    board = BoardView(Session(Game(chess.Board()), digital=True))
    board.resize(480, 480)
    board.show()
    QTest.qWaitForWindowExposed(board)
    board.grab()
    yield board
    board.close()


def play(view, uci):
    view.session.game.board.push_uci(uci)
    view.update()
    view.grab()


def test_board_view_animates_a_confirmed_move_and_ends_on_the_authoritative_position(view):
    play(view, "e2e4")
    assert view.animator.running()
    frame = view.frame()
    assert chess.E4 not in frame.pieces and len(frame.moving) == 1
    assert wait_until(lambda: not view.animator.running())
    frame = view.frame()
    assert frame.moving == [] and frame.pieces == view.session.game.board.piece_map()


def test_rapid_moves_never_leave_duplicated_or_stale_pieces(view):
    view.animator.settings.duration_ms = 350
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"):
        play(view, uci)
        frame = view.frame()
        shown = list(frame.pieces) + [None] * len(frame.moving)
        assert len(shown) == len(view.session.game.board.piece_map())
    assert view.animator.started == 5 and view.animator.interrupted == 4
    view.animator.finish()
    assert view.frame().pieces == view.session.game.board.piece_map()


def test_new_game_load_and_multi_move_jumps_snap_immediately(view):
    play(view, "e2e4")
    view.session.game = Game(chess.Board("8/8/8/4k3/8/8/4K3/8 w - - 0 1"))   # nuova partita / caricamento
    view.update()
    view.grab()
    assert not view.animator.running()
    assert view.frame().pieces == view.session.game.board.piece_map()


def test_view_switch_hide_and_close_end_the_animation_without_changing_the_game(view):
    play(view, "e2e4")
    fen = view.session.game.board.fen()
    view.set_view_mode(VIEW_3D)
    assert not view.animator.running() and view.view_mode == VIEW_3D
    assert view.session.game.board.fen() == fen
    view.grab()
    play(view, "e7e5")
    assert view.animator.running()
    view.hide()
    assert not view.animator.running()
    view.show()
    play(view, "g1f3")
    view.close()
    assert not view.animator.running()
    assert view.session.game.board.fen() == chess.Board(
        "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2").fen()


def test_hidden_boards_do_not_animate(view):
    view.hide()
    play(view, "e2e4")
    assert not view.animator.running() and view.animator.started == 0
    view.show()          # al ritorno nessuna animazione di una mossa già avvenuta
    view.grab()
    assert not view.animator.running() and view.animator.started == 0
    assert view.frame().pieces == view.session.game.board.piece_map()


def test_disabled_animations_show_the_move_at_once(view):
    settings = GraphicsSettings()
    settings.animation.enabled = False
    view.apply_graphics(settings)
    play(view, "e2e4")
    assert not view.animator.running()
    assert view.frame().pieces == view.session.game.board.piece_map()


def test_analysis_navigation_animates_back_and_forth(view):
    view.analysis_board = chess.Board()
    view.grab()
    forward = chess.Board()
    forward.push_uci("d2d4")
    view.analysis_board = forward
    view.grab()
    assert view.animator.running() and not view.animator.transition.backward
    back = forward.copy()
    back.pop()
    view.analysis_board = back
    view.grab()
    assert view.animator.running() and view.animator.transition.backward


@pytest.mark.parametrize("mode", [VIEW_2D, VIEW_3D])
def test_fair_play_hides_coach_marks_and_arrows_in_both_views(view, mode):
    view.set_view_mode(mode)
    view.show_coach_move((chess.E2, chess.E4), chess.Move.from_uci("e2e4"))
    view.show_arrows([(chess.Move.from_uci("d2d4"), "#2f8f5b", False)])
    assert view.frame().arrows and view.frame().coach_marks
    fair_play.set("prova-grafica", True)
    try:
        frame = view.frame()
        assert frame.arrows == [] and frame.coach_marks == ()
        view.grab()
    finally:
        fair_play.set("prova-grafica", False)
    assert view.frame().arrows


def test_arrow_preference_hides_only_arrows(view):
    settings = GraphicsSettings()
    settings.arrows = False
    view.apply_graphics(settings)
    view.show_arrows([(chess.Move.from_uci("d2d4"), "#2f8f5b", False)])
    assert view.frame().arrows == []


def test_highlight_preferences(view):
    view.selected = chess.G1
    frame = view.frame()
    assert frame.targets == {chess.F3, chess.H3}
    settings = GraphicsSettings()
    settings.highlight_legal = False
    view.apply_graphics(settings)
    assert view.frame().targets == frozenset()
    view.session.game = Game(chess.Board("4k3/8/8/8/8/8/8/4K2R b - - 0 1"))
    view.session.game.board.push_uci("e8d8")
    view.session.game.board.push_uci("h1h8")
    view.selected = None
    assert view.frame().check == chess.D8
    settings.highlight_check = False
    view.apply_graphics(settings)
    assert view.frame().check is None
