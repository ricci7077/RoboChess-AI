"""Sentinelle di deposito, webcam e struttura per il RoArm sospeso."""
import argparse

import chess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

from robochess.articulated import obstacle_check
from robochess.game import write_json
from robochess.geometry import MotionError
from robochess.kinematics import ArmModel
from robochess.reachability import check_deposit
from robochess.robotics.overhead import camera_candidates, camera_visibility, profile
from robochess.session import Session


def probe(candidate):
    label, p = candidate
    robot = ArmModel.from_profile(p)
    check = obstacle_check(p, {})
    try:
        parked = robot.inverse(p.home_xyz, is_clear=check)
    except MotionError:
        views = []
    else:
        views = [{"xyz": xyz, "corners": camera_visibility(p, parked, xyz)} for xyz in camera_candidates(p)]
    outcomes = [check_deposit(p, robot, f"C{i}", max_alternatives=0) for i in (0,7,14,21,29)]
    return {"configuration": "OVERHEAD", "label": label, "profile": asdict(p),
            "camera_at_park": views, "bidirectional": sum(c.transfer and c.recoverable for c in outcomes),
            "sentinels": [asdict(c) for c in outcomes]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--workers", type=int, default=2)
    args = cli.parse_args()
    p = profile()
    candidates = [
        ("laterali", p),
        ("perimetro", profile(tray_distance=25., tray_columns=8, tray_start_y=113.5)),
        ("modulari-rialzati", profile(tray_z=25., tray_distance=25., tray_columns=8, tray_start_y=113.5)),
        ("modulari-35", profile(tray_z=35., tray_distance=25., tray_start_y=172.)),
        ("decentrato-15", profile(board_offset=15.)),
        ("profilato-20", replace(p,support_width_mm=20.)),
        ("profilato-30", replace(p,support_width_mm=30.)),
    ]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        result = list(pool.map(probe, candidates))
    session = Session(profile=p, human_color=None)
    observations = []
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6"):
        before = [camera_visibility(p,session.arm_pose,xyz) for xyz in camera_candidates(p)]
        session.start_robot(chess.Move.from_uci(uci))
        while session.active:
            session.tick(2)
        after = [camera_visibility(p,session.arm_pose,xyz) for xyz in camera_candidates(p)]
        observations.append({"move":uci, "before":before, "after":after, "fault":session.fault})
    write_json(args.out, {"candidates":result, "moves":observations})
    for report in result:
        print(report["label"], report["bidirectional"], report["camera_at_park"], flush=True)


if __name__ == "__main__":
    main()
