"""Confronta i candidati locali su un manifesto di immagini con FEN e vertici."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import chess
import cv2
import numpy as np

from robochess.live_vision import detect_board, starting_optics
from robochess.neural_vision import (LE_YOLO, ChessCogPhotoClassifier, ChessQLiteClassifier, DetectorSpec,
                                    OnnxPieceDetector, RtDetrPieceDetector,
                                    TrainedSquareClassifier)
from robochess.optics import Optics
from robochess.vision import Calibration, VisionError


DETECTORS = {
    "chesscam-pieces.onnx": LE_YOLO,
    "yolo11n-mobile.onnx": DetectorSpec(
        "YOLO11n mobile",
        "d2eecaaeeb8ca4608358f2b90b3818336546c3f0b3d0b822134bab5f3d992633",
        tuple("PNBRQKpnbrqk"),
    ),
}


def open_image(path: Path) -> np.ndarray:
    frame = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError(f"Immagine non leggibile: {path}")
    return frame


def observed_symbols(detections) -> list[str]:
    squares = ["."] * 64
    for detection in sorted(detections, key=lambda value: value.confidence, reverse=True):
        if detection.square is not None and squares[detection.square] == ".":
            squares[detection.square] = detection.piece.symbol()
    return squares


def expected_symbols(board: chess.Board) -> list[str]:
    return [piece.symbol() if (piece := board.piece_at(square)) else "." for square in chess.SQUARES]


def crop_to_board(frame: np.ndarray, calibration: Calibration) -> tuple[np.ndarray, Calibration]:
    corners = np.asarray(calibration.corners)
    low, high = corners.min(axis=0), corners.max(axis=0)
    pad = (high-low)*.15
    x, y = np.maximum(0, np.floor(low-pad).astype(int))
    right, bottom = np.minimum([frame.shape[1], frame.shape[0]], np.ceil(high+pad).astype(int) + 1)
    cropped = frame[y:bottom, x:right].copy()
    local = Calibration.from_corners(cropped, (corners - [x, y]).tolist())
    return cropped, local


def make_report(cases: list[dict], root: Path, models: Path, *, crop_detectors: bool = False) -> dict:
    detectors = {spec.name: OnnxPieceDetector(models / name, spec) for name, spec in DETECTORS.items()}
    chesssight = models / "chesssight" / "detector.onnx"
    if chesssight.is_file():
        detectors["ChessSight RT-DETR"] = RtDetrPieceDetector(
            chesssight, "673059eeef1124b862ce4aba555b9a913d4beb72310bcfe720e77a0f072e7170",
            size=640, labels=(*"PNBRQKpnbrqk", "board", "corner"),
            calibration=(2.950195959361219, 10.596236279888258),
        )
    classifiers = {"CrispChess": ChessCogPhotoClassifier(models)}
    trained = models / "robochess-square-v1.onnx"
    if trained.is_file():
        receipt = json.loads(trained.with_suffix(".json").read_text(encoding="utf-8"))
        classifiers["RoboChess CNN"] = TrainedSquareClassifier(trained, receipt["sha256"])
    chessq_path = models / "chessq-lite-v6" / ChessQLiteClassifier.filename
    chessq = ChessQLiteClassifier(chessq_path) if chessq_path.is_file() else None
    stats = {}
    skipped = []
    for case in cases:
        frame = open_image(root / case["image"])
        if "crop" in case:
            x, y, width, height = case["crop"]
            frame = frame[y:y+height, x:x+width].copy()
        try:
            calibration = (Calibration.from_corners(frame, case["corners"])
                           if "corners" in case else detect_board(frame))
        except VisionError as exc:
            skipped.append({"case": case["name"], "reason": str(exc)})
            continue
        expected = expected_symbols(chess.Board(case["fen"]))
        detection_frame, detection_calibration = crop_to_board(frame, calibration) if crop_detectors else (frame, calibration)
        handlers = [
            (name, detector.load_seconds,
             lambda d=detector: observed_symbols(d.detect(detection_frame, detection_calibration)))
            for name, detector in detectors.items()
        ]
        handlers.extend((name, classifier.load_seconds,
                         lambda c=classifier: [c.classes[i] for i in c.classify(frame, calibration).argmax(axis=1)])
                        for name, classifier in classifiers.items())
        if chessq is not None:
            handlers.append(("ChessQ Lite V6", chessq.load_seconds,
                             lambda: [chessq.classes[i] for i in chessq.classify(frame).argmax(axis=1)]))
        if "baseline" in case:
            try:
                baseline_frame = open_image(root / case["baseline"])
                baseline_geometry = (Calibration.from_corners(baseline_frame, case["baseline_corners"])
                                     if "baseline_corners" in case else calibration)
                trained_optics = starting_optics(baseline_frame, baseline_geometry)
                baseline = Optics(calibration if "baseline_corners" in case else trained_optics.calibration,
                                  trained_optics.model, trained_optics.type_model)
            except VisionError as exc:
                skipped.append({"case": case["name"], "model": "0.4.1", "reason": str(exc)})
            else:
                def baseline_symbols() -> list[str]:
                    reading = baseline.read(frame)
                    return [
                        "?" if square in reading.assessment.uncertain else
                        "." if square not in reading.assessment.pieces else
                        "+" if square not in reading.types else
                        chess.Piece(reading.types[square], reading.assessment.pieces[square]).symbol()
                        for square in chess.SQUARES
                    ]
                handlers.append(("0.4.1", 0., baseline_symbols))
        else:
            skipped.append({"case": case["name"], "model": "0.4.1",
                            "reason": "Manca una posizione iniziale dello stesso set per l'apprendimento."})
        for name, load, handler in handlers:
            start, cpu = perf_counter(), process_time()
            observed = handler()
            duration, cpu_time = perf_counter()-start, process_time()-cpu
            key = (case["dataset"], name)
            item = stats.setdefault(key, {"load_ms": 1000*load, "positions": 0, "exact": 0, "wall": [],
                                          "cpu": [], "confusion": Counter()})
            item["positions"] += 1
            item["exact"] += expected == observed
            item["wall"].append(1000*duration)
            item["cpu"].append(1000*cpu_time)
            item["confusion"].update(zip(expected, observed))
    results = []
    for (dataset, model), item in stats.items():
        confusion = item["confusion"]
        results.append({"dataset": dataset, "model": model, "positions": item["positions"],
                        "exact": item["exact"], "load_ms": item["load_ms"],
                        "median_wall_ms": median(item["wall"]), "median_cpu_ms": median(item["cpu"]),
                        "correct_squares": sum(n for (a, b), n in confusion.items() if a == b),
                        "correct_pieces": sum(n for (a, b), n in confusion.items() if a == b != "."),
                        "uncertain_squares": sum(n for (a, b), n in confusion.items() if b == "?"),
                        "missed_pieces": sum(n for (a, b), n in confusion.items() if a != "." and b in (".", "?")),
                        "extra_pieces": sum(n for (a, b), n in confusion.items() if a == "." and b not in (".", "?")),
                        "confusion": {f"{a}/{b}": n for (a, b), n in sorted(confusion.items())}})
    return {"detectors_board_crop": crop_detectors, "results": results, "skipped": skipped}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--models", type=Path, default=Path(".local/model-evaluation"))
    parser.add_argument("--board-crop", action="store_true", help="Ritaglia i dintorni della scacchiera per i detector.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = json.dumps(make_report(cases, args.manifest.parent, args.models, crop_detectors=args.board_crop),
                        ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
