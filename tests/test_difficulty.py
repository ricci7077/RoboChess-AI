"""Difficoltà dell'avversario: livelli, opzioni UCI, livelli sperimentali e motore reale."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import chess
import pytest

from robochess import difficulty as D
from robochess.difficulty import DifficultyError, EngineCaps, Strength, resolve
from robochess.engine import EngineError, best_move, engine_capabilities, locate_engine, strength_options

DOUBLE = Path(__file__).with_name("uci_double.py")


def double(tmp_path: Path, *flags: str) -> tuple[str, Path]:
    """Eseguibile del doppio UCI (file .cmd su Windows) e registro delle opzioni ricevute."""
    log = tmp_path / f"uci-{len(list(tmp_path.glob('uci-*.log')))}.log"
    log.touch()
    extra = " ".join(flags)
    if sys.platform == "win32":
        script = tmp_path / f"{log.stem}.cmd"
        script.write_text(f'@"{sys.executable}" "{DOUBLE}" "{log}" {extra}\r\n', encoding="utf-8")
    else:
        script = tmp_path / f"{log.stem}.sh"
        script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{DOUBLE}" "{log}" {extra}\n', encoding="utf-8")
        script.chmod(0o755)
    return str(script), log


def sent(log: Path) -> list[str]:
    return log.read_text(encoding="utf-8").splitlines()


# Livelli e validazione -----------------------------------------------------------------------------------------

def test_levels_show_name_and_elo_and_are_progressive():
    named = [level for level in D.LEVELS if level.elo is not None]
    assert [level.elo for level in named] == sorted(level.elo for level in named)
    assert {level.elo for level in named if level.kind == D.EXPERIMENTAL} == {800, 1000, 1200}
    assert resolve("intermediate").label == "Intermedio — 1600 Elo"
    assert "sperimentale" in resolve("first_steps").label and "circa 800" in resolve("first_steps").label
    assert resolve("maximum").label == "Stockfish al massimo — Forza non limitata"
    assert resolve("maximum").elo is None


def test_custom_elo_is_validated_and_never_replaced():
    caps = EngineCaps()
    assert resolve("custom", 1500, caps) == Strength("custom", "Personalizzato", 1500, D.NATIVE)
    assert resolve("custom", 900, caps).kind == D.EXPERIMENTAL
    assert resolve("custom", 3190, caps).elo == 3190
    for wrong in (799, 3191, None, "1500", 1500.0):
        with pytest.raises(DifficultyError):
            resolve("custom", wrong, caps)
    with pytest.raises(DifficultyError):
        resolve("unknown")


def test_levels_follow_the_range_declared_by_the_engine():
    narrow = EngineCaps(elo_range=(1500, 2850), verified=True)
    assert D.available(D.LEVEL_BY_KEY["casual"], narrow)[0] is False
    with pytest.raises(DifficultyError, match="1500–2850"):
        resolve("casual", caps=narrow)
    assert resolve("custom", 1450, narrow).kind == D.EXPERIMENTAL
    with pytest.raises(DifficultyError):
        resolve("custom", 2900, narrow)
    without_elo = EngineCaps(elo_range=None, verified=True)
    with pytest.raises(DifficultyError, match="UCI_Elo"):
        resolve("expert", caps=without_elo)
    assert resolve("maximum", caps=without_elo).kind == D.UNLIMITED
    without_multipv = EngineCaps(multipv=False, verified=True)
    with pytest.raises(DifficultyError, match="MultiPV"):
        resolve("beginner", caps=without_multipv)


def test_strength_round_trips_through_saved_settings_and_legacy_skill_has_no_elo():
    for key in ("first_steps", "expert", "maximum"):
        strength = resolve(key)
        assert Strength.from_settings(strength.to_settings()) == strength
    assert Strength.from_settings(None) is None
    legacy = Strength.legacy(7)
    assert legacy.kind == D.SKILL and legacy.elo is None and "7/20" in legacy.label
    assert Strength.legacy(20).kind == D.UNLIMITED
    for wrong in ({"level": "x"}, "testo", {"level": "a", "name": "b", "kind": "native", "elo": 100}):
        with pytest.raises(DifficultyError):
            Strength.from_settings(wrong)


def test_experimental_plan_is_progressive_between_anchors():
    plans = [D.experimental_plan(elo) for elo in (800, 900, 1000, 1100, 1200, 1319)]
    assert [plan.loss_cap_cp for plan in plans] == sorted((plan.loss_cap_cp for plan in plans), reverse=True)
    assert [plan.best_probability for plan in plans] == sorted(plan.best_probability for plan in plans)
    assert [plan.depth for plan in plans] == sorted(plan.depth for plan in plans)
    with pytest.raises(DifficultyError):
        D.experimental_plan(700)


def _infos(board, scored):
    score = chess.engine.PovScore
    return [{"pv": [board.parse_uci(uci)], "score": score(chess.engine.Cp(cp), board.turn)} for uci, cp in scored]


def test_experimental_choice_is_legal_reproducible_and_weaker_at_lower_levels():
    board = chess.Board("4k3/8/8/3q4/8/8/3Q4/4K3 w - - 0 1")
    infos = _infos(board, [("d2d5", 900), ("d2d3", 780), ("e1f1", 700), ("d2a5", -880), ("d2h6", -900)])
    infos.append({"pv": [chess.Move.from_uci("a1a8")], "score": infos[0]["score"]})  # illegale: ignorata

    def best_rate(elo, seed=11, trials=400):
        rng = random.Random(seed)
        picks = [D.choose_experimental(board, infos, elo, rng) for _ in range(trials)]
        assert all(move in board.legal_moves for move in picks)
        # Le mosse oltre la perdita ammessa (regalare la donna) non vengono mai scelte.
        assert chess.Move.from_uci("d2a5") not in picks and chess.Move.from_uci("d2h6") not in picks
        return picks.count(chess.Move.from_uci("d2d5")) / trials

    assert best_rate(800) == best_rate(800)
    assert best_rate(800) < best_rate(1000) < best_rate(1200)
    with pytest.raises(DifficultyError):
        D.choose_experimental(board, infos[-1:], 800, random.Random(1))


# Opzioni UCI con il doppio -------------------------------------------------------------------------------------

def test_capabilities_are_read_from_the_engine(tmp_path):
    executable, _ = double(tmp_path)
    caps = engine_capabilities(executable)
    assert caps.verified and caps.elo_range == (1320, 3190) and caps.skill and caps.multipv
    executable, _ = double(tmp_path, "--no-elo")
    assert engine_capabilities(executable).elo_range is None
    executable, _ = double(tmp_path, "--elo-min", "1500", "--elo-max", "2800")
    assert engine_capabilities(executable).elo_range == (1500, 2800)


def test_native_elo_reaches_the_search(tmp_path):
    executable, log = double(tmp_path)
    board = chess.Board("4k3/8/8/3q4/8/8/3Q4/4K3 w - - 0 1")
    move = best_move(board, executable, .05, resolve("intermediate"))
    lines = sent(log)
    assert "setoption UCI_LimitStrength=true" in lines and "setoption UCI_Elo=1600" in lines
    assert "go limited=True elo=1600 multipv=1" in lines
    # Il doppio gioca l'ultima mossa ordinata solo quando la limitazione è attiva durante la ricerca.
    assert move != board.parse_uci("d2d5") and move in board.legal_moves


def test_maximum_and_legacy_skill_disable_the_elo_limit(tmp_path):
    executable, log = double(tmp_path)
    board = chess.Board("4k3/8/8/3q4/8/8/3Q4/4K3 w - - 0 1")
    # python-chess non ripete le opzioni già al valore predefinito del processo appena avviato
    # (UCI_LimitStrength falso, Skill Level 20): conta lo stato effettivo al momento di «go».
    assert best_move(board, executable, .05, resolve("maximum")) == board.parse_uci("d2d5")
    lines = sent(log)
    assert lines[-1] == "go limited=False elo=None multipv=1"
    assert not any(line.startswith("setoption UCI_Elo") or "LimitStrength=true" in line for line in lines)
    assert strength_options(resolve("maximum"), {"UCI_LimitStrength": 0, "Skill Level": 0}) == {
        "UCI_LimitStrength": False, "Skill Level": 20}
    executable, log = double(tmp_path)
    best_move(board, executable, .05, 5)
    assert sent(log) == ["setoption Skill Level=5", "go limited=False elo=None multipv=1"]
    executable, log = double(tmp_path)
    best_move(board, executable, .05, Strength.legacy(5))
    assert "setoption Skill Level=5" in sent(log) and sent(log)[-1].startswith("go limited=False")


def test_values_outside_the_engine_range_are_never_sent(tmp_path):
    executable, log = double(tmp_path, "--elo-min", "1500", "--elo-max", "2800")
    board = chess.Board()
    with pytest.raises(EngineError, match="1500–2800"):
        best_move(board, executable, .05, Strength("custom", "Personalizzato", 2900, D.NATIVE))
    assert not any(line.startswith("setoption UCI_Elo") or line.startswith("go") for line in sent(log))
    executable, log = double(tmp_path, "--no-elo")
    with pytest.raises(EngineError, match="UCI_Elo"):
        best_move(board, executable, .05, resolve("expert"))
    executable, log = double(tmp_path, "--no-multipv")
    with pytest.raises(EngineError, match="MultiPV"):
        best_move(board, executable, .05, resolve("beginner"))


def test_experimental_levels_search_at_full_strength_and_choose_among_variations(tmp_path):
    executable, log = double(tmp_path)
    board = chess.Board()  # tutte le mosse valutate 0 dal doppio: più varianti ammesse
    picks = {best_move(board, executable, .05, resolve("first_steps"), rng=random.Random(seed))
             for seed in range(12)}
    assert picks <= set(board.legal_moves) and len(picks) > 1
    lines = sent(log)
    assert "setoption MultiPV=8" in lines and "go limited=False elo=None multipv=8" in lines
    assert not any(line.startswith("setoption UCI_Elo") for line in lines)
    assert best_move(board, executable, .05, resolve("first_steps"), rng=random.Random(3)) == \
        best_move(board, executable, .05, resolve("first_steps"), rng=random.Random(3))


def test_strength_options_only_use_declared_options():
    class Spin:
        def __init__(self, low, high):
            self.min, self.max = low, high

    options = {"UCI_LimitStrength": object(), "UCI_Elo": Spin(1320, 3190), "Skill Level": object()}
    assert strength_options(resolve("expert"), options) == {"UCI_LimitStrength": True, "UCI_Elo": 2000}
    assert strength_options(resolve("maximum"), {}) == {}


def test_promotions_and_all_levels_give_legal_moves(tmp_path):
    executable, _ = double(tmp_path)
    board = chess.Board("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    for level in D.LEVELS:
        if level.kind == "custom":
            continue
        move = best_move(board, executable, .05, resolve(level.key), rng=random.Random(1))
        assert move in board.legal_moves


# Stockfish 19 reale ---------------------------------------------------------------------------------------------

@pytest.fixture
def stockfish():
    executable = locate_engine()
    if not executable:
        pytest.skip("Stockfish non installato: impostare ROBOCHESS_STOCKFISH per la prova con il motore reale.")
    return executable


def test_real_stockfish_declares_the_expected_elo_range(stockfish):
    caps = engine_capabilities(stockfish)
    assert caps.verified and caps.skill and caps.multipv
    assert caps.elo_range == D.EXPECTED_ELO_RANGE


# Posizioni con una sola mossa chiaramente vincente: cattura di un pezzo indifeso o matto in una.
TACTICS = (
    ("4k3/8/8/3q4/8/8/3Q4/4K3 w - - 0 1", "d2d5"),
    ("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "a1a8"),
    ("r3k3/8/8/8/8/8/8/R3K3 w - - 0 1", "a1a8"),
    ("4k3/8/8/8/2n5/3B4/8/4K3 w - - 0 1", "d3c4"),
    ("4k3/8/5n2/8/8/8/8/4KQ2 w - - 0 1", "f1f6"),
)


def test_real_stockfish_levels_play_legal_moves_and_weaker_levels_miss_more(stockfish):
    def misses(strength, rounds):
        missed = 0
        for round_index in range(rounds):
            for fen, expected in TACTICS:
                board = chess.Board(fen)
                move = best_move(board, stockfish, .05, strength, rng=random.Random(round_index))
                assert move in board.legal_moves
                missed += move != board.parse_uci(expected)
        return missed

    unlimited = misses(resolve("maximum"), 1)
    experimental = misses(resolve("first_steps"), 4)
    native_low = misses(Strength("custom", "Personalizzato", 1320, D.NATIVE), 4)
    assert unlimited == 0
    # Gli effetti attesi: i livelli bassi sbagliano alcune di queste mosse semplici, la forza piena nessuna.
    assert experimental > 0 and native_low > 0


def test_coach_and_full_analysis_are_not_limited_by_the_game_difficulty(tmp_path):
    from robochess.analysis_engine import AnalysisEngine
    from robochess.analysis_model import PROFILES
    from robochess.coach import AnalysisLimits, CoachAnalyzer
    from robochess.engine import SearchCancellation

    executable, log = double(tmp_path)
    board = chess.Board()
    best_move(board, executable, .05, resolve("casual"))
    game_lines = len(sent(log))
    assert "go limited=True elo=1400 multipv=1" in sent(log)
    CoachAnalyzer().run(board, executable, AnalysisLimits(.1, 4), SearchCancellation())
    engine = AnalysisEngine(executable)
    try:
        engine.evaluate(board, PROFILES["quick"], SearchCancellation())
    finally:
        engine.close()
    later = sent(log)[game_lines:]
    searches = [line for line in later if line.startswith("go")]
    assert len(searches) >= 2 and all(line.startswith("go limited=False") for line in searches)
    assert not any("UCI_Elo" in line or "LimitStrength=true" in line for line in later)
