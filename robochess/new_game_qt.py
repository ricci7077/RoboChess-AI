"""Finestra «Nuova partita» e selettore della difficoltà con Elo obiettivo."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from .design import fit_dialog, scroll_area
from .difficulty import (
    CUSTOM, EXPERIMENTAL, KIND_LABELS, LEGACY, LEVELS, NATIVE, UNLIMITED, DifficultyError, EngineCaps, Strength,
    available, custom_range, resolve,
)
from .game_modes import (
    COLOR_LABELS, COLORS, DIGITAL, MAX_INCREMENT, MAX_MINUTES, PHYSICAL, ROBOT, TIME_CONTROLS, GameConfig,
)
from .robotics.hybrid import CONFIGURATIONS

EXPERIMENTAL_NOTE = ("Livello sperimentale: Stockfish non scende sotto il proprio minimo nativo; RoboChess sceglie "
                     "fra le varianti del motore entro una perdita massima. L'Elo è indicativo e non calibrato.")
UNLIMITED_NOTE = ("Stockfish senza limitazione della forza. La forza reale dipende da hardware, tempo di calcolo, "
                  "thread, memoria Hash e versione: nessun Elo fisso.")
NATIVE_NOTE = ("Elo applicato da Stockfish (UCI_LimitStrength e UCI_Elo), calibrato dagli sviluppatori su partite "
               "rapide della scala CCRL Blitz: con tempi di calcolo diversi la forza effettiva può variare.")


def _label(text: str = "", name: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


class DifficultySelector(QWidget):
    """Elenco dei livelli con nome ed Elo, più l'Elo personalizzato con cursore e campo numerico."""
    changed = Signal()

    def __init__(self, caps: EngineCaps = EngineCaps(), parent: QWidget | None = None):
        super().__init__(parent)
        self.caps = caps
        self.legacy_skill: int | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.level = QComboBox()
        self.level.setAccessibleName("Livello dell'avversario")
        layout.addWidget(self.level)
        self.custom = QWidget()
        row = QHBoxLayout(self.custom)
        row.setContentsMargins(0, 0, 0, 0)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Elo personalizzato")
        self.slider.setSingleStep(10)
        self.slider.setPageStep(100)
        self.elo = QSpinBox()
        self.elo.setAccessibleName("Valore Elo personalizzato")
        self.elo.setSuffix(" Elo")
        self.elo.setSingleStep(10)
        row.addWidget(self.slider, 1)
        row.addWidget(self.elo)
        layout.addWidget(self.custom)
        self.target = _label()
        font = self.target.font()
        font.setBold(True)
        self.target.setFont(font)
        self.target.setAccessibleName("Forza obiettivo")
        layout.addWidget(self.target)
        self.note = _label("", "muted")
        layout.addWidget(self.note)
        self.slider.valueChanged.connect(self.elo.setValue)
        self.elo.valueChanged.connect(self._elo_changed)
        self.level.currentIndexChanged.connect(lambda _: self.update_view())
        self.set_caps(caps)
        self.set_choice("intermediate", 1500)

    # Stato ---------------------------------------------------------------------------------------------------
    def set_caps(self, caps: EngineCaps) -> None:
        key, elo = self.level_key(), self.elo.value()
        self.caps = caps
        low, high = custom_range(caps)
        for widget in (self.slider, self.elo):
            widget.blockSignals(True)
            widget.setRange(low, high)
            widget.blockSignals(False)
        self.level.blockSignals(True)
        self.level.clear()
        for level in LEVELS:
            if level.kind == CUSTOM:
                text = "Personalizzato — scegli l'Elo"
            elif level.kind == UNLIMITED:
                text = "Stockfish al massimo — Forza non limitata"
            elif level.kind == EXPERIMENTAL:
                text = f"{level.name} — ~{level.elo} Elo (sperimentale)"
            else:
                text = f"{level.name} — {level.elo} Elo"
            self.level.addItem(text, level.key)
            ok, reason = available(level, caps)
            if not ok:
                item = self.level.model().item(self.level.count() - 1)
                item.setEnabled(False)
                item.setToolTip(reason)
        if self.legacy_skill is not None:
            self.level.addItem(f"Abilità {self.legacy_skill}/20 — impostazione precedente, senza Elo", LEGACY)
        self.level.blockSignals(False)
        if key:
            self.set_choice(key, elo)

    def set_choice(self, key: str, custom_elo: int, legacy_skill: int | None = None) -> None:
        if legacy_skill is not None and legacy_skill != self.legacy_skill:
            self.legacy_skill = legacy_skill
            self.set_caps(self.caps)
        index = self.level.findData(key)
        if index < 0 or not self.level.model().item(index).isEnabled():
            index = self.level.findData("intermediate")
        self.level.setCurrentIndex(index)
        low, high = custom_range(self.caps)
        self.elo.setValue(min(max(int(custom_elo), low), high))
        self.update_view()

    def level_key(self) -> str | None:
        return self.level.currentData()

    def custom_elo(self) -> int:
        return self.elo.value()

    def strength(self) -> Strength:
        key = self.level_key()
        if key == LEGACY:
            return Strength.legacy(self.legacy_skill)
        return resolve(key, self.elo.value(), self.caps)

    # Vista ---------------------------------------------------------------------------------------------------
    def _elo_changed(self, value: int) -> None:
        if self.slider.value() != value:
            self.slider.blockSignals(True)
            self.slider.setValue(value)
            self.slider.blockSignals(False)
        self.update_view()

    def update_view(self) -> None:
        self.custom.setVisible(self.level_key() == CUSTOM)
        try:
            strength = self.strength()
        except DifficultyError as exc:
            self.target.setText(f"Valore non valido: {exc}")
            self.note.setText("")
            self.changed.emit()
            return
        self.target.setText(f"Forza obiettivo: {strength.elo_text}" if strength.kind != "skill"
                            else "Forza obiettivo: abilità 0–20 delle versioni precedenti, senza Elo")
        source = ("Intervallo letto dal motore" if self.caps.verified else "Intervallo atteso, da verificare con "
                  "il motore") + (f": {self.caps.elo_min}–{self.caps.elo_max} Elo nativi." if self.caps.elo_range
                                  else ": il motore non dichiara UCI_Elo.")
        note = {NATIVE: NATIVE_NOTE, EXPERIMENTAL: EXPERIMENTAL_NOTE, UNLIMITED: UNLIMITED_NOTE}.get(
            strength.kind, "Livello delle versioni precedenti: Skill Level di Stockfish, nessun Elo associato.")
        self.note.setText(f"{KIND_LABELS[strength.kind]}. {note} {source}")
        self.changed.emit()


def _choice(text: str, name: str) -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCheckable(True)
    return widget


class NewGameDialog(QDialog):
    """Modalità, avversario, colore, tempo e Allenatore prima di iniziare una partita locale."""

    def __init__(self, config: GameConfig, caps: EngineCaps, parent: QWidget | None = None, *,
                 engine_name: str = "Stockfish"):
        super().__init__(parent)
        self.setWindowTitle("Nuova partita")
        self.engine_name = engine_name
        outer = QVBoxLayout(self)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(4, 4, 4, 4)
        body.setSpacing(10)

        # Modalità -------------------------------------------------------------------------------------------
        mode_box = QGroupBox("Modalità di gioco")
        mode_layout = QGridLayout(mode_box)
        self.without_robot = _choice("SENZA ROBOT\nPartita sulla scacchiera, nessun braccio", "modeChoice")
        self.with_robot = _choice("CON ROBOT\nSimulazione 3D del braccio robotico", "modeChoice")
        self.without_robot.setAccessibleName("Senza robot")
        self.with_robot.setAccessibleName("Con robot")
        self.category = QButtonGroup(self)
        self.category.addButton(self.without_robot)
        self.category.addButton(self.with_robot)
        mode_layout.addWidget(self.without_robot, 0, 0)
        mode_layout.addWidget(self.with_robot, 0, 1)
        self.board_kind = QComboBox()
        self.board_kind.setAccessibleName("Tipo di scacchiera")
        self.board_kind.addItem("Scacchiera digitale", DIGITAL)
        self.board_kind.addItem("Scacchiera fisica assistita dalla webcam", PHYSICAL)
        self.configuration = QComboBox()
        self.configuration.setAccessibleName("Configurazione robotica simulata")
        for key, label in CONFIGURATIONS:
            self.configuration.addItem(label, key)
        mode_layout.addWidget(self.board_kind, 1, 0)
        mode_layout.addWidget(self.configuration, 1, 1)
        mode_layout.setColumnStretch(0, 1)
        mode_layout.setColumnStretch(1, 1)
        self.mode_note = _label("", "muted")
        mode_layout.addWidget(self.mode_note, 2, 0, 1, 2)
        body.addWidget(mode_box)

        # Avversario -----------------------------------------------------------------------------------------
        opponent = QGroupBox(f"Avversario · {engine_name}")
        opponent_layout = QVBoxLayout(opponent)
        self.difficulty = DifficultySelector(caps)
        opponent_layout.addWidget(self.difficulty)
        body.addWidget(opponent)

        # Colore e tempo ---------------------------------------------------------------------------------------
        match = QGroupBox("Colore e tempo")
        form = QFormLayout(match)
        colors = QHBoxLayout()
        self.colors = QButtonGroup(self)
        self.color_buttons = {}
        for key in COLORS:
            widget = _choice(COLOR_LABELS[key], "colorChoice")
            widget.setAccessibleName(COLOR_LABELS[key].split()[-1])
            self.colors.addButton(widget)
            self.color_buttons[key] = widget
            colors.addWidget(widget)
        form.addRow("Il tuo colore", colors)
        self.time = QComboBox()
        self.time.setAccessibleName("Tempo di gioco")
        for index, (label, _minutes, _increment) in enumerate(TIME_CONTROLS):
            self.time.addItem(label, index)
        form.addRow("Tempo di gioco", self.time)
        self.custom_time = QWidget()
        custom_row = QHBoxLayout(self.custom_time)
        custom_row.setContentsMargins(0, 0, 0, 0)
        self.minutes = QSpinBox()
        self.minutes.setRange(1, MAX_MINUTES)
        self.minutes.setSuffix(" min")
        self.minutes.setAccessibleName("Minuti per giocatore")
        self.increment = QSpinBox()
        self.increment.setRange(0, MAX_INCREMENT)
        self.increment.setPrefix("+ ")
        self.increment.setSuffix(" s")
        self.increment.setAccessibleName("Incremento per mossa")
        custom_row.addWidget(self.minutes)
        custom_row.addWidget(self.increment)
        custom_row.addStretch()
        form.addRow("", self.custom_time)
        form.addRow(_label("Tempo della partita per ciascun giocatore. Il tempo di calcolo di Stockfish per "
                           "mossa resta nelle Impostazioni.", "muted"))
        body.addWidget(match)

        # Allenatore --------------------------------------------------------------------------------------------
        self.coach = QCheckBox("Attiva l'Allenatore AI durante la partita locale")
        self.coach.setToolTip("Suggerimenti e valutazioni con la forza piena di Stockfish, indipendente dal "
                              "livello dell'avversario. Mai disponibile nelle partite online contro persone.")
        body.addWidget(self.coach)
        body.addStretch()

        area = scroll_area(content)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(area, 1)
        self.summary = _label("", "muted")
        outer.addWidget(self.summary)
        self.buttons = QDialogButtonBox()
        self.start = self.buttons.addButton("Inizia partita", QDialogButtonBox.ButtonRole.AcceptRole)
        self.start.setObjectName("primary")
        self.cancel = self.buttons.addButton("Annulla", QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)

        for widget in (self.without_robot, self.with_robot):
            widget.toggled.connect(lambda _: self.update_view())
        self.board_kind.currentIndexChanged.connect(lambda _: self.update_view())
        self.configuration.currentIndexChanged.connect(lambda _: self.update_view())
        self.time.currentIndexChanged.connect(lambda _: self.update_view())
        self.colors.buttonToggled.connect(lambda *_: self.update_view())
        self.difficulty.changed.connect(self.update_view)
        self.set_config(config)
        fit_dialog(self, 680, 760)

    # Configurazione --------------------------------------------------------------------------------------------
    def set_config(self, config: GameConfig) -> None:
        (self.with_robot if config.mode == ROBOT else self.without_robot).setChecked(True)
        self.board_kind.setCurrentIndex(max(0, self.board_kind.findData(PHYSICAL if config.mode == PHYSICAL
                                                                         else DIGITAL)))
        self.configuration.setCurrentIndex(max(0, self.configuration.findData(config.configuration)))
        self.difficulty.set_choice(config.level, config.custom_elo, config.legacy_skill)
        self.color_buttons[config.color].setChecked(True)
        self.select_time(config.minutes, config.increment)
        self.coach.setChecked(config.coach)
        self.update_view()

    def time_index(self, minutes: int, increment: int) -> int:
        """Voce del tempo corrispondente; -1 se serve il tempo personalizzato."""
        return next((index for index, (_label, m, i) in enumerate(TIME_CONTROLS) if (m, i) == (minutes, increment)), -1)

    def select_time(self, minutes: int, increment: int = 0) -> None:
        index = self.time_index(minutes, increment)
        if index < 0:
            index = len(TIME_CONTROLS) - 1
            self.minutes.setValue(max(1, minutes))
            self.increment.setValue(increment)
        self.time.setCurrentIndex(index)

    def time_choice(self) -> tuple[int | None, int | None]:
        return TIME_CONTROLS[self.time.currentData()][1:]

    def mode(self) -> str:
        return ROBOT if self.with_robot.isChecked() else self.board_kind.currentData()

    def config(self) -> GameConfig:
        """Configurazione scelta; solleva ValueError se un valore non è valido."""
        minutes, increment = self.time_choice()
        if minutes is None:
            minutes, increment = self.minutes.value(), self.increment.value()
        color = next((key for key, widget in self.color_buttons.items() if widget.isChecked()), None)
        if color is None:
            raise ValueError("Scegli il tuo colore.")
        self.difficulty.strength()  # valida il livello: nessuna sostituzione silenziosa
        return GameConfig(mode=self.mode(), configuration=self.configuration.currentData(),
                          level=self.difficulty.level_key(), custom_elo=self.difficulty.custom_elo(),
                          legacy_skill=self.difficulty.legacy_skill, color=color, minutes=minutes,
                          increment=increment, coach=self.coach.isChecked()).validate()

    def update_view(self) -> None:
        robot = self.with_robot.isChecked()
        self.board_kind.setEnabled(not robot)
        self.configuration.setEnabled(robot)
        if robot:
            note = ("Simulazione: il braccio virtuale riproduce le mosse con pianificatore, controlli delle "
                    "collisioni e inventario dei 32 pezzi originali. Nessun comando al robot reale.")
        elif self.board_kind.currentData() == PHYSICAL:
            note = ("Muovi i pezzi sulla scacchiera reale: la webcam riconosce le mosse e tu esegui quelle di "
                    "Stockfish. La webcam non si accende da sola: avviala in Visione AI quando sei pronto.")
        else:
            note = ("Solo regole degli scacchi e Stockfish: nessun braccio, webcam, porta seriale, calibrazione "
                    "o calcolo robotico. Tutte le promozioni legali sono disponibili.")
        self.mode_note.setText(note)
        self.custom_time.setVisible(self.time_choice()[0] is None)
        try:
            config = self.config()
            strength = self.difficulty.strength()
        except (ValueError, DifficultyError) as exc:
            self.summary.setText(str(exc))
            self.start.setEnabled(False)
            return
        self.start.setEnabled(True)
        color = COLOR_LABELS[config.color].split()[-1]
        self.summary.setText(f"{self.engine_name} · {strength.short} · {color} · {config.time_label}")


def strength_from(config: GameConfig, caps: EngineCaps) -> Strength:
    """Forza di gioco di una configurazione salvata."""
    if config.level == LEGACY:
        return Strength.legacy(config.legacy_skill)
    return resolve(config.level, config.custom_elo, caps)

