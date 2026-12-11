"""Barra e grafico della valutazione, disegnati con QPainter e coerenti con i temi del design system.

Trasformazione grafica (documentata in docs/analisi/ADVANCED_GAME_ANALYSIS.md): la quota del Bianco è il
punteggio atteso E = 1 / (1 + 10^(−cp/400)) dalla sua prospettiva; un matto riempie la barra per il vincitore
ed è scritto come «M3». Un valore non disponibile è tratteggiato e indicato con «—», mai come zero.
"""
from __future__ import annotations

import chess.engine as uci
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .analysis_metrics import BLUNDER, MISTAKE
from .analysis_model import expected_score
from .design import DEFAULT_THEME, Theme

WHITE_FILL, BLACK_FILL = QColor("#F4F1E8"), QColor("#24292F")


def short_score(score: uci.Score | None) -> str:
    """Valore compatto dalla prospettiva del Bianco: «+1,2», «−0,4», «M3», «−M2», «1-0»."""
    if score is None:
        return "—"
    if score.is_mate():
        mate = score.mate()
        if mate == 0:
            return "1-0" if score > uci.Cp(0) else "0-1"
        return f"M{mate}" if mate > 0 else f"−M{-mate}"
    value = score.score() / 100
    return f"{value:+.1f}".replace(".", ",").replace("-", "−")


class EvalBar(QWidget):
    """Barra verticale: vantaggio del Bianco e del Nero, rispettando l'orientamento della scacchiera."""

    def __init__(self):
        super().__init__()
        self.score: uci.Score | None = None
        self.white_bottom = True
        self.theme = DEFAULT_THEME
        self.setFixedWidth(30)
        self.setMinimumHeight(160)
        self.setAccessibleName("Barra di valutazione")

    def set_score(self, score: uci.Score | None, white_bottom: bool = True) -> None:
        self.score, self.white_bottom = score, white_bottom
        if score is None:
            description = "Valutazione non disponibile"
        else:
            description = f"Valutazione dalla prospettiva del Bianco: {short_score(score)}"
        self.setAccessibleDescription(description)
        self.setToolTip(description)
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.update()

    def white_fraction(self) -> float | None:
        return expected_score(self.score)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        fraction = self.white_fraction()
        painter.setPen(QPen(QColor(self.theme.border), 1))
        if fraction is None:
            painter.setBrush(QColor(self.theme.control))
            painter.drawRoundedRect(rect, 4, 4)
            painter.setBrush(QBrush(QColor(self.theme.muted), Qt.BrushStyle.BDiagPattern))
            painter.drawRoundedRect(rect, 4, 4)
            painter.setPen(QColor(self.theme.text))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "—")
            painter.end()
            return
        white_height = rect.height() * fraction
        painter.setBrush(BLACK_FILL)
        painter.drawRoundedRect(rect, 4, 4)
        white = (QRectF(rect.x(), rect.bottom() - white_height, rect.width(), white_height) if self.white_bottom
                 else QRectF(rect.x(), rect.y(), rect.width(), white_height))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(WHITE_FILL)
        painter.drawRect(white)
        painter.setPen(QPen(QColor(self.theme.accent), 1, Qt.PenStyle.DashLine))
        middle = rect.center().y()
        painter.drawLine(QPointF(rect.x(), middle), QPointF(rect.right(), middle))
        font = QFont(self.font())
        font.setPointSizeF(max(6.5, font.pointSizeF() - 2))
        font.setBold(True)
        painter.setFont(font)
        leader_white = fraction >= .5
        text = short_score(self.score).replace("+", "")
        # Il valore è scritto sul lato del giocatore in vantaggio, con contrasto adeguato.
        area = QRectF(rect.x(), rect.bottom() - 22, rect.width(), 20) if leader_white == self.white_bottom else \
            QRectF(rect.x(), rect.y() + 2, rect.width(), 20)
        painter.setPen(QColor("#111111") if leader_white else QColor("#F5F5F5"))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, text)
        painter.end()


class EvalGraph(QWidget):
    """Grafico della partita dalla prospettiva fissa del Bianco; clic o frecce per scegliere la posizione."""
    selected = Signal(int)

    def __init__(self):
        super().__init__()
        self.points: list[tuple[float | None, uci.Score | None]] = []
        self.labels: dict[int, str] = {}
        self.moments: set[int] = set()
        self.current = 0
        self.theme = DEFAULT_THEME
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Grafico della valutazione")
        self.setAccessibleDescription("Valutazione per posizione, prospettiva del Bianco. Frecce sinistra e destra "
                                      "per cambiare posizione.")

    def sizeHint(self) -> QSize:
        return QSize(420, 160)

    def set_data(self, points, labels: dict[int, str], moments) -> None:
        self.points, self.labels, self.moments = list(points), dict(labels), set(moments)
        self.update()

    def set_current(self, index: int) -> None:
        if index != self.current:
            self.current = index
            self.update()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.update()

    def _small_font(self) -> QFont:
        small = QFont(self.font())
        small.setPointSizeF(max(6.5, small.pointSizeF() - 1.5))
        return small

    def _label_width(self) -> float:
        metrics = QFontMetricsF(self._small_font())
        return max(metrics.horizontalAdvance(text) for text in ("Bianco", "Nero", "=")) + 4

    def _area(self) -> QRectF:
        # Margine sinistro calcolato sul testo delle etichette: nessun taglio con DPI o caratteri diversi.
        return QRectF(self.rect()).adjusted(self._label_width() + 10, 24, -10, -18)

    def _x(self, index: int, area: QRectF) -> float:
        count = max(1, len(self.points) - 1)
        return area.left() + area.width() * index / count

    def index_at(self, x: float) -> int:
        if not self.points:
            return 0
        area = self._area()
        count = max(1, len(self.points) - 1)
        return max(0, min(len(self.points) - 1, round((x - area.left()) / max(1., area.width()) * count)))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.points:
            self.setFocus()
            self.selected.emit(self.index_at(event.position().x()))

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton and self.points:
            index = self.index_at(event.position().x())
            if index != self.current:
                self.selected.emit(index)

    def keyPressEvent(self, event):
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Home: -10_000, Qt.Key.Key_End: 10_000}
        if event.key() in step and self.points:
            self.selected.emit(max(0, min(len(self.points) - 1, self.current + step[event.key()])))
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event):
        theme = self.theme
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(QColor(theme.border), 1))
        painter.setBrush(QColor(theme.panel))
        painter.drawRoundedRect(frame, 8, 8)
        painter.setPen(QColor(theme.text))
        bold = QFont(self.font())
        bold.setBold(True)
        painter.setFont(bold)
        painter.drawText(frame.adjusted(10, 4, -10, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                         "Valutazione · prospettiva del Bianco")
        painter.setFont(self.font())
        area = self._area()
        if not self.points:
            painter.setPen(QColor(theme.muted))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Nessuna analisi da mostrare.")
            painter.end()
            return
        painter.setFont(self._small_font())
        painter.setPen(QColor(theme.muted))
        width = self._label_width()
        for value, text in ((1., "Bianco"), (.5, "="), (0., "Nero")):
            y = area.bottom() - area.height() * value
            painter.drawText(QRectF(4, y - 8, width, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             text)
        middle = area.bottom() - area.height() * .5
        painter.setPen(QPen(QColor(theme.border), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(area.left(), middle), QPointF(area.right(), middle))
        # Riempimento: chiaro sopra la linea mediana (Bianco), scuro sotto (Nero); interrotto dove mancano dati.
        segments, current = [], []
        for index, (value, _score) in enumerate(self.points):
            if value is None:
                if current:
                    segments.append(current)
                current = []
                continue
            current.append(QPointF(self._x(index, area), area.bottom() - area.height() * value))
        if current:
            segments.append(current)
        for segment in segments:
            path = QPainterPath(QPointF(segment[0].x(), middle))
            for point in segment:
                path.lineTo(point)
            path.lineTo(QPointF(segment[-1].x(), middle))
            path.closeSubpath()
            fill = QColor(theme.accent)
            fill.setAlpha(70)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fill)
            painter.drawPath(path)
            painter.setPen(QPen(QColor(theme.text), 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF(segment))
        # Posizioni non analizzate: tacche grigie sul bordo inferiore.
        painter.setPen(QPen(QColor(theme.muted), 2))
        for index, (value, _score) in enumerate(self.points):
            if value is None:
                x = self._x(index, area)
                painter.drawLine(QPointF(x, area.bottom() + 2), QPointF(x, area.bottom() + 7))
        # Momenti decisivi: linee verticali tratteggiate.
        painter.setPen(QPen(QColor(theme.warning), 1, Qt.PenStyle.DotLine))
        for index in self.moments:
            if index < len(self.points):
                x = self._x(index, area)
                painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        # Matti: triangoli sul bordo; errori (cerchio arancione) e gravi errori (rombo rosso).
        for index, (value, score) in enumerate(self.points):
            if value is None:
                continue
            point = QPointF(self._x(index, area), area.bottom() - area.height() * value)
            if score is not None and score.is_mate():
                up = score > uci.Cp(0)
                tip = QPointF(point.x(), area.top() - 2 if up else area.bottom() + 2)
                base = 7 if up else -7
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(theme.text))
                painter.drawPolygon(QPolygonF([tip, QPointF(tip.x() - 4, tip.y() + base),
                                               QPointF(tip.x() + 4, tip.y() + base)]))
            label = self.labels.get(index)
            if label == BLUNDER:
                painter.setPen(QPen(QColor("#000000"), 1))
                painter.setBrush(QColor("#E5484D"))
                painter.drawPolygon(QPolygonF([point + QPointF(0, -6), point + QPointF(6, 0), point + QPointF(0, 6),
                                               point + QPointF(-6, 0)]))
            elif label == MISTAKE:
                painter.setPen(QPen(QColor("#000000"), 1))
                painter.setBrush(QColor("#F08C2B"))
                painter.drawEllipse(point, 4.5, 4.5)
        x = self._x(min(self.current, len(self.points) - 1), area)
        painter.setPen(QPen(QColor(theme.accent), 2))
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        painter.end()
