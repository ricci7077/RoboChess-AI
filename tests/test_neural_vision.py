from dataclasses import replace

import chess
import cv2
import numpy as np

from robochess import neural_vision
from robochess.live_vision import load_geometry, save_geometry
from robochess.neural_vision import (ChessCamMobileClassifier, ChessCogPhotoClassifier, ChessQLiteClassifier,
                                    Detection, LE_YOLO, NEURAL_MODELS, NeuralFreeOptics, OnnxPieceDetector,
                                    RtDetrPieceDetector, corroborate_uncertain, guard_tracking_reading,
                                    square_at_base, start_tracking_optics)
from robochess.optics import OpticalStability, OpticalState, Optics, StabilitySettings, guard_neural_changes
from robochess.vision import Calibration, CameraOptions, ColorModel, colors, render_scene
from robochess.vision_panel import VisionPanel


def test_base_maps_to_board_coordinates_for_each_orientation():
    frame = np.zeros((400, 500, 3), np.uint8)
    calibration = Calibration.from_corners(frame, [(100, 40), (400, 44), (450, 350), (45, 340)])
    unit = np.float32([(0, 0), (8, 0), (8, 8), (0, 8)])
    transform = cv2.getPerspectiveTransform(unit, np.float32(calibration.corners))
    x, y = cv2.perspectiveTransform(np.float32([[[.5, .5]]]), transform)[0, 0]
    assert square_at_base(calibration, x, y) == chess.A8
    assert square_at_base(calibration.rotated(1), x, y) == chess.A1


def test_fast_detector_returns_overlay_coordinates_in_the_original_frame(monkeypatch, tmp_path):
    frame = np.zeros((480, 640, 3), np.uint8)
    calibration = Calibration.from_corners(frame, [(160, 100), (479, 100), (479, 379), (160, 379)])
    detector = object.__new__(OnnxPieceDetector)

    def detect(cropped, geometry, *, confidence):
        assert cropped.shape[:2] == (geometry.height, geometry.width)
        assert cropped.shape[1] < frame.shape[1]
        x, y = geometry.corners[0]
        return (Detection(chess.Piece(chess.QUEEN, chess.BLACK), .9, (x+10, y+10, x+35, y+30), chess.A8),)

    monkeypatch.setattr(detector, "detect", detect)
    monkeypatch.setattr(neural_vision, "_fast_detector", lambda _: detector)
    reading = NeuralFreeOptics(calibration, LE_YOLO.name, tmp_path).read(frame)
    assert reading.detections[0].box == (170, 110, 195, 130)
    assert reading.types == {chess.A8: chess.QUEEN}
    assert reading.assessment.pieces == {chess.A8: chess.BLACK}
    assert square_at_base(calibration, 20, 20) is None


def test_geometry_profile_roundtrip_has_no_piece_training(tmp_path):
    frame = render_scene({})
    calibration = Calibration.from_corners(frame, [(0, 0), (511, 0), (511, 511), (0, 511)])
    options = CameraOptions(640, 480, 30)
    path = tmp_path / "live-geometry.json"
    save_geometry(path, calibration, options, 3)
    assert load_geometry(path) == (calibration, options, 3)
    assert "backgrounds" not in path.read_text(encoding="utf-8")


def test_neural_geometry_starts_only_after_independent_initial_position_check(monkeypatch, tmp_path):
    board = chess.Board()
    detector = object.__new__(RtDetrPieceDetector)
    predictions = [
        ("board", .95, (24, 24, 535, 535)),
        ("corner", .90, (18, 18, 30, 30)),
        ("corner", .88, (529, 529, 541, 541)),
        ("corner", .85, (20, 20, 32, 32)),
        ("corner", .84, (529, 18, 541, 30)),
        ("corner", .81, (18, 529, 30, 541)),
    ]
    monkeypatch.setattr(detector, "predictions", lambda *_: predictions)
    monkeypatch.setattr(neural_vision, "_free_backend", lambda *_: detector)
    monkeypatch.setattr("robochess.vision_panel.detect_starting_board", lambda _: (None, None))
    local_weights = tmp_path / "chesssight" / "detector.onnx"
    local_weights.parent.mkdir()
    local_weights.touch()

    def frame():
        return cv2.copyMakeBorder(render_scene(board.piece_map()), 24, 24, 24, 24,
                                  cv2.BORDER_CONSTANT, value=(28, 31, 36))

    start = frame()
    _, _, _, candidate, optics = VisionPanel.process_frame(
        start, None, True, True, follow_start=True, startup_models=tmp_path,
    )
    assert candidate is not None and optics is not None
    assert optics.read(start).assessment.require_clear() == colors(board.piece_map())
    board.push_uci("e2e4")
    assert VisionPanel.process_frame(frame(), None, True, True, follow_start=True, startup_models=tmp_path)[4] is None
    assert detector.board_geometry(start) is not None
    predictions.pop()
    assert detector.board_geometry(start) is None


def test_free_network_reading_handles_arbitrary_pieces_and_uncertainty(monkeypatch, tmp_path):
    frame = render_scene({})
    calibration = Calibration.from_corners(frame, [(0, 0), (511, 0), (511, 511), (0, 511)])
    classifier = object.__new__(ChessCogPhotoClassifier)
    probabilities = np.zeros((64, 13), dtype=np.float32)
    probabilities[:, 0] = 1.
    # A lone knight and an indeterminate square are valid visual observations.
    probabilities[chess.C4] = 0.
    probabilities[chess.C4, 1+"bknpqrBKNPQR".index("N")] = .94
    probabilities[chess.F2, :2] = (.51, .49)
    monkeypatch.setattr(classifier, "classify", lambda *_: probabilities)
    monkeypatch.setattr(neural_vision, "_free_backend", lambda *_: classifier)

    reading = NeuralFreeOptics(calibration, NEURAL_MODELS[0], tmp_path).read(frame)
    assert reading.assessment.pieces == {chess.C4: chess.WHITE}
    assert reading.types == {chess.C4: chess.KNIGHT}
    assert reading.assessment.uncertain == (chess.F2,)


def test_chessq_whole_board_preserves_fen_order_and_does_not_require_a_legal_position(monkeypatch, tmp_path):
    frame = render_scene({})
    calibration = Calibration.from_corners(frame, [(0, 0), (511, 0), (511, 511), (0, 511)])
    classifier = object.__new__(ChessQLiteClassifier)
    classifier.input = "image"
    logits = np.zeros((1, 64, len(classifier.classes)), dtype=np.float32)
    logits[..., 0] = 8.
    logits[0, 0, classifier.classes.index("N")] = 14.
    logits[0, -1, classifier.classes.index("q")] = 14.
    logits[0, 32, 0] = 0.

    class Session:
        def run(self, outputs, inputs):
            assert outputs == ["logits"]
            assert inputs["image"].shape == (1, 3, 644, 644)
            assert inputs["image"].dtype == np.float32
            return [logits]

    classifier.session = Session()
    monkeypatch.setattr(neural_vision, "_free_backend", lambda *_: classifier)
    reading = NeuralFreeOptics(calibration, NEURAL_MODELS[2], tmp_path).read(frame)
    assert reading.assessment.pieces == {chess.A8: chess.WHITE, chess.H1: chess.BLACK}
    assert reading.types == {chess.A8: chess.KNIGHT, chess.H1: chess.QUEEN}
    assert reading.assessment.uncertain == (chess.A4,)


def test_chesscam_recovers_board_geometry_with_outliers_and_rejects_high_uncertainty(monkeypatch):
    frame = np.zeros((400, 600, 3), np.uint8)
    unit = np.float32([(0, 0), (8, 0), (8, 8), (0, 8)])
    corners = np.float32([(.2, .12), (.78, .18), (.84, .84), (.12, .81)])
    transform = cv2.getPerspectiveTransform(unit, corners)
    grid = np.float32([(col+.5, row+.5) for row in range(8) for col in range(8)])
    centers = cv2.perspectiveTransform(grid[None], transform)[0]
    positions = np.column_stack((centers, np.full(64, .008, np.float32)))
    positions[:10, :2] = (.08, .03)
    classifier = object.__new__(ChessCamMobileClassifier)
    monkeypatch.setattr(classifier, "predict", lambda _: (None, positions))
    geometry = classifier.board_geometry(frame)
    assert geometry is not None
    assert np.allclose(geometry.corners, corners * [600, 400], atol=.2)
    positions[:, 2] = .15
    assert classifier.board_geometry(frame) is None


def test_neural_motion_guard_keeps_stable_cells_and_blocks_a_widely_covered_board():
    starting = chess.Board()
    frame = render_scene(starting.piece_map())
    calibration = Calibration.from_corners(frame, [(0, 0), (511, 0), (511, 511), (0, 511)])
    model = ColorModel.fit(render_scene({}), frame, starting.piece_map(), calibration)
    optics = Optics(calibration, model)
    baseline = optics.read(frame).rectified

    after = starting.copy()
    after.push_uci("e2e4")
    reading = optics.read(render_scene(after.piece_map()))
    extra = reading.assessment.pieces | {chess.D3: chess.WHITE}
    false_result = replace(reading, assessment=replace(reading.assessment, pieces=extra),
                           types={chess.D3: chess.PAWN, chess.E4: chess.PAWN})
    corrected = guard_neural_changes(false_result, baseline, starting.piece_map())
    assert corrected.assessment.require_clear() == colors(after.piece_map())
    assert chess.D3 not in corrected.types
    assert corrected.types[chess.E4] == chess.PAWN

    no_move = guard_neural_changes(replace(false_result, rectified=baseline), baseline, starting.piece_map())
    assert no_move.assessment.require_clear() == colors(starting.piece_map())
    covered = guard_neural_changes(replace(false_result, rectified=np.zeros_like(baseline)),
                                   baseline, starting.piece_map())
    assert covered.assessment.occluded
    assert OpticalStability().update(covered, 1.) is OpticalState.OCCLUDED


def test_rectified_type_can_recover_a_pair_only_with_stronger_compatible_evidence(monkeypatch, tmp_path):
    before = chess.Board()
    first = render_scene(before.piece_map())
    calibration = Calibration.from_corners(first, [(0, 0), (511, 0), (511, 511), (0, 511)])
    background = ColorModel.fit(render_scene({}), first, before.piece_map(), calibration)
    optics = Optics(calibration, background)
    baseline = optics.read(first).rectified
    after = before.copy()
    after.push_uci("f2f4")
    after.push_uci("f7f5")
    final = optics.read(render_scene(after.piece_map()))
    classified = {square: piece.piece_type for square, piece in after.piece_map().items()}
    classified[chess.F4] = chess.BISHOP
    initial_scores = np.ones(64)
    initial_scores[chess.F4] = .82
    reading = replace(final, types=classified, assessment=replace(final.assessment, scores=tuple(initial_scores)))
    classifier = object.__new__(ChessCamMobileClassifier)
    probabilities = np.zeros((64, 13))
    for square in chess.SQUARES:
        piece = after.piece_at(square)
        probabilities[square, classifier.classes.index(piece.symbol() if piece else ".")] = .99
    monkeypatch.setattr(classifier, "classify_rectified", lambda _: probabilities)
    monkeypatch.setattr(neural_vision, "_free_backend", lambda *_: classifier)

    corrected = guard_tracking_reading(reading, baseline, before.piece_map(), tmp_path)
    assert corrected.types[chess.F4] == chess.PAWN
    assert corrected.neural_support == (chess.F2, chess.F4, chess.F5, chess.F7)
    assert not corrected.assessment.uncertain
    probabilities[chess.F4, classifier.classes.index("P")] = .86
    assert chess.F4 in guard_tracking_reading(reading, baseline, before.piece_map(), tmp_path).assessment.uncertain


def test_fast_detector_requires_agreement_on_color_and_visible_change(monkeypatch, tmp_path):
    initial = chess.Board()
    first = render_scene(initial.piece_map())
    calibration = Calibration.from_corners(first, [(0, 0), (511, 0), (511, 511), (0, 511)])
    optics = Optics(calibration, ColorModel.fit(render_scene({}), first, initial.piece_map(), calibration))
    before = optics.read(first)
    after = initial.copy()
    after.push_uci("g1h3")
    final = render_scene(after.piece_map())
    reading = optics.read(final)
    pieces = reading.assessment.pieces.copy()
    pieces.pop(chess.H3)
    unclear = replace(reading, assessment=replace(reading.assessment, pieces=pieces, uncertain=(chess.H3,)))
    detector = object.__new__(OnnxPieceDetector)
    knight = chess.Piece(chess.KNIGHT, chess.WHITE)
    monkeypatch.setattr(detector, "detect_board",
                        lambda *args, **kwargs: (Detection(knight, .86, (0, 0, 20, 20), chess.H3),))
    monkeypatch.setattr(neural_vision, "_fast_detector", lambda _: detector)
    (tmp_path / "chesscam-pieces.onnx").touch()

    def verify(sample):
        return guard_tracking_reading(sample, before.rectified, initial.piece_map(), tmp_path,
                                      frame=final, calibration=calibration)

    assert verify(unclear).assessment.uncertain == (chess.H3,)
    supported = replace(unclear, weak_neural_colors={chess.H3: chess.WHITE})
    corrected = verify(supported)
    assert corrected.assessment.require_clear() == colors(after.piece_map())
    assert corrected.types[chess.H3] == chess.KNIGHT
    assert corrected.motion_detections == (chess.H3,)
    assert chess.H3 not in verify(replace(supported, rectified=before.rectified)).assessment.pieces


def test_physical_neural_start_requires_all_starting_pieces_and_types(monkeypatch, tmp_path):
    board = chess.Board()
    image = render_scene(board.piece_map())
    calibration = Calibration.from_corners(image, [(0, 0), (511, 0), (511, 511), (0, 511)])
    weights = tmp_path / "chesscam-mobile" / ChessCamMobileClassifier.filename
    weights.parent.mkdir()
    weights.touch()
    classifier = object.__new__(ChessCamMobileClassifier)
    scores = np.zeros((64, 13))
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        label = piece.symbol() if piece else "."
        scores[square, classifier.classes.index(label)] = 1.
    monkeypatch.setattr(classifier, "classify", lambda *_: scores)
    monkeypatch.setattr(neural_vision, "_free_backend", lambda *_: classifier)

    assert start_tracking_optics(image, tmp_path, calibration) is not None
    scores[chess.E8, :] = 0.
    scores[chess.E8, classifier.classes.index("q")] = 1.
    assert start_tracking_optics(image, tmp_path, calibration) is None


def test_hybrid_requires_pixel_evidence_and_several_stable_samples():
    board = chess.Board()
    empty = render_scene({})
    calibration = Calibration.from_corners(empty, [(0, 0), (511, 0), (511, 511), (0, 511)])
    model = ColorModel.fit(empty, render_scene(board.piece_map()), board.piece_map(), calibration)
    board.push_uci("d2d4")
    reading = Optics(calibration, model).read(render_scene(board.piece_map()))
    pieces = {square: color for square, color in reading.assessment.pieces.items() if square != chess.D4}
    pending = replace(reading, assessment=replace(reading.assessment, pieces=pieces, uncertain=(chess.D2, chess.D4)))
    probabilities = np.zeros((64, 13))
    probabilities[:, 0] = .98

    # The network's erroneous "empty" cannot erase the new pawn.
    source_only = corroborate_uncertain(pending, probabilities, model)
    assert source_only.assessment.uncertain == (chess.D4,)
    probabilities[chess.D4, (0, 1+"bknpqrBKNPQR".index("P"))] = (.02, .98)
    fused = corroborate_uncertain(pending, probabilities, model)
    assert fused.neural_support == (chess.D2, chess.D4)
    assert fused.assessment.require_clear() == reading.assessment.pieces
    assert fused.types[chess.D4] == chess.PAWN

    gate = OpticalStability(StabilitySettings(frames=3, seconds=.25))
    assert gate.update(fused, 1.) is OpticalState.SETTLING
    covered = replace(pending, assessment=replace(pending.assessment, occluded=(chess.D2,)))
    assert corroborate_uncertain(covered, probabilities, model) is covered
    assert gate.update(covered, 1.1) is OpticalState.OCCLUDED
    assert gate.update(fused, 1.2) is OpticalState.SETTLING
    different_type = replace(fused, types={chess.D4: chess.KNIGHT})
    assert gate.update(different_type, 1.4) is OpticalState.SETTLING
    assert gate.update(fused, 1.6) is OpticalState.SETTLING
    assert gate.update(fused, 1.8) is OpticalState.SETTLING
    assert gate.update(fused, 2.) is OpticalState.STABLE
