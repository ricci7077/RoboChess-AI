"""Orologio chess e preferenze locali della postazione desktop."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, isfinite
from time import monotonic

import chess


@dataclass
class ChessClock:
    initial: int = 0
    remaining: list[float] = field(default_factory=lambda: [0.,0.])
    timestamp: float | None = None
    increment: int = 0
    turn: chess.Color | None = None

    @classmethod
    def from_settings(cls, settings: dict) -> ChessClock:
        initial = settings.get("clock",0)
        if type(initial) is not int or not 0 <= initial <= 10800:
            raise ValueError("Tempo iniziale non valido.")
        increment = settings.get("increment",0)
        if type(increment) is not int or not 0 <= increment <= 180 or (increment and not initial):
            raise ValueError("Incremento non valido.")
        times = settings.get("remaining",[initial,initial])
        # Con l'incremento il tempo residuo può superare quello iniziale.
        ceiling = initial if not increment else initial + 600 * increment
        if type(times) is not list or len(times) != 2 or not all(
            type(t) in (int,float) and 0 <= t <= ceiling and isfinite(t) for t in times
        ):
            raise ValueError("Tempo residuo non valido.")
        return cls(initial,list(times),increment=increment)

    def update(self, turn: chess.Color, running: bool, now: float | None = None) -> bool:
        if not self.initial:
            return False
        now = monotonic() if now is None else now
        if self.increment and self.turn is not None and turn != self.turn and self.remaining[self.turn] > 0:
            # Il turno è passato: chi ha appena mosso riceve l'incremento (Fischer).
            self.remaining[self.turn] += self.increment
        self.turn = turn
        if running and self.timestamp is not None:
            self.remaining[turn] = max(0.,self.remaining[turn]-max(0., now-self.timestamp))
        self.timestamp = now if running else None
        return running and self.remaining[turn] == 0.

    def label(self, turn: chess.Color) -> str:
        minutes,seconds = divmod(ceil(self.remaining[turn]),60)
        return f"{minutes:02}:{seconds:02}" if self.initial else "—:—"


def archived_color(settings: dict) -> chess.Color | None:
    color = settings.get("human",chess.WHITE)
    if color is not None and type(color) is not bool:
        raise ValueError("Colore del giocatore archiviato non valido.")
    return color
