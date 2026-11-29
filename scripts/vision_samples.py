"""Crea foto e un breve video sintetico per provare la scheda Visione."""
from pathlib import Path

import chess
import cv2
import numpy as np

from robochess.vision import Calibration, ColorModel, render_scene, save_profile


def sample(pieces: dict[int, chess.Piece]) -> np.ndarray:
    frame = render_scene(pieces)
    height, width = frame.shape[:2]
    source = np.float32([(0, 0), (width-1, 0), (width-1, height-1), (0, height-1)])
    corners = np.float32([(104, 62), (618, 35), (640, 512), (63, 537)])
    transform = cv2.getPerspectiveTransform(source, corners)
    return cv2.warpPerspective(frame, transform, (704, 576), borderValue=(76, 79, 78))


def main() -> None:
    destination = Path(".local/campioni")
    destination.mkdir(parents=True, exist_ok=True)
    board = chess.Board()
    empty = sample({})
    initial = sample(board.piece_map())
    calibration = Calibration.detect(empty)
    model = ColorModel.fit(empty, initial, board.piece_map(), calibration)
    save_profile(destination / "profilo-ottico.json", calibration, model)
    board.push_uci("e2e4")
    moved = sample(board.piece_map())
    for name, frame in (("01-tavola-vuota", empty), ("02-iniziale", initial), ("03-e2e4", moved)):
        ok, png = cv2.imencode(".png", frame)
        if not ok:
            raise RuntimeError("Codifica PNG fallita.")
        png.tofile(destination / f"{name}.png")
    path = destination / "e2e4.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 20, (704, 576))
    if not writer.isOpened():
        raise RuntimeError("Codec MJPEG non disponibile.")
    try:
        for frame in (initial, moved):
            for _ in range(35):
                writer.write(frame)
    finally:
        writer.release()
    print(destination.resolve())


if __name__ == "__main__":
    main()
