"""Modelli originali dei pezzi in stile Staunton, condivisi dalla scacchiera 2D e da quella 3D.

Ogni pezzo è descritto da un profilo (altezza, raggio) in unità di casella: il lato di una casella vale 1. Lo
stesso profilo dà la sagoma vettoriale 2D (vista frontale, ribaltata sull'asse) e il solido di rivoluzione 3D;
il cavallo usa una sagoma laterale estrusa. Geometrie procedurali scritte per RoboChess AI: nessun modello o
carattere esterno, nessuna licenza di terzi. Questo modulo non dipende dalla robotica.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, pi, sin

import chess
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath, QPolygonF

# Punto del profilo: (altezza, raggio, spigolo). Gli spigoli interrompono la curva morbida.
Profile = tuple[tuple[float, float, bool], ...]
C, S = True, False


def _arc(center_h: float, radius: float, start_deg: float, end_deg: float, steps: int,
         squash: float = 1.) -> list[tuple[float, float, bool]]:
    """Arco di una sfera (eventualmente schiacciata) visto di profilo, dal basso verso l'alto."""
    points = []
    for i in range(steps + 1):
        angle = (start_deg + (end_deg - start_deg) * i / steps) * pi / 180
        points.append((center_h + radius * squash * sin(angle), radius * cos(angle), S))
    return points


def _base(radius: float) -> list[tuple[float, float, bool]]:
    """Piedistallo comune: disco, gradino e raccordo concavo."""
    return [(0., radius, C), (.040, radius, C), (.052, radius * .93, S), (.064, radius * .90, C),
            (.078, radius * .90, C), (.090, radius * .84, S), (.110, radius * .74, S)]


PROFILES: dict[int, Profile] = {
    chess.PAWN: tuple(_base(.30) + [
        (.150, .175, S), (.215, .128, S), (.285, .104, S), (.330, .100, C), (.338, .172, C), (.362, .182, S),
        (.384, .172, C), (.392, .086, C), (.410, .074, S)] + _arc(.505, .112, -58, 90, 10)),
    chess.ROOK: tuple(_base(.33) + [
        (.150, .220, S), (.210, .196, S), (.330, .184, S), (.450, .186, S), (.500, .200, C), (.512, .236, C),
        (.540, .244, S), (.560, .238, C), (.572, .236, C), (.690, .236, C), (.690, .160, C), (.640, .150, C),
        (.640, 0., C)]),
    chess.KNIGHT: tuple(_base(.33) + [(.130, .250, S), (.150, .228, C), (.150, 0., C)]),
    chess.BISHOP: tuple(_base(.32) + [
        (.160, .186, S), (.240, .136, S), (.340, .106, S), (.420, .094, C), (.430, .178, C), (.452, .188, S),
        (.470, .178, C), (.480, .110, C), (.494, .168, C), (.508, .168, C), (.520, .090, C), (.540, .096, S),
        (.600, .136, S), (.660, .142, S), (.720, .124, S), (.780, .084, S), (.820, .040, C), (.836, .040, C),
        ] + _arc(.866, .040, -40, 90, 6)),
    chess.QUEEN: tuple(_base(.34) + [
        (.170, .200, S), (.260, .148, S), (.380, .118, S), (.470, .108, C), (.480, .196, C), (.500, .206, S),
        (.520, .196, C), (.530, .112, C), (.546, .176, C), (.560, .176, C), (.572, .110, C), (.640, .134, S),
        (.720, .176, S), (.780, .214, C), (.800, .214, C), (.808, .150, C), (.850, .118, S), (.880, .070, S),
        (.894, .046, C)] + _arc(.930, .046, -50, 90, 6)),
    chess.KING: tuple(_base(.34) + [
        (.170, .204, S), (.270, .150, S), (.400, .120, S), (.500, .112, C), (.510, .200, C), (.530, .210, S),
        (.550, .200, C), (.560, .116, C), (.576, .180, C), (.590, .180, C), (.602, .112, C), (.680, .140, S),
        (.770, .176, S), (.830, .196, C), (.846, .196, C), (.854, .130, C), (.890, .104, S), (.920, .066, C),
        (.932, .040, C), (.932, 0., C)]),
}
HEIGHTS = {kind: max(h for h, _, _ in profile) for kind, profile in PROFILES.items()}
# Croce del re e merli della torre, in unità di casella.
KING_CROSS = (.932, 1.060, .026, .074)  # base, cima, mezza larghezza, mezzo braccio
KING_ARM = (.990, 1.018)                 # quota del braccio orizzontale
ROOK_MERLONS, ROOK_GAP = 4, .30          # numero di merli e frazione del giro occupata dalle feritoie
QUEEN_POINTS = 8                         # sfere della corona
# Icone 2D: corona della regina (collo, base, fascia, valli, punte, apertura) e croce del re più marcate.
QUEEN_ICON_NECK = .640
QUEEN_ICON_CROWN = (.700, .740, .850, .940, .270)
KING_ICON_CROSS = (.932, 1.075, .038, .098)
# Testa del cavallo vista di lato (muso verso sinistra): (x, quota, spigolo), in unità di casella.
KNIGHT_HEAD: tuple[tuple[float, float, bool], ...] = (
    (.205, .140, C), (.228, .260, S), (.222, .380, S), (.196, .500, S), (.160, .600, S), (.118, .690, S),
    (.090, .760, C), (.064, .812, C), (.040, .770, S), (.010, .742, C), (-.040, .726, S), (-.110, .686, S),
    (-.180, .628, S), (-.240, .560, S), (-.282, .500, C), (-.292, .462, C), (-.270, .430, S), (-.220, .424, S),
    (-.150, .440, C), (-.118, .414, S), (-.140, .360, S), (-.186, .280, S), (-.214, .200, S), (-.220, .140, C))
KNIGHT_EYE = (-.090, .630, .022)
KNIGHT_THICKNESS = .25
HEIGHTS[chess.KNIGHT] = max(z for _, z, _ in KNIGHT_HEAD)


def smooth(points, samples: int = 5, closed: bool = False) -> list[tuple[float, float]]:
    """Curva Catmull-Rom che passa per i punti; gli spigoli restano vivi."""
    pts = [(a, b) for a, b, _ in points]
    corners = [c for _, _, c in points]
    count = len(pts)
    out: list[tuple[float, float]] = []
    last = count if closed else count - 1
    for i in range(last):
        p1, p2 = pts[i], pts[(i + 1) % count]
        if corners[i] and corners[(i + 1) % count]:
            out.append(p1)
            continue
        p0 = pts[i - 1] if (closed or i > 0) and not corners[i] else p1
        p3 = pts[(i + 2) % count] if (closed or i + 2 < count) and not corners[(i + 1) % count] else p2
        for step in range(samples):
            t = step / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                   + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in range(2)))
    if not closed:
        out.append(pts[-1])
    return out


@lru_cache(maxsize=16)
def profile_curve(kind: int, samples: int = 5) -> tuple[tuple[float, float], ...]:
    """Profilo morbido (altezza, raggio) dal basso all'asse superiore."""
    return tuple((h, max(0., r)) for h, r in smooth(PROFILES[kind], samples))


@lru_cache(maxsize=4)
def knight_curve(samples: int = 5) -> tuple[tuple[float, float], ...]:
    return tuple(smooth(KNIGHT_HEAD, samples, closed=True))


# Sagome 2D ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Icon:
    """Sagoma vettoriale di un pezzo in un riquadro unitario (y verso il basso, base a quota 1)."""
    outline: QPainterPath
    details: tuple[QPainterPath, ...]   # linee interne: collari, mitria, criniera
    eye: QPointF | None = None


ICON_TOP = 1.13          # spazio verticale coperto dall'icona, in unità di casella
ICON_FLOOR = .965        # quota della base nel riquadro unitario


ICON_SCALE = (.98, .82)   # le icone 2D sono un po' più larghe dei solidi: leggibili anche piccole


def _to_icon(h: float, x: float) -> QPointF:
    return QPointF(.5 + x * ICON_SCALE[0], ICON_FLOOR - h * ICON_SCALE[1])


@lru_cache(maxsize=8)
def piece_icon(kind: int) -> Icon:
    """Sagoma frontale: il profilo di rivoluzione ribaltato sull'asse; il cavallo di lato."""
    curve = profile_curve(kind)
    path = QPainterPath()
    if kind == chess.KNIGHT:
        base = [p for p in curve if p[0] <= .150]
        right = [_to_icon(h, r) for h, r in base]
        path.moveTo(_to_icon(0., -base[0][1]))
        for point in right:
            path.lineTo(point)
        head = knight_curve()
        path.lineTo(_to_icon(.150, head[0][0]))
        for x, z in head[1:]:
            path.lineTo(_to_icon(z, x))
        path.lineTo(_to_icon(.150, head[-1][0]))
        for h, r in reversed(base):
            path.lineTo(_to_icon(h, -r))
        path.closeSubpath()
        mane = QPainterPath()
        for offset in (0., .045, .09):
            mane.moveTo(_to_icon(.560 - offset * 1.2, .150 - offset * .2))
            mane.lineTo(_to_icon(.470 - offset * 1.2, .186 - offset * .2))
        details = (_collar(.110, .232), mane)
        ex, ez, er = KNIGHT_EYE
        return Icon(path.simplified(), details, _to_icon(ez, ex))
    if kind == chess.QUEEN:
        # In 2D la regina ha una corona ampia a punte: sagoma ben distinta dalla cupola con croce del re.
        curve = [point for point in curve if point[0] <= QUEEN_ICON_NECK]
    right = [_to_icon(h, r) for h, r in curve]
    path.moveTo(_to_icon(0., -curve[0][1]))
    for point in right:
        path.lineTo(point)
    for h, r in reversed(curve):
        path.lineTo(_to_icon(h, -r))
    path.closeSubpath()
    if kind == chess.ROOK:
        path = _rook_notches(path)
    elif kind == chess.KING:
        bottom, top, half, arm = KING_ICON_CROSS
        cross = QPainterPath()
        for x0, z0, x1, z1 in ((-half, bottom - .01, half, top), (-arm, KING_ARM[0] - .012, arm, KING_ARM[1] + .012)):
            a, b = _to_icon(z1, x0), _to_icon(z0, x1)
            cross.addRect(a.x(), a.y(), b.x() - a.x(), b.y() - a.y())
        path = path.united(cross)
    elif kind == chess.QUEEN:
        neck_radius = curve[-1][1]
        base, rim, valley, tip, spread = QUEEN_ICON_CROWN
        spikes = tuple(spread * k / 2 for k in (-2, -1, 0, 1, 2))
        points = [_to_icon(QUEEN_ICON_NECK, -neck_radius), _to_icon(base, -spread * .92)]
        for index, x in enumerate(spikes):
            points.append(_to_icon(tip - .03 * (index in (0, 4)), x))
            if index < len(spikes) - 1:
                points.append(_to_icon(valley, (x + spikes[index + 1]) / 2))
        points += [_to_icon(base, spread * .92), _to_icon(QUEEN_ICON_NECK, neck_radius)]
        crown = QPainterPath()
        crown.addPolygon(QPolygonF(points))
        crown.closeSubpath()
        for index, x in enumerate(spikes):
            crown.addEllipse(_to_icon(tip + .035 - .03 * (index in (0, 4)), x), .040, .040)
        band = QPainterPath()
        a, b = _to_icon(rim, -spread * .9), _to_icon(base, spread * .9)
        band.addRect(a.x(), a.y(), b.x() - a.x(), b.y() - a.y())
        path = path.united(crown).united(band)
    # Una sola linea interna (sopra la base): le sagome restano piene e riconoscibili anche molto piccole;
    # i collari si leggono già dal profilo.
    details = tuple(_collar(h, r) for h, r in _collar_lines(kind)[:1])
    if kind == chess.BISHOP:
        slit = QPainterPath()
        slit.moveTo(_to_icon(.700, -.060))
        slit.lineTo(_to_icon(.760, .040))
        details += (slit,)
    return Icon(path.simplified(), details)


def _collar(h: float, r: float) -> QPainterPath:
    line = QPainterPath()
    line.moveTo(_to_icon(h, -r))
    line.lineTo(_to_icon(h, r))
    return line


def _collar_lines(kind: int) -> tuple[tuple[float, float], ...]:
    """Quote delle linee interne (sotto e sopra i collari), con la larghezza del profilo a quella quota."""
    heights = {chess.PAWN: (.110, .338, .384), chess.ROOK: (.110, .512, .572),
               chess.BISHOP: (.110, .430, .470, .494, .508), chess.QUEEN: (.110, .480, .520, .546, .560, .800),
               chess.KING: (.110, .510, .550, .576, .590, .846)}[kind]
    curve = profile_curve(kind)
    lines = []
    for h in heights:
        radius = max((r for z, r in curve if abs(z - h) < .012), default=0.)
        if radius > .02:
            lines.append((h, radius * .97))
    return tuple(lines)


def _rook_notches(path: QPainterPath) -> QPainterPath:
    notches = QPainterPath()
    for x in (-.12, .12):
        a, b = _to_icon(.690 + .01, x - .045), _to_icon(.620, x + .045)
        notches.addRect(a.x(), a.y(), b.x() - a.x(), b.y() - a.y())
    return path.subtracted(notches)


# Solidi 3D -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Solid:
    """Facce quadrilatere (n, 4, 3), normali (n, 3) e materiale per faccia (0 corpo, 1 dettaglio scuro)."""
    faces: np.ndarray
    normals: np.ndarray
    material: np.ndarray


class _Builder:
    def __init__(self):
        self.faces: list[np.ndarray] = []
        self.materials: list[np.ndarray] = []

    def add(self, quads, material: int = 0) -> None:
        quads = np.asarray(quads, dtype=float).reshape(-1, 4, 3)
        self.faces.append(quads)
        self.materials.append(np.full(len(quads), material, dtype=np.uint8))

    def lathe(self, curve, sides: int, center=(0., 0.)) -> None:
        heights = np.array([h for h, _ in curve])
        radii = np.array([r for _, r in curve])
        angles = np.linspace(0., 2 * pi, sides, endpoint=False)
        ring = np.stack((np.cos(angles), np.sin(angles)), axis=1)
        points = np.zeros((len(curve), sides, 3))
        points[..., 0] = center[0] + radii[:, None] * ring[None, :, 0]
        points[..., 1] = center[1] + radii[:, None] * ring[None, :, 1]
        points[..., 2] = heights[:, None]
        ahead = np.roll(points, -1, axis=1)
        self.add(np.stack((points[:-1], ahead[:-1], ahead[1:], points[1:]), axis=2))
        # Tappi inferiore e superiore (se il profilo non si chiude sull'asse).
        for index, upward in ((0, False), (-1, True)):
            if radii[index] > 1e-6:
                centre = np.array((center[0], center[1], heights[index]))
                first, second = (points[index], ahead[index]) if upward else (ahead[index], points[index])
                tip = np.broadcast_to(centre, first.shape)
                self.add(np.stack((first, second, tip, tip), axis=1))

    def box(self, low, high, material: int = 0) -> None:
        (x0, y0, z0), (x1, y1, z1) = low, high
        v = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                      (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
        for face in ((4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.add([v[list(face)]], material)

    def prism(self, contour, thickness: float) -> None:
        """Sagoma (x, z) estrusa lungo y: bordo e due facce laterali triangolate (sagoma non convessa)."""
        contour = np.asarray(contour, dtype=float)
        if _signed_area(contour) < 0:
            contour = contour[::-1]
        # Spessore variabile: muso e orecchie più sottili del collo, come in un cavallo scolpito.
        x, z = contour[:, 0], contour[:, 1]
        half = thickness / 2 * (.58 + .42 * np.clip((x + .30) / .52, 0., 1.)) \
            * (1. - .22 * np.clip((z - .62) / .20, 0., 1.))
        face = np.column_stack((x, -half, z))
        mirror = np.array((1., -1., 1.))
        nxt = lambda a: np.roll(a, -1, axis=0)  # noqa: E731
        # Il contorno è antiorario nel piano (x, z): le normali del bordo puntano verso l'esterno.
        self.add(np.stack((face, face * mirror, nxt(face) * mirror, nxt(face)), axis=1))
        for a, b, c in _triangulate(contour):
            self.add([[face[a], face[b], face[c], face[c]]])
            self.add([[face[a] * mirror, face[c] * mirror, face[b] * mirror, face[b] * mirror]])

    def build(self) -> Solid:
        faces = np.concatenate(self.faces)
        materials = np.concatenate(self.materials)
        normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        # Le facce triangolari (ultimo vertice ripetuto) usano anche il terzo lato.
        fallback = np.cross(faces[:, 2] - faces[:, 1], faces[:, 3] - faces[:, 1])
        lengths = np.linalg.norm(normals, axis=1)
        normals = np.where(lengths[:, None] > 1e-12, normals, fallback)
        lengths = np.linalg.norm(normals, axis=1)
        valid = lengths > 1e-12
        return Solid(faces[valid], normals[valid] / lengths[valid, None], materials[valid])


QUALITY_SIDES = {"low": 12, "medium": 20, "high": 30}


@lru_cache(maxsize=24)
def piece_solid(kind: int, quality: str = "medium") -> Solid:
    """Solido del pezzo con la base al centro dell'origine; asse z verso l'alto, unità di casella."""
    sides = QUALITY_SIDES[quality]
    samples = {"low": 2, "medium": 3, "high": 5}[quality]
    build = _Builder()
    build.lathe(profile_curve(kind, samples), sides)
    if kind == chess.ROOK:
        merlon_top, merlon_bottom = .760, .690
        width = 2 * pi / ROOK_MERLONS * (1 - ROOK_GAP)
        for i in range(ROOK_MERLONS):
            start = 2 * pi * i / ROOK_MERLONS + pi / ROOK_MERLONS * ROOK_GAP
            arc = [start + width * k / 3 for k in range(4)]
            for a0, a1 in zip(arc, arc[1:]):
                outer = [(.236 * cos(a), .236 * sin(a)) for a in (a0, a1)]
                inner = [(.160 * cos(a), .160 * sin(a)) for a in (a0, a1)]
                (ox0, oy0), (ox1, oy1) = outer
                (ix0, iy0), (ix1, iy1) = inner
                build.add([[(ox0, oy0, merlon_bottom), (ox1, oy1, merlon_bottom), (ox1, oy1, merlon_top),
                            (ox0, oy0, merlon_top)]])
                build.add([[(ix1, iy1, merlon_bottom), (ix0, iy0, merlon_bottom), (ix0, iy0, merlon_top),
                            (ix1, iy1, merlon_top)]])
                build.add([[(ox0, oy0, merlon_top), (ox1, oy1, merlon_top), (ix1, iy1, merlon_top),
                            (ix0, iy0, merlon_top)]])
            for a, sign in ((arc[0], -1), (arc[-1], 1)):
                ox, oy = .236 * cos(a), .236 * sin(a)
                ix, iy = .160 * cos(a), .160 * sin(a)
                quad = [(ix, iy, merlon_bottom), (ox, oy, merlon_bottom), (ox, oy, merlon_top), (ix, iy, merlon_top)]
                build.add([quad if sign > 0 else quad[::-1]])
    elif kind == chess.QUEEN:
        ball = [(.796 + .030 * sin(a), .030 * cos(a)) for a in np.linspace(-pi / 2, pi / 2, 5)]
        for i in range(QUEEN_POINTS):
            angle = 2 * pi * (i + .5) / QUEEN_POINTS
            build.lathe([(h + .022, r) for h, r in ball], 8, center=(.200 * cos(angle), .200 * sin(angle)))
    elif kind == chess.KING:
        bottom, top, half, arm = KING_CROSS
        build.box((-half, -half, bottom - .01), (half, half, top))
        build.box((-arm, -half, KING_ARM[0]), (arm, half, KING_ARM[1]))
    elif kind == chess.KNIGHT:
        head = np.array(knight_curve(max(2, samples)))
        build.prism(head, KNIGHT_THICKNESS)
        ex, ez, er = KNIGHT_EYE
        eye_half = KNIGHT_THICKNESS / 2 * (.58 + .42 * np.clip((ex + .30) / .52, 0., 1.))
        for side in (-1, 1):
            y = side * (eye_half + .006)
            quad = [(ex - er, y, ez - er), (ex + er, y, ez - er), (ex + er, y, ez + er), (ex - er, y, ez + er)]
            build.add([quad if side > 0 else quad[::-1]], material=1)
    return build.build()


def _signed_area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return .5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _triangulate(points: np.ndarray) -> list[tuple[int, int, int]]:
    """Triangolazione per «ear clipping» di un poligono semplice antiorario."""
    remaining = list(range(len(points)))
    triangles = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0

    guard = 0
    while len(remaining) > 3 and guard < 10_000:
        guard += 1
        for k in range(len(remaining)):
            i, j, l = remaining[k - 1], remaining[k], remaining[(k + 1) % len(remaining)]
            a, b, c = points[i], points[j], points[l]
            turn = cross(a, b, c)
            if abs(turn) <= 1e-12:
                remaining.pop(k)  # vertice allineato: nessun triangolo
                break
            if turn < 0:
                continue
            if any(inside(points[m], a, b, c) for m in remaining if m not in (i, j, l)):
                continue
            triangles.append((i, j, l))
            remaining.pop(k)
            break
        else:
            break
    if len(remaining) == 3:
        triangles.append(tuple(remaining))
    return triangles


def turned(solid: Solid, yaw: float) -> Solid:
    """Solido ruotato attorno all'asse verticale (per orientare la testa del cavallo)."""
    c, s = cos(yaw), sin(yaw)
    rotation = np.array(((c, -s, 0.), (s, c, 0.), (0., 0., 1.)))
    return Solid(solid.faces @ rotation.T, solid.normals @ rotation.T, solid.material)


def facing(color: chess.Color, white_at_bottom: bool) -> float:
    """Rotazione del cavallo: muso verso sinistra, leggermente rivolto all'avversario."""
    toward_far = (color == chess.WHITE) == white_at_bottom
    return atan2(-.20 if toward_far else .20, 1.)
