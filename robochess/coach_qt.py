"""Pannello Qt dell'allenatore locale."""
from __future__ import annotations

from concurrent.futures import Future
from dataclasses import dataclass

import chess
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from .coach import Analysis, AnalysisLimits, CoachAnalyzer, MoveReview, RELIABLE_DEPTH, score_gap, score_text
from .coach_explain import PIECES, explain_move, italian_line, italian_san
from .coach_insight import assessment, line_outcome, position_character, review_advice, threats
from .engine import EngineError, SearchCancellation
from .fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play
from .views import BoardView

TITLE = "Smart Chess Assistant — Allenatore intelligente"
NORMAL, TRAINING, FREE, REVIEW = range(4)
MODES = ("Partita normale", "Allenamento", "Analisi libera", "Revisione partita")
VERIFY_PHYSICAL = "Verifica la scacchiera fisica e attendi una posizione stabile e confermata."
CHOOSE_ACTION = "Scegli un’azione per avviare l’analisi locale."


@dataclass(frozen=True)
class CoachJob:
    future: Future
    cancellation: SearchCancellation
    board: chess.Board
    context: tuple
    action: str
    level: int
    variations: bool
    voice: bool = False


def _perspective(turn: chess.Color) -> str:
    return "Prospettiva del Bianco" if turn else "Prospettiva del Nero"


def _evaluation(candidate) -> str:
    text = f"{score_text(candidate.score)} · profondità {candidate.depth}"
    if candidate.depth < RELIABLE_DEPTH:
        text += " (analisi preliminare)"
    if candidate.wdl is not None:
        wins, draws, losses = (f"{value/10:g}%".replace(".", ",") for value in candidate.wdl)
        text += f" · stima WDL {wins} vittoria / {draws} patta / {losses} sconfitta"
    return text


def _variations(board: chess.Board, analysis: Analysis) -> str:
    best = analysis.candidates[0].score
    return "\n\n".join(
        f"{italian_line(board, candidate.pv)}\n{_evaluation(candidate)}"
        + (" · migliore" if index == 0 else f" · divario dalla prima: {score_gap(best, candidate.score)}")
        for index, candidate in enumerate(analysis.candidates)
    )


def _description(facts) -> str:
    return "\n".join(facts.details[:6])


def _summary(board: chess.Board, analysis: Analysis) -> str:
    """Quadro didattico: giudizio a parole, carattere della posizione e minacce."""
    lines = [f"{assessment(analysis.candidates[0].score, analysis.turn)}."]
    lines += filter(None, (position_character(analysis.candidates),))
    lines += threats(board)
    return "\n".join(lines)


class CoachPanel(QWidget):
    result_ready = Signal(object, object)
    analysis_error = Signal(str, bool)
    context_changed = Signal()

    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle(TITLE)
        self.window = window
        self.analyzer = CoachAnalyzer()
        self.job: CoachJob | None = None
        self.context: tuple | None = None
        self.history_key: tuple | None = None
        self.review_key: tuple | None = None
        self.training_cursor: tuple[object, int] | None = None
        self.level_marks: tuple[int, ...] = ()
        self.move_arrow: chess.Move | None = None
        self.review_labels: dict[int, str] = {}
        self.review_archive: chess.Board | None = None
        columns = QHBoxLayout(self)
        layout = QVBoxLayout()
        columns.addLayout(layout, 2)
        heading = QLabel(TITLE)
        heading.setObjectName("heading")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        form = QFormLayout()
        layout.addLayout(form)
        self.active = QCheckBox("Attiva allenatore")
        form.addRow(self.active)
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        form.addRow("Modalità", self.mode)
        self.level = QComboBox()
        self.level.addItems(("1 · Indizio generale", "2 · Pezzo da muovere", "3 · Mossa completa"))
        form.addRow("Livello di aiuto", self.level)
        runtime = QHBoxLayout()
        self.seconds = QDoubleSpinBox()
        self.seconds.setRange(.1, 5)
        self.seconds.setDecimals(1)
        self.seconds.setSingleStep(.1)
        self.seconds.setValue(AnalysisLimits().seconds)
        self.seconds.setSuffix(" s")
        self.depth = QSpinBox()
        self.depth.setRange(4, 24)
        self.depth.setValue(AnalysisLimits().depth)
        self.seconds.setAccessibleName("Tempo massimo per ricerca")
        self.depth.setAccessibleName("Profondità massima di analisi")
        runtime.addWidget(self.seconds)
        runtime.addWidget(self.depth)
        form.addRow("Tempo / profondità", runtime)
        self.variations = QCheckBox("Mostra continuazioni nel suggerimento completo")
        self.overlay = QCheckBox("Evidenzia sulla scacchiera")
        self.auto = QCheckBox("Valuta le mie mosse confermate")
        for check in (self.variations, self.overlay, self.auto):
            layout.addWidget(check)
        self.fen_panel = QWidget()
        fen_layout = QVBoxLayout(self.fen_panel)
        fen_layout.setContentsMargins(0, 0, 0, 0)
        self.fen = QLineEdit(chess.STARTING_FEN)
        self.fen.setAccessibleName("Posizione FEN per l’analisi libera")
        self.fen.setPlaceholderText("Inserisci la posizione FEN")
        fen_layout.addWidget(self.fen)
        copy_board = QPushButton("Copia posizione confermata")
        copy_board.clicked.connect(self.copy_position)
        fen_layout.addWidget(copy_board)
        layout.addWidget(self.fen_panel)
        self.history = QListWidget()
        self.history.setAccessibleName("Mosse confermate da rivedere")
        self.history.setMaximumHeight(120)
        layout.addWidget(self.history)
        self.preview = BoardView(window.session)
        self.preview.setAccessibleName("Scacchiera di analisi")
        self.preview.setMinimumSize(280, 280)
        self.preview.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        columns.addWidget(self.preview, 2)

        actions = QHBoxLayout()
        self.hint = QPushButton("Suggerimento")
        self.analyse = QPushButton("Analizza posizione")
        actions.addWidget(self.hint)
        actions.addWidget(self.analyse)
        layout.addLayout(actions)
        actions = QHBoxLayout()
        self.explain = QPushButton("Spiega ultima mossa")
        self.cancel_button = QPushButton("Annulla analisi")
        actions.addWidget(self.explain)
        actions.addWidget(self.cancel_button)
        layout.addLayout(actions)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setAccessibleName("Risultati dell’allenatore")
        self.output.setMinimumHeight(105)
        layout.addWidget(self.output, 1)

        self.hint.clicked.connect(lambda: self.request("hint"))
        self.analyse.clicked.connect(lambda: self.request("review" if self.mode.currentIndex() == REVIEW else "analyse"))
        self.explain.clicked.connect(lambda: self.request("last"))
        self.cancel_button.clicked.connect(self.cancel)
        self.history.itemDoubleClicked.connect(lambda _item: self.request("review"))
        self.close_archive = QPushButton("Torna alla revisione locale")
        self.close_archive.clicked.connect(self.clear_archive)
        layout.insertWidget(layout.indexOf(self.history) + 1, self.close_archive)
        for signal in (self.active.toggled, self.mode.currentIndexChanged, self.level.currentIndexChanged,
                       self.seconds.valueChanged, self.depth.valueChanged, self.fen.textChanged,
                       self.variations.toggled, self.history.currentRowChanged):
            signal.connect(self.sync)
        self.overlay.toggled.connect(self.update_overlay)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(120)
        self.sync()

    def _live_board(self) -> chess.Board:
        if not self.window.coach_position_confirmed():
            raise ValueError(VERIFY_PHYSICAL)
        return self.window.session.game.board

    def copy_position(self):
        try:
            fair_play.require_local()
            board = self._live_board()
            self.fen.setText(board.fen())
        except (ValueError, FairPlayError) as exc:
            self.status.setText(str(exc))

    def open_review(self, board: chess.Board):
        fair_play.require_local()
        if not board.move_stack:
            raise ValueError("Il PGN non contiene mosse da rivedere.")
        self.review_archive = board.copy()
        self.mode.setCurrentIndex(REVIEW)
        self.active.setChecked(True)
        self.sync()

    def clear_archive(self):
        self.review_archive = None
        self.sync()

    def _review_board(self):
        return self.review_archive if self.review_archive is not None else self.window.session.game.board

    def _context(self) -> tuple:
        mode = self.mode.currentIndex()
        if fair_play.active or not self.active.isChecked():
            return (False, mode, fair_play.active)
        base = (mode, self.window.engine_field.text().strip(), self.depth.value(), self.seconds.value(),
                self.level.currentIndex(), self.variations.isChecked())
        if mode == FREE:
            return (*base, self.fen.text().strip())
        game = self.window.session.game
        board = self._review_board() if mode == REVIEW else game.board
        confirmed = mode == REVIEW or self.window.coach_position_confirmed()
        return (*base, id(self.review_archive if mode == REVIEW and self.review_archive is not None else game),
                len(board.move_stack), board.fen(), confirmed,
                self.history.currentRow() if mode == REVIEW else None)

    def _review_scope(self) -> tuple:
        source = self.review_archive if self.review_archive is not None else self.window.session.game
        return (id(source), self.window.engine_field.text().strip(),
                self.seconds.value(), self.depth.value())

    def _history(self, board: chess.Board):
        scope = self._review_scope()
        key = (scope, len(board.move_stack), board.fen())
        if key == self.history_key:
            return
        self.history_key = key
        if scope != self.review_key:
            self.review_labels.clear()
            self.review_key = scope
        labels = []
        replay = board.root()
        for index, move in enumerate(board.move_stack):
            labels.append(self.review_labels.get(index) or italian_line(replay, (move,)))
            replay.push(move)
        self.history.blockSignals(True)
        self.history.clear()
        self.history.addItems(labels)
        self.history.setCurrentRow(len(labels) - 1)
        self.history.blockSignals(False)

    def _position(self, action: str) -> chess.Board:
        fair_play.require_local()
        mode = self.mode.currentIndex()
        if mode == FREE:
            try:
                board = chess.Board(self.fen.text().strip())
            except ValueError as exc:
                raise ValueError("Inserisci una FEN valida.") from exc
            if not board.is_valid():
                raise ValueError("La FEN non descrive una posizione legale di scacchi standard.")
            return board
        # La cronologia contiene esclusivamente mosse già confermate, anche da un archivio.
        board = self._review_board() if mode == REVIEW else self._live_board()
        if action in ("last", "auto") and not board.move_stack:
            raise ValueError("Non ci sono ancora mosse confermate.")
        if mode == REVIEW and action == "review":
            selected = self.history.currentRow()
            if selected < 0:
                raise ValueError("Seleziona una mossa da rivedere.")
            snapshot = board.copy()
            while len(snapshot.move_stack) > selected + 1:
                snapshot.pop()
            return snapshot
        return board.copy()

    def sync(self, *_):
        mode = self.mode.currentIndex()
        locked = fair_play.active
        self.active.setEnabled(not locked)
        active = self.active.isChecked() and not locked
        game_board = self.window.session.game.board
        if active and mode == REVIEW:
            self._history(self._review_board())
        context = self._context()
        if context == self.context:
            return
        self._drop_job()
        self.context = context
        self.level_marks, self.move_arrow = (), None
        self.output.clear()
        self.preview.analysis_board = None
        if active and mode in (FREE, REVIEW):
            try:
                self.preview.analysis_board = self._position("review")
                if mode == REVIEW:
                    self.preview.analysis_board.pop()
            except ValueError:
                self.preview.analysis_board = None
        elif active and self.window.coach_position_confirmed():
            self.preview.analysis_board = game_board.copy(stack=1)
        self.preview.update()
        self.status.setText(FAIR_PLAY_MESSAGE if locked else self._idle_message())
        self.fen_panel.setVisible(active and mode == FREE)
        self.history.setVisible(active and mode == REVIEW)
        self.close_archive.setVisible(active and mode == REVIEW and self.review_archive is not None)
        self.preview.setVisible(active and self.preview.analysis_board is not None)
        self.auto.setVisible(mode == TRAINING)
        self.auto.setEnabled(active)
        self.seconds.setEnabled(active)
        self.depth.setEnabled(active)
        self.level.setEnabled(active and mode != REVIEW)
        self.variations.setEnabled(active and mode != REVIEW)
        self.overlay.setEnabled(active)
        self.hint.setEnabled(active and mode != REVIEW)
        self.analyse.setEnabled(active and (mode != REVIEW or self.history.currentRow() >= 0))
        self.explain.setEnabled(active and mode in (NORMAL, TRAINING) and bool(game_board.move_stack))
        self.analyse.setText("Analizza mossa selezionata" if mode == REVIEW else "Analizza posizione")
        self.update_overlay()
        self.context_changed.emit()

    def _idle_message(self) -> str:
        if fair_play.active or not self.active.isChecked():
            return "Allenatore disattivato."
        mode = self.mode.currentIndex()
        if mode in (NORMAL, TRAINING) and not self.window.coach_position_confirmed():
            return VERIFY_PHYSICAL
        if mode == REVIEW and self.history.count() == 0:
            return "Apri una partita salvata o gioca una mossa per iniziare la revisione."
        return CHOOSE_ACTION

    def request(self, action: str, *, board: chess.Board | None = None,
                level_override: int | None = None, voice: bool = False):
        self.sync()
        if fair_play.active or not self.active.isChecked():
            return
        level = level_override if level_override is not None else self.level.currentIndex() + 1
        variations = self.variations.isChecked()
        if self.job is not None and (self.job.action, self.job.level, self.job.variations, self.job.voice) == (
                action, level, variations, voice):
            return
        self._drop_job()
        self.level_marks, self.move_arrow = (), None
        self.update_overlay()
        self.output.clear()
        try:
            if board is None:
                board = self._position(action)
        except ValueError as exc:
            self.status.setText(str(exc))
            self.analysis_error.emit(str(exc), voice)
            return
        limits = AnalysisLimits(self.seconds.value(), self.depth.value())
        cancellation = SearchCancellation()
        future = self.window.executor.submit(self.analyzer.run, board, self.window.engine_field.text().strip(),
                                             limits, cancellation, review=action in ("review", "last", "auto"))
        self.job = CoachJob(future, cancellation, board, self.context, action, level, variations, voice)
        self.status.setText("Analisi Stockfish in corso o in attesa del motore locale…")
        self.cancel_button.setEnabled(True)

    def _drop_job(self):
        if self.job is not None:
            self.job.cancellation.cancel()
            self.job.future.cancel()
            self.job = None
        self.cancel_button.setEnabled(False)

    def cancel(self):
        if self.job is not None:
            self._drop_job()
            self.status.setText("Analisi annullata.")

    def poll(self):
        self.sync()
        self._training()
        job = self.job
        if job is None or not job.future.done():
            return
        self.job = None
        self.cancel_button.setEnabled(False)
        try:
            result = job.future.result()
        except (EngineError, ValueError) as exc:
            self.status.setText(str(exc))
            self.analysis_error.emit("Analisi non disponibile. Controlla lo stato di Stockfish nell’allenatore.", job.voice)
            return
        if job.context == self.context:
            self.show_result(job, result)
            self.result_ready.emit(job, result)

    def _training(self):
        if (fair_play.active or not self.active.isChecked() or self.mode.currentIndex() != TRAINING
                or not self.auto.isChecked()):
            self.training_cursor = None
            return
        game = self.window.session.game
        board = game.board
        ply = len(board.move_stack)
        if self.training_cursor is None or self.training_cursor[0] is not game:
            self.training_cursor = (game, ply)
            return
        if (self.job is not None or self.window.future is not None or self.window.preflight is not None
                or self.window.session.active or not self.window.coach_position_confirmed()):
            return
        previous = self.training_cursor[1]
        self.training_cursor = (game, ply)
        if ply <= previous:
            return
        snapshot = board.copy()
        if snapshot.turn == self.window.session.human_color:
            snapshot.pop()
        if len(snapshot.move_stack) > previous:
            self.request("auto", board=snapshot)

    def show_result(self, job: CoachJob, result: Analysis | MoveReview):
        if fair_play.active:
            return
        board = job.board.copy()
        if isinstance(result, MoveReview):
            board.pop()
            self.status.setText(_perspective(board.turn))
            self.output.setPlainText(self._review_text(board, result, job.action == "auto"))
            index = len(board.move_stack)
            scope = self._review_scope()
            if scope != self.review_key:
                self.review_labels.clear()
                self.review_key = scope
            san = italian_line(board, (result.move,))
            label = f"{san} · {score_text(result.after)} · {result.grade.label}"
            self.review_labels[index] = label
            if job.action == "review":
                self.history.item(index).setText(label)
                self.level_marks = (result.move.from_square, result.move.to_square)
            else:
                # Ricostruisce le righe alla prossima apertura della revisione.
                self.history_key = None
        elif not result.candidates:
            self.status.setText(_perspective(result.turn))
            self.output.setPlainText(f"{result.outcome} {score_text(result.terminal)}")
        elif job.action == "hint":
            self.status.setText("Suggerimento Stockfish")
            self._show_hint(board, result, job.level, job.variations)
        else:
            self.status.setText(_perspective(result.turn))
            self.output.setPlainText(f"{_summary(board, result)}\n\n{_variations(board, result)}")
            self.move_arrow = result.candidates[0].pv[0]
            self.level_marks = (self.move_arrow.from_square, self.move_arrow.to_square)
        self.update_overlay()

    @staticmethod
    def _review_text(board: chess.Board, review: MoveReview, brief: bool) -> str:
        before = review.before.candidates[0]
        after = score_text(review.after)
        if review.after_depth is not None:
            after += f" · profondità {review.after_depth}"
        text = (f"{italian_san(board, review.move)} · {review.grade.label}\n{review.grade.reason}\n"
                f"Prima: {score_text(before.score)} · profondità {before.depth}\nDopo: {after}")
        advice = review_advice(board, review)
        if advice:
            text += "\n\n" + "\n".join(advice)
        if brief:
            return text
        description = _description(review.facts)
        if description:
            text += f"\n\n{description}"
        return f"{text}\n\nContinuazioni dalla posizione precedente\n{_variations(board, review.before)}"

    def _show_hint(self, board: chess.Board, analysis: Analysis, level: int, variations: bool):
        best = analysis.candidates[0]
        move = best.pv[0]
        facts = explain_move(board, move)
        warnings = "\n".join(filter(None, (*threats(board), position_character(analysis.candidates))))
        if level == 1:
            text = "\n".join(filter(None, (warnings, facts.theme)))
        elif level == 2:
            source = chess.square_name(move.from_square)
            text = f"Pezzo da muovere: {PIECES[board.piece_type_at(move.from_square)]} in {source}.\n{facts.theme}"
            self.level_marks = (move.from_square,)
        else:
            text = (f"{italian_san(board, move)} · {chess.square_name(move.from_square)} → "
                    f"{chess.square_name(move.to_square)}\n{assessment(best.score, board.turn)}.\n"
                    f"{_perspective(board.turn)} · {_evaluation(best)}")
            outcome = line_outcome(board, best.pv)
            description = "\n".join(filter(None, (_description(facts), outcome)))
            if warnings:
                text += f"\n\n{warnings}"
            if description:
                text += f"\n\nPerché questa mossa\n{description}"
            if variations or not description:
                text += f"\n\n{_variations(board, analysis)}" if variations else f"\n{italian_line(board, best.pv)}"
            self.level_marks = (move.from_square, move.to_square)
            self.move_arrow = move
        self.output.setPlainText(text)

    def update_overlay(self, *_):
        display = self.overlay.isChecked() and self.active.isChecked() and not fair_play.active
        marks, arrow = (self.level_marks, self.move_arrow) if display else ((), None)
        on_main = self.mode.currentIndex() in (NORMAL, TRAINING)
        if on_main:
            self.window.board.show_coach_move(marks, arrow)
        else:
            self.window.board.show_coach_move()
        self.preview.show_coach_move(marks, arrow)

    def web_snapshot(self) -> dict[str, str]:
        self.sync()
        if fair_play.active:
            return {"mode": "", "status": FAIR_PLAY_MESSAGE, "result": ""}
        return {"mode": self.mode.currentText() if self.active.isChecked() else "",
                "status": self.status.text(), "result": self.output.toPlainText()}
