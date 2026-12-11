"""Analisi locale con limiti, cache in memoria e prospettiva esplicita."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.engine as uci

from .difficulty import full_strength_options
from .fair_play import FairPlayError, fair_play

from .coach_explain import MoveFacts, explain_move
from .engine import EngineError, SearchCancellation

RELIABLE_DEPTH = 10
MAX_VARIATION = 8
CACHE_SIZE = 64


@dataclass(frozen=True)
class AnalysisLimits:
    seconds: float = .6
    depth: int = 16

    def __post_init__(self):
        if not .1 <= self.seconds <= 5 or type(self.depth) is not int or not 4 <= self.depth <= 24:
            raise ValueError("Limiti ammessi: 0,1–5 s e profondità 4–24.")


@dataclass(frozen=True)
class Candidate:
    pv: tuple[chess.Move, ...]
    score: uci.Score
    depth: int
    wdl: uci.Wdl | None = None


@dataclass(frozen=True)
class Analysis:
    turn: chess.Color
    candidates: tuple[Candidate, ...] = ()
    terminal: uci.Score | None = None
    outcome: str = ""


@dataclass(frozen=True)
class Grade:
    label: str
    reason: str


@dataclass(frozen=True)
class MoveReview:
    move: chess.Move
    before: Analysis
    after: uci.Score
    after_depth: int | None
    grade: Grade
    facts: MoveFacts
    # Variante migliore dell'avversario dopo la mossa giocata; vuota se la posizione è conclusa.
    reply: tuple[chess.Move, ...] = ()


def position_key(board: chess.Board) -> tuple[str, tuple[chess.Move, ...]]:
    # La storia determina ripetizioni e patta, anche con una FEN corrente identica.
    return board.root().fen(en_passant="fen"), tuple(board.move_stack)


def score_text(score: uci.Score) -> str:
    if score.is_mate():
        if score.mate() == 0:
            return "Matto dato" if score > uci.Cp(0) else "Matto subito"
        return f"Matto {score.mate():+d}"
    return f"{score.score():+d} cp"


def score_gap(best: uci.Score, other: uci.Score) -> str:
    if not best.is_mate() and not other.is_mate():
        return f"{max(0, best.score() - other.score())} cp"
    if best == other:
        return "stesso punteggio di matto"
    if best.is_mate() and other.is_mate() and (best > uci.Cp(0)) == (other > uci.Cp(0)):
        return f"{abs(best.mate() - other.mate())} mosse di differenza nel matto"
    return "esito di matto diverso"


def classify_move(best: uci.Score, played: uci.Score, *, is_best: bool, depth: int) -> Grade:
    if depth < RELIABLE_DEPTH:
        return Grade("Analisi preliminare", f"Profondità {depth}/{RELIABLE_DEPTH}.")
    if is_best:
        return Grade("Migliore mossa", "Prima scelta di Stockfish nei limiti usati.")
    if best.is_mate() or played.is_mate():
        zero = uci.Cp(0)
        if played.is_mate() and played > zero:
            if best.is_mate() and best > played:
                return Grade("Buona mossa", "Conserva il matto favorevole con una distanza maggiore.")
            return Grade("Ottima mossa", "L’analisi dopo la mossa trova un matto favorevole.")
        if played.is_mate() and played < zero:
            if best.is_mate() and best < zero:
                return Grade("Buona mossa", "Il motore rileva un matto avversario in entrambe le analisi.")
            return Grade("Grave errore", "L’analisi dopo la mossa trova un matto avversario.")
        if best > zero:
            return Grade("Errore", "Il matto favorevole rilevato prima della mossa non compare nell’analisi successiva.")
        return Grade("Ottima mossa", "Il matto avversario rilevato prima della mossa non compare nell’analisi successiva.")
    loss = max(0, best.score() - played.score())
    for boundary, label in ((15, "Ottima mossa"), (45, "Buona mossa"),
                            (90, "Imprecisione"), (180, "Errore")):
        if loss <= boundary:
            return Grade(label, f"Perdita stimata di {loss} cp.")
    return Grade("Grave errore", f"Perdita stimata di {loss} cp.")


def _terminal(board: chess.Board) -> Analysis | None:
    outcome = board.outcome()
    if outcome is None:
        return None
    if outcome.winner is None:
        return Analysis(board.turn, terminal=uci.Cp(0), outcome="Posizione conclusa in parità.")
    score = uci.MateGiven if outcome.winner == board.turn else uci.Mate(0)
    return Analysis(board.turn, terminal=score, outcome="Posizione conclusa per scacco matto.")


def _validate_candidate(board: chess.Board, info: uci.InfoDict) -> Candidate | None:
    pv = tuple(info.get("pv", ()))
    if not pv or "score" not in info:
        return None
    variation = board.copy(stack=False)
    for move in pv:
        if move not in variation.legal_moves:
            return None
        variation.push(move)
    return Candidate(pv[:MAX_VARIATION], info["score"].pov(board.turn), info.get("depth", 0),
                     info["wdl"].pov(board.turn) if "wdl" in info else None)


class CoachAnalyzer:
    """Un'istanza per il singolo executor UCI dell'applicazione."""

    def __init__(self):
        self._cache: OrderedDict[tuple, Analysis] = OrderedDict()

    def run(self, board: chess.Board, executable: str, limits: AnalysisLimits,
            cancellation: SearchCancellation, *, review: bool = False) -> Analysis | MoveReview:
        try:
            with fair_play.calculation(cancellation.cancel):
                return self._run(board, executable, limits, cancellation, review=review)
        except FairPlayError as exc:
            raise EngineError(str(exc)) from exc

    def _run(self, board, executable, limits, cancellation, *, review):
        if board.chess960 or not board.is_valid():
            raise ValueError("Serve una posizione valida di scacchi standard.")
        if review and not board.move_stack:
            raise ValueError("Non ci sono ancora mosse da rivedere.")
        self._check_cancelled(cancellation)
        positions = [(board, 3)]
        if review:
            before = board.copy()
            before.pop()
            positions = [(before, 3), (board, 1)]
        identity = self._engine_identity(executable)
        keys = [(identity, position_key(position), limits, count) for position, count in positions]
        results = []
        for (position, _), key in zip(positions, keys):
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
            results.append(cached if cached is not None else _terminal(position))
        if any(result is None for result in results):
            self._fill_missing(executable, limits, cancellation, positions, keys, results)
        self._check_cancelled(cancellation)
        if not review:
            return results[0]
        return self._review(before, board.peek(), *results)

    @staticmethod
    def _engine_identity(executable: str) -> tuple:
        path = Path(executable)
        try:
            stat = path.stat()
            return executable, stat.st_mtime_ns, stat.st_size
        except OSError:
            return (executable,)

    @staticmethod
    def _check_cancelled(cancellation: SearchCancellation):
        if cancellation.event.is_set():
            raise EngineError("Analisi Stockfish annullata.")

    def _fill_missing(self, executable, limits, cancellation, positions, keys, results):
        if not executable:
            raise EngineError("Seleziona l’eseguibile locale di Stockfish nelle impostazioni.")
        try:
            with uci.SimpleEngine.popen_uci(executable, timeout=3) as engine, cancellation.attached(engine):
                if "stockfish" not in engine.id.get("name", "").lower():
                    raise EngineError("L’eseguibile UCI selezionato non si identifica come Stockfish.")
                options = {"UCI_ShowWDL": True} if "UCI_ShowWDL" in engine.options else {}
                # L'Allenatore usa sempre la forza piena, qualunque sia il livello dell'avversario.
                options.update(full_strength_options(engine.options))
                for index, (position, count) in enumerate(positions):
                    if results[index] is not None:
                        continue
                    self._check_cancelled(cancellation)
                    output = engine.analyse(position, uci.Limit(time=limits.seconds, depth=limits.depth),
                                            multipv=count, options=options)
                    self._check_cancelled(cancellation)
                    candidates = {}
                    for info in output:
                        candidate = _validate_candidate(position, info)
                        if candidate is not None:
                            candidates.setdefault(candidate.pv[0], candidate)
                    if not candidates:
                        raise EngineError("Stockfish non ha restituito varianti legali.")
                    ranked = sorted(candidates.values(), key=lambda candidate: candidate.score, reverse=True)
                    result = Analysis(position.turn, tuple(ranked[:count]))
                    results[index] = result
                    self._cache[keys[index]] = result
                    if len(self._cache) > CACHE_SIZE:
                        self._cache.popitem(last=False)
        except TimeoutError as exc:
            self._check_cancelled(cancellation)
            raise EngineError("Stockfish non ha risposto entro il limite di tempo.") from exc
        except (OSError, uci.EngineError) as exc:
            self._check_cancelled(cancellation)
            raise EngineError(f"Analisi Stockfish interrotta: {exc}") from exc

    @staticmethod
    def _review(board: chess.Board, move: chess.Move, before: Analysis, after: Analysis) -> MoveReview:
        if not before.candidates:
            raise ValueError("La posizione prima della mossa risulta già conclusa.")
        best = before.candidates[0]
        after_depth = None if after.terminal is not None else after.candidates[0].depth
        response = after.terminal if after.terminal is not None else after.candidates[0].score
        played = response if after.turn == before.turn else -response
        depth = best.depth if after_depth is None else min(best.depth, after_depth)
        grade = classify_move(best.score, played, is_best=move == best.pv[0], depth=depth)
        reply = after.candidates[0].pv if after.candidates else ()
        return MoveReview(move, before, played, after_depth, grade, explain_move(board, move), reply)
