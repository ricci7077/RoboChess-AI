"""Geometria e profili per l'acquisizione dal vivo."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict
import json
from pathlib import Path

import chess
import cv2
import numpy as np

from .game import write_json
from .optics import Optics, TypeModel
from .vision import Calibration, CameraOptions, ColorModel, Frame, VisionError, _validate_frame, colors, load_profile, save_profile


def grid_alignment(rectified: Frame) -> float:
    """Quota di passaggi chiaro/scuro compatibili con una griglia registrata."""
    gray = cv2.resize(cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY), (192, 192),
                      interpolation=cv2.INTER_AREA).astype(np.float32)
    across = np.arange(1, 8)[:, None] * 24
    along = (np.arange(8)[:, None] * 24 + [4, 8, 16, 20]).ravel()
    signs = (-1.) ** (np.arange(1, 8)[:, None] + np.repeat(np.arange(8), 4))
    scores = []
    for image in (gray, gray.T):
        def strength(shift: int) -> np.ndarray:
            left = image[along, across + shift - 2] + image[along, across + shift - 3]
            right = image[along, across + shift + 2] + image[along, across + shift + 3]
            return (right-left) * signs / 2

        center = strength(0)
        direction = 1 if np.median(center) >= 0 else -1
        aligned = ((direction * center >= 9)
                   & (direction*center > np.maximum(direction*strength(-7), direction*strength(7)) + 4))
        scores.append(float(np.mean(aligned)))
    return min(scores)


def _ordered(points: np.ndarray) -> np.ndarray:
    points = points.reshape(4, 2)
    points = np.roll(points, -np.argmin(points.sum(axis=1)), axis=0)
    return points if points[1, 0] > points[-1, 0] else points[[0, 3, 2, 1]]


def refine_grid_vertices(frame: Frame, calibration: Calibration, window: int) -> Calibration | None:
    """Corregge una stima dei vertici seguendo gli incroci visibili sul piano rettificato."""
    gray = cv2.cvtColor(calibration.rectify(frame), cv2.COLOR_BGR2GRAY)
    size = len(gray)
    step = size / 8
    grid = np.float32([(col*step-.5, row*step-.5) for row in range(1, 8) for col in range(1, 8)])
    local = cv2.cornerSubPix(gray, grid.copy(), (window, window), (-1, -1),
                             (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 30, .01))
    x, y = np.rint(local).astype(int).T
    contrast = cv2.cornerMinEigenVal(gray, 5)[y, x]
    visible = contrast > .0005
    if np.count_nonzero(visible) < 24:
        return None
    correction, inliers = cv2.findHomography(grid[visible], local[visible], cv2.RANSAC, 1.4)
    if correction is None or int(inliers.sum()) < 24:
        return None
    end = size-1
    perimeter = np.float32([[(0, 0), (end, 0), (end, end), (0, end)]])
    fitted = cv2.perspectiveTransform(perimeter, correction)
    if np.linalg.norm(fitted-perimeter, axis=2).max() > step*.4:
        return None
    unwarp = cv2.getPerspectiveTransform(perimeter[0], np.float32(calibration.corners))
    corners = cv2.perspectiveTransform(fitted, unwarp)[0]
    return Calibration.from_corners(frame, corners.tolist())


def detect_board(frame: Frame) -> Calibration:
    """Prima gli incroci interni, poi quadrilateri con riscontro della trama 8×8."""
    _validate_frame(frame)
    try:
        calibration = Calibration.detect(frame)
        if grid_alignment(calibration.rectify(frame)) >= .36:
            return calibration
    except VisionError:
        pass
    height, width = frame.shape[:2]
    scale = min(1., 600/max(width, height))
    compact = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(compact, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 25, 75)
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    best_score = .36
    best = None
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:25]:
        if cv2.contourArea(contour) < gray.size*.07:
            break
        for epsilon in (.012, .025, .045):
            quad = cv2.approxPolyDP(contour,epsilon*cv2.arcLength(contour,True),True)
            if len(quad) != 4 or not cv2.isContourConvex(quad):
                continue
            corners = _ordered(quad).astype(np.float32)/scale
            for inset in (0., .025, .05, .08, .12):
                points = corners + (corners.mean(axis=0)-corners)*inset*2
                try:
                    candidate = Calibration.from_corners(frame, points.tolist())
                except VisionError:
                    continue
                score = grid_alignment(candidate.rectify(frame))
                if score > best_score:
                    best_score, best = score, candidate
    if best is None:
        raise VisionError("Scacchiera 8×8 non riconosciuta. Riprova a scacchiera vuota o seleziona i quattro angoli.")
    return best


def _detect_middle_ranks(frame: Frame) -> Iterator[Calibration]:
    """Ricostruisce il perimetro dagli incroci delle quattro traverse centrali libere."""
    scale = min(1., 600/max(frame.shape[:2]))
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    if scale < 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    grid = np.float32([(col, row) for row in range(1, 8) for col in range(3, 6)])
    perimeter = np.float32([[(0, 0), (8, 0), (8, 8), (0, 8)]])
    flags = cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE
    for fraction in (.24, .30):
        for center in (.50, .57, .43, .64, .36):
            for transpose in (False, True):
                view = gray.T if transpose else gray
                width = view.shape[1]
                left, right = (round(width*(center + direction*fraction/2)) for direction in (-1, 1))
                padding = 12
                strip = cv2.copyMakeBorder(view[:, left:right], padding, padding, padding, padding,
                                           cv2.BORDER_REPLICATE)
                found, corners = cv2.findChessboardCornersSB(strip, (3, 7), flags=flags)
                if not found:
                    continue
                measured = corners.reshape(-1, 2) + np.float32([left-padding, -padding])
                transform, _ = cv2.findHomography(grid, measured)
                if transform is None:
                    continue
                residual = cv2.perspectiveTransform(grid[None], transform)[0] - measured
                if np.sqrt(np.mean(np.sum(residual**2, axis=1))) > 1.6:
                    continue
                outer = cv2.perspectiveTransform(perimeter, transform)[0] / scale
                if transpose:
                    outer = outer[:, ::-1]
                try:
                    candidate = Calibration.from_corners(frame, _ordered(outer).tolist())
                except VisionError:
                    continue
                if grid_alignment(candidate.rectify(frame)) >= .55:
                    yield candidate


def light_home_corner(rectified: Frame) -> bool:
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY)
    side = len(gray)//8
    tones = [[], []]
    for row in range(8):
        for col in range(8):
            tile = gray[row*side:(row+1)*side, col*side:(col+1)*side]
            for corners in (tile[3:9, 3:9], tile[3:9,-9:-3], tile[-9:-3,3:9], tile[-9:-3,-9:-3]):
                tones[(row+col)%2].append(float(np.median(corners)))
    return float(np.median(tones[0])) > float(np.median(tones[1])) + 8


def starting_optics(frame: Frame, calibration: Calibration, existing: Optics | None = None) -> Optics:
    """Verifica lo schieramento standard e orienta la griglia dal lato dei pezzi chiari."""
    pieces = chess.Board().piece_map()
    expected = colors(pieces)
    if existing is not None:
        reading = existing.read(frame)
        if (grid_alignment(reading.rectified) >= .36 and not reading.assessment.uncertain
                and reading.assessment.pieces == expected
                and all(pieces[square].piece_type == kind for square, kind in reading.types.items())):
            return existing
    for turns in range(4):
        oriented = calibration.rotated(turns)
        rectified = oriented.rectify(frame)
        if grid_alignment(rectified) < .36 or not light_home_corner(rectified):
            continue
        try:
            model = ColorModel.fit(None, frame, pieces, oriented)
        except VisionError:
            try:
                model = ColorModel.fit(None, frame, pieces, oriented, background_tolerance=16,
                                       piece_tolerance=27, max_piece_area=.95, foreground=True)
            except VisionError:
                continue
        if model.white[0] > model.black[0]:
            return Optics(oriented, model, TypeModel.fit([(frame, pieces)], oriented, model))
    raise VisionError("Mostra i 32 pezzi nella posizione iniziale. Tieni visibile il legno attorno ai pezzi.")


def detect_starting_board(frame: Frame) -> tuple[Calibration | None, Optics | None]:
    """Continua a cercare se gli incroci trovati sono traslati di una casella."""
    _validate_frame(frame)
    try:
        first = detect_board(frame)
    except VisionError:
        first = None
    candidates = _detect_middle_ranks(frame)
    if first is not None:
        try:
            return first, starting_optics(frame, first)
        except VisionError:
            pass
    tried = [first.corners] if first is not None else []
    for candidate in candidates:
        if any(np.max(np.abs(np.asarray(corners) - candidate.corners)) < 1.5 for corners in tried):
            continue
        tried.append(candidate.corners)
        if first is None:
            first = candidate
        try:
            return candidate, starting_optics(frame, candidate)
        except VisionError:
            continue
    return first, None


def save_geometry(path: Path, calibration: Calibration, options: CameraOptions, index: int) -> None:
    write_json(path, {"version": 1, "calibration": asdict(calibration), "options": asdict(options), "index": index})


def load_geometry(path: Path) -> tuple[Calibration, CameraOptions, int]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if type(payload["version"]) is not int or payload["version"] != 1:
            raise ValueError("Versione del profilo geometrico sconosciuta.")
        index = payload["index"]
        if type(index) is not int or not 0 <= index <= 255:
            raise ValueError("Indice webcam non valido.")
        values = payload["calibration"]
        values["corners"] = tuple(tuple(point) for point in values["corners"])
        if values["intrinsics"] is not None:
            values["intrinsics"] = tuple(tuple(row) for row in values["intrinsics"])
        values["distortion"] = tuple(values["distortion"])
        return Calibration(**values), CameraOptions(**payload["options"]), index
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise VisionError(f"Profilo geometrico non leggibile. {exc}") from exc


def save_live_profile(path: Path, optics: Optics, options: CameraOptions, index: int) -> None:
    # I profili contengono descrittori e parametri, senza immagini.
    types = optics.type_model
    extras = {"camera_options":asdict(options), "camera_index":index}
    if types is not None:
        extras["type_model"] = {"samples":types.samples.tolist(), "colors":types.colors.tolist(),
                                "labels":types.labels.tolist()}
    save_profile(path, optics.calibration, optics.model, metadata=extras)


def load_live_profile(path: Path) -> tuple[Optics, CameraOptions, int]:
    calibration, model = load_profile(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        metadata = data.get("live", {})
        options = CameraOptions(**metadata.get("camera_options", {}))
        index = metadata.get("camera_index", 0)
        if type(index) is not int or not 0 <= index <= 255:
            raise ValueError("Indice webcam non valido.")
        stored = metadata.get("type_model")
        types = None if stored is None else TypeModel(np.asarray(stored["samples"], dtype=np.float32),
                                                      np.asarray(stored["colors"]), np.asarray(stored["labels"]))
        return Optics(calibration, model, types), options, index
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise VisionError(f"Parametri live del profilo non validi. {exc}") from exc


def observed_fen(pieces: dict[int, bool], types: dict[int, int], turn: bool, castling: str,
                 en_passant: str, halfmove: int, fullmove: int) -> str:
    if pieces.keys() != types.keys():
        raise VisionError("Per esportare il FEN occorre conoscere il tipo di tutti i pezzi.")
    board = chess.Board(None)
    for square, color in pieces.items():
        board.set_piece_at(square, chess.Piece(types[square], color))
    side = "w" if turn else "b"
    if halfmove < 0 or fullmove < 1:
        raise VisionError("Semimosse e numero di mossa FEN non validi.")
    board.set_fen(f"{board.board_fen()} {side} {castling} {en_passant} {halfmove} {fullmove}")
    if not board.is_valid():
        raise VisionError("La posizione osservata o i metadati specificati non formano un FEN valido.")
    return board.fen(en_passant="fen")
