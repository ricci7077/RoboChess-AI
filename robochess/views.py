"""Vista della scacchiera."""
from __future__ import annotations

import math
import chess
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .session import Session


class BoardView(QWidget):
    clicked = Signal(int)

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.selected: int | None = None
        self.setMinimumSize(320, 320)
        self.setAccessibleName("Scacchiera interattiva")

    def geometry_cells(self) -> tuple[float, float, float]:
        size = (min(self.width(), self.height()) - 54) / 8
        return (self.width() - size * 8) / 2, (self.height() - size * 8) / 2, size

    def mousePressEvent(self, event):
        x, y, size = self.geometry_cells()
        col = math.floor((event.position().x() - x) / size)
        row = math.floor((event.position().y() - y) / size)
        if 0 <= col < 8 and 0 <= row < 8:
            white = self.session.human_color is not chess.BLACK
            self.clicked.emit(chess.square(col, 7-row) if white else chess.square(7-col,row))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x, y, size = self.geometry_cells()
        board = self.session.game.board
        scene = self.session.scene
        last = board.peek() if board.move_stack else None
        legal = {m.to_square for m in board.legal_moves if m.from_square == self.selected}
        white = self.session.human_color is not chess.BLACK
        for i in range(8):
            p.setPen(QColor("#bbcbc2"))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(x+i*size,y+8*size,size,23), Qt.AlignmentFlag.AlignCenter, chr(97+i if white else 104-i))
            p.drawText(QRectF(x-24,y+i*size,20,size), Qt.AlignmentFlag.AlignCenter, str(8-i if white else i+1))
        for square in chess.SQUARES:
            col, rank = chess.square_file(square), chess.square_rank(square)
            rect = QRectF(x+(col if white else 7-col)*size, y+(7-rank if white else rank)*size, size, size)
            fill = "#ddcbb0" if (col+rank)%2 else "#977658"
            if last and square in (last.from_square, last.to_square):
                fill = "#afaf74" if (col+rank)%2 else "#999454"
            if square == self.selected:
                fill = "#c5bb65"
            if board.is_check() and square == board.king(board.turn):
                fill = "#b55c57"
            p.fillRect(rect, QColor(fill))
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
        p.end()
