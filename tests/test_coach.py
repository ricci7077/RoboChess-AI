from concurrent.futures import ThreadPoolExecutor
from threading import Event

import chess
import chess.engine as uci
import pytest

from robochess.coach import AnalysisLimits, CoachAnalyzer, classify_move, position_key, score_gap, score_text
from robochess.coach_explain import explain_move, italian_line, italian_san
from robochess.engine import EngineError, SearchCancellation, locate_engine


def opening(*moves):
    board = chess.Board()
    for san in moves:
        board.push_san(san)
    return board


@pytest.mark.parametrize(("loss", "label"), [
    (0, "Ottima mossa"), (15, "Ottima mossa"), (16, "Buona mossa"), (45, "Buona mossa"),
    (46, "Imprecisione"), (90, "Imprecisione"), (91, "Errore"), (180, "Errore"), (181, "Grave errore"),
])
def test_centipawn_classification(loss, label):
    assert classify_move(uci.Cp(-20), uci.Cp(-20-loss), is_best=False, depth=10).label == label


def test_mate_and_low_depth_are_separate_from_centipawns():
    mate, loss = uci.Mate(3), uci.Mate(-2)
    assert score_text(uci.Cp(51)) == "+51 cp"
    assert score_text(uci.Cp(-12)) == "-12 cp"
    assert score_text(mate) == "Matto +3"
    assert score_text(uci.MateGiven) == "Matto dato"
    assert score_text(uci.Mate(0)) == "Matto subito"
    assert score_gap(mate, uci.Mate(5)) == "2 mosse di differenza nel matto"
    assert score_gap(mate, uci.Cp(200)) == "esito di matto diverso"
    assert score_gap(uci.Cp(-20), uci.Cp(-80)) == "60 cp"
    assert classify_move(mate, loss, is_best=False, depth=12).label == "Grave errore"
    assert classify_move(mate, uci.Cp(200), is_best=False, depth=12).label == "Errore"
    assert classify_move(mate, uci.Mate(5), is_best=False, depth=12).label == "Buona mossa"
    assert classify_move(mate, mate, is_best=True, depth=12).label == "Migliore mossa"
    assert classify_move(mate, loss, is_best=False, depth=5).label == "Analisi preliminare"


def test_explanation_uses_real_development_target_and_castling_path():
    board = opening("e4", "e5")
    move = board.parse_san("Nf3")
    assert italian_san(board, move) == "Cf3"
    assert italian_line(board, (move, chess.Move.from_uci("b8c6"))) == "2.Cf3 Cc6"
    details = explain_move(board, move).details
    assert any("Sviluppa il cavallo" in line for line in details)
    assert "Attacca il pezzo in e5 (pedone, privo di difensori geometrici)." in details
    assert any("g1 sulla via dell’arrocco corto" in line for line in details)
    assert not any("Arrocca" in line or "Dà scacco" in line for line in details)
    assert board.fen() == opening("e4", "e5").fen()


@pytest.mark.parametrize(("fen", "uci_move", "san", "evidence"), [
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", "a8=D+", "Promuove a donna."),
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", "exd6", "Cattura un pedone en passant."),
    ("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "e1g1", "O-O", "Arrocca, spostando il re e la torre."),
    ("4k3/4n3/8/8/8/R7/8/4K3 w - - 0 1", "a3e3", "Te3", "Inchioda al re il pezzo in e7."),
    ("8/8/8/4k2q/1R6/8/8/4K3 w - - 0 1", "b4b5", "Tb5+", "Infilata geometrica sul re e sul pezzo in h5."),
    ("1k3q2/8/8/4N3/8/8/8/4K3 w - - 0 1", "e5d7", "Cd7+", "Crea un attacco doppio o multiplo"),
    ("4k3/8/8/8/8/P7/8/4K3 w - - 0 1", "a3a4", "a4", "Porta un pedone passato in a4."),
])
def test_explanation_of_chess_features(fen, uci_move, san, evidence):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci_move)
    assert italian_san(board, move) == san
    assert any(evidence in line for line in explain_move(board, move).details)


class ScriptedEngine:
    id = {"name": "Stockfish 19"}
    options = {"UCI_ShowWDL": object()}

    def __init__(self, respond):
        self.respond = respond
        self.calls = []
        self.openings = 0
        self.closed = Event()

    def open(self, executable, timeout):
        self.openings += 1
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.closed.set()

    def analyse(self, board, limit, *, multipv, options):
        self.calls.append((board.fen(), limit, multipv, options))
        return self.respond(board)


def _info(board, moves, score, *, depth=13):
    return {"pv": [chess.Move.from_uci(move) for move in moves.split()], "depth": depth,
            "score": uci.PovScore(uci.Cp(score), board.turn),
            "wdl": uci.PovWdl(uci.Wdl(57, 893, 50), board.turn)}


def test_multipv_validation_cache_and_mover_perspective(monkeypatch):
    def respond(board):
        if board.turn:
            return [_info(board, "e2e4 e7e5", 60), _info(board, "d2d4 d7d5", 42),
                    _info(board, "g1f3 h1h8", 55), _info(board, "e2e4", 59)]
        return [_info(board, "g8f6", 30)]

    engine = ScriptedEngine(respond)
    monkeypatch.setattr(uci.SimpleEngine, "popen_uci", engine.open)
    analyzer, limits, cancel = CoachAnalyzer(), AnalysisLimits(.2, 14), SearchCancellation()
    board = chess.Board()
    result = analyzer.run(board, "stockfish", limits, cancel)
    assert [candidate.pv[0].uci() for candidate in result.candidates] == ["e2e4", "d2d4"]
    assert result.candidates[0].wdl == uci.Wdl(57, 893, 50)
    assert engine.calls[0][1:] == (uci.Limit(time=.2, depth=14), 3, {"UCI_ShowWDL": True})
    assert analyzer.run(board.copy(), "stockfish", limits, cancel) is result
    board.push_san("d4")
    review = analyzer.run(board, "stockfish", limits, cancel, review=True)
    assert review.before is result and review.after == uci.Cp(-30)
    assert review.grade.label == "Imprecisione"
    assert engine.openings == 2 and [call[2] for call in engine.calls] == [3, 1]
    analyzer.run(board, "stockfish", AnalysisLimits(.3, 14), cancel, review=True)
    assert engine.openings == 3 and [call[2] for call in engine.calls] == [3, 1, 3, 1]
    repeat = opening("Nf3", "Nf6", "Ng1", "Ng8")
    assert repeat.fen() == chess.Board(repeat.fen()).fen()
    assert position_key(repeat) != position_key(chess.Board(repeat.fen()))


def test_terminal_positions_require_no_engine():
    analyzer = CoachAnalyzer()
    board = opening("f3", "e5", "g4", "Qh4#")
    result = analyzer.run(board, "", AnalysisLimits(), SearchCancellation())
    assert result.terminal == uci.Mate(0) and not result.candidates
    board.pop()
    assert explain_move(board, board.parse_san("Qh4#")).details == ("Dà scacco matto.",)
    board = chess.Board("8/8/8/8/8/4k3/8/4K3 w - - 0 1")
    assert analyzer.run(board, "", AnalysisLimits(), SearchCancellation()).terminal == uci.Cp(0)


def test_engine_timeout_is_reported(monkeypatch):
    def stall(_):
        raise TimeoutError("UCI unresponsive")

    engine = ScriptedEngine(stall)
    monkeypatch.setattr(uci.SimpleEngine, "popen_uci", engine.open)
    with pytest.raises(EngineError, match="limite di tempo"):
        CoachAnalyzer().run(chess.Board(), "stockfish", AnalysisLimits(), SearchCancellation())
    assert engine.closed.is_set()


def test_engine_can_be_cancelled_before_start_and_during_search(monkeypatch):
    entered = Event()

    def stall(_):
        entered.set()
        assert engine.closed.wait(2)
        raise uci.EngineTerminatedError("search stopped")

    engine = ScriptedEngine(stall)
    monkeypatch.setattr(uci.SimpleEngine, "popen_uci", engine.open)
    analyzer, cancel = CoachAnalyzer(), SearchCancellation()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(analyzer.run, chess.Board(), "stockfish", AnalysisLimits(), cancel)
        try:
            assert entered.wait(2)
        finally:
            cancel.cancel()
        with pytest.raises(EngineError, match="annullata"):
            future.result(timeout=3)
    with pytest.raises(EngineError, match="annullata"):
        analyzer.run(chess.Board(), "stockfish", AnalysisLimits(), cancel)
    assert engine.openings == 1


def test_actual_stockfish_coach_multipv_mate_and_review():
    executable = locate_engine()
    if not executable:
        pytest.skip("Impostare ROBOCHESS_STOCKFISH per la prova UCI reale.")
    analyzer, limits = CoachAnalyzer(), AnalysisLimits(.3, 12)
    board = opening("f3", "e5", "g4")
    result = analyzer.run(board, executable, limits, SearchCancellation())
    assert result.turn == chess.BLACK and len(result.candidates) == 3
    assert result.candidates[0].score == uci.Mate(1)
    assert result.candidates[0].pv[0] == chess.Move.from_uci("d8h4")
    assert all(candidate.wdl is not None and candidate.wdl.total() == 1000 for candidate in result.candidates)
    for candidate in result.candidates:
        assert italian_line(board, candidate.pv).startswith("2…")
    board.push(result.candidates[0].pv[0])
    review = analyzer.run(board, executable, limits, SearchCancellation(), review=True)
    assert review.after == uci.MateGiven and review.before is result
