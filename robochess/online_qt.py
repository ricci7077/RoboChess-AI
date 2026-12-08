"""Scheda Online della postazione desktop."""
from __future__ import annotations

from collections import deque
from pathlib import Path
from time import monotonic

import chess
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter,
    QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from .fair_play import FairPlayError, fair_play
from .online import OnlineError, PRESETS, Provider, TimeControl, read_history, username_part
from .online_http import MAX_RESPONSE
from .online_providers import CHESS_COM_APPLICATION, TOKEN_PAGE
from .views import BoardView


def _label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _button(text, slot):
    button = QPushButton(text)
    button.clicked.connect(lambda: slot())
    return button


def _link(url):
    QDesktopServices.openUrl(QUrl(url))


def _row(*widgets):
    row = QHBoxLayout()
    for widget in widgets:
        row.addWidget(widget)
    return row


def _scroll(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(widget)
    return area


class HistoryPane(QWidget):
    def __init__(self, window, report):
        super().__init__()
        self.window, self.report = window, report
        self.entries = []
        layout = QVBoxLayout(self)
        self.games = QListWidget()
        self.games.setAccessibleName("Partite standard concluse")
        layout.addWidget(self.games, 1)
        self.review = _button("Apri nella revisione", self.open_review)
        self.export = _button("Esporta PGN…", self.export_game)
        self.import_button = _button("Importa PGN…", self.import_pgn)
        layout.addLayout(_row(self.review, self.export))
        layout.addWidget(self.import_button)
        self.games.currentRowChanged.connect(self.update_buttons)
        self.games.itemDoubleClicked.connect(lambda _item: self.open_review())
        self.update_buttons()

    def set_entries(self, entries):
        self.entries = list(entries)
        self.games.clear()
        self.games.addItems([entry.label for entry in self.entries])
        if self.entries:
            self.games.setCurrentRow(0)
        self.update_buttons()

    def update_buttons(self, *_):
        enabled = not fair_play.active
        selected = self.games.currentRow() >= 0
        self.review.setEnabled(enabled and selected)
        self.export.setEnabled(enabled and selected)
        self.import_button.setEnabled(enabled)

    def _entry(self):
        fair_play.require_local()
        row = self.games.currentRow()
        if 0 <= row < len(self.entries):
            return self.entries[row]
        raise OnlineError("Seleziona una partita conclusa.")

    def open_review(self):
        try:
            entry = self._entry()
            self.window.coach.open_review(entry.board())
            self.window.tabs.setCurrentWidget(self.window.coach)
        except (ValueError, FairPlayError) as exc:
            self.report(str(exc))

    def export_game(self):
        try:
            entry = self._entry()
            path, _ = QFileDialog.getSaveFileName(self, "Esporta partita conclusa", "partita.pgn", "PGN (*.pgn)")
            fair_play.require_local()
            if path:
                Path(path).write_text(entry.pgn, encoding="utf-8")
                self.report("PGN esportato.")
        except (ValueError, OSError, FairPlayError) as exc:
            self.report(str(exc))

    def import_pgn(self):
        try:
            fair_play.require_local()
            path, _ = QFileDialog.getOpenFileName(self, "Importa una partita conclusa", "", "PGN (*.pgn)")
            fair_play.require_local()
            if not path:
                return
            source = Path(path)
            if source.stat().st_size > MAX_RESPONSE:
                raise OnlineError("Il file PGN supera 12 MiB.")
            entries = read_history(source.read_text(encoding="utf-8-sig"))
            if not entries:
                raise OnlineError("Il PGN non contiene partite standard concluse e valide.")
            self.set_entries(entries)
            self.report(f"{len(entries)} partite importate.")
        except (ValueError, OSError, FairPlayError) as exc:
            self.report(str(exc))


class ChessComPane(QWidget):
    def __init__(self, window, api):
        super().__init__()
        self.api = api
        self.username = ""
        self.busy = False
        layout = QVBoxLayout(self)
        title = _label("Chess.com · PubAPI pubblica")
        title.setObjectName("heading")
        layout.addWidget(title)
        layout.addWidget(_label("Gioco online integrato in attesa di autorizzazione Chess.com."))
        layout.addLayout(_row(_button("Apri Chess.com", lambda: _link("https://www.chess.com/")),
                              _button("Accesso per sviluppatori", lambda: _link(CHESS_COM_APPLICATION))))
        self.query = QLineEdit()
        self.query.setPlaceholderText("Username pubblico")
        self.query.setAccessibleName("Username Chess.com")
        self.fetch = _button("Consulta profilo", self.load_profile)
        self.query.returnPressed.connect(self.load_profile)
        layout.addLayout(_row(self.query, self.fetch))
        self.profile = _label()
        layout.addWidget(self.profile)
        self.status = _label("Profilo pubblico, rating, statistiche e archivio delle partite concluse.")
        layout.addWidget(self.status)
        self.month = QComboBox()
        self.month.setAccessibleName("Mese dell’archivio Chess.com")
        self.fetch_games = _button("Scarica partite del mese", self.load_history)
        layout.addLayout(_row(self.month, self.fetch_games))
        self.history = HistoryPane(window, self.status.setText)
        layout.addWidget(self.history, 1)
        self.refresh()

    def refresh(self):
        self.fetch.setEnabled(not self.busy)
        self.fetch_games.setEnabled(not self.busy and self.month.count() > 0 and not fair_play.active)
        self.history.update_buttons()

    def close(self):
        self.api.http.close()

    def load_profile(self):
        if self.busy:
            return
        try:
            self.username = username_part(self.query.text())
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.busy = True
        self.month.clear()
        self.history.set_entries([])
        self.profile.clear()
        self.status.setText("Lettura della PubAPI…")
        self.refresh()

        def display(profile, stats, error):
            if not profile:
                self.busy = False
                self.status.setText(error or "Profilo Chess.com non disponibile.")
                self.refresh()
                return
            lines = [profile.get("username", self.username)]
            for key, label in (("chess_bullet", "Bullet"), ("chess_blitz", "Blitz"),
                               ("chess_rapid", "Rapid"), ("chess_daily", "Daily")):
                item = (stats or {}).get(key, {})
                if last := item.get("last"):
                    record = item.get("record", {})
                    count = " / ".join(str(record.get(name, "—")) for name in ("win", "loss", "draw"))
                    lines.append(f"{label} {last.get('rating', '—')}  ·  vinte/perse/patte {count}")
            self.profile.setText("\n".join(lines))
            self.api.archives(self.username, lambda months, issue: self._show_months(months, issue or error))

        self.api.profile(self.username, display)

    def _show_months(self, months, error):
        self.busy = False
        self.month.addItems(months)
        self.status.setText(error or ("Profilo pubblico caricato. Scegli un mese dell’archivio."
                                      if months else "Profilo pubblico caricato. Archivio vuoto."))
        self.refresh()

    def load_history(self):
        if self.busy or fair_play.active or self.month.currentIndex() < 0:
            return
        self.busy = True
        self.status.setText("Lettura delle partite concluse…")
        self.refresh()

        def display(entries, error):
            self.busy = False
            self.history.set_entries(entries if not fair_play.active else [])
            self.status.setText(error or f"{len(entries)} partite standard concluse nel mese selezionato.")
            self.refresh()

        self.api.history(self.username, self.month.currentText(), display)


class OnlinePanel(QWidget):
    def __init__(self, window, controller, chess_com):
        super().__init__()
        self.window, self.controller = window, controller
        self._board_key = None
        self._lobby_key = None
        self._connection_ready = False
        self._shown_game = None
        self._start_board = chess.Board()
        self._input_trace = deque(maxlen=32)
        self._trace_started = monotonic()
        self._trace_game = ""
        self._trace_gate = ""
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(_label("Piattaforma"))
        self.provider = QComboBox()
        self.provider.addItems([Provider.LICHESS, Provider.CHESS_COM])
        header.addWidget(self.provider, 1)
        root.addLayout(header)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.lichess = self._make_lichess()
        self.chess_com = ChessComPane(window, chess_com)
        self.stack.addWidget(self.lichess)
        self.stack.addWidget(self.chess_com)
        self.provider.currentIndexChanged.connect(self.stack.setCurrentIndex)
        controller.changed.connect(self.refresh)
        controller.history_ready.connect(self.history.set_entries)
        controller.move_event.connect(self._trace)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_clocks)
        self.timer.start(250)
        self.refresh()

    def _make_lichess(self):
        split = QSplitter()
        left = QWidget()
        game = QVBoxLayout(left)
        self.connection = _label()
        self.connection.setObjectName("mode")
        game.addWidget(self.connection)
        self.top_player = _label()
        self.top_player.setStyleSheet("font-weight:600;")
        game.addWidget(self.top_player)
        self.board = BoardView(self.window.session)
        self.board.setAccessibleName("Scacchiera digitale online")
        self.board.allow_drag = True
        self.board.clicked.connect(self.select)
        self.board.dragged.connect(self.drag)
        game.addWidget(self.board, 1)
        self.bottom_player = _label()
        self.bottom_player.setStyleSheet("font-weight:600;")
        game.addWidget(self.bottom_player)
        self.position_status = _label()
        game.addWidget(self.position_status)
        self.first_move_clock = _label()
        self.first_move_clock.setStyleSheet("color:#ffc270;font-weight:600;")
        self.first_move_clock.hide()
        game.addWidget(self.first_move_clock)
        self.draw = _button("Offri patta", lambda: self.game_action("draw/yes"))
        self.decline_draw = _button("Rifiuta patta", lambda: self.game_action("draw/no"))
        self.resign = _button("Abbandona", lambda: self.game_action("resign", "Vuoi abbandonare la partita?"))
        self.abort = _button("Annulla partita", lambda: self.game_action("abort", "Vuoi annullare la partita?"))
        self.rotate = _button("Ruota", self.rotate_board)
        game.addLayout(_row(self.draw, self.decline_draw, self.resign, self.abort, self.rotate))
        split.addWidget(left)

        right = QWidget()
        controls = QVBoxLayout(right)
        self.status = _label()
        controls.addWidget(self.status)
        self.lobby = QTabWidget()
        controls.addWidget(self.lobby, 3)
        self.lobby.addTab(_scroll(self._make_account()), "Collegamento")
        self.lobby.addTab(_scroll(self._make_pairing()), "Abbinamento")
        archive = QWidget()
        archive_layout = QVBoxLayout(archive)
        self.history_load = _button("Carica storico Lichess", lambda: self.run(self.controller.history))
        archive_layout.addWidget(self.history_load)
        self.history = HistoryPane(self.window, self.status.setText)
        archive_layout.addWidget(self.history, 1)
        self.lobby.addTab(archive, "Storico partite")
        self.lobby.addTab(self._make_moves(), "Mosse")
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        return split

    def _make_moves(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.moves = QListWidget()
        self.moves.setAccessibleName("Mosse confermate da Lichess")
        layout.addWidget(self.moves)
        self.move_entry = QLineEdit()
        self.move_entry.setAccessibleName("Mossa online in coordinate")
        self.move_entry.setPlaceholderText("Mossa in coordinate UCI")
        self.move_entry.returnPressed.connect(self.submit_keyboard)
        self.send_move = _button("Invia mossa", self.submit_keyboard)
        layout.addLayout(_row(self.move_entry, self.send_move))
        self.copy_input_report = _button("Copia verifica della mossa", self.copy_move_report)
        layout.addWidget(self.copy_input_report)
        return panel

    def _make_account(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_label("Lichess.org · Board API per account personali"))
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setPlaceholderText("Token personale Lichess")
        self.token.setAccessibleName("Token personale Lichess")
        layout.addWidget(self.token)
        self.remember = QCheckBox("Salva nel Gestore credenziali Windows")
        self.remember.setVisible(self.controller.credentials is not None)
        layout.addWidget(self.remember)
        self.login_button = _button("Accedi", self.login)
        self.saved_login = _button("Usa token salvato", lambda: self.login(saved=True))
        self.saved_login.setVisible(self.controller.credentials is not None)
        self.logout_button = _button("Disconnetti account", self.controller.logout)
        self.token.returnPressed.connect(self.login)
        layout.addLayout(_row(self.login_button, self.saved_login, self.logout_button))
        layout.addWidget(_button("Genera token Lichess", lambda: _link(TOKEN_PAGE)))
        self.profile = _label()
        layout.addWidget(self.profile)
        layout.addStretch()
        return page

    def _make_pairing(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.play_mode = QComboBox()
        self.play_mode.addItems(("Scacchiera digitale", "Scacchiera fisica e webcam · sperimentale",
                                "Scacchiera fisica e robot · disabilitata"))
        for index in (1, 2):
            self.play_mode.model().item(index).setEnabled(False)
        form.addRow("Modalità", self.play_mode)
        self.time = QComboBox()
        for minutes, increment in PRESETS:
            self.time.addItem(f"{minutes}+{increment}", (minutes, increment))
        self.time.addItem("Personalizzato", None)
        self.time.setCurrentIndex(1)
        form.addRow("Tempo", self.time)
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 180)
        self.minutes.setValue(15)
        self.minutes.setSuffix(" min")
        self.increment = QSpinBox()
        self.increment.setRange(0, 60)
        self.increment.setValue(10)
        self.increment.setSuffix(" s")
        self.custom_time = QWidget()
        self.custom_time.setLayout(_row(self.minutes, self.increment))
        form.addRow(self.custom_time)
        self.custom_time.hide()
        self.time.currentIndexChanged.connect(lambda: self.custom_time.setVisible(self.time.currentData() is None))
        self.color = QComboBox()
        for name, value in (("Casuale", "random"), ("Bianco", "white"), ("Nero", "black")):
            self.color.addItem(name, value)
        form.addRow("Colore", self.color)
        self.rated = QComboBox()
        self.rated.addItems(("Amichevole", "Classificata"))
        form.addRow("Tipo", self.rated)
        layout.addLayout(form)
        self.seek = _button("Cerca avversario", lambda: self.run(lambda: self.controller.start_search(self.control())))
        self.cancel_seek = _button("Annulla ricerca o sfida", lambda: self.run(self.controller.cancel_matching))
        layout.addLayout(_row(self.seek, self.cancel_seek))
        self.opponent = QLineEdit()
        self.opponent.setPlaceholderText("Username Lichess")
        self.challenge = _button("Sfida un amico", self.send_challenge)
        layout.addLayout(_row(self.opponent, self.challenge))
        layout.addWidget(_label("Sfide ricevute"))
        self.challenges = QComboBox()
        self.challenges.setAccessibleName("Sfide ricevute")
        self.accept = _button("Accetta", lambda: self.respond(True))
        self.decline = _button("Rifiuta", lambda: self.respond(False))
        self.challenges.currentIndexChanged.connect(self.update_lobby_buttons)
        layout.addWidget(self.challenges)
        layout.addLayout(_row(self.accept, self.decline))
        self.ongoing = QComboBox()
        self.ongoing.setAccessibleName("Partite in corso")
        self.ongoing.currentIndexChanged.connect(self.update_lobby_buttons)
        layout.addWidget(self.ongoing)
        self.resume = _button("Riprendi partita in corso",
                              lambda: self.run(lambda: self.controller.resume(self.ongoing.currentData() or "")))
        self.refresh_games = _button("Aggiorna", self.controller.refresh_games)
        layout.addLayout(_row(self.resume, self.refresh_games))
        layout.addStretch()
        return page

    def control(self):
        minutes, increment = self.time.currentData() or (self.minutes.value(), self.increment.value())
        return TimeControl(minutes, increment, self.color.currentData(), bool(self.rated.currentIndex()))

    def run(self, action):
        try:
            action()
        except (ValueError, OSError, FairPlayError) as exc:
            self.status.setText(str(exc))

    def login(self, *, saved=False):
        token = "" if saved else self.token.text()
        if not saved and not token.strip():
            self.status.setText("Inserisci il token Lichess nel campo protetto.")
            return
        self.token.clear()
        self.run(lambda: self.controller.login(token, remember=self.remember.isChecked() and not saved))

    def confirm(self, title, prompt):
        return QMessageBox.question(self, title, prompt, defaultButton=QMessageBox.StandardButton.No) == (
            QMessageBox.StandardButton.Yes)

    def send_challenge(self):
        def send():
            control = self.control()
            control.fields(direct=True)
            name = username_part(self.opponent.text())
            kind = "classificata" if control.rated else "amichevole"
            if self.confirm("Sfida Lichess", f"Sfidare {name} in una partita {kind} {control.minutes}+{control.increment}?"):
                self.controller.send_challenge(name, control, confirmed=True)

        self.run(send)

    def respond(self, accept):
        identifier = self.challenges.currentData()
        if identifier and (not accept or self.confirm("Sfida Lichess", f"Accettare la sfida di {self.challenges.currentText()}?")):
            self.run(lambda: self.controller.respond_challenge(identifier, accept, confirmed=accept))

    def select(self, square):
        controller = self.controller
        if not controller.can_move:
            self._trace(f"Clic sulla scacchiera. {self._board_gate()}")
            return
        game = controller.game
        board = game.board
        if board.color_at(square) == game.color:
            self.board.selected = None if self.board.selected == square else square
            self._trace("Origine selezionata." if self.board.selected is not None else "Origine deselezionata.")
            self.board.update()
            self._update_position_status()
            return
        origin = self.board.selected
        if origin is None:
            self._trace("Clic senza un proprio pezzo selezionato.")
            return
        self._submit_squares(origin, square)

    def drag(self, origin, square):
        c = self.controller
        if c.can_move and c.game.board.color_at(origin) == c.game.color:
            self._trace("Trascinamento ricevuto.")
            self._submit_squares(origin, square)

    def _submit_squares(self, origin, square):
        controller = self.controller
        game = controller.game
        board = game.board
        moves = [move for move in board.legal_moves if move.from_square == origin and move.to_square == square]
        if not moves:
            self._trace("Destinazione non legale.")
            self.status.setText("Seleziona una destinazione legale.")
            return
        move = moves[0]
        if len(moves) > 1:
            promotion = self.window.promotion_choice(moves, digital=True)
            if (promotion is None or controller.game is None or controller.game.id != game.id
                    or controller.game.board.fen() != board.fen()):
                return
            move = next(move for move in moves if move.promotion == promotion)
        self._trace("Destinazione legale ricevuta dalla scacchiera.")
        self.run(lambda: controller.play(move))

    def submit_keyboard(self):
        controller = self.controller
        if not controller.can_move:
            return
        try:
            move = controller.game.board.parse_uci(self.move_entry.text().strip().lower())
            if not move:
                raise ValueError
        except ValueError:
            self._trace("Coordinate da tastiera rifiutate localmente.")
            self.status.setText("Inserisci origine e destinazione in coordinate UCI. Per promuovere aggiungi q, r, b o n.")
            return

        def send():
            self._trace("Mossa legale ricevuta da tastiera.")
            controller.play(move)
            self.move_entry.clear()

        self.run(send)

    def _trace(self, message):
        seconds = monotonic() - self._trace_started
        self._input_trace.append(f"{seconds:6.1f} s · {message}")

    def move_report(self):
        return "RoboChess AI · verifica mossa online\n" + "\n".join(self._input_trace)

    def copy_move_report(self):
        QApplication.clipboard().setText(self.move_report())
        self.status.setText("Verifica della mossa copiata.")

    def _board_gate(self):
        c = self.controller
        game = c.game
        if game is None:
            return "In attesa dello stato iniziale."
        if game.finished:
            return f"Partita conclusa ({game.status})."
        if not game.connected or c.profile is None:
            return "In attesa della sincronizzazione."
        if c.pending:
            return "In attesa della conferma della mossa."
        if c.can_move:
            return "Turno del giocatore abilitato."
        if game.board.turn != game.color:
            return "Turno dell’avversario."
        return "In attesa di Lichess."

    def rotate_board(self):
        self.board.orientation = not self.board.white_at_bottom()
        self.board.update()
        self.update_clocks()

    def game_action(self, action, confirm=None):
        identifier = self.controller.selected_id
        if confirm and not self.confirm("Partita Lichess", confirm):
            return
        if self.controller.selected_id == identifier:
            self.run(lambda: self.controller.perform(action))

    @staticmethod
    def _fill_combo(combo, placeholder, entries):
        selected = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.setPlaceholderText(placeholder)
        for text, value in entries:
            combo.addItem(text, value)
        if combo.count():
            combo.setCurrentIndex(max(0, combo.findData(selected)))
        combo.blockSignals(False)

    def update_lobby_buttons(self, *_):
        if not hasattr(self, "resume"):
            return
        c = self.controller
        challenge = c.challenges.get(self.challenges.currentData())
        playable = challenge and c.playable(challenge) and challenge.get("timeControl", {}).get("type") == "clock"
        self.accept.setEnabled(bool(c.can_pair and playable))
        self.decline.setEnabled(bool(c.ready and challenge))
        self.resume.setEnabled(bool(c.profile and c.playable(c.active_games.get(self.ongoing.currentData(), {}))))
        self.refresh_games.setEnabled(c.event_ready)

    def _refresh_lobby(self):
        c = self.controller
        challenges = []
        for identifier, item in c.challenges.items():
            name = (item.get("challenger") or {}).get("name") or "Giocatore Lichess"
            clock = item.get("timeControl") or {}
            kind = "classificata" if item.get("rated") else "amichevole"
            challenges.append((f"{name} · {clock.get('show') or item.get('speed', '—')} · {kind}", identifier))
        ongoing = []
        for identifier, item in c.active_games.items():
            if c.playable(item):
                name = (item.get("opponent") or {}).get("username") or identifier
                ongoing.append((f"{name} · {item.get('speed', '')}", identifier))
        key = challenges, ongoing
        if key != self._lobby_key:
            self._lobby_key = key
            self._fill_combo(self.challenges, "Nessuna sfida ricevuta", challenges)
            self._fill_combo(self.ongoing, "Nessuna partita riprendibile", ongoing)
        self.update_lobby_buttons()

    def refresh(self):
        c = self.controller
        if self.connection.text() != c.connection:
            self.connection.setText(c.connection)
            if c.connection == "Collegato":
                self.connection.setStyleSheet("")
            elif c.profile:
                self.connection.setStyleSheet("color:#ffc270;background:#413328;")
            else:
                self.connection.setStyleSheet("color:#c4cfdf;background:#273448;")
        self.status.setText(c.message)
        profile = c.profile or {}
        self.token.setEnabled(not profile and not c.authenticating)
        self.login_button.setEnabled(self.token.isEnabled())
        self.saved_login.setEnabled(self.token.isEnabled())
        self.logout_button.setEnabled(bool(profile) or c.authenticating)
        self.remember.setEnabled(self.token.isEnabled())
        if profile:
            lines = [profile.get("username") or c.account_id, "Permessi: " + ", ".join(c.scopes)]
            for speed in ("blitz", "rapid", "classical"):
                perf = profile.get("perfs", {}).get(speed, {})
                if "rating" in perf:
                    lines.append(f"{speed.capitalize()} {perf['rating']}  ·  {perf.get('games', '—')} partite")
            self.profile.setText("\n".join(lines))
        else:
            self.profile.setText("Usa un token personale con il permesso board:play.")
        self.seek.setEnabled(c.can_pair)
        self.challenge.setEnabled(c.can_pair)
        self.cancel_seek.setEnabled(c.match_stream is not None)
        self.history_load.setEnabled(bool(profile) and not fair_play.active)
        self._refresh_lobby()
        self.history.update_buttons()
        self.chess_com.refresh()
        if c.ready and not self._connection_ready and self.lobby.currentIndex() == 0:
            self.lobby.setCurrentIndex(1)
        self._connection_ready = c.ready
        self._refresh_game()

    def _refresh_game(self):
        c = self.controller
        game = c.game
        if c.selected_id and self._trace_game != c.selected_id:
            self._trace_game = c.selected_id
            self._input_trace.clear()
            self._trace_started = monotonic()
            self._trace_gate = ""
        gate = self._board_gate()
        if self._trace_game and self._trace_gate != gate:
            self._trace_gate = gate
            self._trace(gate)
        identifier = game.id if game else None
        if identifier != self._shown_game:
            self._shown_game = identifier
            self.board.orientation = game.color if game else chess.WHITE
            if game:
                self.lobby.setCurrentIndex(3)
        board = game.board if game else self._start_board
        key = identifier, board.fen(), game.moves if game else ()
        if key != self._board_key or not c.can_move:
            self.board.selected = None
        if key != self._board_key:
            self._board_key = key
            self.move_entry.clear()
            self.board.analysis_board = board
            self.board.update()
            self.moves.clear()
            if game:
                self.moves.addItems(game.notation)
                self.moves.scrollToBottom()
        self.board.setEnabled(game is not None)
        self.board.setCursor(Qt.CursorShape.PointingHandCursor if c.can_move else Qt.CursorShape.ArrowCursor)
        self.move_entry.setEnabled(c.can_move)
        self.send_move.setEnabled(c.can_move)
        self.copy_input_report.setEnabled(bool(self._input_trace))
        self.rotate.setEnabled(game is not None)
        self.draw.setEnabled(c.can_act)
        self.resign.setEnabled(c.can_act)
        self.abort.setVisible(bool(game and not game.finished and len(game.moves) < 2))
        self.abort.setEnabled(c.can_act)
        opponent_draw = bool(game and not game.finished and game.draw_offers[not game.color])
        self.draw.setText("Accetta patta" if opponent_draw else "Offri patta")
        self.decline_draw.setVisible(opponent_draw)
        self.decline_draw.setEnabled(c.can_act)
        self._update_position_status()
        self.update_clocks()

    def _update_position_status(self):
        c = self.controller
        game = c.game
        if game is None:
            self.position_status.setText("Nessuna partita aperta.")
            return
        side = "Bianco" if game.color else "Nero"
        last = f" · Ultima: {game.notation[-1]}" if game.moves else ""
        if game.finished:
            status = game.result
        elif not game.connected:
            status = "Scacchiera in pausa. Attendi il riallineamento con Lichess."
        elif c.pending:
            status = "Mossa in attesa di conferma da Lichess."
        elif c.can_move:
            square = self.board.selected
            instruction = ("Clicca un tuo pezzo, poi la casella di destinazione." if square is None
                           else f"Origine {chess.square_name(square)} selezionata. Clicca la destinazione.")
            status = f"Tocca a te. {instruction}"
        elif game.board.turn != game.color:
            status = "Attendi la mossa dell’avversario."
        else:
            status = "Attendi la conferma di Lichess."
        if not game.finished and game.board.is_check():
            status += " · Scacco"
        issue = f"\nUltimo invio: {c.move_issue}" if c.move_issue else ""
        self.position_status.setText(f"{game.id} · Giochi con il {side}{last}\n{status}{issue}")

    def update_clocks(self):
        game = self.controller.game
        bottom = self.board.white_at_bottom()
        for label, color in ((self.bottom_player, bottom), (self.top_player, not bottom)):
            text = ""
            if game:
                side = "Bianco" if color else "Nero"
                text = f"{side} · {game.players[color].label}     {game.clock_label(color)}"
            if text != label.text():
                label.setText(text)
        remaining = game.first_move_ms() if game else None
        warning = ""
        if remaining is not None:
            side = "Tua prima mossa" if game.board.turn == game.color else "Prima mossa dell’avversario"
            warning = f"{side} · {(remaining + 999) // 1000} s prima dell’annullamento"
        if warning != self.first_move_clock.text():
            self.first_move_clock.setText(warning)
            self.first_move_clock.setVisible(bool(warning))

    def shutdown(self):
        self.timer.stop()
        self.chess_com.close()
        self.controller.close()
