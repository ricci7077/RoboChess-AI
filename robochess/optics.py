"""Qualità, stabilità, riconoscimento dei tipi e verifica dei vassoi da pixel."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from time import perf_counter
from typing import TYPE_CHECKING

import chess
import cv2
import numpy as np

from .vision import (Calibration, ColorModel, Frame, FrameAssessment, Observation,
                     VisionError, _tiles, _validate_frame, assess)

if TYPE_CHECKING:
    from .neural_vision import Detection


def _template(tiles: np.ndarray, backgrounds: np.ndarray) -> np.ndarray:
    """Descrittori dei contorni e dei rilievi rispetto al legno locale."""
    delta = tiles[:, 4:-4, 4:-4] - backgrounds[:,None,None,:]
    contrast = np.minimum(np.linalg.norm(delta, axis=-1), 110.) / 110.
    values = np.stack((contrast, tiles[:,4:-4,4:-4,0]/255.),axis=-1)
    return values.reshape(-1,8,2,8,2,2).mean(axis=(2,4)).reshape(-1,128)


@dataclass(frozen=True)
class TypeModel:
    samples: np.ndarray
    colors: np.ndarray
    labels: np.ndarray

    def __post_init__(self) -> None:
        count = len(self.samples) if self.samples.ndim == 2 else 0
        if (count == 0 or self.samples.shape != (count,128)
                or self.colors.shape != (count,) or self.labels.shape != (count,)
                or self.colors.dtype.kind != "b" or self.labels.dtype.kind not in "iu"
                or not np.isfinite(self.samples).all() or np.any(self.samples < 0) or np.any(self.samples > 1)
                or np.any(self.labels < 1) or np.any(self.labels > 6)):
            raise VisionError("Descrittori dei pezzi non validi.")

    @classmethod
    def fit(cls, samples: Sequence[tuple[Frame, Mapping[int, chess.Piece]]],
            calibration: Calibration, model: ColorModel) -> TypeModel:
        features, shades, kinds = [], [], []
        for image, pieces in samples:
            vector = _template(_tiles(image,calibration),model.backgrounds)
            for square,piece in pieces.items():
                features.append(vector[square])
                shades.append(piece.color)
                kinds.append(piece.piece_type)
        if not features:
            raise VisionError("Servono esempi etichettati per il riconoscimento del tipo.")
        return cls(np.stack(features),np.asarray(shades),np.asarray(kinds))

    def identify(self, frame: Frame, calibration: Calibration, model: ColorModel,
                 occupied: Observation, margin: float = .018) -> dict[int,int]:
        return self.identify_rectified(calibration.rectify(frame),model,occupied,margin)

    def identify_rectified(self, frame: Frame, model: ColorModel, occupied: Observation,
                           margin: float = .018) -> dict[int,int]:
        vectors = _template(_tiles(frame,None,rectified=True),model.backgrounds)
        result = {}
        for square,color in occupied.items():
            mask = self.colors == color
            classes = self.labels[mask]
            distances = np.abs(self.samples[mask] - vectors[square]).mean(axis=1)
            scores = sorted((float(distances[classes == kind].min()),int(kind))
                            for kind in np.unique(classes))
            if len(scores) >= 2 and scores[0][0] <= .09 and scores[1][0]-scores[0][0] >= margin:
                result[square] = scores[0][1]
        return result


@dataclass(frozen=True)
class OpticalReading:
    rectified: Frame
    assessment: FrameAssessment
    types: dict[int,int]
    elapsed_ms: float
    sharpness: float
    detections: tuple[Detection, ...] = ()
    model_name: str = ""
    neural_support: tuple[int, ...] = ()
    rectified_calibration: Calibration | None = None
    pixel_guarded: bool = False
    weak_neural_colors: Observation | None = None
    motion_detections: tuple[int, ...] = ()


def changed_pixel_fractions(previous: Frame, current: Frame, squares: list[int]) -> np.ndarray:
    before = _tiles(previous, None, rectified=True)[squares, 3:-3, 3:-3]
    after = _tiles(current, None, rectified=True)[squares, 3:-3, 3:-3]
    return (np.sum((after-before)**2, axis=-1) > 18**2).mean(axis=(1, 2))


def keep_unchanged_squares(reading: OpticalReading, previous: Frame, confirmed: Observation) -> OpticalReading:
    """Conserva la lettura nota solo dove i pixel della casella incerta sono rimasti stabili."""
    sample = reading.assessment
    if not sample.uncertain or sample.occluded or previous.shape != reading.rectified.shape:
        return reading
    uncertain = list(sample.uncertain)
    changed = changed_pixel_fractions(previous, reading.rectified, uncertain)
    unchanged = {square for square, fraction in zip(uncertain, changed) if fraction <= .08}
    if not unchanged:
        return reading
    pieces = sample.pieces | {square: confirmed[square] for square in unchanged if square in confirmed}
    remaining = tuple(square for square in uncertain if square not in unchanged)
    scores = tuple(.6 if square in unchanged else score for square, score in enumerate(sample.scores))
    return replace(reading, assessment=replace(sample, pieces=pieces, uncertain=remaining, scores=scores))


def guard_neural_changes(reading: OpticalReading, previous: Frame, confirmed: Mapping[int, chess.Piece]) -> OpticalReading:
    """Richiede variazioni visibili per cambiare una casella già verificata."""
    sample = reading.assessment
    if sample.occluded or previous.shape != reading.rectified.shape or len(sample.scores) != 64:
        return reading
    changed = changed_pixel_fractions(previous, reading.rectified, list(chess.SQUARES))
    broadly_changed = np.flatnonzero(changed >= .32).tolist()
    if len(broadly_changed) >= 10:
        return replace(reading, assessment=replace(sample, occluded=tuple(broadly_changed),
                                                    uncertain=tuple(sorted(set(broadly_changed) | set(sample.uncertain)))))
    occupied, kinds = sample.pieces.copy(), reading.types.copy()
    uncertain, scores = set(sample.uncertain), list(sample.scores)
    for square, fraction in enumerate(changed):
        piece = confirmed.get(square)
        color, kind = (piece.color, piece.piece_type) if piece else (None, None)
        if (square not in uncertain and occupied.get(square) == color and kinds.get(square) == kind):
            continue
        if fraction <= .08:
            if piece is None:
                occupied.pop(square, None)
                kinds.pop(square, None)
            else:
                occupied[square], kinds[square] = color, kind
            uncertain.discard(square)
            scores[square] = .60
        elif fraction < .16 and occupied.get(square) != color:
            uncertain.add(square)
    return replace(reading, types=kinds, pixel_guarded=True,
                   assessment=replace(sample, pieces=occupied, scores=tuple(scores), uncertain=tuple(sorted(uncertain))))


def reveals_wood_at_source(reading: OpticalReading, previous: Frame, model: ColorModel,
                           source: int, target: int) -> bool:
    """Verifica un cambiamento ai due estremi e il ritorno del legno alla partenza."""
    squares = [source, target]
    before = _tiles(previous, None, rectified=True)[squares, 5:-5, 5:-5]
    current = _tiles(reading.rectified, None, rectified=True)[squares, 5:-5, 5:-5]
    changed = (np.sum((current-before)**2, axis=-1) > 18**2).mean(axis=(1, 2))
    if np.any(changed < .25):
        return False
    wood = model.backgrounds[source]
    # Il riflesso del legno varia più in luminosità che in cromaticità.
    weight = np.float32([.5, 1., 1.])
    threshold = min(18., model.background_tolerance + 2.)
    before_fit = (np.linalg.norm((before[0]-wood)*weight, axis=-1) <= threshold).mean()
    current_fit = (np.linalg.norm((current[0]-wood)*weight, axis=-1) <= threshold).mean()
    return bool(current_fit >= .80 and current_fit - before_fit >= .25)


@dataclass(frozen=True)
class Optics:
    calibration: Calibration
    model: ColorModel
    type_model: TypeModel | None = None

    def reread_aligned(self, frame: Frame, reading: OpticalReading, reference: Frame) -> OpticalReading | None:
        """Compensa un piccolo spostamento rispetto all'ultima posizione confermata."""
        if (self.calibration.intrinsics is not None or reference.shape != reading.rectified.shape
                or reading.assessment.occluded):
            return None
        before = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        current = cv2.cvtColor(reading.rectified, cv2.COLOR_BGR2GRAY)
        height, width = before.shape
        perimeter = np.float32([[(0, 0), (width-1, 0), (width-1, height-1), (0, height-1)]])
        try:
            criteria = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 25, .0001)
            correlation, shift = cv2.findTransformECC(before, current, np.eye(2, 3, dtype=np.float32),
                                                      cv2.MOTION_AFFINE, criteria)
            adjusted = cv2.transform(perimeter, shift)
            displacement = np.linalg.norm(adjusted - perimeter, axis=2)
            if not (correlation >= .94 and displacement.max() <= width/20):
                return None
            unwarp = cv2.getPerspectiveTransform(perimeter[0], np.float32(self.calibration.corners))
            corners = cv2.perspectiveTransform(adjusted, unwarp)[0]
            calibration = Calibration.from_corners(frame, corners.tolist())
        except (cv2.error, VisionError):
            return None
        corrected = replace(self, calibration=calibration).read(frame)
        return replace(corrected, rectified_calibration=calibration)

    def read(self, frame: Frame) -> OpticalReading:
        start = perf_counter()
        rectified = self.calibration.rectify(frame)
        reading = assess(rectified,model=self.model, rectified=True)
        identified = (self.type_model.identify_rectified(rectified,self.model,reading.pieces)
                      if self.type_model else {})
        gray = cv2.cvtColor(rectified,cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray,cv2.CV_32F).var())
        return OpticalReading(rectified,reading,identified,(perf_counter()-start)*1000,sharpness)


class OpticalState(StrEnum):
    OCCLUDED = "Campo coperto"
    UNCERTAIN = "Caselle incerte"
    BLURRED = "Immagine sfocata"
    MOTION = "Movimento nell’inquadratura"
    SETTLING = "Posizione in stabilizzazione"
    STABLE = "Posizione stabile"


@dataclass(frozen=True)
class StabilitySettings:
    frames: int = 3
    seconds: float = .25
    min_sharpness: float = 25.
    motion_fraction: float = .09

    def __post_init__(self) -> None:
        if (type(self.frames) is not int or not 2 <= self.frames <= 60 or
                not 0 <= self.seconds <= 10 or not 0 <= self.min_sharpness <= 10000 or
                not .01 <= self.motion_fraction <= .9):
            raise VisionError("Impostazioni di stabilizzazione non valide.")


class OpticalStability:
    def __init__(self, settings: StabilitySettings | None = None, *, max_gap: float = 2.) -> None:
        self.settings = settings or StabilitySettings()
        self.max_gap = max_gap
        self.reset()

    def reset(self) -> None:
        self.previous: Observation | None = None
        self.neural_signature: tuple[tuple[int, int | None], ...] = ()
        self.gray: np.ndarray | None = None
        self.count = 0
        self.since = 0.
        self.last_time: float | None = None

    def update(self, reading: OpticalReading, now: float) -> OpticalState:
        if not np.isfinite(now):
            raise VisionError("Istante del fotogramma non valido.")
        if self.last_time is not None and now <= self.last_time:
            self.reset()
            raise VisionError("Fotogramma ripetuto o con orario incoerente.")
        if self.last_time is not None and now-self.last_time > self.max_gap:
            self.reset()
        self.last_time = now
        sample = reading.assessment
        gray = cv2.cvtColor(reading.rectified,cv2.COLOR_BGR2GRAY)
        moved = (self.gray is not None and
                 np.count_nonzero(cv2.absdiff(self.gray,gray) > 28)/gray.size >= self.settings.motion_fraction)
        self.gray = gray
        condition = None
        if sample.occluded:
            condition = OpticalState.OCCLUDED
        elif reading.sharpness < self.settings.min_sharpness:
            condition = OpticalState.BLURRED
        elif sample.uncertain:
            condition = OpticalState.UNCERTAIN
        elif moved:
            condition = OpticalState.MOTION
        if condition is not None:
            self.previous = None
            self.count = 0
            return condition
        signature = tuple((square, reading.types.get(square)) for square in reading.neural_support)
        if sample.pieces != self.previous or signature != self.neural_signature:
            self.previous = sample.pieces.copy()
            self.neural_signature = signature
            self.count = 0
            self.since = now
        self.count += 1
        if self.count >= self.settings.frames and now-self.since >= self.settings.seconds:
            return OpticalState.STABLE
        return OpticalState.SETTLING


@dataclass(frozen=True)
class SlotSample:
    center: tuple[float,float]
    radius: float


class SlotState(StrEnum):
    EMPTY = "Libero"
    WHITE = "Bianco"
    BLACK = "Nero"
    UNKNOWN = "Incerto"
    OFFSCREEN = "Fuori inquadratura"


def _slot_pixels(frame: Frame, sample: SlotSample) -> np.ndarray | None:
    x,y = map(round,sample.center)
    radius = round(sample.radius)
    if radius < 4 or x-radius < 0 or y-radius < 0 or x+radius >= frame.shape[1] or y+radius >= frame.shape[0]:
        return None
    coords = np.arange(-radius,radius+1)
    disk = coords[:,None]**2+coords**2 <= radius**2
    return frame[y-radius:y+radius+1,x-radius:x+radius+1][disk]


@dataclass(frozen=True)
class TrayOptics:
    samples: Mapping[str,SlotSample]
    empty: Mapping[str,tuple[float, ...]]
    white: np.ndarray
    black: np.ndarray
    shape: tuple[int,int]
    luminance_weight: float

    @classmethod
    def fit(cls, frame: Frame, slots: Mapping[str,SlotSample], model: ColorModel) -> TrayOptics:
        _validate_frame(frame)
        lab = cv2.cvtColor(frame,cv2.COLOR_BGR2LAB)
        empty = {}
        for site,sample in slots.items():
            pixels = _slot_pixels(lab,sample)
            if pixels is not None:
                empty[site] = tuple(np.median(pixels,axis=0))
        return cls(dict(slots),empty,model.white,model.black,frame.shape[:2],model.luminance_weight)

    def read(self, frame: Frame) -> dict[str,SlotState]:
        _validate_frame(frame)
        if frame.shape[:2] != self.shape:
            raise VisionError("Risoluzione dei vassoi diversa da quella calibrata.")
        lab = cv2.cvtColor(frame,cv2.COLOR_BGR2LAB)
        reading = {}
        for site,sample in self.samples.items():
            pixels = _slot_pixels(lab,sample)
            background = self.empty.get(site)
            if pixels is None or background is None:
                reading[site] = SlotState.OFFSCREEN
                continue
            changed = np.linalg.norm(pixels - background,axis=1) > 19
            if changed.mean() < .18:
                reading[site] = SlotState.EMPTY
                continue
            foreground = np.median(pixels[changed],axis=0)
            weight = (self.luminance_weight,1.,1.)
            dw,db = (np.linalg.norm((foreground-reference)*weight) for reference in (self.white,self.black))
            reading[site] = (SlotState.UNKNOWN if min(dw,db)>38 or abs(dw-db)<9
                             else SlotState.WHITE if dw<db else SlotState.BLACK)
        return reading

    def differences(self, frame: Frame, expected: Mapping[str,chess.Piece]) -> tuple[str,...]:
        return tuple(site for site,obs in self.read(frame).items()
                     if obs is not (SlotState.WHITE if site in expected and expected[site].color else
                                    SlotState.BLACK if site in expected else SlotState.EMPTY))
