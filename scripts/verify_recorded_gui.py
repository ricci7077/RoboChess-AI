"""Riproduce un filmato annotato nel percorso normale di RoboChess per Windows."""
from __future__ import annotations

import argparse
from itertools import chain
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from robochess.gui import MainWindow
from robochess.optics import OpticalStability, StabilitySettings
from robochess.vision import Calibration

from .verify_recorded_vision import frames, score_events


class RecordedSource:
    def __init__(self, first):
        self.current = first

    def read(self):
        return self.current

    def close(self) -> None:
        pass


def verify(manifest: Path, settle: float, workspace: Path, *, annotated_geometry: bool = False) -> dict:
    case = json.loads(manifest.read_text(encoding="utf-8"))
    region = case["region"]
    clip = frames(manifest.parent / case["video"], region, case["rate"], case["duration"])
    timestamp, first = next(clip)
    source = RecordedSource(first)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory(prefix="robochess-replay-", dir=workspace) as temporary:
        window = MainWindow(preferences=Path(temporary) / "preferences.json")
        panel = window.optics
        panel.hybrid_confirmation.setChecked(True)
        panel.physical_stability = StabilitySettings(seconds=settle)
        panel.physical_gate = OpticalStability(panel.physical_stability)
        panel.video = source
        panel.live = True
        if annotated_geometry:
            left, top = region[:2]
            panel.calibration = Calibration.from_corners(first, [(x-left, y-top) for x, y in case["corners"]])
        history, emitted = [], []
        try:
            with patch("robochess.vision_panel.monotonic", lambda: timestamp+10.):
                panel.request_starting_position()
                for timestamp, frame in chain(((timestamp, first),), clip):
                    source.current = frame
                    panel.next_frame()
                    if window.physical is not None:
                        current = [move.uci() for move in window.physical.board.move_stack]
                        for index, move in enumerate(current[len(history):]):
                            emitted.append({"uci": move, "seconds": round(timestamp, 6),
                                            "recovered": len(current)-len(history) == 2 and index == 0})
                        history = current
            return {"video": case["video"], "stabilizzazione_s": settle, "geometria_annotata": annotated_geometry,
                    "profilo_classico": panel.model is not None, "cronologia": history,
                    **score_events(case["moves"], emitted, case["duration"])}
        finally:
            clip.close()
            window.close()
            app.processEvents()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--settle", type=float, default=.75)
    parser.add_argument("--annotated-geometry", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.manifest, args.settle, args.output.parent, annotated_geometry=args.annotated_geometry)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
