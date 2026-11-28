"""Campagna riproducibile del ciclo ottico virtuale contro Stockfish."""
from __future__ import annotations

import argparse
from pathlib import Path
import random
from time import perf_counter, process_time

import chess

from robochess.autonomy import AutonomousGame, Phase
from robochess.engine import best_move, locate_engine
from robochess.game import write_json
from robochess.session import Session


def run(seed: int, executable: str, nodes: int, max_plies: int) -> dict:
    start, cpu = perf_counter(), process_time()
    game = AutonomousGame(Session())
    chess_game = game.session.game
    generator = random.Random(seed)
    move = None
    time = 0.
    error = ""
    verified = 0
    samples: list[float] = []
    engine_ms: list[float] = []
    reply_ms: list[float] = []

    def feed(frame):
        nonlocal time
        for _ in range(6):
            time += .14
            result = game.feed(frame.copy(),time)
            samples.append(game.latest.elapsed_ms)
            if game.phase in (Phase.WAITING,Phase.ENGINE,Phase.CONFIRMATION,Phase.FINISHED):
                return result
        return None

    def engine(board: chess.Board) -> chess.Move:
        tick = perf_counter()
        result = best_move(board,executable,nodes=nodes)
        engine_ms.append((perf_counter()-tick)*1000)
        return result

    try:
        feed(game.camera.read())
        while not chess_game.finished and len(chess_game.board.move_stack)<max_plies:
            if game.phase is Phase.WAITING:
                move = generator.choice(list(chess_game.board.legal_moves))
                observed = feed(game.simulated_input(move))
                if game.phase is Phase.CONFIRMATION:
                    raise ValueError(f"La proposta ottica {move.uci()} richiede conferma manuale.")
                if observed != move:
                    raise ValueError(f"Mossa {move.uci()} non riconosciuta · {game.phase.value}.")
            if game.phase is Phase.ENGINE:
                start_reply = perf_counter()
                move = game.reply(engine)
                reply_ms.append((perf_counter()-start_reply)*1000)
                while game.session.active:
                    game.tick(3)
                    assert len(game.session.sim.stock.records)==32
                verified += 1
            if game.phase not in (Phase.WAITING,Phase.FINISHED):
                raise ValueError("La partita ha lasciato il ciclo atteso.")
            game.session.sim.stock.verify(chess_game.board,game.session.sim.profile)
    except (ValueError,RuntimeError,OSError) as exc:
        error = str(exc)
    if not chess_game.finished and not error:
        error = "Limite di semimosse raggiunto."
    return {"seed":seed,"nodes":nodes,"moves":[m.uci() for m in chess_game.board.move_stack],
            "final_fen":chess_game.board.fen(),"result":chess_game.result,"error":error,
            "attempted":move.uci() if move else None,"robot_verified":verified,
            "originals":len(game.session.sim.stock.records),"elapsed_s":perf_counter()-start,
            "cpu_s":process_time()-cpu,"optical_ms":samples,"engine_ms":engine_ms,
            "reply_and_check_ms":reply_ms,"events":[{"phase":e.phase.name,"detail":e.detail} for e in game.events]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,action="append",required=True)
    parser.add_argument("--engine",default=locate_engine())
    parser.add_argument("--nodes",type=int,default=12000)
    parser.add_argument("--max-plies",type=int,default=160)
    parser.add_argument("--out",type=Path,default=Path(".local/autonomia-040.json"))
    args = parser.parse_args()
    if not args.engine:
        parser.error("Selezionare Stockfish locale.")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    results = []
    for seed in args.seed:
        value = run(seed,args.engine,args.nodes,args.max_plies)
        results.append(value)
        write_json(args.out,{"provenienza":"simulazione con immagini 3D","partite":results})
        print(f"Seme {seed} · {len(value['moves'])} semimosse · {value['result']} · {value['error']}",flush=True)
    return 0 if any(not result["error"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
