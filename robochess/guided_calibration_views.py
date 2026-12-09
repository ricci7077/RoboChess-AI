"""Shared presentation and Qt dialog for the guided virtual calibration."""
from html import escape
from pathlib import Path

import chess
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from .design import fit_dialog, make_scrollable, restyle
from .game import write_json
from .guided_calibration import REFERENCE_HEIGHT_MM, STEPS, TITLE
from .robotics.hybrid import CONFIGURATIONS
from .teach import JOINTS, REFERENCES, deposit_label
from .teach_qt import TeachDialog

ACTIONS = {
    "start": "Inizia calibrazione", "resume": "Riprendi da disco", "configuration": "Applica configurazione",
    "confirm": "Conferma i dati", "references": "Imposta riferimenti", "fit": "Stima piano e griglia",
    "move": "Vai alla posizione", "static": "Prepara posa statica", "stop": "Arresta",
    "read": "Leggi feedback", "record": "Registra", "correct": "Correggi",
    "verify": "Verifica percorso", "previous": "Precedente", "next": "Successivo",
    "save-progress": "Salva progresso", "save-profile": "Salva profilo", "export": "Esporta JSON",
}
GROUPS = (("start", "resume"), ("confirm", "fit"), ("move", "static", "stop"),
          ("read", "record", "correct", "verify"), ("previous", "next"),
          ("save-progress", "save-profile", "export"))
JOG = tuple((axis.upper(), f"xyz:{axis}") for axis in "xyz") + tuple(
    (f"J{i+1} {joint}", f"joint:{i}") for i, joint in enumerate(JOINTS))


def enabled(state, action):
    step = state["step"]
    if state["busy"]:
        return action == "stop"
    if action in ("resume", "configuration"):
        return True
    if action == "start":
        return step is None
    if step is None:
        return False
    if action in ("move", "static"):
        return bool(state["allowed"])
    return {"read": True, "stop": False, "confirm": step in (1, 2), "references": step in (2, 3, 4),
            "fit": step == 5, "record": step in (3, 4, 8, 9), "correct": step in (7, 8, 9),
            "verify": step in (6, 7, 8, 9),
            "previous": step > 0, "next": step < len(STEPS)-1, "save-progress": True,
            "save-profile": step >= 10 and state["fit"] is not None, "export": True}.get(action, True)


def heading(state):
    step = state["step"]
    if step is None:
        return "Scegli una configurazione e inizia o riprendi la calibrazione."
    return f"{step+1}/{len(STEPS)} · {STEPS[step]}"


def instruction(state):
    step = state["step"]
    offset = f"{REFERENCE_HEIGHT_MM:g} mm"
    if step == 1:
        return f"Scacchiera {state['board_mm']:g} × {state['board_mm']:g} mm · Caselle {state['square_mm']:g} mm."
    if step == 2:
        x, y, z = state["board_origin"]
        bx, by, bz = state["robot_origin"]
        return (f"Centro a1 · {x:g} / {y:g} / {z:g} mm. Base · {bx:g} / {by:g} / {bz:g} mm. "
                f"Orientamento · {state['yaw_deg']:g}°. Quota di sicurezza · {state['safe_z']:g} mm. "
                f"Depositi · {state['deposit_count']}.")
    if step in (3, 4):
        return (f"Porta la punta al centro evidenziato, {offset} sopra il piano, poi registra. "
                "La posa statica prepara il modello virtuale quando serve acquisire un riferimento senza percorrere una traiettoria.")
    if step == 5:
        return "Stima il piano e l'orientamento dai punti emulati. Il residuo misura la coerenza dei riferimenti."
    if step == 6:
        return "Seleziona un punto candidato per verificare un percorso dalla posizione corrente."
    if step in (7, 8, 9):
        return "Seleziona il punto, posiziona il braccio con i controlli Teach e acquisisci la correzione."
    if step == 10:
        return "Salva una nuova revisione locale. Le posizioni ancora da controllare compaiono nel rapporto."
    if step == 11:
        return "Esamina il rapporto ed esporta la revisione virtuale."
    return ""


def point_status(row):
    status = row["source"]
    if row["check"] == "":
        return f"{status} · verificata virtualmente"
    if row["check"]:
        return f"{status} · da controllare"
    return status


def marker(row):
    sign = "✓" if row["check"] == "" else "!" if row["check"] else ""
    prefix = "R" if row["source"] == "registrata" else "C" if row["source"] == "corretta" else ""
    return " ".join(part for part in (row["site"], prefix + sign) if part)


def selected_text(state, rows):
    if not state["allowed"]:
        return ""
    row = rows[state["site"]]
    target = state["target"]
    xyz = " · Quota di riferimento XYZ " + " / ".join(f"{value:.2f}" for value in target) + " mm" if target else ""
    return f"{row['site']} · {point_status(row)}{xyz}"


def report_text(state):
    report, fit = state["report"], state["fit"]
    if state["step"] is None:
        return ""
    lines = [f"Registrate o corrette · {report['registered']}. Percorsi verificati · {report['verified']}."]
    if fit:
        precision = report["precision"]
        lines += [f"Griglia stimata · 64 caselle da {fit['square_mm']:.2f} mm · orientamento {fit['yaw_deg']:.2f}°.",
                  f"Scostamento geometrico massimo dalla griglia nominale · {precision['geometric_delta_mm']:.2f} mm.",
                  f"Residuo di calibrazione · RMS {fit['rms_mm']:.2f} mm · max {fit['max_mm']:.2f} mm."]
        delta = precision["emulated_target_delta_mm"]
        if delta:
            lines.append(f"Scostamento di posizionamento emulato massimo · {max(delta.values()):.2f} mm.")
    if state["step"] >= 5:
        lines += ["", "Riferimenti o posizioni mancanti · " + (", ".join(report["missing"]) or "nessuno"),
                  f"Depositi con sola quota nominale · {len(report['unrecorded_deposits'])}.",
                  "Candidate o pose senza verifica di percorso · " + (", ".join(report["unchecked"]) or "nessuna")]
        if report["invalid"]:
            lines += ["", "Verifiche da controllare"] + [f"{site} · {error}" for site, error in report["invalid"].items()]
        lines += ["", "Precisione fisica, ripetibilità ed errore pinza · da misurare sul banco reale."]
    return "\n".join(lines)


class GuidedCalibrationDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(TITLE)
        main = QHBoxLayout(self)
        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        main.addWidget(splitter)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setMinimumWidth(365)
        container = QWidget()
        scroll.setWidget(container)
        panel = QVBoxLayout(container)
        splitter.addWidget(scroll)
        display = QWidget()
        details = QVBoxLayout(display)
        splitter.addWidget(display)
        splitter.setSizes([435, 560])
        self.mode = QComboBox()
        for value, label in CONFIGURATIONS:
            self.mode.addItem(label, value)
        self.controls = {}
        self.action_row(panel, ("configuration",), self.mode)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(STEPS))
        panel.addWidget(self.progress)
        self.step_label = QLabel()
        self.step_label.setWordWrap(True)
        panel.addWidget(self.step_label)
        self.instructions = QLabel()
        self.instructions.setWordWrap(True)
        panel.addWidget(self.instructions)
        squares = QGridLayout()
        squares.setSpacing(2)
        self.squares = {}
        for i, square in enumerate(chess.SQUARE_NAMES):
            tile = QPushButton(square)
            tile.setObjectName("squareTile")
            tile.setProperty("light", bool((i // 8 + i % 8) % 2))
            tile.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            tile.setMinimumWidth(39)
            tile.clicked.connect(lambda checked=False, site=square: self.run("select", site=site))
            self.squares[square] = tile
            squares.addWidget(tile, 7-i//8, i % 8)
        panel.addLayout(squares)
        legend = QLabel("R · registrata   C · corretta   ✓ · verificata   ! · da controllare")
        legend.setWordWrap(True)
        panel.addWidget(legend)
        self.selected = QLabel()
        self.selected.setWordWrap(True)
        panel.addWidget(self.selected)
        self.targets = QComboBox()
        self.targets.activated.connect(lambda: self.run("select", site=self.targets.currentData()))
        inputs = QFormLayout()
        self.corners = QLineEdit()
        self.centers = QLineEdit()
        inputs.addRow("Depositi e Home", self.targets)
        inputs.addRow("Angoli", self.corners)
        inputs.addRow("Centri", self.centers)
        self.inputs = inputs
        panel.addLayout(inputs)
        self.action_row(panel, ("references",))
        self.replace = QCheckBox("Confermo la sostituzione della posa o della bozza attiva")
        self.mm = TeachDialog.increment(50)
        self.deg = TeachDialog.increment(30)
        jog_panel = QWidget()
        jog_panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.jog_panel = jog_panel
        jog_controls = QVBoxLayout(jog_panel)
        jog_controls.setContentsMargins(0, 0, 0, 0)
        increments = QHBoxLayout()
        for label, widget in (("Passo cartesiano (mm)", self.mm), ("Passo articolare (°)", self.deg)):
            increments.addWidget(QLabel(label))
            increments.addWidget(widget)
        jog_controls.addLayout(increments)
        jog = QGridLayout()
        self.jog = []
        for index, (label, action) in enumerate(JOG):
            col, row = divmod(index, 5)
            jog.addWidget(QLabel(label), row, 3*col)
            for delta, sign in enumerate(("-", "+"), 1):
                button = QPushButton(sign)
                button.setMaximumWidth(38)
                button.setAccessibleName(f"{label} {sign}")
                button.clicked.connect(lambda checked=False, name=f"{action}:{sign}": self.run(name))
                self.jog.append(button)
                jog.addWidget(button, row, 3*col+delta)
        jog_controls.addLayout(jog)
        panel.addStretch()
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)
        self.report = QPlainTextEdit(readOnly=True)
        self.report.setAccessibleName("Rapporto della calibrazione virtuale")
        details.addWidget(QLabel("Calibrazione virtuale"))
        details.addWidget(self.feedback)
        for group in GROUPS[:-1]:
            self.action_row(details, group)
        details.addWidget(self.replace)
        details.addWidget(jog_panel)
        details.addWidget(self.report, 1)
        self.action_row(details, GROUPS[-1])
        open_teach = QPushButton("Apri Teach & Playback (3D)")
        open_teach.clicked.connect(window.open_teach)
        details.addWidget(open_teach)
        self.state = None
        self.timer = QTimer(self, interval=200)
        self.timer.timeout.connect(self.refresh)
        self.refresh()
        make_scrollable(self)
        fit_dialog(self, 1080, 765)

    def action_row(self, layout, actions, widget=None):
        row = QHBoxLayout()
        if widget:
            row.addWidget(widget)
        for action in actions:
            button = QPushButton(ACTIONS[action])
            button.clicked.connect(lambda checked=False, name=action: self.run(name))
            self.controls[action] = button
            row.addWidget(button)
        layout.addLayout(row)

    def run(self, action, site=None):
        state = self.state
        fields = dict(signature=state["signature"], configuration=self.mode.currentData(),
                      site=site or state["site"], corners=self.corners.text(), centers=self.centers.text(),
                      mm=str(self.mm.value()), deg=str(self.deg.value()),
                      replace="1" if self.replace.isChecked() else "")
        try:
            if action == "export":
                mapping = self.window.guided_export(state["signature"])
                file, _ = QFileDialog.getSaveFileName(
                    self, "Esporta calibrazione virtuale", f"Calibrazione-{state['configuration']}.json", "JSON (*.json)")
                if not file:
                    return
                write_json(Path(file), mapping)
                message = "Calibrazione esportata."
            else:
                message = self.window.run_guided(action, fields)
        except (ValueError, OSError, RuntimeError) as error:
            message = str(error)
        self.replace.setChecked(False)
        self.feedback.setText(message)
        self.refresh()

    def refresh(self):
        try:
            state = self.window.guided_state()
        except (ValueError, RuntimeError) as error:
            self.feedback.setText(str(error))
            return
        old, self.state = self.state, state
        if state == old:
            return
        if old is None or old["configuration"] != state["configuration"]:
            self.mode.setCurrentIndex(self.mode.findData(state["configuration"]))
        for key, widget in (("corners", self.corners), ("centers", self.centers)):
            if old is None or old[key] != state[key]:
                widget.setText(" ".join(state[key]))
            show = state["step"] in (2, 3, 4)
            self.inputs.labelForField(widget).setVisible(show)
            widget.setVisible(show)
            widget.setEnabled(enabled(state, "references"))
        for key, widget in (("mm", self.mm), ("deg", self.deg)):
            if old is None or (old[key] != state[key] and not widget.hasFocus()):
                widget.setValue(state[key])
        self.progress.setValue(0 if state["step"] is None else state["step"]+1)
        self.step_label.setText(heading(state))
        self.instructions.setText(instruction(state))
        rows = {row["site"]: row for row in state["rows"]}
        for square, button in self.squares.items():
            row = rows[square]
            button.setText(marker(row))
            button.setAccessibleName(f"{square} · {point_status(row)}")
            button.setEnabled(square in state["allowed"] and not state["busy"])
            restyle(button, "chosen", square == state["site"] and square in state["allowed"])
        self.selected.setText(selected_text(state, rows))
        self.targets.clear()
        self.targets.addItem("Seleziona una postazione", "")
        for site in state["allowed"]:
            if site not in chess.SQUARE_NAMES:
                label = REFERENCES[site] if site in REFERENCES else deposit_label(site, state["first"])
                self.targets.addItem(f"{label} · {point_status(rows[site])}", site)
        self.targets.setCurrentIndex(max(0, self.targets.findData(state["site"])))
        self.targets.setEnabled(self.targets.count() > 1 and not state["busy"])
        self.targets.setVisible(self.targets.count() > 1)
        self.inputs.labelForField(self.targets).setVisible(self.targets.count() > 1)
        self.controls["references"].setVisible(state["step"] in (2, 3, 4))
        self.jog_panel.setVisible(bool(state["allowed"]))
        for action, button in self.controls.items():
            button.setEnabled(enabled(state, action))
        for button in self.jog:
            button.setEnabled(state["step"] is not None and not state["busy"])
        report = report_text(state)
        if self.report.toPlainText() != report:
            self.report.setPlainText(report)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)


def guided_page(state, token, message):
    head = f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{TITLE}</title>
<style>body{{margin:0;background:#141a24;color:#e5ebf6;font:1rem system-ui}}
main{{max-width:65rem;margin:2rem auto;padding:0 1rem}}
a{{color:#9bc3ff}}select,input,button{{font:inherit;padding:.45rem;border-radius:.35rem}}
button{{background:#2461d8;color:white;border:1px solid transparent;cursor:pointer}}
button[disabled]{{opacity:.55;cursor:default}}.row{{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap;margin:.6rem 0}}
.content{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,25rem),1fr));gap:1.2rem}}
.board{{display:grid;grid-template-columns:repeat(8,1fr);gap:2px}}
.board button{{padding:.42rem .05rem;background:#253247}}
.board .light{{background:#374861}}.board button[aria-pressed=true]{{outline:2px solid #61cab0;z-index:1}}
progress{{width:100%}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#202b3b;padding:1rem;border-radius:.35rem}}
.jog{{display:grid;grid-template-columns:1fr max-content max-content;gap:.3rem;align-items:center}}
</style>"""
    refresh = ('<meta http-equiv="refresh" content="1;url=/calibrazione">'
               if state and state["busy"] else "")
    header = (f'{head}{refresh}<main><p><a href="/">Configurazione robotica</a> · '
              f'<a href="/teach">Teach &amp; Playback</a></p><h1>{TITLE}</h1>'
              f'<p role="status">{escape(message)}</p>')
    if state is None:
        return header + "</main></html>"

    def button(action, label=None, *, available=None, attrs=""):
        ready = enabled(state, action) if available is None else available
        flag = "" if ready else " disabled"
        return f'<button name="action" value="{action}"{flag}{attrs}>{escape(label or ACTIONS[action])}</button>'

    def options(items, selected):
        return "".join(f'<option value="{escape(key)}"{" selected" if key == selected else ""}>'
                       f'{escape(label)}</option>' for key, label in items)

    rows = {row["site"]: row for row in state["rows"]}
    squares = []
    for rank in range(7, -1, -1):
        for file in range(8):
            site = chess.square_name(chess.square(file, rank))
            label = f"{site} · {point_status(rows[site])}"
            active = site == state["site"] and site in state["allowed"]
            attrs = (f' class="{"light" if (rank+file)%2 else "dark"}"'
                     f' aria-pressed="{str(active).lower()}" aria-label="{escape(label)}"')
            squares.append(button(f"select:{site}", marker(rows[site]),
                                  available=site in state["allowed"] and not state["busy"], attrs=attrs))
    deposits = [(site, (REFERENCES[site] if site in REFERENCES else deposit_label(site, state["first"]))
                      + f" · {point_status(rows[site])}")
                for site in state["allowed"] if site not in chess.SQUARE_NAMES]
    deposit_inputs = ""
    if deposits:
        deposit_inputs = (f'<div class="row"><label for="deposit">Depositi, Home e parcheggio</label>'
                          f'<select id="deposit" name="deposit">{options(deposits, state["site"])}</select>'
                          f'{button("select-deposit", "Seleziona", available=not state["busy"])}</div>')
    groups = []
    for group in GROUPS[:-1]:
        group_buttons = [button(action) for action in group
                         if enabled(state, action) or action in ("previous", "next", "stop")]
        if group_buttons:
            groups.append(f'<div class="row">{"".join(group_buttons)}</div>')
    groups.append('<div class="row">' + button("save-progress") + button("save-profile")
                  + (f'<a href="/calibrazione/export?token={token}">Esporta JSON</a>'
                     if enabled(state, "export") else "") + "</div>")
    config = options(CONFIGURATIONS, state["configuration"])
    references = ""
    if enabled(state, "references"):
        references = (f'<div class="row"><label for="corners">Angoli</label>'
                      f'<input id="corners" name="corners" value="{escape(" ".join(state["corners"]))}">'
                      f'<label for="centers">Centri</label>'
                      f'<input id="centers" name="centers" value="{escape(" ".join(state["centers"]))}">'
                      f'{button("references")}</div>')
    jog = ""
    if state["step"] is not None:
        buttons = []
        for label, action in JOG:
            buttons.append(f"<span>{label}</span>")
            buttons.extend(button(f"{action}:{sign}", sign, available=not state["busy"],
                                  attrs=f' aria-label="{label} {sign}"') for sign in ("-", "+"))
        jog = f"""<div class="row"><label for="mm">Passo cartesiano (mm)</label>
<input id="mm" name="mm" type="number" step=".1" min=".1" max="50" value="{state['mm']}">
<label for="deg">Passo articolare (°)</label>
<input id="deg" name="deg" type="number" step=".1" min=".1" max="30" value="{state['deg']}"></div>
<div class="jog">{''.join(buttons)}</div>"""
    progress = 0 if state["step"] is None else state["step"]+1
    return header + f"""
<form method="post" action="/calibrazione">
<input type="hidden" name="token" value="{token}">
<input type="hidden" name="signature" value="{state['signature']}">
<input type="hidden" name="site" value="{state['site']}">
<div class="row"><label for="configuration">Configurazione</label>
<select id="configuration" name="configuration">{config}</select>{button("configuration")}</div>
<div class="content"><section>
<h2>{escape(heading(state))}</h2><progress max="{len(STEPS)}" value="{progress}"></progress>
<p>{escape(instruction(state))}</p><div class="board">{''.join(squares)}</div>
<p>R · registrata. C · corretta. ✓ · verificata. ! · da controllare.</p>
<p>{escape(selected_text(state, rows))}</p>{deposit_inputs}{references}{jog}</section>
<section><p>{state['configuration']} · Calibrazione virtuale</p>
<p><label><input type="checkbox" name="replace" value="1"> Confermo la sostituzione della posa o della bozza attiva</label></p>
{''.join(groups)}
<h2>Rapporto</h2><pre>{escape(report_text(state))}</pre></section></div></form></main></html>"""
