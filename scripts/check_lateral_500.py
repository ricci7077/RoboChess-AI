"""Screen six lateral mountings and verify twelve isolated, bounded transfers."""
from __future__ import annotations

from dataclasses import asdict
from math import hypot, pi, radians
from pathlib import Path
from threading import Event, Timer
from time import monotonic

import chess

from robochess.articulated import TrajectoryError, obstacle_check, plan_route
from robochess.game import write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel
from robochess.motion import transfer_plan
from robochess.reachability import _mount_clear, bench_dimensions
from robochess.robotics.lateral import MOUNTINGS, lateral_profile

OUTPUT = Path("hardware/desktop/lateral_500/PROVE.json")
LIMIT_SECONDS = 20
ALTERNATIVES = 3
SCREEN_BOARD = ("a1", "a4", "a8", "c4", "d5", "f4", "h1", "h4", "h8")
SCREEN_DEPOSITS = ("C0", "C7", "C14", "C15", "C22", "C29")
CASES = (
    ("h2", "h3", "P", {"g2": "P", "g3": "p"}),
    ("h7", "h6", "p", {"g7": "p", "h8": "r"}),
    ("d4", "e5", "N", {"c4": "r", "f5": "B"}),
    ("c5", "d5", "K", {"b6": "p", "e6": "p"}),
    ("a1", "c3", "R", {"b1": "N", "b2": "P"}),
    ("e5", "a8", "q", {"b8": "n", "a7": "p"}),
    ("h6", "C1", "B", {"C0": "P", "C2": "N"}),
    ("C1", "g6", "B", {"C0": "P", "C2": "N"}),
    ("g3", "C16", "q", {"C15": "p", "C17": "n"}),
    ("C16", "g3", "q", {"C15": "p", "C17": "n"}),
    ("f6", "h5", "k", {"f7": "p", "g5": "P"}),
    ("h4", "C29", "p", {"C28": "b", "g4": "P"}),
)


def static_checks(profile, sites, *, screen=False):
    """Check cruise poses and both states of isolated, collision-checked contact."""
    model = ArmModel.from_profile(profile)
    clear = obstacle_check(profile, {})
    opened = profile.arm.limits[5][0]
    pitch = radians(profile.grip_tilt_deg)
    deposits = set(profile.deposit_sites)
    rows = []
    for site in sites:
        x, y, z = profile.site_xyz(site)
        above = (x, y, profile.safe_z)
        try:
            model.inverse(above, grip=opened, is_clear=clear)
            cruise = "ok"
        except MotionError as error:
            cruise = str(error)
        color = site in profile.deposit_sites_for_color(chess.WHITE)
        kinds = chess.PIECE_TYPES[:-1] if site in deposits else chess.PIECE_TYPES
        if screen:
            kinds = (chess.PAWN, chess.QUEEN if site in deposits else chess.KING)
        contacts = {}
        for kind in kinds:
            piece = chess.Piece(kind, color)
            symbol = piece.symbol().upper()
            diameter = 2*profile.radii[kind-1]
            if not profile.arm.jaw_closed_mm <= diameter <= profile.arm.jaw_open_mm:
                contacts[symbol] = "apertura della pinza insufficiente"
                continue
            target = profile.grip_target(site, kind)
            closed = model.grip_angle(diameter)
            solver_found, accepted = False, False
            for roll in (0., pi/2):
                for angles in model.solutions(target, grip=opened, pitch_window=pitch, roll=roll):
                    solver_found = True
                    pose = model.forward(angles)
                    if not clear(pose, site):
                        continue
                    if not clear(model.forward((*angles[:5], closed)), site, piece):
                        continue
                    if all(clear(model.forward((*angles[:5], opened+(closed-opened)*fraction/6)), site, piece)
                           for fraction in range(7)):
                        accepted = True
                        break
                if accepted:
                    break
            contacts[symbol] = ("ok" if accepted else "ingombro in posa di presa/rilascio" if solver_found
                                else "cinematica senza soluzione entro il limite di inclinazione")
        rows.append({"site": site, "surface_mm": (x, y, z), "cruise": cruise, "contact": contacts})
    return rows


def totals(rows):
    return dict(count=len(rows), cruise=sum(row["cruise"] == "ok" for row in rows),
                all_contacts=sum(all(value == "ok" for value in row["contact"].values()) for row in rows),
                some_contacts=sum(any(value == "ok" for value in row["contact"].values()) for row in rows),
                no_contacts=sum(all(value != "ok" for value in row["contact"].values()) for row in rows),
                horizontal_and_contact=sum(row["cruise"] == "ok" and
                                           all(value == "ok" for value in row["contact"].values()) for row in rows),
                contact_types={piece: sum(row["contact"].get(piece) == "ok" for row in rows)
                               for piece in sorted({piece for row in rows for piece in row["contact"]})})


def screen_profile(offset, riser):
    profile = lateral_profile(offset, riser)
    horizontal_max = max(hypot(*(a-b for a, b in zip(profile.site_xyz(site)[:2], profile.arm_origin[:2])))
                         for site in chess.SQUARE_NAMES)
    if not _mount_clear(profile) or horizontal_max > 560.:
        return dict(offset_mm=offset, riser_mm=riser, horizontal_max_mm=horizontal_max, eligible=False)
    probes = static_checks(profile, (*SCREEN_BOARD, *SCREEN_DEPOSITS), screen=True)
    board = totals(probes[:len(SCREEN_BOARD)])
    deposits = totals(probes[len(SCREEN_BOARD):])
    return dict(offset_mm=offset, riser_mm=riser, horizontal_max_mm=horizontal_max, eligible=True,
                board=board, deposits=deposits, sites=probes)


def verify(profile, source, destination, piece, neighbors):
    evidence = dict(source=source, destination=destination, piece=piece, neighbors=neighbors)
    contents = {site: chess.Piece.from_symbol(symbol) for site, symbol in {**neighbors, source: piece}.items()}
    cancelled = Event()
    timer = Timer(LIMIT_SECONDS, cancelled.set)
    started = monotonic()
    timer.start()
    try:
        for site, occupant in contents.items():
            if site in profile.deposit_sites and site not in profile.deposit_sites_for_color(occupant.color):
                raise ValueError(f"Colore incompatibile con il deposito {site}")
        model = ArmModel.from_profile(profile)
        initial = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                                is_clear=obstacle_check(profile, contents))
        plan = transfer_plan(profile, profile.home_xyz, contents, [(source, destination)])
        run = plan_route(profile, plan, initial, cancelled, max_alternatives=ALTERNATIVES)
        expected = contents.copy()
        expected[destination] = expected.pop(source)
        if dict(run.plan.final_inventory) != expected:
            raise MotionError("Inventario finale diverso dal trasferimento richiesto.")
        evidence.update(status="verified", samples=sum(map(len, run.samples.values())),
                        alternatives=run.alternatives_tested, waypoints=run.plan.waypoints,
                        joints_rad=[run.samples[id(step)] for step in run.plan.steps])
    except MotionError as error:
        evidence.update(status="timeout" if cancelled.is_set() else "blocked",
                        detail=str(error), at=error.target)
        if isinstance(error, TrajectoryError):
            evidence["stage"] = error.step.label if error.step else None
            evidence["constraints"] = error.constraints
    finally:
        timer.cancel()
        timer.join()
    evidence["seconds"] = round(monotonic()-started, 2)
    print(f"{source} → {destination} {piece}: {evidence['status']} ({evidence['seconds']} s)", flush=True)
    return evidence


def main():
    screening = []
    for offset, riser in MOUNTINGS:
        result = screen_profile(offset, riser)
        screening.append(result)
        print(f"Base {offset:g}/{riser:g} mm · eligible={result['eligible']}", flush=True)
    # Prefer broad coverage with lift and contact, then minimize offset and riser.
    best = max((item for item in screening if item["eligible"]), key=lambda item: (
        sum(item[group]["horizontal_and_contact"] for group in ("board", "deposits")),
        sum(item[group]["some_contacts"] for group in ("board", "deposits")),
        sum(item[group]["cruise"] for group in ("board", "deposits")), -item["offset_mm"], -item["riser_mm"]))
    profile = lateral_profile(best["offset_mm"], best["riser_mm"])
    board = static_checks(profile, chess.SQUARE_NAMES)
    deposits = static_checks(profile, profile.deposit_sites)
    original = MotionProfile()
    original_board = static_checks(original, chess.SQUARE_NAMES)
    original_deposits = static_checks(original, original.deposit_sites)
    report = dict(screening=screening, selected=dict(offset_mm=best["offset_mm"], riser_mm=best["riser_mm"]),
                  profile=asdict(profile), footprint_mm=bench_dimensions(profile),
                  board=dict(totals=totals(board), sites=board), deposits=dict(totals=totals(deposits), sites=deposits),
                  original=dict(board=totals(original_board), deposits=totals(original_deposits),
                                footprint_mm=bench_dimensions(original)),
                  seconds_per_transfer=LIMIT_SECONDS, maximum_alternatives=ALTERNATIVES, transfers=[])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT, report)
    print(f"Profilo selezionato · {report['selected']} · {report['board']['totals']} · {report['deposits']['totals']}",
          flush=True)
    for case in CASES:
        report["transfers"].append(verify(profile, *case))
        write_json(OUTPUT, report)


if __name__ == "__main__":
    main()
