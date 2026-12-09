"""Inferenza ONNX locale e associazione dei rilevamenti alle caselle."""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import perf_counter

import chess
import cv2
import numpy as np

from .live_vision import (_ordered, detect_starting_board, grid_alignment, light_home_corner,
                          refine_grid_vertices, starting_optics)
from .optics import OpticalReading, Optics, changed_pixel_fractions, guard_neural_changes
from .vision import Calibration, ColorModel, Frame, FrameAssessment, VisionError, _tiles, _validate_frame, colors

SQUARE_CLASSES = ".PNBRQKpnbrqk"
SQUARE_SIZE = 48


def square_images(frame: Frame, calibration: Calibration) -> np.ndarray:
    """64 ritagli RGB in ordine python-chess, con rettifica prima del ritaglio."""
    _validate_frame(frame)
    if frame.shape[:2] != (calibration.height, calibration.width):
        raise VisionError("La geometria non corrisponde alla risoluzione del fotogramma.")
    corners = np.float32(calibration.corners)
    if calibration.intrinsics is not None:
        matrix, distortion = map(np.asarray, (calibration.intrinsics, calibration.distortion))
        frame = cv2.undistort(frame, matrix, distortion)
        corners = cv2.undistortPoints(corners[None], matrix, distortion, P=matrix).reshape(4, 2)
    size = 8*SQUARE_SIZE
    limit = size-1
    transform = cv2.getPerspectiveTransform(corners, np.float32([(0, 0), (limit, 0), (limit, limit), (0, limit)]))
    board = cv2.warpPerspective(frame, transform, (size, size))
    tiles = board.reshape(8, SQUARE_SIZE, 8, SQUARE_SIZE, 3).transpose(0, 2, 1, 3, 4)
    return np.ascontiguousarray(tiles[::-1, :, :, :, ::-1].reshape(64, SQUARE_SIZE, SQUARE_SIZE, 3))


@dataclass(frozen=True)
class Detection:
    piece: chess.Piece
    confidence: float
    box: tuple[float, float, float, float]
    square: int | None


@dataclass(frozen=True)
class DetectorSpec:
    name: str
    digest: str
    classes: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(self.classes) != 12 or set(self.classes) != set("PNBRQKpnbrqk"):
            raise VisionError("Il modello deve dichiarare tutte le 12 classi dei pezzi.")


LE_YOLO = DetectorSpec("ChessCam LeYOLO",
                       "ec3397bbe535781c093d75e9643ebdda0f39216665d6d985af845cbd1a919cb6",
                       tuple("bknpqrBKNPQR"))


def square_at_base(calibration: Calibration, x: float, y: float) -> int | None:
    point = np.float32([[[x, y]]])
    corners = np.float32(calibration.corners)
    if calibration.intrinsics is not None:
        matrix = np.asarray(calibration.intrinsics)
        distortion = np.asarray(calibration.distortion)
        point = cv2.undistortPoints(point, matrix, distortion, P=matrix)
        corners = cv2.undistortPoints(corners[None], matrix, distortion, P=matrix).reshape(4, 2)
    board = np.float32([(0, 0), (8, 0), (8, 8), (0, 8)])
    transform = cv2.getPerspectiveTransform(corners, board)
    file, row = cv2.perspectiveTransform(point, transform)[0, 0]
    if not (0 <= file < 8 and 0 <= row < 8):
        return None
    return chess.square(int(file), 7-int(row))


class OnnxPieceDetector:
    """Adatta un esportatore YOLO a 12 classi con output in formato canali × proposte."""

    def __init__(self, path: Path, spec: DetectorSpec) -> None:
        try:
            import onnxruntime as runtime
        except ImportError as exc:
            raise VisionError("ONNX Runtime non disponibile.") from exc
        start = perf_counter()
        weights = path.read_bytes()
        if sha256(weights).hexdigest() != spec.digest:
            raise VisionError(f"SHA-256 inatteso per {spec.name}.")
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = runtime.InferenceSession(weights, sess_options=options, providers=["CPUExecutionProvider"])
        inputs, outputs = self.session.get_inputs(), self.session.get_outputs()
        if (len(inputs) != 1 or len(outputs) != 1 or len(inputs[0].shape) != 4
                or inputs[0].shape[:2] != [1, 3] or outputs[0].shape[:2] != [1, 16]):
            raise VisionError(f"Formato ONNX inatteso per {spec.name}.")
        self.input = inputs[0].name
        self.height, self.width = inputs[0].shape[2:]
        if (any(type(size) is not int or not 32 <= size <= 1536 for size in (self.height, self.width))
                or inputs[0].type not in ("tensor(float16)", "tensor(float)")):
            raise VisionError(f"Formato di ingresso inatteso per {spec.name}.")
        self.dtype = np.float16 if inputs[0].type == "tensor(float16)" else np.float32
        self.spec = spec
        self.load_seconds = perf_counter()-start

    def detect(self, frame: Frame, calibration: Calibration, *, confidence: float = .25) -> tuple[Detection, ...]:
        _validate_frame(frame)
        height, width = frame.shape[:2]
        scale = min(self.width/width, self.height/height)
        shape = round(width*scale), round(height*scale)
        left, top = (self.width-shape[0])//2, (self.height-shape[1])//2
        resized = cv2.resize(frame, shape)
        canvas = np.full((self.height, self.width, 3), 114, dtype=np.uint8)
        canvas[top:top+shape[1], left:left+shape[0]] = resized
        tensor = np.ascontiguousarray(canvas[:, :, ::-1].transpose(2, 0, 1)[None], dtype=self.dtype)
        tensor /= 255
        output = self.session.run(None, {self.input: tensor})[0][0].T.astype(np.float32)
        class_ids = output[:, 4:].argmax(axis=1)
        scores = output[np.arange(len(output)), 4+class_ids]
        selected = np.flatnonzero((scores >= confidence) & np.isfinite(output).all(axis=1)
                                  & (output[:, 2:4] > 0).all(axis=1))
        centers, sizes = output[selected, :2], output[selected, 2:4]
        offset = np.float32([left, top])
        origins = (centers-sizes/2-offset)/scale
        boxes = np.column_stack((origins, sizes/scale))
        kept = cv2.dnn.NMSBoxes(boxes.tolist(), scores[selected].tolist(), confidence, .45)
        detections = []
        for local in np.asarray(kept).reshape(-1):
            index = selected[local]
            x, y, w, h = map(float, boxes[local])
            base = square_at_base(calibration, x+w/2, y+.91*h)
            piece = chess.Piece.from_symbol(self.spec.classes[class_ids[index]])
            detections.append(Detection(piece, float(scores[index]), (x, y, x+w, y+h), base))
        return tuple(detections)

    def detect_board(self, frame: Frame, calibration: Calibration, *, confidence: float = .25) -> tuple[Detection, ...]:
        if calibration.intrinsics is not None:
            return self.detect(frame, calibration, confidence=confidence)
        corners = np.asarray(calibration.corners)
        low, high = corners.min(axis=0), corners.max(axis=0)
        margin = (high-low)*.15
        left, top = np.maximum(0, np.floor(low-margin).astype(int))
        right, bottom = np.minimum([frame.shape[1], frame.shape[0]], np.ceil(high+margin).astype(int)+1)
        crop = frame[top:bottom, left:right]
        geometry = Calibration.from_corners(crop, (corners - [left, top]).tolist())
        return tuple(replace(item, box=(item.box[0]+left, item.box[1]+top, item.box[2]+left, item.box[3]+top))
                     for item in self.detect(crop, geometry, confidence=confidence))


def _probabilities(logits: np.ndarray) -> np.ndarray:
    weights = np.exp(logits - logits.max(axis=1, keepdims=True))
    return weights / weights.sum(axis=1, keepdims=True)


class ChessQLiteClassifier:
    """Classificatore della posizione completa ChessQ Lite V6, per valutazione locale."""

    classes = SQUARE_CLASSES
    filename = "cq-vit-s-644-v6-seed1-onnx-int8-r1.onnx"
    digest = "b5469a816bbc0c0574c4c02da6aff95286b1e3c90cb233e4e3d8750e1eed6e51"
    size = 644

    def __init__(self, path: Path) -> None:
        try:
            import onnxruntime as runtime
        except ImportError as exc:
            raise VisionError("ONNX Runtime non disponibile.") from exc
        start = perf_counter()
        weights = path.read_bytes()
        if sha256(weights).hexdigest() != self.digest:
            raise VisionError("SHA-256 inatteso per ChessQ Lite V6.")
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = runtime.InferenceSession(weights, sess_options=options, providers=["CPUExecutionProvider"])
        inputs = self.session.get_inputs()
        outputs = {output.name: output.shape for output in self.session.get_outputs()}
        if (len(inputs) != 1 or inputs[0].shape[-3:] != [3, self.size, self.size]
                or inputs[0].type != "tensor(float)" or outputs.get("logits", [None])[-2:] != [64, 13]):
            raise VisionError("Formato ONNX inatteso per ChessQ Lite V6.")
        self.input = inputs[0].name
        self.load_seconds = perf_counter()-start

    def classify(self, frame: Frame) -> np.ndarray:
        _validate_frame(frame)
        interpolation = cv2.INTER_AREA if min(frame.shape[:2]) > self.size else cv2.INTER_LINEAR
        square = cv2.resize(frame, (self.size, self.size), interpolation=interpolation)
        rgb = square[:, :, ::-1].astype(np.float32) / 255.
        rgb -= np.float32([.485, .456, .406])
        rgb /= np.float32([.229, .224, .225])
        tensor = np.ascontiguousarray(rgb.transpose(2, 0, 1)[None])
        logits = self.session.run(["logits"], {self.input: tensor})[0]
        if logits.shape != (1, 64, 13) or not np.isfinite(logits).all():
            raise VisionError("Uscita ONNX inattesa per ChessQ Lite V6.")
        scores = _probabilities(logits[0])
        return scores.reshape(8, 8, 13)[::-1].reshape(64, 13).copy()


class ChessCamMobileClassifier:
    """MobileNetV4 v2 per leggere la posizione e proporre la geometria della scacchiera."""

    classes = SQUARE_CLASSES
    filename = "chessq-chesscam-mnv4m-320-v2-fp16.tflite"
    digest = "a878e9c60a660fa68f5b00ccb6cd22cbbf91a0421448d0647bbce0d6e40f4cb2"
    size = 320

    def __init__(self, path: Path) -> None:
        try:
            from ai_edge_litert.interpreter import Interpreter
        except ImportError as exc:
            raise VisionError("Runtime LiteRT non disponibile.") from exc
        start = perf_counter()
        weights = path.read_bytes()
        if sha256(weights).hexdigest() != self.digest:
            raise VisionError("SHA-256 inatteso per ChessCam MobileNetV4 v2.")
        self.session = Interpreter(model_content=weights, num_threads=2)
        self.session.allocate_tensors()
        inputs = self.session.get_input_details()
        outputs = {tuple(output["shape"]): output["index"] for output in self.session.get_output_details()}
        if (len(inputs) != 1 or tuple(inputs[0]["shape"]) != (1, self.size, self.size, 4)
                or inputs[0]["dtype"] != np.uint8 or not {(1, 64, 13), (1, 64, 3)} <= outputs.keys()):
            raise VisionError("Formato LiteRT inatteso per ChessCam MobileNetV4 v2.")
        self.input = inputs[0]["index"]
        self.output_classes = outputs[(1, 64, 13)]
        self.output_geometry = outputs[(1, 64, 3)]
        self._lock = Lock()
        self.load_seconds = perf_counter()-start

    def predict(self, frame: Frame) -> tuple[np.ndarray, np.ndarray]:
        _validate_frame(frame)
        interpolation = cv2.INTER_AREA if min(frame.shape[:2]) > self.size else cv2.INTER_LINEAR
        image = cv2.resize(frame, (self.size, self.size), interpolation=interpolation)
        rgba = cv2.cvtColor(image, cv2.COLOR_BGR2RGBA)
        with self._lock:
            self.session.set_tensor(self.input, rgba[None])
            self.session.invoke()
            scores = self.session.get_tensor(self.output_classes)[0]
            points = self.session.get_tensor(self.output_geometry)[0]
        if (scores.shape != (64, 13) or points.shape != (64, 3)
                or not np.isfinite(scores).all() or np.any((scores < 0) | (scores > 1))):
            raise VisionError("Uscita LiteRT inattesa per ChessCam MobileNetV4 v2.")
        return scores, points

    def classify(self, frame: Frame, calibration: Calibration) -> np.ndarray:
        corners = np.asarray(calibration.corners)
        x, y = np.floor(corners.min(axis=0)).astype(int)
        right, bottom = np.ceil(corners.max(axis=0)).astype(int) + 1
        scores, _ = self.predict(frame[y:bottom, x:right])
        return scores.reshape(8, 8, 13)[::-1].reshape(64, 13).copy()

    def classify_rectified(self, frame: Frame) -> np.ndarray:
        scores, _ = self.predict(frame)
        return scores.reshape(8, 8, 13)[::-1].reshape(64, 13).copy()

    def board_geometry(self, frame: Frame) -> Calibration | None:
        _, positions = self.predict(frame)
        visible = np.isfinite(positions).all(axis=1) & (positions[:, 2] >= 0)
        if np.count_nonzero(visible) < 40:
            return None
        grid = np.float32([(col+.5, row+.5) for row in range(8) for col in range(8)])
        transform, inliers = cv2.findHomography(grid[visible], positions[visible, :2], cv2.RANSAC, .018)
        if transform is None or int(inliers.sum()) < 40:
            return None
        outline = np.float32([[(0, 0), (8, 0), (8, 8), (0, 8)]])
        corners = cv2.perspectiveTransform(outline, transform)[0]
        square_size = abs(cv2.contourArea(corners))**.5 / 8
        if square_size <= 0 or np.median(positions[visible, 2]) > .6*square_size:
            return None
        scaled = corners * np.array([frame.shape[1], frame.shape[0]])
        try:
            return Calibration.from_corners(frame, scaled.tolist())
        except VisionError:
            return None


class TrainedSquareClassifier:
    """Rete a 13 classi addestrata sulla miscela pubblica e sintetica di RoboChess."""

    classes = SQUARE_CLASSES

    def __init__(self, path: Path, digest: str) -> None:
        try:
            import onnxruntime as runtime
        except ImportError as exc:
            raise VisionError("ONNX Runtime non disponibile.") from exc
        start = perf_counter()
        weights = path.read_bytes()
        if sha256(weights).hexdigest() != digest:
            raise VisionError("SHA-256 inatteso per il classificatore RoboChess.")
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = runtime.InferenceSession(weights, sess_options=options, providers=["CPUExecutionProvider"])
        inputs, outputs = self.session.get_inputs(), self.session.get_outputs()
        if (len(inputs) != 1 or inputs[0].shape[-3:] != [3, SQUARE_SIZE, SQUARE_SIZE]
                or inputs[0].type != "tensor(float)" or len(outputs) != 1
                or outputs[0].shape[-1:] != [len(self.classes)]):
            raise VisionError("Formato ONNX inatteso per il classificatore RoboChess.")
        self.input = inputs[0].name
        self.load_seconds = perf_counter()-start

    def classify(self, frame: Frame, calibration: Calibration) -> np.ndarray:
        tiles = square_images(frame, calibration)
        tensor = np.ascontiguousarray(tiles.transpose(0, 3, 1, 2), dtype=np.float32)/255
        output = self.session.run(None, {self.input: tensor})[0]
        return _probabilities(output)


class ChessCogPhotoClassifier:
    """Classificatori ONNX CrispChess con l'inquadratura per casella di ChessCog."""

    classes = ".bknpqrBKNPQR"

    def __init__(self, model_folder: Path) -> None:
        try:
            import onnxruntime as runtime
        except ImportError as exc:
            raise VisionError("ONNX Runtime non disponibile.") from exc
        start = perf_counter()
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        sessions = []
        for name, digest in (
            ("chesscog-style-occupancy.onnx", "dcafa86708036f1c50d2471bcfef838a3973e63bc6e3eef08dd3adccf6e0067d"),
            ("chesscog-style-pieces.onnx", "79f7833e4fd802eb10de4d2765bb243ec51c40bb5097989af9ff4db789f2a8af"),
        ):
            weights = (model_folder / name).read_bytes()
            if sha256(weights).hexdigest() != digest:
                raise VisionError(f"SHA-256 inatteso per {name}.")
            sessions.append(runtime.InferenceSession(weights, sess_options=options, providers=["CPUExecutionProvider"]))
        self.occupancy, self.pieces = sessions
        self.load_seconds = perf_counter()-start

    @staticmethod
    def _batch(crops: list[np.ndarray]) -> np.ndarray:
        rgb = np.asarray(crops, dtype=np.float32)[..., ::-1] / 255
        rgb -= np.float32([.485, .456, .406])
        rgb /= np.float32([.229, .224, .225])
        return np.ascontiguousarray(rgb.transpose(0, 3, 1, 2))

    def classify(self, frame: Frame, calibration: Calibration) -> np.ndarray:
        """Restituisce 64 righe in ordine python-chess, con vuoto seguito da 12 classi."""
        _validate_frame(frame)
        corners = np.float32(calibration.corners)
        if calibration.intrinsics is not None:
            matrix, distortion = map(np.asarray, (calibration.intrinsics, calibration.distortion))
            frame = cv2.undistort(frame, matrix, distortion)
            corners = cv2.undistortPoints(corners[None], matrix, distortion, P=matrix).reshape(4, 2)
        bottom = int(np.argmax(corners[:, 1] + np.roll(corners[:, 1], -1)))
        rotation = (bottom-2) % 4
        camera_corners = np.roll(corners, -rotation, axis=0)
        grid = np.float32([(200, 200), (600, 200), (600, 600), (200, 600)])
        transform = cv2.getPerspectiveTransform(camera_corners, grid)
        board = cv2.warpPerspective(frame, transform, (800, 800))
        occupancy_crops = [
            board[175+50*row:275+50*row, 175+50*col:275+50*col]
            for row in range(8) for col in range(8)
        ]
        occupancy = _probabilities(self.occupancy.run(
            None, {self.occupancy.get_inputs()[0].name: self._batch(occupancy_crops)},
        )[0])
        occupied = np.flatnonzero(occupancy[:, 1] > .25)
        result = np.zeros((64, 13), np.float32)
        result[:, 0] = occupancy[:, 0]
        piece_crops = []
        for index in occupied:
            row, col = divmod(int(index), 8)
            edge = col if col < 4 else 7-col
            overhang = 50*(1-edge/4)
            left = int(200 + 50*col - (overhang if col < 4 else 0))
            right = int(250 + 50*col + (0 if col < 4 else overhang))
            top = int(200 + 50*(row-3+2*row/7))
            end = 250+50*row
            crop = board[top:end, left:right]
            if col < 4:
                crop = crop[:, ::-1]
            tile = np.zeros((200, 100, 3), np.uint8)
            tile[-crop.shape[0]:, :crop.shape[1]] = crop
            piece_crops.append(tile)
        if piece_crops:
            probabilities = _probabilities(self.pieces.run(
                None, {self.pieces.get_inputs()[0].name: self._batch(piece_crops)},
            )[0])
            result[occupied, 1:] = probabilities * occupancy[occupied, 1:2]
        unrotated = np.rot90(result.reshape(8, 8, 13), -rotation)
        return unrotated[::-1].reshape(64, 13).copy()


class RtDetrPieceDetector:
    """Legge il detector ONNX ChessSight in locale con la calibrazione dei punteggi pubblicata."""

    def __init__(self, path: Path, digest: str, *, size: int, labels: tuple[str, ...],
                 calibration: tuple[float, float] = (1., 0.)) -> None:
        try:
            import onnxruntime as runtime
        except ImportError as exc:
            raise VisionError("ONNX Runtime non disponibile.") from exc
        start = perf_counter()
        weights = path.read_bytes()
        if sha256(weights).hexdigest() != digest:
            raise VisionError("SHA-256 inatteso per il detector ChessSight.")
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = runtime.InferenceSession(weights, sess_options=options, providers=["CPUExecutionProvider"])
        inputs = self.session.get_inputs()
        names = {item.name for item in self.session.get_outputs()}
        if (len(inputs) != 1 or inputs[0].shape[-3:] != [3, size, size]
                or not {"logits", "pred_boxes"} <= names):
            raise VisionError("Formato ONNX inatteso per ChessSight.")
        self.input = inputs[0].name
        self.size = size
        self.labels = labels
        self.score_scale, self.score_bias = calibration
        self.load_seconds = perf_counter()-start

    def predictions(self, frame: Frame, confidence: float) -> tuple[tuple[str, float, tuple[float, float, float, float]], ...]:
        _validate_frame(frame)
        height, width = frame.shape[:2]
        image = cv2.resize(frame, (self.size, self.size), interpolation=cv2.INTER_LINEAR)
        tensor = np.ascontiguousarray(image[:, :, ::-1].transpose(2, 0, 1)[None], dtype=np.float32)/255
        logits, boxes = self.session.run(["logits", "pred_boxes"], {self.input: tensor})
        logits, boxes = logits[0], boxes[0]
        if logits.shape != (len(boxes), len(self.labels)) or boxes.shape[1:] != (4,):
            raise VisionError("Uscita ONNX inattesa per ChessSight.")
        label_indices = logits.argmax(axis=1)
        fitted = logits[np.arange(len(boxes)), label_indices]*self.score_scale + self.score_bias
        scores = 1/(1+np.exp(-np.clip(fitted, -50., 50.)))
        predictions = []
        for index in np.flatnonzero((scores >= confidence) & np.isfinite(boxes).all(axis=1)):
            label = self.labels[label_indices[index]]
            cx, cy, w, h = map(float, boxes[index])
            if w <= 0 or h <= 0:
                continue
            box = ((cx-w/2)*width, (cy-h/2)*height, (cx+w/2)*width, (cy+h/2)*height)
            predictions.append((label, float(scores[index]), box))
        return tuple(predictions)

    def detect(self, frame: Frame, calibration: Calibration, *, confidence: float = .25) -> tuple[Detection, ...]:
        detections = []
        for label, score, box in self.predictions(frame, confidence):
            if label not in SQUARE_CLASSES[1:]:
                continue
            left, top, right, bottom = box
            square = square_at_base(calibration, (left+right)/2, top+.96*(bottom-top))
            detections.append(Detection(chess.Piece.from_symbol(label), score, box, square))
        return tuple(detections)

    def board_geometry(self, frame: Frame) -> Calibration | None:
        predictions = sorted(self.predictions(frame, .40), key=lambda item: item[1], reverse=True)
        board = next((box for label, score, box in predictions if label == "board" and score >= .55), None)
        if board is None:
            return None
        left, top, right, bottom = board
        short_edge = min(right-left, bottom-top)
        margin = short_edge*.10
        corners = []
        for label, _, (x1, y1, x2, y2) in predictions:
            if label != "corner":
                continue
            x, y = (x1+x2)/2, (y1+y2)/2
            if (left-margin <= x <= right+margin and top-margin <= y <= bottom+margin
                    and all((x-px)**2 + (y-py)**2 >= (short_edge*.15)**2 for px, py in corners)):
                corners.append((x, y))
            if len(corners) == 4:
                corners_array = np.float32(corners)
                centered = corners_array - corners_array.mean(axis=0)
                circular_order = np.arctan2(centered[:, 1], centered[:, 0]).argsort()
                ordered = _ordered(corners_array[circular_order])
                try:
                    return Calibration.from_corners(frame, ordered.tolist())
                except VisionError:
                    return None
        return None


NEURAL_MODELS = ("CrispChess MobileNetV3", "ChessSight RT-DETR 0.2.0", "ChessQ Lite V6", "ChessCam MobileNetV4 v2",
                 LE_YOLO.name)
DETECTION_MODELS = (NEURAL_MODELS[1], LE_YOLO.name)
HYBRID_MODEL = "Ibrida · CrispChess MobileNetV3"


@lru_cache(maxsize=1)
def _fast_detector(models: Path) -> OnnxPieceDetector:
    return OnnxPieceDetector(models / "chesscam-pieces.onnx", LE_YOLO)


@lru_cache(maxsize=2)
def _free_backend(name: str, models: Path):
    if name == NEURAL_MODELS[0]:
        return ChessCogPhotoClassifier(models)
    if name == NEURAL_MODELS[1]:
        return RtDetrPieceDetector(
            models / "chesssight" / "detector.onnx",
            "673059eeef1124b862ce4aba555b9a913d4beb72310bcfe720e77a0f072e7170",
            size=640, labels=(*"PNBRQKpnbrqk", "board", "corner"),
            calibration=(2.950195959361219, 10.596236279888258),
        )
    if name == NEURAL_MODELS[2]:
        return ChessQLiteClassifier(models / "chessq-lite-v6" / ChessQLiteClassifier.filename)
    if name == NEURAL_MODELS[3]:
        return ChessCamMobileClassifier(models / "chesscam-mobile" / ChessCamMobileClassifier.filename)
    if name == LE_YOLO.name:
        return _fast_detector(models)
    raise VisionError("Modello neurale sconosciuto.")


def neural_starting_optics(frame: Frame, models: Path) -> Optics | None:
    """Usa i vertici della rete come proposta e verifica griglia e schieramento."""
    candidates = ((NEURAL_MODELS[3], models / "chesscam-mobile" / ChessCamMobileClassifier.filename),
                  (NEURAL_MODELS[1], models / "chesssight" / "detector.onnx"))
    for name, weights in candidates:
        if not weights.is_file():
            continue
        try:
            calibration = _free_backend(name, models).board_geometry(frame)
        except (RuntimeError, ValueError, OSError, cv2.error):
            continue
        if calibration is None:
            continue
        for window in (None, 7, 3):
            try:
                geometry = calibration if window is None else refine_grid_vertices(frame, calibration, window)
                if geometry is not None and grid_alignment(geometry.rectify(frame)) >= .55:
                    return starting_optics(frame, geometry)
            except (VisionError, cv2.error):
                continue
    return None


def start_tracking_optics(frame: Frame, models: Path,
                          calibration: Calibration | None = None) -> NeuralFreeOptics | None:
    """Avvia la lettura neurale fisica soltanto con la posizione iniziale osservata."""
    weights = models / "chesscam-mobile" / ChessCamMobileClassifier.filename
    if not weights.is_file():
        return None
    try:
        name = NEURAL_MODELS[3]
        if calibration is None:
            calibration = _free_backend(name, models).board_geometry(frame)
        if calibration is None or grid_alignment(calibration.rectify(frame)) < .55:
            return None
        reader = NeuralFreeOptics(calibration, name, models)
        reading = reader.read(frame)
        start = chess.Board().piece_map()
        if (reading.assessment.uncertain or reading.assessment.occluded
                or reading.assessment.pieces != {square: piece.color for square, piece in start.items()}
                or reading.types != {square: piece.piece_type for square, piece in start.items()}):
            return None
        return reader
    except (RuntimeError, ValueError, OSError, cv2.error):
        return None


def recover_tracking_reading(frame: Frame, calibration: Calibration, reading: OpticalReading,
                             reference: Frame, confirmed: dict[int, chess.Piece], models: Path) -> OpticalReading:
    """Verifica una seconda lettura quando il fotogramma mostra un cambiamento."""
    if (reference.shape != reading.rectified.shape
            or not (models / "chesscam-mobile" / ChessCamMobileClassifier.filename).is_file()):
        return reading
    primary = reading.assessment
    blocked = bool(primary.uncertain or primary.occluded)
    baseline = colors(confirmed)
    if not blocked and primary.pieces == baseline:
        changes = changed_pixel_fractions(reference, reading.rectified, list(chess.SQUARES))
        if np.count_nonzero(changes >= .25) < 2:
            return reading
    try:
        alternative = NeuralFreeOptics(calibration, NEURAL_MODELS[3], models).read(frame)
    except VisionError:
        return reading
    alternative = guard_tracking_reading(alternative, reference, confirmed, models,
                                         frame=frame, calibration=calibration)
    if not alternative.pixel_guarded or alternative.assessment.uncertain:
        return reading
    observed = alternative.assessment.pieces
    if (blocked or observed != baseline and (primary.pieces == observed
            or primary.pieces == baseline and alternative.motion_detections)):
        return replace(alternative, rectified_calibration=calibration)
    return reading


def guard_tracking_reading(reading: OpticalReading, reference: Frame, confirmed: dict[int, chess.Piece],
                           models: Path, *, frame: Frame | None = None,
                           calibration: Calibration | None = None) -> OpticalReading:
    reading = guard_neural_changes(reading, reference, confirmed)
    if reading.pixel_guarded and frame is not None and calibration is not None:
        reading = corroborate_motion_detections(reading, reference, confirmed, models, frame, calibration)
    sample = reading.assessment
    if not reading.pixel_guarded or sample.uncertain:
        return reading
    previous = {square: piece.color for square, piece in confirmed.items()}
    changed = sorted(square for square in previous.keys() | sample.pieces.keys()
                     if previous.get(square) != sample.pieces.get(square))
    if (len(changed) != 4 or sum(square in previous for square in changed) != 2
            or any(square in previous and square in sample.pieces for square in changed)):
        return reading
    try:
        model = _free_backend(NEURAL_MODELS[3], models)
        predictions = model.classify_rectified(reading.rectified)
    except (VisionError, RuntimeError, OSError, cv2.error):
        return reading
    kinds, scores = reading.types.copy(), list(sample.scores)
    for square in changed:
        index = int(predictions[square].argmax())
        probability = float(predictions[square, index])
        piece = chess.Piece.from_symbol(model.classes[index]) if index else None
        if (probability < .75 or (piece.color if piece else None) != sample.pieces.get(square)
                or piece is not None and piece.piece_type != reading.types.get(square)
                and probability < max(.92, scores[square] + .08)):
            return replace(reading, assessment=replace(sample, uncertain=tuple(changed)))
        scores[square] = probability
        if piece is not None:
            kinds[square] = piece.piece_type
    return replace(reading, types=kinds, neural_support=tuple(changed),
                   assessment=replace(sample, scores=tuple(scores)))


def corroborate_motion_detections(reading: OpticalReading, reference: Frame, confirmed: dict[int, chess.Piece],
                                  models: Path, frame: Frame, calibration: Calibration) -> OpticalReading:
    sample = reading.assessment
    targets = set(sample.uncertain)
    targets.update(square for square, color in sample.pieces.items()
                   if square not in confirmed or confirmed[square].color != color)
    if not 0 < len(targets) <= 6 or not (models / "chesscam-pieces.onnx").is_file():
        return reading
    try:
        detections = _fast_detector(models).detect_board(frame, calibration, confidence=.25)
    except (ValueError, RuntimeError, OSError, cv2.error):
        return reading
    by_square: dict[int, list[Detection]] = {}
    for item in detections:
        if item.square in targets:
            by_square.setdefault(item.square, []).append(item)
    kinds, scores = reading.types.copy(), list(sample.scores)
    occupied, uncertain = sample.pieces.copy(), set(sample.uncertain)
    weak_colors = reading.weak_neural_colors or {}
    supported = []
    for square, matches in by_square.items():
        first = max(matches, key=lambda item: item.confidence)
        if (first.confidence < .75 or any(item.piece != first.piece and first.confidence-item.confidence < .20
                                          for item in matches)):
            continue
        if (occupied.get(square, weak_colors.get(square)) != first.piece.color
                or square not in uncertain and kinds.get(square) != first.piece.piece_type and scores[square] >= .85):
            continue
        kinds[square], occupied[square] = first.piece.piece_type, first.piece.color
        scores[square] = max(scores[square], first.confidence) if square not in uncertain else first.confidence
        uncertain.discard(square)
        supported.append(square)
    if not supported:
        return reading
    merged = replace(reading, types=kinds, model_name=f"{reading.model_name} · {LE_YOLO.name}",
                     motion_detections=tuple(sorted(supported)),
                     assessment=replace(sample, pieces=occupied, scores=tuple(scores), uncertain=tuple(sorted(uncertain))))
    return guard_neural_changes(merged, reference, confirmed)


def corroborate_uncertain(reading: OpticalReading, probabilities: np.ndarray,
                          model: ColorModel) -> OpticalReading:
    """Risolve le caselle incerte quando rete e pixel concordano sullo stato."""
    sample = reading.assessment
    if (sample.occluded or not sample.uncertain or len(sample.scores) != 64 or probabilities.shape != (64, 13)
            or not np.isfinite(probabilities).all() or np.any((probabilities < 0) | (probabilities > 1))):
        return reading
    squares = list(sample.uncertain)
    tiles = _tiles(reading.rectified, None, rectified=True)[squares, 5:-5, 5:-5]
    wood_delta = (tiles - model.backgrounds[squares, None, None, :]) * np.float32([.55, 1., 1.])
    wood_fit = (np.linalg.norm(wood_delta, axis=-1) <= min(18., model.background_tolerance+2)).mean(axis=(1, 2))
    pieces, types = sample.pieces.copy(), reading.types.copy()
    scores = list(sample.scores)
    supported = []
    for square, visible_wood in zip(squares, wood_fit):
        candidate = int(probabilities[square].argmax())
        confidence = float(probabilities[square, candidate])
        if candidate == 0 and confidence >= .96 and visible_wood >= .84:
            pieces.pop(square, None)
            types.pop(square, None)
        elif candidate != 0 and confidence >= .94 and .10 <= visible_wood <= .65:
            piece = chess.Piece.from_symbol("bknpqrBKNPQR"[candidate-1])
            pieces[square], types[square] = piece.color, piece.piece_type
        else:
            continue
        scores[square] = confidence
        supported.append(square)
    uncertain = tuple(square for square in squares if square not in supported)
    return replace(reading, assessment=replace(sample, pieces=pieces, uncertain=uncertain, scores=tuple(scores)),
                   types=types, model_name=HYBRID_MODEL, neural_support=tuple(supported))


def hybrid_reading(frame: Frame, calibration: Calibration, classical: OpticalReading,
                   model: ColorModel, models: Path) -> OpticalReading:
    if not classical.assessment.uncertain or classical.assessment.occluded:
        return classical
    begin = perf_counter()
    try:
        classifier = _free_backend(NEURAL_MODELS[0], models)
        probabilities = classifier.classify(frame, calibration)
    except Exception:
        return replace(classical, model_name="Classica · inferenza neurale non disponibile")
    fused = corroborate_uncertain(classical, probabilities, model)
    return replace(fused, elapsed_ms=fused.elapsed_ms+(perf_counter()-begin)*1000)


@dataclass(frozen=True)
class NeuralFreeOptics:
    calibration: Calibration
    name: str
    models: Path
    orient_chessq: bool = False

    def read(self, frame: Frame) -> OpticalReading:
        begin = perf_counter()
        detections = ()
        pieces = {}
        weak_colors = {}
        types = {}
        uncertain = set()
        scores = [0.] * 64
        try:
            backend = _free_backend(self.name, self.models)
            if isinstance(backend, (ChessCogPhotoClassifier, ChessQLiteClassifier, ChessCamMobileClassifier)):
                if isinstance(backend, ChessQLiteClassifier):
                    image = frame
                    if self.orient_chessq:
                        corners = np.asarray(self.calibration.corners)
                        # Calibrazione in ordine a8, h8, h1, a1. Mantieni il fotogramma intero.
                        image = np.rot90(frame, -int(corners.sum(axis=1).argmin()))
                    probabilities = backend.classify(image)
                else:
                    probabilities = backend.classify(frame, self.calibration)
                for square, row in enumerate(probabilities):
                    index = int(row.argmax())
                    scores[square] = float(row[index])
                    if scores[square] < .65:
                        uncertain.add(square)
                        if index and scores[square] >= .45 and isinstance(backend, ChessCamMobileClassifier):
                            weak_colors[square] = chess.Piece.from_symbol(backend.classes[index]).color
                    elif index:
                        piece = chess.Piece.from_symbol(backend.classes[index])
                        pieces[square], types[square] = piece.color, piece.piece_type
            else:
                detections = (backend.detect_board(frame, self.calibration, confidence=.12)
                              if isinstance(backend, OnnxPieceDetector)
                              else backend.detect(frame, self.calibration, confidence=.12))
                by_square: dict[int, Detection] = {}
                for detection in sorted(detections, key=lambda item: item.confidence, reverse=True):
                    square = detection.square
                    if square is None:
                        continue
                    previous = by_square.setdefault(square, detection)
                    if previous.piece != detection.piece and previous.confidence-detection.confidence < .12:
                        uncertain.add(square)
                for square, detection in by_square.items():
                    scores[square] = detection.confidence
                    if detection.confidence < .25:
                        uncertain.add(square)
                    if square not in uncertain:
                        pieces[square] = detection.piece.color
                        types[square] = detection.piece.piece_type
                detections = tuple(by_square.values())
        except VisionError:
            raise
        except Exception as exc:
            raise VisionError(f"Inferenza locale non riuscita con {self.name}: {exc}") from exc
        rectified = self.calibration.rectify(frame)
        gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_32F).var())
        reading = FrameAssessment(pieces, tuple(sorted(uncertain)), 0., scores=tuple(scores))
        return OpticalReading(rectified, reading, types, (perf_counter()-begin)*1000, sharpness,
                              detections, self.name, weak_neural_colors=weak_colors or None)


def assisted_starting_reader(frame: Frame, name: str, models: Path, geometry: Calibration | None,
                             playing: bool, classical: Optics | None = None,
                             ) -> tuple[Optics | NeuralFreeOptics | None, OpticalReading | None]:
    """Verify the board before using it for observation or marking the starting position ready."""
    classic = name == "Visione classica"
    if not classic:
        try:
            _free_backend(name, models)
        except OSError as exc:
            raise VisionError(f"Pesi locali non disponibili per {name}.") from exc
    rectified = (geometry.rectify(frame) if geometry is not None and
                 frame.shape[:2] == (geometry.height, geometry.width) else None)
    usable = rectified is not None and grid_alignment(rectified) >= .55 and light_home_corner(rectified)
    if usable and not classic:
        reader = NeuralFreeOptics(geometry, name, models)
        return reader, reader.read(frame)
    if classic and usable and classical is not None:
        return classical, classical.read(frame)
    if playing:
        return None, None

    reader = None
    if usable:
        try:
            reader = starting_optics(frame, geometry)
        except VisionError:
            pass
    if reader is None:
        _, reader = detect_starting_board(frame)
    if reader is None:
        reader = neural_starting_optics(frame, models)
    if reader is None:
        candidate = start_tracking_optics(frame, models)
        if candidate is None or classic:
            return None, None
        reader = candidate
    if not classic:
        reader = NeuralFreeOptics(reader.calibration, name, models)
    reading = reader.read(frame)
    if grid_alignment(reading.rectified) < .55:
        return None, None
    return reader, reading
