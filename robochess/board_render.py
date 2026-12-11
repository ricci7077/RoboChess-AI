"""Rendering condiviso della scacchiera: impostazioni grafiche, fotogramma, piano di gioco e vista 2D.

Le due visualizzazioni (2D classica e 3D prospettica) ricevono lo stesso `BoardFrame`, ricavato da un'unica
fonte autorevole (la partita della sessione o la posizione di analisi). Evidenziazioni, indicatori e frecce si
disegnano in coordinate di scacchiera con la trasformazione del piano propria di ciascuna vista: affine in 2D,
proiettiva in 3D. Nessuna regola degli scacchi è duplicata qui.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import math

import chess
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF,
                           QTransform)

from .board_animation import KNIGHT_LIFT, SPEEDS, AnimationSettings
from .piece_models import piece_icon

VIEW_2D, VIEW_3D = "2d", "3d"
VIEW_LABELS = {VIEW_2D: "2D — Classica", VIEW_3D: "3D — Prospettica"}
QUALITIES = {"low": "Bassa", "medium": "Media", "high": "Alta"}


@dataclass(frozen=True)
class BoardTheme:
    light: str
    dark: str
    last_light: str
    last_dark: str
    selected: str
    frame: str = "#5b3b25"          # cornice della scacchiera 3D
    grain: bool = False             # venatura del legno nella vista 3D
    contrast: bool = False          # pezzi e contorni ad alto contrasto


BOARD_THEMES = {
    "Legno": BoardTheme("#ddcbb0", "#977658", "#d0cc83", "#a9a05c", "#e2d262", "#5b3b25", True),
    "Classico": BoardTheme("#eee9e0", "#8d909b", "#d9d4a0", "#aba36f", "#e7d267", "#3f434c"),
    "Blu moderno": BoardTheme("#e1ebf5", "#7997b6", "#bbd8ee", "#6389b5", "#f0d26c", "#2f4865"),
    "Verde": BoardTheme("#edf0d6", "#7d965e", "#d2df9e", "#a7bd62", "#e5d36e", "#3d5232"),
    "Alto contrasto": BoardTheme("#ffffff", "#676767", "#ffee8a", "#b69812", "#ffcb36", "#1b1b1b", False, True),
}

# Colori dei pezzi 2D: riempimenti pieni (riconosciuti anche dalle prove a pixel) e linee di dettaglio.
WHITE_FILL, WHITE_LINE = "#f8f3df", "#2b332d"
BLACK_FILL, BLACK_LINE, BLACK_DETAIL = "#26322c", "#10150f", "#d9d3c4"
LAST_MARK = "#1F365B"
CHECK = "#b55c57"


@dataclass
class GraphicsSettings:
    """Preferenze grafiche, comuni a tutte le scacchiere dell'applicazione."""
    view: str = VIEW_2D
    animation: AnimationSettings = field(default_factory=AnimationSettings)
    highlight_legal: bool = True
    highlight_check: bool = True
    shadows: bool = True
    quality: str = "medium"
    arrows: bool = True

    def to_preferences(self) -> dict:
        speed = next((key for key, ms in SPEEDS.items() if ms == self.animation.duration_ms), "custom")
        return {"view": self.view, "animations": self.animation.enabled, "speed": speed,
                "duration_ms": self.animation.duration_ms, "captures": self.animation.captures,
                "reduced_motion": self.animation.reduced_motion, "highlight_legal": self.highlight_legal,
                "highlight_check": self.highlight_check, "shadows": self.shadows, "quality": self.quality,
                "arrows": self.arrows}

    @classmethod
    def from_preferences(cls, value) -> GraphicsSettings:
        """Lettura tollerante: i valori assenti o non validi restano ai predefiniti."""
        settings = cls()
        if not isinstance(value, dict):
            return settings
        if value.get("view") in (VIEW_2D, VIEW_3D):
            settings.view = value["view"]
        if value.get("quality") in QUALITIES:
            settings.quality = value["quality"]
        duration = value.get("duration_ms")
        if type(duration) is int and 0 <= duration <= 1000:
            settings.animation.duration_ms = duration
        elif value.get("speed") in SPEEDS:
            settings.animation.duration_ms = SPEEDS[value["speed"]]
        for name in ("highlight_legal", "highlight_check", "shadows", "arrows"):
            if isinstance(value.get(name), bool):
                setattr(settings, name, value[name])
        for name, key in (("enabled", "animations"), ("captures", "captures"), ("reduced_motion", "reduced_motion")):
            if isinstance(value.get(key), bool):
                setattr(settings.animation, name, value[key])
        return settings


@dataclass
class BoardFrame:
    """Tutto ciò che una vista deve disegnare, ricavato dallo stato autorevole e dall'animazione corrente."""
    white_bottom: bool
    pieces: dict[int, chess.Piece]
    moving: list = field(default_factory=list)   # (pezzo, x, y, sollevamento, opacità, livello)
    selected: int | None = None
    targets: frozenset[int] = frozenset()
    captures: frozenset[int] = frozenset()
    last: tuple[int, int] | None = None
    check: int | None = None
    mate: bool = False
    coach_marks: tuple[int, ...] = ()
    arrows: list = field(default_factory=list)   # (mossa, QColor, tratteggiata)
    hover: int | None = None
    cursor: int | None = None
    drag: tuple[chess.Piece, QPointF] | None = None
    drag_source: int | None = None
    theme: BoardTheme = BOARD_THEMES["Legno"]
    coordinates: bool = True
    coordinate_color: str = "#F1F5F9"
    quality: str = "medium"
    shadows: bool = True


def board_to_view(white_bottom: bool) -> QTransform:
    """Da coordinate di scacchiera (colonna, traversa) a coordinate di vista (sinistra→destra, vicino→lontano)."""
    return QTransform() if white_bottom else QTransform(-1, 0, 0, -1, 8, 8)


def view_square(square: int, white_bottom: bool) -> tuple[int, int]:
    col, rank = chess.square_file(square), chess.square_rank(square)
    return (col, rank) if white_bottom else (7 - col, 7 - rank)


def square_from_view(col: float, row: float, white_bottom: bool) -> int | None:
    c, r = math.floor(col), math.floor(row)
    if not (0 <= c < 8 and 0 <= r < 8):
        return None
    return chess.square(c, r) if white_bottom else chess.square(7 - c, 7 - r)


# Disegno sul piano (coordinate di scacchiera, trasformazione già impostata) -----------------------------------------

def _rect(square: int, inset: float = 0.) -> QRectF:
    return QRectF(chess.square_file(square) + inset, chess.square_rank(square) + inset, 1 - 2 * inset, 1 - 2 * inset)


def _color(value: str, alpha: int | None = None) -> QColor:
    color = QColor(value)
    if alpha is not None:
        color.setAlpha(alpha)
    return color


def paint_marks_under(p: QPainter, frame: BoardFrame) -> None:
    """Ultima mossa, scacco, selezione e caselle dell'Allenatore: sotto i pezzi."""
    theme = frame.theme
    p.setPen(Qt.PenStyle.NoPen)
    if frame.last is not None:
        for square in frame.last:
            light = bool((chess.square_file(square) + chess.square_rank(square)) % 2)
            p.fillRect(_rect(square), _color(theme.last_light if light else theme.last_dark))
            # Indicatore di forma (non solo colore): triangolo nell'angolo in alto a sinistra della casella.
            col, row = chess.square_file(square), chess.square_rank(square)
            corner = _corner(col, row, frame.white_bottom)
            p.setBrush(_color(LAST_MARK))
            p.drawPolygon(corner)
    if frame.selected is not None:
        p.fillRect(_rect(frame.selected), _color(theme.selected))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_color("#1F365B", 200), .045))
        p.drawRect(_rect(frame.selected, .045))
        p.setPen(Qt.PenStyle.NoPen)
    if frame.check is not None:
        rect = _rect(frame.check)
        p.fillRect(rect, _color(CHECK))
        glow = QPainterPath()
        glow.addEllipse(rect.center(), .46, .46)
        p.setBrush(_color("#e9433b", 150 if frame.mate else 110))
        p.drawPath(glow)
    if frame.coach_marks:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_color("#175d9b"), .065))
        for square in frame.coach_marks:
            p.drawRect(_rect(square, .06))
        p.setPen(Qt.PenStyle.NoPen)


def _corner(col: int, row: int, white_bottom: bool) -> QPolygonF:
    """Triangolo nell'angolo in alto a sinistra della casella come appare a schermo."""
    size = .16
    if white_bottom:
        x, y, dx, dy = col, row + 1, 1, -1
    else:
        x, y, dx, dy = col + 1, row, -1, 1
    return QPolygonF([QPointF(x, y), QPointF(x + dx * size, y), QPointF(x, y + dy * size)])


def paint_targets(p: QPainter, frame: BoardFrame) -> None:
    """Destinazioni legali: punto per le mosse, angoli pieni per le catture (forma oltre al colore)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(40, 78, 49, 150))
    for square in frame.targets:
        p.drawEllipse(_rect(square).center(), .15, .15)
    p.setBrush(QColor(40, 78, 49, 170))
    for square in frame.captures:
        x, y = chess.square_file(square), chess.square_rank(square)
        s = .26
        for cx, cy, dx, dy in ((x, y, 1, 1), (x + 1, y, -1, 1), (x, y + 1, 1, -1), (x + 1, y + 1, -1, -1)):
            p.drawPolygon(QPolygonF([QPointF(cx, cy), QPointF(cx + dx * s, cy), QPointF(cx, cy + dy * s)]))


def paint_marks_over(p: QPainter, frame: BoardFrame) -> None:
    """Casella sotto il puntatore e cursore da tastiera: contorni sottili sopra i pezzi."""
    p.setBrush(Qt.BrushStyle.NoBrush)
    if frame.hover is not None:
        p.setPen(QPen(QColor(255, 255, 255, 190), .05))
        p.drawRect(_rect(frame.hover, .03))
        p.setPen(QPen(QColor(31, 54, 91, 200), .025))
        p.drawRect(_rect(frame.hover, .075))
    if frame.cursor is not None:
        pen = QPen(QColor("#f0b429"), .06, Qt.PenStyle.DashLine)
        pen.setDashPattern([2.2, 1.4])
        p.setPen(pen)
        p.drawRect(_rect(frame.cursor, .05))


def paint_arrows(p: QPainter, frame: BoardFrame) -> None:
    for move, color, dashed in frame.arrows:
        start = QPointF(*_centre(move.from_square))
        end = QPointF(*_centre(move.to_square))
        delta = end - start
        length = math.hypot(delta.x(), delta.y())
        if not length:
            continue
        direction = delta / length
        normal = QPointF(-direction.y(), direction.x())
        start += direction * .30
        end -= direction * .18
        neck = end - direction * .25
        arrow = QColor(color)
        arrow.setAlpha(min(arrow.alpha(), 215))
        # Bordo scuro sottile: freccia leggibile anche sopra i pezzi chiari.
        outline = QColor(12, 18, 28, 90)
        for pen_color, width in ((outline, .15), (arrow, .11)):
            style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
            pen = QPen(pen_color, width, style, Qt.PenCapStyle.RoundCap)
            if dashed:
                pen.setDashPattern([1.6, 1.2])
            p.setPen(pen)
            p.drawLine(start, neck)
        p.setPen(QPen(outline, .03))
        p.setBrush(arrow)
        p.drawPolygon(QPolygonF([end, neck + normal * .16, neck - normal * .16]))


def _centre(square: int) -> tuple[float, float]:
    return chess.square_file(square) + .5, chess.square_rank(square) + .5


# Pezzi 2D ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=32)
def _stroked_outline(kind: int, width: float) -> QPainterPath:
    """Contorno del pezzo già convertito in superficie (spazio unitario): riempirlo costa molto meno che ripassare
    il tratto a ogni nuova dimensione, con differenze di pochi livelli sui bordi antialias."""
    stroker = QPainterPathStroker()
    stroker.setWidth(width)
    stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    stroker.setCurveThreshold(.0005)
    return stroker.createStroke(piece_icon(kind).outline)


@lru_cache(maxsize=96)
def piece_image(kind: int, white: bool, pixels: int, contrast: bool = False) -> QImage:
    """Icona vettoriale rasterizzata una sola volta per dimensione (in pixel del dispositivo)."""
    pixels = max(8, pixels)
    image = QImage(pixels, pixels, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    icon = piece_icon(kind)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(pixels, pixels)
    # Ombra di contatto leggera sotto la sagoma.
    p.save()
    p.translate(.012, .018)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 46))
    p.drawPath(icon.outline)
    p.restore()
    fill = QColor(WHITE_FILL if white else BLACK_FILL)   # riempimenti identici in tutti i temi
    line = QColor("#000000" if contrast else WHITE_LINE if white else BLACK_LINE)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawPath(icon.outline)
    p.setBrush(line)
    p.drawPath(_stroked_outline(kind, round(max(.026, 1.15 / pixels), 4)))
    detail = QColor(WHITE_LINE if white else BLACK_DETAIL)
    if contrast:
        detail = QColor("#000000" if white else "#ffffff")
    p.setPen(QPen(detail, max(.02, .9 / pixels), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for path in icon.details:
        p.drawPath(path)
    if icon.eye is not None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(detail)
        p.drawEllipse(icon.eye, .02, .02)
    p.end()
    return image


class Renderer2D:
    """Scacchiera classica vista dall'alto, con le stesse dimensioni e coordinate della versione precedente."""
    name = VIEW_2D

    def __init__(self):
        self.width = self.height = 0
        self.scale = 100
        self.coordinates = True
        self.origin = (0., 0.)
        self.cell = 1.
        self._static: QImage | None = None
        self._static_key = None

    def geometry_cells(self, width: int, height: int, coordinates: bool, scale: int) -> tuple[float, float, float]:
        margin = 44 if coordinates else 10
        size = max(8, min(width, height) - margin) * scale / 800
        return (width - size * 8) / 2, (height - size * 8) / 2, size

    def layout(self, width: int, height: int, coordinates: bool, scale: int) -> None:
        self.width, self.height, self.coordinates, self.scale = width, height, coordinates, scale
        x, y, self.cell = self.geometry_cells(width, height, coordinates, scale)
        self.origin = (x, y)

    def view_transform(self) -> QTransform:
        """Coordinate di vista (colonna da sinistra, traversa dal basso) → pixel del widget."""
        x, y = self.origin
        return QTransform(self.cell, 0, 0, -self.cell, x, y + 8 * self.cell)

    def plane_transform(self, white_bottom: bool) -> QTransform:
        return board_to_view(white_bottom) * self.view_transform()

    def board_point(self, position: QPointF, white_bottom: bool) -> tuple[float, float] | None:
        inverse, ok = self.plane_transform(white_bottom).inverted()
        if not ok:
            return None
        point = inverse.map(position)
        return point.x(), point.y()

    def square_at(self, position: QPointF, frame: BoardFrame, prefer=frozenset()) -> int | None:
        point = self.board_point(position, frame.white_bottom)
        if point is None:
            return None
        x, y = point
        if not (0 <= x < 8 and 0 <= y < 8):
            return None
        return chess.square(math.floor(x), math.floor(y))

    def square_center(self, square: int, white_bottom: bool) -> QPointF:
        return self.plane_transform(white_bottom).map(QPointF(*_centre(square)))

    def _static_layer(self, frame: BoardFrame, ratio: float) -> QImage:
        key = (self.width, self.height, ratio, frame.theme, frame.white_bottom, frame.coordinates,
               frame.coordinate_color, self.scale)
        if key == self._static_key and self._static is not None:
            return self._static
        image = QImage(max(1, round(self.width * ratio)), max(1, round(self.height * ratio)),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        x, y = self.origin
        size = self.cell
        theme = frame.theme
        white = frame.white_bottom
        for square in chess.SQUARES:
            col, rank = chess.square_file(square), chess.square_rank(square)
            rect = QRectF(x + (col if white else 7 - col) * size, y + (7 - rank if white else rank) * size, size, size)
            p.fillRect(rect, QColor(theme.light if (col + rank) % 2 else theme.dark))
        if frame.coordinates:
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            p.setPen(QColor(frame.coordinate_color))
            font = QFont("Segoe UI")
            font.setPixelSize(max(11, min(15, round(size * .2))))
            p.setFont(font)
            for i in range(8):
                p.drawText(QRectF(x + i * size, y + 8 * size, size, 20), Qt.AlignmentFlag.AlignCenter,
                           chr(97 + i if white else 104 - i))
                p.drawText(QRectF(x - 22, y + i * size, 19, size), Qt.AlignmentFlag.AlignCenter,
                           str(8 - i if white else i + 1))
        p.end()
        self._static, self._static_key = image, key
        return image

    def paint(self, p: QPainter, frame: BoardFrame) -> None:
        ratio = p.device().devicePixelRatioF() if hasattr(p.device(), "devicePixelRatioF") else 1.
        p.drawImage(QPointF(0, 0), self._static_layer(frame, ratio))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        plane = self.plane_transform(frame.white_bottom)
        p.save()
        p.setTransform(plane, True)
        paint_marks_under(p, frame)
        p.restore()
        pixels = round(self.cell * ratio)
        contrast = frame.theme.contrast
        for square, piece in frame.pieces.items():
            self._piece(p, piece, QPointF(*_centre(square)), plane, pixels, ratio, contrast)
        for piece, x, y, lift, opacity, _layer in frame.moving:
            # Il cavallo «salta»: un leggero ingrandimento a metà percorso, solo grafico.
            grow = 1 + .07 * lift / KNIGHT_LIFT if lift else 1.
            self._piece(p, piece, QPointF(x, y), plane, pixels, ratio, contrast, opacity, grow)
        p.save()
        p.setTransform(plane, True)
        paint_targets(p, frame)
        paint_marks_over(p, frame)
        p.restore()
        if frame.drag is not None:
            piece, pointer = frame.drag
            image = piece_image(piece.piece_type, piece.color, round(pixels * 1.1), contrast)
            size = self.cell * 1.1
            p.drawImage(QRectF(pointer.x() - size / 2, pointer.y() - size * .62, size, size), image)
        if frame.arrows:
            p.save()
            p.setTransform(plane, True)
            paint_arrows(p, frame)
            p.restore()

    def _piece(self, p, piece, centre, plane, pixels, ratio, contrast, opacity=1., grow=1.) -> None:
        image = piece_image(piece.piece_type, piece.color, pixels, contrast)
        point = plane.map(centre)
        if opacity >= 1 and grow == 1:
            # Pezzo fermo: allineato ai pixel del dispositivo e disegnato 1:1, quindi nitido.
            left = round((point.x() - self.cell / 2) * ratio) / ratio
            top = round((point.y() - self.cell / 2) * ratio) / ratio
            p.drawImage(QRectF(left, top, pixels / ratio, pixels / ratio), image)
            return
        size = self.cell * grow
        p.setOpacity(opacity)
        p.drawImage(QRectF(point.x() - size / 2, point.y() - size / 2, size, size), image)
        p.setOpacity(1.)
