"""Calcola il margine geometrico di contatto con imbardata ignota della base."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import product
import json
from math import asin, degrees, dist, radians, sin
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionProfile


ANGLES_DEG = (0., .1, .25, .5, 1.)
TRANSLATIONS_MM = (0., .5, 1., 1.5, 2.)


def worst_contact_shift(radius_mm, yaw_deg, translation_mm):
    """Worst horizontal shift for any translation direction and bounded yaw."""
    return translation_mm + 2. * radius_mm * sin(radians(abs(yaw_deg)) / 2.)


def yaw_budget(radius_mm, tolerance_mm, translation_mm):
    remaining = tolerance_mm - translation_mm
    if remaining < 0.:
        return None
    if radius_mm == 0.:
        return 180.
    return degrees(2. * asin(min(1., remaining / (2. * radius_mm))))


def screen(profile):
    if profile.configuration != "OVERHEAD":
        raise ValueError("La verifica richiede un profilo Overhead.")
    groups = {"board":chess.SQUARE_NAMES,"deposits":profile.deposit_sites}
    tolerance = profile.position_tolerance_mm
    positions = {}
    limits = {}
    for group, sites in groups.items():
        rows = []
        for site in sites:
            xyz = profile.site_xyz(site)
            radius = dist(xyz[:2],profile.arm_origin[:2])
            rows.append({"site":site,"xyz_mm":xyz,"radius_mm":radius,
                         "yaw_only_limit_deg":yaw_budget(radius,tolerance,0.)})
        positions[group] = rows
        radius = max(row["radius_mm"] for row in rows)
        limits[group] = {"outermost_sites":[row["site"] for row in rows if row["radius_mm"]==radius],
                         "radius_mm":radius,
                         "yaw_by_translation":[{"translation_mm":shift,"max_abs_yaw_deg":yaw_budget(radius,tolerance,shift)}
                                               for shift in TRANSLATIONS_MM]}
    scenarios = []
    for yaw,shift in product(ANGLES_DEG,TRANSLATIONS_MM):
        counts = {}
        for group,rows in positions.items():
            within = [row["site"] for row in rows
                      if worst_contact_shift(row["radius_mm"],yaw,shift)<=tolerance+1e-10]
            counts[group] = {"within_tolerance":len(within),"total":len(rows),"sites":within,
                             "maximum_error_mm":worst_contact_shift(limits[group]["radius_mm"],yaw,shift)}
        scenarios.append({"max_abs_yaw_deg":yaw,"max_translation_mm":shift,"groups":counts})
    return {"scope":"horizontal contact position only; rigid yaw about the base plus translation in any direction",
            "position_tolerance_mm":tolerance,"arm_origin_mm":profile.arm_origin,
            "groups":positions,"limits":limits,"scenarios":scenarios}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    source = args.profile.read_bytes()
    profile = MotionProfile.from_mapping(json.loads(source))
    write_json(args.out,{"profile_sha256":sha256(source).hexdigest(),**screen(profile)})


if __name__ == "__main__":
    main()
