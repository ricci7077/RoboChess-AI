"""Qt and local web presentation of the diagnostic state."""
from html import escape
from math import degrees

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

from .design import fit_dialog, make_scrollable
from .protocol import ArmFault
from .robot_diagnostics import DiagnosticState, MODES, SCENARIOS, TITLE

USB_NOTE = "USB reale predisposto per il collaudo futuro. L'applicazione usa l'emulatore in questa fase."


def feedback_text(state: DiagnosticState) -> str:
    sample = state.feedback
    if sample is None:
        return "Nessun campione disponibile."
    xyz = " / ".join(f"{value:.2f}" for value in sample.xyz_mm)
    joints = " / ".join(f"{degrees(angle):.1f}°" for angle in sample.joints_rad)
    loads = " / ".join(f"{value:g}" for value in sample.loads)
    torque = " / ".join("ON" if lock else "OFF" for lock in sample.torque_on)
    tilt = f"{sample.tilt_rad:.3f} rad" if sample.tilt_rad is not None else "non disponibile"
    origin = "Emulato · riferimento del banco virtuale" if state.mode == "emulator" else "USB · riferimento firmware"
    return (f"Ultimo campione T1051 · {origin}\n"
            f"TCP X/Y/Z · {xyz} mm\n"
            f"J1–J6 base / spalla / gomito / polso / rotazione / pinza · {joints}\n"
            f"Postura utensile (tit) · {tilt}\n"
            f"Carichi in unità firmware · {loads}\nBlocco coppia · {torque}\nTensione · {sample.voltage:.2f} V")


class DiagnosticsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.controller = window.robot_diagnostics
        self.setWindowTitle(TITLE)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.mode = QComboBox()
        self.scenario = QComboBox()
        self.port = QComboBox()
        for box, items in ((self.mode, MODES), (self.scenario, SCENARIOS)):
            for value, label in items.items():
                box.addItem(label, value)
        self.mode.currentIndexChanged.connect(self.update_mode_controls)
        form.addRow("&Modalità", self.mode)
        form.addRow("&Porta COM", self.port)
        form.addRow("&Scenario emulato", self.scenario)
        layout.addLayout(form)
        self.actions = {}
        for group in ((("Rileva porte COM", "scan"), ("Applica", "configure")),
                      (("Collega", "connect"), ("Leggi feedback", "read"), ("Scollega", "disconnect"))):
            row = QHBoxLayout()
            for label, action in group:
                button = QPushButton(label)
                button.clicked.connect(lambda checked=False, name=action: self.run(name))
                row.addWidget(button)
                self.actions[action] = button
            layout.addLayout(row)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        note = QLabel(USB_NOTE)
        note.setWordWrap(True)
        layout.addWidget(note)
        self.feedback = QPlainTextEdit(readOnly=True)
        self.feedback.setAccessibleName("Ultimo campione diagnostico")
        self.feedback.setMinimumHeight(145)
        layout.addWidget(self.feedback, 3)
        layout.addWidget(QLabel("Registro diagnostico"))
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setAccessibleName("Registro diagnostico")
        layout.addWidget(self.log, 2)
        self.message = ""
        self._state = None
        self._settings = None
        self.timer = QTimer(self, interval=200)
        self.timer.timeout.connect(self.refresh)
        self.refresh()
        make_scrollable(self)
        fit_dialog(self, 690, 540)

    def update_mode_controls(self):
        usb = self.mode.currentData() == "usb"
        self.port.setEnabled(usb)
        self.scenario.setEnabled(not usb)

    def run(self, action):
        fields = {"mode": self.mode.currentData(), "port": self.port.currentData() or "",
                  "scenario": self.scenario.currentData()}
        try:
            self.message = self.controller.dispatch(action, fields)
        except (ArmFault, ValueError, OSError) as error:
            self.message = str(error)
        self.refresh(keep_message=True)

    def refresh(self, *, keep_message=False):
        state = self.controller.snapshot()
        if not keep_message and state != self._state:
            self.message = ""
        self._state = state
        settings = (state.mode, state.port, state.ports, state.scenario)
        if settings != self._settings:
            previous = self._settings
            self._settings = settings
            port = self.port.currentData() if previous and previous[1] == state.port else state.port
            if previous is None or previous[0] != state.mode:
                self.mode.setCurrentIndex(self.mode.findData(state.mode))
            if previous is None or previous[3] != state.scenario:
                self.scenario.setCurrentIndex(self.scenario.findData(state.scenario))
            self.port.clear()
            self.port.addItem("Seleziona una porta", "")
            for option in state.port_options:
                self.port.addItem(option, option)
            self.port.setCurrentIndex(max(0, self.port.findData(port)))
        self.update_mode_controls()
        connection = state.connection
        self.status.setText(f"{MODES[state.mode]} · {connection}" + (f"\n{self.message}" if self.message else ""))
        self.actions["read"].setEnabled(connection == "Collegato")
        self.actions["disconnect"].setEnabled(connection == "Collegato")
        self.actions["connect"].setEnabled(connection != "Collegato")
        for field, value in ((self.feedback, feedback_text(state)), (self.log, "\n".join(state.log))):
            if field.toPlainText() != value:
                scrollbar = field.verticalScrollBar()
                follow_log = field is self.log and scrollbar.value() == scrollbar.maximum()
                field.setPlainText(value)
                if follow_log:
                    scrollbar.setValue(scrollbar.maximum())

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)


def diagnostics_page(state: DiagnosticState, token: str, message: str) -> str:
    def options(items, selected):
        return "".join(f'<option value="{escape(key)}"{" selected" if key == selected else ""}>'
                       f'{escape(label)}</option>' for key, label in items)

    connected = state.connection == "Collegato"
    connected_only = "" if connected else " disabled"
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{TITLE}</title>
<style>body{{font:1rem system-ui;color:#e5ebf6;background:#141a24;margin:0}}
main{{max-width:48rem;margin:2rem auto;padding:0 1rem}}
a{{color:#9bc3ff}}select,button{{font:inherit;padding:.45rem;border-radius:.35rem}}
button{{background:#2461d8;color:white;border:1px solid transparent}}
button[disabled]{{opacity:.55}}.row{{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap;margin:.6rem 0}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#202b3b;padding:1rem;border-radius:.35rem}}</style>
<main><p><a href="/">Configurazione robotica</a> · <a href="/teach">Teach &amp; Playback</a></p>
<h1>{TITLE}</h1><p>{MODES[state.mode]} · {escape(state.connection)}</p><p>{USB_NOTE}</p>
<p role="status">{escape(message)}</p>
<form method="post" action="/diagnostica"><input type="hidden" name="token" value="{token}">
<div class="row"><label for="mode">Modalità</label>
<select id="mode" name="mode">{options(MODES.items(), state.mode)}</select>
<label for="port">Porta COM</label><select id="port" name="port">
{options([("", "Seleziona una porta"), *((port, port) for port in state.port_options)], state.port)}</select>
<button name="action" value="scan">Rileva porte COM</button></div>
<div class="row"><label for="scenario">Scenario emulato</label>
<select id="scenario" name="scenario">{options(SCENARIOS.items(), state.scenario)}</select>
<button name="action" value="configure">Applica</button></div>
<div class="row"><button name="action" value="connect"{" disabled" if connected else ""}>Collega</button>
<button name="action" value="read"{connected_only}>Leggi feedback</button>
<button name="action" value="disconnect"{connected_only}>Scollega</button></div></form>
<h2>Feedback</h2><pre>{escape(feedback_text(state))}</pre>
<h2>Registro diagnostico</h2><pre>{escape(chr(10).join(state.log) or "Registro vuoto.")}</pre>
<p><a href="/diagnostica">Aggiorna stato</a></p></main></html>"""
