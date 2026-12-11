"""Stato autorevole della partita digitale e dati condivisi tra i provider."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from io import StringIO
import re
from time import monotonic

import chess
import chess.pgn

from .coach_explain import italian_san

class Provider(StrEnum):
    LICHESS = "Lichess.org"
    CHESS_COM = "Chess.com"
    ONLINE_MOCK = "Online mock"


class OnlineError(ValueError):
    pass


def username_part(value):
    value = value.strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", value):
        raise OnlineError("Inserisci uno username valido.")
    return value


def game_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9]{8}", value):
        raise OnlineError("Identificativo partita non valido.")
    return value


PRESETS = ((10, 5), (15, 10), (20, 10), (30, 0), (30, 20), (60, 0))
ACTIVE = {"created", "started"}
FINISH_LABELS = {
    "aborted": "Annullata", "mate": "Scacco matto", "resign": "Abbandono",
    "stalemate": "Stallo", "timeout": "Tempo esaurito", "draw": "Patta",
    "outoftime": "Tempo esaurito", "cheat": "Decisione Fair Play", "noStart": "Partita non iniziata",
    "unknownFinish": "Conclusa", "insufficientMaterialClaim": "Materiale insufficiente",
    "variantEnd": "Conclusa",
}


@dataclass(frozen=True)
class TimeControl:
    minutes: int = 15
    increment: int = 10
    color: str = "random"
    rated: bool = False

    def fields(self, *, direct=False):
        if (type(self.minutes) is not int or type(self.increment) is not int
                or not 1 <= self.minutes <= 180 or not 0 <= self.increment <= 60
                or self.color not in ("random", "white", "black")):
            raise OnlineError("Impostazioni dell’orologio o del colore non valide.")
        expected = 60 * self.minutes + 40 * self.increment
        if expected < (180 if direct else 480):
            raise OnlineError("Scegli Rapid o Classical. Blitz disponibile solo per le sfide dirette.")
        fields = {"variant": "standard", "rated": str(self.rated).lower(), "color": self.color}
        if direct:
            return {**fields, "clock.limit": 60 * self.minutes, "clock.increment": self.increment}
        return {**fields, "time": self.minutes, "increment": self.increment}


@dataclass(frozen=True)
class Player:
    name: str
    rating: int | None

    @classmethod
    def from_record(cls, record):
        name = record.get("name") or record.get("id")
        if not name and "aiLevel" in record:
            name = f"Livello {record['aiLevel']}"
        return cls(name or "Anonimo", record.get("rating"))

    @property
    def label(self):
        return self.name if self.rating is None else f"{self.name} ({self.rating})"


class OnlineGame:
    def __init__(self, record, user_id, *, now=None):
        self.id = game_id(record["id"])
        if record["variant"]["key"] != "standard":
            raise OnlineError("RoboChess supporta soltanto gli scacchi standard online.")
        players = (record["black"], record["white"])
        colors = [color for color in chess.COLORS if players[color].get("id", "").casefold() == user_id.casefold()]
        if len(colors) != 1:
            raise OnlineError("L’account collegato non appartiene alla partita.")
        self.color = colors[0]
        self.players = tuple(Player.from_record(player) for player in players)
        self.speed = record["speed"]
        # Metadati passivi per l'archivio, come forniti dal server; nessun valore è dedotto.
        self.rated = record.get("rated") if type(record.get("rated")) is bool else None
        self.clock = record.get("clock") if isinstance(record.get("clock"), dict) else None
        self.created_at = record.get("createdAt") if type(record.get("createdAt")) is int else None
        fen = record.get("initialFen")
        self.initial_fen = chess.STARTING_FEN if fen == "startpos" else fen
        if not isinstance(self.initial_fen, str):
            raise OnlineError("Posizione iniziale assente.")
        self.connected = False
        self.update(record["state"], now=now)

    def update(self, record, *, now=None):
        status = record["status"]
        if status not in ACTIVE and status not in FINISH_LABELS:
            raise OnlineError("Stato della partita sconosciuto.")
        winner = record.get("winner")
        if winner not in ("white", "black", None):
            raise OnlineError("Risultato della partita non valido.")
        board = chess.Board(self.initial_fen)
        if not board.is_valid():
            raise OnlineError("Posizione iniziale non valida.")
        notation = []
        for move in record["moves"].split():
            move = board.parse_uci(move)
            if not move:
                raise OnlineError("Il server ha restituito una mossa nulla.")
            mark = "." if board.turn else "…"
            notation.append(f"{board.fullmove_number}{mark} {italian_san(board, move)}")
            board.push(move)
        clocks = tuple(record.get(key) for key in ("btime", "wtime"))
        if any(value is not None and (type(value) is not int or value < 0) for value in clocks):
            raise OnlineError("Orologio del server non valido.")
        self.board = board
        self.moves = tuple(move.uci() for move in board.move_stack)
        self.notation = tuple(notation)
        self.clocks = clocks
        self.clock_sample = monotonic() if now is None else now
        self.status = status
        self.winner = winner
        self.draw_offers = bool(record.get("bdraw")), bool(record.get("wdraw"))
        expiration = record.get("expiration")
        idle = expiration.get("idleMillis") if isinstance(expiration, dict) else None
        limit = expiration.get("millisToMove") if isinstance(expiration, dict) else None
        self.opening_budget = (max(0, limit - idle)
                               if type(idle) is int and type(limit) is int and min(idle, limit) >= 0 else None)
        self.connected = True

    @property
    def finished(self):
        return self.status in FINISH_LABELS

    @property
    def result(self):
        if not self.finished:
            return ""
        if self.winner:
            score = "1–0" if self.winner == "white" else "0–1"
        elif self.status in ("draw", "stalemate", "insufficientMaterialClaim", "outoftime", "timeout"):
            score = "½–½"
        else:
            score = ""
        return " · ".join(filter(None, (score, FINISH_LABELS[self.status])))

    def _elapsed_ms(self, now):
        elapsed = (monotonic() if now is None else now) - self.clock_sample
        return max(0, round(elapsed * 1000))

    def first_move_ms(self, *, now=None):
        if self.connected and self.status == "started" and len(self.moves) < 2 and self.opening_budget is not None:
            return max(0, self.opening_budget - self._elapsed_ms(now))
        return None

    def clock_ms(self, color, *, now=None):
        value = self.clocks[color]
        if (value is not None and self.connected and self.status == "started" and self.opening_budget is None
                and len(self.moves) >= 2 and self.board.turn == color and self.speed != "correspondence"):
            return max(0, value - self._elapsed_ms(now))
        return value

    def clock_label(self, color):
        value = self.clock_ms(color)
        if value is None:
            return "—"
        minutes, seconds = divmod((value + 999) // 1000, 60)
        return f"{minutes:02d}:{seconds:02d}"

    def disconnect(self):
        self.clocks = tuple(self.clock_ms(color) for color in (chess.BLACK, chess.WHITE))
        self.connected = False


@dataclass(frozen=True)
class HistoryGame:
    pgn: str
    white: str
    black: str
    date: str
    result: str

    @property
    def label(self):
        return f"{self.date}  ·  {self.white} — {self.black}  ·  {self.result}"

    def board(self):
        game = chess.pgn.read_game(StringIO(self.pgn))
        return game.end().board()


class _HistoryBuilder(chess.pgn.GameBuilder):
    def begin_game(self):
        super().begin_game()
        self.result_token = None

    def visit_result(self, result):
        self.result_token = result
        super().visit_result(result)

    def end_game(self):
        if self.result_token != self.game.headers.get("Result"):
            self.game.errors.append(ValueError("Risultato PGN assente o discordante."))

    def handle_error(self, error):
        self.game.errors.append(error)


def read_history(text):
    source = StringIO(text)
    entries = []
    while (game := chess.pgn.read_game(source, Visitor=_HistoryBuilder)) is not None:
        result = game.headers.get("Result")
        if (game.errors or result not in ("1-0", "0-1", "1/2-1/2")
                or not game.board().is_valid() or type(game.board()) is not chess.Board
                or game.board().chess960 or not game.variations):
            continue
        entries.append(HistoryGame(
            game.accept(chess.pgn.StringExporter(headers=True, comments=False, variations=False)) + "\n",
            game.headers.get("White", "?"), game.headers.get("Black", "?"),
            game.headers.get("UTCDate", game.headers.get("Date", "?")), result,
        ))
    return entries
