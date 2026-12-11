"""Animazioni dei pezzi: rappresentazione grafica delle mosse già confermate.

La transizione si ricava confrontando la posizione mostrata in precedenza con quella attuale: se la differenza è
esattamente una mossa (in avanti o all'indietro), i pezzi coinvolti si muovono con un'interpolazione; altrimenti
la scacchiera si sincronizza subito. Lo stato della partita non dipende mai da un'animazione: registrazione della
mossa, orologi, Stockfish e partite online procedono indipendentemente. Una nuova mossa durante un'animazione
la conclude all'istante e parte dalla posizione autorevole: nessuna coda.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import pi, sin
from typing import Callable

import chess
from PySide6.QtCore import QEasingCurve, QObject, QVariantAnimation

# Velocità predefinite (millisecondi): valori iniziali verificati nelle prove grafiche.
SPEEDS = {"off": 0, "fast": 100, "normal": 200, "smooth": 350}
SPEED_LABELS = {"off": "Disattivate", "fast": "Rapide · 100 ms", "normal": "Normali · 200 ms",
                "smooth": "Fluide · 350 ms", "custom": "Personalizzate"}
MAX_DURATION_MS = 1000
REDUCED_MOTION_MS = 120   # movimento ridotto: solo dissolvenza breve, nessuno spostamento
KNIGHT_LIFT = .32         # sollevamento massimo del cavallo nella vista 3D, in caselle


def centre(square: int) -> tuple[float, float]:
    """Centro della casella in coordinate di scacchiera (colonna, traversa), indipendenti dall'orientamento."""
    return chess.square_file(square) + .5, chess.square_rank(square) + .5


@dataclass(frozen=True)
class Track:
    """Pezzo animato: percorso, dissolvenza e trasformazione (promozione)."""
    piece: chess.Piece
    start: tuple[float, float]
    end: tuple[float, float]
    square: int | None              # casella che il pezzo occupa a fine animazione (None: pezzo che scompare)
    fade: tuple[float, float] = (1., 1.)   # opacità iniziale e finale
    lift: bool = False              # salto del cavallo (solo 3D)
    becomes: chess.Piece | None = None   # pezzo finale della promozione (dissolvenza incrociata)
    layer: int = 1                  # 0 sotto, 1 sopra: il pezzo catturato resta sotto l'attaccante

    def at(self, t: float, *, reduced: bool = False) -> list[tuple[chess.Piece, float, float, float, float]]:
        """Pezzi da disegnare all'istante t ∈ [0, 1]: (pezzo, x, y, sollevamento, opacità)."""
        if reduced:
            x, y = self.end
            progress = 1.
        else:
            progress = t
            x = self.start[0] + (self.end[0] - self.start[0]) * t
            y = self.start[1] + (self.end[1] - self.start[1]) * t
        a, b = self.fade
        if a != b:
            # La cattura svanisce nella seconda metà, il pezzo ricomparso nella prima.
            window = (max(0., (t - .45) / .55) if a > b else min(1., t / .55)) if not reduced else t
            opacity = a + (b - a) * window
        else:
            opacity = a
        height = KNIGHT_LIFT * sin(pi * progress) if self.lift and not reduced else 0.
        if self.becomes is None or progress < .6:
            return [(self.piece, x, y, height, opacity)]
        blend = min(1., (progress - .6) / .4)
        return [(self.piece, x, y, height, opacity * (1 - blend)), (self.becomes, x, y, height, opacity * blend)]


@dataclass(frozen=True)
class Transition:
    tracks: tuple[Track, ...]
    hidden: frozenset[int]          # caselle della posizione finale disegnate dalle tracce
    move: chess.Move
    backward: bool = False


def _tracks_for(board_before: chess.Board, move: chess.Move, dropped: tuple[int, int] | None) -> list[Track]:
    """Tracce della mossa giocata su `board_before`; regole lette da python-chess, mai duplicate."""
    mover = board_before.piece_at(move.from_square)
    if mover is None:
        return []
    start = centre(move.to_square) if dropped == (move.from_square, move.to_square) else centre(move.from_square)
    becomes = chess.Piece(move.promotion, mover.color) if move.promotion else None
    tracks = [Track(mover, start, centre(move.to_square), move.to_square,
                    lift=mover.piece_type == chess.KNIGHT, becomes=becomes)]
    if board_before.is_castling(move):
        rank = chess.square_rank(move.from_square)
        kingside = board_before.is_kingside_castling(move)
        target = board_before.piece_at(move.to_square)
        if target is not None and target.piece_type == chess.ROOK and target.color == mover.color:
            rook_from = move.to_square      # notazione «re cattura torre» (Chess960)
        else:
            rook_from = chess.square(7 if kingside else 0, rank)
        king_to = chess.square(6 if kingside else 2, rank)
        rook_to = chess.square(5 if kingside else 3, rank)
        rook = board_before.piece_at(rook_from)
        tracks = [Track(mover, start if move.to_square == king_to else centre(move.from_square), centre(king_to),
                        king_to)]
        if rook is not None:
            tracks.append(Track(rook, centre(rook_from), centre(rook_to), rook_to))
        return tracks
    if board_before.is_en_passant(move):
        victim = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
        captured = board_before.piece_at(victim)
    else:
        victim, captured = move.to_square, board_before.piece_at(move.to_square)
    if captured is not None:
        tracks.insert(0, Track(captured, centre(victim), centre(victim), None, fade=(1., 0.), layer=0))
    return tracks


def _reverse(track: Track) -> Track:
    """Traccia percorsa all'indietro (navigazione dell'analisi)."""
    if track.square is None:      # pezzo catturato che ricompare
        square = chess.square(int(track.start[0]), int(track.start[1]))
        return Track(track.piece, track.start, track.start, square, fade=(0., 1.), layer=0)
    origin = chess.square(int(track.start[0]), int(track.start[1]))
    piece = track.becomes or track.piece
    return Track(piece, track.end, track.start, origin, lift=track.lift,
                 becomes=track.piece if track.becomes else None)


def plan(before: dict[int, chess.Piece], before_board: chess.Board | None,
         after: dict[int, chess.Piece], after_board: chess.Board | None,
         dropped: tuple[int, int] | None = None) -> Transition | None:
    """Transizione fra due posizioni mostrate, se differiscono esattamente di una mossa; altrimenti None.

    `before`/`after` sono i pezzi disegnati (per la simulazione: la scena del banco), `*_board` le posizioni
    scacchistiche con almeno l'ultima mossa nella pila. Se i pezzi mostrati non corrispondono alla mossa
    (per esempio durante un trasferimento del braccio simulato), nessuna animazione.
    """
    if before == after:
        return None
    if after_board is not None and after_board.move_stack:
        move = after_board.peek()
        previous = after_board.copy(stack=1)
        previous.pop()
        if previous.piece_map() == before and after_board.piece_map() == after:
            tracks = _tracks_for(previous, move, dropped)
            if tracks:
                return Transition(tuple(tracks), frozenset(t.square for t in tracks if t.square is not None), move)
    if before_board is not None and before_board.move_stack:
        move = before_board.peek()
        previous = before_board.copy(stack=1)
        previous.pop()
        if previous.piece_map() == after and before_board.piece_map() == before:
            tracks = [_reverse(t) for t in _tracks_for(previous, move, None)]
            if tracks:
                return Transition(tuple(tracks), frozenset(t.square for t in tracks if t.square is not None),
                                  move, backward=True)
    return None


@dataclass
class AnimationSettings:
    enabled: bool = True
    duration_ms: int = SPEEDS["normal"]
    captures: bool = True           # dissolvenza delle catture
    reduced_motion: bool = False    # nessuno spostamento: solo una dissolvenza breve

    def effective_ms(self, cap: int | None = None) -> int:
        if not self.enabled or self.duration_ms <= 0:
            return 0
        duration = REDUCED_MOTION_MS if self.reduced_motion else min(MAX_DURATION_MS, self.duration_ms)
        return min(duration, cap) if cap is not None else duration


@dataclass
class Frame:
    """Pezzi in movimento all'istante corrente, in coordinate di scacchiera."""
    moving: list[tuple[chess.Piece, float, float, float, float, int]] = field(default_factory=list)
    hidden: frozenset[int] = frozenset()


class Animator(QObject):
    """Avanzamento temporale di una sola transizione alla volta, senza attese nel thread grafico.

    Il tempo è misurato da Qt (QVariantAnimation): su un PC lento si disegnano meno fotogrammi, ma la durata resta
    quella scelta. `on_frame` richiede soltanto un ridisegno.
    """

    def __init__(self, parent: QObject, on_frame: Callable[[], None]):
        super().__init__(parent)
        self.settings = AnimationSettings()
        self.cap_ms: int | None = None      # limite per le partite veloci (online)
        self.transition: Transition | None = None
        self.progress = 1.
        self._on_frame = on_frame
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.)
        self._animation.setEndValue(1.)
        self._animation.valueChanged.connect(self._advance)
        self._animation.finished.connect(self._finished)
        self.started = 0      # contatori per le prove e i benchmark
        self.completed = 0
        self.interrupted = 0

    @property
    def duration_ms(self) -> int:
        return self.settings.duration_ms

    @duration_ms.setter
    def duration_ms(self, value: int) -> None:
        self.settings.duration_ms = max(0, min(MAX_DURATION_MS, int(value)))
        self.settings.enabled = self.settings.duration_ms > 0

    def running(self) -> bool:
        return self.transition is not None

    def start(self, transition: Transition | None) -> None:
        """Avvia la transizione; una transizione ancora in corso termina subito (nessuna coda)."""
        self.finish(interrupted=True)
        duration = self.settings.effective_ms(self.cap_ms)
        if transition is None or duration <= 0:
            return
        if not self.settings.captures:
            transition = Transition(tuple(t for t in transition.tracks if t.fade != (1., 0.)),
                                    transition.hidden, transition.move, transition.backward)
        self.transition = transition
        self.progress = 0.
        self.started += 1
        self._animation.setDuration(duration)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic if duration <= 120 or self.settings.reduced_motion
                                       else QEasingCurve.Type.InOutCubic)
        self._animation.start()

    def finish(self, *, interrupted: bool = False) -> None:
        """Conclude subito l'animazione: la scacchiera mostra la posizione autorevole."""
        if self.transition is None:
            return
        if interrupted:
            self.interrupted += 1
        self._animation.stop()
        self.transition = None
        self.progress = 1.
        self._on_frame()

    def frame(self) -> Frame:
        if self.transition is None:
            return Frame()
        reduced = self.settings.reduced_motion
        moving = []
        for track in sorted(self.transition.tracks, key=lambda item: item.layer):
            for piece, x, y, lift, opacity in track.at(self.progress, reduced=reduced):
                if opacity > .01:
                    moving.append((piece, x, y, lift, opacity, track.layer))
        return Frame(moving, self.transition.hidden)

    def _advance(self, value) -> None:
        if self.transition is not None:
            self.progress = float(value)
            self._on_frame()

    def _finished(self) -> None:
        if self.transition is not None:
            self.transition = None
            self.progress = 1.
            self.completed += 1
            self._on_frame()
