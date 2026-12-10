"""Le ottimizzazioni della pianificazione devono restituire gli stessi risultati del calcolo originale."""
from __future__ import annotations

import random
from math import cos, radians, sin

import numpy as np
import pytest

from robochess import articulated
from robochess.articulated import _support_collision_checker, _touches_box
from robochess.geometry import MotionProfile
from robochess.kinematics import ArmModel


def _reference_collides(boxes, start, end, padding):
    """Prefiltro vettoriale della versione 0.4.7.post1, seguito dal test esatto."""
    coordinates = np.asarray(boxes, dtype=float).reshape(-1, 2, 3)
    bottom = min((low[2] for low, _ in boxes), default=float("inf"))
    top = max((high[2] for _, high in boxes), default=-float("inf"))
    z_pad = padding[2] if isinstance(padding, tuple) else padding
    if min(start[2], end[2]) > top + z_pad or max(start[2], end[2]) < bottom - z_pad:
        return False
    low, high = coordinates[:, 0] - padding, coordinates[:, 1] + padding
    candidates = np.flatnonzero(np.all(np.maximum(start, end) >= low, axis=1)
                                & np.all(np.minimum(start, end) <= high, axis=1))
    return any(_touches_box(start, end, *boxes[index], padding) for index in candidates)


def _random_boxes(rng, count):
    boxes = []
    for _ in range(count):
        low = tuple(rng.uniform(-200., 200.) for _ in range(3))
        boxes.append((low, tuple(value + rng.uniform(1., 60.) for value in low)))
    return tuple(boxes)


@pytest.mark.parametrize("count", [1, 3, articulated.SMALL_BOX_SET, articulated.SMALL_BOX_SET + 1, 108])
def test_support_prefilter_matches_reference(count):
    rng = random.Random(count)
    boxes = _random_boxes(rng, count)
    collides = _support_collision_checker(boxes)
    hits = 0
    for index in range(3000):
        start = tuple(rng.uniform(-250., 250.) for _ in range(3))
        end = (start if index % 17 == 0 else tuple(value + rng.uniform(-90., 90.) for value in start))
        padding = (rng.choice((0., 4.5, 12.)) if index % 5 else
                   tuple(rng.uniform(0., 10.) for _ in range(3)))
        expected = _reference_collides(boxes, start, end, padding)
        assert collides(start, end, padding) == expected
        hits += expected
    # The sample must exercise both outcomes, otherwise the comparison proves little.
    assert 0 < hits < 3000


def test_support_prefilter_keeps_boundary_contacts():
    boxes = (((0., 0., 0.), (10., 10., 10.)),)
    collides = _support_collision_checker(boxes)
    # Touching exactly the padded face is still a contact, as in the reference prefilter.
    assert collides((-2., 5., 5.), (-2., 5., 6.), 2.) == _reference_collides(boxes, (-2., 5., 5.), (-2., 5., 6.), 2.)
    assert collides((-2.0000001, 5., 5.), (-2.0000001, 5., 6.), 2.) is False


def test_forward_jaws_are_bit_identical_to_numpy_cross():
    model = ArmModel.from_profile(MotionProfile())
    rng = random.Random(7)
    limits = model.geometry.limits
    for _ in range(500):
        joints = tuple(rng.uniform(lo, hi) for lo, hi in limits)
        pose = model.forward(joints)
        base, shoulder, elbow, wrist, roll, grip = joints
        pitch = shoulder + elbow + wrist
        bearing = base + radians(model.yaw_deg)
        c, s = cos(bearing), sin(bearing)
        axis = np.asarray((c*sin(pitch), s*sin(pitch), cos(pitch)))
        transverse = np.asarray((-s, c, 0.))
        normal = transverse*cos(roll) + np.cross(axis, transverse)*sin(roll)
        tip = np.asarray(pose.tcp)
        g = model.geometry
        lo, hi = g.limits[5]
        fraction = (grip-lo)/(hi-lo)
        width = (g.jaw_open_mm*(1-fraction)+g.jaw_closed_mm*fraction)/2
        expected = tuple((tuple(tip - g.jaw_length_mm*axis + side*g.jaw_open_mm/2*normal),
                          tuple(tip + side*width*normal)) for side in (-1., 1.))
        assert pose.jaws == expected
