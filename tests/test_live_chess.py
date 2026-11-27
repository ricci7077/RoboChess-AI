from dataclasses import replace
from threading import Event
from time import monotonic, sleep

import chess
import cv2
import numpy as np
import pytest

from robochess.autonomy import RecognitionMode
from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.live_vision import detect_board, grid_alignment, light_home_corner, load_live_profile, observed_fen, save_live_profile
from robochess.optics import Optics, TypeModel
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import Calibration, CameraOptions, ColorModel, VideoCamera, VisionError, colors, render_scene
from robochess.vision_panel import VisionPanel, WebcamStream


@pytest.fixture(scope="module")
def fixture_optics():
    board = chess.Board()
    empty, start = render_scene({}), render_scene(board.piece_map())
    calibration = Calibration.detect(empty)
    model = ColorModel.fit(empty,start,board.piece_map(),calibration)
    types = TypeModel.fit([(start,board.piece_map())],calibration,model)
    return Optics(calibration,model,types)


def test_live_profile_round_trip_and_fen(tmp_path, fixture_optics):
    path = tmp_path/"Profilo con accento à.json"
    options = CameraOptions(1920,1080,30,90,focus=23,backend=cv2.CAP_DSHOW)
    save_live_profile(path,fixture_optics,options,2)
    optics, actual, index = load_live_profile(path)
    assert (actual,index) == (options,2)
    np.testing.assert_array_equal(optics.type_model.samples,fixture_optics.type_model.samples)
    start = chess.Board()
    pieces, types = colors(start.piece_map()), {s:p.piece_type for s,p in start.piece_map().items()}
    assert observed_fen(pieces,types,True,"KQkq","-",0,1) == start.fen()
    with pytest.raises(VisionError):
        observed_fen(pieces,{},True,"KQkq","-",0,1)
    with pytest.raises(VisionError):
        observed_fen(pieces,types,True,"KQkq","-",0,0)


@pytest.mark.parametrize("populated", [False,True])
@pytest.mark.parametrize("width,height", [(640,480),(1920,1080)])
def test_automatic_board_with_perspective_and_illumination(populated,width,height):
    frame = render_scene(chess.Board().piece_map() if populated else {})
    expected = np.float32([(width*.16,height*.13),(width*.83,height*.18),
                           (width*.77,height*.87),(width*.11,height*.92)])
    transform = cv2.getPerspectiveTransform(np.float32([(0,0),(511,0),(511,511),(0,511)]),expected)
    image = cv2.warpPerspective(frame,transform,(width,height),borderValue=(38,40,45))
    image = cv2.convertScaleAbs(image,alpha=.87,beta=7)
    result = detect_board(image)
    assert np.max(np.linalg.norm(expected-np.asarray(result.corners),axis=1)) < width*.017
    assert grid_alignment(result.rectify(image)) > .6
    assert light_home_corner(result.rectify(image))
    assert not light_home_corner(result.rotated(1).rectify(image))
    shifted = np.roll(image,int(width*.034),axis=1)
    assert grid_alignment(result.rectify(shifted)) < .36


@pytest.mark.parametrize("fen,uci", [
    (chess.STARTING_FEN,"e2e4"),
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1","e8c8"),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1"),
    ("k7/8/8/3pP3/8/8/8/7K w - d6 0 1","e5d6"),
    ("7k/8/8/3p4/4P3/8/8/K7 w - - 0 1","e4d5"),
    ("r6k/1P6/8/8/8/8/8/7K w - - 0 1","b7a8n"),
    ("7k/P7/8/8/8/8/8/7K w - - 0 1","a7a8q"),
])
def test_manual_stockfish_reply_matches_only_requested_move(fixture_optics,fen,uci):
    board = chess.Board(fen)
    game = PhysicalGame(Game(board),not board.turn,MotionProfile())
    optics = replace(fixture_optics,type_model=None)
    mode = RecognitionMode.MANUAL

    def reading(position):
        return optics.read(render_scene(position.piece_map()))

    assert game.observe(reading(board),mode) is None
    assert game.phase is PhysicalPhase.ENGINE
    move = board.parse_uci(uci)
    game.request(move)
    assert game.phase is PhysicalPhase.REPLY and game.requested == move
    assert chess.square_name(move.from_square) in game.instructions()
    other = next((candidate for candidate in board.legal_moves
                  if (candidate.from_square,candidate.to_square) != (move.from_square,move.to_square)))
    wrong = board.copy()
    wrong.push(other)
    assert game.observe(reading(wrong),mode) is None
    assert not board.move_stack and game.proposal is None and "Replica diversa" in game.status
    expected = board.copy()
    expected.push(move)
    assert game.observe(reading(expected),mode) is None
    assert game.proposal.moves == (move,)
    game.confirm(move)
    assert board.fen() == expected.fen() and game.requested is None
    game.stock.verify(board,game.profile)
    assert len(game.stock.records) == 32


def test_promotions_require_confirmation_and_missing_original_blocks(fixture_optics):
    board = chess.Board("7k/P7/8/8/8/8/5Q2/7K w - - 0 1")
    game = PhysicalGame(Game(board),chess.WHITE,MotionProfile())
    optics = replace(fixture_optics,type_model=None)
    game.observe(optics.read(render_scene(board.piece_map())),RecognitionMode.AUTO)
    post = board.copy()
    promotion = post.push_uci("a7a8q")
    image = optics.read(render_scene(post.piece_map()))
    assert game.observe(image,RecognitionMode.AUTO) is None
    assert len(game.proposal.moves) == 4
    with pytest.raises(VisionError):
        game.confirm(chess.Move.from_uci("a7a8"))
    with pytest.raises(ValueError,match="manca il pezzo originale"):
        game.confirm(promotion)
    assert not board.move_stack and len(game.stock.records) == 32


def test_visual_type_conflict_can_only_be_overridden_explicitly(fixture_optics):
    board = chess.Board()
    game = PhysicalGame(Game(board),chess.BLACK,MotionProfile())
    start = fixture_optics.read(render_scene(board.piece_map()))
    conflict = replace(start,types={chess.B1:chess.BISHOP})
    game.observe(conflict,RecognitionMode.AUTO)
    assert game.phase is PhysicalPhase.SYNC and game.sync_conflict == (chess.B1,)
    with pytest.raises(VisionError):
        game.complete_sync()
    game.complete_sync(verified_types=True)
    move = chess.Move.from_uci("b1c3")
    game.request(move)
    post = board.copy()
    post.push(move)
    reading = fixture_optics.read(render_scene(post.piece_map()))
    reading = replace(reading,types={chess.C3:chess.BISHOP})
    assert game.observe(reading,RecognitionMode.AUTO) is None
    assert game.proposal.conflicts == (chess.C3,)
    with pytest.raises(VisionError):
        game.confirm(move)
    assert not board.move_stack
    assert game.confirm(move,verified_types=True) == move


def test_driver_backend_fallback_and_negotiation(monkeypatch):
    releases = []
    settings = []

    class Capture:
        def __init__(self,index,backend):
            assert index == 3
            self.backend = backend

        def isOpened(self):
            return self.backend == cv2.CAP_MSMF

        def getBackendName(self):
            return "MSMF"

        def set(self,prop,value):
            settings.append((prop,value))
            return prop != cv2.CAP_PROP_FOCUS

        def release(self):
            releases.append(self.backend)

    monkeypatch.setattr("robochess.vision.cv2.VideoCapture",Capture)
    monkeypatch.setattr("robochess.vision.sys.platform","win32")
    camera = VideoCamera.from_device(3,authorized=True,options=CameraOptions(1920,1080,30,focus=5))
    assert camera.backend == "MSMF" and camera.unsupported == ("messa a fuoco",)
    assert (cv2.CAP_PROP_FOCUS,5) in settings and (cv2.CAP_PROP_FPS,30) in settings
    camera.close()
    assert releases == [cv2.CAP_DSHOW,cv2.CAP_MSMF]


def test_device_search_releases_every_index_and_reads_no_images(monkeypatch):
    closed = []

    class Device:
        backend = "DSHOW"

        def __init__(self,index):
            self.index = index

        def close(self):
            closed.append(self.index)

    def open_device(index, *, authorized, options):
        assert authorized and options.backend == cv2.CAP_DSHOW
        if index not in (1,4):
            raise VisionError("dispositivo assente")
        return Device(index)

    monkeypatch.setattr(VideoCamera,"from_device",open_device)
    assert VisionPanel.scan_devices(CameraOptions(backend=cv2.CAP_DSHOW),Event()) == [(1,"DSHOW"),(4,"DSHOW")]
    assert closed == [1,4]


def test_capture_keeps_only_latest_while_analysis_is_slow(monkeypatch):
    closed = Event()
    reached = Event()

    class Device:
        count = 0

        def read(self):
            self.count += 1
            if self.count >= 5:
                reached.set()
            return np.full((40,40,3),self.count % 256,dtype=np.uint8)

        def close(self):
            closed.set()

    monkeypatch.setattr(VideoCamera,"from_device",lambda *args,**kwargs:Device())
    stream = WebcamStream(0)
    try:
        assert reached.wait(2)
        deadline = monotonic() + 1
        frame = stream.read()
        while (frame is None or int(frame[0,0,0]) < 5) and monotonic() < deadline:
            sleep(.004)
            frame = stream.read()
        assert int(frame[0,0,0]) >= 5 and stream.measured_fps > 0
    finally:
        stream.close()
    assert closed.wait(1)
