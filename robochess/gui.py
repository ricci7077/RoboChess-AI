"""Postazione desktop italiana. All'avvio vengono creati solo dispositivi simulati."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import sys

import chess
from PySide6.QtCore import QLibraryInfo, QTimer, QTranslator
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .engine import best_move, locate_engine
from .game import Game
from .motion import MotionProfile
from .session import Session
from .views import BenchView, BoardView
from .vision import AmbiguousMove
from .vision_panel import VisionPanel


STYLE = """
QWidget {background:#111e19;color:#e1e8df;font:10pt 'Segoe UI';}
QLabel#brand {font-size:22pt;font-weight:650;letter-spacing:-1px;}
QLabel#heading {font-size:16pt;font-weight:600;}
QLabel#muted {color:#b3c2b8;}
QLabel#mode {color:#a1dcc1;background:#233c30;padding:5px 12px;border-radius:11px;}
QPushButton {background:#293d32;border:1px solid #41574a;border-radius:5px;padding:6px 12px;}
QPushButton:hover {background:#375443;}
QPushButton:pressed {background:#486653;}
QPushButton:disabled {color:#93a097;background:#243029;}
QPushButton#stop {color:#ffcac0;background:#522f29;border:1px solid #815146;}
QPushButton#primary {background:#b6d3ad;color:#18271c;font-weight:600;}
QPushButton#primary:disabled {background:#25392d;color:#a1b2a4;}
QTabWidget::pane {border:1px solid #34493d;border-radius:5px;}
QTabBar::tab {padding:8px 18px;color:#adc0b2;background:#18261e;}
QTabBar::tab:selected {color:#e7eddf;border-bottom:2px solid #b6d3ad;}
QGroupBox {border:1px solid #394b3f;border-radius:6px;margin-top:12px;padding:12px 8px 8px;}
QGroupBox::title {subcontrol-origin:margin;left:10px;color:#c5d4c7;}
QLineEdit,QDoubleSpinBox,QComboBox,QTableWidget {background:#192820;border:1px solid #394d40;border-radius:4px;padding:3px;}
QHeaderView::section {background:#23372b;color:#bdcdbf;border:0;padding:3px;}
QStatusBar {background:#1b2d22;color:#d9d4b5;}
"""

PROMOTIONS = {"Donna": chess.QUEEN, "Torre": chess.ROOK, "Alfiere": chess.BISHOP, "Cavallo": chess.KNIGHT}


def button(label: str, callback: Callable[[], None], name: str = "") -> QPushButton:
    widget = QPushButton(label)
    widget.setObjectName(name)
    widget.clicked.connect(lambda checked=False: callback())
    return widget


def number(value: float = 0, low: float = -3000, high: float = 3000) -> QDoubleSpinBox:
    field = QDoubleSpinBox()
    field.setRange(low, high)
    field.setDecimals(2)
    field.setValue(value)
    return field


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None) -> None:
        super().__init__()
        self.session = session or Session()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stockfish")
        self.future: Future[chess.Move] | None = None
        self.engine_path = locate_engine()
        self.history_key = None
        self.setWindowTitle("RoboChess AI · Postazione di gioco")
        self.resize(1080, 760)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 12, 20, 8)
        top = QHBoxLayout()
        brand = QLabel("RoboChess AI")
        brand.setObjectName("brand")
        top.addWidget(brand)
        mode = QLabel("Simulazione")
        mode.setObjectName("mode")
        top.addWidget(mode)
        top.addStretch()
        top.addWidget(button("Nuova", lambda: self.action(self.new_game)))
        top.addWidget(button("Apri…", lambda: self.action(self.open_game)))
        top.addWidget(button("Salva…", lambda: self.action(self.save_game)))
        top.addWidget(button("Arresta", self.emergency_stop, "stop"))
        layout.addLayout(top)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        play = QWidget()
        main = QHBoxLayout(play)
        self.board = BoardView(self.session)
        self.board.clicked.connect(lambda square: self.action(lambda: self.select(square)))
        main.addWidget(self.board, 3)
        side = QVBoxLayout()
        main.addLayout(side, 2)
        self.turn = QLabel()
        self.turn.setObjectName("heading")
        side.addWidget(self.turn)
        self.prompt = QLabel()
        self.prompt.setWordWrap(True)
        self.prompt.setObjectName("muted")
        side.addWidget(self.prompt)
        self.bench = BenchView(self.session)
        side.addWidget(self.bench, 2)
        self.coords = QLabel()
        side.addWidget(self.coords)
        self.log = QTableWidget(0, 3)
        self.log.setHorizontalHeaderLabels(["Mossa", "Bianco", "Nero"])
        self.log.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.log.verticalHeader().hide()
        self.log.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.log.setShowGrid(False)
        self.log.setMinimumHeight(85)
        side.addWidget(self.log, 2)
        row = QHBoxLayout()
        self.uci = QLineEdit()
        self.uci.setPlaceholderText("Mossa, es. e2e4")
        self.uci.returnPressed.connect(lambda: self.action(self.submit_text))
        row.addWidget(self.uci)
        row.addWidget(button("Gioca", lambda: self.action(self.submit_text)))
        side.addLayout(row)
        self.reply_button = button("Risposta di Stockfish", lambda: self.action(self.request_reply), "primary")
        side.addWidget(self.reply_button)
        self.tabs.addTab(play, "Partita")
        self.controls = self.settings()
        self.tabs.addTab(self.controls, "Banco robot")
        self.optics = VisionPanel(self.use_observation, self.notify, self.vision_reference)
        self.tabs.addTab(self.optics, "Visione")
        self.statusBar().setSizeGripEnabled(False)
        self.notify("Simulatore pronto.")
        shortcut = QAction("Arresto software", self)
        shortcut.setShortcut(QKeySequence("Escape"))
        shortcut.triggered.connect(self.emergency_stop)
        self.addAction(shortcut)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start(25)
        self.refresh()

    def settings(self) -> QWidget:
        page = QWidget()
        grid = QGridLayout(page)
        engine = QGroupBox("Motore locale")
        form = QFormLayout(engine)
        self.engine_field = QLineEdit(self.engine_path)
        form.addRow("Stockfish", self.engine_field)
        form.addRow(button("Seleziona eseguibile…", self.choose_engine))
        self.search_time = number(.25, .01, 30)
        self.search_time.setSuffix(" s")
        form.addRow("Tempo per risposta", self.search_time)
        self.automatic = QCheckBox("Rispondi dopo la mossa del Bianco")
        self.automatic.setChecked(True)
        form.addRow(self.automatic)
        form.addRow(button("Reclama patta", lambda: self.action(self.claim)))
        grid.addWidget(engine, 0, 0)
        manual = QGroupBox("Posizionamento manuale simulato")
        form = QFormLayout(manual)
        self.xyz = [number(value) for value in self.session.sim.position]
        for name, field in zip("XYZ", self.xyz):
            field.setSuffix(" mm")
            form.addRow(name, field)
        form.addRow(button("Sposta utensile", lambda: self.action(self.jog)))
        form.addRow(button("Ripristina posizione confermata", lambda: self.action(self.recover)))
        grid.addWidget(manual, 0, 1)
        calib = QGroupBox("Geometria e traiettorie")
        form = QFormLayout(calib)
        self.speed = QComboBox()
        self.speed.addItems(["Tempo reale · 1×", "Simulazione · 4×", "Simulazione · 12×"])
        self.speed.setCurrentIndex(2)
        form.addRow("Riproduzione", self.speed)
        form.addRow(button("Calibra tre centri…", lambda: self.action(self.calibrate)))
        form.addRow(button("Esporta profilo robot…", lambda: self.action(self.export_profile)))
        form.addRow(button("Carica profilo robot…", lambda: self.action(self.import_profile)))
        grid.addWidget(calib, 1, 0)
        self.large_bench = BenchView(self.session)
        grid.addWidget(self.large_bench, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(2, 1)
        return page

    def notify(self, message: str):
        self.statusBar().showMessage(message)

    def action(self, callback: Callable[[], None]) -> None:
        try:
            callback()
        except (OSError, ValueError, RuntimeError) as exc:
            self.notify(str(exc))
        self.refresh()

    def unlocked(self):
        if self.future is not None:
            raise ValueError("Attendi la risposta di Stockfish o arresta il ciclo.")
        self.session.idle()

    def choose_engine(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleziona Stockfish")
        if path:
            self.engine_field.setText(path)

    def select(self, square: int):
        self.unlocked()
        board = self.session.game.board
        if self.session.game.finished or not board.turn:
            return
        if board.color_at(square) == chess.WHITE:
            self.board.selected = None if self.board.selected == square else square
            return
        if self.board.selected is None:
            return
        moves = [m for m in board.legal_moves if m.from_square == self.board.selected and m.to_square == square]
        if not moves:
            raise ValueError("Scegli una delle destinazioni indicate.")
        if len(moves) > 1:
            piece = self.promotion_choice()
            if piece is None:
                return
            move = next(m for m in moves if m.promotion == piece)
        else:
            move = moves[0]
        self.session.human_move(move)
        self.after_human(move)

    def promotion_choice(self) -> int | None:
        choice, ok = QInputDialog.getItem(self, "Promozione", "Pezzo da collocare", list(PROMOTIONS), 0, False)
        return PROMOTIONS[choice] if ok else None

    def vision_reference(self) -> chess.Board | None:
        if self.session.fault or self.session.game.finished:
            raise ValueError(self.session.fault or self.session.game.status)
        if self.future or self.session.sim.active or not self.session.game.board.turn:
            return None
        return self.session.game.board.copy(stack=False)

    def submit_text(self):
        self.unlocked()
        raw = self.uci.text().strip()
        try:
            move = self.session.game.board.parse_san(raw)
        except ValueError:
            raise ValueError("Inserisci una mossa legale, ad esempio e2e4.") from None
        self.session.human_move(move)
        self.uci.clear()
        self.after_human(move)

    def use_observation(self, sample: dict[int, bool]) -> None:
        self.unlocked()
        try:
            move = self.session.human_observation(sample)
        except AmbiguousMove:
            piece = self.promotion_choice()
            if piece is None:
                return
            move = self.session.human_observation(sample, piece)
        self.tabs.setCurrentIndex(0)
        self.after_human(move)
        self.refresh()

    def after_human(self, move: chess.Move) -> None:
        self.board.selected = None
        self.notify(f"Mossa riconosciuta · {move.uci()}")
        if self.automatic.isChecked() and not self.session.game.finished:
            self.request_reply()

    def request_reply(self):
        self.unlocked()
        game = self.session.game
        if game.finished or game.board.turn:
            raise ValueError("Stockfish gioca con il Nero.")
        path = self.engine_field.text().strip()
        if not path:
            raise ValueError("Seleziona Stockfish nella scheda Banco robot.")
        self.future = self.executor.submit(best_move, game.board.copy(), path, self.search_time.value())
        self.notify("Stockfish sta calcolando la risposta.")

    def on_tick(self):
        def advance():
            if self.future is not None and self.future.done():
                future, self.future = self.future, None
                move = future.result()
                self.session.start_robot(move)
                self.notify(f"Esecuzione simulata · {move.uci()}")
            if self.session.sim.active:
                self.session.tick(.025 * (1, 4, 12)[self.speed.currentIndex()])
                if not self.session.sim.active:
                    self.notify("Movimento verificato.")
        if self.future is not None or self.session.sim.active:
            self.action(advance)

    def emergency_stop(self):
        self.optics.stop()
        if self.future:
            self.future.cancel()
            self.future = None
        self.session.stop()
        self.board.selected = None
        self.notify("Arresto software. Ripristino disponibile nel Banco robot.")
        self.refresh()

    def recover(self):
        if not self.session.fault:
            raise ValueError("Il simulatore è già operativo.")
        self.session.recover()
        self.notify("Scena simulata ripristinata dall’ultima mossa confermata.")

    def claim(self):
        self.unlocked()
        game = self.session.game
        board = game.board
        intended = None
        if not (board.is_repetition(3) or board.is_fifty_moves()) and board.can_claim_draw():
            raw, ok = QInputDialog.getText(self, "Reclamo di patta", "Mossa che intendi giocare")
            if not ok:
                return
            try:
                intended = board.parse_san(raw.strip())
            except ValueError:
                raise ValueError("Inserisci una mossa legale per reclamare la patta.") from None
        game.claim_draw(intended)
        self.notify(self.session.game.status)

    def jog(self):
        self.unlocked()
        self.session.manual(*(field.value() for field in self.xyz))
        self.notify("Posizionamento manuale in corso.")

    def replace(self, new_session: Session) -> None:
        self.optics.stop()
        self.optics.observed = None
        self.session = new_session
        self.board.selected = None
        for widget in (self.board, self.bench, self.large_bench):
            widget.session = new_session
        for field, value in zip(self.xyz, new_session.sim.position):
            field.setValue(value)
        self.history_key = None

    def can_replace(self) -> bool:
        self.unlocked()
        if not self.session.game.board.move_stack:
            return True
        return QMessageBox.question(self, "Sostituire la partita?", "Sostituire la partita aperta? "
                                    "Le mosse non salvate andranno perse.") == QMessageBox.StandardButton.Yes

    def new_game(self):
        if self.can_replace():
            self.replace(Session(profile=self.session.sim.profile))
            self.notify("Nuova partita. Muove il Bianco.")

    def open_game(self):
        self.unlocked()
        path, _ = QFileDialog.getOpenFileName(self, "Apri partita", "", "Partita (*.json)")
        if path:
            loaded = Session(Game.load(Path(path)), self.session.sim.profile)
            if self.can_replace():
                self.replace(loaded)
                self.notify("Partita ripristinata.")

    def save_game(self):
        self.unlocked()
        path, _ = QFileDialog.getSaveFileName(self, "Salva partita", "partita.json", "Partita (*.json)")
        if path:
            self.session.save(Path(path))
            self.notify("Partita salvata.")

    def export_profile(self):
        path, _ = QFileDialog.getSaveFileName(self, "Esporta profilo", "banco.json", "Profilo (*.json)")
        if path:
            self.session.sim.profile.save(Path(path))

    def import_profile(self):
        self.unlocked()
        path, _ = QFileDialog.getOpenFileName(self, "Carica profilo", "", "Profilo (*.json)")
        if path:
            self.replace(Session(self.session.game, MotionProfile.load(Path(path))))
            self.notify("Profilo verificato e applicato alla scena.")

    def calibrate(self):
        self.unlocked()
        profile = self.session.sim.profile
        dialog = QDialog(self)
        dialog.setWindowTitle("Calibrazione virtuale · centri in mm")
        grid = QGridLayout(dialog)
        fields = []
        for idx, axis in enumerate("XYZ", 1):
            grid.addWidget(QLabel(axis), 0, idx)
        for row, square in enumerate((chess.A1, chess.H1, chess.A8), 1):
            grid.addWidget(QLabel(chess.square_name(square)), row, 0)
            triple = []
            for col, value in enumerate(profile.square_xyz(square), 1):
                field = number(value)
                grid.addWidget(field, row, col)
                triple.append(field)
            fields.append(triple)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Apply).setText("Applica")
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(dialog.accept)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annulla")
        buttons.rejected.connect(dialog.reject)
        grid.addWidget(buttons, 4, 0, 1, 4)
        if dialog.exec():
            points = [tuple(field.value() for field in row) for row in fields]
            calibrated = profile.calibrated(*points)
            self.replace(Session(self.session.game, calibrated))
            self.notify("Calibrazione virtuale applicata. Esporta il profilo per conservarla.")

    def refresh(self):
        sim, game = self.session.sim, self.session.game
        self.turn.setText("Arresto attivo" if self.session.fault else game.status)
        if self.session.fault:
            message = self.session.fault
        elif self.future:
            message = "Stockfish sta analizzando la posizione."
        elif sim.active:
            message = sim.phase
        elif game.finished:
            message = "Partita conclusa."
        elif game.board.turn:
            message = "Seleziona un pezzo bianco e la sua destinazione."
        else:
            message = "Il Nero è pronto per l’analisi."
        self.prompt.setText(message)
        self.reply_button.setEnabled(not (self.session.fault or sim.active or self.future or game.finished or game.board.turn))
        self.coords.setText("X %.1f   Y %.1f   Z %.1f mm   ·   %s" %
                            (*sim.position, "Pinza in presa" if sim.held else "Pinza libera"))
        history_key = (id(game), len(game.board.move_stack))
        if history_key != self.history_key:
            self.history_key = history_key
            self.log.setRowCount(0)
            board = game.board.root()
            for move in game.board.move_stack:
                if board.turn or not self.log.rowCount():
                    row = self.log.rowCount()
                    self.log.insertRow(row)
                    self.log.setItem(row, 0, QTableWidgetItem(str(board.fullmove_number)))
                self.log.setItem(self.log.rowCount()-1, 1 if board.turn else 2, QTableWidgetItem(board.san(move)))
                board.push(move)
            self.log.scrollToBottom()
        self.board.update()
        self.bench.update()
        self.large_bench.update()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.timer.stop()
        self.optics.stop()
        self.session.stop()
        self.executor.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RoboChess AI")
    translator = QTranslator(app)
    if translator.load("qtbase_it", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    return app.exec()
