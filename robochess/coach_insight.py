"""Consigli didattici dell'allenatore: valutazioni a parole, minacce e varianti.

Le funzioni sono pure: ricevono posizioni e risultati già validati da Stockfish e
non avviano il motore.
"""
from __future__ import annotations

import chess
import chess.engine as uci

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
ARTICLES = ("", "il pedone", "il cavallo", "l’alfiere", "la torre", "la donna", "il re")
FEMININE = frozenset((chess.ROOK, chess.QUEEN))
MATERIAL_NAMES = {1: "un pedone", 2: "due pedoni", 3: "un pezzo leggero", 5: "una torre", 9: "la donna"}
CRITICAL_GAP = 150
SIMILAR_GAP = 30
# Oltre questa soglia la posizione è compromessa e serve un divario maggiore.
LOST = 300
# Soglie in centipawn dalla prospettiva di chi è in vantaggio.
BANDS = ((30, "Posizione equilibrata"), (80, "Leggero vantaggio"), (200, "Vantaggio chiaro"),
         (500, "Vantaggio netto"))
MISTAKES = frozenset(("Imprecisione", "Errore", "Grave errore"))
GOOD = frozenset(("Migliore mossa", "Ottima mossa"))


def side_name(color: chess.Color) -> str:
    return "Bianco" if color else "Nero"


def pawns_text(centipawns: int) -> str:
    halves = round(abs(centipawns) / 50)
    whole, half = divmod(halves, 2)
    if whole == 0:
        return "mezzo pedone" if half else "meno di mezzo pedone"
    if whole == 1:
        return "un pedone e mezzo" if half else "un pedone"
    return f"{whole} pedoni e mezzo" if half else f"{whole} pedoni"


def assessment(score: uci.Score, turn: chess.Color) -> str:
    """Giudizio a parole di un punteggio espresso dalla prospettiva di ``turn``."""
    if score.is_mate():
        mate = score.mate()
        if mate == 0:
            return f"Scacco matto: vince il {side_name(turn if score > uci.Cp(0) else not turn)}"
        winner = turn if mate > 0 else not turn
        distance = abs(mate)
        return f"Il {side_name(winner)} ha un matto forzato in {distance} {'mossa' if distance == 1 else 'mosse'}"
    value = score.score()
    leader = turn if value > 0 else not turn
    for limit, label in BANDS:
        if abs(value) <= limit:
            if limit == BANDS[0][0]:
                return label
            return f"{label} del {side_name(leader)}, circa {pawns_text(value)}"
    return f"Vantaggio decisivo del {side_name(leader)}, circa {pawns_text(value)}"


def _value(board: chess.Board, square: chess.Square) -> int:
    piece = board.piece_type_at(square)
    return VALUES[piece] if piece else 0


def threats(board: chess.Board, limit: int = 2) -> tuple[str, ...]:
    """Minacce immediate contro il giocatore al tratto, se toccasse all'avversario."""
    if board.is_check():
        return (f"Il re {'bianco' if board.turn else 'nero'} è sotto scacco: va messo al riparo.",)
    color, enemy = board.turn, not board.turn
    probe = board.copy(stack=False)
    probe.push(chess.Move.null())
    found: list[tuple[int, str]] = []
    for move in probe.legal_moves:
        probe.push(move)
        mate = probe.is_checkmate()
        probe.pop()
        if mate:
            return (f"Attenzione: l’avversario minaccia scacco matto con {ARTICLES[board.piece_type_at(move.from_square)]} "
                    f"in {chess.square_name(move.to_square)}.",)
    targets: dict[chess.Square, int] = {}
    for move in probe.legal_moves:
        if not probe.is_capture(move) or probe.is_en_passant(move):
            continue
        target = move.to_square
        lost, attacker = _value(board, target), _value(board, move.from_square)
        defended = bool(board.attackers(color, target))
        gain = lost if not defended else lost - attacker
        if gain > 0:
            targets[target] = max(gain, targets.get(target, 0))
    for target, gain in targets.items():
        kind = board.piece_type_at(target)
        ending = "a" if kind in FEMININE else "o"
        subject = f"Attenzione: {ARTICLES[kind]} in {chess.square_name(target)} è attaccat{ending}"
        if board.attackers(color, target):
            text = f"{subject} da un pezzo di valore minore."
        else:
            text = f"{subject} e non difes{ending}."
        found.append((gain, text))
    found.sort(key=lambda item: -item[0])
    return tuple(text for _, text in found[:limit])


def _material(board: chess.Board, color: chess.Color) -> int:
    return sum(VALUES[piece.piece_type] * (1 if piece.color == color else -1)
               for piece in board.piece_map().values())


def _material_name(amount: int) -> str:
    return MATERIAL_NAMES.get(amount, f"materiale per circa {amount} pedoni")


def line_outcome(board: chess.Board, pv: tuple[chess.Move, ...]) -> str:
    """Esito concreto della variante principale per chi è al tratto."""
    if not pv:
        return ""
    color = board.turn
    position = board.copy(stack=False)
    start = _material(position, color)
    balances = []
    for move in pv:
        if move not in position.legal_moves:
            return ""
        position.push(move)
        if position.is_checkmate():
            winner = side_name(not position.turn)
            return f"La variante porta allo scacco matto a favore del {winner}."
        balances.append(_material(position, color) - start)
    if len(balances) < 2:
        return ""
    # Una cattura all'ultimo semimossa può avere una ripresa oltre l'orizzonte: si usa il valore prudente.
    delta = min(balances[-2:])
    if delta >= 1:
        return f"Nella variante il {side_name(color)} guadagna {_material_name(delta)}."
    if delta <= -1:
        return f"Nella variante il {side_name(color)} cede {_material_name(-delta)}, ma secondo il motore ottiene un compenso."
    return ""


def position_character(candidates) -> str:
    """Indica se la posizione richiede una mossa precisa o lascia più scelte."""
    if len(candidates) < 2:
        return ""
    best, second = candidates[0].score, candidates[1].score
    zero = uci.Cp(0)
    if best.is_mate() or second.is_mate():
        if best.is_mate() and best > zero and not (second.is_mate() and second > zero):
            return "Posizione critica: soltanto una mossa porta al matto forzato."
        return ""
    gap = best.score() - second.score()
    if gap >= CRITICAL_GAP and best.score() > -LOST:
        return "Posizione critica: c’è una sola mossa che mantiene la valutazione."
    if gap >= LOST and best.score() <= -LOST:
        return "Posizione critica: c’è una sola mossa che limita i danni."
    if len(candidates) >= 3 and all(not item.score.is_mate() and best.score() - item.score.score() <= SIMILAR_GAP
                                    for item in candidates[:3]):
        return "Ci sono diverse mosse di valore simile: scegli quella che capisci meglio."
    return ""


def review_advice(board: chess.Board, review, *, notation: bool = True) -> tuple[str, ...]:
    """Consigli dopo la valutazione di una mossa giocata in ``board`` (posizione precedente).

    Con ``notation`` falso il testo evita la notazione algebrica, per la lettura vocale.
    """
    from .coach_explain import explain_move, italian_san

    label = review.grade.label
    if label in GOOD:
        return ("Bene: è in linea con la scelta del motore.",)
    if label not in MISTAKES or not review.before.candidates:
        return ()
    best = review.before.candidates[0]
    move = best.pv[0]
    advice = [f"Era migliore {_named_move(board, move, notation, italian_san)}."]
    facts = explain_move(board, move).details
    if facts:
        advice.append(f"Perché: {facts[0][0].lower()}{facts[0][1:]}")
    after = board.copy(stack=False)
    after.push(review.move)
    if review.reply and review.reply[0] in after.legal_moves:
        text = f"Ora l’avversario può rispondere con {_named_move(after, review.reply[0], notation, italian_san)}."
        outcome = line_outcome(after, review.reply)
        if outcome.startswith("Nella variante") and "guadagna" in outcome:
            text += f" {outcome}"
        advice.append(text)
    return tuple(advice)


def _named_move(board: chess.Board, move: chess.Move, notation: bool, san) -> str:
    route = (f"{ARTICLES[board.piece_type_at(move.from_square)]} da {chess.square_name(move.from_square)} "
             f"a {chess.square_name(move.to_square)}")
    if board.is_castling(move):
        route = f"l’arrocco {'corto' if board.is_kingside_castling(move) else 'lungo'}"
    return f"{san(board, move)}, {route}" if notation else route
