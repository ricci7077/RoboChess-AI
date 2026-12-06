from dataclasses import replace
import json

import chess
import cv2
import numpy as np
import pytest

from robochess.geometry import MotionProfile
from robochess.optics import OpticalStability, OpticalState, SlotState, StabilitySettings
from robochess.virtual_camera import VirtualCamera, VirtualCameraSettings
from robochess.vision import (AmbiguousMove, Calibration, CameraOptions, ImageSequence, VisionError,
                              colors, infer_move, load_profile, save_profile)


@pytest.fixture(scope="module")
def virtual():
    camera = VirtualCamera(MotionProfile())
    optics,trays = camera.calibrate(training=True)
    return camera,optics,trays


def physical(board):
    return {chess.square_name(s):piece for s,piece in board.piece_map().items()}


def test_virtual_camera_shows_calibrated_overhead_arm_without_moving_the_board():
    from robochess.kinematics import ArmModel
    from robochess.robotics.overhead import printed_profile
    from robochess.robotics.printed_frame import Frame
    from robochess.robotics.printed_mount import MountCorrection

    nominal = printed_profile(Frame.stepped_tray_candidate())
    calibrated = replace(nominal,mount_correction=MountCorrection(2.,45.,-.5))
    settings = VirtualCameraSettings(width=480,height=360,y_offset=-190.,overlay_arm=True)
    original_camera = VirtualCamera(nominal,settings)
    corrected_camera = VirtualCamera(calibrated,settings)
    arm = ArmModel.from_profile(nominal)
    pose = arm.inverse(nominal.home_xyz)
    corrected = ArmModel.from_profile(calibrated).forward(pose.joints)
    inventory = physical(chess.Board())
    np.testing.assert_array_equal(original_camera.render(inventory),corrected_camera.render(inventory))
    assert np.any(original_camera.render(inventory,pose) != corrected_camera.render(inventory,corrected))


def test_virtual_pixels_carry_geometry_types_and_altered_illumination(virtual):
    camera,optics,_ = virtual
    board = chess.Board()
    initial = optics.read(camera.render(physical(board)))
    assert initial.assessment.require_clear() == colors(board.piece_map())
    assert all(board.piece_type_at(square)==kind for square,kind in initial.types.items())
    assert set(initial.types.values()) == set(chess.PIECE_TYPES)
    board.push_uci("e2e4")
    other = VirtualCamera(camera.profile,replace(camera.settings,light=1.04,noise=2.))
    reading = optics.read(other.render(physical(board)))
    assert reading.assessment.require_clear() == colors(board.piece_map())
    assert np.count_nonzero(reading.rectified != initial.rectified)
    assert reading.elapsed_ms >= 0 and reading.sharpness>0


@pytest.mark.parametrize("fen,uci",[
    (chess.STARTING_FEN,"e2e4"),
    ("k7/8/8/3pP3/8/8/8/7K w - d6 0 1","e5d6"),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1g1"),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","e1c1"),
    ("r6k/1P6/8/8/8/8/8/7K w - - 0 1","b7a8n"),
    ("7k/P7/8/8/8/8/8/7K w - - 0 1","a7a8q"),
    ("7k/8/8/3p4/4P3/8/8/K7 w - - 0 1","e4d5"),
])
def test_special_moves_are_decoded_from_images(virtual,fen,uci):
    camera,optics,_ = virtual
    before = chess.Board(fen)
    move = before.parse_uci(uci)
    after = before.copy()
    after.push(move)
    observed = optics.read(camera.render(physical(after))).assessment.require_clear()
    if move.promotion:
        with pytest.raises(AmbiguousMove) as failure:
            infer_move(before,observed)
        assert len(failure.value.candidates) == 4
        assert infer_move(before,observed,promotion=move.promotion) == move
    else:
        assert infer_move(before,observed) == move


def test_markerless_corners_orientation_and_camera_profile_roundtrip(virtual,tmp_path):
    camera,optics,_ = virtual
    raw = camera.render({})
    recognized = Calibration.detect(raw)
    assert np.asarray(recognized.corners) == pytest.approx(np.asarray(camera.corners),abs=1.5)
    positions = [recognized.rotated(n).corners[0] for n in range(4)]
    assert len(set(positions)) == 4 and recognized.rotated(4) == recognized
    with pytest.raises(VisionError,match="distorsione"):
        replace(recognized,intrinsics=((1,0,0),(0,1,0),(0,0,1)),distortion=(1.,))
    calibrated = replace(recognized,intrinsics=((810,0,480),(0,810,384),(0,0,1)),
                         distortion=(0.,0.,0.,0.,0.))
    path = tmp_path/"ottica.json"
    save_profile(path,calibrated,optics.model)
    restored,model = load_profile(path)
    assert restored == calibrated and model.luminance_weight == optics.model.luminance_weight
    np.testing.assert_array_equal(restored.rectify(raw),recognized.rectify(raw))


def test_hand_like_mask_and_stale_frames_reset_stability(virtual):
    camera,optics,_ = virtual
    normal = optics.read(camera.render(physical(chess.Board())))
    cover = ((365.,280.),(520.,290.),(540.,440.),(395.,460.))
    occluded = optics.read(camera.render(physical(chess.Board()),occluder=cover))
    gate = OpticalStability()
    assert gate.update(normal,0.) is OpticalState.SETTLING
    assert gate.update(normal,.16) is OpticalState.SETTLING
    assert gate.update(occluded,.32) is OpticalState.OCCLUDED
    assert gate.update(normal,.48) is OpticalState.MOTION
    assert gate.update(normal,.64) is OpticalState.SETTLING
    assert gate.update(normal,.80) is OpticalState.SETTLING
    assert gate.update(normal,.96) is OpticalState.STABLE
    with pytest.raises(VisionError,match="ripetuto"):
        gate.update(normal,.96)
    blur_gate = OpticalStability(StabilitySettings(min_sharpness=400.))
    softened = optics.read(cv2.GaussianBlur(camera.render(physical(chess.Board())),(0,0),8.))
    assert blur_gate.update(softened,1.) in (OpticalState.BLURRED,OpticalState.OCCLUDED)


def test_trays_read_color_and_offscreen_without_using_inventory(virtual):
    camera,_,trays = virtual
    sent = {"C0":chess.Piece.from_symbol("Q"),"C11":chess.Piece.from_symbol("p")}
    frame = camera.render(sent)
    measured = trays.read(frame)
    assert len(measured)==30
    assert measured["C0"] is SlotState.WHITE and measured["C11"] is SlotState.BLACK
    assert measured["C6"] is SlotState.EMPTY and trays.differences(frame,sent)==()
    assert trays.differences(frame,{}) == ("C0","C11")
    cropped = VirtualCamera(camera.profile,replace(camera.settings,altitude=570.))
    _,observer = cropped.calibrate()
    assert SlotState.OFFSCREEN in observer.read(cropped.render({})).values()


def test_sequence_rotation_roi_error_and_photo_index(tmp_path):
    from scripts.vision_campaign import index_photos
    camera = VirtualCamera(MotionProfile())
    frame = camera.render(physical(chess.Board()))
    image = tmp_path/"test è.png"
    cv2.imencode(".png",frame)[1].tofile(image)
    broken = tmp_path/"rotta.png"
    broken.write_bytes(b"not png")
    sequence = ImageSequence([image,broken],CameraOptions(rotation=90,roi=(10,40,300,190)))
    assert sequence.read().shape == (190,300,3)
    with pytest.raises(VisionError,match="Fotogramma"):
        sequence.read()
    with pytest.raises(VisionError,match="terminata"):
        sequence.read()
    manifest = tmp_path/"indice.json"
    manifest.write_text(json.dumps([{"image":image.name,"fen":chess.STARTING_FEN,"scene":"prova"}]),encoding="utf-8")
    index = index_photos(manifest)
    assert len(index["records"][0]["inventory"]) == 32
    assert index["provenance"] == "real-unverified"
