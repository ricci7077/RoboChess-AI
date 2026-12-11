"""Scheda Online della postazione desktop."""
from __future__ import annotations

from collections import deque
from dataclasses import replace
from math import nextafter
from pathlib import Path
from time import monotonic

import chess
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from .fair_play import FairPlayError, fair_play
from .design import make_scrollable, restyle
from .online import OnlineError, PRESETS, Provider, TimeControl, read_history, username_part
from .online_http import MAX_RESPONSE
from .online_physical import PhysicalOnline, PhysicalOnlinePhase, observed_position
from .online_providers import CHESS_COM_APPLICATION, TOKEN_PAGE
from .optics import OpticalStability, OpticalState
from .robot_preview import configuration_label, confirmed_scene
from .views import BoardView
from .vision_panel import ASSISTED_STABILITY, Preview

ONLINE_ANIMATION_CAP_MS = {"ultraBullet": 60, "bullet": 80, "blitz": 120}

MATCH_GAP = 14
PLAYER_RAIL_WIDTH = 320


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
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(widget)
    return area


class PlayerClock(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("playerClock")
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 10, 4)
        identity = QVBoxLayout()
        identity.setSpacing(0)
        self.role = _label()
        self.role.setObjectName("muted")
        self.name = _label()
        self.name.setObjectName("playerName")
        identity.addWidget(self.role)
        identity.addWidget(self.name)
        row.addLayout(identity, 1)
        self.clock = _label("—")
        self.clock.setObjectName("playerTime")
        self.clock.setWordWrap(False)
        self.clock.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.clock)

    def set_player(self, role, name, display, active):
        if self.role.text() != role:
            self.clock.setAccessibleName(f"Orologio · {role}")
        for label, value in ((self.role, role), (self.name, name), (self.clock, display)):
            if label.text() != value:
                label.setText(value)
        restyle(self, "active", active)


class MatchPage(QWidget):
    def __init__(self):
        super().__init__()
        self.content = QWidget()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 3, 0, 0)
        layout.addStretch()
        layout.addWidget(self.content, 20)
        layout.addStretch()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # A square board and a fixed controls column stay together on wide screens.
        self.content.setMaximumWidth(event.size().height() + MATCH_GAP + PLAYER_RAIL_WIDTH)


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
        self._selected_game = ""
        self._last_match_message = None
        self._start_board = chess.Board()
        self._input_trace = deque(maxlen=32)
        self._trace_started = monotonic()
        self._trace_game = ""
        self._trace_gate = ""
        self.physical = PhysicalOnline()
        self.physical_game_id = ""
        self.physical_gate = OpticalStability(ASSISTED_STABILITY, max_gap=5.)
        self.physical_source = None
        self.physical_voice_key = None
        self.announced_physical_move = None
        self.physical_setup_ready = False
        self.bench_view = None
        self._bench_key = None
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        self.provider_label = _label("Piattaforma")
        header.addWidget(self.provider_label)
        self.provider = QComboBox()
        self.provider.addItems([Provider.LICHESS, Provider.CHESS_COM])
        self.provider.setMinimumWidth(140)
        header.addWidget(self.provider)
        self.view_switch = _button("Torna alla lobby", self._switch_view)
        header.addWidget(self.view_switch)
        header.addStretch()
        self.connection = _label()
        self.connection.setObjectName("onlineConnection")
        header.addWidget(self.connection)
        root.addLayout(header)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.lichess = self._make_lichess()
        self.chess_com = ChessComPane(window, chess_com)
        make_scrollable(self.lobby_page)
        make_scrollable(self.chess_com)
        self.stack.addWidget(self.lichess)
        self.stack.addWidget(self.chess_com)
        self.provider.currentIndexChanged.connect(self._show_provider)
        controller.changed.connect(self.refresh)
        controller.history_ready.connect(self.history.set_entries)
        controller.move_event.connect(self._trace)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_clocks)
        self.timer.start(250)
        self.refresh()

    def _make_lichess(self):
        self.stage = QStackedWidget()
        self.lobby_page = self._make_lobby()
        self.match_page = self._make_match()
        self.stage.addWidget(self.lobby_page)
        self.stage.addWidget(self.match_page)
        return self.stage

    def _make_lobby(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 4, 0, 0)
        row.addStretch()
        center = QWidget()
        center.setMaximumWidth(700)
        controls = QVBoxLayout(center)
        controls.setContentsMargins(12, 8, 12, 8)
        title = _label("Gioca su Lichess")
        title.setObjectName("pageTitle")
        controls.addWidget(title)
        self.account_summary = _label()
        self.account_summary.setObjectName("metric")
        controls.addWidget(self.account_summary)
        self.status = _label()
        self.status.setObjectName("muted")
        controls.addWidget(self.status)
        self.lobby = QTabWidget()
        controls.addWidget(self.lobby, 1)
        self.lobby.addTab(_scroll(self._make_account()), "Collegamento")
        self.lobby.addTab(_scroll(self._make_pairing()), "Abbinamento")
        archive = QWidget()
        archive_layout = QVBoxLayout(archive)
        self.history_load = _button("Carica storico Lichess", lambda: self.run(self.controller.history))
        archive_layout.addWidget(self.history_load)
        self.history = HistoryPane(self.window, self._show_message)
        archive_layout.addWidget(self.history, 1)
        self.lobby.addTab(archive, "Storico partite")
        row.addWidget(center, 16)
        row.addStretch()
        return page

    def _make_match(self):
        page = MatchPage()
        columns = QHBoxLayout(page.content)
        columns.setSpacing(MATCH_GAP)
        columns.setContentsMargins(0, 0, 0, 0)
        left = QWidget()
        board_layout = QVBoxLayout(left)
        board_layout.setContentsMargins(0, 0, 0, 0)
        self.top_player = PlayerClock()
        self.bottom_player = PlayerClock()
        board_layout.addWidget(self.top_player)
        self.board = BoardView(self.window.session)
        self.board.setAccessibleName("Scacchiera digitale online")
        self.board.setToolTip("Seleziona origine e destinazione, oppure trascina un pezzo per muoverlo.")
        self.board.allow_drag = True
        self.board.clicked.connect(self.select)
        self.board.dragged.connect(self.drag)
        board_layout.addWidget(self.board, 1)
        board_layout.addWidget(self.bottom_player)
        columns.addWidget(left, 1)

        rail = QWidget()
        rail.setFixedWidth(PLAYER_RAIL_WIDTH)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(8)
        self.match_state = QFrame()
        self.match_state.setObjectName("matchState")
        state = QVBoxLayout(self.match_state)
        state.setContentsMargins(13, 9, 13, 10)
        state.setSpacing(2)
        self.match_title = _label()
        self.match_title.setObjectName("matchTitle")
        state.addWidget(self.match_title)
        self.position_status = _label()
        state.addWidget(self.position_status)
        self.first_move_clock = _label()
        self.first_move_clock.setObjectName("firstMoveClock")
        self.first_move_clock.hide()
        state.addWidget(self.first_move_clock)
        layout.addWidget(self.match_state)
        self.match_details = QTabWidget()
        self.match_details.setObjectName("matchDetails")
        self.match_details.addTab(self._make_physical_controls(), "Webcam")
        self.match_details.addTab(self._make_moves(), "Mosse")
        self.match_details.addTab(self._make_bench(), "Banco 3D")
        self.match_details.currentChanged.connect(lambda _: self.sync_bench())
        layout.addWidget(self.match_details, 1)

        self.match_feedback = _label()
        self.match_feedback.setObjectName("muted")
        layout.addWidget(self.match_feedback)
        self.draw_answer = QWidget()
        self.accept_draw = _button("Accetta patta", lambda: self.game_action("draw/yes"))
        self.decline_draw = _button("Rifiuta", lambda: self.game_action("draw/no"))
        self.draw_answer.setLayout(_row(self.accept_draw, self.decline_draw))
        self.draw_answer.layout().setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.draw_answer)
        self.rotate = _button("Ruota scacchiera", self.rotate_board)
        self.actions = QPushButton("Azioni partita")
        menu = QMenu(self.actions)
        self.draw = menu.addAction("Offri patta", lambda: self.game_action("draw/yes"))
        self.resign = menu.addAction("Abbandona", lambda: self.game_action("resign", "Vuoi abbandonare la partita?"))
        self.abort = menu.addAction("Annulla partita", lambda: self.game_action("abort", "Vuoi annullare la partita?"))
        self.action_divider = menu.addSeparator()
        self.copy_input_report = menu.addAction("Copia verifica della mossa", self.copy_move_report)
        self.actions.setMenu(menu)
        layout.addLayout(_row(self.rotate, self.actions))
        self.new_game = _button("Nuova partita", self._open_lobby)
        self.new_game.setObjectName("primary")
        layout.addWidget(self.new_game)
        columns.addWidget(rail)
        return page

    def _make_moves(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(5)
        layout.setContentsMargins(0, 0, 0, 0)
        self.moves = QTableWidget(0, 3)
        self.moves.setObjectName("onlineMoves")
        self.moves.setAccessibleName("Mosse confermate da Lichess")
        self.moves.setHorizontalHeaderLabels(("N.", "Bianco", "Nero"))
        header = self.moves.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.moves.verticalHeader().hide()
        self.moves.verticalHeader().setDefaultSectionSize(24)
        self.moves.setShowGrid(False)
        self.moves.setAlternatingRowColors(True)
        self.moves.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.moves.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.moves.setMinimumHeight(72)
        self.keyboard = QWidget()
        self.move_entry = QLineEdit()
        self.move_entry.setAccessibleName("Mossa online in coordinate")
        self.move_entry.setPlaceholderText("Origine e destinazione")
        self.move_entry.returnPressed.connect(self.submit_keyboard)
        self.send_move = _button("Invia", self.submit_keyboard)
        self.send_move.setAccessibleName("Invia mossa da tastiera")
        self.keyboard.setLayout(_row(self.move_entry, self.send_move))
        self.keyboard.layout().setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.keyboard, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.moves, 1)
        return panel

    def _make_bench(self):
        """Banco 3D in sola lettura: rappresenta solo le mosse confermate dal server."""
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(5)
        self.bench_configuration = _label()
        self.bench_configuration.setObjectName("physicalTitle")
        layout.addWidget(self.bench_configuration)
        self.bench_area = QVBoxLayout()
        self.bench_area.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.bench_area, 1)
        self.bench_status = _label()
        self.bench_status.setObjectName("muted")
        layout.addWidget(self.bench_status)
        notice = _label("Sola lettura · braccio fermo · nessuna analisi · robot reale disabilitato")
        notice.setObjectName("muted")
        notice.setToolTip("La partita digitale resta prioritaria. La scena mostra solo le mosse confermate da "
                          "Lichess, senza suggerimenti, valutazioni o Stockfish. La replica con il braccio reale "
                          "resta disabilitata fino al collaudo hardware supervisionato.")
        layout.addWidget(notice)
        # Below the minimum height the tab scrolls instead of overlapping the scene and its labels.
        self.bench_tab = _scroll(content)
        return self.bench_tab

    def sync_bench(self):
        """Aggiorna la scena solo quando la scheda è visibile e la posizione confermata cambia."""
        if not (self.isVisible() and self.match_details.currentWidget() is self.bench_tab):
            return
        profile = self.window.session.profile
        game = self.controller.game if self.controller.game and self.controller.game.id == self.controller.selected_id else None
        board = game.board if game else self._start_board
        key = profile, board.board_fen()
        if self._bench_key is not None and self._bench_key[0] is profile and self._bench_key[1] == key[1]:
            return
        self._bench_key = key
        self.bench_configuration.setText(configuration_label(profile.configuration))
        scene, problem = confirmed_scene(profile, board)
        if self.bench_view is None and scene is not None:
            from .viewport import BenchViewport

            self.bench_view = BenchViewport(scene)
            self.bench_view.setMinimumSize(200, 150)
            self.bench_view.setAccessibleName("Banco 3D della partita online, posizione confermata")
            self.bench_area.addWidget(self.bench_view, 1)
        if self.bench_view is not None:
            self.bench_view.setVisible(scene is not None)
            if scene is not None:
                self.bench_view.session = scene
                self.bench_view.update()
        moves = len(game.moves) if game else 0
        self.bench_status.setText(problem or (f"Posizione confermata da Lichess · {moves} semimosse" if game
                                               else "Posizione iniziale · nessuna partita in corso"))

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_bench()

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
        pairing = QGroupBox("Cerca una partita")
        form = QFormLayout(pairing)
        self.play_mode = QComboBox()
        self.play_mode.addItems(("Scacchiera digitale", "Scacchiera fisica e webcam · sperimentale",
                                "Scacchiera fisica e robot · disabilitata"))
        self.play_mode.model().item(2).setEnabled(False)
        form.addRow("Modalità", self.play_mode)
        self.camera_setup = QWidget()
        setup = QVBoxLayout(self.camera_setup)
        setup.setContentsMargins(0, 0, 0, 0)
        self.setup_status = _label()
        setup.addWidget(self.setup_status)
        self.lobby_camera = _button("Attiva webcam", self._toggle_physical_camera)
        setup.addLayout(_row(self.lobby_camera, _button("Calibra in Visione AI", self._open_camera_settings)))
        form.addRow(self.camera_setup)
        self.play_mode.currentIndexChanged.connect(self._physical_mode_changed)
        self.time = QComboBox()
        for minutes, increment in PRESETS:
            self.time.addItem(f"{minutes} min + {increment} s per mossa", (minutes, increment))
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
        self.seek = _button("Cerca avversario", lambda: self.run(lambda: self.controller.start_search(self.control())))
        self.seek.setObjectName("primary")
        self.cancel_seek = _button("Annulla ricerca o sfida", lambda: self.run(self.controller.cancel_matching))
        form.addRow(_row(self.seek, self.cancel_seek))
        layout.addWidget(pairing)
        direct = QGroupBox("Sfida diretta")
        direct_controls = QVBoxLayout(direct)
        self.opponent = QLineEdit()
        self.opponent.setPlaceholderText("Username Lichess")
        self.challenge = _button("Sfida un amico", self.send_challenge)
        direct_controls.addLayout(_row(self.opponent, self.challenge))
        layout.addWidget(direct)
        self.received_challenges = QGroupBox("Sfide ricevute")
        incoming = QVBoxLayout(self.received_challenges)
        self.challenges = QComboBox()
        self.challenges.setAccessibleName("Sfide ricevute")
        self.accept = _button("Accetta", lambda: self.respond(True))
        self.decline = _button("Rifiuta", lambda: self.respond(False))
        self.challenges.currentIndexChanged.connect(self.update_lobby_buttons)
        incoming.addWidget(self.challenges)
        incoming.addLayout(_row(self.accept, self.decline))
        layout.addWidget(self.received_challenges)
        self.running_games = QGroupBox("Partite in corso")
        running = QVBoxLayout(self.running_games)
        self.ongoing = QComboBox()
        self.ongoing.setAccessibleName("Partite in corso")
        self.ongoing.currentIndexChanged.connect(self.update_lobby_buttons)
        running.addWidget(self.ongoing)
        self.no_running_game = _label("Nessuna partita in corso")
        self.no_running_game.setObjectName("muted")
        self.resume = _button("Riprendi partita in corso",
                              lambda: self.run(lambda: self.controller.resume(self.ongoing.currentData() or "")))
        self.refresh_games = _button("Aggiorna partite", self.controller.refresh_games)
        running.addLayout(_row(self.no_running_game, self.resume, self.refresh_games))
        layout.addWidget(self.running_games)
        layout.addStretch()
        return page

    def _make_physical_controls(self):
        self.physical_controls = QFrame()
        self.physical_controls.setObjectName("physicalControls")
        controls = QVBoxLayout(self.physical_controls)
        controls.setContentsMargins(12, 9, 12, 10)
        mode = _label("Scacchiera fisica · webcam")
        mode.setObjectName("muted")
        controls.addWidget(mode)
        self.physical_title = _label()
        self.physical_title.setObjectName("physicalTitle")
        self.physical_detail = _label()
        self.last_replica = _label()
        self.confirm_observed = _button("Conferma mossa rilevata", self._confirm_physical_move)
        self.confirm_observed.setObjectName("primary")
        self.camera_preview_toggle = QCheckBox("Mostra anteprima webcam")
        self.camera_preview_window = QDialog(self)
        self.camera_preview_window.setWindowTitle("Anteprima webcam online")
        self.camera_preview_window.resize(420, 340)
        self.camera_preview = Preview()
        QVBoxLayout(self.camera_preview_window).addWidget(self.camera_preview)
        self.camera_preview_toggle.toggled.connect(self.camera_preview_window.setVisible)
        self.camera_preview_window.finished.connect(lambda _: self.camera_preview_toggle.setChecked(False))
        self.match_camera = _button("Attiva webcam", self._toggle_physical_camera)
        for widget in (self.physical_title, self.physical_detail, self.last_replica, self.confirm_observed):
            controls.addWidget(widget)
        controls.addLayout(_row(self.match_camera, _button("Ripeti acquisizione", self._repeat_capture)))
        controls.addWidget(self.camera_preview_toggle)
        controls.addLayout(_row(_button("Calibra in Visione AI", self._open_camera_settings),
                                _button("Continua in digitale", self._continue_digital)))
        for button in self.physical_controls.findChildren(QPushButton):
            button.setMinimumHeight(33)
        controls.addStretch()
        make_scrollable(self.physical_controls)
        return self.physical_controls

    @property
    def uses_physical(self):
        return bool(self.physical_game_id and self.physical_game_id == self.controller.selected_id)

    def _physical_mode_changed(self, index):
        if index != 1 and not self.uses_physical:
            self._stop_physical_camera()
        self._refresh_physical()

    def _open_camera_settings(self):
        self.window.tabs.setCurrentWidget(self.window.optics)

    def _toggle_physical_camera(self):
        if self.window.optics.online_observer:
            self._stop_physical_camera()
        else:
            self.run(self._start_physical_camera)
        self._refresh_physical()

    def _start_physical_camera(self):
        optics = self.window.optics
        if getattr(self.window, "physical", None) is not None or optics.video is not None:
            raise OnlineError("Termina la sessione fisica locale e arresta la sorgente in Visione AI prima di attivare la webcam online.")
        optics.online_observer = self._observe_physical
        try:
            optics.open_camera()
            self.physical_source = optics.video
        finally:
            if self.physical_source is None:
                optics.online_observer = None

    def _stop_physical_camera(self):
        optics = self.window.optics
        if optics.online_observer:
            optics.online_observer = None
            if self.physical_source is not None and optics.video is self.physical_source:
                optics.stop()
        self.physical_source = None
        self.physical_setup_ready = False
        self.physical_gate.reset()
        self.physical.capture(None, monotonic())
        self.camera_preview_toggle.setChecked(False)
        self.camera_preview.frame = None
        self.camera_preview.setText("Webcam non attiva.")

    def _observe_physical(self, reading, frame):
        optics = self.window.optics
        if self.physical_source is not None and optics.video is not self.physical_source:
            self._stop_physical_camera()
            self._refresh_physical()
            return
        if self.camera_preview_toggle.isChecked() and frame is not None:
            self.camera_preview.show_frame(reading.rectified if reading is not None else frame)
        now = monotonic()
        state = None
        if reading is None:
            self.physical_gate.reset()
        else:
            previous = self.physical_gate.last_time
            if previous is not None and now <= previous:
                now = nextafter(previous, float("inf"))
            reading = replace(reading, neural_support=tuple(sorted(reading.types)))
            state = self.physical_gate.update(reading, now)
        stable = state is OpticalState.STABLE
        self.physical_setup_ready = bool(stable and observed_position(reading) == self._start_board.piece_map())
        if self.uses_physical:
            self.physical.capture(reading if stable or state is OpticalState.UNCERTAIN else None, now,
                                  unstable=reading is not None)
            self._announce_physical()
        self._refresh_physical()

    def _repeat_capture(self):
        self.physical_gate.reset()
        self.physical.capture(None, monotonic(), unstable=True)
        self._refresh_physical()

    def _confirm_physical_move(self):
        if self.uses_physical:
            self.run(lambda: self.physical.confirm(self.controller, monotonic()))
            self._refresh_physical()

    def _continue_digital(self):
        identifier = self.physical_game_id
        if self.confirm("Continua in digitale", "Vuoi continuare questa partita usando la scacchiera digitale?"):
            if self.uses_physical and identifier == self.physical_game_id:
                self.physical_game_id = ""
                self.play_mode.setCurrentIndex(0)
                self._stop_physical_camera()
                self._refresh_game()

    def _announce_physical(self):
        physical = self.physical
        if physical.confirmed_move and physical.confirmed_move != self.announced_physical_move:
            self.announced_physical_move = physical.confirmed_move
            self.window.voice_panel.say("Mossa confermata da Lichess.", "online")
        key = physical.seen, physical.phase
        messages = {
            PhysicalOnlinePhase.REPLICA: f"{physical.replica} Riproduci la mossa sulla scacchiera.",
            PhysicalOnlinePhase.USER: "Scacchiera sincronizzata. Tocca a te.",
            PhysicalOnlinePhase.CONFIRM: "Mossa riconosciuta. Conferma per inviarla.",
            PhysicalOnlinePhase.OPPONENT: "Scacchiera sincronizzata.",
            PhysicalOnlinePhase.VERIFY: "La posizione fisica non corrisponde alla partita. Verifica la webcam e la scacchiera.",
        }
        previous = self.physical_voice_key
        if key == previous:
            return
        self.physical_voice_key = key
        if key[1] in messages and not (key[1] is PhysicalOnlinePhase.USER and previous
                                       and previous[0] == key[0] and previous[1] is PhysicalOnlinePhase.RECOGNIZING):
            self.window.voice_panel.say(messages[key[1]], "online")

    def announce_server(self, message, category):
        if not self.uses_physical or category != "online" or message.startswith("Partita conclusa."):
            self.window.voice_panel.say(message, category)

    def _refresh_physical(self):
        optics = self.window.optics
        active = optics.online_observer is not None
        self.camera_setup.setVisible(self.play_mode.currentIndex() == 1)
        physical_mode = self.uses_physical
        if self.match_details.isTabVisible(0) != physical_mode:
            self.match_details.setTabVisible(0, physical_mode)
            self.match_details.setCurrentIndex(0 if physical_mode else 1)
        text = "Disattiva webcam" if active else "Attiva webcam"
        self.lobby_camera.setText(text)
        self.match_camera.setText(text)
        self.camera_preview_toggle.setEnabled(active)
        if not active:
            setup = "Disponi i 32 pezzi. Attiva e calibra la webcam prima di cercare una partita."
        elif not optics.orientation_confirmed:
            setup = "In Visione AI calibra la griglia e conferma l’orientamento di a8."
        elif self.physical_setup_ready:
            setup = "Posizione iniziale verificata. Puoi cercare una partita."
        else:
            setup = "Attendo una lettura stabile dei 32 pezzi. Verifica la posizione in Visione AI."
        self.setup_status.setText(setup)
        self.physical_title.setText(self.physical.phase)
        detail = self.physical.detail
        if self.physical.phase is PhysicalOnlinePhase.REPLICA:
            detail = "Replica e lascia libera l’inquadratura."
        self.physical_detail.setText(detail or (setup if not active else ""))
        self.last_replica.setText(f"Ultima ricevuta · {self.physical.last_received}" if self.physical.last_received else "")
        self.last_replica.setVisible(bool(self.physical.last_received))
        self.confirm_observed.setEnabled(active and self.physical.ready(self.controller, monotonic()))
        if physical_mode:
            self._update_position_status()

    def control(self):
        minutes, increment = self.time.currentData() or (self.minutes.value(), self.increment.value())
        return TimeControl(minutes, increment, self.color.currentData(), bool(self.rated.currentIndex()))

    def run(self, action):
        try:
            action()
        except (ValueError, OSError, FairPlayError) as exc:
            self._show_message(str(exc))

    def _show_message(self, message):
        if self.stage.currentWidget() is self.match_page:
            self._set_match_feedback(message)
        else:
            self.status.setText(message)

    def _set_match_feedback(self, message):
        self.match_feedback.setText(message)
        self.match_feedback.setVisible(bool(message))

    def _show_provider(self, index):
        self.stack.setCurrentIndex(index)
        self.connection.setVisible(index == 0)
        self._update_view_switch()

    def _update_view_switch(self):
        c = self.controller
        viewing_match = self.stage.currentWidget() is self.match_page
        self.provider_label.setVisible(not viewing_match)
        self.provider.setVisible(not viewing_match)
        finished = bool(c.game and c.game.finished)
        self.view_switch.setVisible(self.provider.currentIndex() == 0 and bool(c.selected_id)
                                    and (not viewing_match or not finished))
        if viewing_match:
            self.view_switch.setText("Torna alla lobby" if c.profile else "Ricollega account")
        else:
            self.view_switch.setText("Vedi ultimo risultato" if finished else "Torna alla partita")

    def _open_lobby(self):
        self.stage.setCurrentWidget(self.lobby_page)
        self.lobby.setCurrentIndex(1 if self.controller.profile else 0)
        self._update_view_switch()

    def _switch_view(self):
        if self.stage.currentWidget() is self.match_page:
            self._open_lobby()
        else:
            self.stage.setCurrentWidget(self.match_page)
            self._update_view_switch()

    def set_concentration(self, enabled):
        self.moves.setVisible(not enabled)
        if enabled:
            self.camera_preview_toggle.setChecked(False)

    def login(self, *, saved=False):
        token = "" if saved else self.token.text()
        if not saved and not token.strip():
            self._show_message("Inserisci il token Lichess nel campo protetto.")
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
        if self.uses_physical or not controller.can_move:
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
        if not self.uses_physical and c.can_move and c.game.board.color_at(origin) == c.game.color:
            self._trace("Trascinamento ricevuto.")
            self._submit_squares(origin, square)

    def _submit_squares(self, origin, square):
        if self.uses_physical:
            return
        controller = self.controller
        game = controller.game
        board = game.board
        moves = [move for move in board.legal_moves if move.from_square == origin and move.to_square == square]
        if not moves:
            self._trace("Destinazione non legale.")
            self._show_message("Seleziona una destinazione legale.")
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
        if self.uses_physical or not controller.can_move:
            return
        try:
            move = controller.game.board.parse_uci(self.move_entry.text().strip().lower())
            if not move:
                raise ValueError
        except ValueError:
            self._trace("Coordinate da tastiera rifiutate localmente.")
            self._show_message("Inserisci origine e destinazione senza spazi. Per promuovere aggiungi q, r, b o n.")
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
        self._show_message("Verifica della mossa copiata.")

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
        self.received_challenges.setVisible(bool(challenges))
        self.running_games.setVisible(bool(c.profile))
        self.ongoing.setVisible(bool(ongoing))
        self.resume.setVisible(bool(ongoing))
        self.no_running_game.setVisible(not ongoing)
        self.update_lobby_buttons()

    def refresh(self):
        c = self.controller
        if self.connection.text() != c.connection:
            self.connection.setText(c.connection)
        state = "ready" if c.connection == "Collegato" else "warning" if c.profile else "idle"
        restyle(self.connection, "state", state)
        self.status.setText(c.message)
        profile = c.profile or {}
        self.token.setEnabled(not profile and not c.authenticating)
        self.login_button.setEnabled(self.token.isEnabled())
        self.saved_login.setEnabled(self.token.isEnabled())
        self.logout_button.setEnabled(bool(profile) or c.authenticating)
        self.remember.setEnabled(self.token.isEnabled())
        if profile:
            username = profile.get("username") or c.account_id
            lines = [username, "Permessi: " + ", ".join(c.scopes)]
            ratings = []
            for speed in ("blitz", "rapid", "classical"):
                perf = profile.get("perfs", {}).get(speed, {})
                if "rating" in perf:
                    lines.append(f"{speed.capitalize()} {perf['rating']}  ·  {perf.get('games', '—')} partite")
                    ratings.append(f"{speed.capitalize()} {perf['rating']}")
            self.account_summary.setText(" · ".join([username, *ratings]))
            self.profile.setText("\n".join(lines))
        else:
            self.account_summary.setText("Account Lichess da collegare")
            self.profile.setText("Usa un token personale con il permesso board:play.")
        self.seek.setEnabled(c.can_pair)
        self.challenge.setEnabled(c.can_pair)
        self.cancel_seek.setVisible(bool(c.matchmaking))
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
        if c.selected_id != self._selected_game:
            self._selected_game = c.selected_id
            self.physical_game_id = c.selected_id if self.play_mode.currentIndex() == 1 else ""
            self.physical = PhysicalOnline()
            self.physical_voice_key = None
            self.announced_physical_move = None
            self.physical_gate.reset()
            if c.selected_id:
                self.provider.setCurrentIndex(0)
                self.stage.setCurrentWidget(self.match_page)
                if self.uses_physical:
                    self.match_details.setCurrentIndex(0)
            else:
                self.stage.setCurrentWidget(self.lobby_page)
        self._update_view_switch()
        if self.uses_physical:
            self.physical.update_server(game if game and game.id == c.selected_id else None, c.pending)
            self._announce_physical()
            if game and game.id == c.selected_id and game.finished and self.window.optics.online_observer:
                self._stop_physical_camera()
        self._refresh_physical()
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
            # Partite veloci: animazioni più brevi. Invio delle mosse e orologi non le attendono mai.
            self.board.animator.cap_ms = ONLINE_ANIMATION_CAP_MS.get(game.speed) if game else None
        board = game.board if game else self._start_board
        key = identifier, board.fen(), game.moves if game else ()
        if key != self._board_key or not c.can_move:
            self.board.selected = None
        if key != self._board_key:
            self._board_key = key
            self.move_entry.clear()
            self.board.analysis_board = board
            self.board.update()
            self._fill_move_table(game)
        self.board.setEnabled(game is not None)
        digital_input = c.can_move and not self.uses_physical
        self.board.setCursor(Qt.CursorShape.PointingHandCursor if digital_input else Qt.CursorShape.ArrowCursor)
        self.move_entry.setEnabled(digital_input)
        self.send_move.setEnabled(digital_input)
        live = bool(game and not game.finished)
        self.keyboard.setVisible(live and not self.uses_physical)
        self.new_game.setVisible(bool(game and game.finished))
        self.copy_input_report.setEnabled(bool(self._input_trace))
        self.rotate.setEnabled(game is not None)
        opponent_draw = bool(live and game.draw_offers[not game.color])
        self.draw.setVisible(live and not opponent_draw)
        self.draw.setEnabled(c.can_act)
        self.resign.setVisible(live)
        self.resign.setEnabled(c.can_act)
        self.abort.setVisible(live and len(game.moves) < 2 if game else False)
        self.abort.setEnabled(c.can_act)
        self.action_divider.setVisible(live)
        self.actions.setText("Azioni partita" if live else "Strumenti")
        self.draw_answer.setVisible(opponent_draw)
        self.accept_draw.setEnabled(c.can_act)
        self.decline_draw.setEnabled(c.can_act)
        if self._last_match_message != (identifier, c.message, c.move_issue):
            self._last_match_message = identifier, c.message, c.move_issue
            hidden = ("Partita sincronizzata.", "Conclusione verificata da Lichess.",
                      "Mossa in attesa di conferma da Lichess…", "Mossa confermata da Lichess.")
            self._set_match_feedback(c.move_issue or ("" if c.message in hidden else c.message))
        self._update_position_status()
        self.update_clocks()
        self.sync_bench()

    def _fill_move_table(self, game):
        self.moves.clearContents()
        if game is None or not game.notation:
            self.moves.setRowCount(0)
            return
        initial_ply = game.board.root().ply()
        first_number = initial_ply // 2 + 1
        rows = (initial_ply % 2 + len(game.notation) + 1) // 2
        self.moves.setRowCount(rows)
        for row in range(rows):
            self.moves.setItem(row, 0, QTableWidgetItem(str(first_number + row)))
        for index, notation in enumerate(game.notation):
            row, color = divmod(initial_ply % 2 + index, 2)
            item = QTableWidgetItem(notation.split(maxsplit=1)[1])
            if index == len(game.notation) - 1:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                item.setToolTip("Ultima mossa confermata da Lichess")
            self.moves.setItem(row, 1 + color, item)
        self.moves.scrollToBottom()

    def _update_position_status(self):
        c = self.controller
        game = c.game
        style = "neutral"
        if game is None:
            title, detail, style = "Caricamento partita", "Attendi la posizione da Lichess.", "wait"
        elif game.finished:
            style = "result"
            if game.winner:
                title = "Hai vinto" if game.winner == ("white" if game.color else "black") else "Hai perso"
            elif game.result.startswith("½–½"):
                title = "Patta"
            elif game.status == "aborted":
                title = "Partita annullata"
            else:
                title = "Partita conclusa"
            detail = game.result if game.result != "Annullata" else ""
        elif not game.connected or c.profile is None:
            title, detail, style = "Scacchiera in pausa", "Riallineamento con Lichess.", "wait"
        elif c.pending:
            title, detail, style = "Mossa in attesa", "Attendi la conferma di Lichess.", "wait"
        elif self.uses_physical:
            if game.board.turn != game.color:
                title, style = "Turno dell’avversario", "neutral"
            elif self.physical.phase in (PhysicalOnlinePhase.USER, PhysicalOnlinePhase.CONFIRM):
                title, style = "Tocca a te", "turn"
            else:
                title, style = "Verifica la scacchiera", "wait"
            detail = ""
        elif c.can_move:
            square = self.board.selected
            title, style = "Tocca a te", "turn"
            detail = ("Clicca un tuo pezzo, poi la destinazione." if square is None
                      else f"Origine {chess.square_name(square)} selezionata · scegli la destinazione.")
        elif game.board.turn != game.color:
            title, detail = "Turno dell’avversario", ""
        else:
            title, detail, style = "In attesa di Lichess", "", "wait"
        if game and not game.finished and game.board.is_check() and style in ("turn", "neutral"):
            title += " · Scacco"
        self.match_title.setText(title)
        self.position_status.setText(detail)
        self.position_status.setVisible(bool(detail))
        restyle(self.match_state, "state", style)

    def update_clocks(self):
        if self.uses_physical:
            self.confirm_observed.setEnabled(self.window.optics.online_observer is not None
                                             and self.physical.ready(self.controller, monotonic()))
        game = self.controller.game
        bottom = self.board.white_at_bottom()
        for card, color in ((self.bottom_player, bottom), (self.top_player, not bottom)):
            card.setVisible(game is not None)
            if game:
                side = "Bianco" if color else "Nero"
                role = "Tu" if game.color == color else "Avversario"
                active = game.connected and game.status == "started" and game.board.turn == color
                card.set_player(f"{role} · {side}", game.players[color].label, game.clock_label(color), active)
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
        self._stop_physical_camera()
        self.chess_com.close()
        self.controller.close()
