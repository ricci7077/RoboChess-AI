"""Identità e ubicazione dei soli pezzi originali, indipendenti dal motore."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from enum import StrEnum
from heapq import heappop, heappush
from itertools import count
from math import dist

import chess

from .geometry import MotionError, MotionProfile

ORIGINALS = {chess.square_name(square):piece for square,piece in chess.Board().piece_map().items()}
GRIP = "@pinza"
PROMOTABLE = (chess.QUEEN,chess.ROOK,chess.BISHOP,chess.KNIGHT)


class PieceState(StrEnum):
    BOARD = "Sulla scacchiera"
    STORED = "Catturato nel deposito"
    RETIRED = "Pedone ritirato"
    TRANSIT = "In movimentazione"
    UNCERTAIN = "Posizione incerta"


class InventoryError(MotionError):
    """La scena non rappresenta un insieme fisico coerente."""


class PromotionUnavailable(InventoryError):
    def __init__(self, move: chess.Move, alternatives: tuple[chess.Move,...]):
        self.move = move
        self.alternatives = alternatives
        options = ", ".join(candidate.uci() for candidate in alternatives) or "nessuna"
        super().__init__(f"La promozione {move.uci()} è legale ma manca il pezzo originale catturato "
                         f"del colore e tipo richiesti. Alternative presenti nel deposito: {options}. "
                         "La modalità digitale consente la mossa secondo le regole.")


@dataclass(frozen=True)
class PhysicalPiece:
    identity: str
    site: str
    state: PieceState

    @property
    def piece(self) -> chess.Piece:
        return ORIGINALS[self.identity]

    @property
    def promotable(self) -> bool:
        return self.state is PieceState.STORED and self.piece.piece_type in PROMOTABLE

    def dimensions(self, profile: MotionProfile) -> tuple[float,float,float]:
        i = self.piece.piece_type-1
        return profile.heights[i], 2*profile.radii[i], profile.grip_heights[i]


@dataclass(frozen=True)
class Transfer:
    source: str
    target: str
    state: PieceState


@dataclass(frozen=True)
class PhysicalInventory:
    records: tuple[PhysicalPiece,...]

    def __post_init__(self) -> None:
        if (len(self.records) != 32 or {record.identity for record in self.records} != ORIGINALS.keys()
                or len({record.site for record in self.records}) != 32):
            raise InventoryError("L'inventario deve contenere 32 identità e ubicazioni uniche.")
        for record in self.records:
            site, state = record.site, record.state
            if (site == GRIP and state not in (PieceState.TRANSIT,PieceState.UNCERTAIN)
                    or state is PieceState.TRANSIT and site != GRIP
                    or state is PieceState.BOARD and site not in chess.SQUARE_NAMES
                    or state in (PieceState.STORED,PieceState.RETIRED) and (
                        not site.startswith("C") or record.piece.piece_type == chess.KING)
                    or state is PieceState.RETIRED and record.piece.piece_type != chess.PAWN):
                raise InventoryError(f"Stato incoerente per il pezzo {record.identity}.")

    @classmethod
    def initial(cls, board: chess.Board, profile: MotionProfile) -> PhysicalInventory:
        """Per un FEN di scena assegna i pezzi originali mancanti ai depositi."""
        pieces = {chess.square_name(square):piece for square,piece in board.piece_map().items()}
        placed = {site:site for site,piece in pieces.items() if ORIGINALS.get(site) == piece}
        fixed_sites = set(placed)
        available = set(ORIGINALS) - fixed_sites
        for site,piece in pieces.items():
            if site in fixed_sites:
                continue
            identity = next((key for key in sorted(available) if ORIGINALS[key] == piece),None)
            if identity is None:
                raise InventoryError("Questa posizione richiede più pezzi di quelli originali. Usa la modalità digitale.")
            placed[identity] = site
            available.remove(identity)
        slots = sorted(profile.deposit_sites,
                       key=lambda site:(dist(profile.site_xyz(site),profile.arm_origin),int(site[1:])),reverse=True)
        if len(available) > len(slots):
            raise InventoryError("Posti di deposito insufficienti per configurare il FEN con 32 pezzi.")
        records = [PhysicalPiece(identity,site,PieceState.BOARD) for identity,site in placed.items()]
        for identity in sorted(available):
            permitted = profile.deposit_sites_for_color(ORIGINALS[identity].color)
            site = next((slot for slot in slots if slot in permitted), None)
            if site is None:
                raise InventoryError("Posti insufficienti nel deposito del colore corrispondente.")
            slots.remove(site)
            records.append(PhysicalPiece(identity,site,PieceState.STORED))
        result = cls(tuple(sorted(records,key=lambda item:item.identity)))
        result.verify(board,profile)
        return result

    @property
    def occupancy(self) -> dict[str,chess.Piece]:
        return {record.site:record.piece for record in self.records if record.site != GRIP}

    @property
    def board_view(self) -> dict[int,chess.Piece]:
        return {chess.parse_square(record.site):record.piece for record in self.records
                if record.site in chess.SQUARE_NAMES}

    @property
    def held(self) -> PhysicalPiece | None:
        return self.at(GRIP)

    def at(self, site: str) -> PhysicalPiece | None:
        return next((record for record in self.records if record.site == site),None)

    def verify(self, board: chess.Board, profile: MotionProfile) -> None:
        if self.board_view != board.piece_map() or self.held or any(
            record.state is PieceState.UNCERTAIN or
            record.site not in chess.SQUARE_NAMES and record.site not in profile.deposit_sites_for_color(record.piece.color)
            for record in self.records
        ):
            raise InventoryError("La scena dell'inventario non coincide con la partita o il profilo dei depositi.")

    def move(self, source: str, target: str, state: PieceState) -> PhysicalInventory:
        record = self.at(source)
        if record is None or self.at(target) is not None:
            raise InventoryError(f"Trasferimento incoerente da {source} a {target}.")
        return PhysicalInventory(tuple(replace(item,site=target,state=state) if item is record else item
                                       for item in self.records))

    def mark_uncertain(self, sites: set[str]) -> PhysicalInventory:
        return PhysicalInventory(tuple(
            replace(record,state=PieceState.UNCERTAIN) if record.site in sites else record
            for record in self.records
        ))

    def dump(self) -> list[dict[str,str]]:
        return [{"id":r.identity,"site":r.site,"state":r.state.value} for r in self.records]

    @classmethod
    def load(cls, value: object, board: chess.Board, profile: MotionProfile) -> PhysicalInventory:
        try:
            if not isinstance(value,list):
                raise ValueError()
            records = tuple(PhysicalPiece(row["id"],row["site"],PieceState(row["state"])) for row in value)
            if any(type(row.identity) is not str or type(row.site) is not str for row in records):
                raise ValueError()
            result = cls(tuple(sorted(records,key=lambda item:item.identity)))
            result.verify(board,profile)
            return result
        except (TypeError,ValueError,KeyError) as exc:
            raise InventoryError("Inventario archiviato non valido per la partita o i depositi.") from exc


def alternatives(board: chess.Board, move: chess.Move, records: PhysicalInventory) -> tuple[chess.Move,...]:
    return tuple(sorted((candidate for candidate in board.legal_moves if candidate.from_square == move.from_square
                         and candidate.to_square == move.to_square and candidate.promotion and any(
                             record.promotable and record.piece == chess.Piece(candidate.promotion,board.turn)
                             for record in records.records)),key=lambda candidate:candidate.uci()))


def move_candidates(board: chess.Board, move: chess.Move, stock: PhysicalInventory, profile: MotionProfile,
                    *, choices: int = 4) -> Iterator[tuple[list[Transfer],PhysicalInventory]]:
    stock.verify(board,profile)
    if move not in board.legal_moves or board.chess960 or not board.is_valid():
        raise InventoryError("Occorre una mossa legale di scacchi standard.")
    source,target = chess.square_name(move.from_square),chess.square_name(move.to_square)
    selected = chess.Piece(move.promotion,board.turn) if move.promotion else None
    if selected is not None and not any(r.promotable and r.piece == selected for r in stock.records):
        raise PromotionUnavailable(move,alternatives(board,move,stock))
    capture = None
    if board.is_capture(move):
        square = move.to_square
        if board.is_en_passant(move):
            square += -8 if board.turn == chess.WHITE else 8
        capture = chess.square_name(square)
    operations = []
    if capture is not None:
        operations.append((capture,None,PieceState.STORED))
    if selected is not None:
        operations += [(source,None,PieceState.RETIRED),(None,target,PieceState.BOARD)]
    else:
        operations.append((source,target,PieceState.BOARD))
    if board.is_castling(move):
        rank = source[1]
        side,destination = ("h","f") if board.is_kingside_castling(move) else ("a","d")
        operations.append((side+rank,destination+rank,PieceState.BOARD))

    def pairs_for(index: int, ledger: PhysicalInventory) -> list[tuple[str,str]]:
        src,dst,state = operations[index]
        if dst is None:
            origin = profile.site_xyz(src)
            free = (site for site in profile.deposit_sites_for_color(ledger.at(src).piece.color)
                    if ledger.at(site) is None)
            targets = sorted(free,key=lambda site:(dist(profile.site_xyz(site),profile.arm_origin)
                                                   + .25*dist(profile.site_xyz(site),origin),int(site[1:])))
            if not targets:
                raise InventoryError("Deposito esaurito prima dell'inizio della movimentazione.")
            pairs = [(src,site) for site in targets[:choices]]
        elif src is None:
            sites = [r.site for r in ledger.records if r.promotable and r.piece == selected]
            pairs = [(site,dst) for site in sorted(sites,key=lambda site:dist(profile.site_xyz(site),profile.site_xyz(dst)))]
        else:
            pairs = [(src,dst)]
        return pairs

    expected = board.copy(stack=False)
    expected.push(move)
    order = count()
    queue = [(0,next(order),[],stock)]
    while queue:
        cost,_,route,ledger = heappop(queue)
        index = len(route)
        if index == len(operations):
            ledger.verify(expected,profile)
            yield route,ledger
            continue
        state = operations[index][2]
        for rank,(begin,end) in enumerate(pairs_for(index,ledger)):
            candidate = [*route,Transfer(begin,end,state)]
            heappush(queue,(cost+rank,next(order),candidate,ledger.move(begin,end,state)))
