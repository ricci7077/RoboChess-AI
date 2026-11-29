"""Partita su scacchiera fisica, con movimenti eseguiti dall'utilizzatore."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

import chess

from .autonomy import RecognitionMode
from .game import Game
from .geometry import MotionProfile
from .inventory import InventoryError, PhysicalInventory, PromotionUnavailable, Transfer, move_candidates
from .optics import (OpticalReading, OpticalStability, OpticalState, StabilitySettings, changed_pixel_fractions,
                     keep_unchanged_squares, reveals_wood_at_source)
from .vision import ColorModel, Frame, VisionError, colors

PIECE_NAMES = ("pedone", "cavallo", "alfiere", "torre", "regina", "re")


class PhysicalPhase(StrEnum):
    SYNC = "Verifica della posizione confermata"
    HUMAN = "Attesa della mossa fisica del giocatore"
    ENGINE = "Attesa della mossa di Stockfish"
    REPLY = "Attesa della replica manuale di Stockfish"
    FINISHED = "Partita conclusa"


@dataclass(frozen=True)
class OpticalProposal:
    moves: tuple[chess.Move, ...]
    score: float
    conflicts: tuple[int, ...] = ()


def _after(board: chess.Board, move: chess.Move) -> dict[int, chess.Piece]:
    reference = board.copy(stack=False)
    reference.push(move)
    return reference.piece_map()


def _piece_text(piece: chess.Piece) -> str:
    color = "bianc" if piece.color else "ner"
    return f"{PIECE_NAMES[piece.piece_type-1]} {color}{'a' if piece.piece_type in (chess.ROOK,chess.QUEEN) else 'o'}"


class PhysicalGame:
    def __init__(self, game: Game, human: chess.Color, profile: MotionProfile,
                 stock: PhysicalInventory | None = None, *, mirror: bool = False):
        self.game = game
        self.human = human
        self.mirror = mirror
        self.profile = profile
        self.stock = stock or PhysicalInventory.initial(game.board, profile)
        self.stock.verify(game.board, profile)
        self.phase = PhysicalPhase.SYNC
        self.paused = False
        self.requested: chess.Move | None = None
        self.unavailable: PromotionUnavailable | None = None
        self.proposal: OpticalProposal | None = None
        self.confirmed_image: Frame | None = None
        self.proposal_image: Frame | None = None
        self.sync_conflict: tuple[int, ...] = ()
        self.last: chess.Move | None = None
        self.status = self.phase.value
        self.rapid_gate = OpticalStability()

    @property
    def board(self) -> chess.Board:
        return self.game.board

    def invalidate(self, reason: str, *, resync: bool = False) -> None:
        self.rapid_gate.reset()
        self.proposal = None
        self.proposal_image = None
        self.sync_conflict = ()
        if resync and not self.game.finished:
            self.phase = PhysicalPhase.SYNC
            self.confirmed_image = None
        self.status = reason

    def capture_square(self, move: chess.Move) -> int | None:
        if self.board.is_en_passant(move):
            return move.to_square + (-8 if self.board.turn else 8)
        return move.to_square if self.board.is_capture(move) else None

    def _movement(self, move: chess.Move) -> tuple[list[Transfer], PhysicalInventory]:
        # Riusa le identità e i trasferimenti logici. Nessun controllo cinematico qui.
        return next(move_candidates(self.board,move,self.stock,self.profile,choices=1))

    def request(self, move: chess.Move) -> None:
        if self.mirror or self.game.finished or self.board.turn == self.human or move not in self.board.legal_moves:
            raise VisionError("La risposta Stockfish non corrisponde al turno corrente.")
        self.requested = move
        self.unavailable = None
        try:
            self._movement(move)
        except PromotionUnavailable as exc:
            self.unavailable = exc
        if self.phase is not PhysicalPhase.SYNC:
            self.phase = PhysicalPhase.REPLY
        self.status = self.instructions()

    def instructions(self) -> str:
        move = self.requested
        if self.unavailable is not None:
            return str(self.unavailable)
        if move is None:
            return ""
        piece = self.board.piece_at(move.from_square)
        source, target = map(chess.square_name, (move.from_square, move.to_square))
        notes = [f"Stockfish · Sposta il pezzo ({_piece_text(piece)}) da {source} a {target}."]
        capture = self.capture_square(move)
        if capture is not None:
            notes.insert(0,f"Riponi {_piece_text(self.board.piece_at(capture))} da {chess.square_name(capture)} tra i catturati.")
        if self.board.is_castling(move):
            rank = source[1]
            corner, landing = ("h", "f") if self.board.is_kingside_castling(move) else ("a", "d")
            notes.append(f"Sposta anche la torre da {corner}{rank} a {landing}{rank}.")
        if move.promotion:
            name = _piece_text(chess.Piece(move.promotion,self.board.turn))
            notes.append(f"Ritira il pedone e colloca in {target} {name}, recuperato tra i pezzi catturati.")
        return " ".join(notes)

    def refine_reading(self, reading: OpticalReading, model: ColorModel) -> OpticalReading:
        if self.confirmed_image is None or self.phase is PhysicalPhase.SYNC or self.paused:
            return reading
        reading = keep_unchanged_squares(reading, self.confirmed_image, colors(self.board.piece_map()))
        sample = reading.assessment
        if (not self.mirror or self.phase is not PhysicalPhase.HUMAN or len(sample.uncertain) != 1
                or sample.occluded or reading.rectified.shape != self.confirmed_image.shape):
            return reading
        source = sample.uncertain[0]
        candidates = [move for move in self.board.legal_moves
                      if move.from_square == source and colors(_after(self.board, move)) == sample.pieces]
        if len(candidates) != 1 or not reveals_wood_at_source(
                reading, self.confirmed_image, model, source, candidates[0].to_square):
            return reading
        scores = tuple(.6 if square == source else score for square, score in enumerate(sample.scores))
        return replace(reading, assessment=replace(sample, uncertain=(), scores=scores))

    def observe(self, reading: OpticalReading, mode: RecognitionMode) -> chess.Move | None:
        self.proposal = None
        self.proposal_image = None
        self.sync_conflict = ()
        if self.game.finished:
            self.phase = PhysicalPhase.FINISHED
            self.status = self.game.status
            return None
        if self.paused:
            return None
        sample = reading.assessment.require_clear()
        before = self.board.piece_map()
        baseline = colors(before)
        if self.phase is PhysicalPhase.SYNC:
            difference = self._differences(baseline, sample)
            if difference:
                self.status = f"Ripristina la posizione confermata in {self._square_names(difference)}."
                return None
            self.sync_conflict = self._type_conflicts(before,reading,set(before))
            if self.sync_conflict:
                self.status = ("Posizione da verificare. Il tipo visivo differisce in "
                               f"{self._square_names(set(self.sync_conflict))}.")
            else:
                self.confirmed_image = reading.rectified
                self.complete_sync()
            return None
        if self.phase is PhysicalPhase.ENGINE:
            return None
        if self.unavailable:
            self.status = str(self.unavailable)
            return None
        if sample == baseline:
            mismatch = {square for square,kind in reading.types.items()
                        if square in before and before[square].piece_type != kind}
            self.status = (f"Tipo di pezzo da verificare in {self._square_names(mismatch)}."
                           if mismatch else self.phase.value)
            if not mismatch and self.confirmed_image is None:
                self.confirmed_image = reading.rectified
            return None
        expected = (self.requested,) if self.phase is PhysicalPhase.REPLY else self.board.legal_moves
        matches: dict[chess.Move,tuple[int,...]] = {}
        changed = self._differences(baseline, sample)
        for move in expected:
            if move.from_square not in changed:
                continue
            target = _after(self.board,move)
            if colors(target) == sample:
                matches[move] = self._type_conflicts(target,reading,changed)
        if not matches:
            if self.requested is not None:
                correction = self._differences(colors(_after(self.board,self.requested)),sample)
                detail = self._square_names(correction)
                self.status = f"Replica diversa da {self.requested.uci()}. Controlla {detail}."
            else:
                self.status = f"Nessuna mossa legale compatibile. Controlla {self._square_names(changed)}."
            return None
        supported = tuple(move for move,conflict in matches.items() if not conflict)
        options = supported or tuple(matches)
        move = options[0]
        conflicts = matches[move]
        score = min(reading.assessment.scores[square] for square in changed)
        # Le promozioni richiedono sempre la conferma del pezzo originale.
        threshold = .55 if mode is RecognitionMode.CONFIRM_UNCERTAIN else .36
        review = (len(options) > 1 or conflicts or move.promotion is not None or mode is RecognitionMode.MANUAL
                  or score < threshold)
        self.proposal = OpticalProposal(options, score, conflicts)
        self.proposal_image = reading.rectified
        if review:
            self.status = "Conferma la mossa · " + ", ".join(candidate.uci() for candidate in options)
            if conflicts:
                self.status += f" · Controlla il tipo in {self._square_names(set(conflicts))}."
            return None
        try:
            return self.confirm(move)
        except InventoryError as exc:
            self.status = str(exc)
            return None

    def observe_rapid_pair(self, reading: OpticalReading | None, mode: RecognitionMode,
                           timestamp: float, settings: StabilitySettings) -> tuple[chess.Move, ...]:
        if (not self.mirror or self.phase is not PhysicalPhase.HUMAN or self.paused
                or self.game.finished or self.proposal is not None or mode is not RecognitionMode.AUTO
                or reading is None or not reading.pixel_guarded or not reading.neural_support or self.confirmed_image is None
                or reading.assessment.uncertain or reading.assessment.occluded):
            self.rapid_gate.reset()
            return ()
        before = self.board.piece_map()
        after = reading.assessment.pieces
        changed = self._differences(colors(before), after)
        pair = self._quiet_pair(before, reading, changed) if changed == set(reading.neural_support) else ()
        if not pair:
            self.rapid_gate.reset()
            return ()
        recovery = replace(settings, seconds=min(settings.seconds, .25))
        if self.rapid_gate.settings != recovery:
            self.rapid_gate = OpticalStability(recovery)
        previous = self.rapid_gate.last_time
        if previous is not None and timestamp - previous > .55:
            self.rapid_gate.reset()
        if self.rapid_gate.update(reading, timestamp) is not OpticalState.STABLE:
            return ()
        if (changed_pixel_fractions(self.confirmed_image, reading.rectified, sorted(changed)) < .25).any():
            return ()
        return self._commit_quiet_pair(pair, reading.rectified)

    def _quiet_pair(self, before: dict[int, chess.Piece], reading: OpticalReading,
                    changed: set[int]) -> tuple[chess.Move, ...]:
        after = reading.assessment.pieces
        if len(changed) != 4 or len(reading.assessment.scores) != 64:
            return ()
        trial = self.board.copy()
        moves = []
        for color in (self.board.turn, not self.board.turn):
            origins = [square for square in changed if square in before and before[square].color == color
                       and square not in after]
            destinations = [square for square in changed if square not in before and after.get(square) == color]
            if len(origins) != 1 or len(destinations) != 1:
                return ()
            source, target = origins[0], destinations[0]
            if (reading.types.get(target) != before[source].piece_type
                    or min(reading.assessment.scores[source], reading.assessment.scores[target]) < .75):
                return ()
            move = chess.Move(source, target)
            if (move not in trial.legal_moves or trial.is_capture(move)
                    or trial.is_castling(move) or trial.is_game_over()):
                return ()
            trial.push(move)
            moves.append(move)
        return tuple(moves) if colors(trial.piece_map()) == after else ()

    def _commit_quiet_pair(self, moves: tuple[chess.Move, ...], image: Frame) -> tuple[chess.Move, ...]:
        trial, stock = self.board.copy(), self.stock
        try:
            for move in moves:
                _, stock = next(move_candidates(trial, move, stock, self.profile, choices=1))
                trial.push(move)
        except (InventoryError, StopIteration):
            return ()
        for move in moves:
            self.game.commit(move)
        self.stock = stock
        self.last = moves[-1]
        self.confirmed_image = image
        self.rapid_gate.reset()
        self.phase = PhysicalPhase.FINISHED if self.game.finished else PhysicalPhase.HUMAN
        self.status = self.game.status if self.game.finished else self.phase.value
        return moves

    def complete_sync(self, *, verified_types: bool = False) -> None:
        if self.phase is not PhysicalPhase.SYNC or self.paused or self.sync_conflict and not verified_types:
            raise VisionError("Serve un riscontro della posizione confermata.")
        self.sync_conflict = ()
        self.phase = (PhysicalPhase.HUMAN if self.mirror or self.board.turn == self.human else
                      PhysicalPhase.REPLY if self.requested else PhysicalPhase.ENGINE)
        self.status = self.phase.value

    def confirm(self, move: chess.Move, *, verified_types: bool = False) -> chess.Move:
        if self.paused or self.proposal is None or move not in self.proposal.moves:
            raise VisionError("Attendi una proposta ottica stabile e compatibile.")
        if self.requested is not None and move != self.requested:
            raise VisionError("Conferma soltanto la risposta richiesta da Stockfish.")
        if self.proposal.conflicts and not verified_types:
            raise VisionError("Controlla sulla scacchiera il tipo di pezzo richiesto prima di confermare.")
        try:
            _, stock = self._movement(move)
        except PromotionUnavailable as exc:
            self.status = str(exc)
            raise
        self.game.commit(move)
        self.rapid_gate.reset()
        self.stock = stock
        self.last = move
        self.requested = None
        self.unavailable = None
        self.proposal = None
        self.confirmed_image, self.proposal_image = self.proposal_image, None
        self.phase = (PhysicalPhase.FINISHED if self.game.finished else
                      PhysicalPhase.HUMAN if self.mirror or self.board.turn == self.human else PhysicalPhase.ENGINE)
        self.status = self.phase.value
        return move

    @staticmethod
    def _differences(before: dict[int, bool], after: dict[int, bool]) -> set[int]:
        return {square for square in before.keys() | after.keys() if before.get(square) != after.get(square)}

    @staticmethod
    def _square_names(squares: set[int]) -> str:
        return ", ".join(map(chess.square_name, sorted(squares)))

    @staticmethod
    def _type_conflicts(expected: dict[int,chess.Piece], reading: OpticalReading,
                        squares: set[int]) -> tuple[int,...]:
        return tuple(sorted(square for square in squares & reading.types.keys() & expected.keys()
                            if expected[square].piece_type != reading.types[square]))
