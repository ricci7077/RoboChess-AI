"""Vista della scacchiera."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

import chess
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from .session import Session


@dataclass(frozen=True)
class BoardTheme:
    light: str
    dark: str
    last_light: str
    last_dark: str
    selected: str


BOARD_THEMES = {
    "Legno": BoardTheme("#ddcbb0", "#977658", "#d0cc83", "#a9a05c", "#e2d262"),
    "Classico": BoardTheme("#eee9e0", "#8d909b", "#d9d4a0", "#aba36f", "#e7d267"),
    "Blu moderno": BoardTheme("#e1ebf5", "#7997b6", "#bbd8ee", "#6389b5", "#f0d26c"),
    "Verde": BoardTheme("#edf0d6", "#7d965e", "#d2df9e", "#a7bd62", "#e5d36e"),
    "Alto contrasto": BoardTheme("#ffffff", "#676767", "#ffee8a", "#b69812", "#ffcb36"),
}


@lru_cache(maxsize=96)
def piece_glyph(piece_type: int, pixel_size: int) -> QPainterPath:
    font = QFont("Segoe UI Symbol")
    font.setPixelSize(pixel_size)
    glyph = QPainterPath()
    glyph.addText(0, 0, font, chess.Piece(piece_type, chess.BLACK).unicode_symbol())
    glyph.translate(-glyph.boundingRect().center())
    return glyph


class BoardView(QWidget):
    clicked = Signal(int)
    dragged = Signal(int, int)

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.selected: int | None = None
        self.analysis_board: chess.Board | None = None
        self.orientation: chess.Color | None = None
        self.allow_drag = False
        self._pressed_square: int | None = None
        self.coach_marks: tuple[int, ...] = ()
        self.coach_arrow: chess.Move | None = None
        # Frecce aggiuntive dell'analisi completa: (mossa, colore, tratteggiata).
        self.arrows: list[tuple[chess.Move, str, bool]] = []
        self.board_theme = BOARD_THEMES["Legno"]
        self.coordinates = True
        self.highlight_last = True
        self.board_scale = 100
        self.coordinate_color = "#F1F5F9"
        self.setMinimumSize(208, 208)
        self.setAccessibleName("Scacchiera interattiva")

    def geometry_cells(self) -> tuple[float, float, float]:
        margin = 44 if self.coordinates else 10
        size = max(8, min(self.width(), self.height()) - margin) * self.board_scale / 800
        return (self.width() - size * 8) / 2, (self.height() - size * 8) / 2, size

    def show_coach_move(self, marks: tuple[int, ...] = (), arrow: chess.Move | None = None):
        if (marks, arrow) != (self.coach_marks, self.coach_arrow):
            self.coach_marks, self.coach_arrow = marks, arrow
            self.update()

    def show_arrows(self, arrows=()):
        arrows = list(arrows)
        if arrows != self.arrows:
            self.arrows = arrows
            self.update()

    @staticmethod
    def _arrow(p, centers, size, move, color, dashed):
        start, end = centers[move.from_square], centers[move.to_square]
        delta = end - start
        length = math.hypot(delta.x(), delta.y())
        if not length:
            return
        direction = delta / length
        normal = QPointF(-direction.y(), direction.x())
        start += direction * (size * .30)
        end -= direction * (size * .18)
        neck = end - direction * (size * .23)
        style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
        p.setPen(QPen(color, size * .10, style, Qt.PenCapStyle.RoundCap))
        p.drawLine(start, neck)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygonF([end, neck + normal * (size * .14), neck - normal * (size * .14)]))

    def white_at_bottom(self):
        if self.orientation is not None:
            return self.orientation
        return self.analysis_board is not None or self.session.human_color is not chess.BLACK

    def _square_at(self, position):
        x, y, size = self.geometry_cells()
        col = math.floor((position.x() - x) / size)
        row = math.floor((position.y() - y) / size)
        if 0 <= col < 8 and 0 <= row < 8:
            return chess.square(col, 7-row) if self.white_at_bottom() else chess.square(7-col,row)
        return None

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        square = self._square_at(event.position())
        if self.allow_drag:
            self._pressed_square = square
        if square is not None:
            self.clicked.emit(square)

    def mouseReleaseEvent(self, event):
        if self.allow_drag and event.button() == Qt.MouseButton.LeftButton:
            source, self._pressed_square = self._pressed_square, None
            target = self._square_at(event.position())
            if source is not None and target is not None and source != target:
                self.dragged.emit(source, target)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x, y, size = self.geometry_cells()
        board = self.session.game.board if self.analysis_board is None else self.analysis_board
        scene = self.session.scene if self.analysis_board is None else board.piece_map()
        last = board.peek() if self.highlight_last and board.move_stack else None
        theme = self.board_theme
        legal = {m.to_square for m in board.legal_moves if m.from_square == self.selected}
        checked_king = board.king(board.turn) if board.is_check() else None
        white = self.white_at_bottom()
        coach_color = QColor("#175d9b")
        centers = {}
        if self.coordinates:
            p.setPen(QColor(self.coordinate_color))
            p.setFont(QFont("Segoe UI", 9))
            for i in range(8):
                p.drawText(QRectF(x+i*size,y+8*size,size,20), Qt.AlignmentFlag.AlignCenter,
                           chr(97+i if white else 104-i))
                p.drawText(QRectF(x-22,y+i*size,19,size), Qt.AlignmentFlag.AlignCenter,
                           str(8-i if white else i+1))
        for square in chess.SQUARES:
            col, rank = chess.square_file(square), chess.square_rank(square)
            rect = QRectF(x+(col if white else 7-col)*size, y+(7-rank if white else rank)*size, size, size)
            centers[square] = rect.center()
            light = bool((col + rank) % 2)
            fill = theme.light if light else theme.dark
            moved = last is not None and square in (last.from_square, last.to_square)
            if moved:
                fill = theme.last_light if light else theme.last_dark
            if square == self.selected:
                fill = theme.selected
            if square == checked_king:
                fill = "#b55c57"
            p.fillRect(rect, QColor(fill))
            if moved:
                marker = max(3, size * .12)
                p.fillRect(QRectF(rect.x(), rect.y(), marker, marker), QColor("#1F365B"))
            if square in self.coach_marks:
                p.setPen(QPen(coach_color, max(2, size * .065)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rect.adjusted(3, 3, -3, -3))
            if piece := scene.get(square):
                # Stessa sagoma Staunton per i due colori; il bordo distingue i pezzi chiari.
                glyph = piece_glyph(piece.piece_type, max(1, int(size * .80)))
                p.save()
                p.translate(rect.center())
                p.setPen(QPen(QColor("#2b332d" if piece.color else "#c9c6bb"), max(1.1, size / 50)))
                p.setBrush(QColor("#f8f3df" if piece.color else "#26322c"))
                p.drawPath(glyph)
                p.restore()
            if square in legal:
                p.setBrush(QColor(40, 78, 49, 140))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(rect.center(), size * .095, size * .095)
        if move := self.coach_arrow:
            coach_color.setAlpha(220)
            self._arrow(p, centers, size, move, coach_color, False)
        for move, color, dashed in self.arrows:
            arrow_color = QColor(color)
            arrow_color.setAlpha(215)
            self._arrow(p, centers, size, move, arrow_color, dashed)
        p.end()
