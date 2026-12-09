"""Comandi vocali ammessi e descrizioni scacchistiche in italiano parlato."""
from __future__ import annotations

from dataclasses import dataclass, fields
import re
import unicodedata

import chess
import chess.engine as uci

from .coach_explain import PIECES, explain_move
from .fair_play import fair_play

COMMANDS = {
    "suggerimento": "hint",
    "dammi un indizio": "clue",
    "spiegami la mossa": "explain",
    "spiega la mossa": "explain",
    "ripeti la mossa": "repeat",
    "analizza la posizione": "analyse",
    "quali sono le mosse migliori": "analyse",
    "come sta andando la partita": "score",
    "a chi tocca": "turn",
    "quanto tempo rimane": "clock",
    "attiva allenatore": "coach_on",
    "disattiva allenatore": "coach_off",
    "interrompi la voce": "stop",
}
MIN_WORD_CONFIDENCE = .82
FILES = ("a", "bi", "ci", "di", "e", "effe", "gi", "acca")
RANKS = ("uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto")
PIECE_ARTICLES = ("", "il pedone", "il cavallo", "l’alfiere", "la torre", "la donna", "il re")


@dataclass(frozen=True)
class VoiceSettings:
    enabled: bool = False
    moves: bool = True
    explanations: bool = True
    warnings: bool = True
    commands: bool = False
    microphone: str = ""
    voice: str = ""
    volume: int = 75
    rate: int = 0

    @classmethod
    def restore(cls, saved) -> VoiceSettings:
        defaults = cls()
        if not isinstance(saved, dict):
            return defaults
        values = {}
        for field in fields(cls):
            default = getattr(defaults, field.name)
            value = saved.get(field.name, default)
            values[field.name] = value if type(value) is type(default) else default
        values["volume"] = max(0, min(100, values["volume"]))
        values["rate"] = max(-5, min(5, values["rate"]))
        return cls(**values)


def voice_intent(text: str, confidences: list[float]) -> str | None:
    if not isinstance(text, str) or not text or len(text) > 160 or not isinstance(confidences, list):
        return None
    flat = unicodedata.normalize("NFKD", text.casefold())
    without_accents = "".join(char for char in flat if not unicodedata.combining(char))
    words = re.findall(r"\w+", without_accents)
    if len(words) != len(confidences) or not all(
        type(value) in (float, int) and MIN_WORD_CONFIDENCE <= value <= 1 for value in confidences
    ):
        return None
    return COMMANDS.get(" ".join(words))


def spoken_square(square: chess.Square) -> str:
    return f"{FILES[chess.square_file(square)]} {RANKS[chess.square_rank(square)]}"


def spoken_facts(details: tuple[str, ...]) -> str:
    return " ".join(
        re.sub(r"\b[a-h][1-8]\b", lambda match: spoken_square(chess.parse_square(match[0])), line)
        for line in details[:4]
    )


def spoken_move(board: chess.Board, move: chess.Move, *, engine: bool = False) -> str:
    if move not in board.legal_moves:
        raise ValueError("La mossa da pronunciare deve essere legale.")
    color = "Bianco" if board.turn else "Nero"
    actor = f"Stockfish, con il {color}," if engine else f"Il {color}"
    source, target = spoken_square(move.from_square), spoken_square(move.to_square)
    moving = PIECE_ARTICLES[board.piece_type_at(move.from_square)]
    if board.is_castling(move):
        flank = "corto" if board.is_kingside_castling(move) else "lungo"
        text = f"{actor} esegue l’arrocco {flank}."
    elif board.is_en_passant(move):
        text = f"{actor} cattura un pedone en passant, da {source} a {target}."
    elif captured := board.piece_type_at(move.to_square):
        text = f"{actor} cattura {PIECE_ARTICLES[captured]} in {target}, spostando {moving} da {source}."
    else:
        text = f"{actor} sposta {moving} da {source} a {target}."
    if move.promotion:
        text += f" Promozione a {PIECES[move.promotion]}."
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return f"{text} Scacco matto."
    return f"{text} Scacco." if after.is_check() else text


def spoken_score(score: uci.Score) -> str:
    if score.is_mate():
        if score.mate() == 0:
            return "matto dato" if score > uci.Cp(0) else "matto subito"
        side = "favorevole" if score.mate() > 0 else "avversario"
        distance = abs(score.mate())
        return f"matto {side} in {distance} {'mossa' if distance == 1 else 'mosse'}"
    value = score.score()
    prefix = "più " if value > 0 else "meno " if value < 0 else ""
    return f"{prefix}{abs(value)} centipawn"


def turn_text(game) -> str:
    if game.finished:
        return result_text(game)
    name = "Bianco" if game.board.turn else "Nero"
    return f"Muove il {name}, sotto scacco." if game.board.is_check() else f"Muove il {name}."


def result_text(game) -> str:
    if game.result == "1/2-1/2":
        return "Partita patta."
    name = "Bianco" if game.result == "1-0" else "Nero"
    ending = "per tempo scaduto" if game.timeout_color is not None else "per scacco matto"
    return f"Vince il {name} {ending}."


def coach_speech(job, result) -> str:
    """Usa esclusivamente lo snapshot e il risultato già validati dall’allenatore."""
    from .coach import MoveReview
    fair_play.require_local()

    board = job.board.copy()
    if isinstance(result, MoveReview):
        board.pop()
        text = (f"{spoken_move(board, result.move)} {result.grade.label}. "
                f"Valutazione dopo la mossa: {spoken_score(result.after)}.")
        details = spoken_facts(result.facts.details) if job.action != "auto" else ""
        if not details and job.action != "auto":
            details = _spoken_line(board, result.before.candidates[0].pv)
        return f"{text} {details}".strip()
    if not result.candidates:
        return f"{result.outcome} Valutazione: {spoken_score(result.terminal)}."
    best = result.candidates[0]
    move = best.pv[0]
    if job.action == "hint":
        facts = explain_move(board, move)
        if job.level == 1:
            return facts.theme
        if job.level == 2:
            return f"Considera {PIECE_ARTICLES[board.piece_type_at(move.from_square)]} in {spoken_square(move.from_square)}."
        text = f"{spoken_move(board, move)} Valutazione: {spoken_score(best.score)}."
        details = spoken_facts(facts.details)
        continuation = _spoken_line(board, best.pv, skip_first=True) if job.variations or not details else ""
        return " ".join(filter(None, (text, details, continuation)))
    side = "Bianco" if result.turn else "Nero"
    text = f"Dalla prospettiva del {side}, {spoken_score(best.score)}."
    if job.action == "score":
        return text
    if job.action == "explain_position":
        details = spoken_facts(explain_move(board, move).details)
        detail = details or _spoken_line(board, best.pv, skip_first=True)
        return " ".join(filter(None, (spoken_move(board, move), text, detail)))
    moves = " ".join(spoken_move(board, candidate.pv[0]) for candidate in result.candidates)
    return f"{text} Le prime mosse considerate. {moves}"


def _spoken_line(board: chess.Board, moves: tuple[chess.Move, ...], *, skip_first: bool = False) -> str:
    line = []
    position = board.copy(stack=False)
    if skip_first:
        position.push(moves[0])
        moves = moves[1:]
    for move in moves[:2]:
        line.append(spoken_move(position, move))
        position.push(move)
    return "Variante del motore. " + " ".join(line) if line else ""
