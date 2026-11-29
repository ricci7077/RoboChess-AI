"""Dati annotati e metriche ottiche riproducibili, con indice di foto locali."""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import random
from statistics import median, quantiles
from time import perf_counter

import chess
import cv2
import numpy as np

from robochess.game import write_json
from robochess.geometry import MotionProfile
from robochess.inventory import PromotionUnavailable
from robochess.kinematics import ArmModel
from robochess.motion import Simulator
from robochess.virtual_camera import VirtualCamera, VirtualCameraSettings
from robochess.vision import AmbiguousMove, VisionError, colors, infer_move


SCENES = {
    "pulita": {},
    "legno": {"wood": .7},
    "rumore": {"noise": 4.},
    "luce": {"light": 1.10},
    "ombra": {"shadow": .35},
    "riflesso": {"glare": .35},
    "sfocata": {"blur": 3.0},
    "inclinata": {"x_offset": 24., "y_offset": -20., "roll": 12., "altitude": 860.},
    "pezzi": {},
    "mano": {},
    "braccio": {"overlay_arm":True},
}


def labelled_positions(seed: int, turns: int) -> list[tuple[chess.Board,chess.Move,dict]]:
    rng = random.Random(seed)
    board = chess.Board()
    sim = Simulator(board)
    result = []
    for _ in range(turns):
        if board.is_game_over():
            break
        before = board.copy(stack=False)
        move = rng.choice(list(board.legal_moves))
        try:
            sim.sync_human(board,move)
        except PromotionUnavailable:
            break
        board.push(move)
        result.append((before,move,sim.inventory))
    return result


def annotations(inventory) -> dict:
    return {site:piece.symbol() for site,piece in sorted(inventory.items())}


def collect(directory: Path, count: int, save_images: bool) -> dict:
    folders = directory/"images"
    if save_images:
        folders.mkdir(parents=True,exist_ok=True)
    records, splits, positions = [], {"train":[],"validation":[],"test":[]}, {}
    seen = set()
    for name,seed in (("train",29),("validation",73),("test",127)):
        for board,move,inventory in labelled_positions(seed,count+10):
            after = board.copy(stack=False)
            after.push(move)
            key = after.board_fen()
            if key in seen:
                continue
            seen.add(key)
            splits[name].append(key)
            positions[key] = (board,move,inventory,after)
            if len(splits[name]) == count:
                break
    profile = MotionProfile()
    arm = ArmModel.from_profile(profile).inverse((*profile.square_xyz(chess.D4)[:2],profile.safe_z))
    for scenario,changes in SCENES.items():
        settings = VirtualCameraSettings(**changes)
        clean = replace(settings,light=1.,noise=0.,blur=0.,glare=0.,shadow=0.,wood=0.,overlay_arm=False)
        varied = replace(profile,heights=tuple(.93*h for h in profile.heights),
                         radii=tuple(.94*r for r in profile.radii)) if scenario == "pezzi" else profile
        camera = VirtualCamera(varied,settings)
        optics,trays = VirtualCamera(profile,clean).calibrate(training=True)
        for split,keys in splits.items():
            if not save_images and split != "test":
                continue
            for index,key in enumerate(keys):
                before,move,inventory,after = positions[key]
                occ = ()
                if scenario == "mano":
                    quad = np.float32(camera.corners)
                    lo,hi = quad.min(axis=0),quad.max(axis=0)
                    middle = (lo+hi)/2
                    x,y = middle
                    span = (hi-lo)*.27
                    occ = ((x-span[0],y-span[1]),(x+span[0],y-span[1]*.38),
                           (x+span[0]*.6,y+span[1]),(x-span[0]*.62,y+span[1]*.8))
                start = perf_counter()
                frame = camera.render(inventory,arm,occluder=occ)
                render_ms = (perf_counter()-start)*1000
                reading = optics.read(frame)
                expected = colors(after.piece_map())
                actual = reading.assessment.pieces
                comparable = actual.keys() & expected.keys()
                typed = reading.types.keys() & expected.keys()
                uncertain = reading.assessment.uncertain
                try:
                    recognized = infer_move(before,reading.assessment.require_clear()).uci()
                    move_status = "correct" if recognized == move.uci() else "wrong"
                except AmbiguousMove:
                    move_status = "ambiguous"
                except VisionError:
                    move_status = "rejected"
                filename = f"{split}-{scenario}-{index:03d}.png"
                if save_images:
                    success, encoded = cv2.imencode(".png",frame)
                    if not success:
                        raise RuntimeError("Codifica PNG non riuscita.")
                    encoded.tofile(folders/filename)
                records.append({"source":"synthetic","split":split,"scenario":scenario,"camera":asdict(settings),
                                "image":f"images/{filename}" if save_images else None,
                                "before":before.fen(),"after":after.fen(),"move":move.uci(),
                                "inventory":annotations(inventory),"corners":camera.corners,
                                "occluder":tuple(tuple(map(float,p)) for p in occ),
                                "classifiable":64-len(uncertain),"occluded":len(reading.assessment.occluded),
                                "occupied":len(expected),"true_occupied":len(comparable),
                                "false_occupied":len(actual.keys()-expected.keys()),
                                "correct_empty":64-len(expected.keys()|actual.keys()|set(uncertain)),
                                "correct_color":sum(actual[s]==expected[s] for s in comparable),
                                "type_count":len(typed),
                                "correct_type":sum(reading.types[s]==after.piece_type_at(s) for s in typed),
                                "move_status":move_status,"render_ms":render_ms,"optical_ms":reading.elapsed_ms,
                                "slot_mismatches":trays.differences(frame,inventory)})
    tests = [item for item in records if item["split"]=="test"]
    return {"format":1,"provenance":"synthetic","split_counts":{k:len(v) for k,v in splits.items()},
            "records":records,"summary":{name:metrics([r for r in tests if r["scenario"]==name])
                                         for name in SCENES}}


def metrics(records: list[dict]) -> dict:
    def sum_key(key):
        return sum(r[key] for r in records)
    occupied, match, false = map(sum_key,("occupied","true_occupied","false_occupied"))
    typed = sum_key("type_count")
    times = [r["optical_ms"] for r in records]
    return {"images":len(records),"squares":len(records)*64,"classified":sum_key("classifiable"),
            "occupancy_accuracy":(match+sum_key("correct_empty"))/(len(records)*64),
            "occupancy_precision":match/(match+false) if match+false else None,
            "occupancy_recall":match/occupied,"false_positive":false,"false_negative":occupied-match,
            "color_accuracy":sum_key("correct_color")/match if match else None,
            "type_coverage":typed/occupied,"type_accuracy":sum_key("correct_type")/typed if typed else None,
            "moves":{name:sum(r["move_status"]==name for r in records)
                     for name in ("correct","wrong","ambiguous","rejected")},
            "frames_with_slot_error":sum(bool(r["slot_mismatches"]) for r in records),
            "optical_median_ms":median(times),"optical_p95_ms":quantiles(times,n=20,method="inclusive")[18],
            "render_median_ms":median(r["render_ms"] for r in records)}


def index_photos(manifest: Path) -> dict:
    source = json.loads(manifest.read_text(encoding="utf-8"))
    entries = []
    for record in source:
        image = (manifest.parent/record["image"]).resolve()
        frame = cv2.imdecode(np.fromfile(image,dtype=np.uint8),cv2.IMREAD_COLOR)
        board = chess.Board(record["fen"])
        if frame is None or not board.is_valid() or board.chess960:
            raise ValueError("Fotografia o posizione non valida nel manifest.")
        entries.append({"image":record["image"],"size":list(frame.shape[:2][::-1]),"fen":board.fen(),
                        "inventory":annotations({chess.square_name(s):p for s,p in board.piece_map().items()}),
                        "source":"real-unverified","scene":record["scene"]})
    return {"format":1,"provenance":"real-unverified","records":entries}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path(".local/dataset-040"))
    parser.add_argument("--count",type=int,default=10)
    parser.add_argument("--images",action="store_true")
    parser.add_argument("--photos",type=Path)
    args = parser.parse_args()
    if not 2 <= args.count <= 100:
        parser.error("Numero di immagini per scena compreso tra 2 e 100.")
    args.out.mkdir(parents=True,exist_ok=True)
    result = index_photos(args.photos) if args.photos else collect(args.out,args.count,args.images)
    write_json(args.out/("foto-locali.json" if args.photos else "evidenze.json"),result)


if __name__ == "__main__":
    main()
