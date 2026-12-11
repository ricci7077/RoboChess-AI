"""Interfaccia Qt dell'analisi completa: pagina «Analisi partita», coda, Riprova la mossa e impostazioni.

`AnalysisController` collega il servizio (`analysis_service.AnalysisWorker`), l'archivio, la voce e il Fair Play.
La pagina legge il database solo tramite il servizio dell'archivio e non avvia mai il motore nel thread Qt.
Durante una partita online contro persone la pagina è svuotata e ogni richiesta è rifiutata.
"""
from __future__ import annotations

import json
from pathlib import Path
from threading import Event

import chess
from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QSpinBox, QSplitter, QStackedWidget, QCheckBox, QTabWidget, QVBoxLayout, QWidget,
)

from . import analysis_store as persistence
from .analysis_explain import explain, spoken_move, spoken_summary, summary_lines
from .analysis_export import annotated_pgn, csv_text, html_report, json_data
from .analysis_metrics import (
    BEST, BLUNDER, ERRORS, EXCELLENT, FORCED, GOOD, INACCURACY, LABELS, MISSING, MISTAKE, PHASES, PRELIMINARY,
    SYMBOLS, GameReport, assess_game,
)
from .analysis_model import (
    CPU_COUNT, PROFILE_LABELS, PROFILES, STOP_LABELS, AnalysisInputError, AnalysisProfile, GameInput, position_key,
)
from .analysis_service import STATE_LABELS, AnalysisWorker
from .analysis_widgets import EvalBar, EvalGraph, short_score
from .archive_charts import readable_on
from .coach import score_gap, score_text
from .coach_explain import italian_line, italian_san
from .coach_insight import side_name
from .design import DEFAULT_THEME, Theme, scroll_area
from .fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play
from .views import BoardView

LABEL_COLORS = {BEST: "#1E9E5A", EXCELLENT: "#7BCB7F", GOOD: "#3D7FD9", INACCURACY: "#E8C330",
                MISTAKE: "#F08C2B", BLUNDER: "#E5484D", FORCED: "#9AA5B1", PRELIMINARY: "#9AA5B1",
                MISSING: "#5B6573"}
ARROW_PLAYED, ARROW_BEST, ARROW_REPLY = "#7B61FF", "#1E9E5A", "#E5484D"
AUTO_MODES = (("off", "Disattivata"), ("local", "Solo partite locali"), ("online", "Solo partite online concluse"),
              ("all", "Tutte le partite concluse"))
SETTING_AUTO, SETTING_PROFILE, SETTING_CUSTOM = "analysis_auto", "analysis_profile", "analysis_custom"
EVENT_INTERVAL_MS = 300
LOCKED_TEXT = (f"{FAIR_PLAY_MESSAGE}\n\nAnalisi, valutazioni, grafici, varianti e Riprova la mossa non sono "
               "disponibili durante una partita online. Il lavoro già salvato resta conservato.")
IDLE_TEXT = "Apri una partita da «Le mie partite» e premi «Analizza partita completa»."


def _button(text: str, slot, name: str = "", tip: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    if tip:
        widget.setToolTip(tip)
        widget.setAccessibleDescription(tip)
    widget.clicked.connect(lambda checked=False: slot())
    return widget


def _label(text: str = "", name: str = "", wrap: bool = True) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def label_icon(label: str, size: int = 12) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(LABEL_COLORS[label]))
    return QIcon(pixmap)


def _number(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class Bridge(QObject):
    event = Signal(object)
    retry_done = Signal(object)


class CustomProfileDialog(QDialog):
    def __init__(self, parent, profile: AnalysisProfile):
        super().__init__(parent)
        self.setWindowTitle("Profilo di analisi personalizzato")
        form = QFormLayout(self)
        self.depth = QSpinBox()
        self.depth.setRange(1, 40)
        self.depth.setValue(profile.depth)
        self.seconds = QDoubleSpinBox()
        self.seconds.setRange(.05, 60)
        self.seconds.setDecimals(2)
        self.seconds.setSingleStep(.25)
        self.seconds.setSuffix(" s")
        self.seconds.setValue(float(profile.seconds))
        self.nodes = QSpinBox()
        self.nodes.setRange(0, 2_000_000)
        self.nodes.setSuffix(" mila")
        self.nodes.setSpecialValueText("nessun limite")
        self.nodes.setValue(0 if profile.nodes is None else max(1, profile.nodes // 1000))
        self.multipv = QSpinBox()
        self.multipv.setRange(1, 5)
        self.multipv.setValue(profile.multipv)
        self.threads = QSpinBox()
        self.threads.setRange(1, max(1, CPU_COUNT))
        self.threads.setValue(profile.threads)
        self.hash = QSpinBox()
        self.hash.setRange(16, 4096)
        self.hash.setSuffix(" MB")
        self.hash.setValue(profile.hash_mb)
        for label, widget in (("Profondità massima", self.depth), ("Tempo massimo per ricerca", self.seconds),
                              ("Nodi massimi", self.nodes), ("Varianti (MultiPV)", self.multipv),
                              ("Thread", self.threads), ("Memoria Hash", self.hash)):
            widget.setAccessibleName(label)
            form.addRow(label, widget)
        note = _label("La ricerca termina al primo limite raggiunto; la profondità richiesta non è garantita. "
                      "Il rapporto mostra sempre i valori effettivamente raggiunti.", "muted")
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def profile(self) -> AnalysisProfile:
        nodes = self.nodes.value() * 1000 or None
        return AnalysisProfile("custom", self.depth.value(), round(self.seconds.value(), 2), nodes,
                               self.multipv.value(), self.threads.value(), self.hash.value())


class AnalysisPage(QWidget):
    """Scacchiera grande, barra e grafico della valutazione, classificazioni, spiegazioni, varianti e coda."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.client = controller.client
        self.theme = DEFAULT_THEME
        self.game: dict | None = None
        self.boards: list[chess.Board] = []
        self.report: GameReport | None = None
        self.run: dict | None = None
        self.ply = 0
        self.token: int | None = None
        self.generation = 0
        self.variation: dict | None = None
        self.retry: dict | None = None
        self.continuation_lines: list = []
        self.profile_chosen = False
        self.autoplay = QTimer(self)
        self.autoplay.setInterval(1200)
        self.autoplay.timeout.connect(self.autoplay_step)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 8)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        self.content = QWidget()
        # Con schermi piccoli o DPI elevati la pagina scorre in verticale invece di sovrapporre i controlli.
        self.content_area = scroll_area(self.content)
        self.content_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content_area.setFrameShape(QFrame.Shape.NoFrame)
        self.stack.addWidget(self.content_area)
        self.locked = _label(LOCKED_TEXT, "metric")
        self.locked.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.locked)
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addLayout(self._make_toolbar())
        self.progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setAccessibleName("Avanzamento dell’analisi")
        self.progress.setMaximumHeight(16)
        self.progress_text = _label("", "muted")
        self.progress_row.addWidget(self.progress, 1)
        self.progress_row.addWidget(self.progress_text, 3)
        layout.addLayout(self.progress_row)
        vertical = QSplitter(Qt.Orientation.Vertical)
        vertical.setChildrenCollapsible(False)
        upper = QSplitter(Qt.Orientation.Horizontal)
        upper.setChildrenCollapsible(False)
        upper.addWidget(self._make_board_area())
        self.side = QTabWidget()
        self.side.setMinimumWidth(300)
        self.side.addTab(scroll_area(self._make_summary_tab()), "Riepilogo")
        self.side.addTab(scroll_area(self._make_move_tab()), "Mossa")
        self.side.addTab(scroll_area(self._make_queue_tab()), "Coda")
        for index in range(self.side.count()):
            widget = self.side.widget(index)
            if hasattr(widget, "setHorizontalScrollBarPolicy"):
                widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                widget.setFrameShape(QFrame.Shape.NoFrame)
        upper.addWidget(self.side)
        upper.setStretchFactor(0, 3)
        upper.setStretchFactor(1, 2)
        upper.setSizes([620, 420])
        vertical.addWidget(upper)
        vertical.addWidget(self._make_lower_area())
        vertical.setStretchFactor(0, 4)
        vertical.setStretchFactor(1, 1)
        vertical.setSizes([520, 190])
        layout.addWidget(vertical, 1)
        self.clear()

    # Costruzione ---------------------------------------------------------------------------------------------
    def _make_toolbar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        self.title = _label("Analisi partita", "heading")
        self.title.setMinimumWidth(160)
        bar.addWidget(self.title, 1)
        self.profile = QComboBox()
        for key in ("quick", "standard", "deep", "custom"):
            self.profile.addItem(PROFILE_LABELS[key], key)
        self.profile.setCurrentIndex(1)
        self.profile.setAccessibleName("Profilo di analisi")
        self.profile.setToolTip("Rapida, Standard, Approfondita o Personalizzata")
        self.profile.currentIndexChanged.connect(self.profile_changed)
        bar.addWidget(self.profile)
        self.customize = _button("Personalizza…", self.edit_custom, tip="Imposta profondità, tempo, nodi, MultiPV, "
                                                                        "thread e memoria Hash")
        bar.addWidget(self.customize)
        self.analyse_button = _button("Analizza partita completa", self.start, "primary",
                                      tip="Analizza tutte le posizioni con il profilo scelto, riusando i risultati "
                                          "compatibili già salvati")
        bar.addWidget(self.analyse_button)
        self.more_button = QPushButton("Altro ▾")
        self.more_button.setAccessibleName("Altre azioni dell’analisi")
        menu = QMenu(self.more_button)
        self.force_action = menu.addAction("Nuova analisi (ignora i risultati salvati)", lambda: self.start(force=True))
        menu.addSeparator()
        self.export_actions = [
            menu.addAction("Esporta PGN annotato…", lambda: self.export("pgn")),
            menu.addAction("Esporta rapporto HTML…", lambda: self.export("html")),
            menu.addAction("Esporta riepilogo CSV…", lambda: self.export("csv")),
            menu.addAction("Esporta dati JSON…", lambda: self.export("json")),
            menu.addAction("Esporta rapporto PDF…", lambda: self.export("pdf")),
        ]
        menu.addSeparator()
        self.delete_action = menu.addAction("Elimina le analisi di questa partita…", self.delete_analysis)
        self.more_button.setMenu(menu)
        bar.addWidget(self.more_button)
        self.pause_button = _button("Pausa", self.toggle_pause, tip="Sospende o riprende la coda delle analisi")
        self.cancel_button = _button("Annulla", self.cancel, tip="Annulla l’analisi di questa partita; le posizioni "
                                                                 "già salvate restano")
        bar.addWidget(self.pause_button)
        bar.addWidget(self.cancel_button)
        return bar

    def _make_board_area(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.bar = EvalBar()
        row.addWidget(self.bar)
        self.board = BoardView(self.controller.window.session)
        self.board.analysis_board = chess.Board()
        self.board.orientation = chess.WHITE
        self.board.setAccessibleName("Scacchiera di analisi")
        self.board.setMinimumSize(260, 260)
        self.board.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.board.clicked.connect(self.board_clicked)
        self.controller.archive.boards.append(self.board)
        row.addWidget(self.board, 1)
        layout.addLayout(row, 1)
        legend = QHBoxLayout()
        self.arrows = QCheckBox("Frecce")
        self.arrows.setChecked(True)
        self.arrows.setToolTip("Mostra o nasconde le frecce calcolate dal motore")
        self.arrows.toggled.connect(lambda _checked: self.update_arrows())
        legend.addWidget(self.arrows)
        for color, text in ((ARROW_PLAYED, "giocata"), (ARROW_BEST, "migliore"), (ARROW_REPLY, "risposta (tratteggiata)")):
            item = QLabel(f"■ {text}")
            item.setStyleSheet(f"color:{color};")
            item.setToolTip(f"Freccia: mossa {text}")
            legend.addWidget(item)
        legend.addStretch()
        layout.addLayout(legend)
        nav = QGridLayout()
        nav.setHorizontalSpacing(4)
        self.nav_buttons = {}
        for column, (key, text, slot, tip) in enumerate((
                ("first", "⏮", lambda: self.show_ply(0), "Prima posizione"),
                ("back", "◀", lambda: self.show_ply(self.ply - 1), "Mossa precedente"),
                ("play", "▶", self.toggle_autoplay, "Riproduzione automatica o pausa"),
                ("forward", "▶|", lambda: self.show_ply(self.ply + 1), "Mossa successiva"),
                ("last", "⏭", lambda: self.show_ply(len(self.boards) - 1), "Ultima posizione"),
                ("rotate", "Ruota", self.rotate, "Ruota la scacchiera"))):
            widget = _button(text, slot, tip=tip)
            widget.setAccessibleName(tip)
            self.nav_buttons[key] = widget
            nav.addWidget(widget, 0, column)
        for column, (key, text, slot, tip) in enumerate((
                ("error_back", "◀ Errore", lambda: self.jump("error", -1), "Errore precedente"),
                ("error_forward", "Errore ▶", lambda: self.jump("error", 1), "Errore successivo"),
                ("moment_back", "◀ Momento", lambda: self.jump("moment", -1), "Momento decisivo precedente"),
                ("moment_forward", "Momento ▶", lambda: self.jump("moment", 1), "Momento decisivo successivo"))):
            widget = _button(text, slot, tip=tip)
            widget.setAccessibleName(tip)
            self.nav_buttons[key] = widget
            nav.addWidget(widget, 1, column + (column >= 2), 1, 1)
        layout.addLayout(nav)
        return box

    def _make_summary_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.players = _label("", "")
        self.players.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.players)
        self.partial = _label("", "metric")
        layout.addWidget(self.partial)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.addWidget(_label("Precisione RoboChess", "muted"), 0, 0)
        self.accuracy_labels = {}
        for column, color in enumerate((chess.WHITE, chess.BLACK), start=1):
            heading = _label(side_name(color), "muted", wrap=False)
            grid.addWidget(heading, 0, column)
            value = _label("—", "metric", wrap=False)
            value.setAccessibleName(f"Precisione RoboChess del {side_name(color)}")
            grid.addWidget(value, 1, column)
            self.accuracy_labels[color] = value
        grid.addWidget(_label("RCA-1, 0–100", "muted"), 1, 0)
        self.count_labels = {}
        for row, label in enumerate(LABELS, start=2):
            name = QLabel(f"{SYMBOLS[label]}  {label}")
            name.setTextFormat(Qt.TextFormat.PlainText)
            icon = QLabel()
            icon.setPixmap(label_icon(label).pixmap(QSize(12, 12)))
            icon.setAccessibleName(label)
            cell = QHBoxLayout()
            cell.addWidget(icon)
            cell.addWidget(name, 1)
            grid.addLayout(cell, row, 0)
            for column, color in enumerate((chess.WHITE, chess.BLACK), start=1):
                value = _label("0", "", wrap=False)
                grid.addWidget(value, row, column)
                self.count_labels[(label, color)] = value
        layout.addLayout(grid)
        self.side_notes = _label("", "muted")
        layout.addWidget(self.side_notes)
        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        self.summary.setAccessibleName("Riepilogo della partita")
        self.summary.setMinimumHeight(150)
        layout.addWidget(self.summary, 1)
        self.provenance = _label("", "muted")
        self.provenance.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.provenance)
        actions = QHBoxLayout()
        self.speak_summary_button = _button("Ascolta riepilogo", self.speak_summary)
        self.speak_moments_button = _button("Ascolta momenti", self.speak_moments)
        actions.addWidget(self.speak_summary_button)
        actions.addWidget(self.speak_moments_button)
        layout.addLayout(actions)
        return tab

    def _make_move_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.grade = _label("", "heading")
        self.grade.setAccessibleName("Classificazione della mossa")
        layout.addWidget(self.grade)
        self.explanation = QPlainTextEdit()
        self.explanation.setReadOnly(True)
        self.explanation.setAccessibleName("Spiegazione della mossa")
        self.explanation.setMinimumHeight(140)
        layout.addWidget(self.explanation, 2)
        self.continuations_title = _label("Migliori continuazioni", "muted")
        layout.addWidget(self.continuations_title)
        self.continuations = QListWidget()
        self.continuations.setAccessibleName("Migliori continuazioni")
        self.continuations.setWordWrap(True)
        self.continuations.setMinimumHeight(90)
        self.continuations.itemActivated.connect(lambda item: self.explore(self.continuations.row(item)))
        self.continuations.itemClicked.connect(lambda item: self.explore(self.continuations.row(item)))
        layout.addWidget(self.continuations, 1)
        self.variation_bar = QWidget()
        bar = QHBoxLayout(self.variation_bar)
        bar.setContentsMargins(0, 0, 0, 0)
        self.variation_text = _label("", "muted")
        bar.addWidget(self.variation_text, 1)
        bar.addWidget(_button("◀", lambda: self.variation_step(-1), tip="Indietro nella variante"))
        bar.addWidget(_button("▶", lambda: self.variation_step(1), tip="Avanti nella variante"))
        bar.addWidget(_button("Torna alla partita", self.leave_variation))
        layout.addWidget(self.variation_bar)
        actions = QGridLayout()
        self.retry_button = _button("Riprova la mossa", self.start_retry,
                                    tip="Ripristina la posizione prima dell’errore in una sessione separata")
        self.speak_move_button = _button("Ascolta", self.speak_move, tip="Legge valutazione, classificazione e "
                                                                         "alternativa")
        self.coach_button = _button("Apri nell’Allenatore", self.open_coach)
        actions.addWidget(self.retry_button, 0, 0)
        actions.addWidget(self.speak_move_button, 0, 1)
        actions.addWidget(self.coach_button, 1, 0, 1, 2)
        layout.addLayout(actions)
        self.retry_panel = QFrame()
        self.retry_panel.setFrameShape(QFrame.Shape.StyledPanel)
        retry = QVBoxLayout(self.retry_panel)
        self.retry_text = _label("", "")
        retry.addWidget(self.retry_text)
        buttons = QGridLayout()
        self.retry_again = _button("Nuovo tentativo", self.retry_reset)
        self.retry_solution = _button("Mostra la soluzione", self.retry_show_solution)
        self.retry_exit = _button("Esci da Riprova", self.stop_retry)
        buttons.addWidget(self.retry_again, 0, 0)
        buttons.addWidget(self.retry_solution, 0, 1)
        buttons.addWidget(self.retry_exit, 1, 0, 1, 2)
        retry.addLayout(buttons)
        self.retry_keep = QCheckBox("Conserva l’esito dei tentativi nell’archivio")
        self.retry_keep.setChecked(True)
        retry.addWidget(self.retry_keep)
        layout.addWidget(self.retry_panel)
        return tab

    def _make_queue_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.queue_status = _label("", "muted")
        layout.addWidget(self.queue_status)
        self.queue = QListWidget()
        self.queue.setAccessibleName("Coda delle analisi")
        self.queue.setMinimumHeight(120)
        self.queue.itemDoubleClicked.connect(lambda item: self.open_queue_item(item))
        layout.addWidget(self.queue, 1)
        grid = QGridLayout()
        self.queue_buttons = {
            "up": _button("Su", lambda: self.queue_move(-1), tip="Anticipa la partita selezionata"),
            "down": _button("Giù", lambda: self.queue_move(1), tip="Posticipa la partita selezionata"),
            "cancel": _button("Annulla selezionata", self.queue_cancel),
            "open": _button("Apri", lambda: self.open_queue_item(self.queue.currentItem())),
            "pause": _button("Pausa coda", self.toggle_pause),
            "clear": _button("Annulla tutte", self.queue_cancel_all),
        }
        for index, widget in enumerate(self.queue_buttons.values()):
            grid.addWidget(widget, index // 2, index % 2)
        layout.addLayout(grid)
        return tab

    def _make_lower_area(self) -> QWidget:
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.graph = EvalGraph()
        self.graph.selected.connect(self.show_ply)
        split.addWidget(self.graph)
        self.moves = QListWidget()
        self.moves.setAccessibleName("Cronologia delle mosse con classificazione")
        self.moves.setMinimumWidth(170)
        self.moves.currentRowChanged.connect(lambda row: self.show_ply(row) if row >= 0 else None)
        split.addWidget(self.moves)
        moments = QWidget()
        column = QVBoxLayout(moments)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(_label("Momenti decisivi", "muted"))
        self.moment_list = QListWidget()
        self.moment_list.setAccessibleName("Momenti decisivi")
        self.moment_list.setMinimumWidth(170)
        self.moment_list.itemClicked.connect(lambda item: self.show_ply(item.data(Qt.ItemDataRole.UserRole)))
        self.moment_list.itemActivated.connect(lambda item: self.show_ply(item.data(Qt.ItemDataRole.UserRole)))
        column.addWidget(self.moment_list, 1)
        split.addWidget(moments)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 2)
        split.setStretchFactor(2, 2)
        split.setSizes([560, 220, 220])
        return split

    # Stato e caricamento ---------------------------------------------------------------------------------------
    def profile_key(self) -> str:
        return self.profile.currentData()

    def current_profile(self) -> AnalysisProfile:
        key = self.profile_key()
        return self.controller.custom if key == "custom" else PROFILES[key]

    def clear(self) -> None:
        self.stop_autoplay()
        self.game, self.boards, self.report, self.run, self.token = None, [chess.Board()], None, None, None
        self.ply, self.variation, self.retry = 0, None, None
        self.board.analysis_board = chess.Board()
        self.board.show_arrows()
        self.bar.set_score(None)
        self.graph.set_data([], {}, ())
        self.moves.clear()
        self.moment_list.clear()
        self.continuations.clear()
        self.explanation.clear()
        self.summary.clear()
        self.title.setText("Analisi partita")
        self.players.setText(IDLE_TEXT)
        self.partial.setText("")
        self.partial.setVisible(False)
        self.grade.setText("")
        self.provenance.setText("")
        self.side_notes.setText("")
        for label in self.accuracy_labels.values():
            label.setText("—")
        for label in self.count_labels.values():
            label.setText("0")
        self.progress.setValue(0)
        self.progress_text.setText("")
        self.update_controls()

    def open_game(self, game_id: int, *, start: bool = False, profile: str | None = None) -> None:
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.controller.window.notify(str(exc), "Avviso")
            return
        if self.retry is not None:
            self.stop_retry()
        if profile:
            index = self.profile.findData(profile)
            if index >= 0:
                self.profile.blockSignals(True)
                self.profile.setCurrentIndex(index)
                self.profile.blockSignals(False)
        same = self.game is not None and self.game["id"] == game_id
        self._load(game_id, self.profile_key() if (profile or same) else None, keep=same, start=start)

    def _load(self, game_id: int, profile_key: str | None, *, keep: bool = False, start: bool = False) -> None:
        self.generation += 1
        generation = self.generation

        def read(store):
            game = store.game(game_id)
            runs = persistence.runs_for_game(store, game_id)
            chosen = None
            if profile_key is not None:
                chosen = next((run for run in runs if run["profile"] == profile_key), None)
            elif runs:
                chosen = runs[0]
            source = GameInput(game["id"], game["initial_fen"], tuple(game["moves"]), game["completion"],
                               game["result"], game["white_name"], game["black_name"])
            boards = source.boards()
            evaluations = persistence.run_evals(store, chosen["id"]) if chosen else {}
            positions = []
            for index, board in enumerate(boards):
                position = evaluations.get(index)
                positions.append(position if position is not None and position.key == position_key(board) else None)
            return {"game": game, "runs": runs, "run": chosen, "boards": boards,
                    "report": assess_game(source, positions, boards)}

        def failed(message):
            if generation == self.generation:
                self.progress_text.setText(message)
                self.controller.window.notify(message, "Avviso")

        def show(data):
            if generation != self.generation or fair_play.active:
                return
            self._show_loaded(data, keep)
            if start:
                self.start()

        self.progress_text.setText("Caricamento dell’analisi…")
        self.client.call(read, done=show, failed=failed, guarded=True)

    def _show_loaded(self, data: dict, keep: bool) -> None:
        game = data["game"]
        changed = self.game is None or self.game["id"] != game["id"]
        self.game, self.boards, self.run = game, data["boards"], data["run"]
        if data["run"] is not None and data["run"]["profile"] != self.profile_key():
            self.profile.blockSignals(True)
            self.profile.setCurrentIndex(max(0, self.profile.findData(data["run"]["profile"])))
            self.profile.blockSignals(False)
        if changed:
            self.board.orientation = chess.BLACK if game["user_color"] == "black" else chess.WHITE
            self.token = None
        result = game["result"].replace("1/2-1/2", "½–½")
        self.title.setText(f"{game['white_name']} – {game['black_name']} · {result}")
        self.set_report(data["report"], keep=keep and not changed)
        self.update_progress_from_run()
        state = self.controller.worker_state(game["id"], self.current_profile())
        if state is not None:
            self.token = state["token"]
            self.on_event(state)

    def profile_changed(self, _index: int) -> None:
        self.profile_chosen = True
        key = self.profile_key()
        self.controller.save_setting(SETTING_PROFILE, key)
        if key == "custom" and self.controller.custom is None:
            self.edit_custom()
        if self.game is not None:
            self._load(self.game["id"], key, keep=True)
        self.update_controls()

    def edit_custom(self) -> None:
        dialog = CustomProfileDialog(self, self.controller.custom or PROFILES["standard"])
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        try:
            profile = dialog.profile() if accepted else None
        except AnalysisInputError as exc:
            profile = None
            self.controller.window.notify(str(exc), "Avviso")
        dialog.deleteLater()
        if profile is not None:
            self.controller.custom = profile
            self.controller.save_setting(SETTING_CUSTOM, profile.parameters())
            index = self.profile.findData("custom")
            if self.profile.currentIndex() != index:
                self.profile.setCurrentIndex(index)
        self.update_controls()

    # Comandi dell'analisi --------------------------------------------------------------------------------------
    def start(self, force: bool = False) -> None:
        if self.game is None:
            return
        try:
            fair_play.require_local()
            if not self.game["moves"]:
                raise AnalysisInputError("La partita non contiene mosse da analizzare.")
            profile = self.current_profile()
            if profile is None:
                raise AnalysisInputError("Imposta prima il profilo personalizzato.")
        except (FairPlayError, AnalysisInputError) as exc:
            self.progress_text.setText(str(exc))
            return
        self.token = self.controller.worker.enqueue(self.game["id"], profile, force=force, origin="manual",
                                                    title=self.title.text(), first=True)
        if self.controller.worker.snapshot()["paused"] and self.controller.worker.pause_reason == "user":
            self.controller.worker.resume()
        self.progress_text.setText("Analisi in coda…")
        self.update_controls()

    def toggle_pause(self) -> None:
        worker = self.controller.worker
        if worker.snapshot()["paused"]:
            if fair_play.active:
                return
            worker.resume()
        else:
            worker.pause()
        self.update_controls()

    def cancel(self) -> None:
        if self.token is not None:
            self.controller.worker.cancel(self.token)
        self.update_controls()

    def delete_analysis(self) -> None:
        if self.game is None:
            return
        answer = QMessageBox.question(
            self, "Eliminare le analisi?",
            "Eliminare tutte le analisi complete e i tentativi di questa partita? La partita, il PGN, le note e le "
            "analisi dell’Allenatore restano intatti.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        game_id = self.game["id"]
        if self.token is not None:
            self.controller.worker.cancel(self.token)
        self.client.call(persistence.delete_runs, [game_id], change="analysis",
                         done=lambda count: (self.controller.window.notify(f"Analisi eliminate: {count}."),
                                             self._load(game_id, self.profile_key(), keep=True)),
                         failed=lambda message: self.controller.window.notify(message, "Errore"))

    # Eventi del servizio ---------------------------------------------------------------------------------------
    def on_event(self, event: dict) -> None:
        if fair_play.active:
            return
        if event.get("type") in ("queue", "queued", "state", "progress", "report"):
            self.controller.schedule_queue_refresh()
        if event.get("status") in ("completed", "already", "failed", "cancelled"):
            self.controller.archive.refresh_timer.start()
        if self.game is None or event.get("game_id") != self.game["id"] or event.get("profile") != self.profile_key():
            return
        self.token = event.get("token", self.token)
        report = event.get("report")
        if report is not None and event.get("type") in ("report", "state"):
            self.set_report(report, keep=True)
        self.update_progress(event)
        if event.get("status") in ("completed", "already", "failed", "cancelled"):
            self._load(self.game["id"], self.profile_key(), keep=True)

    def update_progress(self, event: dict) -> None:
        total, done = event.get("total") or 0, event.get("done") or 0
        self.progress.setValue(int(100 * done / total) if total else 0)
        parts = [f"{event.get('label', '')}"]
        if total:
            parts.append(f"{done}/{total} posizioni ({100 * done // total} %)")
        if event.get("current") is not None and event.get("status") == "running":
            parts.append(f"posizione {event['current']}")
        parts.append(PROFILE_LABELS.get(event.get("profile"), ""))
        if event.get("engine"):
            parts.append(event["engine"].split(" · ")[0])
        if event.get("elapsed"):
            parts.append(f"{_duration(event['elapsed'])} trascorsi")
        if event.get("eta"):
            parts.append(f"circa {_duration(event['eta'])} rimanenti")
        if event.get("status") == "waiting":
            parts.append("la partita locale ha la precedenza sul motore")
        if event.get("message") and event.get("status") in ("failed", "cancelled", "already", "suspended"):
            parts.append(event["message"])
        self.progress_text.setText(" · ".join(part for part in parts if part))
        self.update_controls()

    def update_progress_from_run(self) -> None:
        run = self.run
        if run is None:
            self.progress.setValue(0)
            self.progress_text.setText(f"Nessuna analisi {PROFILE_LABELS[self.profile_key()]} salvata per questa "
                                       "partita.")
            return
        total = run["total_positions"]
        self.progress.setValue(int(100 * run["done_positions"] / total) if total else 0)
        text = (f"{persistence.STATUS_LABELS[run['status']]} · {run['done_positions']}/{total} posizioni · "
                f"{PROFILE_LABELS[run['profile']]} · {run['engine_name']}")
        if run["reused_positions"]:
            text += f" · {run['reused_positions']} riusate dalla cache"
        if run["message"]:
            text += f" · {run['message']}"
        self.progress_text.setText(text)

    # Visualizzazione ---------------------------------------------------------------------------------------------
    def set_report(self, report: GameReport, *, keep: bool = False) -> None:
        self.report = report
        game = self.game
        labels = {move.ply: move.label for move in report.moves}
        self.graph.set_data(report.curve(), labels, [moment.ply for moment in report.moments])
        self.moves.blockSignals(True)
        current = self.ply if keep else len(self.boards) - 1
        self.moves.clear()
        start = QListWidgetItem("Posizione iniziale")
        self.moves.addItem(start)
        for move in report.moves:
            item = QListWidgetItem(label_icon(move.label), f"{move.numbered}  {move.symbol}  {move.label}")
            item.setToolTip(move.reason)
            self.moves.addItem(item)
        self.moves.blockSignals(False)
        self.moment_list.clear()
        for moment in report.moments:
            move = report.moves[moment.ply - 1]
            span = f" (semimosse {moment.start}–{moment.end})" if moment.end > moment.start else ""
            item = QListWidgetItem(label_icon(move.label), f"{move.numbered} · {moment.title}{span}")
            item.setData(Qt.ItemDataRole.UserRole, moment.ply)
            item.setToolTip(f"{side_name(moment.color)} · {move.label}")
            self.moment_list.addItem(item)
        if not report.moments:
            self.moment_list.addItem("Nessun momento decisivo individuato.")
        self.update_summary()
        self.show_ply(min(current, len(self.boards) - 1), force=True)
        if game is not None:
            self.players.setText(self.players_text(game))

    def players_text(self, game: dict) -> str:
        def player(color):
            rating = game[f"{color}_rating"]
            name = game[f"{color}_name"] + ("" if rating is None else f" ({rating})")
            return name + (" · tu" if game["user_color"] == color else "")

        opening = (f"{game.get('opening_eco') or '—'} · {game['opening_name']}" if game.get("opening_name")
                   else "Apertura non identificata")
        lines = [f"Bianco: {player('white')}", f"Nero: {player('black')}",
                 f"Risultato: {game['result'].replace('1/2-1/2', '½–½')}"
                 + (f" · {game['termination']}" if game.get("termination") else ""), f"Apertura: {opening}"]
        if game["completion"] != "completed":
            lines.append("Partita non conclusa: l’analisi riguarda le mosse registrate.")
        return "\n".join(lines)

    def update_summary(self) -> None:
        report, game = self.report, self.game
        if report is None or game is None:
            return
        for color in (chess.WHITE, chess.BLACK):
            side = report.sides[color]
            text = _number(side.accuracy)
            if side.accuracy is not None and not report.complete:
                text += " (provv.)"
            self.accuracy_labels[color].setText(text)
            for label in LABELS:
                self.count_labels[(label, color)].setText(str(side.counts.get(label, 0)))
        notes = []
        for color in (chess.WHITE, chess.BLACK):
            side = report.sides[color]
            acpl = "—" if side.acpl is None else f"{side.acpl:.0f} cp ({side.acpl_moves} mosse)"
            notes.append(f"{side_name(color)}: {side.included} mosse nella metrica, {side.excluded} escluse, "
                         f"copertura {side.coverage:.0%}, perdita media {acpl}." + (f" {side.note}" if side.note else ""))
        user = game["user_color"]
        if user in ("white", "black"):
            side = report.sides[user == "white"]
            notes.append(f"La tua precisione ({side_name(user == 'white')}): {_number(side.accuracy)}.")
        notes.append("Precisione RoboChess: metrica propria (RCA-1), non equivalente a Chess.com o Lichess.")
        self.side_notes.setText("\n".join(notes))
        self.partial.setText("" if report.complete else
                             f"Analisi parziale: {report.evaluated} posizioni su {len(report.positions)}. "
                             "I valori non sono definitivi.")
        self.partial.setVisible(not report.complete)
        info = {"opening": (f"{game.get('opening_eco') or '—'} · {game['opening_name']}"
                            if game.get("opening_name") else "")}
        self.summary.setPlainText("\n".join(summary_lines(report, info, self.boards)))
        run = self.run
        if run is not None:
            parameters = run["parameters"]
            stops = sorted({position.stop_reason for position in report.positions if position is not None})
            depths = [position.depth for position in report.positions if position is not None and not position.terminal]
            reached = f"{min(depths)}–{max(depths)}" if depths else "—"
            self.provenance.setText(
                f"Motore: {run['engine_name']} (SHA-256 {run['engine_sha256'][:12]}…) · profilo "
                f"{PROFILE_LABELS[run['profile']]}: profondità {parameters['depth']}, "
                f"{str(parameters['seconds']).replace('.', ',')} s, MultiPV {parameters['multipv']}, "
                f"{parameters['threads']} thread, Hash {parameters['hash_mb']} MB"
                + (f", {parameters['nodes']} nodi" if parameters.get("nodes") else "")
                + f" · profondità raggiunta {reached} · limiti effettivi: "
                + (", ".join(STOP_LABELS.get(stop, stop) for stop in stops) or "—")
                + f" · {run['classification_version']} · {run['accuracy_version']}")
        else:
            self.provenance.setText("Risultati non ancora salvati con questo profilo.")

    def show_ply(self, index: int, *, force: bool = False) -> None:
        if not self.boards or fair_play.active:
            return
        index = max(0, min(int(index), len(self.boards) - 1))
        if index == self.ply and not force and self.variation is None:
            return
        if self.retry is not None and not force:
            self.stop_retry()
        self.variation = None
        self.ply = index
        self.controller.discard_audio()
        self.board.analysis_board = self.boards[index]
        self.board.selected = None
        self.board.update()
        self.moves.blockSignals(True)
        self.moves.setCurrentRow(index)
        self.moves.blockSignals(False)
        self.graph.set_current(index)
        position = self.report.positions[index] if self.report is not None else None
        self.bar.set_score(position.white_score() if position is not None else None, self.board.white_at_bottom())
        self.update_move_tab()
        self.update_arrows()
        self.update_controls()
        if index >= len(self.boards) - 1:
            self.stop_autoplay()

    def update_move_tab(self) -> None:
        report = self.report
        self.continuations.clear()
        self.continuation_lines = []
        self.variation_bar.setVisible(self.variation is not None)
        self.retry_panel.setVisible(self.retry is not None)
        if report is None:
            return
        if self.ply == 0:
            self.grade.setText("Posizione iniziale")
            self.explanation.setPlainText("Seleziona una mossa per vedere classificazione e spiegazione.")
            decision = 0
            played_score = None
        else:
            move = report.moves[self.ply - 1]
            color = QColor(LABEL_COLORS[move.label])
            self.grade.setText(f"{move.symbol}  {move.label} · {move.numbered}")
            self.grade.setStyleSheet(f"background:{color.name()};color:{readable_on(color).name()};"
                                     "border-radius:6px;padding:4px 8px;")
            try:
                self.explanation.setPlainText(explain(report, self.ply, self.boards).text())
            except (ValueError, FairPlayError) as exc:
                self.explanation.setPlainText(str(exc))
            decision = self.ply - 1
            played_score = move.played_score
        if self.ply == 0:
            self.grade.setStyleSheet("")
        position = report.positions[decision]
        board = self.boards[decision]
        if position is None or not position.lines:
            self.continuations_title.setText("Migliori continuazioni · posizione non ancora analizzata"
                                             if position is None else "Posizione conclusa: nessuna continuazione.")
            return
        self.continuations_title.setText(f"Migliori continuazioni prima della mossa ({side_name(board.turn)} al tratto)")
        for rank, line in enumerate(position.lines, start=1):
            moves = []
            probe = board.copy(stack=False)
            for text in line.moves:
                move = chess.Move.from_uci(text)
                if move not in probe.legal_moves:
                    break
                moves.append(move)
                probe.push(move)
            self.continuation_lines.append((decision, moves))
            gap = ""
            if played_score is not None:
                gap = f" · rispetto alla mossa giocata: {score_gap(line.score(), played_score)}"
            wdl = ""
            if line.wdl:
                wdl = " · WDL " + "/".join(f"{value / 10:g}".replace(".", ",") for value in line.wdl) + " %"
            text = (f"{rank}. {italian_line(board, tuple(moves[:8]))}\n{score_text(line.score())} · profondità "
                    f"{line.depth}{wdl}{gap}")
            item = QListWidgetItem(text)
            item.setToolTip("Clic per esplorare la variante su questa scacchiera, senza modificare la partita")
            self.continuations.addItem(item)

    def update_arrows(self) -> None:
        if (not self.arrows.isChecked() or self.report is None or fair_play.active or self.retry is not None
                and not self.retry.get("solution")):
            self.board.show_arrows()
            return
        arrows = []
        if self.retry is not None:
            position = self.report.positions[self.retry["ply"] - 1]
            if position is not None and position.lines:
                arrows.append((chess.Move.from_uci(position.lines[0].moves[0]), ARROW_BEST, False))
            self.board.show_arrows(arrows)
            return
        if self.variation is not None:
            moves, step = self.variation["moves"], self.variation["step"]
            if step < len(moves):
                arrows.append((moves[step], ARROW_BEST, False))
            self.board.show_arrows(arrows)
            return
        if self.ply > 0:
            played = self.boards[self.ply].peek()
            arrows.append((played, ARROW_PLAYED, False))
            before = self.report.positions[self.ply - 1]
            if before is not None and before.lines and before.lines[0].moves[0] != played.uci():
                arrows.append((chess.Move.from_uci(before.lines[0].moves[0]), ARROW_BEST, False))
        after = self.report.positions[self.ply]
        if after is not None and after.lines:
            arrows.append((chess.Move.from_uci(after.lines[0].moves[0]), ARROW_REPLY, True))
        self.board.show_arrows(arrows)

    def update_controls(self) -> None:
        locked = fair_play.active
        loaded = self.game is not None and not locked
        worker = self.controller.worker
        snapshot = worker.snapshot()
        active = self.token is not None and any(item["token"] == self.token for item in snapshot["queue"])
        self.analyse_button.setEnabled(loaded and bool(self.game and self.game["moves"]))
        self.more_button.setEnabled(loaded)
        has_report = loaded and self.report is not None and self.report.evaluated > 0
        for action in self.export_actions:
            action.setEnabled(has_report)
        self.force_action.setEnabled(loaded)
        self.delete_action.setEnabled(loaded and self.run is not None)
        self.cancel_button.setEnabled(active)
        self.pause_button.setText("Riprendi" if snapshot["paused"] else "Pausa")
        self.pause_button.setEnabled(not locked and (bool(snapshot["queue"]) or snapshot["paused"]))
        self.queue_buttons["pause"].setText("Riprendi coda" if snapshot["paused"] else "Pausa coda")
        self.queue_buttons["pause"].setEnabled(self.pause_button.isEnabled())
        last = len(self.boards) - 1
        for key in ("first", "back"):
            self.nav_buttons[key].setEnabled(loaded and self.ply > 0)
        for key in ("forward", "last"):
            self.nav_buttons[key].setEnabled(loaded and self.ply < last)
        self.nav_buttons["play"].setEnabled(loaded and last > 0)
        self.nav_buttons["rotate"].setEnabled(not locked)
        errors, moments = self._targets("error"), self._targets("moment")
        self.nav_buttons["error_back"].setEnabled(loaded and any(ply < self.ply for ply in errors))
        self.nav_buttons["error_forward"].setEnabled(loaded and any(ply > self.ply for ply in errors))
        self.nav_buttons["moment_back"].setEnabled(loaded and any(ply < self.ply for ply in moments))
        self.nav_buttons["moment_forward"].setEnabled(loaded and any(ply > self.ply for ply in moments))
        move = self.report.moves[self.ply - 1] if self.report is not None and self.ply > 0 else None
        # Riprova usa i parametri dell'analisi salvata: si abilita quando l'esecuzione è stata ricaricata.
        self.retry_button.setEnabled(loaded and move is not None and move.label in ERRORS and self.retry is None
                                     and self.run is not None and self.report.positions[self.ply - 1] is not None)
        self.speak_move_button.setEnabled(loaded and move is not None and move.label != MISSING)
        self.coach_button.setEnabled(loaded)
        self.speak_summary_button.setEnabled(has_report)
        self.speak_moments_button.setEnabled(has_report and bool(self.report.moments))
        self.customize.setEnabled(not locked)
        self.profile.setEnabled(not locked)
        self.arrows.setEnabled(not locked)

    def _targets(self, kind: str) -> list[int]:
        if self.report is None:
            return []
        if kind == "error":
            return [move.ply for move in self.report.moves if move.label in ERRORS]
        return [moment.ply for moment in self.report.moments]

    # Navigazione --------------------------------------------------------------------------------------------------
    def jump(self, kind: str, direction: int) -> None:
        targets = self._targets(kind)
        candidates = [ply for ply in targets if (ply > self.ply if direction > 0 else ply < self.ply)]
        if candidates:
            self.show_ply(min(candidates) if direction > 0 else max(candidates))

    def toggle_autoplay(self) -> None:
        if self.autoplay.isActive():
            self.stop_autoplay()
            return
        if self.ply >= len(self.boards) - 1:
            self.show_ply(0)
        self.autoplay.start()
        self.nav_buttons["play"].setText("⏸")

    def stop_autoplay(self) -> None:
        self.autoplay.stop()
        if hasattr(self, "nav_buttons"):
            self.nav_buttons["play"].setText("▶")

    def autoplay_step(self) -> None:
        self.show_ply(self.ply + 1)

    def rotate(self) -> None:
        self.board.orientation = not self.board.white_at_bottom()
        self.board.update()
        position = self.report.positions[self.ply] if self.report is not None and self.variation is None else None
        self.bar.set_score(position.white_score() if position is not None else self.bar.score,
                           self.board.white_at_bottom())

    # Varianti -----------------------------------------------------------------------------------------------------
    def explore(self, row: int) -> None:
        if fair_play.active or not 0 <= row < len(self.continuation_lines) or self.retry is not None:
            return
        base, moves = self.continuation_lines[row]
        if not moves:
            return
        self.stop_autoplay()
        self.variation = {"base": base, "moves": moves, "step": 0, "row": row}
        self.variation_step(0)

    def variation_step(self, delta: int) -> None:
        if self.variation is None:
            return
        variation = self.variation
        variation["step"] = max(0, min(len(variation["moves"]), variation["step"] + delta))
        board = self.boards[variation["base"]].copy()
        for move in variation["moves"][:variation["step"]]:
            board.push(move)
        self.board.analysis_board = board
        self.board.update()
        base = self.boards[variation["base"]]
        shown = italian_line(base, tuple(variation["moves"][:variation["step"]])) or "posizione di partenza"
        self.variation_text.setText(f"Variante {variation['row'] + 1}: {shown} "
                                    f"({variation['step']}/{len(variation['moves'])})")
        self.variation_bar.setVisible(True)
        self.update_arrows()

    def leave_variation(self) -> None:
        self.variation = None
        self.show_ply(self.ply, force=True)

    # Riprova la mossa ---------------------------------------------------------------------------------------------
    def retry_profile(self) -> AnalysisProfile:
        if self.run is not None:
            return AnalysisProfile.from_parameters(self.run["profile"], self.run["parameters"])
        return self.current_profile()

    def start_retry(self) -> None:
        if self.report is None or self.ply == 0 or self.run is None:
            return
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.controller.window.notify(str(exc), "Avviso")
            return
        move = self.report.moves[self.ply - 1]
        if move.label not in ERRORS:
            return
        self.stop_autoplay()
        self.variation = None
        board = self.boards[self.ply - 1].copy()
        self.retry = {"ply": self.ply, "board": board, "future": None, "result": None, "solution": False,
                      "original": move}
        self.board.analysis_board = board.copy()
        self.board.selected = None
        self.board.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.board.orientation = board.turn
        self.bar.set_score(None)
        self.explanation.setPlainText("Soluzione e frecce nascoste. Scegli una mossa sulla scacchiera: clic sul pezzo "
                                      "e poi sulla casa di arrivo.")
        self.continuations.clear()
        self.continuations_title.setText("Continuazioni nascoste durante il tentativo.")
        self.grade.setText(f"Riprova · {move.numbered}")
        self.grade.setStyleSheet("")
        self.retry_text.setText(f"Trova una mossa migliore di {move.san} per il {side_name(move.color)}. "
                                "Sono accettate tutte le alternative valide secondo il motore.")
        self.retry_panel.setVisible(True)
        self.retry_solution.setEnabled(True)
        self.retry_again.setEnabled(False)
        self.side.setCurrentIndex(1)
        self.update_arrows()
        self.update_controls()

    def board_clicked(self, square: int) -> None:
        retry = self.retry
        if retry is None or retry["future"] is not None or fair_play.active:
            return
        board = retry["board"]
        selected = self.board.selected
        piece = board.piece_at(square)
        if selected is None or (piece is not None and piece.color == board.turn and square != selected):
            self.board.selected = square if piece is not None and piece.color == board.turn else None
            self.board.update()
            return
        move = chess.Move(selected, square)
        if board.piece_type_at(selected) == chess.PAWN and chess.square_rank(square) in (0, 7):
            move = chess.Move(selected, square, promotion=chess.QUEEN)
        self.board.selected = None
        if move not in board.legal_moves:
            self.retry_text.setText("Mossa non legale in questa posizione: scegline un’altra.")
            self.board.update()
            return
        before = self.report.positions[retry["ply"] - 1]
        try:
            future = self.controller.worker.evaluate_move(board, move, self.retry_profile(), before)
        except (FairPlayError, AnalysisInputError) as exc:
            self.retry_text.setText(str(exc))
            return
        retry["future"] = future
        shown = board.copy()
        shown.push(move)
        self.board.analysis_board = shown
        self.board.update()
        self.retry_text.setText(f"Valutazione di {italian_san(board, move)} con Stockfish (stessi parametri "
                                "dell’analisi)…")
        future.add_done_callback(lambda finished: self.controller.bridge.retry_done.emit(finished))

    def retry_finished(self, future) -> None:
        retry = self.retry
        if retry is None or retry["future"] is not future or fair_play.active:
            return
        retry["future"] = None
        self.retry_again.setEnabled(True)
        if future.cancelled():
            self.retry_text.setText("Valutazione annullata.")
            return
        error = future.exception()
        if error is not None:
            self.retry_text.setText(f"Valutazione non riuscita: {error}")
            return
        result = future.result()
        retry["result"] = result
        board = retry["board"]
        move = chess.Move.from_uci(result.move)
        original = retry["original"]
        verdict = "Corretto: alternativa valida." if result.accepted else "Non ancora: la mossa resta imprecisa."
        lines = [f"{italian_san(board, move)} · {result.label} — {verdict}", result.reason,
                 f"Tua mossa: {score_text(result.played) if result.played is not None else '—'} · mossa originale "
                 f"{original.san}: {score_text(original.played_score) if original.played_score is not None else '—'} "
                 f"({original.label}) · migliore: {score_text(result.best) if result.best is not None else '—'}"]
        if result.position.lines:
            after = board.copy()
            after.push(move)
            reply = [chess.Move.from_uci(text) for text in result.position.lines[0].moves[:4]]
            lines.append(f"Risposta prevista: {italian_line(after, tuple(reply))}")
        self.retry_text.setText("\n".join(lines))
        if self.retry_keep.isChecked() and self.game is not None and self.run is not None:
            game_id, ply = self.game["id"], retry["ply"]
            key = self.report.positions[ply - 1].key
            self.client.call(persistence.save_attempt, game_id, ply, key, self.run["params_key"], result.move,
                             result.label, result.accepted)

    def retry_reset(self) -> None:
        if self.retry is None:
            return
        self.retry.update(future=None, result=None, solution=False)
        self.board.analysis_board = self.retry["board"].copy()
        self.board.selected = None
        self.board.update()
        self.retry_text.setText("Nuovo tentativo: scegli una mossa.")
        self.update_arrows()

    def retry_show_solution(self) -> None:
        if self.retry is None or fair_play.active:
            return
        self.retry["solution"] = True
        position = self.report.positions[self.retry["ply"] - 1]
        board = self.retry["board"]
        if position is not None and position.lines:
            moves = [chess.Move.from_uci(text) for text in position.lines[0].moves[:6]]
            self.retry_text.setText(f"Soluzione del motore: {italian_line(board, tuple(moves))} · "
                                    f"{score_text(position.lines[0].score())}")
        self.board.analysis_board = board.copy()
        self.board.update()
        self.update_arrows()

    def stop_retry(self) -> None:
        if self.retry is None:
            return
        future = self.retry.get("future")
        if future is not None:
            future.cancel()
        self.retry = None
        self.board.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.board.selected = None
        if self.game is not None:
            self.board.orientation = chess.BLACK if self.game["user_color"] == "black" else chess.WHITE
        self.retry_panel.setVisible(False)
        self.show_ply(self.ply, force=True)

    # Voce, Allenatore, coda, esportazione ---------------------------------------------------------------------
    def speak_move(self) -> None:
        if self.report is None or self.ply == 0:
            return
        text = spoken_move(self.report, self.ply, self.boards)
        after = self.report.positions[self.ply]
        if after is not None and after.lines and self.report.moves[self.ply - 1].label in ERRORS:
            reply = chess.Move.from_uci(after.lines[0].moves[0])
            text += (f" La risposta più forte dell’avversario muove da {chess.square_name(reply.from_square)} a "
                     f"{chess.square_name(reply.to_square)}.")
        self.controller.say(text)

    def speak_summary(self) -> None:
        if self.report is not None:
            self.controller.say(spoken_summary(self.report))

    def speak_moments(self) -> None:
        if self.report is None:
            return
        parts = [f"mossa {self.report.moves[moment.ply - 1].fullmove} del "
                 f"{side_name(moment.color)}: {moment.title.lower()}" for moment in self.report.moments]
        self.controller.say("Momenti decisivi: " + "; ".join(parts) + ".")

    def open_coach(self) -> None:
        if self.game is not None:
            self.controller.archive.open_in_coach(self.game, self.ply)

    def refresh_queue(self, snapshot: dict) -> None:
        current = self.queue.currentItem().data(Qt.ItemDataRole.UserRole) if self.queue.currentItem() else None
        self.queue.clear()
        for item in snapshot["queue"] + snapshot["finished"][:20]:
            done = f" · {item['done']}/{item['total']}" if item["total"] else ""
            entry = QListWidgetItem(f"{item['title'] or 'Partita ' + str(item['game_id'])} · "
                                    f"{PROFILE_LABELS[item['profile']]} · {item['label']}{done}")
            entry.setData(Qt.ItemDataRole.UserRole, item["token"])
            entry.setData(Qt.ItemDataRole.UserRole + 1, item["game_id"])
            entry.setData(Qt.ItemDataRole.UserRole + 2, item["status"] in ("queued", "loading", "running", "waiting",
                                                                            "paused", "suspended"))
            if item["message"]:
                entry.setToolTip(item["message"])
            self.queue.addItem(entry)
            if item["token"] == current:
                self.queue.setCurrentItem(entry)
        counts = {}
        for item in snapshot["queue"] + snapshot["finished"]:
            counts[item["label"]] = counts.get(item["label"], 0) + 1
        state = "Coda in pausa" if snapshot["paused"] else "Coda attiva"
        if snapshot["reason"] == "fair_play":
            state = "Coda sospesa dal Fair Play"
        summary = ", ".join(f"{label.lower()} {count}" for label, count in counts.items())
        self.queue_status.setText(f"{state} · un solo processo Stockfish · {summary or 'nessuna attività'}")
        self.update_controls()

    def _queue_token(self) -> int | None:
        item = self.queue.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def queue_move(self, delta: int) -> None:
        token = self._queue_token()
        if token is not None:
            self.controller.worker.move(token, delta)

    def queue_cancel(self) -> None:
        token = self._queue_token()
        if token is not None:
            self.controller.worker.cancel(token)

    def queue_cancel_all(self) -> None:
        if not self.controller.worker.snapshot()["queue"]:
            return
        answer = QMessageBox.question(self, "Annullare la coda?", "Annullare tutte le analisi in attesa o in corso? "
                                      "Le posizioni già salvate restano nell’archivio.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.controller.worker.cancel_all()

    def open_queue_item(self, item) -> None:
        if item is not None:
            self.open_game(item.data(Qt.ItemDataRole.UserRole + 1))

    def export(self, kind: str) -> None:
        if self.report is None or self.game is None:
            return
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.controller.window.notify(str(exc), "Avviso")
            return
        suffix = {"pgn": "pgn", "html": "html", "csv": "csv", "json": "json", "pdf": "pdf"}[kind]
        filters = {"pgn": "PGN (*.pgn)", "html": "HTML (*.html)", "csv": "CSV (*.csv)", "json": "JSON (*.json)",
                   "pdf": "PDF (*.pdf)"}[kind]
        path, _ = QFileDialog.getSaveFileName(self, "Esporta l’analisi", f"analisi-partita.{suffix}", filters)
        if not path:
            return
        self.write_export(kind, Path(path))

    def write_export(self, kind: str, path: Path) -> Path:
        fair_play.require_local()
        game, report, run = self.game, self.report, self.run
        if kind == "pgn":
            path.write_text(annotated_pgn(game, report, self.boards, run), encoding="utf-8")
        elif kind == "html":
            path.write_text(html_report(game, report, self.boards, run), encoding="utf-8")
        elif kind == "csv":
            path.write_text(csv_text(report), encoding="utf-8-sig")
        elif kind == "json":
            path.write_text(json.dumps(json_data(game, report, self.boards, run), ensure_ascii=False, indent=1),
                            encoding="utf-8")
        else:
            from PySide6.QtGui import QPageSize, QTextDocument
            from PySide6.QtPrintSupport import QPrinter

            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            printer.setOutputFileName(str(path))
            document = QTextDocument()
            document.setHtml(html_report(game, report, self.boards, run))
            document.print_(printer)
        self.controller.window.notify(f"Analisi esportata: {path.name}")
        return path

    # Fair Play e tema ---------------------------------------------------------------------------------------------
    def set_locked(self, locked: bool) -> None:
        if locked:
            self.stop_autoplay()
            if self.retry is not None:
                self.stop_retry()
            game = self.game["id"] if self.game else None
            self.clear()
            self.restore_game = game
            self.stack.setCurrentWidget(self.locked)
        else:
            self.stack.setCurrentWidget(self.content_area)
            game = getattr(self, "restore_game", None)
            self.restore_game = None
            if game is not None:
                self.open_game(game)
        self.update_controls()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.bar.set_theme(theme)
        self.graph.set_theme(theme)


class AnalysisController(QObject):
    """Unico punto di accesso all'analisi completa per finestra, archivio, voce, web e Fair Play."""

    def __init__(self, window, archive):
        super().__init__(window)
        self.window = window
        self.archive = archive
        self.client = archive.client
        self.service = archive.service
        self.bridge = Bridge(self)
        self.local_busy = Event()
        self.executable = window.engine_field.text().strip() if hasattr(window, "engine_field") else ""
        self.custom: AnalysisProfile | None = None
        self.auto_mode, self.auto_profile = "off", "quick"
        self.worker = AnalysisWorker(self.service, lambda: self.executable, notify=self.bridge.event.emit,
                                     hold=self.local_busy.is_set)
        self.page = AnalysisPage(self)
        # Gli eventi di avanzamento arrivano a ogni ricerca (anche ogni 15 ms con il profilo Rapida): la pagina li
        # riceve aggregati al massimo ogni 300 ms; gli stati finali passano subito.
        self.pending: dict[int, dict] = {}
        self.event_timer = QTimer(self)
        self.event_timer.setSingleShot(True)
        self.event_timer.setInterval(EVENT_INTERVAL_MS)
        self.event_timer.timeout.connect(self.flush_events)
        self.bridge.event.connect(self.receive_event)
        self.bridge.retry_done.connect(self.page.retry_finished)
        self.queue_timer = QTimer(self)
        self.queue_timer.setSingleShot(True)
        self.queue_timer.setInterval(300)
        self.queue_timer.timeout.connect(self.refresh_queue)
        self.busy_timer = QTimer(self)
        self.busy_timer.setInterval(150)
        self.busy_timer.timeout.connect(self.watch_local_game)
        self.busy_timer.start()
        self.settings_widgets: dict = {}
        self.client.call(self._startup, done=self._started,
                         failed=lambda message: window.notify(f"Analisi: {message}", "Avviso"))

    @staticmethod
    def _startup(store):
        recovered = persistence.mark_interrupted(store)
        return {"recovered": recovered, "auto": store.setting(SETTING_AUTO, {}),
                "profile": store.setting(SETTING_PROFILE, "standard"), "custom": store.setting(SETTING_CUSTOM)}

    def _started(self, data: dict) -> None:
        if data["recovered"]:
            self.window.notify(f"Analisi: {data['recovered']} elaborazioni interrotte da una chiusura imprevista "
                               "sono parziali e riprendibili.", "Avviso")
        try:
            if isinstance(data["custom"], dict):
                self.custom = AnalysisProfile.from_parameters("custom", data["custom"])
        except AnalysisInputError:
            self.custom = None
        auto = data["auto"] if isinstance(data["auto"], dict) else {}
        if auto.get("mode") in dict(AUTO_MODES):
            self.auto_mode = auto["mode"]
        if auto.get("profile") in PROFILES:
            self.auto_profile = auto["profile"]
        # La preferenza salvata non sostituisce una scelta fatta nel frattempo dall'utilizzatore.
        if not self.page.profile_chosen:
            index = self.page.profile.findData(data["profile"] if data["profile"] in PROFILE_LABELS else "standard")
            self.page.profile.blockSignals(True)
            self.page.profile.setCurrentIndex(max(0, index))
            self.page.profile.blockSignals(False)
        self.sync_settings_widgets()

    def receive_event(self, event: dict) -> None:
        if fair_play.active:
            self.pending.clear()
            return
        token = event.get("token")
        if event.get("type") in ("progress", "report") and event.get("status") == "running":
            previous = self.pending.get(token)
            if previous is not None and "report" in previous and "report" not in event:
                event = {**event, "type": "report", "report": previous["report"]}
            self.pending[token] = event
            if not self.event_timer.isActive():
                self.event_timer.start()
            return
        self.pending.pop(token, None)
        self.page.on_event(event)

    def flush_events(self) -> None:
        events, self.pending = list(self.pending.values()), {}
        if fair_play.active:
            return
        for event in events:
            self.page.on_event(event)

    def save_setting(self, key: str, value) -> None:
        self.client.call(lambda store: store.set_setting(key, value))

    # Motore e partita locale ----------------------------------------------------------------------------------
    def watch_local_game(self) -> None:
        if hasattr(self.window, "engine_field"):
            self.executable = self.window.engine_field.text().strip()
        busy = self.window.future is not None or self.window.preflight is not None
        if busy and not self.local_busy.is_set():
            self.local_busy.set()
            self.worker.preempt()
        elif not busy and self.local_busy.is_set():
            self.local_busy.clear()
            with self.worker.condition:
                self.worker.condition.notify_all()

    def worker_state(self, game_id: int, profile: AnalysisProfile | None) -> dict | None:
        snapshot = self.worker.snapshot()
        for item in snapshot["queue"]:
            if item["game_id"] == game_id and profile is not None and item["profile"] == profile.key:
                return item
        return None

    # Coda --------------------------------------------------------------------------------------------------------
    def enqueue(self, game_ids, *, origin: str = "batch", profile: AnalysisProfile | None = None) -> int:
        fair_play.require_local()
        profile = profile or self.page.current_profile()
        if profile is None:
            raise AnalysisInputError("Imposta prima il profilo personalizzato.")
        for game_id in game_ids:
            self.worker.enqueue(int(game_id), profile, origin=origin)
        self.schedule_queue_refresh()
        return len(game_ids)

    def auto_enqueue(self, kind: str, game_id: int, completed: bool) -> None:
        """Analisi automatica dopo la partita: facoltativa, disattivata per impostazione predefinita."""
        if not completed or self.auto_mode == "off" or game_id is None:
            return
        if self.auto_mode not in ("all", kind):
            return
        # La partita online arriva qui solo dopo la conclusione confermata dal server; finché il Fair Play è
        # attivo la coda resta ferma e riparte al suo rilascio.
        self.worker.enqueue(int(game_id), PROFILES[self.auto_profile], origin=f"auto-{kind}")
        self.schedule_queue_refresh()

    def schedule_queue_refresh(self) -> None:
        if not self.queue_timer.isActive():
            self.queue_timer.start()

    def refresh_queue(self) -> None:
        if fair_play.active:
            return
        self.page.refresh_queue(self.worker.snapshot())

    # Impostazioni ---------------------------------------------------------------------------------------------
    def settings_group(self) -> QGroupBox:
        group = QGroupBox("Analisi automatica delle partite concluse")
        form = QFormLayout(group)
        mode = QComboBox()
        for key, text in AUTO_MODES:
            mode.addItem(text, key)
        mode.setAccessibleName("Analizza automaticamente le partite concluse")
        profile = QComboBox()
        for key in ("quick", "standard", "deep"):
            profile.addItem(PROFILE_LABELS[key], key)
        profile.setAccessibleName("Profilo dell’analisi automatica")
        form.addRow("Analizza automaticamente", mode)
        form.addRow("Profilo", profile)
        note = _label("Disattivata per impostazione predefinita. Le partite online sono analizzate solo dopo la "
                      "conclusione confermata dal server e il rilascio del blocco Fair Play. Una sola analisi alla "
                      "volta; la partita locale ha sempre la precedenza sul motore.", "muted")
        form.addRow(note)
        self.settings_widgets = {"mode": mode, "profile": profile}
        mode.currentIndexChanged.connect(lambda _index: self._store_auto())
        profile.currentIndexChanged.connect(lambda _index: self._store_auto())
        self.sync_settings_widgets()
        return group

    def sync_settings_widgets(self) -> None:
        widgets = self.settings_widgets
        if not widgets:
            return
        for key, value in (("mode", self.auto_mode), ("profile", self.auto_profile)):
            widgets[key].blockSignals(True)
            widgets[key].setCurrentIndex(max(0, widgets[key].findData(value)))
            widgets[key].blockSignals(False)

    def _store_auto(self) -> None:
        self.auto_mode = self.settings_widgets["mode"].currentData()
        self.auto_profile = self.settings_widgets["profile"].currentData()
        self.save_setting(SETTING_AUTO, {"mode": self.auto_mode, "profile": self.auto_profile})

    # Voce, Fair Play, web, chiusura -----------------------------------------------------------------------------
    def say(self, text: str) -> None:
        if fair_play.active:
            return
        self.window.voice_panel.discard_category("analysis")
        self.window.voice_panel.say(text, "analysis")
        self.window.notify(text)

    def discard_audio(self) -> None:
        if hasattr(self.window, "voice_panel"):
            self.window.voice_panel.discard_category("analysis")

    def set_locked(self, locked: bool) -> None:
        if locked:
            self.worker.pause("fair_play")
        else:
            self.worker.resume(reason="fair_play")
        self.page.set_locked(locked)
        if not locked:
            self.schedule_queue_refresh()

    def apply_theme(self, theme: Theme) -> None:
        self.page.apply_theme(theme)

    def web_snapshot(self):
        """Analisi completate per la vista web locale in sola lettura (stesso servizio, stesso database)."""
        def read(store):
            rows = store.connection.execute(
                "SELECT r.id, r.profile, r.status, r.summary, r.engine_name, r.updated_at, r.accuracy_version, "
                "g.white_name, g.black_name, g.result, g.sort_date FROM analysis_runs r JOIN games g ON g.id = r.game_id "
                "WHERE r.status IN ('completed', 'partial') ORDER BY r.updated_at DESC LIMIT 30").fetchall()
            return {"runs": [{**dict(row), "summary": json.loads(row["summary"] or "{}")}
                             for row in rows], "counts": persistence.counts(store)}

        return self.service.submit(read, guarded=True)

    def shutdown(self) -> None:
        self.event_timer.stop()
        self.pending.clear()
        self.busy_timer.stop()
        self.queue_timer.stop()
        self.page.stop_autoplay()
        self.worker.shutdown()
