"""Vista della scacchiera."""
from __future__ import annotations

import math
import chess
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from .session import Session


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
        self.setMinimumSize(320, 320)
        self.setAccessibleName("Scacchiera interattiva")

    def geometry_cells(self) -> tuple[float, float, float]:
        size = (min(self.width(), self.height()) - 54) / 8
        return (self.width() - size * 8) / 2, (self.height() - size * 8) / 2, size

    def show_coach_move(self, marks: tuple[int, ...] = (), arrow: chess.Move | None = None):
        if (marks, arrow) != (self.coach_marks, self.coach_arrow):
            self.coach_marks, self.coach_arrow = marks, arrow
            self.update()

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
        square = self._square_at(event.position())
        if self.allow_drag and event.button() == Qt.MouseButton.LeftButton:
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
        last = board.peek() if board.move_stack else None
        legal = {m.to_square for m in board.legal_moves if m.from_square == self.selected}
        white = self.white_at_bottom()
        coach_color = QColor("#175d9b")
        centers = {}
        for i in range(8):
            p.setPen(QColor("#bbcbc2"))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(x+i*size,y+8*size,size,23), Qt.AlignmentFlag.AlignCenter, chr(97+i if white else 104-i))
            p.drawText(QRectF(x-24,y+i*size,20,size), Qt.AlignmentFlag.AlignCenter, str(8-i if white else i+1))
        for square in chess.SQUARES:
            col, rank = chess.square_file(square), chess.square_rank(square)
            rect = QRectF(x+(col if white else 7-col)*size, y+(7-rank if white else rank)*size, size, size)
            centers[square] = rect.center()
            fill = "#ddcbb0" if (col+rank)%2 else "#977658"
            if last and square in (last.from_square, last.to_square):
                fill = "#afaf74" if (col+rank)%2 else "#999454"
            if square == self.selected:
                fill = "#c5bb65"
            if board.is_check() and square == board.king(board.turn):
                fill = "#b55c57"
            p.fillRect(rect, QColor(fill))
            if square in self.coach_marks:
                p.setPen(QPen(coach_color, max(2, size * .065)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rect.adjusted(3, 3, -3, -3))
            if piece := scene.get(square):
                # Stessa sagoma Staunton per i due colori; il bordo distingue i pezzi chiari.
                symbol = chess.Piece(piece.piece_type, chess.BLACK).unicode_symbol()
                font = QFont("Segoe UI Symbol")
                font.setPixelSize(int(size * .80))
                glyph = QPainterPath()
                glyph.addText(0, 0, font, symbol)
                bounds = glyph.boundingRect()
                glyph.translate(rect.center() - bounds.center())
                p.setPen(QPen(QColor("#2b332d"), max(1.1, size / 50)))
                p.setBrush(QColor("#f8f3df" if piece.color else "#26322c"))
                p.drawPath(glyph)
            if square in legal:
                p.setBrush(QColor(40, 78, 49, 140))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(rect.center(), size * .095, size * .095)
        if move := self.coach_arrow:
            start, end = centers[move.from_square], centers[move.to_square]
            delta = end - start
            direction = delta / math.hypot(delta.x(), delta.y())
            normal = QPointF(-direction.y(), direction.x())
            start += direction * (size * .30)
            end -= direction * (size * .18)
            neck = end - direction * (size * .23)
            coach_color.setAlpha(220)
            p.setPen(QPen(coach_color, size * .10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(start, neck)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(coach_color)
            p.drawPolygon(QPolygonF([end, neck + normal * (size * .14), neck - normal * (size * .14)]))
        p.end()
