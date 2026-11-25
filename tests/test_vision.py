import json

import chess
import cv2
import numpy as np
import pytest

from robochess.vision import (
    AmbiguousMove, Calibration, ColorModel, StableObserver, SyntheticCamera, VideoCamera,
    VisionError, colors, infer_move, load_profile, observe, read_stable, render_scene, save_profile,
)


def projected(frame):
    corners = [(90, 69), (607, 32), (642, 489), (62, 473)]
    transform = cv2.getPerspectiveTransform(np.float32([(0, 0), (511, 0), (511, 511), (0, 511)]),
                                            np.float32(corners))
    return cv2.warpPerspective(frame, transform, (704, 536), borderValue=(90, 93, 99)), corners


@pytest.mark.parametrize("automatic", [False, True])
def test_projective_calibration_and_profile(tmp_path, automatic):
    pieces = chess.Board().piece_map()
    empty, corners = projected(render_scene({}))
    sample, _ = projected(render_scene(pieces))
    calibration = Calibration.detect(empty) if automatic else Calibration.from_corners(empty, corners)
    model = ColorModel.fit(empty, sample, pieces, calibration)
    path = tmp_path / "calibrazione.json"
    save_profile(path, calibration, model)
    loaded, trained = load_profile(path)
    generator = np.random.default_rng(86)
    noisy = np.clip(sample.astype(float) + generator.normal(0, 2, sample.shape), 0, 255).astype(np.uint8)
    assert observe(noisy, loaded, trained) == colors(pieces)
    assert np.max(np.abs(np.array(loaded.corners) - corners)) < 4
    assert loaded.rectify(noisy).shape == (192, 192, 3)


def test_manual_orientation():
    pieces = {chess.H6: chess.Piece(chess.BISHOP, chess.WHITE)}
    rotated = cv2.rotate(render_scene(pieces), cv2.ROTATE_90_CLOCKWISE)
    calibration = Calibration.from_corners(rotated, [(511, 0), (511, 511), (0, 511), (0, 0)])
    assert observe(rotated, calibration) == colors(pieces)


@pytest.mark.parametrize(("fen", "uci"), [
    (chess.STARTING_FEN, "e2e4"),
    ("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5"),
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"),
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"),
])
def test_legal_successor_from_pixels(fen, uci):
    previous = chess.Board(fen)
    board = previous.copy()
    move = board.push_uci(uci)
    observed = observe(render_scene(board.piece_map()))
    assert infer_move(previous, observed) == move
    assert previous.fen() == chess.Board(fen).fen()


def test_promotion_requires_choice():
    board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    success = board.copy()
    move = success.push_uci("a7a8n")
    observed = observe(render_scene(success.piece_map()))
    with pytest.raises(AmbiguousMove) as caught:
        infer_move(board, observed)
    assert {m.promotion for m in caught.value.candidates} == {2, 3, 4, 5}
    assert infer_move(board, observed, promotion=chess.KNIGHT) == move


def test_illegal_disturbed_and_unchanged():
    board = chess.Board()
    original = board.piece_map()
    frame = render_scene(original)
    with pytest.raises(VisionError, match="Nessuna mossa"):
        infer_move(board, observe(frame))
    del original[chess.E2]
    original[chess.E5] = chess.Piece(chess.PAWN, chess.WHITE)
    with pytest.raises(VisionError, match="mossa legale"):
        infer_move(board, observe(render_scene(original)))
    blocked = frame.copy()
    blocked[42:83, 140:270] = (30, 190, 90)
    with pytest.raises(VisionError, match="incerta"):
        observe(blocked)
    with pytest.raises(VisionError, match="BGR"):
        observe(np.ones((512, 512)))


def test_camera_sources_and_consent(monkeypatch):
    camera = SyntheticCamera(chess.Board().piece_map)
    assert read_stable(camera) == colors(chess.Board().piece_map())
    camera.close()
    with pytest.raises(VisionError):
        camera.read()

    def disallow_capture(*args):
        pytest.fail("La verifica del consenso deve precedere l'apertura del dispositivo.")

    monkeypatch.setattr(cv2, "VideoCapture", disallow_capture)
    with pytest.raises(PermissionError):
        VideoCamera.from_device(0)
    with pytest.raises(VisionError):
        VideoCamera.from_device(-1, authorized=True)
    with pytest.raises(VisionError):
        VideoCamera.from_file("video-inesistente.avi")


def test_video_trajectory_with_occlusion(tmp_path):
    board = chess.Board()
    start = render_scene(board.piece_map())
    after = board.copy()
    after.push_uci("b1c3")
    end = render_scene(after.piece_map())
    # MJPEG modifica anche i pixel di caselle immobili.
    path = tmp_path / "sequenza.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 12, (512, 512))
    assert writer.isOpened()
    frames = [start]*3 + [np.zeros_like(start)] + [end]*3
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()
    camera = VideoCamera.from_file(path)
    try:
        assert read_stable(camera, max_frames=3) == colors(board.piece_map())
        assert infer_move(board, read_stable(camera, max_frames=4)).uci() == "b1c3"
        with pytest.raises(VisionError, match="fine video"):
            camera.read()
    finally:
        camera.close()


def test_uncertain_and_transient_frames_cannot_commit():
    board = chess.Board()
    start = render_scene(board.piece_map())
    board.push_uci("e2e4")
    end = render_scene(board.piece_map())
    class SequenceSource:
        def __init__(self):
            self.frames = iter([end, end, np.zeros_like(end), end, end, start])
        def read(self):
            return next(self.frames)
        def close(self):
            pass
    with pytest.raises(VisionError, match="instabile"):
        read_stable(SequenceSource(), required=3, max_frames=6)
    stable = StableObserver(required=2)
    assert not stable.update({})
    assert stable.update({})
    stable.reset()
    assert not stable.update({})


def test_reject_invalid_calibration_and_bad_profile(tmp_path):
    frame = render_scene({})
    with pytest.raises(VisionError):
        Calibration.from_corners(frame, [(0, 0), (511, 511), (511, 0), (0, 511)])
    with pytest.raises(VisionError):
        Calibration.from_corners(frame, [(-1, 0), (511, 0), (511, 511), (0, 511)])
    with pytest.raises(VisionError):
        Calibration.detect(np.zeros_like(frame))
    with pytest.raises(VisionError):
        Calibration.detect(frame).rectify(frame[:, :400])
    with pytest.raises(VisionError):
        ColorModel.fit(frame, frame, chess.Board().piece_map())
    path = tmp_path / "danneggiato.json"
    path.write_text(json.dumps({"version": 1, "width": "512"}))
    with pytest.raises(VisionError):
        load_profile(path)
