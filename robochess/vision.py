"""Visione locale della scacchiera. I fotogrammi usano il formato BGR di OpenCV."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path
import sys
from typing import Protocol

import chess
import cv2
import numpy as np
from numpy.typing import NDArray

from .game import write_json


Frame = NDArray[np.uint8]
Observation = dict[int, bool]
Point = tuple[float, float]
IMAGE_SIZE = 512
TILE = 24  # Campionamento per casella dopo rettifica
RECTIFIED = 8 * TILE
WHITE_WOOD = (150, 203, 232)
BLACK_WOOD = (39, 49, 58)


class VisionError(ValueError):
    """Osservazione inutilizzabile o incoerente."""


class AmbiguousMove(VisionError):
    def __init__(self, candidates: Sequence[chess.Move]) -> None:
        self.candidates = tuple(candidates)
        super().__init__("Più mosse compatibili: " + ", ".join(m.uci() for m in candidates))


def _validate_frame(frame: Frame) -> None:
    if (not isinstance(frame, np.ndarray) or frame.ndim != 3 or frame.shape[2] != 3
            or frame.dtype != np.uint8 or min(frame.shape[:2]) < 32):
        raise VisionError("Fotogramma BGR a 8 bit mancante o troppo piccolo.")


def _target(size: int) -> NDArray[np.float32]:
    end = size - 1
    return np.float32([(0, 0), (end, 0), (end, end), (0, end)])


@dataclass(frozen=True)
class Calibration:
    """Quattro vertici dell'area di gioco nell'ordine a8, h8, h1, a1."""

    width: int
    height: int
    corners: tuple[Point, ...]
    intrinsics: tuple[tuple[float, ...], ...] | None = None
    distortion: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        points = np.asarray(self.corners, dtype=np.float32)
        if (type(self.width) is not int or type(self.height) is not int
                or self.width < 32 or self.height < 32 or points.shape != (4, 2)):
            raise VisionError("Occorrono quattro vertici e una risoluzione valida.")
        if not np.isfinite(points).all() or np.any(points < 0) or np.any(
            points > np.array([self.width - 1, self.height - 1])
        ):
            raise VisionError("Vertici fuori dal fotogramma.")
        edges = np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)
        if (not cv2.isContourConvex(points) or cv2.contourArea(points) < 1024
                or edges.min() < 32):
            raise VisionError("Area di gioco degenere o vertici in ordine errato.")
        if self.intrinsics is not None:
            matrix = np.asarray(self.intrinsics, dtype=np.float64)
            distortion = np.asarray(self.distortion, dtype=np.float64)
            if (matrix.shape != (3, 3) or not np.isfinite(matrix).all() or
                    min(matrix[0, 0], matrix[1, 1]) <= 0 or
                    not np.allclose(matrix[2], (0, 0, 1)) or distortion.ndim != 1 or
                    distortion.size not in (4, 5, 8, 12, 14) or not np.isfinite(distortion).all()):
                raise VisionError("Parametri di distorsione ottica non validi.")
        elif self.distortion:
            raise VisionError("La correzione ottica richiede la matrice della telecamera.")

    def rotated(self, turns: int) -> Calibration:
        """Riassegna a8 e gli assi senza alterare i vertici rilevati."""
        return replace(self, corners=tuple(map(tuple,np.roll(np.asarray(self.corners), -turns, axis=0))))

    @classmethod
    def from_corners(cls, frame: Frame, corners: Sequence[Point]) -> Calibration:
        _validate_frame(frame)
        return cls(frame.shape[1], frame.shape[0], tuple(tuple(p) for p in corners))

    @classmethod
    def detect(cls, frame: Frame) -> Calibration:
        """Calibra sulla griglia vuota con a8 in alto a sinistra e file verticali."""
        _validate_frame(frame)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        scale = min(1., 1100 / max(gray.shape))
        reduced = gray if scale == 1 else cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        found, corners = cv2.findChessboardCornersSB(reduced, (7, 7))
        if not found:
            flags = cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE
            found, corners = cv2.findChessboardCornersSB(reduced, (7, 7), flags=flags)
        if not found:
            raise VisionError("Griglia 7×7 non rilevata. Usare i quattro vertici manuali.")
        grid = np.float32([(col, row) for row in range(1, 8) for col in range(1, 8)])
        measured = corners.reshape(-1, 2) / scale
        transform, _ = cv2.findHomography(grid, measured)
        if transform is None:
            raise VisionError("Impossibile stimare il piano della scacchiera.")
        residual = cv2.perspectiveTransform(grid[None], transform)[0] - measured
        if np.sqrt(np.mean(np.sum(residual ** 2, axis=1))) > max(1.5, 2.0 / scale):
            raise VisionError("Incastro della griglia instabile. Verificare lente e vertici.")
        perimeter = np.float32([[(0, 0), (8, 0), (8, 8), (0, 8)]])
        outer = cv2.perspectiveTransform(perimeter, transform)[0]
        # I 49 incroci sono simmetrici. Ordiniamo rispetto all'immagine.
        first = int((outer[:, 0] + outer[:, 1]).argmin())
        outer = np.roll(outer, -first, axis=0)
        if outer[1, 0] < outer[-1, 0]:
            outer = outer[[0, 3, 2, 1]]
        maximum = np.array([frame.shape[1] - 1, frame.shape[0] - 1])
        if np.any(outer < -2) or np.any(outer > maximum + 2):
            raise VisionError("Il bordo stimato esce dall'immagine.")
        outer = np.clip(outer, 0, maximum)
        return cls.from_corners(frame, outer.tolist())

    def rectify(self, frame: Frame) -> Frame:
        _validate_frame(frame)
        if frame.shape[:2] != (self.height, self.width):
            raise VisionError("La risoluzione è cambiata. Ripetere la calibrazione.")
        corners = np.float32(self.corners)
        if self.intrinsics is not None:
            camera = np.asarray(self.intrinsics,dtype=np.float64)
            distortion = np.asarray(self.distortion,dtype=np.float64)
            frame = cv2.undistort(frame, camera, distortion)
            corners = cv2.undistortPoints(corners[None],camera,distortion,P=camera).reshape(4, 2)
        matrix = cv2.getPerspectiveTransform(corners, _target(RECTIFIED))
        return cv2.warpPerspective(frame, matrix, (RECTIFIED, RECTIFIED))


@lru_cache(maxsize=1)
def _wood_board() -> Frame:
    image = np.empty((IMAGE_SIZE, IMAGE_SIZE, 3), np.uint8)
    tile = IMAGE_SIZE // 8
    y, x = np.mgrid[:tile, :tile]
    for row in range(8):
        for col in range(8):
            base = np.array((146, 183, 207) if (row + col) % 2 == 0 else (68, 108, 143))
            grain = 2.0 * np.sin(y * 0.8 + np.sin(x / 12 + col)) + np.sin((x + y) / 10)
            image[row*tile:(row+1)*tile, col*tile:(col+1)*tile] = (
                base + grain[:, :, None]
            ).astype(np.uint8)
    return image


def render_scene(pieces: Mapping[int, chess.Piece]) -> Frame:
    """Genera una ripresa sintetica dall'alto, indipendente dalle mosse attese."""
    frame = _wood_board().copy()
    tile = IMAGE_SIZE // 8
    for square, piece in pieces.items():
        x = chess.square_file(square) * tile + tile // 2
        y = (7 - chess.square_rank(square)) * tile + tile // 2
        fill = WHITE_WOOD if piece.color else BLACK_WOOD
        radius = 16 + piece.piece_type // 2
        cv2.circle(frame, (x + 2, y + 3), radius, (54, 69, 83), -1, cv2.LINE_AA)
        cv2.circle(frame, (x, y), radius, fill, -1, cv2.LINE_AA)
        rim = tuple(max(0, v - 16) for v in fill)
        cv2.circle(frame, (x, y), radius - 4, rim, 1, cv2.LINE_AA)
        crown = tuple(min(255, v + 5) for v in fill)
        if piece.piece_type == chess.KNIGHT:
            cv2.ellipse(frame, (x, y), (6, 10), -20, 0, 360, crown, -1)
        else:
            cv2.circle(frame, (x-1, y-1), 5 + piece.piece_type // 2, crown, -1)
    return frame


def colors(pieces: Mapping[int, chess.Piece]) -> Observation:
    return {square: piece.color for square, piece in pieces.items()}


def _tiles(frame: Frame, calibration: Calibration | None, *, rectified: bool = False) -> NDArray[np.float32]:
    _validate_frame(frame)
    if rectified:
        if frame.shape[:2] != (RECTIFIED,RECTIFIED):
            raise VisionError("Rettifica della scacchiera con risoluzione diversa da quella prevista.")
        image = frame
    elif calibration is None:
        if frame.shape[:2] != (IMAGE_SIZE, IMAGE_SIZE):
            raise VisionError("Calibrare i vertici per questa risoluzione.")
        image = cv2.resize(frame, (RECTIFIED, RECTIFIED), interpolation=cv2.INTER_AREA)
    else:
        image = calibration.rectify(frame)
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)
    # Ordinare dalla traversa 1 per indicizzare le caselle come python-chess.
    return lab.reshape(8, TILE, 8, TILE, 3).transpose(0, 2, 1, 3, 4)[::-1].reshape(
        64, TILE, TILE, 3
    )


def _foreground_colors(tiles: NDArray[np.float32], different: NDArray[np.bool_]) -> NDArray[np.float32]:
    """Usa i pixel del pezzo distribuiti nella casella quando il centro cade sull'ombra."""
    samples = np.median(tiles[:, 9:15, 9:15], axis=(1, 2))
    interior = tiles[:, 4:-4, 4:-4]
    foreground = different[:, 4:-4, 4:-4]
    for index, (tile, mask) in enumerate(zip(interior, foreground)):
        pixels = tile[mask]
        if len(pixels) < 12:
            continue
        order = np.argsort(pixels[:, 0])
        first, last = int(.2*len(pixels)), int(.4*len(pixels))
        samples[index] = np.median(pixels[order[first:last]], axis=0)
    return samples


@dataclass(frozen=True)
class ColorModel:
    """Campioni Lab a 8 bit del piano vuoto e dei pezzi dei due colori."""

    backgrounds: NDArray[np.float32]
    white: NDArray[np.float32]
    black: NDArray[np.float32]
    background_tolerance: float = 12.0
    piece_tolerance: float = 25.0
    max_piece_area: float = .78
    max_corner_fill: float = .22
    luminance_weight: float = 1.
    foreground: bool = False

    def __post_init__(self) -> None:
        for array, shape in ((self.backgrounds, (64, 3)), (self.white, (3,)), (self.black, (3,))):
            if (np.shape(array) != shape or not np.isfinite(array).all()
                    or np.min(array) < 0 or np.max(array) > 255):
                raise VisionError("Campioni Lab non validi.")
        if not all(np.isfinite(v) and v > 0 for v in (
            self.background_tolerance, self.piece_tolerance
        )):
            raise VisionError("Tolleranze cromatiche non valide.")
        if np.linalg.norm(self.white - self.black) <= 2 * self.piece_tolerance:
            raise VisionError("I due colori dei pezzi sono troppo simili.")
        if (not .6 <= self.max_piece_area < 1 or not .1 <= self.max_corner_fill < .75
                or not .3 <= self.luminance_weight <= 1. or type(self.foreground) is not bool):
            raise VisionError("Limiti di occupazione ottica non validi.")

    @classmethod
    def fit(cls, empty: Frame | None, positioned: Frame, pieces: Mapping[int, chess.Piece],
            calibration: Calibration | None = None, *, background_tolerance: float = 12,
            piece_tolerance: float = 25, max_piece_area: float = .78,
            max_corner_fill: float = .22, luminance_quantile: float = .5,
            luminance_weight: float = 1., foreground: bool = False) -> ColorModel:
        """Stima il legno dalla tavola vuota, o dai quattro angoli visibili per casella."""
        tiles = _tiles(positioned, calibration)
        if empty is None:
            edges = np.r_[3:6, TILE-6:TILE-3]
            backgrounds = np.median(tiles[:, edges][:, :, edges], axis=(1, 2))
        else:
            empty_tiles = _tiles(empty, calibration)
            backgrounds = np.median(empty_tiles[:, 3:-3, 3:-3], axis=(1, 2))
        if foreground:
            different = np.linalg.norm(tiles - backgrounds[:, None, None, :], axis=-1) > background_tolerance
            centers = _foreground_colors(tiles, different)
        else:
            centers = np.median(tiles[:, 9:15, 9:15], axis=(1, 2))
        samples = []
        for color in (chess.WHITE, chess.BLACK):
            squares = [s for s, p in pieces.items() if p.color == color]
            if not squares:
                raise VisionError("Servono campioni di entrambi i colori.")
            sample = np.median(centers[squares], axis=0)
            sample[0] = np.quantile(centers[squares,0],luminance_quantile if color else 1-luminance_quantile)
            samples.append(sample)
        model = cls(backgrounds,*samples,background_tolerance,piece_tolerance,max_piece_area,max_corner_fill,
                    luminance_weight,foreground)
        if ((empty is not None and observe(empty, calibration, model))
                or observe(positioned, calibration, model) != colors(pieces)):
            raise VisionError("Campioni incompatibili con la disposizione indicata.")
        return model


def save_profile(path: str | Path, calibration: Calibration, model: ColorModel,
                 *, metadata: dict | None = None) -> None:
    """Scrive un profilo locale geometrico e cromatico con sostituzione atomica."""
    write_json(Path(path), {
        "version": 1,
        "width": calibration.width, "height": calibration.height, "corners": calibration.corners,
        "intrinsics": calibration.intrinsics, "distortion": calibration.distortion,
        "backgrounds": model.backgrounds.tolist(), "white": model.white.tolist(),
        "black": model.black.tolist(), "background_tolerance": model.background_tolerance,
        "piece_tolerance": model.piece_tolerance,
        "max_piece_area": model.max_piece_area, "max_corner_fill": model.max_corner_fill,
        "luminance_weight": model.luminance_weight,
        "foreground": model.foreground,
        **({"live":metadata} if metadata is not None else {}),
    })


def load_profile(path: str | Path) -> tuple[Calibration, ColorModel]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if type(data) is not dict or type(data.get("version")) is not int or data["version"] != 1:
            raise VisionError("Versione profilo sconosciuta.")
        camera = data.get("intrinsics")
        calibration = Calibration(data["width"], data["height"], tuple(tuple(p) for p in data["corners"]),
                                  tuple(map(tuple, camera)) if camera is not None else None,
                                  tuple(data.get("distortion", ())))
        model = ColorModel(np.asarray(data["backgrounds"], dtype=np.float32),
                           np.asarray(data["white"], dtype=np.float32),
                           np.asarray(data["black"], dtype=np.float32),
                           float(data["background_tolerance"]), float(data["piece_tolerance"]),
                           float(data.get("max_piece_area",.78)),float(data.get("max_corner_fill",.22)),
                           float(data.get("luminance_weight",1.)),data.get("foreground",False))
        return calibration, model
    except (KeyError, ValueError, TypeError, OverflowError) as exc:
        raise VisionError(f"Profilo di visione non valido: {exc}") from exc


@lru_cache(maxsize=1)
def _synthetic_model() -> ColorModel:
    demo = chess.Board().piece_map()
    return ColorModel.fit(render_scene({}), render_scene(demo), demo)


@dataclass(frozen=True)
class FrameAssessment:
    pieces: Observation
    uncertain: tuple[int, ...]
    luminance_offset: float
    occluded: tuple[int, ...] = ()
    scores: tuple[float, ...] = ()

    @property
    def confidence(self) -> float:
        """Quota delle caselle che soddisfano i criteri del modello."""
        return 1. - len(self.uncertain)/64

    def require_clear(self) -> Observation:
        if self.uncertain:
            names = ", ".join(chess.square_name(s) for s in self.uncertain[:8])
            raise VisionError(f"Osservazione incerta in {names}. Liberare il campo o ricalibrare.")
        return self.pieces


def assess(frame: Frame, calibration: Calibration | None = None,
           model: ColorModel | None = None, *, rectified: bool = False) -> FrameAssessment:
    """Restituisce anche le caselle ambigue e la correzione di esposizione."""
    if model is None:
        model = _synthetic_model()
    tiles = _tiles(frame, calibration,rectified=rectified)
    edges = np.r_[3:6, TILE-6:TILE-3]
    background = np.median(tiles[:,edges][:,:,edges],axis=(1,2))
    drift = background - model.backgrounds
    matching = np.linalg.norm(drift[:,1:],axis=1) < 7.
    offset = 0.
    if matching.sum() >= 48:
        sample = drift[matching,0]
        median = float(np.median(sample))
        if abs(median) <= 18. and (abs(sample-median) <= 6.).sum() >= 48:
            offset = median
            tiles[...,0] -= offset
    delta = tiles - model.backgrounds[:, None, None, :]
    different = (delta * delta).sum(axis=-1) > model.background_tolerance ** 2
    inner = different[:, 2:-2, 2:-2].mean(axis=(1, 2))
    # I quattro angoli devono ancora mostrare la superficie del piano.
    corner_change = different[:, edges][:, :, edges].mean(axis=(1, 2))
    centers = (_foreground_colors(tiles, different) if model.foreground else
               np.median(tiles[:, 9:15, 9:15], axis=(1, 2)))
    weight = (model.luminance_weight,1.,1.)
    white = np.linalg.norm((centers - model.white)*weight, axis=1)
    black = np.linalg.norm((centers - model.black)*weight, axis=1)
    occupied = ((inner <= model.max_piece_area) & (np.minimum(white, black) <= model.piece_tolerance)
                & (np.abs(white - black) > 5))
    occluded = inner >= model.max_piece_area+.04
    if model.foreground:
        # Un riflesso moderato sul legno cambia soprattutto la luminanza.
        wood_delta = delta[:, 2:-2, 2:-2] * np.float32([.8, 1., 1.])
        wood_change = (np.sum(wood_delta**2, axis=-1) > model.background_tolerance**2).mean(axis=(1, 2))
        reflected_wood = (inner <= .36) & (wood_change <= .10)
        empty = (inner <= .14) | reflected_wood
        occupied &= (inner >= .24) & ~reflected_wood
        empty_change = np.minimum(inner, wood_change)
    else:
        empty = (inner <= .045) & (corner_change <= .08)
        occupied &= (inner >= .12) & (corner_change < model.max_corner_fill)
        occluded |= corner_change >= model.max_corner_fill+.06
        empty_change = inner
    color_fit = np.maximum(0.,1.-np.minimum(white,black)/model.piece_tolerance)
    color_gap = np.minimum(1.,np.abs(white-black)/35.)
    scores = np.where(empty,np.maximum(0.,1.-empty_change/(.24 if model.foreground else .12)),.6*color_fit+.4*color_gap)
    scores[~(empty | occupied)] = 0.
    return FrameAssessment({int(square): bool(white[square] < black[square]) for square in np.flatnonzero(occupied)},
                           tuple(map(int,np.flatnonzero(~(empty | occupied)))),offset,
                           tuple(map(int,np.flatnonzero(occluded))),tuple(map(float,scores)))


def observe(frame: Frame, calibration: Calibration | None = None,
            model: ColorModel | None = None) -> Observation:
    """Una sola casella incerta invalida l'intero fotogramma."""
    return assess(frame,calibration,model).require_clear()


def infer_move(board: chess.Board, observed: Mapping[int, bool],
               promotion: int | None = None) -> chess.Move:
    """Confronta l'intera posizione osservata con ogni successore legale."""
    if any(type(s) is not int or not 0 <= s < 64 or type(c) is not bool
           for s, c in observed.items()):
        raise VisionError("Osservazione con caselle o colori non validi.")
    if colors(board.piece_map()) == observed:
        raise VisionError("Nessuna mossa osservata.")
    matches = []
    trial = board.copy(stack=False)
    for move in list(trial.legal_moves):
        if promotion is not None and move.promotion != promotion:
            continue
        trial.push(move)
        if colors(trial.piece_map()) == observed:
            matches.append(move)
        trial.pop()
    if not matches:
        raise VisionError("Il fotogramma non corrisponde a una mossa legale.")
    if len(matches) != 1:
        raise AmbiguousMove(matches)
    return matches[0]


@dataclass(frozen=True)
class CameraOptions:
    width: int = 0
    height: int = 0
    fps: float = 0.
    rotation: int = 0
    roi: tuple[int, int, int, int] | None = None
    exposure: float | None = None
    brightness: float | None = None
    focus: float | None = None
    backend: int = cv2.CAP_ANY

    def __post_init__(self) -> None:
        if (type(self.width) is not int or type(self.height) is not int or
                not 0 <= self.width <= 7680 or not 0 <= self.height <= 4320 or
                not 0 <= self.fps <= 240 or self.rotation not in (0, 90, 180, 270)):
            raise VisionError("Risoluzione, frequenza o rotazione della sorgente non valida.")
        if self.roi is not None and (len(self.roi) != 4 or any(type(v) is not int for v in self.roi)
                                     or min(self.roi[:2]) < 0 or min(self.roi[2:]) < 32):
            raise VisionError("Area di interesse non valida.")
        if any(v is not None and not np.isfinite(v) for v in (self.exposure,self.brightness,self.focus)):
            raise VisionError("Esposizione, luminosità o messa a fuoco non valida.")
        if type(self.backend) is not int or self.backend not in (cv2.CAP_ANY, cv2.CAP_DSHOW, cv2.CAP_MSMF):
            raise VisionError("Backend video non valido.")

    def apply(self, image: Frame) -> Frame:
        _validate_frame(image)
        if self.rotation:
            image = np.ascontiguousarray(np.rot90(image, -(self.rotation // 90)))
        if self.roi is not None:
            x,y,w,h = self.roi
            if x+w > image.shape[1] or y+h > image.shape[0]:
                raise VisionError("Area di interesse fuori dal fotogramma.")
            image = image[y:y+h,x:x+w].copy()
        return image


class ImageSequence:
    """Sequenza locale in ordine esplicito, senza riuso di fotogrammi persi."""
    def __init__(self, paths: Sequence[Path], options: CameraOptions | None = None) -> None:
        if not paths:
            raise VisionError("Selezionare almeno un'immagine.")
        self._paths = iter(paths)
        self._options = options or CameraOptions()

    def read(self) -> Frame:
        path = next(self._paths,None)
        if path is None:
            raise VisionError("Sequenza di immagini terminata.")
        try:
            image = cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR)
        except (OSError,cv2.error) as exc:
            raise VisionError(f"Immagine illeggibile: {path.name}.") from exc
        return self._options.apply(image)

    def close(self) -> None:
        self._paths = iter(())


class FrameSource(Protocol):
    def read(self) -> Frame: ...
    def close(self) -> None: ...


class SyntheticCamera:
    def __init__(self, pieces: Callable[[], Mapping[int, chess.Piece]]) -> None:
        self._pieces = pieces
        self._closed = False

    def read(self) -> Frame:
        if self._closed:
            raise VisionError("Sorgente video chiusa.")
        return render_scene(self._pieces())

    def close(self) -> None:
        self._closed = True


class VideoCamera:
    """Video locale o webcam aperta soltanto dopo consenso esplicito."""

    def __init__(self, capture: cv2.VideoCapture, options: CameraOptions | None = None,
                 *, configure: bool = False) -> None:
        self._capture = capture
        self.options = options or CameraOptions()
        self.backend = ""
        self.unsupported: tuple[str, ...] = ()
        if not capture.isOpened():
            self.close()
            raise VisionError("Impossibile aprire la sorgente video.")
        if configure:
            requests = ((cv2.CAP_PROP_FRAME_WIDTH,self.options.width or None,"larghezza"),
                        (cv2.CAP_PROP_FRAME_HEIGHT,self.options.height or None,"altezza"),
                        (cv2.CAP_PROP_FPS,self.options.fps or None,"frequenza"),
                        (cv2.CAP_PROP_EXPOSURE,self.options.exposure,"esposizione"),
                        (cv2.CAP_PROP_BRIGHTNESS,self.options.brightness,"luminosità"),
                        (cv2.CAP_PROP_AUTOFOCUS,0 if self.options.focus is not None else None,"autofocus"),
                        (cv2.CAP_PROP_FOCUS,self.options.focus,"messa a fuoco"))
            self.unsupported = tuple(label for prop,value,label in requests
                                     if value is not None and not capture.set(prop,value))

    @classmethod
    def from_file(cls, path: str | Path, options: CameraOptions | None = None) -> VideoCamera:
        path = Path(path)
        if not path.is_file():
            raise VisionError("File video locale inesistente.")
        return cls(cv2.VideoCapture(str(path)),options)

    @classmethod
    def from_device(cls, index: int, *, authorized: bool = False,
                    options: CameraOptions | None = None) -> VideoCamera:
        if authorized is not True:
            raise PermissionError("Per aprire la webcam serve autorizzazione esplicita.")
        if type(index) is not int or index < 0:
            raise VisionError("Indice della webcam non valido.")
        selected = options or CameraOptions()
        backends = ((cv2.CAP_DSHOW,cv2.CAP_MSMF) if sys.platform == "win32" and not selected.backend
                    else (selected.backend,))
        for backend in backends:
            capture = cv2.VideoCapture(index,backend)
            try:
                if capture.isOpened():
                    camera = cls(capture,options,configure=True)
                    camera.backend = capture.getBackendName()
                    return camera
            except Exception:
                capture.release()
                raise
            capture.release()
        raise VisionError(f"Webcam {index} non apribile. Controlla collegamento, accesso alla webcam "
                          "per le app desktop in Windows e altri programmi che la usano.")

    def read(self) -> Frame:
        ok, frame = self._capture.read()
        if not ok:
            raise VisionError("Fotogramma assente: fine video o sorgente scollegata.")
        return self.options.apply(frame)

    def close(self) -> None:
        self._capture.release()


class StableObserver:
    """Accetta una posizione solo dopo osservazioni valide consecutive identiche."""

    def __init__(self, required: int = 3) -> None:
        if type(required) is not int or required < 1:
            raise VisionError("Numero di fotogrammi richiesti non valido.")
        self.required = required
        self.reset()

    def reset(self) -> None:
        self._previous: Observation | None = None
        self._count = 0

    def update(self, observation: Mapping[int, bool]) -> bool:
        if observation != self._previous:
            self._previous = dict(observation)
            self._count = 0
        self._count += 1
        return self._count >= self.required


def read_stable(camera: FrameSource, calibration: Calibration | None = None,
                model: ColorModel | None = None, *, required: int = 3,
                max_frames: int = 12) -> Observation:
    """Lettura limitata, con azzeramento della sequenza durante occlusioni."""
    observer = StableObserver(required)
    if max_frames < required:
        raise VisionError("Budget dei fotogrammi insufficiente.")
    for _ in range(max_frames):
        frame = camera.read()
        try:
            observation = observe(frame, calibration, model)
        except VisionError:
            observer.reset()
            continue
        if observer.update(observation):
            return observation
    raise VisionError("Scacchiera instabile o coperta: acquisizione da ripetere.")
