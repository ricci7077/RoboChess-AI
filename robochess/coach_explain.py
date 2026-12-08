"""Descrizioni italiane di fatti osservabili sulla scacchiera."""
from __future__ import annotations

from dataclasses import dataclass
import re

import chess

from .fair_play import fair_play

PIECES = ("", "pedone", "cavallo", "alfiere", "torre", "donna", "re")
SAN_LETTERS = str.maketrans("KQRBN", "RDTAC")
CENTER = frozenset((chess.D4, chess.E4, chess.D5, chess.E5))
SLIDERS = frozenset((chess.BISHOP, chess.ROOK, chess.QUEEN))


def italian_san(board: chess.Board, move: chess.Move) -> str:
    return re.sub(r"^[KQRBN]|(?<==)[QRBN]", lambda match: match[0].translate(SAN_LETTERS),
                  board.san(move))


def italian_line(board: chess.Board, moves: tuple[chess.Move, ...]) -> str:
    position = board.copy(stack=False)
    notation = []
    for move in moves:
        prefix = f"{position.fullmove_number}." if position.turn else (
            f"{position.fullmove_number}…" if not notation else "")
        notation.append(prefix + italian_san(position, move))
        position.push(move)
    return " ".join(notation)


@dataclass(frozen=True)
class MoveFacts:
    theme: str
    details: tuple[str, ...]


def _castle_routes(board: chess.Board, color: chess.Color) -> set[str]:
    rank = 0 if color else 7
    routes = set()
    for rights, files, name in ((board.has_kingside_castling_rights, (5, 6), "corto"),
                                (board.has_queenside_castling_rights, (1, 2, 3), "lungo")):
        if rights(color) and not any(board.piece_at(chess.square(file, rank)) for file in files):
            routes.add(name)
    return routes


def _passed(board: chess.Board, square: int, color: chess.Color) -> bool:
    file, rank = chess.square_file(square), chess.square_rank(square)
    return not any(abs(chess.square_file(other) - file) <= 1
                   and (chess.square_rank(other) - rank) * (1 if color else -1) > 0
                   for other in board.pieces(chess.PAWN, not color))


def _skewer(board: chess.Board, square: int, king: int, color: chess.Color) -> int | None:
    if king not in board.attacks(square):
        return None
    # La linea attraversa il re. Il primo pezzo sul lato opposto deve essere avversario.
    for target in chess.SquareSet(chess.ray(square, king)) & board.occupied_co[not color]:
        if king in chess.SquareSet(chess.between(square, target)):
            blocked = chess.between(king, target) & board.occupied
            if not blocked:
                return target
    return None


def explain_move(board: chess.Board, move: chess.Move) -> MoveFacts:
    fair_play.require_local()
    if move not in board.legal_moves:
        raise ValueError("La mossa da spiegare è illegale.")
    source, target = move.from_square, move.to_square
    color = board.turn
    piece = board.piece_type_at(source)
    after = board.copy(stack=False)
    after.push(move)
    details = []
    theme = "Cerca una continuazione che migliori la posizione."
    if after.is_checkmate():
        return MoveFacts("Cerca una conclusione forzante.", ("Dà scacco matto.",))
    if board.is_en_passant(move):
        details.append("Cattura un pedone en passant.")
    elif captured := board.piece_at(target):
        details.append(f"Cattura il pezzo in {chess.square_name(target)} ({PIECES[captured.piece_type]}).")
    if move.promotion:
        details.append(f"Promuove a {PIECES[move.promotion]}.")
    if after.is_check():
        details.append("Dà scacco.")
    if details:
        theme = "Valuta le risorse tattiche e le mosse forzanti."
    if board.is_castling(move):
        details.append("Arrocca, spostando il re e la torre.")
        return MoveFacts("Considera la sicurezza del re.", tuple(details))
    if board.is_check():
        details.append("Sottrae il proprio re allo scacco.")
        theme = "Verifica come mettere il re al riparo dallo scacco."

    rank = 0 if color else 7
    start_files = {chess.KNIGHT: (1, 6), chess.BISHOP: (2, 5)}
    if piece in start_files and source in {chess.square(file, rank) for file in start_files[piece]}:
        details.append(f"Sviluppa il {PIECES[piece]} dalla casa iniziale.")
        if not board.is_check() and not after.is_check() and not board.is_capture(move):
            theme = "Considera lo sviluppo e il controllo del centro."
    opened = _castle_routes(after, color) - _castle_routes(board, color)
    for route in sorted(opened):
        details.append(f"Libera le case tra re e torre per l’arrocco {route}.")
    if not opened and chess.square_rank(source) == rank:
        file = chess.square_file(source)
        if file in (5, 6) and after.has_kingside_castling_rights(color):
            details.append(f"Libera {chess.square_name(source)} sulla via dell’arrocco corto.")
        if file in (1, 2, 3) and after.has_queenside_castling_rights(color):
            details.append(f"Libera {chess.square_name(source)} sulla via dell’arrocco lungo.")
    attacks = after.attacks(target)
    old_attacks = board.attacks(source)
    if target in CENTER:
        details.append(f"Occupa il centro in {chess.square_name(target)}.")
    else:
        center = sorted((attacks - old_attacks) & CENTER)
        if center:
            squares = ", ".join(chess.square_name(square) for square in center)
            details.append(f"Aggiunge controllo geometrico su {squares} al centro.")
    if target in CENTER and theme == "Cerca una continuazione che migliori la posizione.":
        theme = "Considera come occupare il centro."
    if piece == chess.PAWN and not move.promotion and _passed(after, target, color):
        details.append(f"Porta un pedone passato in {chess.square_name(target)}.")

    enemy = not color
    attacked = (attacks - old_attacks) & after.occupied_co[enemy]
    own = (attacks - old_attacks) & after.occupied_co[color]
    defended = [square for square in own if after.piece_type_at(square) != chess.KING
                and after.attackers(enemy, square)]
    for square in defended[:2]:
        details.append(f"Aggiunge una difesa geometrica al pezzo attaccato in {chess.square_name(square)}.")

    # Un attacco è geometrico. La cattura al prossimo turno dipende dalla risposta.
    for square in sorted(attacked, key=lambda sq: after.piece_type_at(sq), reverse=True)[:3]:
        piece_type = after.piece_type_at(square)
        if piece_type == chess.KING:
            continue
        protection = "" if after.attackers(enemy, square) else ", privo di difensori geometrici"
        details.append(f"Attacca il pezzo in {chess.square_name(square)} ({PIECES[piece_type]}{protection}).")
    fork_targets = [square for square in attacks & after.occupied_co[enemy]
                    if after.piece_type_at(square) != chess.PAWN]
    if len(fork_targets) >= 2 and attacked & set(fork_targets):
        squares = ", ".join(chess.square_name(square) for square in fork_targets)
        details.append(f"Crea un attacco doppio o multiplo su {squares}.")
    king = after.king(enemy)
    if after.piece_type_at(target) in SLIDERS and king is not None:
        for square in attacked:
            if (square in chess.SquareSet(chess.between(target, king))
                    and after.is_pinned(enemy, square) and not board.is_pinned(enemy, square)):
                details.append(f"Inchioda al re il pezzo in {chess.square_name(square)}.")
        behind = _skewer(after, target, king, color)
        if behind is not None:
            details.append(f"Infilata geometrica sul re e sul pezzo in {chess.square_name(behind)}.")
    return MoveFacts(theme, tuple(details))
