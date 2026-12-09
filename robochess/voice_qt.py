"""Interfaccia vocale Qt e gestione dei processi audio locali."""
from __future__ import annotations

from collections import deque
from dataclasses import asdict
import json
import sys
from time import monotonic

import chess
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from .coach_qt import FREE, REVIEW
from .fair_play import FAIR_PLAY_MESSAGE, fair_play
from .voice import VoiceSettings, coach_speech, spoken_move, turn_text, voice_intent
from .voice_recognition import model_path
from .voice_windows import windows_speech_command

COACH_AUDIO = {"coach_request", "explanations"}


class VoicePanel(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.queue = deque(maxlen=6)
        self.kind = ""
        self.current: tuple[str, str] | None = None
        self.message = {}
        self.error = ""
        self.cancelled = False
        self.last_audio = float("-inf")
        self.suppressed_coach = None
        self.game = window.session.game
        self.ply = len(self.game.board.move_stack)
        self.result = self.game.result
        self.end_marker = (self.game.draw_claimed, self.game.timeout_color)
        self.start_pending = False
        self.optical_issue = ""
        self.fault = ""
        self.process = QProcess(self)
        self.process.started.connect(self.started)
        self.process.readyReadStandardOutput.connect(self.read_messages)
        self.process.readyReadStandardError.connect(self.process.readAllStandardError)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.timed_out)
        self.payload: bytes | None = None
        self.queried_voices = False

        outer = QVBoxLayout(self)
        settings = QGroupBox("Assistente vocale italiano")
        form = QFormLayout(settings)
        outer.addWidget(settings)
        self.enabled = QCheckBox("Attiva assistente vocale")
        self.moves = QCheckBox("Attiva annunci delle mosse")
        self.explanations = QCheckBox("Attiva spiegazioni vocali")
        self.warnings = QCheckBox("Attiva avvisi vocali")
        self.commands = QCheckBox("Abilita comandi vocali")
        for field in (self.enabled, self.moves, self.explanations, self.warnings, self.commands):
            form.addRow(field)
        self.microphone = QComboBox()
        self.microphone.addItem("Predefinito di Windows", "")
        self.synth_voice = QComboBox()
        self.synth_voice.addItem("Prima voce italiana disponibile", "")
        self.find_microphones = QPushButton("Rileva microfoni")
        self.find_microphones.clicked.connect(self.list_microphones)
        self.find_voices = QPushButton("Rileva voci")
        self.find_voices.clicked.connect(self.list_voices)
        for label, field, refresh in (("Microfono", self.microphone, self.find_microphones),
                                      ("Voce italiana", self.synth_voice, self.find_voices)):
            row = QHBoxLayout()
            row.addWidget(field, 1)
            row.addWidget(refresh)
            form.addRow(label, row)
        self.volume = QSpinBox()
        self.volume.setRange(0, 100)
        self.volume.setSuffix(" %")
        form.addRow("Volume", self.volume)
        self.rate = QSpinBox()
        self.rate.setRange(-5, 5)
        form.addRow("Velocità", self.rate)
        actions = QHBoxLayout()
        self.try_voice = QPushButton("Prova voce")
        self.try_voice.clicked.connect(lambda: self.say("Prova della voce italiana di RoboChess.", "manual"))
        self.talk = QPushButton("Premi per parlare")
        self.talk.setToolTip("Tieni premuto fino alla fine del comando, poi rilascia.")
        self.talk.setAutoRepeat(False)
        self.talk.pressed.connect(self.listen)
        self.talk.released.connect(self.release)
        self.stop_button = QPushButton("Interrompi voce")
        self.stop_button.clicked.connect(self.stop)
        save = QPushButton("Salva impostazioni vocali")
        save.clicked.connect(lambda: window.action(window.save_preferences))
        for widget in (self.try_voice, self.talk, self.stop_button, save):
            actions.addWidget(widget)
        form.addRow(actions)

        activity = QGroupBox("Attività vocale")
        status = QFormLayout(activity)
        outer.addWidget(activity)
        self.mic_status = self._label("Microfono spento")
        self.speech_status = self._label("Voce disattivata")
        self.last_command = self._label("—")
        self.last_response = self._label("—")
        for name, label in (("Stato del microfono", self.mic_status), ("Sintesi", self.speech_status),
                            ("Ultimo comando riconosciuto", self.last_command),
                            ("Ultima risposta pronunciata", self.last_response)):
            status.addRow(name, label)
        outer.addStretch()
        self.restore_preferences({})
        self.enabled.toggled.connect(self.enabled_changed)
        self.commands.toggled.connect(self.commands_changed)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    @staticmethod
    def _choices(field: QComboBox, options, chosen: str):
        default = field.itemText(0)
        field.clear()
        field.addItem(default, "")
        for key, label in options:
            field.addItem(label, key)
        index = field.findData(chosen)
        if index < 0:
            name = chosen.rsplit("\\", 1)[-1]
            field.addItem(f"{name} · da verificare", chosen)
            index = field.count() - 1
        field.setCurrentIndex(index)

    def restore_preferences(self, value):
        settings = VoiceSettings.restore(value)
        self.enabled.setChecked(settings.enabled)
        self.moves.setChecked(settings.moves)
        self.explanations.setChecked(settings.explanations)
        self.warnings.setChecked(settings.warnings)
        self.commands.setChecked(settings.commands)
        self.volume.setValue(settings.volume)
        self.rate.setValue(settings.rate)
        self._choices(self.synth_voice, (), settings.voice)
        self._choices(self.microphone, (), settings.microphone)
        self.update_controls()

    def preferences(self) -> dict:
        return asdict(VoiceSettings(self.enabled.isChecked(), self.moves.isChecked(),
                                    self.explanations.isChecked(), self.warnings.isChecked(),
                                    self.commands.isChecked(), self.microphone.currentData() or "",
                                    self.synth_voice.currentData() or "", self.volume.value(), self.rate.value()))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.queried_voices and not self.kind:
            self.list_voices()

    def hideEvent(self, event):
        if self.kind == "listen":
            self.stop()
        super().hideEvent(event)

    def update_controls(self):
        enabled = self.enabled.isChecked()
        self.try_voice.setEnabled(enabled)
        # Resta abilitato durante la registrazione perché Qt deve consegnare il rilascio del pulsante.
        self.talk.setEnabled(enabled and self.commands.isChecked())
        self.stop_button.setEnabled(bool(self.kind or self.queue))

    def enabled_changed(self):
        if self.enabled.isChecked():
            self.speech_status.setText("Voce pronta")
        else:
            self.stop()
            self.speech_status.setText("Voce disattivata")
        self.update_controls()

    def commands_changed(self):
        if not self.commands.isChecked() and self.kind == "listen":
            self.stop()
        self.update_controls()

    def _start(self, kind, command, seconds, payload=None):
        self.kind = kind
        self.payload = payload
        self.message = {}
        self.error = ""
        self.cancelled = False
        program, arguments = command
        self.timeout.start(seconds * 1000)
        self.process.start(program, arguments)
        self.update_controls()

    def started(self):
        if self.payload is not None:
            self.process.write(self.payload)
        if self.kind != "listen":
            self.process.closeWriteChannel()
        self.payload = None

    def read_messages(self):
        while self.process.canReadLine():
            try:
                message = json.loads(bytes(self.process.readLine()))
            except (UnicodeError, ValueError):
                continue
            if not isinstance(message, dict):
                continue
            self.message.update(message)
            if "listening" in message and not self.cancelled:
                status = "In ascolto · rilascia per terminare" if message["listening"] else "Elaborazione locale · microfono spento"
                self.mic_status.setText(status)

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart and self.kind:
            self.error = "Impossibile avviare il componente audio locale."
            self.finished(1)

    def timed_out(self):
        self.error = "Tempo di risposta del componente audio superato."
        self.process.kill()

    def finished(self, exit_code, *_):
        self.read_messages()
        self.process.readAllStandardError()
        self.timeout.stop()
        kind, self.kind = self.kind, ""
        error = self.error or self.message.get("error", "")
        if exit_code and not error:
            error = "Il componente audio locale si è chiuso con un errore."
        if kind == "speak":
            self.last_audio = monotonic()
            if not self.cancelled and not error and self.message.get("spoken") and self.current:
                self.last_response.setText(self.current[1])
            self.current = None
        if not self.cancelled:
            self._finish_operation(kind, error)
        self.update_controls()
        self.play_next()

    def _finish_operation(self, kind: str, error: str):
        if kind in ("listen", "microphones"):
            self.mic_status.setText(error or "Microfono spento")
        else:
            self.speech_status.setText(error or ("Voce pronta" if self.enabled.isChecked() else "Voce disattivata"))
        if error:
            if kind == "speak":
                self.queue.clear()
            return
        if kind == "voices":
            data = self.message.get("voices", [])
            self._choices(self.synth_voice, [(voice["id"], voice["name"]) for voice in data],
                          self.synth_voice.currentData())
            if not data:
                self.speech_status.setText("Installa una voce italiana nelle Impostazioni di Windows.")
        elif kind == "microphones":
            names = self.message.get("devices", [])
            self._choices(self.microphone, [(name, name) for name in names], self.microphone.currentData())
            if not names:
                self.mic_status.setText("Nessun microfono disponibile.")
        elif kind == "listen" and self.enabled.isChecked() and self.commands.isChecked():
            text = self.message.get("text", "")
            self.last_command.setText(text or "Nessun comando riconosciuto")
            intent = voice_intent(text, self.message.get("confidence", []))
            if intent is None:
                self.mic_status.setText("Comando incerto o sconosciuto. Riprova.")
            else:
                self.dispatch(intent)

    def start_windows(self, mode, seconds, **fields):
        try:
            command = windows_speech_command()
        except OSError as exc:
            self.speech_status.setText(str(exc))
            self.current = None
            self.queue.clear()
            return False
        payload = json.dumps({"mode": mode, **fields}).encode("ascii") + b"\n"
        self._start("speak" if mode == "play" else mode, command, seconds, payload)
        return True

    def list_voices(self):
        if not self.kind:
            self.queried_voices = self.start_windows("voices", 12)

    def list_microphones(self):
        if not self.kind:
            self.mic_status.setText("Ricerca dei microfoni · acquisizione spenta")
            self._start("microphones", (sys.executable, ["-m", "robochess.voice_recognition", "devices"]), 10)

    def listen(self):
        if not (self.enabled.isChecked() and self.commands.isChecked()):
            return
        if self.kind or self.queue or monotonic() - self.last_audio < .45:
            self.mic_status.setText("Attendi la fine della voce o premi Interrompi voce, poi riprova.")
            return
        self.mic_status.setText("Apertura del microfono…")
        self._start("listen", (sys.executable, ["-m", "robochess.voice_recognition", "listen",
                                              str(model_path().resolve()), self.microphone.currentData() or ""]), 30)

    def release(self):
        if self.kind == "listen":
            self.process.closeWriteChannel()

    def _allowed(self, category: str) -> bool:
        if not self.enabled.isChecked() or self.kind == "listen":
            return False
        if fair_play.active and category in COACH_AUDIO | {"moves"}:
            return False
        check = {"moves": self.moves, "online": self.moves, "explanations": self.explanations,
                 "warnings": self.warnings}.get(category)
        return check is None or check.isChecked()

    def say(self, text: str, category: str):
        if not text or not self._allowed(category):
            return
        item = (category, text.strip())
        if item == self.current or item in self.queue:
            return
        self.queue.append(item)
        self.play_next()
        self.update_controls()

    def play_next(self):
        if self.kind:
            return
        while self.queue:
            category, text = self.queue.popleft()
            if self._allowed(category):
                self.current = (category, text)
                self.speech_status.setText("Riproduzione in corso…")
                self.start_windows("play", 55, text=text, voice=self.synth_voice.currentData(),
                                   volume=self.volume.value(), rate=self.rate.value())
                return

    def stop(self):
        self.queue.clear()
        self.suppressed_coach = self.window.coach.job
        if self.kind:
            self.cancelled = True
            self.process.kill()
        self.mic_status.setText("Microfono spento")
        self.speech_status.setText("Voce interrotta" if self.enabled.isChecked() else "Voce disattivata")
        self.update_controls()

    def shutdown(self):
        self.stop()
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.waitForFinished(800)

    def reset_game(self, game):
        if game is self.game:
            return
        self.game, self.ply, self.result = game, len(game.board.move_stack), game.result
        self.end_marker = (game.draw_claimed, game.timeout_color)
        self.start_pending = False
        self.optical_issue = self.fault = ""
        self.queue.clear()
        if self.kind in ("speak", "listen"):
            self.stop()

    def new_game(self, *, deferred=False):
        self.start_pending = deferred
        if not deferred:
            self.say("Inizio partita. " + turn_text(self.game), "moves")

    def sync_game(self):
        game = self.window.session.game
        self.reset_game(game)
        board = game.board
        ply = len(board.move_stack)
        physical = self.window.physical
        if self.start_pending and physical is not None and physical.confirmed_image is not None:
            self.new_game()
        marker = (game.draw_claimed, game.timeout_color)
        changed = ply != self.ply or marker != self.end_marker
        enabled = self.enabled.isChecked()
        if ply > self.ply and enabled:
            replay = board.copy()
            pending = []
            while len(replay.move_stack) > self.ply:
                pending.append(replay.pop())
            announcements = []
            for move in reversed(pending):
                engine = not (physical and physical.mirror) and replay.turn != self.window.session.human_color
                announcements.append(spoken_move(replay, move, engine=engine))
                replay.push(move)
            if not game.finished and (board.turn == self.window.session.human_color or physical and physical.mirror):
                announcements.append(turn_text(game))
            self.say(" ".join(announcements), "moves")
        if changed:
            result = game.result
            if enabled and self.result != result and game.finished and not board.is_checkmate():
                self.say(turn_text(game), "moves")
            self.result = result
            self.ply, self.end_marker = ply, marker
        if self.window.session.fault != self.fault:
            self.fault = self.window.session.fault
            if self.fault:
                self.say("Simulazione arrestata. Controlla la diagnostica.", "warnings")

    def physical_warning(self, message: str):
        if message != self.optical_issue:
            self.optical_issue = message
            self.say(message, "warnings")

    def coach_result(self, job, result):
        category = "coach_request" if job.voice else "explanations"
        if job is not self.suppressed_coach and self._allowed(category):
            self.say(coach_speech(job, result), category)

    def discard_coach_audio(self):
        self.queue = deque((item for item in self.queue if item[0] not in COACH_AUDIO), maxlen=self.queue.maxlen)
        if self.kind == "speak" and self.current and self.current[0] in COACH_AUDIO:
            self.cancelled = True
            self.speech_status.setText("Analisi vocale precedente interrotta")
            self.process.kill()
        self.update_controls()

    def coach_error(self, message: str, requested_by_voice: bool):
        if requested_by_voice:
            self.say(message, "manual")

    def dispatch(self, intent: str):
        if not self.enabled.isChecked() or not self.commands.isChecked() or self.kind == "listen":
            return
        if intent == "stop":
            self.stop()
            return
        online_tab = self.window.tabs.currentWidget() is self.window.online
        if fair_play.active or online_tab and intent in ("turn", "repeat", "clock"):
            self._online_command(intent)
            return
        if intent == "turn":
            self.say(turn_text(self.window.session.game), "manual")
            return
        if intent == "repeat":
            move = self._last_confirmed()
            self.say(move or "Non ci sono ancora mosse confermate.", "manual")
            return
        coach = self.window.coach
        if intent in ("coach_on", "coach_off"):
            active = intent == "coach_on"
            coach.active.setChecked(active)
            self.say("Allenatore attivato." if active else "Allenatore disattivato.", "manual")
        elif intent in ("hint", "clue", "explain", "analyse", "score"):
            self._coach_command(coach, intent)

    def _coach_command(self, coach, intent: str):
        if fair_play.active:
            return
        if not coach.active.isChecked():
            self.say("Attiva l’allenatore per chiedere questa analisi.", "manual")
            return
        mode = coach.mode.currentIndex()
        if intent in ("hint", "clue"):
            if mode == REVIEW:
                self.say("In revisione puoi chiedere di analizzare la mossa selezionata.", "manual")
            else:
                coach.request("hint", level_override=1 if intent == "clue" else None, voice=True)
            return
        if mode == REVIEW:
            action = "review"
        elif intent == "explain":
            action = "explain_position" if mode == FREE else "last"
        else:
            action = intent
        coach.request(action, voice=True)

    def _online_command(self, intent):
        online = self.window.online
        game = online.controller.game
        if intent not in ("turn", "repeat", "clock"):
            self.say(FAIR_PLAY_MESSAGE, "manual")
        elif game is None or not game.connected and not game.finished:
            self.say("Partita online in sincronizzazione.", "manual")
        elif intent == "clock":
            clocks = []
            for name, color in (("Bianco", chess.WHITE), ("Nero", chess.BLACK)):
                value = game.clock_ms(color)
                if value is not None:
                    minutes, seconds = divmod((value + 999) // 1000, 60)
                    clocks.append(f"{name}, {minutes} minuti e {seconds} secondi.")
            self.say(" ".join(clocks) or "Orologio del server non disponibile.", "manual")
        elif intent == "repeat" and game.moves:
            board = game.board.copy()
            move = board.pop()
            self.say(spoken_move(board, move), "manual")
        elif intent == "repeat":
            self.say("Nessuna mossa online confermata.", "manual")
        elif online.uses_physical and not game.finished:
            self.say(f"{online.physical.phase}. {online.physical.detail}", "manual")
        else:
            self.say(game.result if game.finished else turn_text(game), "manual")

    def _last_confirmed(self) -> str:
        board = self.window.session.game.board.copy()
        if not board.move_stack:
            return ""
        move = board.pop()
        physical = self.window.physical
        engine = not (physical and physical.mirror) and board.turn != self.window.session.human_color
        return spoken_move(board, move, engine=engine)
