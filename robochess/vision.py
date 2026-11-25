"""Visione locale della scacchiera. I fotogrammi usano il formato BGR di OpenCV."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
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

    @classmethod
    def from_corners(cls, frame: Frame, corners: Sequence[Point]) -> Calibration:
        _validate_frame(frame)
        return cls(frame.shape[1], frame.shape[0], tuple(tuple(p) for p in corners))

    @classmethod
    def detect(cls, frame: Frame) -> Calibration:
        """Calibra sulla griglia vuota con a8 in alto a sinistra e file verticali."""
        _validate_frame(frame)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCornersSB(gray, (7, 7))
        if not found:
            raise VisionError("Griglia 7×7 non rilevata. Usare i quattro vertici manuali.")
        grid = np.float32([(col, row) for row in range(1, 8) for col in range(1, 8)])
        transform, _ = cv2.findHomography(grid, corners.reshape(-1, 2))
        if transform is None:
            raise VisionError("Impossibile stimare il piano della scacchiera.")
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
        matrix = cv2.getPerspectiveTransform(np.float32(self.corners), _target(RECTIFIED))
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


def _tiles(frame: Frame, calibration: Calibration | None) -> NDArray[np.float32]:
    _validate_frame(frame)
    if calibration is None:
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


@dataclass(frozen=True)
class ColorModel:
    """Campioni Lab a 8 bit del piano vuoto e dei pezzi dei due colori."""

    backgrounds: NDArray[np.float32]
    white: NDArray[np.float32]
    black: NDArray[np.float32]
    background_tolerance: float = 12.0
    piece_tolerance: float = 25.0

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

    @classmethod
    def fit(cls, empty: Frame, positioned: Frame, pieces: Mapping[int, chess.Piece],
            calibration: Calibration | None = None, *, background_tolerance: float = 12,
            piece_tolerance: float = 25) -> ColorModel:
        """Usare due immagini dello stesso banco con esposizione e fuoco fissi."""
        empty_tiles = _tiles(empty, calibration)
        backgrounds = np.median(empty_tiles[:, 3:-3, 3:-3], axis=(1, 2))
        centers = np.median(_tiles(positioned, calibration)[:, 9:15, 9:15], axis=(1, 2))
        samples = []
        for color in (chess.WHITE, chess.BLACK):
            squares = [s for s, p in pieces.items() if p.color == color]
            if not squares:
                raise VisionError("Servono campioni di entrambi i colori.")
            samples.append(np.median(centers[squares], axis=0))
        model = cls(backgrounds, *samples, background_tolerance, piece_tolerance)
        if observe(empty, calibration, model) or observe(positioned, calibration, model) != colors(pieces):
            raise VisionError("Campioni incompatibili con la disposizione indicata.")
        return model


def save_profile(path: str | Path, calibration: Calibration, model: ColorModel) -> None:
    """Scrive un profilo locale geometrico e cromatico con sostituzione atomica."""
    write_json(Path(path), {
        "version": 1,
        "width": calibration.width, "height": calibration.height, "corners": calibration.corners,
        "backgrounds": model.backgrounds.tolist(), "white": model.white.tolist(),
        "black": model.black.tolist(), "background_tolerance": model.background_tolerance,
        "piece_tolerance": model.piece_tolerance,
    })


def load_profile(path: str | Path) -> tuple[Calibration, ColorModel]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if type(data) is not dict or type(data.get("version")) is not int or data["version"] != 1:
            raise VisionError("Versione profilo sconosciuta.")
        calibration = Calibration(data["width"], data["height"], tuple(tuple(p) for p in data["corners"]))
        model = ColorModel(np.asarray(data["backgrounds"], dtype=np.float32),
                           np.asarray(data["white"], dtype=np.float32),
                           np.asarray(data["black"], dtype=np.float32),
                           float(data["background_tolerance"]), float(data["piece_tolerance"]))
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
           model: ColorModel | None = None) -> FrameAssessment:
    """Restituisce anche le caselle ambigue e la correzione di esposizione."""
    if model is None:
        model = _synthetic_model()
    tiles = _tiles(frame, calibration)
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
    centers = np.median(tiles[:, 9:15, 9:15], axis=(1, 2))
    white = np.linalg.norm(centers - model.white, axis=1)
    black = np.linalg.norm(centers - model.black, axis=1)
    empty = (inner <= 0.045) & (corner_change <= 0.08)
    occupied = ((inner >= 0.12) & (inner <= 0.78) & (corner_change < 0.22)
                & (np.minimum(white, black) <= model.piece_tolerance)
                & (np.abs(white - black) > 5))
    return FrameAssessment({int(square): bool(white[square] < black[square]) for square in np.flatnonzero(occupied)},
                           tuple(map(int,np.flatnonzero(~(empty | occupied)))),offset)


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

    def __init__(self, capture: cv2.VideoCapture) -> None:
        self._capture = capture
        if not capture.isOpened():
            self.close()
            raise VisionError("Impossibile aprire la sorgente video.")

    @classmethod
    def from_file(cls, path: str | Path) -> VideoCamera:
        path = Path(path)
        if not path.is_file():
            raise VisionError("File video locale inesistente.")
        return cls(cv2.VideoCapture(str(path)))

    @classmethod
    def from_device(cls, index: int, *, authorized: bool = False) -> VideoCamera:
        if authorized is not True:
            raise PermissionError("Per aprire la webcam serve autorizzazione esplicita.")
        if type(index) is not int or index < 0:
            raise VisionError("Indice della webcam non valido.")
        return cls(cv2.VideoCapture(index))

    def read(self) -> Frame:
        ok, frame = self._capture.read()
        if not ok:
            raise VisionError("Fotogramma assente: fine video o sorgente scollegata.")
        _validate_frame(frame)
        return frame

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
