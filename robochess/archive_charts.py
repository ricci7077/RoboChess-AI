"""Grafici leggeri disegnati con QPainter, coerenti con i temi del design system.

I valori sono sempre scritti anche come testo, così restano leggibili nei temi Chiaro e Alto contrasto.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from .design import DEFAULT_THEME, Theme


def result_colors(theme: Theme) -> tuple[QColor, QColor, QColor]:
    """Vittorie, patte, sconfitte: colori del tema, distinti anche per luminosità."""
    return QColor(theme.good), QColor(theme.muted), QColor(theme.danger)


def readable_on(color: QColor) -> QColor:
    """Testo nero o bianco, scelto per il contrasto con il colore di riempimento."""
    luminance = .2126 * color.redF() ** 2.2 + .7152 * color.greenF() ** 2.2 + .0722 * color.blueF() ** 2.2
    return QColor("#000000") if luminance > .2 else QColor("#FFFFFF")


class Chart(QWidget):
    def __init__(self, title: str, *, minimum_height: int = 150):
        super().__init__()
        self.title = title
        self.theme = DEFAULT_THEME
        self.setMinimumHeight(minimum_height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName(title)
        self.empty_text = "Nessun dato disponibile con i filtri attuali."

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(360, self.minimumHeight() + 20)

    def _begin(self) -> tuple[QPainter, QRectF]:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(QColor(self.theme.border), 1))
        painter.setBrush(QColor(self.theme.panel))
        painter.drawRoundedRect(rect, 8, 8)
        painter.setPen(QColor(self.theme.text))
        font = QFont(self.font())
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect.adjusted(10, 6, -10, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                         self.title)
        painter.setFont(self.font())
        return painter, rect.adjusted(10, 30, -10, -8)

    def _empty(self, painter: QPainter, area: QRectF) -> None:
        painter.setPen(QColor(self.theme.muted))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.empty_text)


class ResultBars(Chart):
    """Barre orizzontali impilate Vittorie / Patte / Sconfitte, una per categoria, con i conteggi."""

    def __init__(self, title: str):
        super().__init__(title, minimum_height=120)
        self.rows: list[tuple[str, int, int, int]] = []

    def set_rows(self, rows) -> None:
        self.rows = [(label, int(w), int(d), int(l)) for label, w, d, l in rows]
        self.setMinimumHeight(max(110, 44 + 30 * max(1, len(self.rows))))
        self.updateGeometry()
        self.update()

    def paintEvent(self, _event):
        painter, area = self._begin()
        rows = [row for row in self.rows if sum(row[1:])]
        if not rows:
            self._empty(painter, area)
            painter.end()
            return
        metrics = QFontMetrics(self.font())
        label_width = min(area.width() * .38, max(metrics.horizontalAdvance(row[0]) for row in rows) + 12)
        count_width = metrics.horizontalAdvance("9999 · 100 %") + 8
        bar_width = max(30., area.width() - label_width - count_width)
        height = min(22., (area.height() - 18) / len(rows) - 6)
        colors = result_colors(self.theme)
        for index, (label, *values) in enumerate(rows):
            top = area.top() + index * (height + 8)
            painter.setPen(QColor(self.theme.text))
            painter.drawText(QRectF(area.left(), top, label_width - 6, height),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             metrics.elidedText(label, Qt.TextElideMode.ElideRight, int(label_width - 6)))
            total = sum(values)
            left = area.left() + label_width
            for value, color in zip(values, colors):
                width = bar_width * value / total
                if width > 0:
                    painter.fillRect(QRectF(left, top, width, height), color)
                    if width > metrics.horizontalAdvance(str(value)) + 6:
                        painter.setPen(readable_on(color))
                        painter.drawText(QRectF(left, top, width, height), Qt.AlignmentFlag.AlignCenter, str(value))
                left += width
            painter.setPen(QColor(self.theme.text))
            share = round(100 * values[0] / total)
            painter.drawText(QRectF(area.left() + label_width + bar_width + 6, top, count_width, height),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"{total} · {share} %")
        legend_top = area.top() + len(rows) * (height + 8)
        left = area.left()
        for name, color in zip(("Vittorie", "Patte", "Sconfitte"), colors):
            painter.fillRect(QRectF(left, legend_top + 4, 10, 10), color)
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(QPointF(left + 14, legend_top + 13), name)
            left += metrics.horizontalAdvance(name) + 34
        painter.end()


class PeriodBars(Chart):
    """Partite per periodo (colonne impilate per esito, con le partite senza esito in grigio chiaro)."""

    def __init__(self, title: str):
        super().__init__(title, minimum_height=190)
        self.columns: list[tuple[str, int, int, int, int]] = []

    def set_columns(self, columns) -> None:
        self.columns = [(label, int(w), int(d), int(l), int(total)) for label, w, d, l, total in columns]
        self.update()

    def paintEvent(self, _event):
        painter, area = self._begin()
        columns = self.columns[-24:]
        if not columns or not any(column[4] for column in columns):
            self._empty(painter, area)
            painter.end()
            return
        metrics = QFontMetrics(self.font())
        bottom = area.bottom() - metrics.height() - 2
        top = area.top() + metrics.height()
        peak = max(column[4] for column in columns)
        slot = area.width() / len(columns)
        width = max(3., min(34., slot * .7))
        colors = (*result_colors(self.theme), QColor(self.theme.border))
        step = max(1, int(len(columns) / max(1, area.width() // 60)))
        for index, (label, w, d, l, total) in enumerate(columns):
            x = area.left() + index * slot + (slot - width) / 2
            y = bottom
            for value, color in zip((w, d, l, total - w - d - l), colors):
                height = (bottom - top) * value / peak
                if height > 0:
                    painter.fillRect(QRectF(x, y - height, width, height), color)
                    y -= height
            painter.setPen(QColor(self.theme.text))
            painter.drawText(QRectF(x - 8, y - metrics.height(), width + 16, metrics.height()),
                             Qt.AlignmentFlag.AlignCenter, str(total))
            if index % step == 0:
                painter.setPen(QColor(self.theme.muted))
                painter.drawText(QRectF(x - 20, bottom + 2, width + 40, metrics.height()),
                                 Qt.AlignmentFlag.AlignCenter, label)
        painter.end()


class RatingLine(Chart):
    """Rating forniti dalla piattaforma, punto per punto: nessun valore intermedio viene interpolato."""

    def __init__(self, title: str):
        super().__init__(title, minimum_height=200)
        self.points: list[tuple[str, int]] = []
        self.empty_text = "Nessun rating fornito dalle piattaforme per questa selezione."

    def set_points(self, points) -> None:
        self.points = [(str(label), int(value)) for label, value in points]
        self.update()

    def paintEvent(self, _event):
        painter, area = self._begin()
        if not self.points:
            self._empty(painter, area)
            painter.end()
            return
        metrics = QFontMetrics(self.font())
        values = [value for _, value in self.points]
        low, high = min(values), max(values)
        if high - low < 20:
            low, high = low - 10, high + 10
        axis = metrics.horizontalAdvance("0000") + 8
        plot = area.adjusted(axis, metrics.height() / 2, -6, -metrics.height() - 4)
        painter.setPen(QPen(QColor(self.theme.border), 1, Qt.PenStyle.DashLine))
        for fraction in (0, .5, 1):
            y = plot.bottom() - plot.height() * fraction
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(QRectF(area.left(), y - metrics.height() / 2, axis - 4, metrics.height()),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             str(round(low + (high - low) * fraction)))
            painter.setPen(QPen(QColor(self.theme.border), 1, Qt.PenStyle.DashLine))

        def position(index, value):
            x = plot.left() + (plot.width() * index / max(1, len(self.points) - 1) if len(self.points) > 1
                               else plot.width() / 2)
            return QPointF(x, plot.bottom() - plot.height() * (value - low) / (high - low))

        path = QPainterPath()
        for index, (_, value) in enumerate(self.points):
            point = position(index, value)
            path.moveTo(point) if index == 0 else path.lineTo(point)
        painter.setPen(QPen(QColor(self.theme.accent), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        if len(self.points) <= 60:
            painter.setBrush(QColor(self.theme.accent))
            for index, (_, value) in enumerate(self.points):
                painter.drawEllipse(position(index, value), 2.5, 2.5)
        painter.setPen(QColor(self.theme.muted))
        painter.drawText(QRectF(plot.left(), plot.bottom() + 2, plot.width() / 2, metrics.height()),
                         Qt.AlignmentFlag.AlignLeft, self.points[0][0])
        painter.drawText(QRectF(plot.center().x(), plot.bottom() + 2, plot.width() / 2, metrics.height()),
                         Qt.AlignmentFlag.AlignRight, self.points[-1][0])
        painter.end()
