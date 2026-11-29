"""Riproduce sequenze con webcam virtuale per confrontare le tre letture."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter, process_time

import chess
import numpy as np

from robochess.autonomy import RecognitionMode
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.neural_vision import NEURAL_MODELS, NeuralFreeOptics, hybrid_reading
from robochess.optics import OpticalState, OpticalStability, StabilitySettings, guard_neural_changes
from robochess.physical_game import PhysicalGame
from robochess.virtual_camera import VirtualCamera, VirtualCameraSettings
from robochess.vision import colors


def cases():
    for move in chess.Board().legal_moves:
        yield "apertura", chess.STARTING_FEN, move
    special = (
        ("arrocco", "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"),
        ("arrocco", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"),
        ("en passant", "k7/8/8/3pP3/8/8/8/7K w - d6 0 1", "e5d6"),
        ("cattura", "7k/8/8/3p4/4P3/8/8/K7 w - - 0 1", "e4d5"),
        ("promozione", "r6k/1P6/8/8/8/8/8/7K w - - 0 1", "b7a8n"),
        ("promozione", "7k/P7/8/8/8/8/8/7K w - - 0 1", "a7a8q"),
    )
    for family, fen, uci in special:
        yield family, fen, chess.Move.from_uci(uci)
    board, rng = chess.Board(), Random(42)
    for ply in range(24):
        move = rng.choice(tuple(board.legal_moves))
        if ply >= 12:
            yield "posizione successiva", board.fen(en_passant="fen"), move
        board.push(move)


def verify(models: Path, *, wood: float = .1, mobile_only: bool = False) -> dict:
    profile = MotionProfile()
    camera = VirtualCamera(profile, VirtualCameraSettings(
        width=704, height=576, altitude=570, y_offset=-75, diagonal_fov=51,
        glare=.04, shadow=.08, wood=wood,
    ))
    classic, _ = camera.calibrate()
    neural = NeuralFreeOptics(classic.calibration, NEURAL_MODELS[0], models)
    def hybrid(frame):
        return hybrid_reading(frame, classic.calibration, classic.read(frame), classic.model, models)
    readers = {"classica": classic.read, "neurale": neural.read, "ibrida": hybrid}
    if mobile_only:
        mobile = NeuralFreeOptics(classic.calibration, NEURAL_MODELS[3], models)
        readers = {"mobile": mobile.read, "mobile con verifica dei pixel": mobile.read}
    clock, summaries = 0., {}
    record = []
    for family, fen, move in cases():
        board = chess.Board(fen)
        after = board.copy(stack=False)
        after.push(move)
        gold = after.piece_map()
        start_image = camera.render({chess.square_name(s): p for s, p in board.piece_map().items()})
        end_image = camera.render({chess.square_name(s): p for s, p in gold.items()})
        corners = np.asarray(camera.corners)
        low, high = corners.min(axis=0), corners.max(axis=0)
        x1, y1 = low + (high-low)*.18
        x2, y2 = high - (high-low)*.12
        mask = tuple((round(x), round(y)) for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)))
        covered = camera.render({chess.square_name(s): p for s, p in gold.items()}, occluder=mask)
        rng = np.random.default_rng(429)
        sequence = [np.clip(image.astype(np.float32) + rng.normal(0, .9, image.shape[:2])[:, :, None],
                            0, 255).astype(np.uint8)
                    for image in [start_image]*4 + [covered]*4 + [end_image]*5]
        for name, read in readers.items():
            physical = PhysicalGame(Game(chess.Board(fen)), board.turn, profile, mirror=True)
            gate = OpticalStability(StabilitySettings(frames=3, seconds=.25))
            summary = summaries.setdefault(name, {"counts": Counter(), "wall": [], "cpu": [], "delay": []})
            counts = summary["counts"]
            counts["sequenze"] += 1
            registration = None
            for index, frame in enumerate(sequence):
                clock += .13
                started, cpu = perf_counter(), process_time()
                reading = read(frame)
                summary["wall"].append((perf_counter()-started)*1000)
                summary["cpu"].append((process_time()-cpu)*1000)
                if name in ("classica", "ibrida"):
                    reading = physical.refine_reading(reading, classic.model)
                if name == "mobile con verifica dei pixel" and physical.confirmed_image is not None:
                    reading = guard_neural_changes(reading, physical.confirmed_image, physical.board.piece_map())
                if gate.update(reading, clock) is OpticalState.STABLE:
                    committed = physical.observe(reading, RecognitionMode.AUTO)
                    if committed is not None:
                        registration = (committed, index)
                        break
            if registration:
                observed, index = registration
                outcome = "confermata" if observed == move and index >= 8 and move.promotion is None else "falsa conferma"
                if outcome == "confermata":
                    summary["delay"].append((index-8)*130)
            elif physical.proposal and move.promotion and move in physical.proposal.moves:
                outcome = "promozione da confermare"
            else:
                outcome = "non confermata"
            counts[outcome] += 1
            record.append({"scenario": family, "attesa": move.uci(), "modello": name, "esito": outcome,
                           "caselle_colore_corrette": sum(reading.assessment.pieces.get(s) == colors(gold).get(s)
                                                         and s not in reading.assessment.uncertain
                                                         for s in chess.SQUARES)})
    return {"dataset": "scena 3D sintetica", "seed": 42, "wood": wood, "sequenze": record, "sommario": {
        model: {"esiti": item["counts"], "mediana_fotogramma_ms": median(item["wall"]),
                "mediana_cpu_ms": median(item["cpu"]),
                "mediana_conferma_ms_simulati": median(item["delay"]) if item["delay"] else None}
        for model, item in summaries.items()
    }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=Path(".local/model-evaluation"))
    parser.add_argument("--wood", type=float, default=.1)
    parser.add_argument("--mobile-only", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.models, wood=args.wood, mobile_only=args.mobile_only)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["sommario"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
