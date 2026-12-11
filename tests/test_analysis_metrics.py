"""Valutazioni, prospettive, classificazioni, precisione e momenti decisivi con dati UCI simulati."""
import math

import chess
import chess.engine as uci
import pytest

from robochess.analysis_engine import parse_lines, stop_reason
from robochess.analysis_explain import back_rank_mate, explain, hanging_after, move_themes, summary_lines
from robochess.analysis_metrics import (
    ACCURACY_DECAY, BEST, BLUNDER, EXCELLENT, FORCED, MISSING, MISTAKE, PRELIMINARY, assess_game, assess_move,
    decisive_moments, move_accuracy, phase_of,
)
from robochess.analysis_model import (
    PROFILES, AnalysisInputError, AnalysisProfile, EngineIdentity, GameInput, Line, PositionEval, expected_score,
    game_hash, params_key, position_key, terminal_kind,
)


def ev(board: chess.Board, *lines, depth=18, terminal=None) -> PositionEval:
    """Valutazione sintetica: `lines` sono (uci della prima mossa, cp o 'M3', [altre mosse])."""
    parsed = []
    for item in lines:
        first, value = item[0], item[1]
        rest = item[2] if len(item) > 2 else ()
        mate = int(value[1:]) if isinstance(value, str) else None
        parsed.append(Line((first, *rest), None if mate is not None else value, mate, depth))
    return PositionEval(position_key(board), board.fen(), tuple(parsed), terminal, depth if parsed else 0)


def boards_of(moves: str, fen: str | None = None):
    return GameInput(1, fen, tuple(moves.split())).boards()


def test_profiles_and_cache_keys_are_canonical():
    assert (PROFILES["quick"].depth, PROFILES["quick"].seconds) == (12, .25)
    assert (PROFILES["standard"].depth, PROFILES["standard"].seconds) == (16, 1.0)
    assert (PROFILES["deep"].depth, PROFILES["deep"].seconds) == (20, 3.0)
    identity = EngineIdentity("Stockfish 19", "ab" * 32)
    assert params_key(identity, PROFILES["quick"]) != params_key(identity, PROFILES["standard"])
    assert params_key(identity, PROFILES["quick"]) == params_key(identity, AnalysisProfile(
        "quick", 12, .25, multipv=2, threads=1, hash_mb=64))
    assert params_key(identity, PROFILES["quick"]) != params_key(EngineIdentity("Stockfish 19", "cd" * 32),
                                                                 PROFILES["quick"])
    for wrong in (dict(depth=0), dict(seconds=0.), dict(multipv=9), dict(hash_mb=1), dict(nodes=5)):
        with pytest.raises(AnalysisInputError):
            AnalysisProfile("custom", **{**PROFILES["standard"].parameters(), **wrong})
    assert AnalysisProfile.from_parameters("custom", PROFILES["deep"].parameters()).depth == 20


def test_position_key_includes_repetition_history_but_not_move_number():
    start = chess.Board()
    shuffled = chess.Board()
    for san in ("Nf3", "Nf6", "Ng1", "Ng8"):
        shuffled.push_san(san)
    assert shuffled.board_fen() == start.board_fen()
    assert position_key(shuffled) != position_key(start)
    after_pawn = chess.Board()
    after_pawn.push_san("e4")
    other = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 7")
    assert position_key(after_pawn) == position_key(other)
    assert game_hash(None, ("e2e4",)) == game_hash(chess.STARTING_FEN, ("e2e4",))


def test_game_input_rejects_illegal_or_unreadable_moves():
    with pytest.raises(AnalysisInputError, match="Semimossa 2 illegale"):
        GameInput(1, None, ("e2e4", "e2e4")).boards()
    with pytest.raises(AnalysisInputError, match="non leggibile"):
        GameInput(1, None, ("zz",)).boards()
    with pytest.raises(AnalysisInputError):
        GameInput(1, "8/8/8/8/8/8/8/8 w - - 0 1", ()).boards()
    boards = boards_of("e7e5", "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
    assert boards[1].fullmove_number == 2 and boards[0].turn == chess.BLACK


def test_terminal_positions_and_white_perspective():
    mate = boards_of("f2f3 e7e5 g2g4 d8h4")[-1]
    assert terminal_kind(mate) == "checkmate"
    position = PositionEval(position_key(mate), mate.fen(), terminal="checkmate", stop_reason="terminal")
    assert position.score() == uci.Mate(0)
    assert position.white_score() == uci.Mate(0)   # muove il Bianco, che ha subito matto
    assert expected_score(position.white_score()) == 0.0
    black_to_move = boards_of("e2e4")[-1]
    assert ev(black_to_move, ("e7e5", -30)).white_score() == uci.Cp(30)
    assert terminal_kind(chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")) == "stalemate"


def test_expected_score_keeps_mates_out_of_centipawns():
    assert expected_score(uci.Cp(0)) == pytest.approx(.5)
    assert expected_score(uci.Cp(400)) == pytest.approx(10 / 11)
    assert expected_score(uci.Mate(3)) == 1.0 and expected_score(uci.Mate(-2)) == 0.0
    assert expected_score(None) is None


def test_move_classification_uses_mover_perspective_for_both_colors():
    boards = boards_of("e2e4 e7e5")
    # Bianco: prima +30 (migliore d2d4), dopo e4 il Nero vede −20 → per il Bianco +20: perdita 10 → Ottima.
    white = assess_move(boards[0], boards[1].peek(), 1, ev(boards[0], ("d2d4", 30)), ev(boards[1], ("e7e5", -20)))
    assert (white.label, white.cp_loss, white.color) == (EXCELLENT, 10, chess.WHITE)
    # Nero: prima −20 dal suo punto di vista, migliore c7c5; dopo e5 il Bianco vede +140 → Nero −140: perdita 120.
    black = assess_move(boards[1], boards[2].peek(), 2, ev(boards[1], ("c7c5", -20)), ev(boards[2], ("g1f3", 140)))
    assert (black.label, black.cp_loss, black.color) == (MISTAKE, 120, chess.BLACK)
    assert black.played_score == uci.Cp(-140)
    best = assess_move(boards[1], boards[2].peek(), 2, ev(boards[1], ("e7e5", 10)), ev(boards[2], ("g1f3", 40)))
    assert (best.label, best.cp_loss, best.expected_loss, best.accuracy) == (BEST, 0, 0., 100.)


@pytest.mark.parametrize(("loss", "label"), [(15, "Ottima mossa"), (16, "Buona mossa"), (46, "Imprecisione"),
                                             (91, "Errore"), (181, "Grave errore")])
def test_thresholds_match_the_coach(loss, label):
    boards = boards_of("e2e4")
    move = assess_move(boards[0], boards[1].peek(), 1, ev(boards[0], ("d2d4", 0)), ev(boards[1], ("e7e5", loss)))
    assert move.label == label and move.cp_loss == loss


def test_mate_situations_are_separate_from_centipawns():
    boards = boards_of("e2e4")
    before, move = boards[0], boards[1].peek()
    found = assess_move(before, move, 1, ev(before, ("e2e4", "M3")), ev(boards[1], ("e7e5", "M-2")))
    assert (found.label, found.situation, found.cp_loss) == (BEST, "mate_found", None)
    missed = assess_move(before, move, 1, ev(before, ("d2d4", "M3")), ev(boards[1], ("e7e5", -200)))
    assert (missed.label, missed.situation, missed.cp_loss) == ("Errore", "mate_missed", None)
    allowed = assess_move(before, move, 1, ev(before, ("d2d4", 20)), ev(boards[1], ("e7e5", "M2")))
    assert (allowed.label, allowed.situation) == (BLUNDER, "mate_allowed")
    assert allowed.expected_loss == pytest.approx(expected_score(uci.Cp(20)))
    unavoidable = assess_move(before, move, 1, ev(before, ("d2d4", "M-4")), ev(boards[1], ("e7e5", "M3")))
    assert (unavoidable.situation, unavoidable.expected_loss, unavoidable.accuracy) == ("mate_unavoidable", 0., 100.)
    lost = assess_move(before, move, 1, ev(before, ("d2d4", -700)), ev(boards[1], ("e7e5", 760)))
    assert lost.situation == "compromised" and lost.label == "Imprecisione"


def test_delivered_mate_and_forced_moves():
    boards = boards_of("f2f3 e7e5 g2g4 d8h4")
    mate = assess_move(boards[3], boards[4].peek(), 4, ev(boards[3], ("d8h4", "M1")),
                       PositionEval(position_key(boards[4]), boards[4].fen(), terminal="checkmate",
                                    stop_reason="terminal"))
    assert (mate.label, mate.situation, mate.depth) == (BEST, "mate_found", 18)
    check = chess.Board("k7/8/8/8/8/8/1q6/K7 w - - 0 1")
    only = list(check.legal_moves)
    assert len(only) == 1
    after = check.copy()
    after.push(only[0])
    forced = assess_move(check, only[0], 1, ev(check, (only[0].uci(), "M-3")), ev(after, ("b2b1", "M2")))
    assert (forced.label, forced.accuracy, forced.excluded) == (FORCED, None, "mossa forzata")


def test_preliminary_and_missing_evaluations_are_excluded():
    boards = boards_of("e2e4")
    shallow = assess_move(boards[0], boards[1].peek(), 1, ev(boards[0], ("d2d4", 0), depth=6),
                          ev(boards[1], ("e7e5", 0), depth=6))
    assert shallow.label == PRELIMINARY and shallow.accuracy is None
    missing = assess_move(boards[0], boards[1].peek(), 1, None, ev(boards[1], ("e7e5", 0)))
    assert missing.label == MISSING and missing.accuracy is None and missing.cp_loss is None


def test_accuracy_formula_and_coverage():
    assert move_accuracy(0) == 100
    assert move_accuracy(.1) == pytest.approx(100 * math.exp(-ACCURACY_DECAY * .1))
    assert move_accuracy(.2) < move_accuracy(.1) < 100
    game = GameInput(1, None, tuple("e2e4 e7e5 g1f3 b8c6".split()))
    boards = game.boards()
    positions = [ev(boards[0], ("e2e4", 30)), ev(boards[1], ("e7e5", -30)), ev(boards[2], ("d2d4", 40)),
                 ev(boards[3], ("g8f6", 20)), ev(boards[4], ("f1b5", 300))]
    report = assess_game(game, positions, boards)
    white, black = report.sides[chess.WHITE], report.sides[chess.BLACK]
    assert [move.label for move in report.moves] == [BEST, BEST, "Imprecisione", "Grave errore"]
    assert [move.cp_loss for move in report.moves] == [0, 0, 60, 320]
    assert report.complete and white.coverage == 1
    assert white.accuracy == pytest.approx((100 + report.moves[2].accuracy) / 2)
    assert black.accuracy == pytest.approx((100 + report.moves[3].accuracy) / 2)
    assert white.acpl == pytest.approx(30.) and black.acpl == pytest.approx(160.) and black.acpl_moves == 2
    partial = assess_game(game, positions[:3] + [None, None], boards)
    assert not partial.complete
    assert partial.sides[chess.BLACK].accuracy is None and "Copertura" in partial.sides[chess.BLACK].note
    assert partial.sides[chess.WHITE].accuracy is None and partial.sides[chess.WHITE].analysed == 1
    curve = report.curve()
    assert curve[1][1] == uci.Cp(30) and curve[3][1] == uci.Cp(-20) and curve[4][1] == uci.Cp(300)


def test_decisive_moments_are_grouped_and_navigable():
    game = GameInput(1, None, tuple(("e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 b1c3 f8c5").split()))
    boards = game.boards()
    scores = [20, -20, 30, -30, 30, -30, 300, -320, 330]
    first = ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "b1c3", "f8c5", "d2d3"]
    positions = [ev(board, (move, score)) for board, move, score in zip(boards, first, scores)]
    report = assess_game(game, positions, boards)
    assert report.moves[5].label == BLUNDER   # 3…Cf6?? perde circa tre pedoni
    assert [moment.ply for moment in report.moments] == [6]
    assert report.moments[0].kind == "blunder" and report.moments[0].color == chess.BLACK
    assert report.errors() == [6]
    assert decisive_moments(report.moves[:2], positions) == ()


def test_only_move_found_is_a_decisive_moment():
    boards = boards_of("e2e4")
    before = ev(boards[0], ("e2e4", 50), ("d2d4", -200))
    move = assess_move(boards[0], boards[1].peek(), 1, before, ev(boards[1], ("e7e5", -50)))
    moments = decisive_moments([move], [before, ev(boards[1], ("e7e5", -50))])
    assert [moment.kind for moment in moments] == ["only_move"]


def test_phase_criterion():
    assert phase_of(chess.Board()) == "opening"
    late = chess.Board("r1bq1rk1/pp2bppp/2n2n2/3p4/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 4 11")
    assert phase_of(late) == "middlegame"
    assert phase_of(chess.Board("4k3/8/8/8/8/8/4P3/R3K3 w - - 0 40")) == "endgame"


def test_uci_lines_are_legal_ranked_and_stop_reason_is_reported():
    board = chess.Board()
    good = {"score": uci.PovScore(uci.Cp(40), chess.WHITE), "depth": 16,
            "pv": [chess.Move.from_uci("e2e4"), chess.Move.from_uci("e7e5")],
            "wdl": uci.PovWdl(uci.Wdl(300, 600, 100), chess.WHITE)}
    second = {"score": uci.PovScore(uci.Cp(20), chess.WHITE), "depth": 16, "pv": [chess.Move.from_uci("d2d4")]}
    illegal = {"score": uci.PovScore(uci.Cp(90), chess.WHITE), "depth": 16, "pv": [chess.Move.from_uci("e2e5")]}
    lines = parse_lines(board, [second, illegal, good], 3)
    assert [line.moves[0] for line in lines] == ["e2e4", "d2d4"]
    assert lines[0].wdl == (300, 600, 100) and lines[1].wdl is None
    black = chess.Board()
    black.push_san("e4")
    info = {"score": uci.PovScore(uci.Cp(25), chess.WHITE), "depth": 12, "pv": [chess.Move.from_uci("e7e5")]}
    assert parse_lines(black, [info], 1)[0].cp == -25
    profile = PROFILES["standard"]
    assert stop_reason(profile, 16, 50_000, .3, False) == "depth"
    assert stop_reason(profile, 13, 50_000, .98, False) == "time"
    assert stop_reason(profile, 9, 50_000, .2, True) == "mate"
    nodes = AnalysisProfile("custom", 30, 5., nodes=100_000)
    assert stop_reason(nodes, 14, 100_200, 1.2, False) == "nodes"


def test_explanations_report_verified_facts_and_limits():
    game = GameInput(1, None, tuple("e2e4 e7e5 g1f3 d8h4 f3h4".split()))
    boards = game.boards()
    positions = [ev(boards[0], ("e2e4", 30)), ev(boards[1], ("e7e5", -30)), ev(boards[2], ("g1f3", 30)),
                 ev(boards[3], ("b8c6", -30), ("d7d6", -40)), ev(boards[4], ("f3h4", 900, ("g7g5",))),
                 ev(boards[5], ("g7g5", -880))]
    report = assess_game(game, positions, boards)
    assert report.moves[3].label == BLUNDER
    text = explain(report, 4, boards).text()
    assert "Era preferibile Cc6" in text
    assert "Risposta più forte dell’avversario: 3.Cxh4" in text
    assert "Pezzo indifeso" in text
    assert hanging_after(boards[3], boards[4].peek())
    good = explain(report, 1, boards)
    assert "in linea con la scelta del motore" in good.text()
    lines = summary_lines(report, {"opening": "C40 · Partita di Re"}, boards)
    assert any("Precisione RoboChess" in line for line in lines)
    assert any("Principali errori" in line for line in lines)


def test_tactical_themes_need_evidence():
    fork = chess.Board("1k3q2/8/8/4N3/8/8/8/4K3 w - - 0 1")
    assert "fork" in move_themes(fork, chess.Move.from_uci("e5d7"))
    quiet = chess.Board()
    assert move_themes(quiet, chess.Move.from_uci("g1f3")) == []
    discovered = chess.Board("4k3/8/8/8/4B3/8/4R3/4K3 w - - 0 1")
    discovered.remove_piece_at(chess.E4)
    discovered.set_piece_at(chess.E4, chess.Piece(chess.KNIGHT, chess.WHITE))
    assert "discovered_check" in move_themes(discovered, chess.Move.from_uci("e4c5"))
    back = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    assert back_rank_mate(back, (chess.Move.from_uci("a1a8"),))


def test_direct_threat_is_reported_only_when_the_reply_gives_check():
    game = GameInput(1, None, tuple("e2e4 f7f6 d2d4 g7g5".split()))
    boards = game.boards()
    positions = [ev(boards[0], ("e2e4", 30)), ev(boards[1], ("e7e5", -60)), ev(boards[2], ("d2d4", 90)),
                 ev(boards[3], ("e7e6", -120)), ev(boards[4], ("d1h5", "M1"))]
    report = assess_game(game, positions, boards)
    explanation = explain(report, 4, boards)
    assert ("direct_threat", "reply") in explanation.themes
    assert "Minaccia diretta" in explanation.text()
    quiet = explain(report, 2, boards)
    assert all(name != "direct_threat" for name, _ in quiet.themes)
