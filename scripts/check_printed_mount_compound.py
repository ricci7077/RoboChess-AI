"""Bound contact displacement with simultaneous Overhead installation errors."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import product
import json
from math import cos, hypot, radians, sin
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionProfile


SCENARIOS = (
    (0., 0., 0., 0.),
    (.25, 0., .5, 0.),
    (0., .1, 0., .5),
    *((yaw, tilt, shift, shift) for yaw, tilt, shift in product((.1, .25, .5), (.05, .1, .2), (.25, .5))),
)


def error_bounds(radius, depth, yaw_deg, tilt_deg, xy, height):
    """Bound the maximum error over angular and translation intervals.

    Return a witnessed lower bound and a conservative upper bound. The
    rotation order is yaw, then tilt about an arbitrary horizontal axis.
    Depth is a signed distance from the base to the contact plane.
    """
    yaw, tilt = radians(yaw_deg), radians(tilt_deg)
    yaw_x, yaw_y = radius * cos(yaw), radius * sin(yaw)
    st = sin(tilt)
    loss = 2 * sin(tilt / 2)**2

    # Independent maxima for the planar and vertical contributions.
    planar = 2 * radius * sin(yaw / 2) + loss * radius + st * abs(depth)
    vertical = st * radius + loss * abs(depth)
    upper = hypot(planar + xy, vertical + height)

    # In a radial frame only the relative azimuth matters. For each
    # tested rotation the translations align with its displacement.
    lower = 0.
    for angle in range(0, 360, 5):
        azimuth = radians(angle)
        normal_x, normal_y = -sin(azimuth), cos(azimuth)
        q = normal_x * yaw_x + normal_y * yaw_y
        normal_delta = -loss * q - st * depth
        dx = yaw_x - radius + normal_delta * normal_x
        dy = yaw_y + normal_delta * normal_y
        dz = st * q - loss * depth
        lower = max(lower, hypot(hypot(dx, dy) + xy, abs(dz) + height))
    return lower, upper


def summarize(contacts, limits, tolerance):
    rank = {"bounded_within": 0, "undetermined": 1, "outside_in_sample": 2}
    status = {}
    row_bounds = []
    for site, piece, radius, depth in contacts:
        lower, upper = error_bounds(radius, depth, *limits)
        state = ("outside_in_sample" if lower > tolerance + 1.e-10
                 else "bounded_within" if upper <= tolerance + 1.e-10 else "undetermined")
        # A site inherits its most restrictive contact result.
        if site not in status or rank[state] > rank[status[site]]:
            status[site] = state
        row_bounds.append((lower, upper, site, piece, state))
    worst = max(row_bounds)
    return {
        "contacts": {state: sum(row[-1] == state for row in row_bounds) for state in rank},
        "sites": {state: sum(value == state for value in status.values()) for state in rank},
        "maximum_witnessed_error_mm": worst[0],
        "maximum_upper_bound_mm": max(row[1] for row in row_bounds),
        "worst_sampled_contact": {"site": worst[2], "piece": worst[3]},
    }


def screen(profile):
    if profile.configuration != "OVERHEAD":
        raise ValueError("La verifica richiede un profilo Overhead.")
    ox, oy, oz = profile.arm_origin
    groups = {}
    for group, sites, kinds in (
        ("board", chess.SQUARE_NAMES, chess.PIECE_TYPES),
        ("deposits", profile.deposit_sites, chess.PIECE_TYPES[:-1]),
    ):
        contacts = []
        for site, kind in product(sites, kinds):
            x, y, z = profile.grip_target(site, kind)
            contacts.append((site, chess.piece_name(kind), hypot(x - ox, y - oy), z - oz))
        groups[group] = contacts

    tolerance = profile.position_tolerance_mm
    scenarios = []
    for limits in SCENARIOS:
        yaw, tilt, xy, height = limits
        scenarios.append({
            "max_yaw_deg": yaw, "max_tilt_deg": tilt,
            "max_xy_translation_mm": xy, "max_abs_height_mm": height,
            "groups": {name: summarize(rows, limits, tolerance) for name, rows in groups.items()},
        })
    return {
        "scope": "Ideal grasp point with yaw then horizontal-axis tilt around the arm origin, then translation.",
        "upper_bound": "Independent planar and vertical component bounds for continuous parameter intervals.",
        "lower_bound": "Witnessed with the selected maximum angles and tilt axes sampled every five degrees.",
        "exclusions": "No joint commands, clearance checks, grip angle assessment or physical acceptance criteria.",
        "arm_origin_mm": profile.arm_origin,
        "position_tolerance_mm": tolerance,
        "scenarios": scenarios,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.profile.resolve() == args.out.resolve():
        parser.error("Scegli un file di uscita separato dal profilo.")
    source = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(source))
    write_json(args.out, {"profile_sha256": sha256(source).hexdigest(), **screen(profile)})


if __name__ == "__main__":
    main()
