"""Spiegazioni italiane dell'analisi completa e temi tattici verificati sulla scacchiera.

Riusa i fatti dell'Allenatore (`coach_explain.explain_move`, `coach_insight`). Un tema compare solo se la
posizione o una variante calcolata dal motore lo dimostrano; altrimenti si mostrano valutazione, variante e il
limite dell'interpretazione. Nessuna motivazione strategica viene inventata.
"""
from __future__ import annotations

from dataclasses import dataclass

import chess
import chess.engine as uci

from .analysis_metrics import (
    BEST, BLUNDER, ERRORS, EXCELLENT, FORCED, GOOD, MISSING, PHASES, PRELIMINARY, SITUATIONS, GameReport,
    MoveAssessment,
)
from .analysis_model import PositionEval
from .coach import score_text
from .coach_explain import explain_move, italian_line, italian_san
from .coach_insight import ARTICLES, assessment, line_outcome, side_name, threats

THEMES = {
    "fork": "Forchetta", "double_attack": "Attacco doppio", "pin": "Inchiodatura", "skewer": "Infilata",
    "discovered_check": "Scacco di scoperta", "hanging_piece": "Pezzo indifeso",
    "back_rank_mate": "Matto sulla traversa di fondo", "promotion": "Promozione",
    "material_loss": "Perdita di materiale", "mate_threat": "Minaccia di matto", "direct_threat": "Minaccia diretta",
}
LIMIT_NOTE = ("Nessun tema tattico è dimostrato dalla posizione e dalle varianti calcolate: valgono la valutazione "
              "e la variante del motore.")


@dataclass(frozen=True)
class Explanation:
    lines: tuple[str, ...]
    themes: tuple[tuple[str, str], ...]  # (tema, origine: best | played | reply)
    note: str = ""

    def text(self) -> str:
        body = "\n".join(self.lines)
        return f"{body}\n\n{self.note}" if self.note else body


def _moves(board: chess.Board, line) -> tuple[chess.Move, ...]:
    moves, probe = [], board.copy(stack=False)
    for text in line:
        move = chess.Move.from_uci(text)
        if move not in probe.legal_moves:
            break
        moves.append(move)
        probe.push(move)
    return tuple(moves)


def move_themes(board: chess.Board, move: chess.Move) -> list[str]:
    """Temi dimostrati dalla mossa nella posizione `board` (prima della mossa)."""
    found = []
    details = explain_move(board, move).details
    after = board.copy(stack=False)
    after.push(move)
    piece = board.piece_type_at(move.from_square)
    if any("attacco doppio" in line for line in details):
        found.append("fork" if piece in (chess.KNIGHT, chess.PAWN) else "double_attack")
    if any(line.startswith("Inchioda") for line in details):
        found.append("pin")
    if any(line.startswith("Infilata") for line in details):
        found.append("skewer")
    if move.promotion:
        found.append("promotion")
    if after.is_check() and any(square != move.to_square for square in after.checkers()):
        found.append("discovered_check")
    return found


def back_rank_mate(board: chess.Board, moves: tuple[chess.Move, ...]) -> bool:
    probe = board.copy(stack=False)
    for move in moves:
        probe.push(move)
        if probe.is_checkmate():
            king = probe.king(probe.turn)
            rank = 0 if probe.turn == chess.WHITE else 7
            return king is not None and chess.square_rank(king) == rank and any(
                probe.piece_type_at(square) in (chess.ROOK, chess.QUEEN)
                and chess.square_rank(square) == rank for square in probe.checkers())
    return False


def hanging_after(board: chess.Board, move: chess.Move) -> tuple[str, ...]:
    """Pezzi del giocatore lasciati attaccati e indifesi (o attaccati da pezzi minori) dopo la mossa."""
    after = board.copy(stack=False)
    after.push(move)
    if after.is_check() or after.is_game_over():
        return ()
    probe = after.copy(stack=False)
    probe.push(chess.Move.null())
    return tuple(text for text in threats(probe) if text.startswith("Attenzione: ") and "attaccat" in text)


def _score_words(score: uci.Score | None, color: chess.Color) -> str:
    if score is None:
        return "non disponibile"
    return f"{score_text(score)} ({assessment(score, color).lower()})"


def explain(report: GameReport, ply: int, boards: list[chess.Board]) -> Explanation:
    """Spiegazione della semimossa `ply` (1…N) dalla prospettiva di chi l'ha giocata."""
    move_info: MoveAssessment = report.moves[ply - 1]
    board = boards[ply - 1]
    move = boards[ply].peek()
    before: PositionEval | None = report.positions[ply - 1]
    after: PositionEval | None = report.positions[ply]
    color = move_info.color
    lines = [f"{move_info.numbered} · {move_info.label} {move_info.symbol}", move_info.reason]
    themes: list[tuple[str, str]] = []
    if move_info.situation and SITUATIONS.get(move_info.situation) and move_info.situation not in (
            "forced", "missing", "preliminary"):
        lines.append(f"Situazione: {SITUATIONS[move_info.situation]}.")
    if move_info.label in (MISSING,):
        return Explanation(tuple(lines), (), "Completa l’analisi per vedere valutazione e spiegazione.")
    lines.append(f"Prospettiva del {side_name(color)} · prima: {_score_words(move_info.best_score, color)} · "
                 f"dopo: {_score_words(move_info.played_score, color)}")
    if move_info.depth is not None:
        lines.append(f"Profondità usata per il confronto: {move_info.depth}.")
    if move_info.label == FORCED:
        return Explanation(tuple(lines), (), "Mossa forzata: esclusa dalla precisione.")
    if move_info.label == PRELIMINARY:
        return Explanation(tuple(lines), (), "Profondità insufficiente: il giudizio è indicativo e non entra "
                                             "nella precisione.")
    for theme in move_themes(board, move):
        themes.append((theme, "played"))
    facts = explain_move(board, move).details
    if move_info.label in (BEST, EXCELLENT, GOOD):
        lines.append("La mossa è in linea con la scelta del motore." if move_info.label != GOOD else
                     "La mossa è valida, poco distante dalla scelta del motore.")
        if facts:
            lines.append("Perché funziona: " + " ".join(facts[:3]))
    if move_info.label in ERRORS and before is not None and before.lines:
        best_moves = _moves(board, before.lines[0].moves)
        if best_moves:
            best = best_moves[0]
            lines.append(f"Era preferibile {italian_san(board, best)} ({ARTICLES[board.piece_type_at(best.from_square)]}"
                         f" da {chess.square_name(best.from_square)} a {chess.square_name(best.to_square)}).")
            best_facts = explain_move(board, best).details
            if best_facts:
                lines.append("Motivo verificabile: " + best_facts[0])
            for theme in move_themes(board, best):
                themes.append((theme, "best"))
            if back_rank_mate(board, best_moves):
                themes.append(("back_rank_mate", "best"))
            outcome = line_outcome(board, best_moves)
            if outcome:
                lines.append(f"Con la variante migliore: {outcome}")
            lines.append(f"Variante migliore: {italian_line(board, best_moves)}")
        if move_info.situation == "mate_missed" and before.lines[0].mate:
            lines.append(f"Era disponibile un matto in {before.lines[0].mate}.")
    hanging = hanging_after(board, move) if move_info.label in ERRORS else ()
    if hanging:
        themes.append(("hanging_piece", "played"))
        lines.extend(hanging[:2])
    if move_info.label in ERRORS and after is not None and after.lines:
        position = boards[ply]
        reply = _moves(position, after.lines[0].moves)
        if reply:
            lines.append(f"Risposta più forte dell’avversario: {italian_line(position, reply)}")
            outcome = line_outcome(position, reply)
            if outcome:
                lines.append(outcome)
                if "guadagna" in outcome:
                    themes.append(("material_loss", "reply"))
                if "scacco matto" in outcome:
                    themes.append(("mate_threat", "reply"))
            if back_rank_mate(position, reply):
                themes.append(("back_rank_mate", "reply"))
            elif position.gives_check(reply[0]):
                # Minaccia diretta verificabile: la risposta migliore attacca subito il re.
                themes.append(("direct_threat", "reply"))
            for theme in move_themes(position, reply[0]):
                themes.append((theme, "reply"))
    unique = tuple(dict.fromkeys(themes))
    if unique:
        names = ", ".join(sorted({THEMES[name] for name, _ in unique}))
        lines.append(f"Temi tattici verificati: {names}.")
    note = "" if unique or move_info.label in (BEST, EXCELLENT, GOOD) and facts else LIMIT_NOTE
    if move_info.situation == "compromised":
        note = (note + " " if note else "") + "La posizione era già compromessa prima della mossa."
    return Explanation(tuple(lines), unique, note)


def _percent(value: float | None) -> str:
    return "non disponibile" if value is None else f"{value:.1f}".replace(".", ",")


def summary_lines(report: GameReport, info: dict, boards: list[chess.Board]) -> list[str]:
    """Riepilogo verificabile della partita, in italiano. Nessun giudizio sulla persona né stime Elo."""
    game = report.game
    lines = [f"{game.white} – {game.black} · risultato {game.result.replace('1/2-1/2', '½–½')}"]
    if info.get("opening"):
        lines.append(f"Apertura: {info['opening']}")
    if not game.concluded:
        lines.append("Partita non conclusa: l’analisi descrive le mosse registrate, non un esito.")
    lines.append(f"Semimosse: {len(report.moves)} · posizioni analizzate {report.evaluated} su "
                 f"{len(report.positions)}" + ("" if report.complete else " (analisi parziale)"))
    for color in (chess.WHITE, chess.BLACK):
        side = report.sides[color]
        name = game.white if color else game.black
        counts = ", ".join(f"{label.lower()} {count}" for label, count in side.counts.items() if count)
        acpl = "—" if side.acpl is None else f"{side.acpl:.0f} cp su {side.acpl_moves} mosse"
        lines.append(f"{side_name(color)} ({name}): Precisione RoboChess {_percent(side.accuracy)} · "
                     f"perdita media {acpl} · {counts or 'nessuna mossa'}")
        if side.note:
            lines.append(f"  {side.note}")
        phases = [f"{PHASES[key]} {_percent(value)} ({count} mosse)" for key, (value, count) in side.phases.items()]
        if phases:
            lines.append("  Per fase: " + " · ".join(phases))
    if report.moments:
        lines.append("Momenti decisivi:")
        for moment in report.moments:
            move = report.moves[moment.ply - 1]
            lines.append(f"  {move.numbered} · {moment.title} ({move.label})")
    errors = sorted((move for move in report.moves if move.label in (BLUNDER, "Errore")),
                    key=lambda item: -(item.expected_loss or 0))[:3]
    if errors:
        lines.append("Principali errori e alternative:")
        for move in errors:
            board = boards[move.ply - 1]
            alternative = italian_san(board, chess.Move.from_uci(move.best_move)) if move.best_move else "—"
            lines.append(f"  {move.numbered} ({move.label}): era migliore {alternative}")
    return lines


def spoken_summary(report: GameReport) -> str:
    """Testo per la voce: senza notazione algebrica e senza simboli."""
    parts = []
    for color in (chess.WHITE, chess.BLACK):
        side = report.sides[color]
        accuracy = "non disponibile" if side.accuracy is None else f"{side.accuracy:.0f} per cento"
        errors = side.counts.get("Errore", 0) + side.counts.get(BLUNDER, 0)
        parts.append(f"{side_name(color)}: precisione RoboChess {accuracy}, {errors} errori o gravi errori")
    moments = len(report.moments)
    text = ". ".join(parts) + f". Momenti decisivi: {moments}."
    if not report.complete:
        text += " L’analisi è parziale."
    return text


def spoken_move(report: GameReport, ply: int, boards: list[chess.Board]) -> str:
    move = report.moves[ply - 1]
    board = boards[ply - 1]
    chess_move = boards[ply].peek()
    piece = ARTICLES[board.piece_type_at(chess_move.from_square)]
    text = (f"Mossa {move.fullmove} del {side_name(move.color)}: {piece} da {chess.square_name(chess_move.from_square)}"
            f" a {chess.square_name(chess_move.to_square)}. {move.label}.")
    if move.played_score is not None:
        text += f" {assessment(move.played_score, move.color)}."
    if move.label in ERRORS and move.best_move:
        best = chess.Move.from_uci(move.best_move)
        text += (f" Era preferibile {ARTICLES[board.piece_type_at(best.from_square)]} da "
                 f"{chess.square_name(best.from_square)} a {chess.square_name(best.to_square)}.")
    return text
