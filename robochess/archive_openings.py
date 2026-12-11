"""Riconoscimento delle aperture per posizione, con il dataset ECO CC0 di lichess-org/chess-openings.

La ricerca confronta le posizioni (EPD) raggiunte dalla partita: riconosce anche le trasposizioni.
Si sceglie la posizione catalogata più profonda. Senza corrispondenze l'apertura resta non identificata.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import gzip
from pathlib import Path
from threading import Lock

import chess


DATASET = Path(__file__).with_name("data") / "eco_openings.tsv.gz"
UNIDENTIFIED = "Apertura non identificata"
SOURCE_LABELS = {"platform": "Dati della piattaforma", "eco_dataset": "Dataset ECO (posizione)",
                 None: "Non identificata"}


@dataclass(frozen=True)
class Opening:
    eco: str
    name: str
    ply: int

    @property
    def family(self) -> str:
        return family_of(self.name)

    @property
    def variation(self) -> str | None:
        return variation_of(self.name)


def family_of(name: str) -> str:
    return name.split(":", 1)[0].strip()


def variation_of(name: str) -> str | None:
    parts = name.split(":", 1)
    return parts[1].strip() or None if len(parts) == 2 else None


def position_key(board: chess.Board) -> tuple:
    """Stessa equivalenza dell'EPD (pezzi, tratto, arrocchi, en passant legale) senza costruire testo."""
    return (board.pawns, board.knights, board.bishops, board.rooks, board.queens, board.kings,
            board.occupied_co[chess.WHITE], board.turn, board.clean_castling_rights(),
            board.ep_square if board.ep_square is not None and board.has_legal_en_passant() else None)


class OpeningBook:
    def __init__(self, entries: dict[str, Opening]):
        self.entries = entries
        self.max_ply = max((opening.ply for opening in entries.values()), default=0)
        self.positions = {position_key(chess.Board(epd + " 0 1")): opening for epd, opening in entries.items()}

    @classmethod
    def load(cls, path: Path = DATASET) -> OpeningBook:
        entries: dict[str, Opening] = {}
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            header = stream.readline().rstrip("\n").split("\t")
            if header[:4] != ["eco", "name", "epd", "ply"]:
                raise ValueError("Dataset ECO non riconosciuto.")
            for line in stream:
                eco, name, epd, ply, *_ = line.rstrip("\n").split("\t")
                opening = Opening(eco, name, int(ply))
                current = entries.get(epd)
                # Posizione con più nomi: il percorso più breve, poi l'ordine del dataset.
                if current is None or opening.ply < current.ply:
                    entries[epd] = opening
        return cls(entries)

    def classify(self, initial_fen: str | None, moves) -> tuple[Opening, int] | None:
        """Apertura della posizione catalogata più profonda raggiunta e semimossa in cui è raggiunta."""
        try:
            board = chess.Board(initial_fen or chess.STARTING_FEN)
        except ValueError:
            return None
        found = None
        positions = self.positions
        if opening := positions.get(position_key(board)):
            found = (opening, 0)
        limit = self.max_ply + 8
        for index, uci in enumerate(moves[:limit], start=1):
            try:
                board.push_uci(uci)
            except ValueError:
                break
            if opening := positions.get(position_key(board)):
                found = (opening, index)
        return found

    def classify_epd(self, initial_fen: str | None, moves) -> tuple[Opening, int] | None:
        """Versione di riferimento basata sull'EPD, usata dalle prove di equivalenza."""
        try:
            board = chess.Board(initial_fen or chess.STARTING_FEN)
        except ValueError:
            return None
        found = (self.entries[board.epd()], 0) if board.epd() in self.entries else None
        for index, uci in enumerate(moves[:self.max_ply + 8], start=1):
            try:
                board.push_uci(uci)
            except ValueError:
                break
            if board.epd() in self.entries:
                found = (self.entries[board.epd()], index)
        return found


_lock = Lock()


@lru_cache(maxsize=1)
def _book() -> OpeningBook:
    return OpeningBook.load()


def book() -> OpeningBook:
    with _lock:
        return _book()
