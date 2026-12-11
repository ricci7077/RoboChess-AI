"""Pagine Qt dell'archivio: Statistiche, Profili giocatori, Importa partite (con backup del database)."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .difficulty import level_statistics_label
from .archive_charts import PeriodBars, RatingLine, ResultBars
from .archive_db import inspect_backup
from .archive_import import Identity, looks_like_saved_game, scan_folder
from .archive_model import CATEGORY_LABELS, COLOR_LABELS, MODE_LABELS, PLATFORM_LABELS
from .archive_openings import UNIDENTIFIED
from .archive_qt import FilterBar, LockedView, _button, _label, _title, date_text
from .archive_stats import SMALL_SAMPLE
from .archive_store import ArchiveStore
from .archive_sync import ChessComImportJob, FileImportJob, LichessImportJob, LichessRequest
from .design import Theme, scroll_area
from .fair_play import FairPlayError, fair_play


USERNAME_HINT = "Solo lettere, numeri, «_» e «-» (massimo 40)."


def percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.0f} %"


def score_text(score: dict) -> str:
    if not score["games"]:
        return "nessuna partita con esito valido"
    return (f"{score['games']} partite · {score['wins']} V, {score['draws']} P, {score['losses']} S · "
            f"{percent(score['win_rate'])} vittorie")


def short_score(score: dict) -> str:
    """Risultati per colore in forma compatta, per le tabelle con molte colonne."""
    if not score["games"]:
        return "—"
    return f"{score['wins']} V · {score['draws']} P · {score['losses']} S ({percent(score['win_rate'])})"


def _card(title: str) -> tuple[QFrame, QLabel]:
    frame = QFrame()
    frame.setObjectName("quickStart")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 8, 12, 8)
    layout.addWidget(_label(title, "muted", wrap=False))
    value = _label("—", "metric")
    layout.addWidget(value)
    return frame, value


def _table(headers: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def _fill(table: QTableWidget, rows: list[list[str]], data: list | None = None) -> None:
    table.setRowCount(len(rows))
    for index, row in enumerate(rows):
        for column, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            if data is not None and column == 0:
                item.setData(Qt.ItemDataRole.UserRole, data[index])
            table.setItem(index, column, item)
    table.setMinimumHeight(min(360, 34 + 30 * max(1, len(rows))))


class StatsPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.generation = 0
        self.report: dict | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 10)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addWidget(_title("Statistiche"))
        head.addStretch()
        self.speak_button = _button("Leggi riepilogo", self.speak)
        head.addWidget(self.speak_button)
        layout.addLayout(head)
        self.filters = FilterBar()
        self.filters.changed.connect(self.reload)
        layout.addWidget(self.filters)
        body = QWidget()
        content = QVBoxLayout(body)
        content.setContentsMargins(0, 0, 6, 0)
        cards = QGridLayout()
        self.cards = {}
        for index, (key, title) in enumerate((("total", "Partite selezionate"), ("score", "Con esito valido"),
                                              ("wins", "Vittorie"), ("draws", "Patte"), ("losses", "Sconfitte"),
                                              ("moves", "Mosse medie"))):
            frame, value = _card(title)
            self.cards[key] = value
            cards.addWidget(frame, index // 3, index % 3)
        content.addLayout(cards)
        self.note = _label("", "muted")
        content.addWidget(self.note)
        charts = QGridLayout()
        self.color_chart = ResultBars("Risultati per colore")
        self.mode_chart = ResultBars("Risultati per modalità")
        self.platform_chart = ResultBars("Risultati per provenienza")
        self.category_chart = ResultBars("Risultati per cadenza")
        self.period_chart = PeriodBars("Partite per mese (ultimi 24 mesi con partite)")
        self.charts = [self.color_chart, self.mode_chart, self.platform_chart, self.category_chart,
                       self.period_chart]
        charts.addWidget(self.color_chart, 0, 0)
        charts.addWidget(self.platform_chart, 0, 1)
        charts.addWidget(self.mode_chart, 1, 0)
        charts.addWidget(self.category_chart, 1, 1)
        charts.addWidget(self.period_chart, 2, 0, 1, 2)
        content.addLayout(charts)
        rating = QGroupBox("Andamento del rating (valori forniti da Lichess e Chess.com)")
        rating_layout = QVBoxLayout(rating)
        self.series = QComboBox()
        self.series.setAccessibleName("Serie di rating")
        self.series.currentIndexChanged.connect(self.show_series)
        rating_layout.addWidget(self.series)
        self.rating_chart = RatingLine("Rating")
        self.charts.append(self.rating_chart)
        rating_layout.addWidget(self.rating_chart)
        self.rating_info = _label("", "muted")
        rating_layout.addWidget(self.rating_info)
        content.addWidget(rating)
        openings = QGroupBox("Aperture (doppio clic per vedere le partite)")
        openings_layout = QVBoxLayout(openings)
        self.openings = _table(["ECO", "Apertura", "Partite", "Esito valido", "Vittorie", "Bianco", "Nero"])
        self.openings.doubleClicked.connect(self.open_opening)
        openings_layout.addWidget(self.openings)
        self.openings_note = _label("", "muted")
        openings_layout.addWidget(self.openings_note)
        content.addWidget(openings)
        engines = QGroupBox("Contro Stockfish per livello (Elo obiettivo dell’avversario, non un tuo rating)")
        engines_layout = QVBoxLayout(engines)
        self.stockfish = _table(["Livello", "Tipo", "Partite", "Esito valido", "V", "P", "S", "% vittorie",
                                 "Con il Bianco", "Con il Nero"])
        self.stockfish.setAccessibleName("Risultati contro Stockfish per livello")
        engines_layout.addWidget(self.stockfish)
        engines_layout.addWidget(_label(
            "I livelli sperimentali (sotto 1320 Elo) hanno un Elo solo indicativo. Le vittorie contro Stockfish "
            "non stimano il tuo rating, che resta separato per Lichess e Chess.com.", "muted"))
        content.addWidget(engines)
        online = QGroupBox("Contro avversari online")
        online_layout = QVBoxLayout(online)
        self.online_table = _table(["Piattaforma", "Partite", "Esito valido", "Vittorie", "Patte", "Sconfitte"])
        online_layout.addWidget(self.online_table)
        content.addWidget(online)
        years = QGroupBox("Per anno")
        years_layout = QVBoxLayout(years)
        self.years = _table(["Anno", "Partite", "Esito valido", "Vittorie", "Patte", "Sconfitte"])
        years_layout.addWidget(self.years)
        content.addWidget(years)
        content.addStretch()
        layout.addWidget(scroll_area(body), 1)
        self.status = _label("", "muted")
        layout.addWidget(self.status)
        self.stack.addWidget(page)
        self.locked = LockedView()
        self.stack.addWidget(self.locked)

    def apply_theme(self, theme: Theme) -> None:
        for chart in self.charts:
            chart.set_theme(theme)

    def set_locked(self, locked: bool) -> None:
        if locked:
            self.report = None
            self.stack.setCurrentWidget(self.locked)
        else:
            self.stack.setCurrentIndex(0)
            self.reload()

    def reload(self) -> None:
        if fair_play.active:
            return
        self.generation += 1
        generation = self.generation
        self.status.setText("Calcolo delle statistiche…")
        self.controller.client.statistics(
            self.filters.selection(), done=lambda report: self.show(report) if generation == self.generation else None,
            failed=self.status.setText)

    @staticmethod
    def _rows(entries, labels=None):
        return [(labels.get(entry["key"], entry["key"] or "Non indicata") if labels else str(entry["key"]),
                 entry["wins"], entry["draws"], entry["losses"]) for entry in entries]

    def show(self, report: dict) -> None:
        self.report = report
        summary = report["summary"]
        score = summary["score"]
        self.cards["total"].setText(str(summary["total"]))
        self.cards["score"].setText(str(score["games"]))
        for key, rate in (("wins", "win_rate"), ("draws", "draw_rate"), ("losses", "loss_rate")):
            self.cards[key].setText(f"{score[key]} · {percent(score[rate])}" if score["games"] else "—")
        self.cards["moves"].setText(f"{summary['average_moves']:.1f}".replace(".", ",")
                                    if summary["average_moves"] is not None else "—")
        excluded = summary["excluded"]
        notes = [f"Percentuali calcolate su {score['games']} partite concluse con esito attribuibile al profilo."]
        if any(excluded.values()):
            notes.append(f"Escluse: {excluded['aborted']} annullate, {excluded['unfinished']} interrotte o in corso, "
                         f"{excluded['unknown_color']} senza colore del profilo.")
        if summary["average_moves"] is not None:
            notes.append(f"Mosse medie su {summary['average_moves_games']} partite concluse.")
        if 0 < score["games"] < SMALL_SAMPLE:
            notes.append("Campione ridotto: i valori sono solo indicativi.")
        if not summary["total"]:
            notes = ["Nessuna partita con i filtri attuali."]
        names = {"quick": "Rapida", "standard": "Standard", "deep": "Approfondita", "custom": "Personalizzata"}
        for entry in report.get("analysis", []):
            value = "—" if entry["user_accuracy"] is None else f"{entry['user_accuracy']:.1f}".replace(".", ",")
            notes.append(f"Precisione RoboChess ({entry['version']}, analisi {names.get(entry['profile'], '')}): "
                         f"{value} su {entry['user_games']} partite analizzate del profilo "
                         f"({entry['games']} con analisi completa).")
        if summary["total"] and not report.get("analysis"):
            notes.append("Nessuna partita con analisi completa: la precisione non è disponibile.")
        self.note.setText(" ".join(notes))
        colors = report["colors"]
        self.color_chart.set_rows([(COLOR_LABELS[key], colors[key]["wins"], colors[key]["draws"],
                                    colors[key]["losses"]) for key in ("white", "black") if key in colors])
        self.mode_chart.set_rows(self._rows(report["modes"], MODE_LABELS))
        self.platform_chart.set_rows(self._rows(report["platforms"], PLATFORM_LABELS))
        self.category_chart.set_rows(self._rows(report["categories"], {**CATEGORY_LABELS, "unknown": "Non indicata"}))
        self.period_chart.set_columns([(f"{entry['key'][5:7]}/{entry['key'][2:4]}" if entry["key"] else "?",
                                        entry["wins"], entry["draws"], entry["losses"], entry["total"])
                                       for entry in report["months"]])
        self.series.blockSignals(True)
        self.series.clear()
        for entry in report["ratings"]:
            self.series.addItem(f"{PLATFORM_LABELS[entry['platform']]} · {entry['account']} · "
                                f"{CATEGORY_LABELS.get(entry['category'], entry['category'])} ({entry['games']})",
                                entry)
        self.series.blockSignals(False)
        self.show_series()
        openings = report["openings"]
        _fill(self.openings, [[entry["eco"] or "—", entry["name"], entry["total"], entry["games"],
                               percent(entry["win_rate"]) + (" *" if entry["small_sample"] else ""),
                               score_text(entry["white"]), score_text(entry["black"])] for entry in openings],
              [(entry["opening_id"], entry["name"]) for entry in openings])
        self.openings_note.setText(
            f"* meno di {SMALL_SAMPLE} partite con esito valido: nessuna conclusione sull’apertura. "
            f"{report['unidentified']} partite con «{UNIDENTIFIED}».")
        levels = report.get("levels", [])
        _fill(self.stockfish, [[*level_statistics_label(entry), entry["total"], entry["games"], entry["wins"],
                                entry["draws"], entry["losses"], percent(entry["win_rate"]),
                                short_score(entry["white"]), short_score(entry["black"])] for entry in levels])
        for table, entries, label in ((self.online_table, report["online"], lambda key: PLATFORM_LABELS[key]),
                                      (self.years, report["years"], lambda key: key or "Data sconosciuta")):
            _fill(table, [[label(entry["key"]) if entry["key"] is not None else "Non indicata", entry["total"],
                           entry["games"], entry["wins"], entry["draws"], entry["losses"]] for entry in entries])
        self.status.setText("")

    def show_series(self, *_):
        entry = self.series.currentData()
        if not entry:
            self.rating_chart.set_points([])
            self.rating_info.setText("Il rating compare solo per le partite importate o giocate su Lichess e "
                                     "Chess.com; il livello di Stockfish non è un rating.")
            return
        self.rating_chart.set_points([(date_text(point[0], time=False), point[1]) for point in entry["points"]])
        after = f" · dopo l’ultima partita {entry['last_after']}" if entry["last_after"] is not None else ""
        self.rating_info.setText(
            f"Iniziale {entry['first']} · finale {entry['last']}{after} · variazione {entry['change']:+d} · "
            f"massimo {entry['max']} · minimo {entry['min']} · {entry['games']} partite · {entry['origin']} "
            f"(rating prima di ciascuna partita).")

    def open_opening(self, index):
        item = self.openings.item(index.row(), 0)
        if item is not None:
            opening_id, name = item.data(Qt.ItemDataRole.UserRole)
            self.controller.open_opening(opening_id, name)

    def speak(self):
        if self.report:
            self.controller.speak_report(self.report, self.filters.profile.currentText())


class ProfilesPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 10)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_title("Profili giocatori"))
        layout.addWidget(_label(
            "Un profilo locale raggruppa le tue partite e i tuoi nomi utente pubblici. Non è un account autenticato: "
            "nessuna password o token viene salvato nell’archivio. Le partite vengono associate automaticamente "
            "solo quando uno dei due giocatori corrisponde a un nome utente collegato.", "muted"))
        row = QHBoxLayout()
        self.list = QListWidget()
        self.list.setAccessibleName("Profili")
        self.list.setMinimumWidth(220)
        self.list.currentRowChanged.connect(lambda _row: self.show_profile())
        row.addWidget(self.list, 1)
        detail = QVBoxLayout()
        buttons = QGridLayout()
        self.create_button = _button("Nuovo profilo…", self.create, "primary")
        self.rename_button = _button("Rinomina…", self.rename)
        self.active_button = _button("Imposta come attivo", self.activate)
        self.delete_button = _button("Elimina profilo…", self.delete)
        self.stats_button = _button("Statistiche del profilo", self.open_stats)
        for index, widget in enumerate((self.create_button, self.rename_button, self.active_button,
                                        self.delete_button, self.stats_button)):
            buttons.addWidget(widget, index // 3, index % 3)
        detail.addLayout(buttons)
        self.info = _label("", "")
        detail.addWidget(self.info)
        accounts = QGroupBox("Nomi utente collegati (solo dati pubblici)")
        accounts_layout = QVBoxLayout(accounts)
        self.accounts = QListWidget()
        self.accounts.setAccessibleName("Nomi utente collegati")
        accounts_layout.addWidget(self.accounts)
        link = QHBoxLayout()
        self.platform = QComboBox()
        self.platform.addItem("Lichess", "lichess")
        self.platform.addItem("Chess.com", "chesscom")
        self.username = QLineEdit()
        self.username.setPlaceholderText("Nome utente pubblico")
        self.username.setToolTip(USERNAME_HINT)
        self.username.setMaxLength(40)
        link.addWidget(self.platform)
        link.addWidget(self.username, 1)
        self.link_button = _button("Collega", self.link)
        link.addWidget(self.link_button)
        self.unlink_button = _button("Scollega", self.unlink)
        link.addWidget(self.unlink_button)
        accounts_layout.addLayout(link)
        detail.addWidget(accounts)
        detail.addStretch()
        row.addLayout(detail, 2)
        layout.addLayout(row, 1)
        self.status = _label("", "muted")
        layout.addWidget(self.status)
        self.stack.addWidget(page)
        self.locked = LockedView()
        self.stack.addWidget(self.locked)
        self.data: list[dict] = []
        self.update_buttons()

    def set_locked(self, locked: bool) -> None:
        self.stack.setCurrentWidget(self.locked) if locked else (self.stack.setCurrentIndex(0), self.reload())

    def reload(self) -> None:
        if fair_play.active:
            return
        self.controller.client.call(lambda store: (store.profiles(), store.active_profile_id(), store.accounts()),
                                    done=self.show, failed=self.status.setText, guarded=True)

    def show(self, data) -> None:
        profiles, active, accounts = data
        current = self.current_id()
        self.data = [{**profile, "active": profile["id"] == active,
                      "accounts": [entry for entry in accounts if entry["profile_id"] == profile["id"]]}
                     for profile in profiles]
        self.list.blockSignals(True)
        self.list.clear()
        for profile in self.data:
            item = QListWidgetItem(f"{profile['name']}{' · attivo' if profile['active'] else ''} "
                                   f"({profile['games']} partite)")
            item.setData(Qt.ItemDataRole.UserRole, profile["id"])
            self.list.addItem(item)
        self.list.blockSignals(False)
        ids = [profile["id"] for profile in self.data]
        self.list.setCurrentRow(ids.index(current) if current in ids else (ids.index(active) if active in ids else 0))
        if not self.data:
            self.info.setText("Nessun profilo. Crea un profilo per attribuire le partite e calcolare le statistiche "
                              "personali; senza profilo le partite locali restano comunque archiviate.")
        self.show_profile()

    def current_id(self) -> int | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def current(self) -> dict | None:
        identifier = self.current_id()
        return next((profile for profile in self.data if profile["id"] == identifier), None)

    def show_profile(self) -> None:
        profile = self.current()
        self.accounts.clear()
        if profile:
            self.info.setText(f"Profilo «{profile['name']}» · {profile['games']} partite associate · creato il "
                              f"{date_text(profile['created_at'], time=False)}"
                              + (" · profilo attivo per le nuove partite locali" if profile["active"] else ""))
            for entry in profile["accounts"]:
                item = QListWidgetItem(f"{PLATFORM_LABELS[entry['platform']]} · {entry['username']}")
                item.setData(Qt.ItemDataRole.UserRole, entry["id"])
                self.accounts.addItem(item)
        self.update_buttons()

    def update_buttons(self) -> None:
        profile = self.current()
        for widget in (self.rename_button, self.delete_button, self.stats_button, self.link_button,
                       self.unlink_button, self.username, self.platform):
            widget.setEnabled(profile is not None)
        self.active_button.setEnabled(profile is not None and not profile["active"])

    def _run(self, fn, message: str) -> None:
        def done(_):
            self.status.setText(message)
            self.controller.reload_profiles()
            self.reload()

        self.controller.client.call(fn, done=done, failed=self.status.setText, change="profile")

    def create(self) -> None:
        name, accepted = QInputDialog.getText(self, "Nuovo profilo", "Nome del profilo (solo locale):")
        if accepted and name.strip():
            self._run(lambda store: store.create_profile(name), f"Profilo «{name.strip()}» creato.")

    def rename(self) -> None:
        profile = self.current()
        if not profile:
            return
        name, accepted = QInputDialog.getText(self, "Rinomina profilo", "Nuovo nome:", text=profile["name"])
        if accepted and name.strip():
            identifier = profile["id"]
            self._run(lambda store: store.rename_profile(identifier, name), "Profilo rinominato.")

    def activate(self) -> None:
        identifier = self.current_id()
        if identifier is not None:
            self._run(lambda store: store.set_active_profile(identifier),
                      "Profilo attivo aggiornato: le nuove partite locali verranno associate a questo profilo.")

    def delete(self) -> None:
        profile = self.current()
        if not profile:
            return
        answer = QMessageBox.question(
            self, "Eliminare il profilo?",
            f"Eliminare il profilo «{profile['name']}» e i nomi utente collegati? Le {profile['games']} partite "
            "associate restano nell’archivio, senza profilo.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            identifier = profile["id"]
            self._run(lambda store: store.delete_profile(identifier), "Profilo eliminato; partite conservate.")

    def link(self) -> None:
        identifier, platform, username = self.current_id(), self.platform.currentData(), self.username.text().strip()
        if identifier is None or not username:
            return

        def link(store: ArchiveStore):
            store.link_account(identifier, platform, username)
            return store.assign_existing(platform, username)

        self.username.clear()

        def done(count):
            self.status.setText(f"{PLATFORM_LABELS[platform]} · {username} collegato al profilo"
                                + (f"; {count} partite già archiviate associate." if count else "."))
            self.controller.reload_profiles()
            self.reload()

        self.controller.client.call(link, done=done, failed=self.status.setText, change="profile")

    def unlink(self) -> None:
        item = self.accounts.currentItem()
        if item is not None:
            account = item.data(Qt.ItemDataRole.UserRole)
            self._run(lambda store: store.unlink_account(account), "Nome utente scollegato.")

    def open_stats(self) -> None:
        self.controller.open_profile_stats(self.current_id())


class ImportPage(QWidget):
    """Importazioni (file, Lichess, Chess.com) e backup del database."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.jobs: list = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 10)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.addWidget(_title("Importa partite"))
        layout.addWidget(_label("I file originali non vengono mai modificati. Le partite già presenti vengono "
                                "riconosciute e non sono duplicate; note e analisi esistenti restano invariate.",
                                "muted"))
        layout.addWidget(self._files_box())
        layout.addWidget(self._lichess_box())
        layout.addWidget(self._chess_com_box())
        progress = QGroupBox("Avanzamento")
        progress_layout = QVBoxLayout(progress)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Avanzamento dell’importazione")
        progress_layout.addWidget(self.progress)
        self.progress_text = _label("Nessuna importazione in corso.", "")
        progress_layout.addWidget(self.progress_text)
        self.cancel_button = _button("Annulla importazione", self.cancel_jobs)
        self.cancel_button.setEnabled(False)
        progress_layout.addWidget(self.cancel_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.history = _table(["Data", "Tipo", "Origine", "Stato", "Risultato"])
        progress_layout.addWidget(self.history)
        layout.addWidget(progress)
        layout.addWidget(self._backup_box())
        layout.addStretch()
        self.stack.addWidget(scroll_area(body))
        self.locked = LockedView()
        self.stack.addWidget(self.locked)

    # Costruzione ----------------------------------------------------------------------------------------------
    def _files_box(self) -> QGroupBox:
        box = QGroupBox("File PGN e salvataggi RoboChess")
        layout = QVBoxLayout(box)
        buttons = QHBoxLayout()
        buttons.addWidget(_button("Scegli file…", self.choose_files))
        buttons.addWidget(_button("Cerca in una cartella…", self.choose_folder))
        buttons.addStretch()
        layout.addLayout(buttons)
        self.files = QListWidget()
        self.files.setAccessibleName("File da importare")
        self.files.setMinimumHeight(90)
        layout.addWidget(self.files)
        form = QFormLayout()
        self.identity_profile = QComboBox()
        self.identity_profile.setAccessibleName("Profilo delle partite importate")
        self.identity_names = QLineEdit()
        self.identity_names.setPlaceholderText("Nomi con cui compari nei PGN, separati da virgola")
        form.addRow("Profilo", self.identity_profile)
        form.addRow("I tuoi nomi", self.identity_names)
        layout.addLayout(form)
        layout.addWidget(_label("Senza nomi, le partite PGN restano senza colore del profilo (nessuna attribuzione "
                                "ambigua); i salvataggi RoboChess usano il colore registrato nel file.", "muted"))
        self.import_files_button = _button("Importa i file selezionati", self.import_files, "primary")
        layout.addWidget(self.import_files_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.controller.profiles_changed.connect(self._fill_profiles)
        return box

    def _lichess_box(self) -> QGroupBox:
        box = QGroupBox("Lichess · partite pubbliche (esportazione ufficiale, nessun token)")
        layout = QGridLayout(box)
        self.lichess_user = QLineEdit()
        self.lichess_user.setPlaceholderText("Nome utente Lichess")
        self.lichess_user.setToolTip(USERNAME_HINT)
        self.lichess_user.setMaxLength(40)
        self.lichess_mode = QComboBox()
        for label, value in (("Solo partite nuove (aggiornamento)", "update"), ("Storico completo", "all"),
                             ("Periodo", "period"), ("Ultime partite", "latest")):
            self.lichess_mode.addItem(label, value)
        self.lichess_since = QDateEdit(QDate.currentDate().addMonths(-1))
        self.lichess_until = QDateEdit(QDate.currentDate())
        for edit in (self.lichess_since, self.lichess_until):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("dd/MM/yyyy")
        self.lichess_latest = QSpinBox()
        self.lichess_latest.setRange(1, 5000)
        self.lichess_latest.setValue(50)
        self.lichess_latest.setSuffix(" partite")
        self.lichess_mode.currentIndexChanged.connect(self._lichess_mode)
        layout.addWidget(QLabel("Utente"), 0, 0)
        layout.addWidget(self.lichess_user, 0, 1)
        layout.addWidget(self.lichess_mode, 0, 2)
        layout.addWidget(self.lichess_since, 1, 1)
        layout.addWidget(self.lichess_until, 1, 2)
        layout.addWidget(self.lichess_latest, 1, 1)
        self.lichess_button = _button("Importa da Lichess", self.import_lichess, "primary")
        layout.addWidget(self.lichess_button, 2, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(_label("Richieste una alla volta, con i limiti di frequenza di Lichess; l’aggiornamento "
                                "riprende dall’ultima partita salvata anche dopo un errore o un annullamento.",
                                "muted"), 3, 0, 1, 3)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 1)
        self._lichess_mode()
        return box

    def _chess_com_box(self) -> QGroupBox:
        box = QGroupBox("Chess.com · archivi mensili pubblici (PubAPI, sola lettura)")
        layout = QGridLayout(box)
        self.chess_com_user = QLineEdit()
        self.chess_com_user.setPlaceholderText("Nome utente Chess.com")
        self.chess_com_user.setToolTip(USERNAME_HINT)
        self.chess_com_user.setMaxLength(40)
        self.chess_com_mode = QComboBox()
        for label, value in (("Solo mesi nuovi (aggiornamento)", "update"), ("Tutti gli archivi", "all"),
                             ("Intervallo di mesi", "period")):
            self.chess_com_mode.addItem(label, value)
        self.chess_com_first = QDateEdit(QDate.currentDate().addMonths(-3))
        self.chess_com_last = QDateEdit(QDate.currentDate())
        for edit in (self.chess_com_first, self.chess_com_last):
            edit.setDisplayFormat("MM/yyyy")
            edit.setCalendarPopup(True)
        self.chess_com_mode.currentIndexChanged.connect(self._chess_com_mode)
        layout.addWidget(QLabel("Utente"), 0, 0)
        layout.addWidget(self.chess_com_user, 0, 1)
        layout.addWidget(self.chess_com_mode, 0, 2)
        layout.addWidget(self.chess_com_first, 1, 1)
        layout.addWidget(self.chess_com_last, 1, 2)
        self.chess_com_button = _button("Importa da Chess.com", self.import_chess_com, "primary")
        layout.addWidget(self.chess_com_button, 2, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(_label("Un mese alla volta, in serie. Nessuna API privata e nessun accesso all’account.",
                                "muted"), 3, 0, 1, 3)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 1)
        self._chess_com_mode()
        return box

    def _backup_box(self) -> QGroupBox:
        box = QGroupBox("Backup del database dell’archivio")
        layout = QVBoxLayout(box)
        self.db_info = _label("", "muted")
        self.db_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.db_info)
        buttons = QHBoxLayout()
        buttons.addWidget(_button("Crea backup ora", self.make_backup, "primary"))
        buttons.addWidget(_button("Esporta copia…", self.export_copy))
        buttons.addWidget(_button("Verifica integrità", self.verify))
        buttons.addWidget(_button("Ripristina…", self.restore))
        buttons.addStretch()
        layout.addLayout(buttons)
        auto = QHBoxLayout()
        self.auto_enabled = QCheckBox("Backup automatico all’avvio")
        self.auto_hours = QSpinBox()
        self.auto_hours.setRange(1, 720)
        self.auto_hours.setSuffix(" h tra due copie")
        self.auto_keep = QSpinBox()
        self.auto_keep.setRange(1, 100)
        self.auto_keep.setSuffix(" copie conservate")
        auto.addWidget(self.auto_enabled)
        auto.addWidget(self.auto_hours)
        auto.addWidget(self.auto_keep)
        auto.addWidget(_button("Salva impostazioni", self.save_auto))
        auto.addStretch()
        layout.addLayout(auto)
        self.backup_list = QListWidget()
        self.backup_list.setAccessibleName("Backup disponibili")
        self.backup_list.setMinimumHeight(80)
        layout.addWidget(self.backup_list)
        self.backup_status = _label("", "")
        layout.addWidget(self.backup_status)
        return box

    def _lichess_mode(self, *_):
        mode = self.lichess_mode.currentData()
        self.lichess_since.setVisible(mode == "period")
        self.lichess_until.setVisible(mode == "period")
        self.lichess_latest.setVisible(mode == "latest")

    def _chess_com_mode(self, *_):
        period = self.chess_com_mode.currentData() == "period"
        self.chess_com_first.setVisible(period)
        self.chess_com_last.setVisible(period)

    def _fill_profiles(self) -> None:
        current = self.identity_profile.currentData()
        self.identity_profile.clear()
        self.identity_profile.addItem("Nessun profilo", None)
        for profile in self.controller.profiles:
            self.identity_profile.addItem(profile["name"], profile["id"])
        index = self.identity_profile.findData(current if current is not None else self.controller.active_profile)
        self.identity_profile.setCurrentIndex(max(0, index))

    # Stato ----------------------------------------------------------------------------------------------------
    def set_locked(self, locked: bool) -> None:
        if locked:
            self.cancel_jobs()
            self.stack.setCurrentWidget(self.locked)
        else:
            self.stack.setCurrentIndex(0)
            self.reload()

    def reload(self) -> None:
        if fair_play.active:
            return
        folder = self.controller.service.backups

        def read(store: ArchiveStore):
            return (store.imports(15), store.info(), store.auto_backup_settings(),
                    [(path.name, path.stat().st_size) for path in store.backups(folder)[:30]])

        self.controller.client.call(read, done=self.show, failed=self.backup_status.setText, guarded=True)

    def show(self, data) -> None:
        imports, info, auto, backups = data
        kinds = {"pgn": "PGN", "legacy_json": "Salvataggio", "lichess": "Lichess", "chesscom": "Chess.com",
                 "autosave": "Automatico"}
        states = {"running": "In corso o interrotta", "completed": "Completata", "cancelled": "Annullata",
                  "failed": "Errore"}
        _fill(self.history, [[date_text(entry["started_at"]), kinds.get(entry["kind"], entry["kind"]),
                              entry["source_label"] or "", states.get(entry["status"], entry["status"]),
                              f"{entry['imported']} nuove, {entry['updated']} aggiornate, {entry['duplicates']} "
                              f"già presenti, {entry['invalid']} non valide, {entry['skipped']} ignorate"]
                             for entry in imports])
        self.db_info.setText(f"Database: {info['path']} · {info['size'] / 1048576:.1f} MB · schema v{info['schema']}"
                             f" · {info['games']} partite · {info['profiles']} profili. Backup in "
                             f"{self.controller.service.backups}")
        self.auto_enabled.setChecked(auto["enabled"])
        self.auto_hours.setValue(auto["interval_hours"])
        self.auto_keep.setValue(auto["keep"])
        self.backup_list.clear()
        for name, size in backups:
            item = QListWidgetItem(f"{name} · {size / 1048576:.1f} MB")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.backup_list.addItem(item)
        if not backups:
            self.backup_list.addItem("Nessun backup ancora creato.")

    # Importazioni ---------------------------------------------------------------------------------------------
    def _guard(self) -> bool:
        try:
            fair_play.require_local()
        except FairPlayError as exc:
            self.progress_text.setText(str(exc))
            return False
        if self.jobs:
            self.progress_text.setText("Attendi la fine dell’importazione in corso o annullala.")
            return False
        return True

    def _add_files(self, paths) -> None:
        present = {self.files.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.files.count())}
        for path in paths:
            if str(path) in present:
                continue
            item = QListWidgetItem(str(path))
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.files.addItem(item)

    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Scegli PGN o salvataggi", "",
                                                "Partite (*.pgn *.json);;Tutti i file (*)")
        self._add_files(paths)

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Cartella in cui cercare partite")
        if not folder:
            return
        found = [path for path in scan_folder(Path(folder))
                 if path.suffix.lower() == ".pgn" or looks_like_saved_game(path)]
        self._add_files(found)
        self.progress_text.setText(f"{len(found)} file trovati in {folder}. Deseleziona quelli da non importare.")

    def identity(self) -> Identity:
        names = tuple(name.strip() for name in self.identity_names.text().split(",") if name.strip())
        return Identity(self.identity_profile.currentData(), names)

    def import_files(self) -> None:
        paths = [Path(self.files.item(index).data(Qt.ItemDataRole.UserRole)) for index in range(self.files.count())
                 if self.files.item(index).checkState() == Qt.CheckState.Checked]
        if not paths or not self._guard():
            return
        self._start(FileImportJob(self.controller.client, paths, self.identity()), "file")

    def import_lichess(self) -> None:
        user = self.lichess_user.text().strip()
        if not user or not self._guard():
            return
        request = LichessRequest(user, self.lichess_mode.currentData(), since=self.lichess_since.date().toPython(),
                                 until=self.lichess_until.date().toPython(), latest=self.lichess_latest.value())
        api = self.controller.window.archive_apis[0]
        self._start(LichessImportJob(self.controller.client, api, request), "Lichess")

    def import_chess_com(self) -> None:
        user = self.chess_com_user.text().strip()
        if not user or not self._guard():
            return
        mode = self.chess_com_mode.currentData()
        first = last = None
        if mode == "period":
            first = self.chess_com_first.date().toString("yyyy/MM")
            last = self.chess_com_last.date().toString("yyyy/MM")
        api = self.controller.window.archive_apis[1]
        self._start(ChessComImportJob(self.controller.client, api, user, first=first, last=last,
                                      update=mode == "update"), "Chess.com")

    def _start(self, job, label: str) -> None:
        try:
            job.validate() if hasattr(job, "validate") else None
        except ValueError as exc:
            self.progress_text.setText(str(exc))
            return
        self.jobs.append(job)
        job.setParent(self)
        job.progress.connect(self.progress_text.setText)
        job.finished.connect(lambda status, counts: self._finished(job, status, counts))
        self.progress.setRange(0, 0)
        self.cancel_button.setEnabled(True)
        for widget in (self.import_files_button, self.lichess_button, self.chess_com_button):
            widget.setEnabled(False)
        self.progress_text.setText(f"Importazione {label} avviata…")
        job.start()

    def _finished(self, job, status: str, counts) -> None:
        if job in self.jobs:
            self.jobs.remove(job)
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if status == "completed" else 0)
        self.cancel_button.setEnabled(False)
        for widget in (self.import_files_button, self.lichess_button, self.chess_com_button):
            widget.setEnabled(True)
        states = {"completed": "Importazione completata", "cancelled": "Importazione annullata",
                  "failed": "Importazione interrotta da un errore"}
        problems = "".join(f"\n· {problem}" for problem in counts.problems[:5])
        previous = self.progress_text.text() if status == "failed" else ""
        self.progress_text.setText(f"{states.get(status, status)}: {counts.summary()}."
                                   + (f"\n{previous}" if previous else "") + problems)
        self.controller.window.notify(f"{states.get(status, status)} · {counts.summary()}")
        self.reload()

    def cancel_jobs(self) -> None:
        for job in list(self.jobs):
            job.cancel()

    # Backup ---------------------------------------------------------------------------------------------------
    def _backup_call(self, fn, message) -> None:
        def done(result):
            self.backup_status.setText(message(result))
            self.reload()

        self.controller.client.call(fn, done=done, failed=self.backup_status.setText)

    def make_backup(self) -> None:
        folder = self.controller.service.backups
        self._backup_call(lambda store: store.backup(folder), lambda path: f"Backup creato: {path}")

    def export_copy(self) -> None:
        name = f"robochess-archivio-{datetime.now():%Y%m%d}.sqlite3"
        path, _ = QFileDialog.getSaveFileName(self, "Esporta una copia del database", name, "SQLite (*.sqlite3)")
        if path:
            self._backup_call(lambda store: store.export_copy(Path(path)), lambda target: f"Copia esportata: {target}")

    def verify(self) -> None:
        self._backup_call(lambda store: store.integrity(),
                          lambda problems: "Integrità verificata: nessun problema." if not problems else
                          "Problemi di integrità: " + "; ".join(problems[:5]))

    def restore(self) -> None:
        folder = self.controller.service.backups
        item = self.backup_list.currentItem()
        start = str(folder / item.data(Qt.ItemDataRole.UserRole)) if item and item.data(Qt.ItemDataRole.UserRole) \
            else str(folder)
        path, _ = QFileDialog.getOpenFileName(self, "Backup da ripristinare", start, "SQLite (*.sqlite3)")
        if not path:
            return
        try:
            details = inspect_backup(Path(path))
        except Exception as exc:  # noqa: BLE001 - messaggio all'utente, il file resta intatto
            self.backup_status.setText(f"Backup non valido: {exc}")
            return
        answer = QMessageBox.question(
            self, "Ripristinare il backup?",
            f"Sostituire l’archivio attuale con il backup selezionato ({details.get('games', '?')} partite, schema "
            f"v{details.get('schema', '?')})? Prima del ripristino verrà creata automaticamente una copia di "
            "sicurezza dell’archivio attuale.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return

        def done(result):
            self.backup_status.setText(f"Archivio ripristinato. Copia di sicurezza: {result['safety_copy']}")
            self.controller.reload_profiles()
            self.reload()

        self.controller.client.call(lambda store: store.restore(Path(path), folder), done=done,
                                    failed=self.backup_status.setText, change="import")

    def save_auto(self) -> None:
        enabled, hours, keep = self.auto_enabled.isChecked(), self.auto_hours.value(), self.auto_keep.value()
        self._backup_call(lambda store: store.set_auto_backup_settings(enabled=enabled, interval_hours=hours,
                                                                       keep=keep),
                          lambda _: "Impostazioni del backup automatico salvate.")


def month_text(value: date) -> str:
    return f"{value.year:04d}/{value.month:02d}"
