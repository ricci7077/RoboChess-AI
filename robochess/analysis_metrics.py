"""Metriche derivate dall'analisi completa: classificazione delle mosse, Precisione RoboChess, perdita media
in centipawn, fasi della partita e momenti decisivi.

Funzioni pure e deterministiche: dagli stessi dati grezzi del motore (`PositionEval`) producono sempre lo stesso
risultato. La classificazione riusa `coach.classify_move` (soglie dell'Allenatore) e aggiunge le situazioni
speciali; formule e versioni sono descritte in docs/analisi/MOVE_CLASSIFICATION.md e ACCURACY_METRIC.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import chess
import chess.engine as uci

from .analysis_model import GameInput, PositionEval, expected_score
from .coach import RELIABLE_DEPTH, classify_move
from .coach_explain import italian_san
from .coach_insight import CRITICAL_GAP

CLASSIFICATION_VERSION = "RC-MOVE-2"
ACCURACY_VERSION = "RCA-1"
ACCURACY_DECAY = 3.5
MIN_COVERAGE = .9
ACPL_CAP = 1000
DECIDED_CP = 500
MOMENT_LIMIT = 8
SWING = .15
REVERSAL_HIGH, REVERSAL_LOW = .65, .35
OPENING_MOVES = 10
ENDGAME_MATERIAL = 20

BEST, EXCELLENT, GOOD = "Migliore mossa", "Ottima mossa", "Buona mossa"
INACCURACY, MISTAKE, BLUNDER = "Imprecisione", "Errore", "Grave errore"
FORCED, PRELIMINARY, MISSING = "Mossa forzata", "Analisi preliminare", "Non analizzata"
LABELS = (BEST, EXCELLENT, GOOD, INACCURACY, MISTAKE, BLUNDER, FORCED, PRELIMINARY, MISSING)
ERRORS = frozenset((INACCURACY, MISTAKE, BLUNDER))
# Simbolo testuale: la classificazione non è comunicata solo dal colore.
SYMBOLS = {BEST: "★", EXCELLENT: "✓", GOOD: "○", INACCURACY: "?!", MISTAKE: "?", BLUNDER: "??", FORCED: "□",
           PRELIMINARY: "~", MISSING: "·"}
NAGS = {INACCURACY: 6, MISTAKE: 2, BLUNDER: 4, FORCED: 7}
SITUATIONS = {
    "": "",
    "mate_found": "Matto favorevole trovato",
    "mate_kept": "Matto favorevole conservato",
    "mate_missed": "Matto favorevole perso",
    "mate_allowed": "Matto avversario consentito",
    "mate_unavoidable": "Matto avversario già inevitabile",
    "compromised": "Posizione già compromessa",
    "decided": "Vantaggio decisivo mantenuto",
    "forced": "Unica mossa legale",
    "preliminary": "Profondità insufficiente",
    "missing": "Valutazione mancante",
}
PHASES = {"opening": "Apertura", "middlegame": "Mediogioco", "endgame": "Finale"}
MOMENT_TITLES = {
    "blunder": "Grave errore", "mistake": "Errore", "missed_mate": "Matto favorevole perso",
    "allowed_mate": "Matto avversario consentito", "swing": "Forte cambio di valutazione",
    "reversal": "Il vantaggio passa all’avversario", "only_move": "Unica mossa che mantiene la valutazione",
}
VALUES = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


@dataclass(frozen=True)
class MoveAssessment:
    ply: int
    move: str
    san: str
    color: chess.Color
    fullmove: int
    label: str
    reason: str
    situation: str = ""
    best_move: str | None = None
    best_score: uci.Score | None = None
    played_score: uci.Score | None = None
    depth: int | None = None
    cp_loss: int | None = None
    expected_loss: float | None = None
    accuracy: float | None = None
    excluded: str = ""
    phase: str = "middlegame"

    @property
    def symbol(self) -> str:
        return SYMBOLS[self.label]

    @property
    def numbered(self) -> str:
        return f"{self.fullmove}{'.' if self.color else '…'} {self.san}"


@dataclass(frozen=True)
class SideStats:
    color: chess.Color
    total: int
    analysed: int
    included: int
    accuracy: float | None
    acpl: float | None
    acpl_moves: int
    counts: dict
    phases: dict
    note: str = ""

    @property
    def excluded(self) -> int:
        return self.total - self.included

    @property
    def coverage(self) -> float:
        return self.analysed / self.total if self.total else 1.0


@dataclass(frozen=True)
class Moment:
    ply: int
    kind: str
    weight: float
    start: int
    end: int
    color: chess.Color

    @property
    def title(self) -> str:
        return MOMENT_TITLES[self.kind]


@dataclass(frozen=True)
class GameReport:
    game: GameInput
    positions: tuple[PositionEval | None, ...]
    moves: tuple[MoveAssessment, ...]
    sides: dict
    moments: tuple[Moment, ...]
    versions: dict = field(default_factory=lambda: {"classification": CLASSIFICATION_VERSION,
                                                    "accuracy": ACCURACY_VERSION})

    @property
    def evaluated(self) -> int:
        return sum(position is not None for position in self.positions)

    @property
    def complete(self) -> bool:
        return all(position is not None for position in self.positions)

    def curve(self) -> list[tuple[float | None, uci.Score | None]]:
        """Per ogni posizione: punteggio atteso e valutazione dalla prospettiva fissa del Bianco."""
        points = []
        for position in self.positions:
            score = position.white_score() if position is not None else None
            points.append((expected_score(score), score))
        return points

    def errors(self) -> list[int]:
        return [move.ply for move in self.moves if move.label in (MISTAKE, BLUNDER)]


def move_accuracy(expected_loss: float) -> float:
    """Precisione RoboChess di una mossa (RCA-1): 100 · e^(−3,5 · perdita di punteggio atteso)."""
    return 100 * math.exp(-ACCURACY_DECAY * max(0., expected_loss))


def phase_of(board: chess.Board) -> str:
    material = sum(VALUES.get(piece.piece_type, 0) for piece in board.piece_map().values())
    if material <= ENDGAME_MATERIAL:
        return "endgame"
    if board.fullmove_number <= OPENING_MOVES:
        return "opening"
    return "middlegame"


def _situation(best: uci.Score, played: uci.Score, is_best: bool) -> str:
    zero = uci.Cp(0)
    if best.is_mate() and best < zero:
        return "mate_unavoidable"
    if best.is_mate():
        if played.is_mate() and played > zero:
            return "mate_found" if is_best else "mate_kept"
        return "mate_missed"
    if played.is_mate() and played < zero:
        return "mate_allowed"
    if best.score() <= -DECIDED_CP:
        return "compromised"
    if best.score() >= DECIDED_CP and (played.is_mate() and played > zero
                                       or not played.is_mate() and played.score() >= DECIDED_CP):
        return "decided"
    return ""


def assess_move(board: chess.Board, move: chess.Move, ply: int, before: PositionEval | None,
                after: PositionEval | None) -> MoveAssessment:
    """Classificazione di una semimossa dalla prospettiva di chi l'ha giocata."""
    common = dict(ply=ply, move=move.uci(), san=italian_san(board, move), color=board.turn,
                  fullmove=board.fullmove_number, phase=phase_of(board))
    forced = board.legal_moves.count() == 1
    if before is None or not before.lines or after is None or after.score() is None:
        if forced:
            return MoveAssessment(**common, label=FORCED, reason="Unica mossa legale.", situation="forced",
                                  excluded="mossa forzata")
        return MoveAssessment(**common, label=MISSING, reason="Posizione non ancora analizzata.",
                              situation="missing", excluded="valutazione mancante")
    best_line = before.lines[0]
    best = best_line.score()
    played = -after.score()
    after_depth = None if after.terminal is not None else after.depth
    depth = before.depth if after_depth is None else min(before.depth, after_depth)
    is_best = move.uci() == best_line.moves[0]
    values = dict(best_move=best_line.moves[0], best_score=best, played_score=played, depth=depth)
    if forced:
        return MoveAssessment(**common, **values, label=FORCED, reason="Unica mossa legale.", situation="forced",
                              excluded="mossa forzata")
    grade = classify_move(best, played, is_best=is_best, depth=depth)
    situation = _situation(best, played, is_best)
    if grade.label == PRELIMINARY:
        return MoveAssessment(**common, **values, label=PRELIMINARY, reason=grade.reason, situation="preliminary",
                              excluded=f"profondità inferiore a {RELIABLE_DEPTH}")
    cp_loss = None
    if not best.is_mate() and not played.is_mate():
        cp_loss = 0 if is_best else min(ACPL_CAP, max(0, best.score() - played.score()))
    # La prima scelta del motore non perde nulla: le differenze fra due ricerche sono rumore dell'orizzonte.
    loss = 0. if is_best else max(0., expected_score(best) - expected_score(played))
    return MoveAssessment(**common, **values, label=grade.label, reason=grade.reason, situation=situation,
                          cp_loss=cp_loss, expected_loss=loss, accuracy=move_accuracy(loss))


def side_stats(moves, color: chess.Color, *, complete: bool) -> SideStats:
    own = [move for move in moves if move.color == color]
    analysed = [move for move in own if move.label != MISSING]
    included = [move for move in own if move.accuracy is not None]
    counts = {label: sum(move.label == label for move in own) for label in LABELS}
    losses = [move.cp_loss for move in included if move.cp_loss is not None]
    coverage = len(analysed) / len(own) if own else 1.
    accuracy = sum(move.accuracy for move in included) / len(included) if included else None
    note = ""
    if not own:
        note = "Nessuna mossa di questo colore."
    elif coverage < MIN_COVERAGE:
        note = f"Copertura {coverage:.0%} inferiore al {MIN_COVERAGE:.0%}: precisione non calcolata."
        accuracy = None
    elif not complete:
        note = "Analisi parziale: valore provvisorio."
    phases = {}
    for key in PHASES:
        values = [move.accuracy for move in included if move.phase == key]
        if len(values) >= 3:
            phases[key] = (sum(values) / len(values), len(values))
    return SideStats(color, len(own), len(analysed), len(included), accuracy,
                     sum(losses) / len(losses) if losses else None, len(losses), counts, phases, note)


def _moment_kinds(move: MoveAssessment, before: PositionEval | None, after: PositionEval | None):
    kinds = []
    if move.situation == "mate_missed":
        kinds.append(("missed_mate", .5))
    if move.situation == "mate_allowed":
        kinds.append(("allowed_mate", .5))
    loss = move.expected_loss or 0.
    if move.label == BLUNDER and loss >= .05:
        kinds.append(("blunder", loss + .1))
    elif move.label == MISTAKE and loss >= .05:
        kinds.append(("mistake", loss))
    elif loss >= SWING:
        kinds.append(("swing", loss))
    if before is not None and after is not None:
        start, end = expected_score(before.white_score()), expected_score(after.white_score())
        if start is not None and end is not None and (
                start >= REVERSAL_HIGH and end <= REVERSAL_LOW or start <= REVERSAL_LOW and end >= REVERSAL_HIGH):
            kinds.append(("reversal", abs(end - start) * .6))
    if (move.label == BEST and before is not None and len(before.lines) >= 2
            and move.situation not in ("compromised", "decided", "mate_unavoidable")):
        best, second = before.lines[0].score(), before.lines[1].score()
        zero = uci.Cp(0)
        if best.is_mate() or second.is_mate():
            critical = best.is_mate() and best > zero and not (second.is_mate() and second > zero)
        else:
            critical = best.score() - second.score() >= CRITICAL_GAP and abs(best.score()) < DECIDED_CP
        if critical:
            kinds.append(("only_move", .12))
    return kinds


def decisive_moments(moves, positions) -> tuple[Moment, ...]:
    """Momenti decisivi: errori, matti persi o concessi, grandi cambi di valutazione, mosse uniche trovate.
    Gli eventi a distanza di una o due semimosse sono raggruppati; si tengono i più rilevanti."""
    found = []
    for move in moves:
        kinds = _moment_kinds(move, positions[move.ply - 1], positions[move.ply])
        if kinds:
            kind, weight = max(kinds, key=lambda item: item[1])
            found.append(Moment(move.ply, kind, round(weight + .02 * (len(kinds) - 1), 4), move.ply, move.ply,
                                move.color))
    groups: list[list[Moment]] = []
    for moment in found:
        if groups and moment.ply - groups[-1][-1].ply <= 2:
            groups[-1].append(moment)
        else:
            groups.append([moment])
    merged = []
    for group in groups:
        lead = max(group, key=lambda item: item.weight)
        merged.append(Moment(lead.ply, lead.kind, lead.weight, group[0].ply, group[-1].ply, lead.color))
    strongest = sorted(merged, key=lambda item: -item.weight)[:MOMENT_LIMIT]
    return tuple(sorted(strongest, key=lambda item: item.ply))


def assess_game(game: GameInput, positions, boards: list[chess.Board] | None = None) -> GameReport:
    """`positions[i]` è la valutazione della posizione i (0 = iniziale) oppure `None` se manca."""
    boards = boards or game.boards()
    positions = tuple(positions)
    if len(positions) != len(boards):
        raise ValueError("Numero di posizioni valutate diverso dalla partita.")
    moves = []
    for ply in range(1, len(boards)):
        board = boards[ply - 1]
        move = boards[ply].peek()
        moves.append(assess_move(board, move, ply, positions[ply - 1], positions[ply]))
    complete = all(position is not None for position in positions)
    sides = {color: side_stats(moves, color, complete=complete) for color in (chess.WHITE, chess.BLACK)}
    return GameReport(game, positions, tuple(moves), sides, decisive_moments(moves, positions))
