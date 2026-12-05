"""Calcola l'errore dei contatti dovuto a inclinazione e quota ignote della base."""
import argparse
from hashlib import sha256
from itertools import product
import json
from math import hypot, radians, sin, sqrt
from pathlib import Path

import chess

from robochess.game import write_json
from robochess.geometry import MotionProfile


TILTS_DEG = (0., .05, .1, .2, .25, .5)
HEIGHT_ERRORS_MM = (0., .25, .5, 1., 2.)


def worst_contact_error(radius_mm, vertical_distance_mm, tilt_deg, height_error_mm):
    """Worst displacement for any horizontal tilt axis and either vertical shift sign."""
    angle = radians(tilt_deg)
    half_chord = sin(angle / 2.)
    rotation_error = 2. * half_chord * hypot(radius_mm, vertical_distance_mm)
    vertical_component = sin(angle) * radius_mm + 2. * half_chord**2 * abs(vertical_distance_mm)
    return sqrt(rotation_error**2 + height_error_mm**2 + 2. * height_error_mm * vertical_component)


def screen(profile):
    if profile.configuration != "OVERHEAD":
        raise ValueError("La verifica richiede un profilo Overhead.")
    base_x, base_y, base_z = profile.arm_origin
    tolerance = profile.position_tolerance_mm
    groups = {}
    for name, sites, types in (
        ("board", chess.SQUARE_NAMES, chess.PIECE_TYPES),
        ("deposits", profile.deposit_sites, chess.PIECE_TYPES[:-1]),
    ):
        rows = []
        for site in sites:
            x, y, z = profile.site_xyz(site)
            radius = hypot(x - base_x, y - base_y)
            for kind in types:
                grip_z = z + profile.grip_heights[kind - 1]
                rows.append((site, chess.piece_name(kind), radius, grip_z - base_z))
        groups[name] = rows

    scenarios = []
    for tilt, height_error in product(TILTS_DEG, HEIGHT_ERRORS_MM):
        counts = {}
        for name, rows in groups.items():
            by_contact = [(worst_contact_error(radius, dz, tilt, height_error), site, kind)
                          for site, kind, radius, dz in rows]
            maximum, worst_site, worst_piece = max(by_contact)
            failed_sites = {site for error, site, _ in by_contact if error > tolerance + 1.e-10}
            total_sites = len({site for _, site, _ in by_contact})
            counts[name] = {
                "contacts_within_tolerance": sum(error <= tolerance + 1.e-10 for error, _, _ in by_contact),
                "contacts_total": len(rows),
                "sites_all_contacts_within_tolerance": total_sites - len(failed_sites),
                "sites_total": total_sites,
                "maximum_error_mm": maximum,
                "one_worst_contact": {"site": worst_site, "piece": worst_piece},
            }
        scenarios.append({"max_tilt_deg": tilt, "max_height_error_mm": height_error, "groups": counts})
    return {
        "scope": "Rigid displacement at grasp height only. Any horizontal tilt axis through the arm origin and either vertical offset sign. No collision or grip orientation assessment.",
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
