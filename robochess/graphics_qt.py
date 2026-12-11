"""Controlli della grafica: selettore 2D/3D della pagina di gioco e categoria «Grafica e animazioni»."""
from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from .board_animation import MAX_DURATION_MS, SPEED_LABELS, SPEEDS
from .board_render import QUALITIES, VIEW_2D, VIEW_3D, VIEW_LABELS, GraphicsSettings

VIEW_TIPS = {
    VIEW_2D: "Scacchiera vista dall’alto, con pezzi vettoriali.",
    VIEW_3D: "Scacchiera in prospettiva fissa con pezzi Staunton tridimensionali. "
             "Solo grafica: non avvia simulatore, cinematica o webcam.",
}


class ViewToggle(QWidget):
    """Due pulsanti affiancati «2D» e «3D»: cambiano solo la visualizzazione, mai la partita."""
    changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for index, (mode, text) in enumerate(((VIEW_2D, "2D"), (VIEW_3D, "3D"))):
            control = QPushButton(text)
            control.setCheckable(True)
            control.setObjectName("segmentLeft" if index == 0 else "segmentRight")
            control.setToolTip(f"{VIEW_LABELS[mode]} · {VIEW_TIPS[mode]} Il cambio non modifica la partita.")
            control.setAccessibleName(f"Scacchiera {VIEW_LABELS[mode]}")
            control.setMinimumWidth(42)
            self.group.addButton(control, index)
            self.buttons[mode] = control
            layout.addWidget(control)
        self.buttons[VIEW_2D].setChecked(True)
        self.group.idClicked.connect(lambda index: self.changed.emit((VIEW_2D, VIEW_3D)[index]))

    def mode(self) -> str:
        return VIEW_3D if self.buttons[VIEW_3D].isChecked() else VIEW_2D

    def set_mode(self, mode: str) -> None:
        self.buttons[mode if mode in self.buttons else VIEW_2D].setChecked(True)


class GraphicsPanel(QGroupBox):
    """Preferenze di grafica e animazioni, applicate a tutte le scacchiere dell'applicazione."""
    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Grafica e animazioni", parent)
        self._loading = False
        outer = QVBoxLayout(self)
        form = QFormLayout()
        outer.addLayout(form)
        self.view = QComboBox()
        self.view.setAccessibleName("Visualizzazione predefinita della scacchiera")
        for mode in (VIEW_2D, VIEW_3D):
            self.view.addItem(VIEW_LABELS[mode], mode)
        form.addRow("Visualizzazione", self.view)
        self.animations = QCheckBox("Anima i movimenti dei pezzi")
        form.addRow(self.animations)
        self.speed = QComboBox()
        self.speed.setAccessibleName("Velocità delle animazioni")
        for key in ("off", "fast", "normal", "smooth", "custom"):
            self.speed.addItem(SPEED_LABELS[key], key)
        self.custom_ms = QSpinBox()
        self.custom_ms.setRange(50, MAX_DURATION_MS)
        self.custom_ms.setSingleStep(25)
        self.custom_ms.setSuffix(" ms")
        self.custom_ms.setAccessibleName("Durata personalizzata delle animazioni")
        speed_row = QHBoxLayout()
        speed_row.addWidget(self.speed, 1)
        speed_row.addWidget(self.custom_ms)
        form.addRow("Velocità", speed_row)
        self.captures = QCheckBox("Dissolvenza dei pezzi catturati")
        self.reduced_motion = QCheckBox("Movimento ridotto (solo dissolvenze brevi)")
        self.reduced_motion.setToolTip("Per chi preferisce meno movimento sullo schermo: i pezzi non scorrono, "
                                       "compaiono con una breve dissolvenza.")
        form.addRow(self.captures)
        form.addRow(self.reduced_motion)
        self.highlight_legal = QCheckBox("Mostra le mosse legali del pezzo selezionato")
        self.highlight_check = QCheckBox("Evidenzia il re sotto scacco")
        self.arrows = QCheckBox("Mostra le frecce dell’Allenatore e dell’analisi")
        self.arrows.setToolTip("Nelle partite online classificate le frecce restano comunque nascoste (Fair Play).")
        for control in (self.highlight_legal, self.highlight_check, self.arrows):
            form.addRow(control)
        self.shadows = QCheckBox("Ombre nella vista 3D")
        self.quality = QComboBox()
        self.quality.setAccessibleName("Qualità della vista 3D")
        for key, label in QUALITIES.items():
            self.quality.addItem(label, key)
        form.addRow(self.shadows)
        form.addRow("Qualità 3D", self.quality)
        note = QLabel("Le animazioni rappresentano soltanto mosse già confermate: non ritardano orologi, Stockfish o "
                      "partite online. La vista 3D è solo grafica e non usa il robot né il simulatore.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        outer.addWidget(note)
        self.restore(GraphicsSettings())
        for signal in (self.view.currentIndexChanged, self.animations.toggled, self.speed.currentIndexChanged,
                       self.custom_ms.valueChanged, self.captures.toggled, self.reduced_motion.toggled,
                       self.highlight_legal.toggled, self.highlight_check.toggled, self.arrows.toggled,
                       self.shadows.toggled, self.quality.currentIndexChanged):
            signal.connect(self._edited)

    def _edited(self, *_):
        if self._loading:
            return
        self._sync_enabled()
        self.changed.emit()

    def _sync_enabled(self) -> None:
        animated = self.animations.isChecked() and self.speed.currentData() != "off"
        self.speed.setEnabled(self.animations.isChecked())
        self.custom_ms.setVisible(self.speed.currentData() == "custom")
        self.custom_ms.setEnabled(animated)
        self.captures.setEnabled(animated)
        self.reduced_motion.setEnabled(animated)

    def settings(self) -> GraphicsSettings:
        settings = GraphicsSettings()
        settings.view = self.view.currentData()
        speed = self.speed.currentData()
        settings.animation.duration_ms = self.custom_ms.value() if speed == "custom" else SPEEDS[speed]
        settings.animation.enabled = self.animations.isChecked() and settings.animation.duration_ms > 0
        settings.animation.captures = self.captures.isChecked()
        settings.animation.reduced_motion = self.reduced_motion.isChecked()
        settings.highlight_legal = self.highlight_legal.isChecked()
        settings.highlight_check = self.highlight_check.isChecked()
        settings.arrows = self.arrows.isChecked()
        settings.shadows = self.shadows.isChecked()
        settings.quality = self.quality.currentData()
        return settings

    def restore(self, settings: GraphicsSettings) -> None:
        settings = deepcopy(settings)
        self._loading = True
        try:
            self.view.setCurrentIndex(max(0, self.view.findData(settings.view)))
            duration = settings.animation.duration_ms
            speed = next((key for key, ms in SPEEDS.items() if ms == duration), "custom")
            self.speed.setCurrentIndex(self.speed.findData(speed))
            self.custom_ms.setValue(max(self.custom_ms.minimum(), duration or SPEEDS["normal"]))
            self.animations.setChecked(settings.animation.enabled and duration > 0)
            self.captures.setChecked(settings.animation.captures)
            self.reduced_motion.setChecked(settings.animation.reduced_motion)
            self.highlight_legal.setChecked(settings.highlight_legal)
            self.highlight_check.setChecked(settings.highlight_check)
            self.arrows.setChecked(settings.arrows)
            self.shadows.setChecked(settings.shadows)
            self.quality.setCurrentIndex(max(0, self.quality.findData(settings.quality)))
        finally:
            self._loading = False
        self._sync_enabled()

    def set_view(self, mode: str) -> None:
        """Aggiorna la visualizzazione scelta dal selettore della pagina di gioco."""
        index = self.view.findData(mode)
        if index >= 0 and index != self.view.currentIndex():
            self.view.setCurrentIndex(index)
