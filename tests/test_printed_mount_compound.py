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
