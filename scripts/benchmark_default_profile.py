"""Benchmark locale di ChessQ Lite V6 su segmenti video annotati."""
from __future__ import annotations

import argparse
from collections import Counter, deque
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import chess
import cv2
import numpy as np

from robochess.autonomy import RecognitionMode
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.neural_vision import ChessQLiteClassifier, NeuralFreeOptics
from robochess.optics import OpticalStability, OpticalState, StabilitySettings, guard_neural_changes
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import Calibration
from scripts.verify_recorded_vision import score_events


def symbols(reading):
    return tuple(
        chess.Piece(reading.types[square], reading.assessment.pieces[square]).symbol()
        if square in reading.types else "." for square in chess.SQUARES
    )


def frames(video, moves, duration):
    """Sample the initial position, hand motion and settled positions at 5 Hz."""
    windows = [(0., moves[0]["begin"]), *(
        (move["begin"], moves[i+1]["begin"] if i+1 < len(moves) else duration)
        for i, move in enumerate(moves)
    )]
    capture = cv2.VideoCapture(str(video))
    try:
        if not capture.isOpened():
            raise ValueError(f"Filmato illeggibile: {video}")
        fps = capture.get(cv2.CAP_PROP_FPS)
        for start, end in windows:
            # Cap long pauses without dropping annotated hand motion.
            times = np.arange(max(start, end-2.), end, .20)
            for seconds in times:
                capture.set(cv2.CAP_PROP_POS_FRAMES, round(seconds*fps))
                valid, frame = capture.read()
                if not valid:
                    raise ValueError(f"Fotogramma illeggibile a {seconds:.3f} s.")
                yield float(seconds), frame
    finally:
        capture.release()


def measure(manifest, models, limit):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    moves = data["moves"][:limit]
    end = data["moves"][limit]["begin"] if limit < len(data["moves"]) else data["duration"]
    video = manifest.parent / data["video"]
    board = chess.Board()
    strategies = {}
    for name, settings, stride in (
        ("Default", StabilitySettings(seconds=.75), 1),
        ("Un fotogramma su due", StabilitySettings(seconds=.75), 2),
        ("Cinque fotogrammi", StabilitySettings(frames=5, seconds=.75), 1),
    ):
        strategies[name] = (PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=True),
                            OpticalStability(settings), stride, [], Counter())
    counts, snapshots, wall, cpu = Counter(), [], [], []
    reader = None
    next_move = 0
    for ordinal, (seconds, frame) in enumerate(frames(video, moves, end)):
        if reader is None:
            geometry = Calibration.from_corners(frame, data["corners"])
            reader = NeuralFreeOptics(geometry, "ChessQ Lite V6", models)
        t0, cpu0 = perf_counter(), process_time()
        reading = reader.read(frame)
        wall.append((perf_counter()-t0)*1000)
        cpu.append((process_time()-cpu0)*1000)
        signature = "".join(symbols(reading))
        snapshots.append([round(seconds, 6), signature, list(reading.assessment.uncertain),
                          list(np.round(reading.assessment.scores, 6))])
        while next_move < len(moves) and seconds >= moves[next_move]["visible"]:
            board.push_uci(moves[next_move]["uci"])
            next_move += 1
        hand = next_move < len(moves) and moves[next_move]["begin"] <= seconds < moves[next_move]["visible"]
        if not hand:
            expected = tuple(board.piece_at(s).symbol() if board.piece_at(s) else "." for s in chess.SQUARES)
            counts["fotogrammi"] += 1
            counts["posizioni_esatte"] += signature == "".join(expected)
            counts["caselle_esatte"] += sum(a == b for a, b in zip(signature, expected))
            counts["pezzi_attesi"] += sum(piece != "." for piece in expected)
            counts["pezzi_corretti"] += sum(a == b != "." for a, b in zip(signature, expected))
            counts["falsi_positivi"] += sum(a != "." == b for a, b in zip(signature, expected))
            counts["falsi_negativi"] += sum(a == "." != b for a, b in zip(signature, expected))
        for game, gate, stride, events, states in strategies.values():
            if ordinal % stride:
                continue
            current = (guard_neural_changes(reading, game.confirmed_image, game.board.piece_map())
                       if game.confirmed_image is not None else reading)
            current = replace(current, neural_support=tuple(sorted(current.types)))
            state = gate.update(current, seconds)
            states["fotogrammi_inferenza"] += 1
            if hand and state is OpticalState.OCCLUDED:
                states["occlusioni_segnalate"] += 1
            if state is OpticalState.STABLE:
                move = game.observe(current, RecognitionMode.AUTO)
                if move:
                    events.append({"uci": move.uci(), "seconds": seconds})
                    gate.reset()
    return {
        "video": video.name, "pesi_sha256": ChessQLiteClassifier.digest,
        "conteggi": dict(counts), "mediana_inferenza_ms": median(wall), "mediana_cpu_ms": median(cpu),
        "firma_letture": sha256(json.dumps(snapshots, separators=(",", ":")).encode()).hexdigest(),
        "strategie": {name: {**states, **score_events(moves, events, end)}
                      for name, (_, _, _, events, states) in strategies.items()},
    }


def paced_replay(manifest, models, limit):
    from robochess.vision_panel import ASSISTED_STABILITY, VisionPanel

    data = json.loads(manifest.read_text(encoding="utf-8"))
    moves = data["moves"][:limit]
    end = data["moves"][limit]["begin"] if limit < len(data["moves"]) else data["duration"]
    windows = [(0., moves[0]["begin"]), *(
        (move["visible"], moves[i+1]["begin"] if i+1 < len(moves) else end)
        for i, move in enumerate(moves)
    )]
    capture = cv2.VideoCapture(str(manifest.parent / data["video"]))
    game = PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=True)
    gate = OpticalStability(ASSISTED_STABILITY)
    inferred = []
    geometry = None
    expected = [m["uci"] for m in moves]
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        for index, (start, stop) in enumerate(windows):
            first, last = int(np.ceil(start*fps)), int(np.ceil(stop*fps))-1
            if last-first < 2:
                raise ValueError("Sequenza troppo corta per tre fotogrammi distinti.")
            positions = np.unique(np.linspace(first, last, min(last-first+1, 5), dtype=int))
            for ordinal, position in enumerate(positions):
                capture.set(cv2.CAP_PROP_POS_FRAMES, int(position))
                ok, frame = capture.read()
                if not ok:
                    raise ValueError("Fotogramma di verifica illeggibile.")
                _, reading, score, _, detected = VisionPanel.process_frame(
                    frame, geometry, True, geometry is None,
                    assisted=("ChessQ Lite V6", models, False, None),
                )
                geometry = detected or geometry
                if reading is None or score < .36:
                    gate.reset()
                    continue
                if game.confirmed_image is not None:
                    reading = guard_neural_changes(reading, game.confirmed_image, game.board.piece_map())
                reading = replace(reading, neural_support=tuple(sorted(reading.types)))
                if gate.update(reading, index*4 + ordinal*.45) is OpticalState.STABLE:
                    move = game.observe(reading, RecognitionMode.AUTO)
                    if move:
                        inferred.append(move.uci())
                        gate.reset()
        return {"video": data["video"], "attese": expected, "confermate": inferred,
                "esatta": inferred == expected, "geometria_automatica": geometry is not None}
    finally:
        capture.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", nargs="+", type=Path)
    parser.add_argument("--models", type=Path, default=Path(".local/model-evaluation"))
    parser.add_argument("--moves", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--paced", action="store_true")
    args = parser.parse_args()
    results = []
    for manifest in args.manifests:
        run = paced_replay if args.paced else measure
        result = run(manifest, args.models, args.moves)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
