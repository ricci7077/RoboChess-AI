"""Scacchiera 3D prospettica con inquadratura fissa: solo scacchiera e pezzi, nessuna robotica.

Tecnologia: QPainter (nessuna dipendenza nuova, funziona anche senza GPU e nelle prove offscreen).
- Telecamera fissa davanti alla scacchiera, inclinata di ELEVATION_DEG sul piano, a distanza lunga (focale lunga,
  poca distorsione). Si adatta alle dimensioni del widget mantenendo la stessa prospettiva; nessuna rotazione.
- Il piano di gioco è disegnato con una trasformazione proiettiva esatta (omografia): caselle, coordinate,
  ombre, evidenziazioni e frecce stanno davvero sul piano. La stessa omografia, invertita, dà la casella sotto il
  puntatore (equivale al ray casting sul piano della scacchiera).
- I pezzi sono solidi di rivoluzione (piece_models) illuminati e rasterizzati in sprite, una volta per tipo,
  colore, inclinazione e dimensione; poi disegnati dal fondo verso chi guarda. Gli sprite servono anche a
  riconoscere il pezzo cliccato quando copre parzialmente la casella retrostante.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, ceil, cos, degrees, hypot, log2, radians, sin
import random

import chess
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QImage, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient, QTransform,
)

from .board_render import (
    VIEW_3D, BoardFrame, board_to_view, paint_arrows, paint_marks_over, paint_marks_under, paint_targets,
)
from .piece_models import piece_solid, turned, facing

ELEVATION_DEG = 52.          # inclinazione della telecamera sul piano della scacchiera (verificata, vedi documenti)
DISTANCE = 26.               # distanza dell'occhio dal centro, in caselle: focale lunga
BORDER = .50                 # cornice attorno alle 64 caselle
THICKNESS = .30              # spessore della scacchiera
PIECE_STRETCH = 1.25         # proporzioni verticali dei pezzi 3D rispetto alle icone 2D
TALLEST = 1.06 * PIECE_STRETCH
MARGIN = 8.
SUPERSAMPLE = {"low": 2, "medium": 2, "high": 3}
ELEVATION_STEP = {"low": 4, "medium": 2, "high": 1}
TEXTURE_LIMITS = (40, 150)
SCALE_STEPS = 4              # scaglioni di risoluzione per raddoppio: sprite e texture riusati fra dimensioni vicine


def bucket(pixels: float) -> int:
    """Risoluzione a scaglioni geometrici (sempre ≥ richiesta): ridimensionare la finestra non rigenera tutto."""
    return max(8, int(round(2 ** (ceil(log2(max(pixels, 1.)) * SCALE_STEPS - 1e-9) / SCALE_STEPS))))

# Materiali: avorio e ebano satinati; alto contrasto bianco e nero puri.
MATERIALS = {
    (True, False): ((236, 226, 204), (40, 32, 28), .13),
    (False, False): ((64, 54, 49), (214, 204, 186), .22),
    (True, True): ((252, 252, 252), (0, 0, 0), .10),
    (False, True): ((26, 26, 26), (255, 255, 255), .20),
}
KEY_LIGHT = np.array((-.45, -.55, .70)) / np.linalg.norm((-.45, -.55, .70))
FILL_LIGHT = np.array((.62, -.30, .38)) / np.linalg.norm((.62, -.30, .38))


@dataclass(frozen=True)
class Sprite:
    image: QImage          # pixel del dispositivo
    anchor: QPointF        # centro della base nel riquadro dello sprite (pixel del dispositivo)
    mask: QImage           # canale alfa per il riconoscimento del pezzo cliccato


def _stretch(faces: np.ndarray, normals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    scale = np.array((1., 1., PIECE_STRETCH))
    stretched = normals / scale
    return faces * scale, stretched / np.linalg.norm(stretched, axis=1)[:, None]


@lru_cache(maxsize=160)
def sprite(kind: int, white: bool, elevation: float, pixels_per_unit: int, quality: str, contrast: bool,
           yaw: float) -> Sprite:
    """Sprite del pezzo visto con l'inclinazione data (vista ortografica locale), in pixel del dispositivo."""
    solid = piece_solid(kind, quality)
    if yaw:
        solid = turned(solid, yaw)
    faces, normals = _stretch(solid.faces, solid.normals)
    e = radians(elevation)
    right, up, toward = np.array((1., 0, 0)), np.array((0., sin(e), cos(e))), np.array((0., -cos(e), sin(e)))
    visible = normals @ toward > 1e-6
    faces, normals, material = faces[visible], normals[visible], solid.material[visible]
    xs, ys = faces @ right, faces @ up
    depth = (faces @ toward).mean(axis=1) + .02 * material   # i dettagli (occhio) sopra la superficie
    body, detail, gloss = MATERIALS[white, contrast]
    half = (KEY_LIGHT + toward) / np.linalg.norm(KEY_LIGHT + toward)
    shade = (.36 + .62 * np.clip(normals @ KEY_LIGHT, 0, 1) + .16 * np.clip(normals @ FILL_LIGHT, 0, 1))
    # Base più scura vicino alla scacchiera: occlusione ambientale semplice.
    low = faces[:, :, 2].mean(axis=1)
    shade *= .82 + .18 * np.clip(low / .25, 0, 1)
    colors = np.array(body, float)[None] * shade[:, None] + 255 * gloss * np.clip(normals @ half, 0, 1)[:, None] ** 24
    colors[material == 1] = detail
    colors = np.clip(colors, 0, 255).astype(int)
    ss = SUPERSAMPLE[quality]
    scale = pixels_per_unit * ss
    pad = 2. / pixels_per_unit
    x0, x1 = xs.min() - pad, xs.max() + pad
    y0, y1 = ys.min() - pad, ys.max() + pad
    width = max(2, int((x1 - x0) * scale) + 2)
    height = max(2, int((y1 - y0) * scale) + 2)
    big = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    big.fill(Qt.GlobalColor.transparent)
    p = QPainter(big)
    p.setPen(Qt.PenStyle.NoPen)
    sx = (xs - x0) * scale
    sy = (y1 - ys) * scale
    last = None
    for index in depth.argsort(kind="stable"):
        rgb = tuple(colors[index])
        if rgb != last:
            p.setBrush(QColor(*rgb))
            last = rgb
        p.drawConvexPolygon([QPointF(x, y) for x, y in zip(sx[index], sy[index])])
    p.end()
    small = big.scaled(max(1, width // ss), max(1, height // ss), Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    image = _outlined(small, QColor(0, 0, 0, 120 if white or contrast else 70))
    anchor = QPointF((0 - x0) * pixels_per_unit, (y1 - 0) * pixels_per_unit)
    return Sprite(image, anchor, image.convertToFormat(QImage.Format.Format_Alpha8))


def _outlined(image: QImage, color: QColor) -> QImage:
    """Contorno sottile attorno alla sagoma: pezzi leggibili anche su caselle di colore simile."""
    silhouette = QImage(image.size(), QImage.Format.Format_ARGB32_Premultiplied)
    silhouette.fill(Qt.GlobalColor.transparent)
    p = QPainter(silhouette)
    p.drawImage(0, 0, image)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(silhouette.rect(), color)
    p.end()
    result = QImage(image.size(), QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    p = QPainter(result)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        p.drawImage(dx, dy, silhouette)
    p.drawImage(0, 0, image)
    p.end()
    return result


@lru_cache(maxsize=4)
def shadow_blob() -> QImage:
    image = QImage(64, 64, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    gradient = QRadialGradient(32, 32, 32)
    gradient.setColorAt(0., QColor(0, 0, 0, 120))
    gradient.setColorAt(.55, QColor(0, 0, 0, 70))
    gradient.setColorAt(1., QColor(0, 0, 0, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient)
    p.drawEllipse(QRectF(0, 0, 64, 64))
    p.end()
    return image


class Camera3D:
    """Telecamera fissa: occhio davanti al lato del giocatore in basso, sguardo verso il centro della scacchiera."""

    def __init__(self, elevation_deg: float = ELEVATION_DEG, distance: float = DISTANCE):
        self.elevation_deg = elevation_deg
        self.distance = distance
        e = radians(elevation_deg)
        self.eye = np.array((4., 4. - distance * cos(e), distance * sin(e)))
        self.forward = np.array((0., cos(e), -sin(e)))
        self.up = np.array((0., sin(e), cos(e)))
        self.right = np.array((1., 0., 0.))
        self.focal = 1.
        self.centre = np.zeros(2)
        self.reference_depth = distance

    def _raw(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        v = np.atleast_2d(points) - self.eye
        depth = v @ self.forward
        return np.column_stack((v @ self.right / depth, -(v @ self.up) / depth)), depth

    def fit(self, width: float, height: float, scale_percent: int = 100) -> None:
        """Adatta la scala alla finestra: la prospettiva (angolo e distanza) non cambia."""
        b, t = BORDER, THICKNESS
        corners = [(x, y, z) for x in (-b, 8 + b) for y in (-b, 8 + b) for z in (0., -t)]
        tops = [(x, 8 - .5, TALLEST) for x in (.5, 7.5)] + [(x, .5, TALLEST) for x in (.5, 7.5)]
        raw, _ = self._raw(np.array(corners + tops))
        low, high = raw.min(axis=0), raw.max(axis=0)
        span = np.maximum(high - low, 1e-6)
        self.focal = min((width - 2 * MARGIN) / span[0], (height - 2 * MARGIN) / span[1]) * scale_percent / 100
        self.focal = max(self.focal, 1.)
        self.centre = np.array((width / 2, height / 2)) - self.focal * (low + high) / 2

    def project(self, points) -> tuple[np.ndarray, np.ndarray]:
        raw, depth = self._raw(np.asarray(points, dtype=float))
        return self.centre + self.focal * raw, depth

    def point(self, x: float, y: float, z: float = 0.) -> tuple[QPointF, float]:
        screen, depth = self.project((x, y, z))
        return QPointF(float(screen[0, 0]), float(screen[0, 1])), float(depth[0])

    def view_transform(self) -> QTransform:
        """Omografia del piano z = 0: coordinate di vista → pixel."""
        screen, _ = self.project([(0, 0, 0), (8, 0, 0), (8, 8, 0), (0, 8, 0)])
        source = QPolygonF([QPointF(0, 0), QPointF(8, 0), QPointF(8, 8), QPointF(0, 8)])
        target = QPolygonF([QPointF(*map(float, point)) for point in screen])
        transform = QTransform()
        if not QTransform.quadToQuad(source, target, transform):
            raise RuntimeError("Proiezione della scacchiera non invertibile.")
        return transform

    def piece_elevation(self, x: float, y: float) -> float:
        """Inclinazione con cui si vede il pezzo in (x, y): varia poco, grazie alla focale lunga."""
        return degrees(atan2(self.eye[2], hypot(self.eye[0] - x, self.eye[1] - y)))


class Renderer3D:
    name = VIEW_3D

    def __init__(self):
        self.camera = Camera3D()
        self.width = self.height = 0
        self.scale = 100
        self._view = QTransform()
        self._static: QImage | None = None
        self._static_key = None
        self._textures: dict[tuple, QImage] = {}
        self._hits: list[tuple[int, QRectF, Sprite]] = []   # pezzi disegnati, dal più vicino

    # Geometria --------------------------------------------------------------------------------------------
    def layout(self, width: int, height: int, coordinates: bool, scale: int) -> None:
        if (width, height, scale) != (self.width, self.height, self.scale):
            self.width, self.height, self.scale = width, height, scale
            self.camera.fit(width, height, scale)
            self._view = self.camera.view_transform()

    def view_transform(self) -> QTransform:
        return self._view

    def plane_transform(self, white_bottom: bool) -> QTransform:
        return board_to_view(white_bottom) * self._view

    def board_point(self, position: QPointF, white_bottom: bool) -> tuple[float, float] | None:
        inverse, ok = self.plane_transform(white_bottom).inverted()
        if not ok:
            return None
        point = inverse.map(position)
        return point.x(), point.y()

    def plane_square(self, position: QPointF, white_bottom: bool) -> int | None:
        point = self.board_point(position, white_bottom)
        if point is None or not (0 <= point[0] < 8 and 0 <= point[1] < 8):
            return None
        return chess.square(int(point[0]), int(point[1]))

    def piece_squares(self, position: QPointF) -> list[int]:
        """Pezzi disegnati sotto il puntatore, dal più vicino a chi guarda (canale alfa degli sprite)."""
        found = []
        for square, rect, piece_sprite in self._hits:
            if not rect.contains(position):
                continue
            mask = piece_sprite.mask
            x = int((position.x() - rect.x()) / rect.width() * mask.width())
            y = int((position.y() - rect.y()) / rect.height() * mask.height())
            if 0 <= x < mask.width() and 0 <= y < mask.height() and mask.pixelColor(x, y).alpha() > 60:
                found.append(square)
        return found

    def square_at(self, position: QPointF, frame: BoardFrame, prefer=frozenset()) -> int | None:
        """Casella indicata dal puntatore, anche quando la prospettiva la copre in parte.

        1. Con un pezzo selezionato: una destinazione legale visibile (pezzo da catturare o casella del piano).
        2. Il pezzo che sta proprio nella casella del piano sotto il puntatore.
        3. Il pezzo visibile più vicino (per esempio la testa di un pezzo che sporge sulla casella dietro).
        4. La casella del piano.
        """
        on_plane = self.plane_square(position, frame.white_bottom)
        pieces = self.piece_squares(position)
        if prefer:
            for square in pieces:
                if square in prefer:
                    return square
            if on_plane in prefer:
                return on_plane
        if on_plane is not None and on_plane in pieces:
            return on_plane
        return pieces[0] if pieces else on_plane

    def square_center(self, square: int, white_bottom: bool) -> QPointF:
        col, row = chess.square_file(square) + .5, chess.square_rank(square) + .5
        return self.plane_transform(white_bottom).map(QPointF(col, row))

    def board_polygon(self) -> QPolygonF:
        screen, _ = self.camera.project([(0, 0, 0), (8, 0, 0), (8, 8, 0), (0, 8, 0)])
        return QPolygonF([QPointF(*map(float, point)) for point in screen])

    # Strato statico ---------------------------------------------------------------------------------------
    def _texture(self, frame: BoardFrame, pixels: int) -> QImage:
        """Piano della scacchiera visto dall'alto (lontano in alto), poi proiettato con l'omografia."""
        b = BORDER
        size = round((8 + 2 * b) * pixels)
        image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        theme = frame.theme
        frame_color = QColor(theme.frame)
        image.fill(frame_color)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rng = random.Random(7)
        if theme.grain:
            self._grain(p, QRectF(0, 0, size, size), frame_color, rng, horizontal=True, lines=90)
        inner = QRectF(b * pixels, b * pixels, 8 * pixels, 8 * pixels)
        p.setPen(QPen(frame_color.darker(135), max(1., pixels * .03)))
        p.drawRect(inner.adjusted(-pixels * .04, -pixels * .04, pixels * .04, pixels * .04))
        for col in range(8):
            for row in range(8):
                rect = QRectF((b + col) * pixels, (b + 7 - row) * pixels, pixels, pixels)
                square = chess.square(col, row) if frame.white_bottom else chess.square(7 - col, 7 - row)
                light = bool((chess.square_file(square) + chess.square_rank(square)) % 2)
                color = QColor(theme.light if light else theme.dark)
                p.fillRect(rect, color)
                if theme.grain:
                    p.save()
                    p.setClipRect(rect)
                    self._grain(p, rect, color, rng, horizontal=(col + row) % 2 == 0, lines=7)
                    p.restore()
        # Luce morbida dall'alto a sinistra, ombra leggera verso destra e verso chi guarda.
        light = QLinearGradient(0, 0, size, size)
        light.setColorAt(0., QColor(255, 255, 255, 34))
        light.setColorAt(.55, QColor(255, 255, 255, 0))
        light.setColorAt(1., QColor(0, 0, 0, 40))
        p.fillRect(QRectF(0, 0, size, size), light)
        if frame.coordinates:
            ink = QColor("#f4ead8") if frame_color.lightness() < 120 else QColor("#1b1b1b")
            p.setPen(ink)
            font = QFont("Segoe UI")
            font.setPixelSize(max(9, round(pixels * b * .62)))
            font.setBold(True)
            p.setFont(font)
            for i in range(8):
                letter = chr(97 + i if frame.white_bottom else 104 - i)
                digit = str(i + 1 if frame.white_bottom else 8 - i)
                p.drawText(QRectF((b + i) * pixels, (8 + b) * pixels, pixels, b * pixels),
                           Qt.AlignmentFlag.AlignCenter, letter)
                p.drawText(QRectF(0, (b + 7 - i) * pixels, b * pixels, pixels), Qt.AlignmentFlag.AlignCenter, digit)
        p.end()
        return image

    @staticmethod
    def _grain(p: QPainter, rect: QRectF, color: QColor, rng: random.Random, *, horizontal: bool, lines: int) -> None:
        """Venatura procedurale: curve sottili e semitrasparenti, ripetibili (seme fisso)."""
        dark = color.darker(118)
        for _ in range(lines):
            dark.setAlpha(rng.randint(14, 34))
            p.setPen(QPen(dark, max(.6, rect.width() * rng.uniform(.004, .012))))
            offset = rng.uniform(0, 1)
            wave = rng.uniform(.01, .04)
            phase = rng.uniform(0, 6.28)
            steps = 12
            points = []
            for k in range(steps + 1):
                t = k / steps
                if horizontal:
                    points.append(QPointF(rect.x() + t * rect.width(),
                                          rect.y() + (offset + wave * sin(phase + 6 * t)) * rect.height()))
                else:
                    points.append(QPointF(rect.x() + (offset + wave * sin(phase + 6 * t)) * rect.width(),
                                          rect.y() + t * rect.height()))
            p.drawPolyline(points)

    def _static_layer(self, frame: BoardFrame, ratio: float) -> QImage:
        key = (self.width, self.height, self.scale, ratio, frame.theme, frame.white_bottom, frame.coordinates,
               frame.quality)
        if key == self._static_key and self._static is not None:
            return self._static
        image = QImage(max(1, round(self.width * ratio)), max(1, round(self.height * ratio)),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        b, t = BORDER, THICKNESS
        top, _ = self.camera.project([(-b, -b, 0), (8 + b, -b, 0), (8 + b, 8 + b, 0), (-b, 8 + b, 0)])
        bottom, _ = self.camera.project([(-b, -b, -t), (8 + b, -b, -t)])
        polygon = lambda pts: QPolygonF([QPointF(float(x), float(y)) for x, y in pts])  # noqa: E731
        # Ombra della scacchiera sul tavolo.
        p.setPen(Qt.PenStyle.NoPen)
        for grow, alpha in ((14, 18), (8, 26), (3, 40)):
            shadow = polygon([top[3], top[2], bottom[1], bottom[0]])
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawPolygon(QTransform().translate(0, grow * .6).map(shadow))
        # Bordo anteriore con lo spessore della scacchiera.
        frame_color = QColor(frame.theme.frame)
        front = polygon([top[0], top[1], bottom[1], bottom[0]])
        gradient = QLinearGradient(QPointF(*map(float, top[0])), QPointF(*map(float, bottom[0])))
        gradient.setColorAt(0., frame_color.darker(112))
        gradient.setColorAt(1., frame_color.darker(175))
        p.setBrush(gradient)
        p.drawPolygon(front)
        # Piano della scacchiera con texture proiettata.
        near_width = float(np.hypot(*(top[1] - top[0]))) / (8 + 2 * b)
        pixels = int(min(TEXTURE_LIMITS[1], max(TEXTURE_LIMITS[0], bucket(near_width * ratio *
                                                 {"low": .9, "medium": 1.2, "high": 1.6}[frame.quality]))))
        texture_key = (pixels, frame.theme, frame.white_bottom, frame.coordinates)
        texture = self._textures.get(texture_key)
        if texture is None:
            if len(self._textures) > 6:
                self._textures.clear()
            texture = self._textures[texture_key] = self._texture(frame, pixels)
        size = float(texture.width())
        source = QPolygonF([QPointF(0, size), QPointF(size, size), QPointF(size, 0), QPointF(0, 0)])
        mapping = QTransform()
        QTransform.quadToQuad(source, polygon(top), mapping)
        p.save()
        p.setTransform(mapping, True)
        p.drawImage(QPointF(0, 0), texture)
        p.restore()
        # Spigolo anteriore illuminato.
        p.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
        p.drawLine(QPointF(*map(float, top[0])), QPointF(*map(float, top[1])))
        p.end()
        self._static, self._static_key = image, key
        return image

    # Disegno ------------------------------------------------------------------------------------------------
    def paint(self, p: QPainter, frame: BoardFrame) -> None:
        ratio = p.device().devicePixelRatioF() if hasattr(p.device(), "devicePixelRatioF") else 1.
        p.drawImage(QPointF(0, 0), self._static_layer(frame, ratio))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        plane = self.plane_transform(frame.white_bottom)
        p.save()
        p.setTransform(plane, True)
        p.setOpacity(.82)   # le evidenziazioni lasciano intravedere la venatura
        paint_marks_under(p, frame)
        p.setOpacity(1.)
        p.restore()
        to_view = board_to_view(frame.white_bottom)
        pieces = []   # (profondità, pezzo, x vista, y vista, sollevamento, opacità, casella)
        for square, piece in frame.pieces.items():
            vx, vy = to_view.map(chess.square_file(square) + .5, chess.square_rank(square) + .5)
            pieces.append((self._depth(vx, vy), piece, vx, vy, 0., 1., square))
        for piece, x, y, lift, opacity, layer in frame.moving:
            vx, vy = to_view.map(x, y)
            pieces.append((self._depth(vx, vy) - .001 * layer, piece, vx, vy, lift, opacity, None))
        pieces.sort(key=lambda item: -item[0])
        if frame.shadows and frame.quality != "low":
            p.save()
            p.setTransform(self._view, True)
            blob = shadow_blob()
            for _depth, piece, vx, vy, lift, opacity, _square in pieces:
                p.setOpacity(opacity * max(.25, 1 - lift * 1.6))
                radius = .40 + .05 * (piece.piece_type in (chess.KING, chess.QUEEN))
                p.drawImage(QRectF(vx - radius + .07, vy - radius * .82 + .05, 2 * radius, 2 * radius * .82), blob)
            p.setOpacity(1.)
            p.restore()
        p.save()
        p.setTransform(plane, True)
        paint_targets(p, frame)
        p.restore()
        hits = []
        pixels = self._pixels_per_unit(ratio)
        for _depth, piece, vx, vy, lift, opacity, square in pieces:
            rect, piece_sprite = self._draw_piece(p, piece, vx, vy, lift, opacity, pixels, ratio, frame)
            if square is not None and opacity >= 1:
                hits.append((square, rect, piece_sprite))
        self._hits = hits[::-1]
        if frame.drag is not None:
            piece, pointer = frame.drag
            point = self.board_point(pointer, frame.white_bottom)
            if point is not None:
                vx, vy = to_view.map(*point)
                self._draw_piece(p, piece, vx, vy, .18, 1., pixels, ratio, frame)
        p.save()
        p.setTransform(plane, True)
        paint_marks_over(p, frame)
        if frame.arrows:
            paint_arrows(p, frame)
        p.restore()

    def _depth(self, x: float, y: float) -> float:
        _, depth = self.camera.project((x, y, 0.))
        return float(depth[0])

    def _pixels_per_unit(self, ratio: float) -> int:
        # Pixel del dispositivo per casella alla profondità del centro, a scaglioni: gli sprite si riducono appena.
        return bucket(self.camera.focal / self.camera.reference_depth * ratio)

    def _draw_piece(self, p, piece, vx, vy, lift, opacity, pixels, ratio, frame) -> tuple[QRectF, Sprite]:
        step = {"low": 4, "medium": 2, "high": 1}[frame.quality]
        elevation = round(self.camera.piece_elevation(vx, vy) / step) * step
        yaw = facing(piece.color, frame.white_bottom) if piece.piece_type == chess.KNIGHT else 0.
        piece_sprite = sprite(piece.piece_type, piece.color, elevation, pixels, frame.quality, frame.theme.contrast,
                              round(yaw, 3))
        base, depth = self.camera.point(vx, vy, lift)
        k = self.camera.reference_depth / depth * (self.camera.focal / self.camera.reference_depth * ratio) / pixels
        image = piece_sprite.image
        width, height = image.width() / ratio * k, image.height() / ratio * k
        rect = QRectF(base.x() - piece_sprite.anchor.x() / ratio * k, base.y() - piece_sprite.anchor.y() / ratio * k,
                      width, height)
        if opacity < 1:
            p.setOpacity(opacity)
        p.drawImage(rect, image)
        if opacity < 1:
            p.setOpacity(1.)
        return rect, piece_sprite


def three_d_support() -> tuple[bool, str]:
    """La vista 3D usa solo QPainter: verifica che la proiezione del piano sia disponibile in questo ambiente."""
    try:
        camera = Camera3D()
        camera.fit(400, 400)
        transform = camera.view_transform()
        image = QImage(8, 8, QImage.Format.Format_ARGB32_Premultiplied)
        painter = QPainter(image)
        painter.setTransform(transform)
        painter.end()
        return True, ""
    except Exception as exc:   # pragma: no cover - dipende dal sistema grafico
        return False, f"Scacchiera 3D non disponibile: {exc}"
