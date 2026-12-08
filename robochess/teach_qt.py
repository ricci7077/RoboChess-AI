"""Qt controls for the shared virtual teaching session."""
from pathlib import Path

import chess
from PySide6.QtCore import QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QSplitter,
                               QVBoxLayout, QWidget)

from .game import write_json
from .design import fit_dialog, make_scrollable, restyle
from .teach import (JOINTS, MAX_PROFILE_BYTES, PIECES, REFERENCES, STAGES, TITLE, deposit_label,
                    describe_pose)
from .viewport import BenchViewport


class TeachDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.controller = window.teach
        self.viewport = BenchViewport(window.bind_teach())
        self.setWindowTitle(TITLE)
        layout = QHBoxLayout(self)
        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        layout.addWidget(splitter)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(365)
        panel = QWidget()
        left = QVBoxLayout(panel)
        scroll.setWidget(panel)
        splitter.addWidget(scroll)
        display = QWidget()
        right = QVBoxLayout(display)
        splitter.addWidget(display)
        splitter.setSizes([456, 550])
        self.heading = QLabel()
        self.readout = QLabel()
        self.readout.setWordWrap(True)
        self.readout.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setAccessibleName("Esito azione didattica")
        self.queue = QLabel()
        self.queue.setWordWrap(True)
        right.addWidget(self.heading)
        right.addWidget(self.viewport, 1)
        right.addWidget(self.readout)
        right.addWidget(self.queue)
        right.addWidget(self.feedback)

        self.controls = []
        self.squares = {}
        self.coverage = QLabel()
        left.addWidget(self.coverage)
        board = QGridLayout()
        board.setSpacing(2)
        for index, square in enumerate(chess.SQUARE_NAMES):
            button = self.button(square, "select", site=square)
            button.setObjectName("squareTile")
            button.setProperty("light", bool((index // 8 + index % 8) % 2))
            button.setMinimumWidth(36)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            self.squares[square] = button
            board.addWidget(button, 7-index//8, index % 8)
        left.addLayout(board)
        settings = QFormLayout()
        self.deposits = QComboBox()
        self.stage = QComboBox()
        self.piece = QComboBox()
        for stage, label in STAGES.items():
            if stage != "reference":
                self.stage.addItem(label, stage)
        for piece, label in PIECES.items():
            self.piece.addItem(label, piece)
        self.deposits.activated.connect(lambda: self.run("select", site=self.deposits.currentData()))
        self.stage.activated.connect(lambda: self.run("select"))
        self.piece.activated.connect(lambda: self.run("select"))
        self.mm = self.increment(50)
        self.deg = self.increment(30)
        for label, widget in (("Depositi e riferimenti", self.deposits), ("Tipo di posa", self.stage),
                              ("Tipo di pezzo", self.piece), ("Passo cartesiano (mm)", self.mm),
                              ("Passo articolare (°)", self.deg)):
            settings.addRow(label, widget)
            self.controls.append(widget)
        self.mm.editingFinished.connect(lambda: self.run("select", quiet=True))
        self.deg.editingFinished.connect(lambda: self.run("select", quiet=True))
        left.addLayout(settings)
        self.selected = QLabel()
        self.selected.setWordWrap(True)
        left.addWidget(self.selected)
        jog = QGridLayout()
        axes = [(axis.upper(), f"xyz:{axis}") for axis in "xyz"]
        joints = [(f"J{i+1} {name}", f"joint:{i}") for i, name in enumerate(JOINTS)]
        for index, (label, action) in enumerate(axes + joints):
            column, row = divmod(index, 5)
            jog.addWidget(QLabel(label), row, 3*column)
            for col, sign in enumerate(("-", "+"), start=3*column+1):
                button = self.button(sign, f"{action}:{sign}")
                button.setMaximumWidth(38)
                button.setAccessibleName(f"{label} {sign}")
                jog.addWidget(button, row, col)
        groups = (
            (("Richiama posa", "recall"), ("Aggiungi alla sequenza", "queue"), ("Svuota", "clear")),
            (("Anteprima", "preview"), ("Riproduci", "play"), ("Arresta", "stop")),
            (("Salva", "save"), ("Carica", "load"), ("Importa", "import"), ("Esporta", "export")),
        )
        self.actions = {}
        for group in groups:
            self.action_row(right, group)
        self.action_row(left, (("Registra", "record"), ("Aggiorna", "update"), ("Elimina", "delete")))
        self.action_row(left, (("Registra da emulatore", "record-feedback"),
                               ("Aggiorna da emulatore", "update-feedback")))
        self.action_row(left, (("Apri pinza", "open"), ("Chiudi pinza", "close")))
        self.action_row(left, (("Sopra il riferimento", "reference"), ("Quota di presa", "contact")))
        left.addLayout(jog)
        left.addStretch()
        self._markers = None
        self.timer = QTimer(self, interval=50)
        self.timer.timeout.connect(self.refresh)
        self.drawing = None
        self.refresh()
        make_scrollable(self)
        fit_dialog(self, 1100, 760)

    @staticmethod
    def increment(maximum):
        widget = QDoubleSpinBox()
        widget.setRange(.1, maximum)
        widget.setDecimals(1)
        widget.setValue(5.)
        return widget

    def button(self, label, action, **fields):
        button = QPushButton(label)
        button.clicked.connect(lambda: self.run(action, **fields))
        if action != "stop":
            self.controls.append(button)
        return button

    def action_row(self, layout, actions):
        row = QHBoxLayout()
        for label, action in actions:
            button = self.button(label, action)
            if action == "stop":
                button.setObjectName("stop")
            self.actions[action] = button
            row.addWidget(button)
        layout.addLayout(row)

    def run(self, action, site=None, *, quiet=False):
        try:
            self.window.bind_teach()
            key = self.controller.key
            signature = self.controller.signature
            fields = {"site": site or key.site, "stage": self.stage.currentData(),
                      "piece": self.piece.currentData(), "mm": self.mm.value(), "deg": self.deg.value()}
            if action == "export":
                file, _ = QFileDialog.getSaveFileName(self, "Esporta profilo Teach",
                                                     f"Teach-{self.controller.profile.configuration}.json", "JSON (*.json)")
                if not file:
                    return
                self.check_dialog_profile(signature)
                write_json(Path(file), self.controller.draft.mapping())
                message = "Profilo esportato."
            else:
                if action == "import":
                    file, _ = QFileDialog.getOpenFileName(self, "Importa profilo Teach", "", "JSON (*.json)")
                    if not file:
                        return
                    self.check_dialog_profile(signature)
                    with Path(file).open(encoding="utf-8-sig") as stream:
                        fields["payload"] = stream.read(MAX_PROFILE_BYTES + 1)
                message = self.controller.dispatch(action, fields)
            if not quiet:
                self.feedback.setText(message)
        except (ValueError, OSError, RuntimeError) as error:
            self.feedback.setText(str(error))
        self.refresh()

    def check_dialog_profile(self, signature):
        self.window.bind_teach()
        if self.controller.signature != signature:
            raise ValueError("Configurazione o geometria cambiata. Verifica il profilo attivo.")

    def refresh(self):
        try:
            robot = self.window.bind_teach()
        except ValueError as error:
            self.feedback.setText(str(error))
            return
        current = self.controller.snapshot()
        self.viewport.session = robot
        drawing = (id(robot), robot.arm_pose.joints, robot.planned, len(robot.sim.trajectory))
        if drawing != self.drawing:
            self.drawing = drawing
            self.viewport.update()
        key = self.controller.key
        stored = key in self.controller.draft.poses
        sites = frozenset(item.site for item in self.controller.draft.poses)
        markers = (self.controller.signature, sites, key, self.controller.mm, self.controller.deg)
        if self._markers != markers:
            self._markers = markers
            self.coverage.setText(f"Postazioni registrate · {len(sites)}/{66 + len(current['deposits'])} · ✓ presenti")
            for square, button in self.squares.items():
                button.setText(square + (" ✓" if square in sites else ""))
                restyle(button, "chosen", square == key.site)
                button.setAccessibleName(f"{square} · {'registrata' if square in sites else 'mancante'}")
            with QSignalBlocker(self.deposits):
                self.deposits.clear()
                self.deposits.addItem("Seleziona un deposito o un riferimento", "")
                for site, label in (*REFERENCES.items(), *((s, deposit_label(s, current["first"]))
                                                          for s in current["deposits"])):
                    self.deposits.addItem(label + (" ✓" if site in sites else ""), site)
                self.deposits.setCurrentIndex(max(0, self.deposits.findData(key.site)))
            for widget, value in ((self.stage, key.stage), (self.piece, key.piece)):
                with QSignalBlocker(widget):
                    widget.setCurrentIndex(max(0, widget.findData(value)))
            for widget, value in ((self.mm, current["mm"]), (self.deg, current["deg"])):
                if not widget.hasFocus():
                    widget.setValue(value)
        self.heading.setText(f"{current['configuration']} · Robot virtuale · {'In movimento' if robot.busy else 'Fermo'}")
        status = "registrata" if stored else "mancante"
        if current["capture_method"] == "roarm-emulator":
            status += " da feedback emulato"
        self.selected.setText(f"{key.label} · {status}")
        self.readout.setText(describe_pose(current["pose"]))
        self.queue.setText("Sequenza · " + (" → ".join(current["queue"]) or "vuota"))
        for control in self.controls:
            control.setEnabled(not robot.busy)
        for widget in (self.stage, self.piece):
            widget.setEnabled(not robot.busy and key.site not in REFERENCES)
        for action in ("update", "delete", "recall", "queue"):
            self.actions[action].setEnabled(stored and not robot.busy)
        self.actions["record"].setEnabled(not stored and not robot.busy)
        self.actions["record-feedback"].setEnabled(not stored and not robot.busy)
        self.actions["update-feedback"].setEnabled(stored and not robot.busy)
        self.actions["stop"].setEnabled(robot.busy)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
