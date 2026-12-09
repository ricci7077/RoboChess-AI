import os
from time import monotonic, sleep

import chess
import chess.engine as uci
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from robochess.coach import Analysis, Candidate, Grade, MoveReview
from robochess.coach_explain import explain_move
from robochess.coach_insight import (
    assessment, line_outcome, pawns_text, position_character, review_advice, threats,
)


def _moves(*names):
    return tuple(chess.Move.from_uci(name) for name in names)


@pytest.mark.parametrize(("centipawns", "expected"), [
    (10, "meno di mezzo pedone"), (31, "mezzo pedone"), (-100, "un pedone"), (160, "un pedone e mezzo"),
    (300, "3 pedoni"), (-420, "4 pedoni"), (460, "4 pedoni e mezzo"),
])
def test_pawns_are_rounded_to_half_pawns(centipawns, expected):
    assert pawns_text(centipawns) == expected


@pytest.mark.parametrize(("score", "turn", "expected"), [
    (uci.Cp(20), chess.WHITE, "Posizione equilibrata"),
    (uci.Cp(-60), chess.WHITE, "Leggero vantaggio del Nero, circa mezzo pedone"),
    (uci.Cp(150), chess.BLACK, "Vantaggio chiaro del Nero, circa un pedone e mezzo"),
    (uci.Cp(-350), chess.BLACK, "Vantaggio netto del Bianco, circa 3 pedoni e mezzo"),
    (uci.Cp(900), chess.WHITE, "Vantaggio decisivo del Bianco, circa 9 pedoni"),
    (uci.Mate(2), chess.BLACK, "Il Nero ha un matto forzato in 2 mosse"),
    (uci.Mate(-1), chess.WHITE, "Il Nero ha un matto forzato in 1 mossa"),
])
def test_assessment_uses_words_from_the_given_perspective(score, turn, expected):
    assert assessment(score, turn) == expected


def test_threats_report_mate_hanging_pieces_and_check_but_not_fair_exchanges():
    scholar = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 0 3")
    assert threats(scholar) == ("Attenzione: l’avversario minaccia scacco matto con la donna in f7.",)
    hanging = chess.Board("4k3/8/8/3q4/8/8/3R4/4K3 b - - 0 1")
    assert threats(hanging) == ("Attenzione: la donna in d5 è attaccata e non difesa.",)
    cheaper = chess.Board("4k3/8/2p5/3r4/8/4N3/8/4K3 b - - 0 1")
    assert threats(cheaper) == ("Attenzione: la torre in d5 è attaccata da un pezzo di valore minore.",)
    defended_pawn = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/4P3/3B4/PPPP1PPP/RNBQK1NR w KQkq - 0 3")
    assert threats(defended_pawn) == ()
    assert threats(chess.Board()) == ()
    check = chess.Board("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1")
    assert "sotto scacco" in threats(check)[0]
    assert scholar.fen() == "rnbqkbnr/pppp1ppp/8/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 0 3"


def test_line_outcome_reports_material_and_mate_conservatively():
    board = chess.Board("4k3/8/8/3q4/8/8/3R4/4K3 w - - 0 1")
    assert line_outcome(board, _moves("d2d5", "e8e7", "e1e2")) == "Nella variante il Bianco guadagna la donna."
    # L’ultima cattura potrebbe essere ripresa oltre l’orizzonte: non viene contata.
    knight = chess.Board("4k3/8/8/3p4/8/2N5/8/4K3 w - - 0 1")
    assert line_outcome(knight, _moves("e1e2", "e8e7", "c3d5")) == ""
    assert line_outcome(knight, _moves("c3d5",)) == ""
    mate = chess.Board("7k/6pp/8/8/8/8/8/R5K1 w - - 0 1")
    assert line_outcome(mate, _moves("a1a8",)) == "La variante porta allo scacco matto a favore del Bianco."
    sacrifice = chess.Board("4k3/5p2/8/8/8/8/8/4KQ2 w - - 0 1")
    assert line_outcome(sacrifice, _moves("f1f7", "e8f7", "e1e2", "f7e6")) == (
        "Nella variante il Bianco cede materiale per circa 8 pedoni, ma secondo il motore ottiene un compenso.")
    assert line_outcome(chess.Board(), _moves("e2e4", "e7e5", "e1e8")) == ""
    assert line_outcome(chess.Board(), _moves("e2e4", "e7e5")) == ""


def test_position_character_detects_critical_and_open_positions():
    def ranked(*scores):
        moves = ("e2e4", "d2d4", "g1f3")
        return tuple(Candidate(_moves(move), score, 14) for move, score in zip(moves, scores))

    assert "una sola mossa" in position_character(ranked(uci.Cp(120), uci.Cp(-60)))
    assert "diverse mosse" in position_character(ranked(uci.Cp(30), uci.Cp(20), uci.Cp(5)))
    assert "matto forzato" in position_character(ranked(uci.Mate(3), uci.Cp(400)))
    assert position_character(ranked(uci.Cp(-500), uci.Cp(-700))) == ""
    assert "limita i danni" in position_character(ranked(uci.Cp(-480), uci.Cp(-1500)))
    assert position_character(ranked(uci.Mate(2), uci.Mate(4))) == ""
    assert position_character(ranked(uci.Cp(40))) == ""


def _review(label, reply=()):
    board = chess.Board()
    for san in ("e4", "e5"):
        board.push_san(san)
    best, played = board.parse_san("Nf3"), board.parse_san("Qh5")
    before = Analysis(board.turn, (Candidate((best,), uci.Cp(40), 14),))
    return board, MoveReview(played, before, uci.Cp(-130), 14, Grade(label, ""), explain_move(board, played), reply)


def test_review_advice_explains_mistakes_and_praises_good_moves():
    board, review = _review("Errore", _moves("g8f6", "h5e5"))
    advice = review_advice(board, review)
    assert advice[0] == "Era migliore Cf3, il cavallo da g1 a f3."
    assert advice[1] == "Perché: sviluppa il cavallo dalla casa iniziale."
    assert advice[2] == "Ora l’avversario può rispondere con Cf6, il cavallo da g8 a f6."
    assert review_advice(board, review, notation=False)[0] == "Era migliore il cavallo da g1 a f3."
    assert review_advice(*_review("Ottima mossa")) == ("Bene: è in linea con la scelta del motore.",)
    assert review_advice(*_review("Buona mossa")) == ()
    assert review_advice(*_review("Analisi preliminare")) == ()
    board, review = _review("Imprecisione", _moves("e1e2"))
    assert len(review_advice(board, review)) == 2


def test_review_keeps_the_opponent_reply_from_the_second_analysis():
    from robochess.coach import CoachAnalyzer

    board = chess.Board()
    board.push_san("e4")
    before = Analysis(chess.WHITE, (Candidate(_moves("e2e4"), uci.Cp(30), 14),))
    after = Analysis(chess.BLACK, (Candidate(_moves("e7e5", "g1f3"), uci.Cp(-30), 14),))
    review = CoachAnalyzer._review(chess.Board(), board.peek(), before, after)
    assert review.reply == _moves("e7e5", "g1f3") and review.grade.label == "Migliore mossa"


@pytest.fixture
def coach_window():
    from PySide6.QtWidgets import QApplication
    from robochess.gui import MainWindow
    from robochess.session import Session

    app = QApplication.instance() or QApplication([])
    window = MainWindow(Session(digital=True), verify_engine=False)
    window.show()
    window.open_coach()
    app.processEvents()
    yield app, window
    window.close()
    app.processEvents()


def _wait(app, condition):
    deadline = monotonic() + 5
    while not condition() and monotonic() < deadline:
        app.processEvents()
        sleep(.01)
    assert condition()


def test_panel_shows_threats_judgement_and_training_advice(coach_window, monkeypatch):
    from robochess.coach_qt import FREE

    app, window = coach_window
    coach = window.coach
    coach.active.setChecked(True)
    coach.mode.setCurrentIndex(FREE)
    coach.fen.setText("4k3/8/8/3q4/8/8/3R4/4K3 b - - 0 1")
    save = _moves("d5a5", "d2d8")
    lost = _moves("d5d4", "d2d4")

    def run(board, executable, limits, cancellation, *, review):
        return Analysis(board.turn, (Candidate(save, uci.Cp(-480), 14), Candidate(lost, uci.Cp(-1500), 14)))

    monkeypatch.setattr(coach.analyzer, "run", run)
    coach.level.setCurrentIndex(0)
    coach.hint.click()
    _wait(app, lambda: coach.job is None)
    clue = coach.output.toPlainText()
    assert "la donna in d5 è attaccata e non difesa" in clue and "una sola mossa" in clue and "a5" not in clue
    coach.level.setCurrentIndex(2)
    coach.hint.click()
    _wait(app, lambda: coach.job is None)
    full = coach.output.toPlainText()
    assert "Vantaggio netto del Bianco, circa 5 pedoni" in full and "Perché questa mossa" in full
    coach.analyse.click()
    _wait(app, lambda: coach.job is None)
    assert coach.output.toPlainText().startswith("Vantaggio netto del Bianco, circa 5 pedoni.\n")
    assert not window.session.game.board.move_stack
