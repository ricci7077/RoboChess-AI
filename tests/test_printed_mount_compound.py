from math import cos, dist, hypot, radians, sin
from random import Random

import pytest

from scripts.check_printed_mount_compound import error_bounds
from scripts.check_printed_mount_tilt import worst_contact_error
from scripts.check_printed_mount_yaw import worst_contact_shift
from scripts.check_printed_tilt_routes import base_transform


def test_compound_contact_bounds_reduce_to_previous_single_axis_results():
    radius, depth = 270., -570.
    assert error_bounds(radius, depth, .25, 0., .5, 0.) == pytest.approx(
        [worst_contact_shift(radius, .25, .5)] * 2
    )
    witness, upper = error_bounds(radius, depth, 0., .1, 0., .5)
    assert witness == pytest.approx(worst_contact_error(radius, depth, .1, .5))
    assert witness <= upper


def test_compound_bound_contains_independent_rotations_and_translations():
    radius, depth = 356., -552.
    limits = .25, .1, .5, .25
    witness, upper = error_bounds(radius, depth, *limits)
    origin = (0., 0., 0.)
    point = (radius, 0., depth)
    yaw, tilt, xy, height = limits
    yawed = (radius * cos(radians(yaw)), radius * sin(radians(yaw)), depth)
    errors = []
    for axis in range(0, 360, 5):
        transform, _ = base_transform(origin, tilt, axis, 0.)
        x, y, z = transform(yawed)
        errors.append(hypot(hypot(x-radius, y) + xy, abs(z-depth) + height))
    assert witness == pytest.approx(max(errors), abs=1.e-10)
    assert upper >= witness

    rng = Random(31)
    for _ in range(300):
        angle = radians(rng.uniform(-yaw, yaw))
        yawed = (radius * cos(angle), radius * sin(angle), depth)
        transform, _ = base_transform(origin, rng.uniform(-tilt, tilt),
                                      rng.uniform(0., 360.), rng.uniform(-height, height))
        x, y, z = transform(yawed)
        shift, bearing = rng.uniform(0., xy), rng.uniform(0., 6.28318530718)
        displaced = (x + shift * cos(bearing), y + shift * sin(bearing), z)
        assert dist(displaced, point) <= upper + 1.e-10


def test_compound_replay_matches_independent_rotation_and_keeps_scene_fixed():
    import json
    from math import atan2, degrees
    from pathlib import Path

    import chess
    import numpy as np

    from robochess.geometry import MotionProfile
    from robochess.kinematics import ArmModel
    from robochess.robotics.overhead import support_boxes
    from scripts.check_printed_compound_routes import replay
    from scripts.check_printed_mount_error import displaced_profile, route_from_parking
    from scripts.check_printed_yaw_routes import route_inventory

    report_dir = (Path(__file__).resolve().parents[1] /
                  "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    profile = MotionProfile.from_mapping(json.loads(
        (report_dir / "synthetic_motion_profile_58_250.json").read_bytes()
    ))
    inventory, _ = route_inventory(profile, "d4", "b2", chess.QUEEN)
    run = route_from_parking(profile, "d4", "b2", inventory, 5)
    assert replay(profile, run, 0., 0., 0., 0., 0., 0.)["conditional_collision"] is None

    yaw, dx, dy, tilt, axis, dz = .25, .3, -.4, .1, 135., -.5
    shifted = displaced_profile(profile, dx, dy, yaw)
    assert support_boxes(shifted) == support_boxes(profile)
    assert [shifted.site_xyz(site) for site in inventory] == [profile.site_xyz(site) for site in inventory]

    c, s = cos(radians(yaw)), sin(radians(yaw))
    yaw_matrix = np.array(((c, -s, 0.), (s, c, 0.), (0., 0., 1.)))
    unit = np.array((cos(radians(axis)), sin(radians(axis)), 0.))
    origin = np.array(profile.arm_origin)
    translation = np.array((dx, dy, dz))
    model = ArmModel.from_profile(profile)
    result = replay(profile, run, yaw, dx, dy, tilt, axis, dz)
    contacts = (step for step in run.plan.steps if step.kind != "move")
    for step, found in zip(contacts, result["contacts"], strict=True):
        pose = model.forward(run.samples[id(step)][-1])
        transformed = []
        for point in (pose.origins[-2], pose.tcp):
            offset = yaw_matrix @ (np.array(point) - origin)
            rotated = (offset * cos(radians(tilt)) + np.cross(unit, offset) * sin(radians(tilt))
                       + unit * np.dot(unit, offset) * (1 - cos(radians(tilt))))
            transformed.append(origin + translation + rotated)
        wx, wy, wz = transformed[1] - transformed[0]
        assert found["error_mm"] == pytest.approx(dist(step.target, transformed[1]), abs=6.e-9)
        assert found["grip_angle_deg"] == pytest.approx(degrees(atan2(hypot(wx, wy), -wz)), abs=6.e-9)


def test_known_compound_mount_recovers_rejected_route_with_pitch_and_position_checks():
    import json
    from pathlib import Path

    from robochess.geometry import MotionProfile
    from scripts.check_printed_compound_recovery import failed_cases, recover

    report_dir = (Path(__file__).resolve().parents[1] /
                  "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    profile = MotionProfile.from_mapping(json.loads(
        (report_dir / "synthetic_motion_profile_58_250.json").read_bytes()
    ))
    replay = json.loads((report_dir / "fixed_joint_compound_routes.json").read_bytes())
    all_cases = list(failed_cases(replay, pilot=False))
    pilot = list(failed_cases(replay, pilot=True))
    assert len({key for key, _, _ in all_cases}) == len(all_cases) == 196
    assert len({(route["key"], abs(case["yaw_deg"])) for _, route, case in pilot}) == len(pilot)
    key, route, case = next(row for row in pilot if row[1]["key"] == "d4-b2-queen")
    assert case["conditional_collision"] is not None

    result = recover((key, profile, route, case, 5, .5))
    assert result["recovered"]
    assert result["verification"]["conditional_collision"] is None
    assert [row["site"] for row in result["verification"]["contacts"]] == ["d4", "b2"]
    for contact in result["verification"]["contacts"]:
        assert contact["error_mm"] == pytest.approx(0., abs=1.e-6)
        assert contact["nominal_error_mm"] == pytest.approx(.5, abs=1.e-6)
        assert contact["angle_in_tolerance"]
