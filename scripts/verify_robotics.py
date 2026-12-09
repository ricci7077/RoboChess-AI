"""Campagna offline Stockfish e riproduzione di preflight robotici interrotti."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import gzip
import json
from math import isfinite
from pathlib import Path
from threading import Event, Timer
from time import perf_counter

import chess

from robochess.articulated import TrajectoryError
from robochess.engine import EngineError, best_move, locate_engine
from robochess.game import Game, write_json
from robochess.geometry import MotionError, MotionProfile
from robochess.inventory import InventoryError, PhysicalInventory, PromotionUnavailable
from robochess.motion import MoveRequest
from robochess.session import Session, resolve_move


SCENARIOS = (
    ("iniziale", "", None),
    ("italiana", "e4 e5 Nf3 Nc6 Bc4 Bc5", None),
    ("siciliana", "e4 c5 Nf3 d6 d4 cxd4 Nxd4", None),
    ("gambetto-donna", "d4 d5 c4 e6 Nc3 Nf6", None),
    ("caro-kann", "e4 c6 d4 d5 Nc3 dxe4 Nxe4", None),
    ("arrocco-nero", "e4 e5 Nf3 Nc6 Nc3 Nf6 d3 d5 exd5 Nxd5 Nxd5 Qxd5 Be3 f5 Be2 Bd7 O-O", "e8c8"),
    ("arrocco-bianco", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"),
    ("en-passant", "7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", "e5d6"),
    ("promozione-con-cattura", "1r5k/P7/8/8/8/8/8/7K w - - 0 1", "a7b8n"),
    ("finale", "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", None),
)


def initial_board(specification: str) -> chess.Board:
    if "/" in specification:
        return chess.Board(specification)
    board = chess.Board()
    for san in specification.split():
        board.push_san(san)
    return board


def checkpoint(session: Session) -> dict:
    return {"fen": session.game.board.fen(), "inventory": session.sim.stock.dump(),
            "joints": session.arm_pose.joints, "tcp": session.sim.position}


def error_detail(error: Exception) -> dict:
    chain = []
    cause = error
    while cause is not None:
        chain.append(cause)
        cause = cause.__cause__
    trajectory = next((item for item in chain if isinstance(item, TrajectoryError)), None)
    step = getattr(trajectory, "step", None)
    piece = getattr(trajectory, "piece", None)
    return {
        "message": str(error), "cause": type(error).__name__,
        "target": getattr(error, "target", None),
        "phase": step.label if step else None, "site": step.site if step else None,
        "piece": piece.symbol() if piece else None,
        "constraints": getattr(trajectory, "constraints", ()),
    }


def run_case(index: int, executable: str, nodes: int, max_plies: int, output: Path,
             recorded: tuple[str, ...] | None = None, configuration: str = "DESKTOP",
             height: float = 575., motion_profile: MotionProfile | None = None,
             planning_timeout: float | None = None) -> dict:
    name, setup, forced = SCENARIOS[index % len(SCENARIOS)]
    skill = 5 if index % 2 else 20
    case_id = f"{index+1:02d}-{name}"
    game = Game(initial_board(setup))
    robot_profile = motion_profile
    if robot_profile is not None and robot_profile.configuration!=configuration:
        raise ValueError("Il profilo e la configurazione della campagna non coincidono.")
    if robot_profile is None and configuration == "OVERHEAD":
        from robochess.robotics.overhead import profile as overhead_profile

        robot_profile = overhead_profile(height)
    session = Session(game, profile=robot_profile, human_color=None)
    profile = asdict(session.sim.profile)
    steps, failures = [], []
    progress = output / f"{case_id}.progress.json"
    outcome = "ply_limit"
    for ply in range(max_plies):
        if game.finished:
            break
        if recorded is not None and ply >= len(recorded):
            outcome = "recording_end"
            break
        move = run = None
        expired = Event() if planning_timeout is not None else None
        before = checkpoint(session)
        planned_seconds = execution_seconds = None
        start = perf_counter()
        try:
            if recorded is not None:
                move = game.board.parse_uci(recorded[ply])
            elif ply == 0 and forced:
                move = game.board.parse_uci(forced)
            else:
                move = best_move(game.board, executable, nodes=nodes, skill=skill)
            if expired is not None:
                write_json(progress, {"id":case_id,"ply":ply+1,"pending":move.uci(),
                                      "moves":steps,"before":before})
                print(case_id, f"mossa {ply+1}", move.uci(), "in pianificazione", flush=True)
            start = perf_counter()
            request = session.prepare_robot(move)
            timer = Timer(planning_timeout,expired.set) if expired is not None else None
            if timer is not None:
                timer.start()
            try:
                run = resolve_move(request,session.arm_pose,expired)
            finally:
                if timer is not None:
                    timer.cancel()
                    timer.join()
            if expired is not None and expired.is_set():
                raise MotionError("Tempo di pianificazione esaurito.")
            planned_seconds = perf_counter() - start
            session.accept_robot(move, request, run)
            start = perf_counter()
            while session.active:
                session.tick(2)
                if len(session.sim.stock.records) != 32:
                    raise RuntimeError("L’inventario ha cambiato il numero di originali.")
            execution_seconds = perf_counter() - start
            if session.fault:
                raise MotionError(session.fault, target=session.collision_point)
        except (ValueError, RuntimeError) as error:
            if expired is not None and expired.is_set() and planned_seconds is None:
                outcome = "planning_timeout"
            elif isinstance(error, PromotionUnavailable):
                outcome = "promotion_unavailable"
            elif isinstance(error, EngineError):
                outcome = "engine_error"
            elif isinstance(error, InventoryError):
                outcome = "inventory_error"
            else:
                outcome = "execution_error" if run else "planning_error"
            board = chess.Board(before["fen"])
            required = (1 + int(board.is_capture(move)) + int(board.is_castling(move)) + int(bool(move.promotion))
                        if move else 0)
            failures.append({**error_detail(error), "move": move.uci() if move else None,
                             "required_transfers": required,
                             "stage": outcome, "seconds": perf_counter()-start,
                             "before": before, "partial": checkpoint(session)})
            break
        steps.append({
            "uci": move.uci(), "transfers": sum(step.kind == "place" for step in run.plan.steps),
            "alternatives_tested": run.alternatives_tested,
            "planning_s": planned_seconds, "execution_s": execution_seconds,
        })
    if game.finished and not failures:
        outcome = "finished"
    result = {"configuration": configuration, "id": case_id, "setup": name, "nodes": nodes, "skill": skill, "ply_limit": max_plies,
              "initial_fen": initial_board(setup).fen(), "result": game.result, "outcome": outcome,
              "moves": steps, "failures": failures, "final": checkpoint(session), "profile": profile}
    if planning_timeout is not None:
        result["planning_timeout_s"] = planning_timeout
    game.export_pgn(output / f"{case_id}.pgn", "Stockfish", "Stockfish")
    write_json(output / f"{case_id}.json", result)
    if planning_timeout is not None:
        progress.unlink(missing_ok=True)
    return result


def replay(report: dict) -> dict:
    report = (report.get("interruzione_robotica") or
              report.get("settings", {}).get("robotics_interruption") or report)
    if "attempted" in report and "stock" in report:
        failure = {"move": report["attempted"], "before": {**report, "inventory": report["stock"]}}
    else:
        failure = next((item for item in report.get("failures", ()) if item.get("move") and item.get("before")), None)
    if failure is None:
        raise ValueError("Il rapporto non contiene una mossa interrotta.")
    before = failure["before"]
    profile = MotionProfile.from_mapping(report["profile"])
    board = chess.Board(before["fen"])
    stock = PhysicalInventory.load(before["inventory"], board, profile)
    session = Session(Game(board), profile, human_color=None, stock=stock)
    pose = session.arm_model.forward(tuple(before["joints"]))
    request = MoveRequest(board, board.parse_uci(failure["move"]), profile, tuple(before["tcp"]), stock)
    try:
        run = resolve_move(request, pose)
    except (ValueError, RuntimeError) as error:
        return {"resolved": False, **error_detail(error)}
    joint, degrees_to_limit, phase = run.minimum_joint_clearance()
    return {"resolved": True, "alternatives_tested": run.alternatives_tested,
            "minimum_joint_margin": {"joint": joint, "degrees": degrees_to_limit, "phase": phase},
            "waypoints": run.plan.waypoints, "transfer_count": sum(s.kind == "place" for s in run.plan.steps)}


def recorded_cases(path: Path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            data = json.load(stream)
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data["current"]
    for case in data:
        attempted = (*[move["uci"] for move in case["moves"]],
                     *(failure["move"] for failure in case["failures"] if failure["move"]))
        yield int(case["id"].split("-", 1)[0]) - 1, case["nodes"], case["ply_limit"], attempted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", default=locate_engine())
    parser.add_argument("--nodes", default=500, type=int)
    parser.add_argument("--games", default=20, type=int)
    parser.add_argument("--max-plies", default=24, type=int)
    parser.add_argument("--workers", default=2, type=int)
    parser.add_argument("--configuration", choices=("DESKTOP", "OVERHEAD"))
    parser.add_argument("--height", type=float)
    parser.add_argument("--profile", type=Path, help="Usa un profilo robotico JSON già salvato.")
    parser.add_argument("--planning-timeout", type=float, metavar="SECONDS",
                        help="Limita la pianificazione per mossa e registra il punto di interruzione.")
    parser.add_argument("--out", type=Path, default=Path(".local/robotics-campaign"))
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--repeat", type=Path, help="Rigioca tutte le scelte già registrate, senza ricalcolare Stockfish")
    args = parser.parse_args()
    if args.replay:
        print(json.dumps(replay(json.loads(args.replay.read_text(encoding="utf-8"))), ensure_ascii=False))
        return 0
    if (not args.repeat and not args.engine) or min(args.games, args.nodes, args.max_plies, args.workers) < 1:
        parser.error("Servono Stockfish locale e budget positivi.")
    if args.planning_timeout is not None and (not isfinite(args.planning_timeout) or args.planning_timeout<=0):
        parser.error("--planning-timeout deve essere un numero finito e positivo")
    motion_profile = None
    if args.profile is not None:
        if args.height is not None:
            parser.error("--profile usa l'altezza del file ed esclude --height")
        try:
            motion_profile = MotionProfile.load(args.profile)
        except MotionError as exc:
            parser.error(str(exc))
        if args.configuration is not None and motion_profile.configuration!=args.configuration:
            parser.error("Il profilo e la configurazione della campagna non coincidono.")
    configuration = args.configuration or (motion_profile.configuration if motion_profile else "DESKTOP")
    height = 575. if args.height is None else args.height
    args.out.mkdir(parents=True, exist_ok=True)
    reports = []
    cases = (recorded_cases(args.repeat) if args.repeat else
             ((index, args.nodes, args.max_plies, None) for index in range(args.games)))
    with ProcessPoolExecutor(max_workers=args.workers) as workers:
        jobs = [workers.submit(run_case,index,args.engine,nodes,max_plies,args.out,recorded,configuration,height,
                               motion_profile,args.planning_timeout)
                for index, nodes, max_plies, recorded in cases]
        for job in as_completed(jobs):
            result = job.result()
            reports.append(result)
            print(result["id"], result["outcome"], len(result["moves"]), flush=True)
    write_json(args.out / "campaign.json", sorted(reports, key=lambda report: report["id"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
