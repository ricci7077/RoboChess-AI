"""Confronta i lettori di RoboChess su un filmato con mosse annotate."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import chess
import cv2

from robochess.autonomy import RecognitionMode
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.live_vision import starting_optics
from robochess.neural_vision import NEURAL_MODELS, NeuralFreeOptics
from robochess.optics import OpticalState, OpticalStability, StabilitySettings, guard_neural_changes
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import Calibration, VisionError
from robochess.vision_panel import VisionPanel


def frames(path: Path, region: tuple[int, int, int, int], rate: float, duration: float):
    video = cv2.VideoCapture(str(path))
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        if not video.isOpened() or not 0 < rate <= fps:
            raise ValueError(f"Sorgente non leggibile o frequenza di campionamento non valida: {path}.")
        left, top, right, bottom = region
        if not 0 <= left < right <= video.get(cv2.CAP_PROP_FRAME_WIDTH) or not (
            0 <= top < bottom <= video.get(cv2.CAP_PROP_FRAME_HEIGHT)
        ):
            raise ValueError("Ritaglio fuori dal filmato.")
        index, sample_index, next_index = 0, 0, 0
        while index / fps < duration and video.grab():
            if index == next_index:
                ok, frame = video.retrieve()
                if not ok:
                    raise ValueError(f"Fotogramma illeggibile: {index}.")
                yield index / fps, frame[top:bottom, left:right].copy()
                sample_index += 1
                next_index = round(sample_index * fps / rate)
            index += 1
    finally:
        video.release()


def score_events(expected: list[dict], emitted: list[dict], duration: float) -> dict:
    matched = {}
    mistakes = []
    for ordinal, event in enumerate(emitted):
        recovered = bool(event.get("recovered"))
        span = 2 if recovered else 1
        eligible = [i for i, move in enumerate(expected)
                    if i not in matched and move["uci"] == event["uci"]
                    and move["begin"] <= event["seconds"] <
                    (expected[i+span]["begin"] if i+span < len(expected) else duration)
                    and (not recovered or i+1 < len(expected) and ordinal+1 < len(emitted)
                         and expected[i+1]["begin"] <= event["seconds"] == emitted[ordinal+1]["seconds"]
                         and expected[i+1]["uci"] == emitted[ordinal+1]["uci"])]
        if eligible:
            matched[eligible[0]] = event
        else:
            mistakes.append(event)
    delays = [max(0., event["seconds"] - expected[index]["visible"]) for index, event in matched.items()]
    return {"attese": len(expected), "corrette": len(matched), "errate": len(mistakes),
            "mancate": [entry["uci"] for i, entry in enumerate(expected) if i not in matched],
            "recuperate": sum(bool(event.get("recovered")) for event in matched.values()),
            "false_conferme": mistakes,
            "mediana_dopo_posa_s": median(delays) if delays else None, "eventi": emitted}


def measure(label, samples, optics, expected, duration, *, settle, models=None, classical=False, guard=False,
            rapid=False):
    game = PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=True)
    gate = OpticalStability(StabilitySettings(seconds=settle))
    states = Counter()
    steps, costs = [], []
    first_sync = None
    for timestamp, frame in samples:
        start, start_cpu = perf_counter(), process_time()
        confirmed = (game.board.piece_map() if rapid and game.confirmed_image is not None else None)
        _, reading, geometry, _, _ = VisionPanel.process_frame(
            frame, optics, True, False, alignment_reference=game.confirmed_image,
            hybrid_models=models, neural_reference=confirmed,
        )
        if geometry is not None and geometry < .36:
            gate.reset()
            game.rapid_gate.reset()
            state = "Griglia non verificata"
        elif reading is not None:
            if classical and optics.model.foreground and not reading.pixel_guarded:
                reading = game.refine_reading(reading, optics.model)
            if guard and game.confirmed_image is not None and not reading.pixel_guarded:
                reading = guard_neural_changes(reading, game.confirmed_image, game.board.piece_map())
            state = gate.update(reading, timestamp).value
            move = None
            if state == OpticalState.STABLE.value:
                move = game.observe(reading, RecognitionMode.AUTO)
                if first_sync is None and game.phase is not PhysicalPhase.SYNC:
                    first_sync = timestamp
                if move:
                    steps.append({"uci": move.uci(), "seconds": round(timestamp, 6)})
            if rapid:
                pair = game.observe_rapid_pair(reading, RecognitionMode.AUTO, timestamp, gate.settings) if not move else ()
                for index, recovered in enumerate(pair):
                    steps.append({"uci": recovered.uci(), "seconds": round(timestamp, 6), "recovered": index == 0})
                if pair and classical:
                    calibration = reading.rectified_calibration or optics.calibration
                    optics = NeuralFreeOptics(calibration, NEURAL_MODELS[3], models)
                    classical, guard = False, True
                if move or pair:
                    gate.reset()
        else:
            state = "Lettura assente"
        states[state] += 1
        costs.append(((perf_counter() - start)*1000, (process_time()-start_cpu)*1000))
    return {"modello": label, "stati": dict(states), "sincronizzazione_s": first_sync,
            "mediana_ms": median(wall for wall, _ in costs), "mediana_cpu_ms": median(cpu for _, cpu in costs),
            **score_events(expected, steps, duration)}


def verify(manifest: Path, models: Path, settle: float = .25, rapid_only: bool = False) -> dict:
    case = json.loads(manifest.read_text(encoding="utf-8"))
    path = manifest.parent / case["video"]
    duration = case["duration"]
    expected = case["moves"]
    if not expected or not 0 <= expected[0]["begin"] < duration:
        raise ValueError("Il segmento deve contenere almeno una mossa annotata.")
    board = chess.Board()
    for move in expected:
        board.push_uci(move["uci"])
    corners = [(x-case["region"][0], y-case["region"][1]) for x, y in case["corners"]]
    rate = case["rate"]
    region = tuple(case["region"])
    classic = calibration = None
    with_frames = frames(path, region, rate, duration)
    try:
        for timestamp, frame in with_frames:
            if calibration is None:
                calibration = Calibration.from_corners(frame, corners)
            if timestamp >= expected[0]["begin"]:
                break
            try:
                classic = starting_optics(frame, calibration)
                break
            except VisionError:
                continue
    finally:
        with_frames.close()
    if calibration is None:
        raise ValueError("Filmato senza fotogrammi.")
    results = []
    neural = NeuralFreeOptics(calibration, NEURAL_MODELS[3], models)
    options = (("classica 0.4.1", classic, None, False, False),
               ("ChessCam MobileNetV4 v2", neural, None, False, False),
               ("ibrida con CrispChess", classic, models, False, False),
               ("ChessCam con verifica dei pixel", neural, None, True, False),
               ("ChessCam con recupero", neural, None, True, True),
               ("ibrida con recupero", classic, models, False, True))
    for label, optics, hybrid, guard, rapid in options[-2:] if rapid_only else options:
        if optics is None:
            result = {"modello": label, "inizializzazione": "Rifiutata su tutti i fotogrammi iniziali",
                      **score_events(expected, [], duration)}
        else:
            result = measure(label, frames(path, region, rate, duration), optics, expected, duration, models=hybrid,
                             classical=optics is classic, guard=guard, rapid=rapid, settle=settle)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return {"fonte": case["source"], "video": case["video"], "durata_s": duration,
            "fotogrammi": next(sum(result["stati"].values()) for result in results if "stati" in result),
            "frequenza_campionamento_hz": rate,
            "stabilizzazione_s": settle,
            "risultati": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--models", type=Path, default=Path(".local/model-evaluation"))
    parser.add_argument("--settle", type=float, default=.25)
    parser.add_argument("--rapid-only", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.manifest, args.models, args.settle, args.rapid_only)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
