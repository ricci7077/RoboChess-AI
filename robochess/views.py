"""Viste scalabili della scacchiera e del banco virtuale."""
from __future__ import annotations

import math
import chess
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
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
        scene = self.session.sim.scene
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


class BenchView(QWidget):
    """Vista isometrica del TCP, della scacchiera e della traiettoria percorsa."""

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.setMinimumSize(240, 155)
        self.setAccessibleName("Banco simulato e percorso dell'utensile")

    def paintEvent(self, event):
        sim = self.session.sim
        profile = sim.profile
        corners = [profile.square_xyz(s) for s in (chess.A1, chess.H1, chess.A8, chess.H8)]

        def iso(xyz):
            a, b, c = xyz
            return (a - .66 * b, .34 * a + .34 * b - .94 * c)

        arm = self.session.arm_pose
        projection = [iso(pt) for pt in [*corners, *arm.origins, *sim.trajectory]]
        left, top = map(min, zip(*projection))
        right, bottom = map(max, zip(*projection))
        scale = min((self.width()-40)/max(right-left, 70), (self.height()-38)/max(bottom-top, 70))

        def point(xyz):
            a, b = iso(xyz)
            return QPointF(self.width()/2 + (a-(right+left)/2)*scale,
                           self.height()/2 + (b-(bottom+top)/2)*scale)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#192922"))
        p.setPen(Qt.PenStyle.NoPen)
        a1, h1, a8, _ = corners
        def tile_corner(col, row):
            return point(tuple(a1[i] + (h1[i]-a1[i])*col/7 + (a8[i]-a1[i])*row/7
                               for i in range(3)))
        for rank in range(8):
            for col in range(8):
                p.setBrush(QColor("#46634e" if (col+rank)%2 else "#334b3e"))
                p.drawPolygon(QPolygonF([tile_corner(col+dx, rank+dy)
                                          for dx, dy in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]))
        # L'altezza delle sagome proviene dal profilo dei pezzi.
        scene = sim.scene
        for square in sorted(scene, key=lambda s: point(profile.square_xyz(s)).y()):
            piece = scene[square]
            x, y, z = profile.square_xyz(square)
            height = profile.heights[piece.piece_type - 1]
            bottom_pt = point((x,y,z))
            top_pt = point((x,y,z+height))
            radius = max(1.5, profile.radii[piece.piece_type-1]*scale*.64)
            color = QColor("#dfd1b6" if piece.color else "#829f8a")
            p.setPen(QPen(color.darker(125), 1))
            p.setBrush(color)
            p.drawPolygon(QPolygonF([bottom_pt + QPointF(-radius,0), bottom_pt + QPointF(radius,0),
                                     top_pt + QPointF(radius*.30,1), top_pt + QPointF(-radius*.30,1)]))
            p.drawEllipse(top_pt, radius*.57, radius*.57)
        path = QPainterPath()
        if sim.trajectory:
            path.moveTo(point(sim.trajectory[0]))
            for pos in sim.trajectory[1:]:
                path.lineTo(point(pos))
        p.setPen(QPen(QColor("#e4b571"), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        for idx, (start, end) in enumerate(zip(arm.origins, arm.origins[1:])):
            width = max(3., min(11., (29.-idx*3.)*scale))
            p.setPen(QPen(QColor("#263a34"), width+3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(point(start), point(end))
            p.setPen(QPen(QColor("#b2c8be" if idx % 2 else "#719387"), width,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(point(start), point(end))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#d8e6dd"))
        for origin in arm.origins[1:-1]:
            p.drawEllipse(point(origin), 3, 3)
        p.setPen(QPen(QColor("#ebc687"), 2.4))
        for start, end in arm.jaws:
            p.drawLine(point(start), point(end))
        pos = point(arm.tcp)
        if sim.held:
            p.setBrush(QColor("#f2ddbb" if sim.held.color else "#718e78"))
            p.drawEllipse(pos+QPointF(0,6), 3.5, 5)
        p.end()
