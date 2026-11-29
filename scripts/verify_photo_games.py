"""Misura posizioni e singoli passaggi sulle foto cronologiche di Oliver Butler."""
from __future__ import annotations

import argparse
from collections import Counter
from io import StringIO
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import chess
import chess.pgn
import cv2
import numpy as np

from robochess.autonomy import RecognitionMode
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.live_vision import starting_optics
from robochess.neural_vision import NEURAL_MODELS, NeuralFreeOptics
from robochess.optics import guard_neural_changes
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import Calibration, VisionError
from robochess.vision_panel import VisionPanel
from scripts.compare_neural_vision import open_image


def game_inputs(directory):
    lines = (directory / "moves.txt").read_text(encoding="utf-8-sig").splitlines()
    record = chess.pgn.read_game(StringIO("\n".join(lines[3:])))
    photos = sorted(directory.glob("*.jpg"))
    if record is None or record.errors or len(photos) != len(list(record.mainline_moves())) + 1:
        raise ValueError(f"Annotazioni e foto non corrispondono per {directory.name}.")
    top_left, top_right, bottom_left, bottom_right = np.asarray(lines[2].split(), dtype=float).reshape(4, 2)
    corners = [top_left, top_right, bottom_right, bottom_left]
    first = open_image(photos[0])
    calibration = Calibration.from_corners(first, corners).rotated(-int(lines[0]))
    return record, photos, first, calibration


def compare_game(directory, model_path):
    record, photos, first, geometry = game_inputs(directory)
    try:
        classic = starting_optics(first, geometry)
    except VisionError:
        classic = None
    neural = NeuralFreeOptics(geometry, NEURAL_MODELS[3], model_path)
    readers = (("classica 0.4.1", classic, None, False), ("ChessCam MobileNetV4 v2", neural, None, False),
               ("ibrida con CrispChess", classic, model_path, False),
               ("ChessCam con verifica dei pixel", neural, None, True))
    moves = list(record.mainline_moves())
    results = []
    for name, optics, hybrid, guard in readers:
        if optics is None:
            results.append({"modello": name, "disponibile": False, "posizioni": len(photos), "mosse": len(moves)})
            continue
        board, previous = record.board(), None
        summary, delays = Counter(), []
        for position, photo in enumerate(photos):
            before = board.copy(stack=False)
            move = moves[position-1] if position else None
            if move is not None:
                board.push(move)
            image = first if position == 0 else open_image(photo)
            begin = perf_counter()
            _, reading, score, _, _ = VisionPanel.process_frame(
                image, optics, True, False, alignment_reference=previous, hybrid_models=hybrid,
            )
            if reading is None or score is None or score < .36:
                summary["letture_assenti"] += 1
                previous = optics.calibration.rectify(image)
                continue
            game = PhysicalGame(Game(before), before.turn, MotionProfile(), mirror=True)
            game.phase, game.confirmed_image = PhysicalPhase.HUMAN, previous
            if previous is not None:
                if guard:
                    reading = guard_neural_changes(reading, previous, before.piece_map())
                elif optics is classic and optics.model.foreground:
                    reading = game.refine_reading(reading, optics.model)
            expected = board.piece_map()
            observed = {}
            unknown = set(reading.assessment.uncertain)
            for square in chess.SQUARES:
                color = reading.assessment.pieces.get(square)
                kind = reading.types.get(square)
                gold = expected.get(square)
                if square not in unknown:
                    if color == (gold.color if gold else None):
                        summary["caselle_colore_esatto"] += 1
                    if color is not None and kind:
                        observed[square] = chess.Piece(kind, color)
                    if observed.get(square) == gold and (color is None or kind):
                        summary["caselle_tipo_esatto"] += 1
            summary["posizioni_esatte"] += int(not unknown and observed == expected
                                             and len(observed) == len(reading.assessment.pieces))
            summary["caselle_incerte"] += len(unknown)
            if move is not None and not (reading.assessment.occluded or unknown):
                committed = game.observe(reading, RecognitionMode.AUTO)
                if committed:
                    summary["passaggi_esatti" if committed == move else "passaggi_errati"] += 1
                elif game.proposal and move in game.proposal.moves:
                    summary["proposte_pertinenti"] += 1
            delays.append((perf_counter() - begin)*1000)
            previous = optics.calibration.rectify(image)
        results.append({"modello": name, "disponibile": True, "posizioni": len(photos), "mosse": len(moves),
                        "mediana_ms": median(delays) if delays else None, **summary})
    return {"partita": directory.name, "risultati": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--models", type=Path, default=Path(".local/model-evaluation"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = []
    for game in sorted(args.directory.glob("Game *")):
        report = compare_game(game, args.models)
        result.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
