"""Interfaccia Qt dell'archivio: controller condiviso, «Le mie partite», riproduzione e pannello della Dashboard.

La finestra principale crea un solo `ArchiveController`. Le pagine leggono il database solo attraverso il
servizio in background; durante una partita online le letture sono bloccate dal Fair Play.
"""
from __future__ import annotations

from io import StringIO
from pathlib import Path
import shutil
import tempfile

import chess
import chess.pgn
from PySide6.QtCore import QAbstractTableModel, QDate, QModelIndex, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit,
    QPushButton, QSlider, QSpinBox, QSplitter, QStackedWidget, QTableView, QVBoxLayout, QWidget,
)

from .archive_model import (
    CATEGORY_LABELS, COLOR_LABELS, COMPLETION_LABELS, MODE_LABELS, OUTCOME_LABELS, PLATFORM_LABELS, RecordError,
    replay,
)
from .archive_openings import SOURCE_LABELS, UNIDENTIFIED
from .difficulty import archived_opponent_text
from .robotics.hybrid import CONFIGURATIONS
from .archive_recorder import ARCHIVE_ID, STARTED, LocalRecorder, local_snapshot, record_from_online, save_local
from .archive_service import ArchiveClient, ArchiveService
from .archive_stats import ArchiveStatistics, spoken_summary
from .archive_store import PAGE_SIZE, ArchiveFilter, ArchiveStore, default_paths
from .coach_explain import italian_san
from .design import DEFAULT_THEME, Theme, scroll_area
from .fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play
from .views import BoardView


LOCKED = (f"{FAIR_PLAY_MESSAGE}\n\nArchivio, statistiche e riproduzioni non sono disponibili durante una partita "
          "online. La partita in corso verrà archiviata dopo la conclusione confermata dal server.")
EMPTY = ("L’archivio non contiene ancora partite.\n\nLe partite locali vengono salvate automaticamente. "
         "Per recuperare le partite precedenti apri «Importa partite».")
NO_MATCH = "Nessuna partita corrisponde ai filtri. Usa «Azzera filtri» per vederle tutte."
OUTCOME_SHORT = {"win": "V", "draw": "P", "loss": "S"}


def _button(text: str, slot, name: str = "", tip: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    if tip:
        widget.setToolTip(tip)
    widget.clicked.connect(lambda checked=False: slot())
    return widget


def _label(text: str = "", name: str = "", wrap: bool = True) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


class FittedLabel(QLabel):
    """Etichetta a capo che richiede l'altezza del proprio testo: in un'area scorrevole fa scorrere il riquadro
    invece di essere schiacciata (il minimo predefinito di QLabel è una sola riga)."""

    def __init__(self, text: str = "", name: str = ""):
        super().__init__(text)
        self.setObjectName(name)
        self.setWordWrap(True)

    def setText(self, text: str) -> None:
        super().setText(text)
        self._fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        height = self.heightForWidth(max(1, self.width()))
        if height > 0 and height != self.minimumHeight():
            self.setMinimumHeight(height)


def _title(text: str) -> QLabel:
    return _label(text, "pageTitle", wrap=False)


def date_text(value: str | None, *, time: bool = True) -> str:
    if not value:
        return "—"
    day = f"{value[8:10]}/{value[5:7]}/{value[0:4]}" if len(value) >= 10 else value
    return f"{day} {value[11:16]}" if time and len(value) >= 16 else day


def result_text(row: dict) -> str:
    if row["completion"] != "completed":
        return COMPLETION_LABELS[row["completion"]]
    result = row["result"].replace("1/2-1/2", "½–½")
    if row["user_outcome"]:
        return f"{OUTCOME_LABELS[row['user_outcome']]} · {result}"
    return result


def opponent_text(row: dict) -> str:
    if row.get("opponent_name"):
        return row["opponent_name"]
    return f"{row['white_name']} – {row['black_name']}"


def rating_text(row: dict) -> str:
    user, other = row.get("user_rating"), row.get("opponent_rating")
    if user is None and other is None:
        return "—"
    return f"{user if user is not None else '—'} / {other if other is not None else '—'}"


ANALYSIS_STATUS = {"queued": "In attesa", "running": "In corso", "paused": "In attesa", "partial": "Parziale",
                   "completed": "Completata", "failed": "Errore", "cancelled": "Parziale"}
PROFILE_SHORT = {"quick": "Rapida", "standard": "Standard", "deep": "Approfondita", "custom": "Personalizzata"}


def analysis_text(row: dict) -> str:
    """Stato dell'ultima analisi completa; le analisi puntuali dell'Allenatore sono indicate a parte."""
    run = row.get("analysis_run")
    coach = f"{row['analyses']} posizioni dell’Allenatore" if row.get("analyses") else ""
    if not run:
        return coach or "Non analizzata"
    status, profile, done, total = run.split("|")
    text = f"{ANALYSIS_STATUS.get(status, status)} · {PROFILE_SHORT.get(profile, profile)}"
    if status != "completed":
        text += f" {done}/{total}"
    return text


def move_count(plies: int) -> int:
    return (plies + 1) // 2


class GamesModel(QAbstractTableModel):
    COLUMNS = (("Data", "date"), ("Avversario", "opponent"), ("Colore", "color"), ("Provenienza", "platform"),
               ("Apertura", "opening"), ("Rating (tu / avv.)", "rating"), ("Risultato", "result"),
               ("Mosse", "plies"), ("Modalità", "mode"), ("Analisi", "analysis"))

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.rows: list[dict] = []
        self.total = 0
        self.loading = False

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.COLUMNS[section][0]
        return None

    def cell(self, row: dict, key: str) -> str:
        if key == "date":
            return date_text(row["sort_date"])
        if key == "opponent":
            return opponent_text(row)
        if key == "color":
            return COLOR_LABELS[row["user_color"]]
        if key == "platform":
            return PLATFORM_LABELS[row["platform"]]
        if key == "opening":
            return f"{row['eco']} · {row['opening']}" if row["opening"] else UNIDENTIFIED
        if key == "rating":
            return rating_text(row)
        if key == "result":
            return result_text(row)
        if key == "plies":
            return str(move_count(row["ply_count"]))
        if key == "mode":
            return MODE_LABELS[row["mode"]]
        return analysis_text(row)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        key = self.COLUMNS[index.column()][1]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return self.cell(row, key)
        if role == Qt.ItemDataRole.UserRole:
            return row["id"]
        if role == Qt.ItemDataRole.TextAlignmentRole and key in ("plies", "rating"):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None

    def canFetchMore(self, parent=QModelIndex()):
        return not parent.isValid() and not self.loading and len(self.rows) < self.total

    def fetchMore(self, parent=QModelIndex()):
        if self.canFetchMore(parent):
            self.page.load_more()

    def reset(self, rows: list[dict], total: int):
        self.beginResetModel()
        self.rows, self.total = list(rows), total
        self.endResetModel()

    def append(self, rows: list[dict]):
        if rows:
            self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(rows) - 1)
            self.rows.extend(rows)
            self.endInsertRows()

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        self.page.set_sort(self.COLUMNS[column][1], order == Qt.SortOrder.DescendingOrder)


class FilterBar(QWidget):
    """Filtri combinabili condivisi da elenco e statistiche."""
    changed = Signal()

    def __init__(self, *, advanced: bool = True):
        super().__init__()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.changed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        first = QHBoxLayout()
        self.text = QLineEdit()
        self.text.setPlaceholderText("Cerca giocatori, apertura, note…")
        self.text.setClearButtonEnabled(True)
        self.text.setAccessibleName("Cerca nell’archivio")
        self.profile = QComboBox()
        self.profile.setAccessibleName("Profilo giocatore")
        # Segue il profilo attivo finché l'utilizzatore non ne sceglie uno.
        self.profile_chosen = False
        self.profile.activated.connect(lambda _index: setattr(self, "profile_chosen", True))
        # Le liste di valori sono stringhe separate da virgole: Qt non conserva le tuple Python nei dati.
        self.platform = self._combo("Provenienza", [("Tutte le provenienze", "")] +
                                    [(label, key) for key, label in PLATFORM_LABELS.items()])
        self.outcome = self._combo("Risultato", [("Tutti i risultati", ""), ("Vittorie", "win"),
                                                 ("Patte", "draw"), ("Sconfitte", "loss"),
                                                 ("Senza esito per il profilo", "none")])
        self.color = self._combo("Colore", [("Bianco e Nero", ""), ("Bianco", "white"), ("Nero", "black")])
        self.category = self._combo("Categoria temporale", [("Tutte le cadenze", "")] +
                                    [(label, key) for key, label in CATEGORY_LABELS.items()])
        first.addWidget(self.text, 2)
        for widget in (self.profile, self.platform, self.outcome, self.color, self.category):
            first.addWidget(widget, 1)
        layout.addLayout(first)
        second = QHBoxLayout()
        self.date_check = QCheckBox("Periodo")
        self.date_from = QDateEdit(QDate.currentDate().addYears(-1))
        self.date_to = QDateEdit(QDate.currentDate())
        for edit in (self.date_from, self.date_to):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("dd/MM/yyyy")
            edit.setEnabled(False)
        self.date_from.setAccessibleName("Data iniziale")
        self.date_to.setAccessibleName("Data finale")
        self.date_check.toggled.connect(self.date_from.setEnabled)
        self.date_check.toggled.connect(self.date_to.setEnabled)
        second.addWidget(self.date_check)
        second.addWidget(self.date_from)
        second.addWidget(QLabel("–"))
        second.addWidget(self.date_to)
        self.more = QPushButton("Altri filtri")
        self.more.setCheckable(True)
        self.reset_button = _button("Azzera filtri", self.reset)
        second.addStretch()
        second.addWidget(self.more)
        second.addWidget(self.reset_button)
        layout.addLayout(second)
        self.extra = QWidget()
        grid = QGridLayout(self.extra)
        grid.setContentsMargins(0, 0, 0, 0)
        self.opponent = QLineEdit()
        self.opponent.setPlaceholderText("Avversario")
        self.opening = QLineEdit()
        self.opening.setPlaceholderText("Apertura (nome)")
        self.eco = QLineEdit()
        self.eco.setPlaceholderText("ECO, es. B90")
        self.eco.setMaxLength(3)
        self.time_control = QLineEdit()
        self.time_control.setPlaceholderText("Controllo di tempo, es. 600+5")
        self.rating_min = self._rating("Rating minimo")
        self.rating_max = self._rating("Rating massimo")
        self.rated = self._combo("Classificata", [("Classificate e amichevoli", ""), ("Solo classificate", "yes"),
                                                  ("Solo amichevoli", "no")])
        self.mode = self._combo("Modalità", [("Tutte le modalità", ""), ("Digitale", "digital"),
                                             ("Fisica (webcam)", "physical,online_physical"),
                                             ("Simulazione robotica", "simulation"),
                                             ("Online", "online,online_physical"), ("Importata", "imported")])
        self.analysed = self._combo("Analisi", [("Analizzate e non", ""), ("Completa", "complete"),
                                                ("Parziale", "partial"), ("Analizzate", "yes"),
                                                ("Non analizzate", "no")])
        self.completion = self._combo("Stato", [("Tutti gli stati", ""), ("Concluse", "completed"),
                                                ("Interrotte o in corso", "interrupted,in_progress"),
                                                ("Annullate", "aborted")])
        for index, widget in enumerate((self.opponent, self.opening, self.eco, self.time_control, self.rating_min,
                                        self.rating_max, self.rated, self.mode, self.analysed, self.completion)):
            grid.addWidget(widget, index // 5, index % 5)
        self.extra.setVisible(advanced and False)
        self.more.setVisible(advanced)
        self.more.toggled.connect(self.extra.setVisible)
        layout.addWidget(self.extra)
        for edit in (self.text, self.opponent, self.opening, self.eco, self.time_control):
            edit.textChanged.connect(lambda _text: self.timer.start())
        for combo in (self.profile, self.platform, self.outcome, self.color, self.category, self.rated, self.mode,
                      self.analysed, self.completion):
            combo.currentIndexChanged.connect(lambda _index: self.timer.start())
        for spin in (self.rating_min, self.rating_max):
            spin.valueChanged.connect(lambda _value: self.timer.start())
        self.date_check.toggled.connect(lambda _checked: self.timer.start())
        self.date_from.dateChanged.connect(lambda _date: self.timer.start())
        self.date_to.dateChanged.connect(lambda _date: self.timer.start())
        self.opening_id = None

    @staticmethod
    def _combo(name: str, entries) -> QComboBox:
        combo = QComboBox()
        combo.setAccessibleName(name)
        combo.setToolTip(name)
        for label, value in entries:
            combo.addItem(label, value)
        return combo

    @staticmethod
    def _rating(name: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(0, 4000)
        spin.setSpecialValueText(f"{name}: —")
        spin.setAccessibleName(name)
        spin.setSingleStep(50)
        return spin

    def set_profiles(self, profiles: list[dict], active: int | None) -> None:
        current = self.profile.currentData()
        self.profile.blockSignals(True)
        self.profile.clear()
        self.profile.addItem("Tutti i profili", None)
        for profile in profiles:
            self.profile.addItem(f"Profilo · {profile['name']}", profile["id"])
        index = self.profile.findData(current if self.profile_chosen else active)
        self.profile.setCurrentIndex(max(0, index))
        self.profile.blockSignals(False)
        if self.profile.currentData() != current:
            self.timer.start()

    @staticmethod
    def _values(combo: QComboBox) -> tuple[str, ...]:
        return tuple(value for value in (combo.currentData() or "").split(",") if value)

    @staticmethod
    def _flag(combo: QComboBox) -> bool | None:
        return {"yes": True, "no": False}.get(combo.currentData())

    def selection(self) -> ArchiveFilter:
        return ArchiveFilter(
            profile_id=self.profile.currentData(), platforms=self._values(self.platform),
            modes=self._values(self.mode), opponent=self.opponent.text(),
            date_from=self.date_from.date().toString("yyyy-MM-dd") if self.date_check.isChecked() else None,
            date_to=self.date_to.date().toString("yyyy-MM-dd") if self.date_check.isChecked() else None,
            color=self.color.currentData() or None, outcomes=self._values(self.outcome), opening=self.opening.text(),
            eco=self.eco.text(), categories=self._values(self.category), time_control=self.time_control.text(),
            rating_min=self.rating_min.value() or None, rating_max=self.rating_max.value() or None,
            rated=self._flag(self.rated),
            analysed=self.analysed.currentData() if self.analysed.currentData() in ("complete", "partial")
            else self._flag(self.analysed),
            completions=self._values(self.completion), text=self.text.text(), opening_id=self.opening_id)

    def reset(self) -> None:
        widgets = (self.text, self.opponent, self.opening, self.eco, self.time_control)
        for widget in widgets:
            widget.blockSignals(True)
            widget.clear()
            widget.blockSignals(False)
        for combo in (self.platform, self.outcome, self.color, self.category, self.rated, self.mode, self.analysed,
                      self.completion):
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        for spin in (self.rating_min, self.rating_max):
            spin.blockSignals(True)
            spin.setValue(0)
            spin.blockSignals(False)
        self.date_check.setChecked(False)
        self.opening_id = None
        self.changed.emit()


class LockedView(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        self.label = _label(LOCKED, "metric")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        layout.addWidget(self.label)
        layout.addStretch()


class ReplayView(QWidget):
    """Riproduzione indipendente dalla partita in corso: usa una scacchiera di sola lettura."""

    def __init__(self, controller, page):
        super().__init__()
        self.controller = controller
        self.page = page
        self.game: dict | None = None
        self.ply = 0
        self.comments: dict[int, str] = {}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step_forward)
        layout = QVBoxLayout(self)
        head = QHBoxLayout()
        head.addWidget(_button("← Torna all’elenco", page.show_list))
        self.heading = _label("", "heading")
        head.addWidget(self.heading, 1)
        layout.addLayout(head)
        split = QSplitter(Qt.Orientation.Horizontal)
        board_box = QWidget()
        board_layout = QVBoxLayout(board_box)
        board_layout.setContentsMargins(0, 0, 0, 0)
        self.board = controller.make_board("Scacchiera della partita archiviata")
        board_layout.addWidget(self.board, 1)
        controls = QHBoxLayout()
        self.first = _button("⏮", self.go_start, tip="Posizione iniziale")
        self.back = _button("◀", self.step_back, tip="Mossa precedente")
        self.play = _button("▶", self.toggle_play, tip="Riproduzione automatica")
        self.forward = _button("▶|", self.step_forward, tip="Mossa successiva")
        self.last = _button("⏭", self.go_end, tip="Ultima mossa")
        for widget, name in ((self.first, "Posizione iniziale"), (self.back, "Mossa precedente"),
                             (self.play, "Riproduci o pausa"), (self.forward, "Mossa successiva"),
                             (self.last, "Ultima mossa")):
            widget.setAccessibleName(name)
            controls.addWidget(widget)
        controls.addWidget(QLabel("Velocità"))
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(1, 10)
        self.speed.setValue(5)
        self.speed.setAccessibleName("Velocità della riproduzione")
        self.speed.setToolTip("Da 3 s a 0,3 s per mossa")
        self.speed.valueChanged.connect(self._apply_speed)
        controls.addWidget(self.speed, 1)
        controls.addWidget(_button("Ruota", self.rotate, tip="Ruota la scacchiera"))
        board_layout.addLayout(controls)
        split.addWidget(board_box)
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        self.info = _label("", "muted")
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info_area = scroll_area(self.info)
        info_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        info_area.setFrameShape(QFrame.Shape.NoFrame)
        side_layout.addWidget(info_area, 1)
        self.moves = QListWidget()
        self.moves.setAccessibleName("Cronologia delle mosse")
        self.moves.currentRowChanged.connect(self._select_row)
        side_layout.addWidget(self.moves, 1)
        self.comment = _label("", "metric")
        side_layout.addWidget(self.comment)
        actions = QGridLayout()
        self.coach_button = _button("Apri nell’Allenatore", self.open_coach,
                                    tip="Analizza la posizione selezionata con l’Allenatore AI")
        actions.addWidget(self.coach_button, 0, 0)
        actions.addWidget(_button("Leggi riepilogo", self.speak), 0, 1)
        actions.addWidget(_button("Analisi completa", self.open_analysis,
                                  tip="Apre l’analisi completa della partita sulla posizione mostrata"), 1, 0, 1, 2)
        side_layout.addLayout(actions)
        split.addWidget(side)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        layout.addWidget(split, 1)

    def _apply_speed(self, *_):
        self.timer.setInterval(int(3300 - self.speed.value() * 300))

    def load(self, game: dict) -> None:
        self.stop()
        self.game = game
        self.comments = {}
        try:
            parsed = chess.pgn.read_game(StringIO(game["pgn"]))
            if parsed is not None and tuple(move.uci() for move in parsed.mainline_moves()) == tuple(game["moves"]):
                if parsed.comment:
                    self.comments[0] = parsed.comment
                for ply, node in enumerate(parsed.mainline(), start=1):
                    if node.comment:
                        self.comments[ply] = node.comment
        except (ValueError, TypeError):
            self.comments = {}
        board = replay(game["initial_fen"], ())
        labels = ["Posizione iniziale"]
        for uci in game["moves"]:
            move = chess.Move.from_uci(uci)
            mark = "." if board.turn else "…"
            labels.append(f"{board.fullmove_number}{mark} {italian_san(board, move)}")
            board.push(move)
        self.moves.blockSignals(True)
        self.moves.clear()
        self.moves.addItems(labels)
        self.moves.blockSignals(False)
        self.board.orientation = chess.BLACK if game["user_color"] == "black" else chess.WHITE
        self.heading.setText(f"{game['white_name']} – {game['black_name']} · {result_text(game)}")
        self.info.setText(self.page.details_text(game))
        self.show_ply(len(game["moves"]))

    def show_ply(self, ply: int) -> None:
        if self.game is None:
            return
        self.ply = max(0, min(ply, len(self.game["moves"])))
        self.board.analysis_board = replay(self.game["initial_fen"], self.game["moves"][:self.ply])
        self.board.update()
        self.moves.blockSignals(True)
        self.moves.setCurrentRow(self.ply)
        self.moves.blockSignals(False)
        comment = self.comments.get(self.ply, "")
        self.comment.setText(f"Annotazione: {comment}" if comment else "Nessuna annotazione per questa posizione.")
        at_end = self.ply >= len(self.game["moves"])
        self.forward.setEnabled(not at_end)
        self.last.setEnabled(not at_end)
        self.back.setEnabled(self.ply > 0)
        self.first.setEnabled(self.ply > 0)
        if at_end:
            self.stop()

    def _select_row(self, row: int):
        if row >= 0:
            self.show_ply(row)

    def go_start(self):
        self.show_ply(0)

    def go_end(self):
        self.show_ply(len(self.game["moves"]) if self.game else 0)

    def step_back(self):
        self.show_ply(self.ply - 1)

    def step_forward(self):
        self.show_ply(self.ply + 1)

    def toggle_play(self):
        if self.timer.isActive():
            self.stop()
            return
        if self.game and self.ply >= len(self.game["moves"]):
            self.show_ply(0)
        self._apply_speed()
        self.timer.start()
        self.play.setText("⏸")

    def stop(self):
        self.timer.stop()
        self.play.setText("▶")

    def rotate(self):
        self.board.orientation = not self.board.white_at_bottom()
        self.board.update()

    def open_coach(self):
        if self.game:
            self.controller.open_in_coach(self.game, self.ply)

    def speak(self):
        if self.game:
            self.controller.speak_game(self.game)

    def open_analysis(self):
        if self.game:
            self.stop()
            self.controller.open_analysis(self.game["id"], start=False)

    def clear(self):
        self.stop()
        self.game = None
        self.board.analysis_board = chess.Board()
        self.moves.clear()
        self.info.clear()
        self.comment.clear()


class GamesPage(QWidget):
    """«Le mie partite»: elenco paginato, filtri, anteprima, azioni e riproduzione."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.client: ArchiveClient = controller.client
        self.generation = 0
        self.sort_key, self.descending = "date", True
        self.current: dict | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 10)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        listing = QWidget()
        body = QVBoxLayout(listing)
        body.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addWidget(_title("Le mie partite"))
        self.count = _label("", "muted", wrap=False)
        head.addWidget(self.count, 1, Qt.AlignmentFlag.AlignBottom)
        body.addLayout(head)
        self.filters = FilterBar()
        self.filters.changed.connect(self.reload)
        body.addWidget(self.filters)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        table_box = QWidget()
        table_layout = QVBoxLayout(table_box)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.model = GamesModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAccessibleName("Partite archiviate")
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSortIndicator(0, Qt.SortOrder.DescendingOrder)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setMinimumSectionSize(48)
        for column, width in enumerate((112, 150, 62, 86, 190, 108, 120, 56, 120, 96)):
            self.table.setColumnWidth(column, width)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self.selection_changed())
        self.table.doubleClicked.connect(lambda _index: self.replay_current())
        table_layout.addWidget(self.table, 1)
        self.empty = _label("", "metric")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.hide()
        table_layout.addWidget(self.empty)
        bulk = QHBoxLayout()
        self.export_selected = _button("Esporta selezionate…", lambda: self.export(selected=True))
        self.export_filtered = _button("Esporta filtrate…", lambda: self.export(selected=False))
        self.delete_button = _button("Elimina…", self.delete_selected)
        self.analyse_selected = _button("Analizza selezionate", self.analyse_many,
                                        tip="Analizza partite selezionate: le aggiunge alla coda delle analisi")
        for widget in (self.analyse_selected, self.export_selected, self.export_filtered, self.delete_button):
            bulk.addWidget(widget)
        bulk.addStretch()
        table_layout.addLayout(bulk)
        split.addWidget(table_box)
        # Colonna di dettaglio scorrevole: con i filtri aperti o finestre basse nulla si sovrappone.
        detail = scroll_area(self._make_detail())
        detail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        detail.setFrameShape(QFrame.Shape.NoFrame)
        detail.setMinimumWidth(270)
        split.addWidget(detail)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([760, 300])
        body.addWidget(split, 1)
        self.status = _label("", "muted")
        body.addWidget(self.status)
        self.stack.addWidget(listing)
        self.replay = ReplayView(controller, self)
        self.stack.addWidget(self.replay)
        self.locked = LockedView()
        self.stack.addWidget(self.locked)
        self.update_actions()

    def _make_detail(self) -> QWidget:
        detail = QWidget()
        detail.setMinimumWidth(250)
        layout = QVBoxLayout(detail)
        layout.setContentsMargins(0, 0, 0, 0)
        self.preview = self.controller.make_board("Anteprima della posizione finale")
        self.preview.setMinimumSize(150, 150)
        layout.addWidget(self.preview, 1)
        self.detail = FittedLabel("Seleziona una partita per vedere l’anteprima.", "muted")
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.detail)
        actions = QGridLayout()
        self.replay_button = _button("Riproduci", self.replay_current, "primary")
        self.coach_button = _button("Apri nell’Allenatore", self.open_coach)
        self.export_one = _button("Esporta PGN…", lambda: self.export(selected=True))
        self.speak_button = _button("Leggi riepilogo", self.speak)
        self.resume_button = _button("Riprendi partita", self.resume,
                                     tip="Riapre nella Partita locale una partita interrotta di RoboChess")
        self.assign_button = _button("Associa al profilo…", self.assign_profile)
        self.analyse_button = _button("Analizza partita completa", lambda: self.open_analysis(start=True), "primary",
                                      tip="Apre l’analisi completa e la avvia con il profilo scelto")
        self.analysis_button = _button("Apri analisi", lambda: self.open_analysis(start=False),
                                       tip="Apre il rapporto salvato, se presente, senza ricalcolare")
        self.delete_analysis_button = _button("Elimina analisi…", self.delete_analyses,
                                              tip="Elimina solo le analisi complete; la partita resta")
        actions.addWidget(self.analyse_button, 0, 0, 1, 2)
        for index, widget in enumerate((self.analysis_button, self.replay_button, self.coach_button,
                                        self.export_one, self.speak_button, self.resume_button,
                                        self.assign_button, self.delete_analysis_button)):
            actions.addWidget(widget, 1 + index // 2, index % 2)
        layout.addLayout(actions)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Note personali sulla partita")
        self.notes.setAccessibleName("Note sulla partita")
        self.notes.setMaximumHeight(80)
        layout.addWidget(self.notes)
        self.save_notes = _button("Salva note", self.store_notes)
        layout.addWidget(self.save_notes)
        return detail

    # Caricamento ---------------------------------------------------------------------------------------------
    def set_locked(self, locked: bool) -> None:
        if locked:
            self.replay.clear()
            self.model.reset([], 0)
            self.current = None
            self.preview.analysis_board = chess.Board()
            self.detail.setText("")
            self.stack.setCurrentWidget(self.locked)
        else:
            self.stack.setCurrentIndex(0)
            self.reload()

    def reload(self) -> None:
        if fair_play.active:
            return
        self.generation += 1
        generation = self.generation
        selection = self.filters.selection()
        sort, descending = self.sort_key, self.descending
        self.model.loading = True

        def read(store: ArchiveStore):
            return store.count(selection), store.query(selection, sort=sort, descending=descending,
                                                       limit=PAGE_SIZE), store.count()

        def show(result):
            if generation != self.generation:
                return
            total, rows, everything = result
            self.model.loading = False
            self.model.reset(rows, total)
            self.count.setText(f"{total} partite" + (f" su {everything}" if total != everything else ""))
            self.empty.setText(EMPTY if not everything else NO_MATCH)
            self.empty.setVisible(total == 0)
            self.table.setVisible(total > 0)
            if rows:
                self.table.selectRow(0)
            else:
                self.show_game(None)
            self.update_actions()

        self.client.call(read, done=show, failed=self.failed, guarded=True)

    def load_more(self) -> None:
        generation = self.generation
        selection, offset = self.filters.selection(), len(self.model.rows)
        sort, descending = self.sort_key, self.descending
        self.model.loading = True

        def show(rows):
            if generation == self.generation:
                self.model.loading = False
                self.model.append(rows)

        self.client.call(lambda store: store.query(selection, sort=sort, descending=descending, limit=PAGE_SIZE,
                                                   offset=offset), done=show, failed=self.failed, guarded=True)

    def set_sort(self, key: str, descending: bool) -> None:
        if (key, descending) != (self.sort_key, self.descending):
            self.sort_key, self.descending = key, descending
            self.reload()

    def failed(self, message: str) -> None:
        self.model.loading = False
        self.status.setText(message)

    def selected_ids(self) -> list[int]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self.model.rows[row]["id"] for row in rows if row < len(self.model.rows)]

    def selection_changed(self) -> None:
        ids = self.selected_ids()
        self.update_actions()
        if len(ids) != 1:
            if not ids:
                self.show_game(None)
            return
        identifier = ids[0]

        def read(store: ArchiveStore):
            game = store.game(identifier)
            game["analysis_entries"] = store.analyses(identifier)
            from .analysis_store import latest_run

            run = latest_run(store, identifier)
            game["analysis_run"] = (f"{run['status']}|{run['profile']}|{run['done_positions']}|"
                                    f"{run['total_positions']}") if run else None
            return game

        self.client.call(read, done=lambda game: self.show_game(game) if identifier in self.selected_ids() else None,
                         failed=self.failed, guarded=True)

    def details_text(self, game: dict) -> str:
        def player(color):
            name, rating = game[f"{color}_name"], game[f"{color}_rating"]
            diff = game[f"{color}_rating_diff"]
            text = name if rating is None else f"{name} ({rating}{'' if diff is None else f', {diff:+d}'})"
            return text + (" · tu" if game["user_color"] == color else "")

        opening = (f"{game['opening_eco'] or '—'} · {game['opening_name']}" if game.get("opening_name")
                   else UNIDENTIFIED)
        time_label = CATEGORY_LABELS.get(game["time_category"], "Cadenza non indicata")
        if game["time_control"]:
            time_label += f" · {game['time_control']}"
        rated = {1: "Classificata", 0: "Amichevole", None: "Classificazione non indicata"}[game["rated"]]
        lines = [
            f"Bianco: {player('white')}", f"Nero: {player('black')}",
            f"Risultato: {result_text(game)}" + (f" · {game['termination']}" if game["termination"] else ""),
            f"Data: {date_text(game['started_at'] or game['sort_date'])}",
            f"Provenienza: {PLATFORM_LABELS[game['platform']]} · {MODE_LABELS[game['mode']]}",
            f"Cadenza: {time_label} · {rated}",
            f"Apertura: {opening} ({SOURCE_LABELS[game.get('opening_source')]})",
            f"Mosse: {move_count(game['ply_count'])} · stato: {COMPLETION_LABELS[game['completion']]}",
            f"Profilo: {game.get('profile_name') or 'non associato'}",
        ]
        opponent = archived_opponent_text(game)
        if opponent:
            lines.append(opponent)
        if game.get("robot_configuration"):
            lines.append(f"Banco simulato: {dict(CONFIGURATIONS).get(game['robot_configuration'], game['robot_configuration'])}")
        if game.get("site_url"):
            lines.append(f"Originale: {game['site_url']}")
        if game.get("extra", {}).get("recovered_after_exit"):
            lines.append("Recuperata dopo una chiusura imprevista del programma.")
        entries = game.get("analysis_entries") or []
        engines = sorted({entry["engine"] for entry in entries})
        lines.append(f"Analisi completa: {analysis_text({'analysis_run': game.get('analysis_run')})}")
        if entries:
            lines.append(f"Posizioni analizzate dall’Allenatore: {len(entries)}"
                         + (f" ({', '.join(engines)})" if engines else ""))
        return "\n".join(lines)

    def show_game(self, game: dict | None) -> None:
        self.current = game
        if game is None:
            self.preview.analysis_board = chess.Board()
            self.detail.setText("Seleziona una partita per vedere l’anteprima.")
            self.notes.setPlainText("")
        else:
            try:
                self.preview.analysis_board = replay(game["initial_fen"], game["moves"])
            except RecordError:
                self.preview.analysis_board = chess.Board()
            self.preview.orientation = chess.BLACK if game["user_color"] == "black" else chess.WHITE
            self.detail.setText(self.details_text(game))
            self.notes.setPlainText(game["notes"])
        self.preview.update()
        self.update_actions()

    def update_actions(self) -> None:
        ids = self.selected_ids() if self.model.rows else []
        single = self.current is not None and len(ids) == 1
        for widget in (self.replay_button, self.export_one, self.speak_button, self.save_notes, self.assign_button):
            widget.setEnabled(single)
        self.coach_button.setEnabled(single and bool(self.current and self.current["moves"]))
        self.resume_button.setEnabled(single and self.current["platform"] == "local"
                                      and self.current["completion"] in ("interrupted", "in_progress")
                                      if single else False)
        self.export_selected.setEnabled(bool(ids))
        self.delete_button.setEnabled(bool(ids))
        self.analyse_selected.setEnabled(bool(ids))
        movable = single and bool(self.current and self.current["moves"])
        self.analyse_button.setEnabled(movable)
        self.analysis_button.setEnabled(movable)
        self.delete_analysis_button.setEnabled(bool(ids))
        self.export_filtered.setEnabled(self.model.total > 0)

    # Azioni ---------------------------------------------------------------------------------------------------
    def show_list(self) -> None:
        self.replay.stop()
        self.stack.setCurrentIndex(0)

    def replay_current(self) -> None:
        if self.current:
            self.replay.load(self.current)
            self.stack.setCurrentWidget(self.replay)

    def open_coach(self) -> None:
        if self.current:
            self.controller.open_in_coach(self.current, len(self.current["moves"]))

    def speak(self) -> None:
        if self.current:
            self.controller.speak_game(self.current)

    def resume(self) -> None:
        if self.current:
            self.controller.resume_game(self.current)

    def store_notes(self) -> None:
        if not self.current:
            return
        identifier, text = self.current["id"], self.notes.toPlainText()
        self.client.call(lambda store: store.set_notes(identifier, text),
                         done=lambda _: self.status.setText("Note salvate."), failed=self.failed, change="notes")

    def assign_profile(self) -> None:
        if not self.current:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Associa la partita a un profilo")
        form = QFormLayout(dialog)
        profile = QComboBox()
        profile.addItem("Nessun profilo", None)
        for entry in self.controller.profiles:
            profile.addItem(entry["name"], entry["id"])
        profile.setCurrentIndex(max(0, profile.findData(self.current["profile_id"])))
        color = QComboBox()
        color.addItem(f"Bianco · {self.current['white_name']}", "white")
        color.addItem(f"Nero · {self.current['black_name']}", "black")
        color.setCurrentIndex(1 if self.current["user_color"] == "black" else 0)
        form.addRow("Profilo", profile)
        form.addRow("Colore del profilo", color)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen, side = profile.currentData(), color.currentData()
        dialog.deleteLater()
        if not accepted:
            return
        identifier = self.current["id"]
        self.client.call(lambda store: store.set_profile(identifier, chosen, side if chosen else None),
                         done=lambda _: self.reload(), failed=self.failed, change="profile")

    def export(self, *, selected: bool) -> None:
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.status.setText(str(exc))
            return
        ids = self.selected_ids() if selected else None
        if selected and not ids:
            return
        name = "partita.pgn" if ids and len(ids) == 1 else "partite.pgn"
        path, _ = QFileDialog.getSaveFileName(self, "Esporta in PGN", name, "PGN (*.pgn)")
        if not path:
            return
        selection = self.filters.selection()

        def write(store: ArchiveStore):
            chosen = ids if ids is not None else store.ids(selection)
            text = store.pgn_export(chosen)
            Path(path).write_text(text, encoding="utf-8")
            return len(chosen)

        self.client.call(write, done=lambda count: self.status.setText(f"{count} partite esportate in PGN."),
                         failed=self.failed, guarded=True)

    def delete_selected(self) -> None:
        ids = self.selected_ids()
        if not ids:
            return
        answer = QMessageBox.question(
            self, "Eliminare le partite?",
            f"Eliminare definitivamente {len(ids)} partite dall’archivio? Verranno eliminate anche note e analisi "
            "collegate. I file originali importati non vengono toccati. Per annullare servirà un backup.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.client.call(lambda store: store.delete(ids),
                         done=lambda count: (self.status.setText(f"{count} partite eliminate."), self.reload()),
                         failed=self.failed, change="delete")

    def open_analysis(self, *, start: bool) -> None:
        if self.current:
            self.controller.open_analysis(self.current["id"], start=start)

    def analyse_many(self) -> None:
        ids = self.selected_ids()
        if not ids:
            return
        try:
            count = self.controller.window.analysis.enqueue(ids, origin="batch")
        except (FairPlayError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        self.status.setText(f"{count} partite aggiunte alla coda delle analisi (una alla volta). Stato in "
                            "«Analisi partita» → Coda.")

    def delete_analyses(self) -> None:
        ids = self.selected_ids()
        if not ids:
            return
        answer = QMessageBox.question(
            self, "Eliminare le analisi?",
            f"Eliminare le analisi complete e i tentativi di {len(ids)} partite? Le partite, i PGN, le note e le "
            "analisi dell’Allenatore restano intatti.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        from .analysis_store import delete_runs

        self.client.call(delete_runs, ids, done=lambda count: (self.status.setText(f"Analisi eliminate: {count}."),
                                                               self.reload()),
                         failed=self.failed, change="analysis")

    def show_opening(self, opening_id: int, name: str) -> None:
        self.filters.reset()
        self.filters.opening_id = opening_id
        self.count.setText(f"Apertura: {name}")
        self.reload()


class DashboardPanel(QFrame):
    """Riepilogo dell'archivio in Dashboard: solo dati realmente archiviati."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setObjectName("quickStart")
        layout = QGridLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        title = _label("Archivio partite", "heading", wrap=False)
        layout.addWidget(title, 0, 0)
        self.summary = _label("Archivio in apertura…", "muted")
        layout.addWidget(self.summary, 1, 0, 1, 2)
        self.recent = _label("", "")
        layout.addWidget(self.recent, 2, 0, 1, 2)
        rating = QHBoxLayout()
        rating.addWidget(QLabel("Rating"))
        self.platform = QComboBox()
        self.platform.addItem("Lichess", "lichess")
        self.platform.addItem("Chess.com", "chesscom")
        self.platform.setAccessibleName("Piattaforma del rating")
        self.platform.currentIndexChanged.connect(lambda _index: self.refresh())
        rating.addWidget(self.platform)
        self.rating = _label("", "muted")
        rating.addWidget(self.rating, 1)
        layout.addLayout(rating, 3, 0, 1, 2)
        buttons = QHBoxLayout()
        buttons.addWidget(_button("Apri archivio", controller.open_games))
        buttons.addWidget(_button("Statistiche", controller.open_stats))
        buttons.addStretch()
        layout.addLayout(buttons, 4, 0, 1, 2)
        layout.setColumnStretch(1, 1)

    def refresh(self) -> None:
        if fair_play.active:
            self.summary.setText(FAIR_PLAY_MESSAGE + " · riepilogo dell’archivio non disponibile.")
            self.recent.setText("")
            self.rating.setText("")
            return
        profile = self.controller.active_profile
        platform = self.platform.currentData()

        def read(store: ArchiveStore):
            selection = ArchiveFilter(profile_id=profile)
            statistics = ArchiveStatistics(store)
            series = [entry for entry in statistics.rating_series(selection) if entry["platform"] == platform]
            return (store.count(), store.count(selection), store.recent(profile, 4),
                    statistics.recent_results(selection, 10), series)

        self.controller.client.call(read, done=self._show, failed=lambda message: self.summary.setText(message),
                                    guarded=True)

    def _show(self, data) -> None:
        total, mine, recent, results, series = data
        name = self.controller.active_profile_name
        if not total:
            self.summary.setText("Nessuna partita archiviata. Le partite locali vengono salvate automaticamente; "
                                 "da «Importa partite» puoi recuperare PGN, salvataggi e partite online.")
        else:
            self.summary.setText(f"{total} partite archiviate" +
                                 (f" · {mine} del profilo {name}" if name else " · nessun profilo attivo"))
        lines = [f"{date_text(row['sort_date'], time=False)} · {opponent_text(row)} · {result_text(row)}"
                 for row in recent]
        if results:
            lines.append("Ultimi risultati (dal più recente): " + " ".join(OUTCOME_SHORT[value] for value in results))
        self.recent.setText("\n".join(lines))
        if series:
            self.rating.setText(" · ".join(
                f"{CATEGORY_LABELS.get(entry['category'], entry['category'])} {entry['last']}"
                f" ({entry['games']} partite)" for entry in series[:4]) + " · valori riportati nelle partite")
        else:
            self.rating.setText("Nessun rating di questa piattaforma nelle partite archiviate.")


class ArchiveController(QObject):
    """Collega archivio, finestra principale, Allenatore, voce e Fair Play."""
    profiles_changed = Signal()

    def __init__(self, window, base: Path | None):
        super().__init__(window)
        self.window = window
        # Senza preferenze (prove automatiche) l'archivio è temporaneo e non tocca mai quello personale.
        self.temporary = Path(tempfile.mkdtemp(prefix="robochess-archivio-")) if base is None else None
        path, backups = default_paths(self.temporary or base)
        self.service = ArchiveService(path, backups)
        self.client = ArchiveClient(self.service, self)
        self.client.error.connect(lambda message: window.notify(message, "Errore"))
        self.client.changed.connect(self._changed)
        self.recorder = LocalRecorder(self._submit_local)
        self._seen = None
        self.profiles: list[dict] = []
        self.active_profile: int | None = None
        self.active_profile_name: str | None = None
        self.coach_game: tuple[int, str, tuple[str, ...]] | None = None
        # Chiamati dopo un salvataggio automatico: (tipo, id della partita, partita conclusa).
        self.saved_hooks: list = []
        self.boards: list[BoardView] = []
        self.theme = DEFAULT_THEME
        self.locked = False
        self.games_page = GamesPage(self)
        from .archive_pages import ImportPage, ProfilesPage, StatsPage

        self.stats_page = StatsPage(self)
        self.profiles_page = ProfilesPage(self)
        self.import_page = ImportPage(self)
        self.dashboard_panel = DashboardPanel(self)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(400)
        self.refresh_timer.timeout.connect(self.refresh_visible)
        self.client.call(self.service.startup, done=self._started,
                         failed=lambda message: window.notify(f"Archivio non disponibile: {message}", "Errore"))

    @property
    def pages(self) -> tuple[QWidget, ...]:
        return self.games_page, self.stats_page, self.profiles_page, self.import_page

    def make_board(self, name: str) -> BoardView:
        board = BoardView(self.window.session)
        board.analysis_board = chess.Board()
        board.orientation = chess.WHITE
        board.setAccessibleName(name)
        board.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.boards.append(board)
        return board

    def _started(self, info: dict) -> None:
        self._set_profiles(info["profiles"], info["active_profile"])
        if info["recovered"]:
            self.window.notify(f"Archivio: {info['recovered']} partite rimaste aperte dopo una chiusura imprevista "
                               "sono ora «Interrotte» e recuperabili da Le mie partite.", "Avviso")
        if info["problem"]:
            self.window.notify(info["problem"], "Avviso")
        self.refresh_visible()

    def _set_profiles(self, profiles: list[dict], active: int | None) -> None:
        self.profiles = profiles
        self.active_profile = active
        self.active_profile_name = next((entry["name"] for entry in profiles if entry["id"] == active), None)
        for page in (self.games_page, self.stats_page):
            page.filters.set_profiles(profiles, active)
        self.profiles_changed.emit()

    def reload_profiles(self) -> None:
        self.client.call(lambda store: (store.profiles(), store.active_profile_id()),
                         done=lambda data: (self._set_profiles(*data), self.refresh_visible()))

    def _changed(self, kind: str) -> None:
        if kind in ("profile", "import"):
            self.reload_profiles()
        self.refresh_timer.start()

    def refresh_visible(self) -> None:
        if self.locked:
            return
        current = self.window.tabs.currentWidget() if hasattr(self.window, "tabs") else None
        if current is self.games_page and self.games_page.stack.currentIndex() == 0:
            self.games_page.reload()
        elif current is self.stats_page:
            self.stats_page.reload()
        elif current is self.profiles_page:
            self.profiles_page.reload()
        elif current is self.import_page:
            self.import_page.reload()
        elif current is getattr(self.window, "dashboard", None):
            self.dashboard_panel.refresh()

    def page_shown(self, page) -> None:
        if page in self.pages or page is getattr(self.window, "dashboard", None):
            self.refresh_visible()

    # Fair Play e tema ---------------------------------------------------------------------------------------
    def set_locked(self, locked: bool) -> None:
        self.locked = locked
        self.games_page.set_locked(locked)
        self.stats_page.set_locked(locked)
        self.import_page.set_locked(locked)
        self.profiles_page.set_locked(locked)
        self.dashboard_panel.refresh()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.stats_page.apply_theme(theme)
        for board in self.boards:
            board.coordinate_color = theme.text
            board.update()

    def apply_board_appearance(self, theme, coordinates: bool, highlight: bool, scale: int) -> None:
        for board in self.boards:
            board.board_theme, board.coordinates, board.highlight_last, board.board_scale = (
                theme, coordinates, highlight, scale)
            board.update()

    # Salvataggio automatico --------------------------------------------------------------------------------
    def _local_mode(self) -> str:
        if self.window.physical is not None:
            return "physical"
        return "digital" if self.window.session.digital else "simulation"

    def _factory(self, game, session):
        mode = self._local_mode()
        profile, name = self.active_profile, self.active_profile_name
        configuration = getattr(getattr(session, "profile", None), "configuration", None)

        def factory(completion=None):
            settings = game.settings
            engine = None
            if isinstance(settings.get("opponent"), dict):
                engine = {"name": settings.get("engine_name") or "Stockfish", "strength": settings["opponent"],
                          "search": settings.get("engine_search") or {},
                          "changes": list(settings.get("difficulty_changes") or [])}
                if settings.get("mode_changes"):
                    engine["mode_changes"] = list(settings["mode_changes"])
                if settings.get("engine_seed") is not None:
                    engine["seed"] = settings["engine_seed"]
            return local_snapshot(game, human=session.human_color, mode=mode, engine_skill=None,
                                  profile_id=profile, profile_name=name, session=self.service.session,
                                  completion=completion, engine=engine, robot_configuration=configuration)

        return factory

    def observe_local(self) -> None:
        """Chiamata a ogni tick: lavora solo quando cambiano mosse o stato della partita."""
        session = self.window.session
        game = session.game
        seen = (id(game), len(game.board.move_stack), game.draw_claimed, game.timeout_color)
        if seen != self._seen:
            self._seen = seen
            if game.board.move_stack:
                self.recorder.observe(game, self._factory(game, session))

    def flush_local(self) -> None:
        self.recorder.flush()

    def close_local(self) -> None:
        session = self.window.session
        self.recorder.close_game(session.game, self._factory(session.game, session))

    def _submit_local(self, snapshot) -> None:
        game = self.window.session.game

        def saved(result):
            if result["uid"] != snapshot.uid and game.settings.get(ARCHIVE_ID) == snapshot.uid:
                game.settings[ARCHIVE_ID] = result["uid"]
            concluded = snapshot.completion == "completed" and result["status"] in ("inserted", "updated")
            for hook in self.saved_hooks:
                hook("local", result.get("game_id"), concluded)

        self.client.call(save_local, snapshot, done=saved, change="local")

    def record_online(self, game) -> None:
        controller = self.window.online.controller
        account = controller.account_id
        mode = "online_physical" if self.window.online.uses_physical() else "online"
        profile = self.active_profile

        def save(store: ArchiveStore):
            linked = store._account_map().get(("lichess", account.casefold())) if account else None
            record = record_from_online(game, account=account, mode=mode, profile_id=linked or profile)
            if not record:
                return "skipped", None, False
            outcome = store.save(record)
            return outcome.status, outcome.game_id, record.completion == "completed"

        def saved(result):
            status, game_id, concluded = result
            self.window.notify("Partita Lichess archiviata dopo la conferma del server." if status in
                               ("inserted", "updated") else "Partita Lichess già presente nell’archivio.")
            for hook in self.saved_hooks:
                hook("online", game_id, concluded and status in ("inserted", "updated"))

        self.client.call(save, done=saved, change="online")

    # Allenatore, voce, ripresa ------------------------------------------------------------------------------
    def open_in_coach(self, game: dict, ply: int) -> None:
        try:
            fair_play.require_local()
            board = replay(game["initial_fen"], game["moves"])
            self.window.coach.open_review(board)
        except (FairPlayError, ValueError) as exc:
            self.window.notify(str(exc), "Avviso")
            return
        self.coach_game = (game["id"], board.root().fen(), tuple(game["moves"]))
        history = self.window.coach.history
        if history.count():
            history.setCurrentRow(max(0, min(ply, len(game["moves"])) - 1))
        self.window.tabs.setCurrentWidget(self.window.coach)
        self.window.notify("Partita archiviata aperta nell’Allenatore (revisione). Le analisi richieste "
                           "verranno conservate nell’archivio.")

    def open_analysis(self, game_id: int, *, start: bool = False) -> None:
        """Apre la pagina dell'analisi completa sulla partita archiviata (bloccata dal Fair Play)."""
        if fair_play.active:
            self.window.notify(FAIR_PLAY_MESSAGE, "Avviso")
            return
        analysis = self.window.analysis
        analysis.page.open_game(game_id, start=start)
        self.window.tabs.setCurrentWidget(analysis.page)

    def coach_result(self, job, result) -> None:
        """Conserva le analisi dell'Allenatore eseguite su una partita aperta dall'archivio."""
        if self.coach_game is None or fair_play.active:
            return
        coach = self.window.coach
        if coach.review_archive is None:
            return
        game_id, root, moves = self.coach_game
        board = job.board
        played = tuple(move.uci() for move in board.move_stack)
        if board.root().fen() != root or played != moves[:len(played)]:
            return
        analysis = getattr(result, "before", result)
        candidates = getattr(analysis, "candidates", ())
        if not candidates:
            return
        best = candidates[0]
        score = best.score.white()
        grade = getattr(result, "grade", None)
        # Nome e versione dichiarati dal motore alla verifica UCI («Stockfish 19 · UCI verificato»).
        state = str(self.window.engine_state)
        engine = state.split(" · ")[0] if state.startswith("Stockfish") else "Stockfish (versione non verificata)"
        parameters = {"action": job.action, "depth": coach.depth.value(), "seconds": coach.seconds.value(),
                      "level": job.level, "variations": job.variations}
        fen = board.fen()
        ply = len(played)
        explanation = f"{grade.label}: {grade.reason}" if grade else ""
        self.client.call(lambda store: store.save_analysis(
            game_id, ply, fen, engine, parameters, depth=best.depth, score_cp=score.score(),
            mate=score.mate(), best_move=best.pv[0].uci() if best.pv else None,
            pv=" ".join(move.uci() for move in best.pv[:12]), explanation=explanation), change="analysis")

    def speak_game(self, game: dict) -> None:
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.window.notify(str(exc), "Avviso")
            return
        opening = game.get("opening_name") or "apertura non identificata"
        if game["completion"] != "completed":
            outcome = f"partita {COMPLETION_LABELS[game['completion']].lower()}"
        elif game["user_outcome"]:
            outcome = {"win": "vittoria", "draw": "patta", "loss": "sconfitta"}[game["user_outcome"]]
        else:
            outcome = {"1-0": "vince il Bianco", "0-1": "vince il Nero", "1/2-1/2": "patta"}.get(game["result"],
                                                                                               "esito non indicato")
        text = (f"{game['white_name']} contro {game['black_name']}: {outcome}. "
                f"{move_count(game['ply_count'])} mosse. Apertura: {opening}.")
        self.window.voice_panel.say(text, "archive")
        self.window.notify(text)

    def speak_report(self, report: dict, label: str) -> None:
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.window.notify(str(exc), "Avviso")
            return
        text = spoken_summary(report, label)
        self.window.voice_panel.say(text, "archive")
        self.window.notify(text)

    def resume_game(self, game: dict) -> None:
        self.window.resume_archived_game(game)

    # Navigazione -------------------------------------------------------------------------------------------
    def open_games(self) -> None:
        self.window.tabs.setCurrentWidget(self.games_page)

    def open_stats(self) -> None:
        self.window.tabs.setCurrentWidget(self.stats_page)

    def open_profile_stats(self, profile_id: int | None) -> None:
        index = self.stats_page.filters.profile.findData(profile_id)
        if index >= 0:
            self.stats_page.filters.profile.setCurrentIndex(index)
        self.open_stats()

    def open_opening(self, opening_id: int, name: str) -> None:
        self.games_page.show_list()
        self.games_page.show_opening(opening_id, name)
        self.window.tabs.setCurrentWidget(self.games_page)

    def web_snapshot(self):
        """Dati per la vista web locale in sola lettura, calcolati con le stesse statistiche dell'app."""
        profile = self.active_profile

        def read(store: ArchiveStore):
            selection = ArchiveFilter(profile_id=profile)
            report = ArchiveStatistics(store).report(selection)
            return {"total": store.count(), "report": report, "recent": store.query(selection, limit=30),
                    "profile": self.active_profile_name}

        return self.service.submit(read, guarded=True)

    def shutdown(self) -> None:
        self.import_page.cancel_jobs()
        self.games_page.replay.stop()
        self.close_local()
        self.service.close()
        if self.temporary is not None:
            shutil.rmtree(self.temporary, ignore_errors=True)
