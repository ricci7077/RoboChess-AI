"""Verify exactly eight synthetic Phase 2 transfers from the P01 parking pose."""

from dataclasses import asdict
from pathlib import Path
from threading import Event, Timer
from time import monotonic

import chess

from robochess.articulated import TrajectoryError, obstacle_check, plan_route
from robochess.game import write_json
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.motion import transfer_plan
from robochess.robotics.hybrid import nominal_profile, phase1


CASES = (
    ("d4", "e5", "N", {"a1": "R", "h8": "k"}),
    ("d5", "e4", "K", {"a8": "r", "h1": "R"}),
    ("a1", "h8", "R", {"b1": "N", "g8": "n"}),
    ("a8", "h1", "q", {"a7": "p", "h2": "P"}),
    ("a1", "C10", "Q", {"C11": "p", "b1": "N"}),
    ("C10", "a1", "Q", {"C11": "p", "b1": "N"}),
    ("h8", "C29", "q", {"C28": "P", "g8": "n"}),
    ("C29", "h8", "q", {"C28": "P", "g8": "n"}),
)
SECONDS_PER_CASE = 45
ALTERNATIVES = 3


def verify(profile, source, target, symbol, occupants):
    stopped = Event()
    timer = Timer(SECONDS_PER_CASE, stopped.set)
    start = monotonic()
    timer.start()
    model = ArmModel.from_profile(profile)
    inventory = {key: chess.Piece.from_symbol(value) for key, value in {**occupants, source: symbol}.items()}
    evidence = {"source": source, "destination": target, "piece": symbol, "other_pieces": occupants}
    try:
        initial = model.inverse(profile.home_xyz, grip=profile.arm.limits[5][0],
                                is_clear=obstacle_check(profile, inventory))
        plan = transfer_plan(profile, profile.home_xyz, inventory, [(source, target)])
        run = plan_route(profile, plan, initial, stopped, max_alternatives=ALTERNATIVES)
        expected = inventory.copy()
        expected[target] = expected.pop(source)
        assert dict(run.plan.final_inventory) == expected
        evidence.update(status="verified", joint_samples=sum(map(len, run.samples.values())),
                        alternatives=run.alternatives_tested, waypoints=run.plan.waypoints,
                        target_x_y_z=profile.site_xyz(target))
    except MotionError as exc:
        evidence.update(status="timeout" if stopped.is_set() else "blocked",
                        detail=str(exc), at=exc.target)
        if isinstance(exc, TrajectoryError):
            evidence["stage"] = exc.step.label if exc.step is not None else None
            evidence["constraints"] = exc.constraints
    finally:
        timer.cancel()
        timer.join()
    evidence["seconds"] = round(monotonic() - start, 2)
    print(f"{source} → {target} {symbol}: {evidence['status']} ({evidence['seconds']} s)", flush=True)
    return evidence


def main():
    profile = nominal_profile()
    cases = []
    output = Path("hardware/overhead/hybrid/reports/P01_TRANSFER_CHECKS.json")
    output.parent.mkdir(exist_ok=True)
    for spec in CASES:
        cases.append(verify(profile, *spec))
        write_json(output, {"revision": phase1()["revision"], "step_sha256": phase1()["step_sha256"],
                            "profile": asdict(profile), "seconds_per_case": SECONDS_PER_CASE,
                            "alternative_budget": ALTERNATIVES, "requested": len(CASES), "cases": cases})


if __name__ == "__main__":
    main()
