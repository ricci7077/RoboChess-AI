"""Vista della scacchiera: 2D classica o 3D prospettica, stessa partita e stessi controlli.

`BoardView` legge sempre lo stato autorevole (la partita della sessione, la scena del banco simulato oppure la
posizione di analisi) e lo affida alla visualizzazione scelta. Le animazioni rappresentano soltanto mosse già
confermate; selezione, trascinamento e tastiera emettono gli stessi segnali in entrambe le visualizzazioni.
"""
from __future__ import annotations

import logging
from typing import Callable

import chess
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from .board_animation import Animator, plan
from .board_render import (
    BOARD_THEMES, VIEW_2D, VIEW_3D, BoardFrame, BoardTheme, GraphicsSettings, Renderer2D,
)
from .fair_play import fair_play
from .session import Session

__all__ = ["BOARD_THEMES", "BoardTheme", "BoardView", "piece_glyph"]
LOG = logging.getLogger(__name__)
DRAG_THRESHOLD = 5


def piece_glyph(piece_type: int, pixel_size: int) -> QPainterPath:
    """Sagoma del pezzo in pixel (compatibilità con le versioni precedenti): ora vettoriale e originale."""
    from PySide6.QtGui import QTransform

    from .piece_models import piece_icon

    path = piece_icon(piece_type).outline
    return QTransform().translate(-pixel_size / 2, -pixel_size / 2).scale(pixel_size, pixel_size).map(path)


class BoardView(QWidget):
    clicked = Signal(int)
    dragged = Signal(int, int)
    view_fallback = Signal(str)   # la vista 3D non è disponibile: si torna al 2D con un messaggio

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.selected: int | None = None
        self.analysis_board: chess.Board | None = None
        self.orientation: chess.Color | None = None
        self._allow_drag = False
        self._pressed_square: int | None = None
        self._press_position: QPointF | None = None
        self._drag_position: QPointF | None = None
        self._dropped: tuple[int, int] | None = None
        self._deferred_click: int | None = None
        self.hover: int | None = None
        self.cursor_square: int | None = None
        self.coach_marks: tuple[int, ...] = ()
        self.coach_arrow: chess.Move | None = None
        # Frecce aggiuntive dell'analisi completa: (mossa, colore, tratteggiata).
        self.arrows: list[tuple[chess.Move, str, bool]] = []
        self.board_theme = BOARD_THEMES["Legno"]
        self.coordinates = True
        self.highlight_last = True
        self.board_scale = 100
        self.coordinate_color = "#F1F5F9"
        self.graphics = GraphicsSettings()
        self.view_mode = VIEW_2D
        self._renderers = {VIEW_2D: Renderer2D()}
        self.animator = Animator(self, self.update)
        self._shown_pieces: dict[int, chess.Piece] | None = None
        self._shown_board: chess.Board | None = None
        self.frame_painted: Callable[[], None] | None = None   # misure dei benchmark
        self.paint_count = 0
        self.setMinimumSize(208, 208)
        self.setAccessibleName("Scacchiera interattiva")

    # Proprietà compatibili ------------------------------------------------------------------------------------
    @property
    def allow_drag(self) -> bool:
        return self._allow_drag

    @allow_drag.setter
    def allow_drag(self, value: bool) -> None:
        self._allow_drag = bool(value)
        # Scacchiere di gioco: puntatore seguito e navigazione da tastiera (frecce, Invio, Esc).
        self.setMouseTracking(self._allow_drag)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if self._allow_drag else Qt.FocusPolicy.NoFocus)

    @property
    def renderer(self):
        return self._renderers[self.view_mode]

    def available_modes(self) -> tuple[str, ...]:
        return VIEW_2D, VIEW_3D

    def set_view_mode(self, mode: str) -> None:
        """Cambia visualizzazione senza toccare partita, orologi o motore; l'animazione in corso termina."""
        if mode not in (VIEW_2D, VIEW_3D):
            raise ValueError("Visualizzazione della scacchiera sconosciuta.")
        if mode == self.view_mode:
            return
        self.animator.finish()
        self._drag_position = None
        if mode == VIEW_3D and VIEW_3D not in self._renderers:
            from .board3d import Renderer3D, three_d_support

            supported, reason = three_d_support()
            if not supported:
                self._fallback(reason)
                return
            self._renderers[VIEW_3D] = Renderer3D()
        self.view_mode = mode
        self.update()

    def apply_graphics(self, settings: GraphicsSettings) -> None:
        self.graphics = settings
        self.animator.settings = settings.animation
        if not settings.animation.enabled:
            self.animator.finish()
        self.set_view_mode(settings.view)
        self.update()

    def _fallback(self, reason: str) -> None:
        LOG.warning("Vista 3D sostituita dal 2D: %s", reason)
        self.view_mode = VIEW_2D
        self._renderers.pop(VIEW_3D, None)
        self.view_fallback.emit(reason or "Scacchiera 3D non disponibile: torno alla vista 2D.")
        self.update()

    # Geometria --------------------------------------------------------------------------------------------
    def geometry_cells(self) -> tuple[float, float, float]:
        """Geometria della vista 2D (origine e lato delle caselle), usata anche dalle prove grafiche."""
        return self._renderers[VIEW_2D].geometry_cells(self.width(), self.height(), self.coordinates,
                                                       self.board_scale)

    def _layout(self):
        renderer = self.renderer
        renderer.layout(self.width(), self.height(), self.coordinates, self.board_scale)
        return renderer

    def square_center(self, square: int) -> QPointF:
        """Centro della casella a schermo nella visualizzazione attiva (2D o 3D)."""
        return self._layout().square_center(square, self.white_at_bottom())

    def show_coach_move(self, marks: tuple[int, ...] = (), arrow: chess.Move | None = None):
        if (marks, arrow) != (self.coach_marks, self.coach_arrow):
            self.coach_marks, self.coach_arrow = marks, arrow
            self.update()

    def show_arrows(self, arrows=()):
        arrows = list(arrows)
        if arrows != self.arrows:
            self.arrows = arrows
            self.update()

    def white_at_bottom(self):
        if self.orientation is not None:
            return self.orientation
        return self.analysis_board is not None or self.session.human_color is not chess.BLACK

    # Stato mostrato -----------------------------------------------------------------------------------------
    def displayed(self) -> tuple[chess.Board, dict[int, chess.Piece]]:
        """Posizione autorevole: partita (o scena del banco simulato) oppure posizione di analisi."""
        board = self.session.game.board if self.analysis_board is None else self.analysis_board
        pieces = self.session.scene if self.analysis_board is None else board.piece_map()
        return board, pieces

    def sync(self) -> tuple[chess.Board, dict[int, chess.Piece]]:
        """Allinea la rappresentazione allo stato autorevole; una sola mossa di differenza viene animata."""
        board, pieces = self.displayed()
        if pieces != self._shown_pieces:
            transition = None
            if self._shown_pieces is not None and self.isVisible():
                transition = plan(self._shown_pieces, self._shown_board, pieces, board, self._dropped)
            self._dropped = None
            self.animator.start(transition)
            self._shown_pieces = dict(pieces)
            self._shown_board = board.copy(stack=1)
        return board, pieces

    def frame(self) -> BoardFrame:
        board, pieces = self.sync()
        animation = self.animator.frame()
        graphics = self.graphics
        hidden = set(animation.hidden)
        dragging = self._drag_position is not None and self._pressed_square in pieces
        if dragging:
            hidden.add(self._pressed_square)
        legal = [m for m in board.legal_moves if m.from_square == self.selected] if self.selected is not None else []
        captures = frozenset(m.to_square for m in legal if board.is_capture(m))
        targets = frozenset(m.to_square for m in legal) - captures
        checked = board.king(board.turn) if graphics.highlight_check and board.is_check() else None
        last = None
        if self.highlight_last and board.move_stack:
            move = board.peek()
            last = (move.from_square, move.to_square)
        coach_marks, arrows = self.coach_marks, []
        if self.coach_arrow is not None:
            arrows.append((self.coach_arrow, QColor(23, 93, 155, 220), False))
        arrows += [(move, QColor(color), dashed) for move, color, dashed in self.arrows]
        if fair_play.active:
            # Fair Play: nessun indicatore strategico, in nessuna visualizzazione.
            arrows, coach_marks = [], ()
        elif not graphics.arrows:
            arrows = []
        return BoardFrame(
            white_bottom=self.white_at_bottom(),
            pieces={sq: piece for sq, piece in pieces.items() if sq not in hidden},
            moving=animation.moving, selected=self.selected,
            targets=targets if graphics.highlight_legal else frozenset(),
            captures=captures if graphics.highlight_legal else frozenset(),
            last=last, check=checked, mate=checked is not None and board.is_checkmate(),
            coach_marks=coach_marks, arrows=arrows,
            hover=self.hover if self.selected is not None else None,
            cursor=self.cursor_square if self.hasFocus() else None,
            drag=(pieces[self._pressed_square], self._drag_position) if dragging else None,
            drag_source=self._pressed_square if dragging else None,
            theme=self.board_theme, coordinates=self.coordinates, coordinate_color=self.coordinate_color,
            quality=graphics.quality, shadows=graphics.shadows)

    # Eventi -----------------------------------------------------------------------------------------------------
    def _prefer(self) -> frozenset[int]:
        if self.selected is None:
            return frozenset()
        board, _ = self.displayed()
        return frozenset(m.to_square for m in board.legal_moves if m.from_square == self.selected)

    def _square_at(self, position, prefer=frozenset()):
        renderer = self._layout()
        frame = BoardFrame(white_bottom=self.white_at_bottom(), pieces={})
        return renderer.square_at(QPointF(position), frame, prefer)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.cancel_selection()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        square = self._square_at(event.position(), self._prefer())
        self._dropped = None
        self._deferred_click = None
        if self.allow_drag:
            self._pressed_square = square
            self._press_position = event.position()
        if square is not None:
            self.cursor_square = square
            if self.allow_drag and square == self.selected:
                # Pezzo già selezionato: la deselezione avviene al rilascio, così lo si può anche trascinare.
                self._deferred_click = square
                return
            self.clicked.emit(square)

    def mouseMoveEvent(self, event):
        position = event.position()
        if self._pressed_square is not None and event.buttons() & Qt.MouseButton.LeftButton:
            moved = (position - self._press_position).manhattanLength() if self._press_position else 0
            if self._drag_position is not None or (moved > DRAG_THRESHOLD and self.selected == self._pressed_square):
                self._drag_position = position
                self.hover = self._square_at(position, self._prefer())
                self.update()
                return
        if self.selected is not None and self.allow_drag:
            prefer = self._prefer()
            square = self._square_at(position, prefer)
            hover = square if square in prefer else None
            if hover != self.hover:
                self.hover = hover
                self.update()

    def mouseReleaseEvent(self, event):
        if self.allow_drag and event.button() == Qt.MouseButton.LeftButton:
            source, self._pressed_square = self._pressed_square, None
            dragging = self._drag_position is not None
            self._drag_position = None
            self._press_position = None
            target = self._square_at(event.position(), self._prefer())
            deferred, self._deferred_click = self._deferred_click, None
            if source is not None and target is not None and source != target:
                # Il pezzo lasciato sulla destinazione non torna indietro per poi animarsi.
                self._dropped = (source, target) if dragging else None
                self.dragged.emit(source, target)
            elif deferred is not None and not dragging:
                self.clicked.emit(deferred)
            self.update()

    def leaveEvent(self, event):
        if self.hover is not None:
            self.hover = None
            self.update()
        super().leaveEvent(event)

    def wheelEvent(self, event):
        # Inquadratura fissa: la rotellina non ingrandisce né ruota la scacchiera.
        event.ignore()

    def cancel_selection(self) -> None:
        self.selected = None
        self.hover = None
        self._drag_position = None
        self._pressed_square = None
        self.update()

    def keyPressEvent(self, event):
        key = event.key()
        steps = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}
        if key in steps and self.allow_drag:
            white = self.white_at_bottom()
            dx, dy = steps[key]
            if not white:
                dx, dy = -dx, -dy
            if self.cursor_square is None:
                # Primo tasto: il cursore compare sulla casella selezionata o davanti al re, senza spostarsi.
                self.cursor_square = self.selected if self.selected is not None else (chess.E2 if white else chess.E7)
            else:
                file = min(7, max(0, chess.square_file(self.cursor_square) + dx))
                rank = min(7, max(0, chess.square_rank(self.cursor_square) + dy))
                self.cursor_square = chess.square(file, rank)
            self.update()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.allow_drag \
                and self.cursor_square is not None:
            self.clicked.emit(self.cursor_square)
            self.update()
            return
        # Backspace annulla la selezione. Esc resta all'arresto software della finestra principale (sicurezza);
        # nelle scacchiere fuori dalla finestra principale annulla anch'esso la selezione.
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Escape) and self.selected is not None:
            self.cancel_selection()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def hideEvent(self, event):
        # Nessuna animazione resta in sospeso su una pagina nascosta; al ritorno la scacchiera si allinea senza
        # animare mosse avvenute mentre non era visibile.
        self.animator.finish()
        self._shown_pieces = None
        super().hideEvent(event)

    def closeEvent(self, event):
        self.animator.finish()
        super().closeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            frame = self.frame()
            renderer = self._layout()
            try:
                renderer.paint(p, frame)
            except Exception as exc:   # la vista 3D non deve mai bloccare la partita
                if self.view_mode != VIEW_3D:
                    raise
                p.end()
                self._fallback(f"Scacchiera 3D non disponibile ({exc}): torno alla vista 2D.")
                return
            self.paint_count += 1
            if self.frame_painted is not None:
                self.frame_painted()
        finally:
            if p.isActive():
                p.end()
