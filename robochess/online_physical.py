"""Conferma ottica per il gioco umano tramite Lichess Board API."""
from __future__ import annotations

from enum import StrEnum

import chess

from .coach_explain import italian_san
from .inventory import InventoryError, PhysicalInventory, PromotionUnavailable, move_candidates
from .online import OnlineError
from .optics import changed_pixel_fractions
from .robotics.hybrid import nominal_profile
from .voice import spoken_move


class PhysicalOnlinePhase(StrEnum):
    PREPARE = "Prepara la scacchiera"
    INITIAL = "Verifica la posizione iniziale"
    USER = "Tocca a te"
    RECOGNIZING = "Riconoscimento in corso"
    CONFIRM = "Mossa rilevata"
    PENDING = "Conferma Lichess in corso"
    OPPONENT = "Turno dell’avversario"
    REPLICA = "Riproduci la mossa dell’avversario"
    VERIFY = "Verifica la posizione fisica"
    OFFLINE = "Connessione interrotta"
    UNAVAILABLE = "Promozione o posizione non disponibile con i pezzi originali"
    FINISHED = "Partita terminata"


def observed_position(reading):
    colors = reading.assessment.pieces
    if (reading.assessment.uncertain or reading.assessment.occluded
            or colors.keys() != reading.types.keys()
            or any(kind not in chess.PIECE_TYPES for kind in reading.types.values())):
        return None
    return {square: chess.Piece(reading.types[square], color) for square, color in colors.items()}


def visible_move(board, move):
    source, target = chess.square_name(move.from_square), chess.square_name(move.to_square)
    return f"{italian_san(board, move)} · {source} → {target}"


class PhysicalOnline:
    MAX_AGE = 5.

    def __init__(self):
        self.phase = PhysicalOnlinePhase.PREPARE
        self.detail = ""
        self.notice = ""
        self.confirmed_move = None
        self.game_id = None
        self.seen = ()
        self.profile = nominal_profile()
        self.board = chess.Board()
        self.stock = PhysicalInventory.initial(self.board, self.profile)
        self.color = chess.WHITE
        self.synced = False
        self.synced_image = None
        self.replica = ""
        self.last_received = ""
        self.proposal = None
        self.observed_at = None
        self.submitted = None
        self.unavailable = ""
        self.connected = False

    def show(self, phase, detail=""):
        self.phase, self.detail = phase, detail

    def update_server(self, game, pending):
        if game is None:
            if self.game_id:
                self.disconnected()
            return
        if game.id != self.game_id:
            self.__init__()
            self.game_id, self.color = game.id, game.color
            if game.initial_fen != chess.STARTING_FEN:
                self.unavailable = "Usa la modalità digitale per questa posizione iniziale."
        if not game.connected and not game.finished:
            self.disconnected()
            return
        self.connected = not game.finished
        if self.submitted and not pending:
            before, uci = self.submitted
            if game.moves[:len(before) + 1] == (*before, uci):
                self.confirmed_move = (*before, uci)
                self.notice = "Mossa confermata da Lichess."
            else:
                self.synced = False
                self.notice = "Mossa non confermata. Ripristina la posizione mostrata sulla scacchiera digitale."
            self.submitted = None
        if game.finished:
            if game.moves and game.moves != self.seen:
                before = game.board.copy()
                move = before.pop()
                if before.turn != game.color:
                    self.last_received = visible_move(before, move)
            self.invalidate()
            self.show(PhysicalOnlinePhase.FINISHED)
            return
        if game.moves != self.seen and not self.unavailable:
            self.update_position(game.moves)
        if self.unavailable:
            self.show(PhysicalOnlinePhase.UNAVAILABLE, self.unavailable)
        elif pending or self.submitted:
            self.show(PhysicalOnlinePhase.PENDING, "Attendi la risposta di Lichess prima di toccare i pezzi.")
        elif not self.synced:
            if self.replica:
                self.show(PhysicalOnlinePhase.REPLICA, self.replica)
            elif self.seen:
                self.show(PhysicalOnlinePhase.VERIFY, self.notice or "Riproduci la posizione digitale.")
            else:
                self.show(PhysicalOnlinePhase.INITIAL, "Disponi i 32 pezzi e attendi la verifica.")
        elif self.board.turn != self.color:
            self.show(PhysicalOnlinePhase.OPPONENT, self.notice)
        elif self.phase not in (PhysicalOnlinePhase.RECOGNIZING, PhysicalOnlinePhase.CONFIRM):
            self.show(PhysicalOnlinePhase.USER, "Esegui la tua mossa sulla scacchiera fisica.")

    def update_position(self, moves):
        prefix = moves[:len(self.seen)] == self.seen
        if not prefix:
            self.board = chess.Board()
            self.stock = PhysicalInventory.initial(self.board, self.profile)
            self.seen = ()
        new_moves = moves[len(self.seen):]
        self.replica = ""
        self.invalidate()
        self.synced = False
        try:
            for uci in new_moves:
                move = self.board.parse_uci(uci)
                if self.board.turn != self.color and prefix:
                    self.replica = spoken_move(self.board, move)
                    self.last_received = visible_move(self.board, move)
                _, self.stock = next(move_candidates(self.board, move, self.stock, self.profile, choices=1))
                self.board.push(move)
        except PromotionUnavailable:
            self.unavailable = "La promozione confermata richiede un pezzo originale dello stesso colore già catturato."
        except (InventoryError, StopIteration, ValueError):
            self.unavailable = "L’inventario non corrisponde alla partita. Continua in digitale."
        self.seen = moves
        if len(new_moves) > 1:
            self.replica = ""  # Mostra l'intera posizione quando ci sono più semimosse da recuperare.

    def invalidate(self):
        self.proposal = None
        self.observed_at = None

    def disconnected(self):
        self.connected = self.synced = False
        self.invalidate()
        self.show(PhysicalOnlinePhase.OFFLINE, "Il tempo Lichess continua. Attendi e verifica la posizione al ripristino.")

    def capture(self, reading, timestamp, *, unstable=False):
        self.invalidate()
        if (not self.connected or self.submitted or self.unavailable
                or self.phase in (PhysicalOnlinePhase.FINISHED, PhysicalOnlinePhase.PENDING)):
            return
        if reading is None:
            if not unstable:
                self.synced = False
                self.show(PhysicalOnlinePhase.VERIFY, "Controlla la webcam, l’orientamento e l’intera posizione.")
            elif self.synced and self.board.turn == self.color:
                self.show(PhysicalOnlinePhase.RECOGNIZING, "Libera la visuale e lascia fermi i pezzi.")
            return
        observed = observed_position(reading)
        if observed is None:
            self.show(PhysicalOnlinePhase.RECOGNIZING,
                      "Uno o più pezzi sono incerti. Controlla l’inquadratura e ripeti l’acquisizione.")
            return
        exact = observed == self.board.piece_map()
        if exact:
            if not self.synced:
                self.notice = "Scacchiera sincronizzata."
            self.synced, self.replica = True, ""
            self.synced_image = reading.rectified
            if self.board.turn == self.color:
                self.show(PhysicalOnlinePhase.USER, "Esegui la tua mossa sulla scacchiera fisica.")
            else:
                self.show(PhysicalOnlinePhase.OPPONENT, self.notice)
            return
        if not self.synced or self.board.turn != self.color:
            self.synced = False
            self.show(PhysicalOnlinePhase.VERIFY,
                      "La posizione fisica non corrisponde. Riproduci la posizione digitale e libera la visuale.")
            return
        change = changed_pixel_fractions(self.synced_image, reading.rectified, list(chess.SQUARES))
        if sum(change >= .32) >= 10:
            self.show(PhysicalOnlinePhase.RECOGNIZING, "Visuale coperta o inquadratura cambiata. Libera la scacchiera.")
            return
        confirmed = self.board.piece_map()
        if any(change[square] <= .08 for square in chess.SQUARES
               if confirmed.get(square) != observed.get(square)):
            self.show(PhysicalOnlinePhase.RECOGNIZING, "Il cambiamento ottico è incerto. Ripeti l’acquisizione.")
            return
        matches = []
        for move in self.board.legal_moves:
            after = self.board.copy(stack=False)
            after.push(move)
            if after.piece_map() == observed:
                matches.append(move)
        if len(matches) != 1:
            self.show(PhysicalOnlinePhase.RECOGNIZING, "Nessuna mossa legale univoca. Completa la mossa o ripristina la posizione.")
            return
        move = matches[0]
        if move.promotion:
            try:
                next(move_candidates(self.board, move, self.stock, self.profile, choices=1))
            except PromotionUnavailable:
                self.show(PhysicalOnlinePhase.UNAVAILABLE,
                          "Quel pezzo originale non è disponibile. Ripristina la posizione o continua in digitale.")
                return
        self.proposal, self.observed_at = move, timestamp
        self.show(PhysicalOnlinePhase.CONFIRM, f"{visible_move(self.board, move)}. Conferma per inviarla.")

    def ready(self, controller, now):
        return bool(self.phase is PhysicalOnlinePhase.CONFIRM and self.proposal and self.observed_at is not None
                    and 0 <= now - self.observed_at <= self.MAX_AGE and controller.can_move
                    and controller.game.id == self.game_id and controller.game.moves == self.seen)

    def confirm(self, controller, now):
        if not self.ready(controller, now):
            raise OnlineError("Attendi una mossa univoca verificata di recente e il tuo turno.")
        move = self.proposal
        self.submitted = self.seen, move.uci()
        self.invalidate()
        try:
            controller.play(move)
        except OnlineError:
            self.submitted = None
            self.synced = False
            self.show(PhysicalOnlinePhase.VERIFY, "Verifica la posizione confermata prima di riprovare.")
            raise
