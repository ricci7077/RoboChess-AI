from dataclasses import replace
from math import pi
from threading import Event

import chess
import pytest

from robochess.geometry import ArmGeometry, MotionError, MotionProfile
from robochess.kinematics import ArmModel
from robochess.reachability import SQUARE_SIZES, candidate_mounts, check_cell, reference_profile, survey


@pytest.mark.parametrize("pitch",SQUARE_SIZES)
def test_all_reference_sizes_make_64_distinct_sites(pitch):
    profile = reference_profile(pitch)
    coords = [profile.square_xyz(square) for square in chess.SQUARES]
    assert len(set(coords)) == 64
    assert coords[1][0]-coords[0][0] == pytest.approx(pitch)
    assert coords[-1][1]-coords[0][1] == pytest.approx(7*pitch)


def test_reference_demonstrates_static_is_not_complete():
    profile = reference_profile(36.,"B")
    model = ArmModel.from_profile(profile)
    pass_case = check_cell(profile,model,"e3","a8")
    fail_case = check_cell(profile,model,"h1","a8")
    assert pass_case.static == fail_case.static == 6
    assert pass_case.transfer and pass_case.status in ("green","yellow")
    assert pass_case.tilt_deg <= 15.0001 and len(pass_case.path) >= 6
    assert not fail_case.transfer and fail_case.status == "red"
    assert any("Nessun assetto" in note or "Collisione" in note for note in fail_case.notes)


def test_profile_roundtrip_with_mechanical_parameters_and_yaw(tmp_path):
    profile = replace(reference_profile(31.25,"A"),arm_yaw_deg=17.5,
                      arm=ArmGeometry(name="Personalizzato",forearm=155.))
    file = tmp_path/"mount.json"
    profile.save(file)
    assert MotionProfile.load(file) == profile
    reference = ArmModel(profile.arm_origin,profile.arm)
    mounted = ArmModel.from_profile(profile)
    world_target = profile.square_xyz(chess.E4)
    target = (*world_target[:2],profile.safe_z)
    pose = mounted.inverse(target)
    assert pose.tcp == pytest.approx(target)
    unrotated = reference.forward(pose.joints)
    assert unrotated.tcp != pytest.approx(pose.tcp)
    assert len({candidate.arm_origin for candidate in candidate_mounts(profile)}) == 6


def test_singularity_indicator_detects_aligned_chain():
    model = ArmModel()
    from math import atan2
    shoulder_to_elbow = atan2(model.geometry.upper[1],model.geometry.upper[0])
    pose = model.forward((0.,0.,shoulder_to_elbow,0.,0.,0.))
    assert model.singularity_margin(pose) < 1e-8
    assert model.singularity_margin(model.forward((0.,0.,pi/2,0.,0.,0.))) > .75


def test_survey_can_cancel_before_work():
    cancel = Event()
    cancel.set()
    with pytest.raises(MotionError,match="annullata"):
        survey(reference_profile(25.),cancelled=cancel)
