"""Comandi vocali ammessi e descrizioni scacchistiche in italiano parlato."""
from __future__ import annotations

from dataclasses import dataclass, fields
import re
import unicodedata

import chess
import chess.engine as uci

from .coach_explain import PIECES, explain_move
from .coach_insight import assessment, line_outcome, pawns_text, position_character, review_advice, threats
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
    return spoken_text(" ".join(details[:4]))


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
    if abs(value) <= 15:
        return "parità"
    return f"{'più' if value > 0 else 'meno'} {pawns_text(value)}"


def spoken_text(text: str) -> str:
    """Rende pronunciabili le case scritte in notazione (``f3`` → ``effe tre``)."""
    return re.sub(r"\b[a-h][1-8]\b", lambda match: spoken_square(chess.parse_square(match[0])), text)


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
        return spoken_text(" ".join(_review_speech(board, result, brief=job.action == "auto")))
    if not result.candidates:
        return result.outcome
    best = result.candidates[0]
    move = best.pv[0]
    judgement = f"{assessment(best.score, result.turn)}."
    character = position_character(result.candidates)
    if job.action == "hint":
        facts = explain_move(board, move)
        if job.level == 1:
            return spoken_text(" ".join((*threats(board), *filter(None, (character,)), facts.theme)))
        if job.level == 2:
            return spoken_text(f"Prova a muovere {PIECE_ARTICLES[board.piece_type_at(move.from_square)]} "
                               f"in {chess.square_name(move.from_square)}. {facts.theme}")
        reasons = _reasons(facts.details)
        outcome = line_outcome(board, best.pv)
        continuation = _spoken_line(board, best.pv, skip_first=True) if job.variations or not reasons else ""
        return spoken_text(" ".join(filter(None, (_advised(board, move), judgement, reasons, outcome, continuation))))
    if job.action == "score":
        return spoken_text(judgement)
    if job.action == "explain_position":
        reasons = _reasons(explain_move(board, move).details)
        detail = reasons or _spoken_line(board, best.pv, skip_first=True)
        return spoken_text(" ".join(filter(None, (_advised(board, move), judgement, detail))))
    ordinals = ("La prima scelta è", "La seconda è", "La terza è")
    choices = " ".join(f"{ordinal} {_route(board, candidate.pv[0])}."
                       for ordinal, candidate in zip(ordinals, result.candidates))
    return spoken_text(" ".join(filter(None, (judgement, character, *threats(board), choices))))


def _route(board: chess.Board, move: chess.Move) -> str:
    if board.is_castling(move):
        return f"l’arrocco {'corto' if board.is_kingside_castling(move) else 'lungo'}"
    text = (f"{PIECE_ARTICLES[board.piece_type_at(move.from_square)]} da "
            f"{chess.square_name(move.from_square)} a {chess.square_name(move.to_square)}")
    if captured := board.piece_type_at(move.to_square):
        text += f", che cattura {PIECE_ARTICLES[captured]}"
    if move.promotion:
        text += f", con promozione a {PIECES[move.promotion]}"
    return text


def _advised(board: chess.Board, move: chess.Move) -> str:
    if board.is_castling(move):
        return f"Ti consiglio {_route(board, move)}."
    return f"Ti consiglio di spostare {_route(board, move)}."


def _reasons(details: tuple[str, ...]) -> str:
    if not details:
        return ""
    reasons = [line.rstrip(".") for line in details[:3]]
    reasons = [reasons[0]] + [line[0].lower() + line[1:] for line in reasons[1:]]
    joined = reasons[0] if len(reasons) == 1 else f"{', '.join(reasons[:-1])} e {reasons[-1]}"
    return f"Perché: {joined[0].lower()}{joined[1:]}."


def _review_speech(board: chess.Board, review, *, brief: bool) -> list[str]:
    parts = [spoken_move(board, review.move), f"{review.grade.label}."]
    if review.grade.label != "Analisi preliminare":
        parts.append(f"{assessment(review.after, board.turn)}.")
    advice = review_advice(board, review, notation=False)
    parts += advice
    if not brief:
        details = spoken_facts(review.facts.details[:2])
        if not details and not advice and review.before.candidates:
            details = _spoken_line(board, review.before.candidates[0].pv)
        parts.append(details)
    return [part for part in parts if part]


def _spoken_line(board: chess.Board, moves: tuple[chess.Move, ...], *, skip_first: bool = False) -> str:
    line = []
    position = board.copy(stack=False)
    if skip_first:
        position.push(moves[0])
        moves = moves[1:]
    for move in moves[:2]:
        line.append(spoken_move(position, move))
        position.push(move)
    return "Una possibile continuazione: " + " ".join(line) if line else ""
