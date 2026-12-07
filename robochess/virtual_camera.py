"""Proiezione della geometria del banco in una telecamera virtuale indipendente."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import cos, hypot, radians, sin, tan

import chess
import cv2
import numpy as np

from .geometry import MotionProfile
from .kinematics import ArmPose
from .optics import Optics, SlotSample, TrayOptics, TypeModel
from .viewport import Mesh, chessboard_coordinates, piece_mesh, roarm_mesh
from .vision import Calibration, ColorModel, Frame, VisionError, render_scene


@dataclass(frozen=True)
class VirtualCameraSettings:
    width: int = 960
    height: int = 768
    altitude: float = 800.
    x_offset: float = 0.
    y_offset: float = 0.
    roll: float = 0.
    diagonal_fov: float = 72.
    light: float = 1.
    noise: float = 0.
    blur: float = 0.
    glare: float = 0.
    shadow: float = 0.
    wood: float = 0.
    overlay_arm: bool = False

    def __post_init__(self) -> None:
        if (type(self.width) is not int or type(self.height) is not int or
                not 320 <= self.width <= 3840 or not 240 <= self.height <= 2160 or
                not 150 <= self.altitude <= 2500 or not 25 <= self.diagonal_fov <= 110 or
                not all(np.isfinite(v) and abs(v) <= 1500 for v in (self.x_offset,self.y_offset,self.roll)) or
                not .35 <= self.light <= 1.7 or not 0 <= self.noise <= 25 or not 0 <= self.blur <= 20 or
                not all(0 <= v <= 1 for v in (self.glare,self.shadow,self.wood))):
            raise VisionError("Geometria, risoluzione o illuminazione della camera virtuale non valida.")


class VirtualCamera:
    """La sorgente riceve una scena di rendering e restituisce solo pixel al lettore."""
    def __init__(self, profile: MotionProfile, settings: VirtualCameraSettings | None = None,
                 scene: Callable[[], Mapping[str, chess.Piece]] | None = None,
                 arm: Callable[[], ArmPose] | None = None) -> None:
        self.profile = profile
        self.settings = settings or VirtualCameraSettings()
        self.scene, self.arm = scene,arm
        self.closed = False
        self._rng = np.random.default_rng(0)
        cfg = self.settings
        target = chessboard_coordinates(profile,3.5,3.5)
        self.position = (np.asarray(profile.hybrid_frame.camera) if profile.hybrid_frame is not None
                         else target + (cfg.x_offset,cfg.y_offset,cfg.altitude))
        view = target-self.position
        view /= np.linalg.norm(view)
        roll = radians(cfg.roll+profile.yaw_deg)
        right = np.asarray((cos(roll),sin(roll),0.))
        right -= (right @ view)*view
        right /= np.linalg.norm(right)
        self.basis = np.stack((right,np.cross(view,right),view))
        self.focal = hypot(cfg.width,cfg.height)/(2*tan(radians(cfg.diagonal_fov/2)))
        self.center = np.asarray(((cfg.width-1)/2,(cfg.height-1)/2))
        corners = [chessboard_coordinates(profile,x,y) for x,y in
                   ((-.5,7.5),(7.5,7.5),(7.5,-.5),(-.5,-.5))]
        screen,_ = self.project(np.asarray(corners))
        self.corners = tuple(map(tuple,screen.tolist()))
        self._background = self._render_background()

    def project(self, points: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
        position = (points-self.position) @ self.basis.T
        depth = position[...,2]
        return self.center + self.focal*position[...,:2]/np.maximum(depth[...,None],1.), depth

    def _render_background(self) -> Frame:
        cfg = self.settings
        image = np.full((cfg.height,cfg.width,3),(48,59,64),np.uint8)
        cad_trays = self.profile.printed_frame is not None or self.profile.hybrid_frame is not None
        for origin,_,count,cols,sign in self.profile.trays if not cad_trays else ():
            rows = (count+cols-1)//cols
            xy,_ = self.project(np.asarray([
                self.profile.tray_xyz(origin,x,y,sign)
                for x,y in ((-.5,-.5),(cols-.5,-.5),(cols-.5,rows-.5),(-.5,rows-.5))
            ]))
            cv2.fillConvexPoly(image,np.int32(np.rint(xy)),(113,125,133),cv2.LINE_AA)
        if cad_trays:
            from .robotics.overhead import tray_plate_surfaces

            surfaces = [self.project(np.asarray(surface)) for surface,_ in tray_plate_surfaces(self.profile)]
            for xy,_ in sorted(surfaces,key=lambda view:view[1].mean(),reverse=True):
                cv2.fillConvexPoly(image,np.int32(np.rint(xy)),(113,125,133),cv2.LINE_AA)
        for sample in self.slots().values():
            x,y = map(round,sample.center)
            cv2.circle(image,(x,y),max(2,round(sample.radius*1.35)),(84,96,107),1,cv2.LINE_AA)
        edge = (self.profile.board_mm/self.profile.square_mm-7)/2
        border,_ = self.project(np.asarray([chessboard_coordinates(self.profile,x,y)
                            for x,y in ((-edge,-edge),(7+edge,-edge),(7+edge,7+edge),(-edge,7+edge))]))
        cv2.fillConvexPoly(image,np.int32(np.rint(border)),(54,75,94),cv2.LINE_AA)
        texture = render_scene({})
        if cfg.wood:
            texture = np.clip(texture.astype(np.float32) + cfg.wood*np.array((9,-10,-19)),0,255).astype(np.uint8)
        edge = texture.shape[0]-1
        map_board = cv2.getPerspectiveTransform(np.float32(((0,0),(edge,0),(edge,edge),(0,edge))),
                                                np.float32(self.corners))
        cv2.warpPerspective(texture,map_board,(cfg.width,cfg.height),dst=image,borderMode=cv2.BORDER_TRANSPARENT)
        return image

    def slots(self) -> dict[str,SlotSample]:
        result = {}
        for site in self.profile.deposit_sites:
            ground = np.asarray(self.profile.site_xyz(site))
            xy,_ = self.project(np.asarray((ground,ground+(.20*self.profile.tray_pitch_mm,0,0))))
            result[site] = SlotSample(tuple(xy[0]),float(np.linalg.norm(xy[1]-xy[0])))
        return result

    def _piece_meshes(self, inventory: Mapping[str,chess.Piece]) -> list[Mesh]:
        meshes = []
        for site,piece in inventory.items():
            i = piece.piece_type-1
            mesh = piece_mesh(piece.piece_type,piece.color,self.profile.heights[i],self.profile.radii[i],True)
            meshes.append(mesh.translated(self.profile.site_xyz(site)))
        return meshes

    def render(self, inventory: Mapping[str,chess.Piece], arm: ArmPose | None = None, *,
               occluder: tuple[tuple[float,float], ...] = ()) -> Frame:
        if self.closed:
            raise VisionError("Telecamera virtuale disconnessa.")
        image = self._background.copy()
        meshes = self._piece_meshes(inventory)
        if self.settings.overlay_arm and arm is not None:
            meshes.append(roarm_mesh(arm,self.profile))
        if meshes:
            faces = np.concatenate([m.faces for m in meshes])
            normals = np.concatenate([m.normals for m in meshes])
            colors = np.concatenate([m.colors for m in meshes])
            visible = np.einsum("ij,ij->i",normals,self.position-faces.mean(axis=1)) > 0.
            projected,depth = self.project(faces[visible])
            pixels = np.rint(projected).astype(np.int32)
            sort = np.argsort(-depth.mean(axis=1),kind="stable")
            for polygon,bgr in zip(pixels[sort],colors[visible][sort,::-1].tolist()):
                cv2.fillConvexPoly(image,polygon,bgr)
        if occluder:
            cv2.fillPoly(image,[np.int32(occluder)],(112,145,195),cv2.LINE_AA)
        return self._photometry(image)

    def _photometry(self, image: Frame) -> Frame:
        cfg = self.settings
        if cfg.light != 1 or cfg.noise or cfg.glare or cfg.shadow:
            value = image.astype(np.float32)*cfg.light
            y,x = np.ogrid[-1.:1.:complex(cfg.height),-1.:1.:complex(cfg.width)]
            if cfg.glare:
                value += 125*cfg.glare*np.exp(-7*((x+.28)**2+(y-.12)**2))[:,:,None]
            if cfg.shadow:
                value *= (1.-.62*cfg.shadow*np.exp(-4*((x-.16)**2+(y+.18)**2)))[:,:,None]
            if cfg.noise:
                value += self._rng.normal(0,cfg.noise,image.shape).astype(np.float32)
            image = np.clip(value,0,255).astype(np.uint8)
        if cfg.blur:
            image = cv2.GaussianBlur(image,(0,0),cfg.blur)
        return image

    def read(self) -> Frame:
        if self.scene is None:
            raise VisionError("Sorgente virtuale priva di scena.")
        return self.render(self.scene(),self.arm() if self.arm else None)

    def close(self) -> None:
        self.closed = True

    def calibrate(self, *, training: bool = False) -> tuple[Optics,TrayOptics]:
        """Usa due acquisizioni etichettate iniziali, come per la calibrazione reale."""
        empty = self.render({})
        starting = chess.Board().piece_map()
        sample = self.render({chess.square_name(s):p for s,p in starting.items()})
        calibration = Calibration.from_corners(empty,self.corners)
        model = ColorModel.fit(empty,sample,starting,calibration,background_tolerance=17.,piece_tolerance=48.,
                               max_piece_area=.9,max_corner_fill=.60,luminance_quantile=.8,luminance_weight=.60)
        types = TypeModel.fit([(sample,starting)],calibration,model) if training else None
        return Optics(calibration,model,types),TrayOptics.fit(empty,self.slots(),model)
