"""Misura la visione dal vivo e verifica partite assistite con fotogrammi sintetici."""
from __future__ import annotations

import argparse
from pathlib import Path
from threading import Event
from time import perf_counter, sleep
from unittest.mock import patch

import chess
from chess.engine import Limit, SimpleEngine
import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from robochess.autonomy import RecognitionMode
from robochess.engine import locate_engine
from robochess.game import Game, write_json
from robochess.geometry import MotionProfile
from robochess.live_vision import detect_board, grid_alignment
from robochess.optics import OpticalStability, OpticalState, Optics, StabilitySettings, TypeModel
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import Calibration, ColorModel, VideoCamera, colors, render_scene
from robochess.vision_panel import VisionPanel, WebcamStream


def setup(width=1920,height=1080):
    corners = np.float32([(width*.20,height*.08),(width*.82,height*.16),
                          (width*.76,height*.91),(width*.16,height*.85)])
    transform = cv2.getPerspectiveTransform(np.float32([(0,0),(511,0),(511,511),(0,511)]),corners)

    def picture(pieces):
        return cv2.warpPerspective(render_scene(pieces),transform,(width,height),borderValue=(35,37,42))

    initial = chess.Board().piece_map()
    empty, filled = picture({}),picture(initial)
    calibration = Calibration.from_corners(empty,corners.tolist())
    model = ColorModel.fit(empty,filled,initial,calibration)
    kind = TypeModel.fit([(filled,initial)],calibration,model)
    return picture, Optics(calibration,model,kind)


def distribution(samples) -> dict:
    return {f"p{percentile}":round(float(np.percentile(samples,percentile)),3)
            for percentile in (50,95,100)}


def stream_benchmark(picture, optics, duration=6.) -> dict:
    # Il doppio imita un dispositivo che produce fotogrammi a 30 Hz e non apre periferiche.
    app = QApplication.instance() or QApplication([])
    image = picture(chess.Board().piece_map())
    analysis_ms, heartbeat = [], []
    closed = Event()

    class Source:
        backend = "Sorgente sintetica 30 Hz"
        count = 0

        def __init__(self):
            self.last = perf_counter()

        def read(self):
            wait = max(0.,1/30-(perf_counter()-self.last))
            sleep(wait)
            self.last = perf_counter()
            self.count += 1
            return image.copy()

        def close(self):
            closed.set()

    panel = VisionPanel(lambda sample:None,lambda message:None)
    panel.resize(1120,720)
    panel.show()
    panel.calibration,panel.model,panel.type_model = optics.calibration,optics.model,optics.type_model
    original = panel.display

    def display(frame, reading=None, **kwargs):
        if reading:
            analysis_ms.append(reading.elapsed_ms)
        original(frame,reading,**kwargs)

    panel.display = display
    started = perf_counter()
    with patch.object(VideoCamera,"from_device",lambda *args,**kwargs:Source()):
        stream = WebcamStream(0)
        panel.video, panel.live = stream, True
        panel.start_stream()
        previous = perf_counter()
        while perf_counter()-started < duration:
            app.processEvents()
            now = perf_counter()
            heartbeat.append((now-previous)*1000)
            previous = now
            sleep(.004)
        elapsed = perf_counter()-started
        fps = stream.measured_fps
        full_frames = panel.frame_number
        panel.shutdown()
        panel.close()
        assert closed.wait(2)
    assert fps and analysis_ms and full_frames == len(analysis_ms)
    return {"seconds":round(elapsed,2),"input_fps":round(fps,2),"analysis_fps":round(full_frames/elapsed,2),
            "analysis_ms":distribution(analysis_ms),"qt_heartbeat_ms":distribution(heartbeat),
            "size":[image.shape[1],image.shape[0]],"analyzed":full_frames}


def assisted_game(picture, optics, engine, fen, human, max_plies=130):
    board = chess.Board(fen)
    game = PhysicalGame(Game(board),human,MotionProfile())
    gate = OpticalStability(StabilitySettings(frames=3,seconds=.25))
    clock = 0.
    engine_times, times = [], []
    inferred, verified, type_reviews = 0, 0, 0
    checked = found = occupied = visually_typed = correct_types = 0
    error = ""

    def feed(expected):
        nonlocal clock, checked, found, occupied, visually_typed, correct_types
        frame = picture(expected.piece_map())
        for _ in range(5):
            clock += .14
            reading = optics.read(frame)
            times.append(reading.elapsed_ms)
            if gate.update(reading,clock) is OpticalState.STABLE:
                if grid_alignment(reading.rectified) < .36:
                    raise ValueError("Griglia sintetica disallineata.")
                game.observe(reading,RecognitionMode.MANUAL)
                expected_colors = colors(expected.piece_map())
                checked += 64
                occupied += len(expected_colors)
                found += sum(reading.assessment.pieces.get(s)==expected_colors.get(s)
                             and s not in reading.assessment.uncertain for s in chess.SQUARES)
                visually_typed += len(reading.types)
                correct_types += sum(expected.piece_type_at(s)==kind for s,kind in reading.types.items())
                return
        raise ValueError("Posizione mai stabile.")

    def play(nodes):
        started = perf_counter()
        move = engine.play(board,Limit(nodes=nodes),game=game).move
        engine_times.append((perf_counter()-started)*1000)
        return move

    try:
        feed(board)
        if game.sync_conflict:
            game.complete_sync(verified_types=True)
            type_reviews += 1
        for _ in range(max_plies):
            if game.game.finished:
                break
            player = board.turn == human
            move = play(100 if player else 1300)
            if not player:
                game.request(move)
                if game.unavailable:
                    raise game.unavailable
                assert game.phase is PhysicalPhase.REPLY and game.requested == move
            expected = board.copy()
            expected.push(move)
            feed(expected)
            if game.proposal is None or move not in game.proposal.moves:
                raise ValueError(f"{move.uci()} · {game.status}")
            conflicts = bool(game.proposal.conflicts)
            game.confirm(move,verified_types=conflicts)
            type_reviews += conflicts
            game.stock.verify(board,game.profile)
            inferred += player
            verified += not player
    except ValueError as exc:
        error = str(exc)
    if not game.game.finished and not error:
        error = "Limite di semimosse."
    return {"initial_fen":fen,"human":"bianco" if human else "nero","result":game.game.result,
            "uci":[m.uci() for m in board.move_stack],"error":error,"human_moves":inferred,
            "replies_verified":verified,"type_reviews":type_reviews,"originals":len(game.stock.records),
            "analysis_ms":distribution(times),"stockfish_ms":distribution(engine_times),
            "squares_correct":found,"squares_checked":checked,"occupied_checked":occupied,"visual_types":visually_typed,
            "visual_types_correct":correct_types}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine",default=locate_engine())
    parser.add_argument("--out",type=Path,default=Path(".local/live-chess-041.json"))
    args = parser.parse_args()
    if not args.engine:
        parser.error("Selezionare Stockfish locale.")
    picture,optics = setup()
    detections = []
    for full in (False,True):
        frame = picture(chess.Board().piece_map() if full else {})
        start = perf_counter()
        calibration = detect_board(frame)
        detections.append({"populated":full,"ms":round((perf_counter()-start)*1000,2),
                           "grid_alignment":round(grid_alignment(calibration.rectify(frame)),3)})
    with SimpleEngine.popen_uci(args.engine) as engine:
        games = [assisted_game(picture,optics,engine,*pair) for pair in (
            (chess.STARTING_FEN,chess.WHITE),
            ("7k/5K2/8/6Q1/8/8/8/8 w - - 0 1",chess.BLACK),
            ("7k/8/4K3/5Q2/8/8/8/8 w - - 0 1",chess.WHITE),
        )]
        name = engine.id.get("name","Stockfish")
    report = {"source":"fotogrammi sintetici OpenCV, Windows senza webcam",
              "stockfish":name,"detection":detections,"stream":stream_benchmark(picture,optics),
              "games":games}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    write_json(args.out,report)
    print(args.out)
    for game in games:
        print(game["result"],len(game["uci"]),game["error"])
    print(report["stream"])
    return 0 if sum(g["result"] != "*" for g in games) >= 2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
