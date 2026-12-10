"""Vista 3D del banco virtuale in coordinate millimetriche."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import cos, exp, pi, radians, sin

import chess
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import QWidget

from .articulated import BASE_HIGH, BASE_LOW
from .geometry import MotionProfile, Point
from .kinematics import ArmPose
from .robotics.hybrid import LATERAL
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .session import Session

UP = np.array((0., 0., 1.))
LIGHT = np.array((-.38, -.55, .74))
STEEL = (62, 71, 86)
DARK = (39, 47, 60)
EDGE = (111, 127, 149)
BLUE = (61, 124, 237)
BASE = ((0., 1.), (.07, 1.), (.10, .92), (.15, .94), (.20, .76))
PIECE_PROFILES = {
    chess.PAWN: ((.25, .56), (.49, .34), (.60, .49), (.67, .43), (.69, .38),
                 (.75, .53), (.84, .56), (.94, .38), (1., 0.)),
    chess.KNIGHT: ((.26, .68), (.33, .65), (.34, .44)),
    chess.BISHOP: ((.25, .60), (.50, .31), (.62, .51), (.69, .37),
                   (.76, .49), (.85, .47), (.97, .14), (1., 0.)),
    chess.ROOK: ((.27, .60), (.68, .52), (.72, .73), (.84, .73)),
    chess.QUEEN: ((.27, .67), (.55, .32), (.64, .51), (.73, .51), (.83, .37),
                  (.87, .57), (.91, .64)),
    chess.KING: ((.26, .64), (.54, .33), (.64, .56), (.73, .53), (.80, .39),
                 (.84, .28)),
}
# Profilo originale del cavallo, estruso lungo il lato corto.
KNIGHT = ((-.56, .33), (-.58, .55), (-.43, .76), (-.26, .92), (-.24, 1.),
          (-.08, .94), (.12, .89), (.45, .74), (.56, .61), (.38, .53),
          (.22, .59), (.02, .54), (.26, .33))


@dataclass
class Camera:
    azimuth: float = -143.
    elevation: float = 34.
    zoom: float = 1.
    perspective: bool = True
    pan: tuple[float, float] = (0., 0.)

    def basis(self) -> np.ndarray:
        azimuth, elevation = radians(self.azimuth), radians(self.elevation)
        right = (-sin(azimuth), cos(azimuth), 0.)
        toward_eye = (cos(elevation) * cos(azimuth), cos(elevation) * sin(azimuth),
                      sin(elevation))
        return np.array((right, np.cross(toward_eye, right), toward_eye))


@dataclass(frozen=True)
class Projection:
    center: np.ndarray
    basis: np.ndarray
    screen_center: np.ndarray
    scale: float
    distance: float
    zoom: float
    perspective: bool

    @classmethod
    def fit(cls, camera: Camera, frame: np.ndarray, width: int, height: int) -> Projection:
        basis = camera.basis()
        center = (frame.min(axis=0) + frame.max(axis=0)) / 2
        distance = max(100., 2.6 * np.linalg.norm(frame - center, axis=1).max())
        view = (frame - center) @ basis.T
        plane = view[:, :2]
        if camera.perspective:
            plane = plane / (1 - view[:, 2:] / distance)
        span = np.maximum(1., np.ptp(plane, axis=0))
        scale = min(max(1, width - 56) / span[0], max(1, height - 50) / span[1])
        midpoint = (plane.min(axis=0) + plane.max(axis=0)) / 2
        screen_center = (np.asarray(camera.pan) + (width / 2, height / 2)
                         - scale * camera.zoom * midpoint * [1, -1])
        return cls(center, basis, screen_center,
                   scale, distance, camera.zoom, camera.perspective)

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        view = (points - self.center) @ self.basis.T
        scale = self.scale * self.zoom
        if self.perspective:
            scale = scale / np.maximum(.04, 1 - view[..., 2:] / self.distance)
        return self.screen_center + (view[..., :2] * [1, -1]) * scale, view[..., 2]


@dataclass(frozen=True)
class Mesh:
    faces: np.ndarray
    colors: np.ndarray
    normals: np.ndarray

    def translated(self, offset) -> Mesh:
        return Mesh(self.faces + offset, self.colors, self.normals)

    def transformed(self, rotation, offset) -> Mesh:
        return Mesh(self.faces @ rotation.T + offset, self.colors, self.normals @ rotation.T)


class MeshBuilder:
    def __init__(self):
        self.parts: list[Mesh] = []

    def faces(self, faces, material) -> None:
        vertices = np.asarray(faces, dtype=float).reshape(-1, 4, 3)
        normals = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        valid = lengths > 1e-9
        normals = normals[valid] / lengths[valid, None]
        light = .64 + .43 * np.maximum(0., normals @ LIGHT) + .10 * np.maximum(0., normals[:, 2])
        material = np.asarray(material)
        if material.ndim > 1:
            material = material[valid]
        colors = np.clip(light[:, None] * material, 0, 255).astype(np.uint8)
        self.parts.append(Mesh(vertices[valid], colors, normals))

    def slab(self, top, thickness, top_color, side_color, *, fill=True) -> None:
        top = np.asarray(top)
        bottom = top - thickness * UP
        if fill:
            self.faces([top], top_color)
        self.faces([bottom[::-1]], side_color)
        self.faces(np.stack((bottom, np.roll(bottom, -1, axis=0),
                             np.roll(top, -1, axis=0), top), axis=1), side_color)

    def box(self, low, high, material) -> None:
        x, y, z = low
        a, b, c = high
        self.slab(((x, y, c), (a, y, c), (a, b, c), (x, b, c)), c - z, material, material)

    def lathe(self, shape, material, sides=8, start=(0., 0., 0.), end=(0., 0., 1.),
              accents=None) -> None:
        start = np.asarray(start)
        delta = np.asarray(end) - start
        length = np.linalg.norm(delta)
        if length < 1e-9:
            return
        axis = delta / length
        reference = UP if abs(axis[2]) < .9 else np.array((0., 1., 0.))
        side = np.cross(reference, axis)
        side /= np.linalg.norm(side)
        around = np.linspace(0., 2 * pi, sides, endpoint=False)
        ring = np.cos(around[:, None]) * side + np.sin(around[:, None]) * np.cross(axis, side)
        heights, radii = np.asarray(shape).T
        centers = start + heights[:, None] * delta
        rings = centers[:, None, :] + radii[:, None, None] * ring
        ahead = np.roll(rings, -1, axis=1)
        colors = material
        if accents:
            colors = np.repeat([accents.get(z, material) for z in heights[:-1]], sides, axis=0)
        # La punta a raggio nullo resta un triangolo con normale definita.
        self.faces(np.stack((rings[:-1], ahead[:-1], ahead[1:], rings[1:]), axis=2), colors)
        for index, direction in ((0, -1), (-1, 1)):
            first, second = rings[index], ahead[index]
            if direction < 0:
                first, second = second, first
            center = np.broadcast_to(centers[index], first.shape)
            self.faces(np.stack((first, second, center, center), axis=1), material)

    def build(self) -> Mesh:
        return Mesh(*(np.concatenate([getattr(part, field) for part in self.parts])
                      for field in ("faces", "colors", "normals")))


@lru_cache(maxsize=128)
def piece_mesh(kind: int, white: bool, height: float, radius: float, detailed: bool = True) -> Mesh:
    mesh = MeshBuilder()
    color = (242, 230, 206) if white else (69, 79, 99)
    ring = (206, 180, 140) if white else (100, 113, 139)
    silhouette = PIECE_PROFILES[kind]
    if detailed:
        shape = BASE + silhouette
    else:
        # Nei vassoi restano sagoma, diametro e altezza con meno facce.
        shape = BASE[::2] + silhouette[::2] + (silhouette[-1],)
    mesh.lathe([(z * height, r * radius) for z, r in shape], color,
               sides=8 if detailed else 5, accents={.07 * height: ring})
    if kind == chess.KNIGHT:
        # Lati triangolati a partire da un punto interno e contorno estruso.
        front = np.array([(x * radius, -.31 * radius, z * height) for x, z in KNIGHT])
        back = front + (0., .62 * radius, 0.)
        middle = np.array((-.10 * radius, -.31 * radius, .63 * height))
        for contour, center in ((front[::-1], middle), (back, middle + (0., .62 * radius, 0.))):
            pivot = np.broadcast_to(center, contour.shape)
            mesh.faces(np.stack((contour, np.roll(contour, -1, axis=0), pivot, pivot), axis=1), color)
        mesh.faces(np.stack((front, np.roll(front, -1, axis=0),
                             np.roll(back, -1, axis=0), back), axis=1), color)
    elif kind in (chess.ROOK, chess.QUEEN):
        is_rook = kind == chess.ROOK
        width = radius * (.185 if is_rook else .14)
        for angle in np.linspace(0., 2 * pi, 6 if detailed else 3, endpoint=False):
            x, y = radius * (.54 if is_rook else .48) * np.array((cos(angle), sin(angle)))
            if is_rook:
                mesh.box((x - width, y - width, .82 * height),
                         (x + width, y + width, height), color)
            else:
                mesh.lathe(((.90 * height, width), (.98 * height, .65 * width),
                            (height, 0.)), color, sides=5 if detailed else 3, start=(x, y, 0.), end=(x, y, 1.))
    elif kind == chess.KING:
        width = radius * .12
        mesh.box((-width, -width, .82 * height), (width, width, height), color)
        mesh.box((-3 * width, -width, .90 * height),
                 (3 * width, width, .945 * height), color)
        mesh.box((-width, -3 * width, .90 * height),
                 (width, 3 * width, .945 * height), color)
    return mesh.build()


def chessboard_coordinates(profile: MotionProfile, col: float, row: float) -> np.ndarray:
    angle = radians(profile.yaw_deg)
    return np.asarray(profile.a1) + (profile.square_mm * (col * cos(angle) - row * sin(angle)),
                                     profile.square_mm * (col * sin(angle) + row * cos(angle)),
                                     col * profile.file_rise_mm + row * profile.rank_rise_mm)


def printed_tray_mesh(profile, bases, markings, frame, labels):
    from .robotics.overhead import tray_plate_surfaces
    from .robotics.printed_frame import TRAY_PLATE_THICKNESS

    labels_by_site = {f"C{start}":number for number,(_,start,_,_,_) in enumerate(profile.trays,1)}
    for surface,sites in tray_plate_surfaces(profile):
        if profile.hybrid_frame is None:
            bases.slab(surface,TRAY_PLATE_THICKNESS,(49,67,87),(44,56,72))
        frame.append(np.asarray(surface))
        if sites[0] in labels_by_site:
            x,y,z = surface[0]
            labels.append((f"Deposito {labels_by_site[sites[0]]}",np.array((x-14.,y,z))))
        radius = .38*profile.tray_pitch_mm
        for site in sites:
            x,y,_ = profile.site_xyz(site)
            if profile.hybrid_frame is not None:
                # The actual P01 mesh already contains the recessed pockets.
                labels.append((site, np.array((x, y, surface[0][2] + .1))))
                continue
            top = surface[0][2]+.1
            tile = [(x+dx*radius,y+dy*radius,top) for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
            markings.faces([tile],(42,55,73) if int(site[1:])%2 else (45,59,78))


@lru_cache(maxsize=8)
def bench_mesh(profile: MotionProfile) -> tuple[Mesh, Mesh, np.ndarray, tuple]:
    bases, markings = MeshBuilder(), MeshBuilder()
    margin = (profile.board_mm / profile.square_mm - 7.) / 2.
    thickness = profile.board_thickness_mm
    board = np.array([chessboard_coordinates(profile, col, row) for col, row in
                      ((-margin, -margin), (7 + margin, -margin),
                       (7 + margin, 7 + margin), (-margin, 7 + margin))])
    hybrid = profile.hybrid_frame is not None
    bases.slab(board, thickness, (118, 84, 59), (109, 75, 50), fill=not hybrid)
    if hybrid:
        # In a common depth pass, a single top face would cover distant tiles.
        border = ((-margin, -margin, 7+margin, -.5), (-margin, 7.5, 7+margin, 7+margin),
                  (-margin, -.5, -.5, 7.5), (7.5, -.5, 7+margin, 7.5))
        bases.faces([[chessboard_coordinates(profile, x, y) for x,y in
                      ((x0,y0),(x1,y0),(x1,y1),(x0,y1))] for x0,y0,x1,y1 in border], (118, 84, 59))
    for rank in range(8):
        for file in range(8):
            tile = [chessboard_coordinates(profile, file + x, rank + y) + .08 * UP
                    for x, y in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]
            color = (217, 184, 137) if (file + rank) % 2 else (135, 96, 72)
            markings.faces([tile], color)
    labels = []
    if margin > .55:
        edge = -(.5 + margin) / 2
        for i in range(8):
            labels.extend(((chr(97 + i), chessboard_coordinates(profile, i, edge) + .2 * UP),
                           (str(i + 1), chessboard_coordinates(profile, edge, i) + .2 * UP)))
    frame = [board, board - thickness * UP]
    for number,(origin,start,count,columns,direction) in enumerate(
            profile.trays if profile.printed_frame is None and profile.hybrid_frame is None else (),1):
        rows = (count+columns-1)//columns
        indices = [(-.5,-.5),(columns-.5,-.5),(columns-.5,rows-.5),(-.5,rows-.5)]
        # La normale deve puntare verso l'alto anche quando il vassoio si estende a sud.
        if direction < 0:
            indices.reverse()
        surface = np.array([profile.tray_xyz(origin,col,row,direction) for col,row in indices])
        bases.slab(surface, 9., (49, 67, 87), (44, 56, 72))
        frame.append(surface)
        edge = (surface[0] + surface[3]) / 2
        label = f"Deposito {number}"
        if profile.configuration == LATERAL:
            label = "Bianchi" if number == 1 else "Neri"
        labels.append((label, edge - (14., 0., 0.)))
        for i in range(count):
            col,row = i%columns,i//columns
            offsets = [(-.38,-.38),(.38,-.38),(.38,.38),(-.38,.38)]
            if direction < 0:
                offsets.reverse()
            tile = [np.asarray(profile.tray_xyz(origin,col+x,row+y,direction)) + .1*UP for x,y in offsets]
            markings.faces([tile],(42,55,73) if (start+i)%2 else (45,59,78))
    if profile.printed_frame is not None or profile.hybrid_frame is not None:
        printed_tray_mesh(profile,bases,markings,frame,labels)
    if profile.is_overhead:
        from .robotics.overhead import camera_candidates, support_boxes

        printed = profile.printed_frame
        triangles = ()
        if profile.hybrid_frame is not None:
            from .robotics.hybrid import scene_triangles

            for vertices, color in scene_triangles(profile):
                bases.faces(vertices[:, (0, 1, 2, 2)], color)
                frame.append(vertices.reshape(-1, 3))
        elif printed is not None:
            from .robotics.printed_cad import assembly_triangles

            try:
                triangles = assembly_triangles(printed)
            except RuntimeError:
                # CadQuery is optional on the portable build.
                pass
        if triangles:
            bases.faces([(a,b,c,c) for a,b,c in triangles],(99,123,150))
        if profile.hybrid_frame is None:
            for low, high in support_boxes(profile):
                if not triangles:
                    bases.box(low, high, (99, 123, 150))
                frame.append(np.array((low, high)))
        camera = np.array(camera_candidates(profile)[0])
        if profile.hybrid_frame is None:
            bases.box(camera - (22., 9., 10.), camera + (22., 9., 10.), (66, 87, 120))
        frame.append(np.array((camera,)))
        labels.append(("Webcam virtuale", camera + (0., 0., 15.)))
        labels.append(("Parcheggio", np.array(profile.home_xyz)))
    return bases.build(), markings.build(), np.concatenate(frame), tuple(labels)


def roarm_mesh(pose: ArmPose, profile: MotionProfile) -> Mesh:
    if profile.mount_correction is None:
        return _roarm_surface(pose,profile)
    from .robotics.overhead import OverheadArmModel

    nominal = OverheadArmModel(profile.arm_origin,profile.arm,profile.arm_yaw_deg).forward(pose.joints)
    forward,_ = profile.mount_correction.transforms(profile.arm_origin)
    origin = np.asarray(profile.arm_origin)
    shifted = np.asarray(forward(origin))
    rotation = np.column_stack([np.asarray(forward(origin+axis))-shifted for axis in np.eye(3)])
    return _roarm_surface(nominal,profile).transformed(rotation,shifted-rotation@origin)


def _roarm_surface(pose: ArmPose, profile: MotionProfile) -> Mesh:
    mesh = MeshBuilder()
    origins = np.asarray(pose.origins)
    radii = profile.arm.link_radii
    yaw = pose.joints[0] + radians(profile.arm_yaw_deg)
    overhead = profile.is_overhead
    vertical = -UP if overhead else UP
    if overhead:
        yaw = -pose.joints[0] + radians(profile.arm_yaw_deg)
    transverse = np.array((-sin(yaw), cos(yaw), 0.))
    base, shoulder_mount = origins[:2]
    lateral = profile.configuration == LATERAL
    housing = shoulder_mount if overhead or lateral else base
    mount_yaw = radians(profile.arm_yaw_deg)
    x_axis = np.array((cos(mount_yaw),sin(mount_yaw),0.))
    y_axis = np.array((-sin(mount_yaw),cos(mount_yaw),0.)) * (-1. if overhead else 1.)
    xmin,ymin,zmin = BASE_LOW
    xmax,ymax,zmax = BASE_HIGH
    # La sagoma visuale è parametrica e resta entro l'inviluppo del CAD di base.
    chamfer = 8.
    footprint = [
        housing+x*x_axis+y*y_axis+zmax*vertical
        for x,y in ((xmin+chamfer,ymin),(xmax-chamfer,ymin),(xmax,ymin+chamfer),
                    (xmax,ymax-chamfer),(xmax-chamfer,ymax),(xmin+chamfer,ymax),
                    (xmin,ymax-chamfer),(xmin,ymin+chamfer))
    ]
    center = np.mean(footprint,axis=0)
    depth = (zmax-zmin)*vertical
    for start,end in zip(footprint,[*footprint[1:],footprint[0]]):
        mesh.faces([(start,end,center,center)],STEEL)
        mesh.faces([(start-depth,end-depth,end,start)],DARK)
    if lateral and profile.table_z is not None:
        riser = housing[2] + zmin - profile.table_z
        if riser > 1e-6:
            support = [housing+x*x_axis+y*y_axis+zmin*UP
                       for x, y in ((xmin,ymin),(xmax,ymin),(xmax,ymax),(xmin,ymax))]
            mesh.slab(support, riser, EDGE, DARK)

    def casing(a, b, radius, bands, sides=12):
        levels = sorted((0., .08, .91, 1., *bands, *(p + .055 for p in bands)))
        widths = np.interp(levels, (0., .08, .91, 1.), (.77, 1., .92, .76))
        mesh.lathe(tuple(zip(levels, radius * widths)), DARK, sides, a, b,
                   accents=dict.fromkeys(bands, BLUE))

    foundation = 24. + radii[0]
    mesh.lathe(((0., foundation * 1.27), (.12, foundation * 1.27), (.22, foundation),
                (.48, foundation * .92), (.56, foundation * .90), (.69, foundation * .86),
                (1., foundation * .85)), DARK, 18, base, shoulder_mount, accents={.48: BLUE})
    for angle in np.linspace(0, 2 * pi, 6, endpoint=False):
        offset = foundation * 1.11 * np.array((cos(angle), sin(angle), 0.))
        mesh.lathe(((0., 3.2), (1., 3.2)), EDGE, 6,
                   housing + offset + 9 * vertical, housing + offset + 11 * vertical)
    for i, scale, bands in ((1, 2.10, (.24,)), (2, 1.22, (.19, .75)),
                            (3, 1.35, (.15, .76)), (4, 1.35, (.35,))):
        casing(origins[i], origins[i + 1], radii[i - 1] * scale, bands)
    for i in range(2, 5):
        joint = origins[i]
        radius = (radii[i - 1] + radii[i]) * .76
        axis = transverse * radius
        mesh.lathe(((0., radius * .85), (.12, radius), (.88, radius), (1., radius * .85)),
                   STEEL, 16, joint - axis, joint + axis)
        for side in (-1., 1.):
            cap = joint + side * axis
            axis_out = side * transverse
            mesh.lathe(((0., radius * .82), (.60, radius * .82), (1., radius * .67)),
                       DARK, 16, cap, cap + 3 * axis_out)
            mesh.lathe(((0., radius * .33), (1., radius * .27)), EDGE, 10,
                       cap + 3 * axis_out, cap + 4 * axis_out)

    a, tip = origins[-2:]
    wrist = a + .68 * (tip - a)
    casing(a, wrist, radii[-1] * 1.75, (.25, .77))
    roots = np.asarray([jaw[0] for jaw in pose.jaws])
    mesh.lathe(((0., radii[-1]), (1., radii[-1])), STEEL, 10, wrist, roots.mean(axis=0))
    mesh.lathe(((0., radii[-1] * .51), (1., radii[-1] * .51)), STEEL, 6, *roots)
    for start, end in pose.jaws:
        thickness = profile.arm.jaw_thickness_mm
        mesh.lathe(((0., thickness), (.20, thickness), (.78, thickness * .77),
                    (1., thickness * .40)), BLUE, 5, start, end, accents={.78: EDGE})
    return mesh.build()


@lru_cache(maxsize=3)
def inventory_mesh(profile: MotionProfile, inventory: tuple, detailed_trays: bool = False) -> Mesh | None:
    if not inventory:
        return None
    mesh = MeshBuilder()
    for site, type_, color in inventory:
        i = type_ - 1
        model = piece_mesh(type_, color, profile.heights[i], profile.radii[i],
                           detailed_trays or site in chess.SQUARE_NAMES)
        mesh.parts.append(model.translated(profile.site_xyz(site)))
    return mesh.build()


def held_piece_mesh(piece: chess.Piece, pose: ArmPose, profile: MotionProfile) -> Mesh:
    index = piece.piece_type-1
    mesh = piece_mesh(piece.piece_type,piece.color,profile.heights[index],profile.radii[index])
    tcp = np.asarray(pose.tcp)
    grasp = profile.grip_heights[index]
    if not profile.is_overhead:
        return mesh.translated(tcp-grasp*UP)
    up = np.subtract(pose.origins[-2],pose.tcp)/profile.arm.tcp
    side = np.subtract(pose.jaws[1][0],pose.jaws[0][0])
    side /= np.linalg.norm(side)
    rotation = np.column_stack((side,np.cross(up,side),up))
    return mesh.transformed(rotation,tcp-grasp*up)


@lru_cache(maxsize=1024)
def face_brush(red, green, blue) -> QBrush:
    return QBrush(QColor(int(red), int(green), int(blue)))


def draw_meshes(painter: QPainter, projection: Projection, meshes: list[Mesh], size) -> None:
    faces = np.concatenate([mesh.faces for mesh in meshes])
    normals = np.concatenate([mesh.normals for mesh in meshes])
    colors = np.concatenate([mesh.colors for mesh in meshes])
    centers = faces.mean(axis=1)
    toward_eye = projection.basis[2]
    if projection.perspective:
        toward_eye = projection.center + projection.distance * toward_eye - centers
    visible = (normals * toward_eye).sum(axis=1) > 1e-8
    screen, depth = projection.project(faces[visible])
    low, high = screen.min(axis=1), screen.max(axis=1)
    inside = (high >= 0).all(axis=1) & (low < (size.width(), size.height())).all(axis=1)
    screen, depth, colors = screen[inside], depth[inside], colors[visible][inside]
    # Le facce lontane vengono disegnate per prime. I percorsi restano leggibili sopra la scena.
    draw_order = depth.mean(axis=1).argsort(kind="stable")
    painter.setPen(Qt.PenStyle.NoPen)
    latest = None
    for shape, rgb in zip(screen[draw_order].tolist(), colors[draw_order].tolist()):
        color = face_brush(*rgb)
        if color is not latest:
            painter.setBrush(color)
            latest = color
        # A plain point list draws the same pixels as a QPolygonF and skips a wrapper per face.
        painter.drawConvexPolygon([QPointF(x, y) for x, y in shape])


class BenchViewport(QWidget):
    """Scena interattiva del simulatore. La navigazione agisce soltanto sulla camera."""

    def __init__(self, session: Session):
        super().__init__()
        self.session = session
        self.view_name = "perspective"
        self.camera = Camera()
        self.options = dict(axes=True, envelope=False, planned=True, trail=True)
        self.hybrid_display = (False, True)  # collision envelopes, trajectories
        self.planned: tuple[Point, ...] | None = None
        self.collision: str | None = None
        self.collision_point: Point | None = None
        self._drag = None
        self._frame_profile: MotionProfile | None = None
        self._arm_frame = np.empty((0, 3))
        self._mesh_key = None
        self._mesh_image = QImage()
        self.setMinimumSize(320, 230)
        self.setAccessibleName("Banco robot 3D interattivo")
        self.setToolTip("Trascina con il sinistro per ruotare, con il destro per traslare. "
                        "Rotellina per ingrandire. Doppio clic per ripristinare la vista.")

    def set_view(self, name: str) -> None:
        views = {"perspective": Camera(), "reset": Camera(),
                 "top": Camera(-90., 90., perspective=False),
                 "side": Camera(-180., 0., perspective=False)}
        self.camera = views[name]
        self.view_name = "perspective" if name == "reset" else name
        self._frame_profile = None
        self._mesh_key = None
        self.update()

    def rotate(self, degrees: float) -> None:
        """Ruota soltanto la camera attorno al banco."""
        self.camera.azimuth = (self.camera.azimuth + degrees) % 360
        self.update()

    def zoom_by(self, factor: float) -> None:
        """Ingrandimento della camera entro gli stessi limiti della rotellina."""
        self.camera.zoom = min(5., max(.3, self.camera.zoom * factor))
        self.update()

    def set_option(self, name: str, enabled: bool) -> None:
        if name not in self.options:
            raise ValueError(f"Opzione 3D sconosciuta: {name}")
        self.options[name] = bool(enabled)
        self.update()

    def set_planned(self, waypoints) -> None:
        self.planned = None if waypoints is None else tuple(waypoints)
        self.update()

    def set_collision(self, message: str | None = None, point: Point | None = None) -> None:
        self.collision, self.collision_point = message, point
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton,
                              Qt.MouseButton.RightButton):
            self._drag = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag is None:
            return
        delta = event.position() - self._drag
        self._drag = event.position()
        if event.buttons() & Qt.MouseButton.LeftButton and not (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.camera.azimuth = (self.camera.azimuth - .44 * delta.x()) % 360
            self.camera.elevation = min(90., max(-25., self.camera.elevation + .44 * delta.y()))
        else:
            x, y = self.camera.pan
            self.camera.pan = (x + delta.x(), y + delta.y())
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag = None
        self.unsetCursor()
        event.accept()

    def wheelEvent(self, event) -> None:
        delta = event.pixelDelta().y() or event.angleDelta().y()
        self.camera.zoom = min(5., max(.3, self.camera.zoom * exp(delta / 700)))
        self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        self.set_view("reset")
        event.accept()

    def paintEvent(self, event) -> None:
        sim = self.session.sim
        profile = sim.profile
        arm = self.session.arm_pose
        board, markings, frame, labels = bench_mesh(profile)
        if self._frame_profile != profile:
            self._frame_profile = profile
            origin = np.asarray(arm.origins[0])
            self._arm_frame = np.concatenate((np.asarray(arm.origins[1:]) + (0., 0., 24.),
                                              [origin + (-42., -42., 0.), origin + (42., 42., 0.)]))
        bounds = np.array([(x, y, z) for z in (profile.low[2], profile.high[2])
                           for x, y in ((profile.low[0], profile.low[1]),
                                        (profile.high[0], profile.low[1]),
                                        (profile.high[0], profile.high[1]),
                                        (profile.low[0], profile.high[1]))])
        frame = np.concatenate(((frame, self._arm_frame, bounds) if self.options["envelope"]
                                else (frame, self._arm_frame)))
        projection = Projection.fit(self.camera, frame, self.width(), self.height())
        inventory = tuple(sorted((site, piece.piece_type, piece.color)
                                 for site, piece in sim.inventory.items()))
        key = (profile, arm, inventory, sim.held, self.size(), self.devicePixelRatioF(),
               self.camera.azimuth, self.camera.elevation, self.camera.perspective,
               self.camera.pan, self.camera.zoom, self.options["envelope"])
        if key != self._mesh_key:
            self._mesh_image = self._render_meshes(projection, board, markings, profile, arm,
                                                   inventory, sim.held)
            self._mesh_key = key

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        gradient = QLinearGradient(0., 0., float(self.width()), float(self.height()))
        gradient.setColorAt(0., QColor("#192536"))
        gradient.setColorAt(.55, QColor("#111b2a"))
        gradient.setColorAt(1., QColor("#0b121e"))
        painter.fillRect(self.rect(), gradient)
        self._floor(painter, projection, frame, profile.table_z)
        if self.options["envelope"]:
            self._envelope(painter, projection, bounds)
        painter.drawImage(QRectF(self.rect()), self._mesh_image)
        if profile.hybrid_frame is not None and self.hybrid_display[0]:
            from .robotics.hybrid import envelope_vertices

            for corners in envelope_vertices(profile):
                self._envelope(painter, projection, corners)
        if profile.hybrid_frame is not None and self.view_name != "top" and self.camera.zoom < 1.65:
            labels = tuple((name, point) for name, point in labels if name not in profile.deposit_sites)
        self._labels(painter, projection, labels)
        show_paths = profile.hybrid_frame is None or self.hybrid_display[1]
        if show_paths and self.options["planned"]:
            points = self.session.planned if self.planned is None else self.planned
            original = self.session.original_waypoints if self.planned is None else ()
            if original and original != points:
                self._path(painter, projection, original, "#a796a2", 1.1, Qt.PenStyle.DotLine)
            self._path(painter, projection, points, "#8ea8f7", 1.4, Qt.PenStyle.DashLine)
        if show_paths and self.options["trail"]:
            self._path(painter, projection, sim.trajectory, "#6ce4d7", 1.8)
        if self.options["axes"]:
            self._axes(painter, projection)
        self._tcp(painter, projection, arm.tcp)
        collision_point = self.session.collision_point if self.collision is None else self.collision_point
        if self.collision or (self.collision is None and collision_point is not None):
            self._collision(painter, projection, collision_point or arm.tcp,
                            self.collision or self.session.fault or "Collisione simulata")
        painter.end()

    def _render_meshes(self, projection, board, markings, profile, arm, inventory, held) -> QImage:
        stage = [roarm_mesh(arm, profile)]
        if pieces := inventory_mesh(profile, inventory, self.camera.zoom >= 1.6):
            stage.append(pieces)
        if held is not None:
            stage.append(held_piece_mesh(held,arm,profile))
        # Il sovracampionamento attenua i bordi senza aprire fessure tra facce adiacenti.
        factor = max(1.5, self.devicePixelRatioF())
        image = QImage(round(factor * self.width()), round(factor * self.height()),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.scale(image.width() / self.width(), image.height() / self.height())
        if profile.hybrid_frame is not None:
            draw_meshes(painter, projection, [board, markings, *stage], self.size())
        else:
            for meshes in ([board], [markings], stage):
                draw_meshes(painter, projection, meshes, self.size())
        painter.end()
        return image

    @staticmethod
    def _path(painter, projection, points, color, width, style=Qt.PenStyle.SolidLine) -> None:
        if len(points) < 2:
            return
        screen, _ = projection.project(np.asarray(points))
        path = QPainterPath(QPointF(*screen[0]))
        for x, y in screen[1:]:
            path.lineTo(x, y)
        painter.setPen(QPen(QColor(color), width, style, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def _floor(self, painter, projection, frame, table_z) -> None:
        x0, y0, z = frame.min(axis=0)
        x1, y1, _ = frame.max(axis=0)
        x0, y0, x1, y1 = np.rint(np.array((x0 - 75, y0 - 75, x1 + 75, y1 + 75)) / 50) * 50
        z = (z if table_z is None else table_z) - 1
        for x in np.linspace(x0, x1, min(24, 1 + max(1, int((x1 - x0) / 50)))):
            self._path(painter, projection, [(x, y0, z), (x, y1, z)], "#273648", .7)
        for y in np.linspace(y0, y1, min(24, 1 + max(1, int((y1 - y0) / 50)))):
            self._path(painter, projection, [(x0, y, z), (x1, y, z)], "#273648", .7)

    def _envelope(self, painter, projection, points) -> None:
        for layer in (0, 4):
            self._path(painter, projection, [*points[layer:layer + 4], points[layer]],
                       "#617ea8", .9, Qt.PenStyle.DashLine)
        for i in range(4):
            self._path(painter, projection, (points[i], points[i + 4]),
                       "#617ea8", .9, Qt.PenStyle.DashLine)

    @staticmethod
    def _labels(painter, projection, labels) -> None:
        if not labels:
            return
        screen, _ = projection.project(np.array([point for _, point in labels]))
        placed = []
        height = painter.device().height()
        for (label, _), (x, y) in zip(labels, screen):
            large = len(label) > 1
            if not large and projection.scale * projection.zoom < .46:
                continue
            font = QFont("Segoe UI", 9 if large else 7)
            font.setBold(large)
            painter.setFont(font)
            painter.setPen(QColor("#edf3ff" if large else "#ece1c9"))
            width = max(24, painter.fontMetrics().horizontalAdvance(label) + 8) if large else 20
            if large:
                x = min(max(x, 4 + width / 2), painter.device().width() - width / 2 - 4)
                y = min(max(y, 12), height - 12)
                rect = QRectF(x - width / 2, y - 8, width, 16)
                for offset in (0, -18, 18, -36, 36, -54, 54):
                    candidate = rect.translated(0, offset)
                    if candidate.top() >= 3 and candidate.bottom() <= height - 3 and not any(
                            candidate.intersects(previous) for previous in placed):
                        rect = candidate
                        break
                placed.append(rect)
                painter.fillRect(rect, QColor("#172438"))
            else:
                rect = QRectF(x - width / 2, y - 8, width, 16)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    @staticmethod
    def _axes(painter, projection) -> None:
        # Riferimento compatto in basso a sinistra, anche quando l'origine esce dal campo.
        center = QPointF(45., painter.device().height() - 42.)
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        for axis, delta, color in zip("XYZ", projection.basis[:2].T, ("#ef887f", "#88dcac", "#86aef6")):
            delta = QPointF(float(delta[0]), -float(delta[1]))
            if delta.manhattanLength() < .12:
                painter.setPen(QPen(QColor(color), 1.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(center, 3., 3.)
                label = center + QPointF(-9., 8.)
            else:
                end = center + delta * 24
                painter.setPen(QPen(QColor(color), 1.5))
                painter.drawLine(center, end)
                label = end + delta * 7
            painter.drawText(QRectF(label.x() - 7, label.y() - 7, 14, 14),
                             Qt.AlignmentFlag.AlignCenter, axis)

    @staticmethod
    def _tcp(painter, projection, point) -> None:
        pos, _ = projection.project(np.asarray(point))
        painter.setBrush(QColor("#122134"))
        painter.setPen(QPen(QColor("#9fe8ed"), 1.4))
        painter.drawEllipse(QPointF(*pos), 3.1, 3.1)

    def _collision(self, painter, projection, point, reason) -> None:
        pos, _ = projection.project(np.asarray(point))
        painter.setPen(QPen(QColor("#ff7276"), 1.7))
        painter.setBrush(QColor(239, 65, 77, 48))
        painter.drawEllipse(QPointF(*pos), 13., 13.)
        rect = QRectF(16., 13., float(self.width() - 32), 25.)
        painter.fillRect(rect, QColor(72, 27, 41, 225))
        painter.setPen(QColor("#ffc1c1"))
        painter.setFont(QFont("Segoe UI", 9))
        text = painter.fontMetrics().elidedText(reason, Qt.TextElideMode.ElideRight,
                                                int(rect.width() - 16))
        painter.drawText(rect.adjusted(8, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, text)
