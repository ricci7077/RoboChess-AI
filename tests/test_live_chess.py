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
from robochess.live_vision import (detect_board, detect_starting_board, grid_alignment, light_home_corner,
                                  load_live_profile, observed_fen, save_live_profile)
from robochess.optics import Optics, StabilitySettings, TypeModel, guard_neural_changes, keep_unchanged_squares
from robochess.physical_game import PhysicalGame, PhysicalPhase
from robochess.vision import (BLACK_WOOD, WHITE_WOOD, Calibration, CameraOptions, ColorModel, VideoCamera,
                              VisionError, colors, render_scene)
from robochess.vision_panel import VisionPanel, WebcamStream


@pytest.fixture(scope="module")
def fixture_optics():
    board = chess.Board()
    empty, start = render_scene({}), render_scene(board.piece_map())
    calibration = Calibration.detect(empty)
    model = ColorModel.fit(empty,start,board.piece_map(),calibration)
    types = TypeModel.fit([(start,board.piece_map())],calibration,model)
    return Optics(calibration,model,types)


@pytest.mark.parametrize("mirror,mode,committed", [
    (True, RecognitionMode.AUTO, True),
    (True, RecognitionMode.MANUAL, False),
    (False, RecognitionMode.AUTO, False),
])
def test_rapid_pair_requires_repeated_visual_evidence_and_keeps_inventory(
        fixture_optics, mirror, mode, committed):
    physical = PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=mirror)
    initial = fixture_optics.read(render_scene(physical.board.piece_map()))
    physical.observe(initial, RecognitionMode.AUTO)
    after = physical.board.copy()
    moves = tuple(after.push_uci(move) for move in ("f2f4", "f7f5"))
    final = fixture_optics.read(render_scene(after.piece_map()))
    final = replace(final, types={square: piece.piece_type for square, piece in after.piece_map().items()},
                    neural_support=(chess.F2, chess.F4, chess.F5, chess.F7),
                    assessment=replace(final.assessment, scores=(1.,)*64))
    if committed:
        wrong = replace(final, types=final.types | {chess.F4: chess.BISHOP})
        wrong = guard_neural_changes(wrong, initial.rectified, physical.board.piece_map())
    final = guard_neural_changes(final, initial.rectified, physical.board.piece_map())
    settings = StabilitySettings(seconds=.75)
    assert not physical.observe_rapid_pair(final, mode, 1., settings)
    if committed:
        assert not physical.observe_rapid_pair(wrong, mode, 1.13, settings)
    assert not physical.observe_rapid_pair(final, mode, 1.26, settings)
    assert not physical.observe_rapid_pair(final, mode, 1.39, settings)
    if committed:
        assert not physical.observe_rapid_pair(None, mode, 1.40, settings)
    assert not physical.observe_rapid_pair(final, mode, 1.50, settings)
    assert not physical.observe_rapid_pair(final, mode, 1.63, settings)
    result = physical.observe_rapid_pair(final, mode, 1.76, settings)
    assert result == (moves if committed else ())
    assert physical.board.move_stack == (list(moves) if committed else [])
    physical.stock.verify(physical.board, physical.profile)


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


def test_oblique_board_uses_exhaustive_corner_search_after_fast_miss(monkeypatch):
    frame = render_scene({})
    expected = np.float32([(149, 53), (446, 61), (533, 365), (42, 346)])
    source = np.float32([(0, 0), (511, 0), (511, 511), (0, 511)])
    transform = cv2.getPerspectiveTransform(source, expected)
    image = cv2.warpPerspective(frame, transform, (576, 432))
    find_corners = cv2.findChessboardCornersSB
    attempts = []

    def miss_on_fast_search(gray, pattern, flags=0):
        attempts.append(flags)
        if flags == 0:
            return False, None
        return find_corners(gray, pattern, flags=flags)

    monkeypatch.setattr(cv2, "findChessboardCornersSB", miss_on_fast_search)
    result = detect_board(image)

    assert len(attempts) == 2
    assert attempts[1] & cv2.CALIB_CB_EXHAUSTIVE
    assert np.max(np.linalg.norm(expected - result.corners, axis=1)) < 5
    assert grid_alignment(result.rectify(image)) > .6


def test_starting_board_uses_visible_middle_ranks_when_pieces_cover_intersections(monkeypatch, tmp_path):
    expected = np.float32([(167, 65), (413, 70), (448, 331), (114, 316)])
    source = np.float32([(0, 0), (511, 0), (511, 511), (0, 511)])
    transform = cv2.getPerspectiveTransform(source, expected)

    def frame(board):
        image = render_scene({})
        for square, piece in board.piece_map().items():
            x = chess.square_file(square)*64 + 34
            y = (7-chess.square_rank(square))*64 + 29
            color = WHITE_WOOD if piece.color else BLACK_WOOD
            cv2.ellipse(image, (x, y), (27, 27), 0, 0, 360, color, -1)
        rotated = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
        return cv2.warpPerspective(rotated, transform, (498, 375), borderValue=(170, 175, 170))

    def unavailable(_frame):
        raise VisionError("Gli incroci esterni sono coperti.")

    monkeypatch.setattr("robochess.live_vision.detect_board", unavailable)
    board = chess.Board()
    detected, optics = detect_starting_board(frame(board))
    assert np.max(np.linalg.norm(expected - detected.corners, axis=1)) < 4
    assert optics.model.foreground
    assert optics.read(frame(board)).assessment.require_clear() == colors(board.piece_map())

    path = tmp_path / "profili-diagonale.json"
    save_live_profile(path, optics, CameraOptions(), 1)
    restored, _, _ = load_live_profile(path)
    assert restored.model.foreground
    for move in ("e2e4", "e7e5", "d2d4", "e5d4"):
        board.push_uci(move)
        assert restored.read(frame(board)).assessment.require_clear() == colors(board.piece_map())

    covered = frame(board)
    covered[80:310, 150:430] = (93, 151, 218)
    assert restored.read(covered).assessment.uncertain


def test_uncertain_unchanged_square_keeps_confirmed_piece_without_assuming_moved_squares(fixture_optics):
    board = chess.Board()
    before = fixture_optics.read(render_scene(board.piece_map()))
    board.push_uci("e2e4")
    reading = fixture_optics.read(render_scene(board.piece_map()))
    assessment = reading.assessment
    pieces = {square: color for square, color in assessment.pieces.items()
              if square not in (chess.E4, chess.F1)}
    unclear = replace(reading, assessment=replace(assessment, pieces=pieces, uncertain=(chess.E4, chess.F1)))
    recovered = keep_unchanged_squares(unclear, before.rectified, before.assessment.pieces)

    assert recovered.assessment.uncertain == (chess.E4,)
    assert recovered.assessment.pieces[chess.F1] is chess.WHITE
    covered = replace(unclear, assessment=replace(unclear.assessment, occluded=(chess.F1,)))
    assert keep_unchanged_squares(covered, before.rectified, before.assessment.pieces) is covered


def test_live_analysis_realigns_small_camera_shift_without_creating_a_move(monkeypatch, tmp_path):
    board = chess.Board()

    def frame():
        image = render_scene(board.piece_map())
        return cv2.copyMakeBorder(image, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=(28, 31, 36))

    start = frame()
    corners = [(24, 24), (535, 24), (535, 535), (24, 535)]
    calibration = Calibration.from_corners(start, corners)
    model = ColorModel.fit(None, start, board.piece_map(), calibration, foreground=True)
    optics = Optics(calibration, model)
    physical = PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=True)
    physical.observe(optics.read(start), RecognitionMode.AUTO)

    def shifted(dx, dy):
        matrix = np.float32([[1, 0, dx], [0, 1, dy]])
        return cv2.warpAffine(frame(), matrix, (560, 560), borderValue=(28, 31, 36))

    still_board = shifted(8, 12)
    raw_score = grid_alignment(optics.read(still_board).rectified)
    _, reading, score, _, _ = VisionPanel.process_frame(
        still_board, optics, True, False, alignment_reference=physical.confirmed_image,
    )
    assert score > raw_score + .10
    assert reading.assessment.require_clear() == colors(board.piece_map())
    assert physical.observe(reading, RecognitionMode.AUTO) is None
    assert not physical.board.move_stack

    board.push_uci("e2e4")
    hybrid_frames = []

    def review(frame, geometry, reading, model, path):
        hybrid_frames.append(frame)
        assert geometry != calibration
        assert path == tmp_path
        assert np.array_equal(geometry.rectify(frame), reading.rectified)
        return reading

    monkeypatch.setattr("robochess.vision_panel.hybrid_reading", review)
    _, reading, score, _, _ = VisionPanel.process_frame(
        shifted(8, 12), optics, True, False, alignment_reference=physical.confirmed_image, hybrid_models=tmp_path,
    )
    assert score >= .55
    assert len(hybrid_frames) == 1
    assert physical.observe(reading, RecognitionMode.AUTO) == chess.Move.from_uci("e2e4")

    far_shift = shifted(24, 25)
    assert optics.reread_aligned(far_shift, optics.read(far_shift), physical.confirmed_image) is None


def test_foreground_reading_tolerates_moderate_reflection_on_empty_wood(fixture_optics):
    board = chess.Board()
    model = ColorModel.fit(
        None, render_scene(board.piece_map()), board.piece_map(), fixture_optics.calibration,
        background_tolerance=16, piece_tolerance=27, max_piece_area=.95, foreground=True,
    )
    optics = Optics(fixture_optics.calibration, model)
    board.push_uci("e2e4")
    frame = cv2.cvtColor(render_scene(board.piece_map()), cv2.COLOR_BGR2LAB)
    # Una chiazza luminosa occupa circa un terzo di e2, lasciata vuota dal pedone.
    patch = frame[6*64+12:6*64+35, 4*64+6:5*64-6, 0]
    patch[:] = np.clip(patch.astype(np.int16) + 18, 0, 255).astype(np.uint8)
    reflected = cv2.cvtColor(frame, cv2.COLOR_LAB2BGR)

    assert optics.read(reflected).assessment.require_clear() == colors(board.piece_map())


def test_mirror_recovers_uncertain_origin_only_with_visible_wood_and_a_changed_destination(fixture_optics):
    game = PhysicalGame(Game(), chess.WHITE, MotionProfile(), mirror=True)
    before = fixture_optics.read(render_scene(game.board.piece_map()))
    game.observe(before, RecognitionMode.AUTO)
    board = game.board.copy()
    board.push_uci("d2d4")
    after = fixture_optics.read(render_scene(board.piece_map()))
    uncertain = replace(after, assessment=replace(after.assessment, uncertain=(chess.D2,)))

    source_only = after.rectified.copy()
    tile = source_only.shape[0] // 8
    target = np.s_[4*tile:5*tile, 3*tile:4*tile]
    source_only[target] = before.rectified[target]
    unchanged_target = replace(uncertain, rectified=source_only)
    assert game.refine_reading(unchanged_target, fixture_optics.model).assessment.uncertain == (chess.D2,)
    covered = replace(uncertain, assessment=replace(uncertain.assessment, occluded=(chess.D2,)))
    assert game.refine_reading(covered, fixture_optics.model).assessment.uncertain == (chess.D2,)
    pieces = {square: color for square, color in uncertain.assessment.pieces.items() if square != chess.D4}
    missing = replace(uncertain, assessment=replace(uncertain.assessment, pieces=pieces,
                                                     uncertain=(chess.D2, chess.D4)))
    assert game.refine_reading(missing, fixture_optics.model).assessment.uncertain == (chess.D2, chess.D4)

    recovered = game.refine_reading(uncertain, fixture_optics.model)
    assert recovered.assessment.uncertain == ()
    assert game.observe(recovered, RecognitionMode.AUTO) == chess.Move.from_uci("d2d4")
    assert game.board.turn is chess.BLACK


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
