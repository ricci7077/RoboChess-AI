"""Partita completa offline fra un generatore legale ripetibile e Stockfish."""
from __future__ import annotations

import argparse
from pathlib import Path
import random

import chess

from robochess.engine import best_move, locate_engine
from robochess.game import Game, write_json
from robochess.geometry import MotionProfile
from robochess.session import Session


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--engine", default=locate_engine())
    parser.add_argument("--nodes", type=int, help="Budget UCI riproducibile a parità di binario")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--fen", default=chess.STARTING_FEN)
    parser.add_argument("--engines", action="store_true", help="Usa Stockfish per entrambi i colori")
    parser.add_argument("--digital", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--max-plies", type=int, default=240)
    options = parser.parse_args()
    player = random.Random(options.seed)
    profile = MotionProfile.load(options.profile) if options.profile else None
    session = Session(Game(chess.Board(options.fen)),profile,human_color=None if options.engines else chess.WHITE,
                      digital=options.digital)
    error, attempted = None, None
    while not session.game.finished and len(session.game.board.move_stack) < options.max_plies:
        board = session.game.board
        try:
            if board.turn == session.human_color:
                attempted = player.choice(list(board.legal_moves))
                session.human_move(attempted)
            else:
                attempted = best_move(board,options.engine,seconds=.05,nodes=options.nodes)
                session.start_robot(attempted)
                while session.sim.active:
                    session.tick(2)
                    if len(session.sim.stock.records) != 32:
                        raise RuntimeError("Il numero di pezzi originali è cambiato.")
        except (ValueError,RuntimeError) as exc:
            error = str(exc)
            break
    if not session.game.finished and error is None:
        error = "Budget di semimosse raggiunto."
    if options.report:
        write_json(options.report,{"initial_fen": options.fen,"fen":session.game.board.fen(),
                   "moves":[move.uci() for move in session.game.board.move_stack],
                   "attempted":attempted.uci() if attempted else None,"finished":session.game.finished,
                   "result":session.game.result,"error":error,"digital":options.digital,
                   "engines":options.engines,"seed":options.seed,"nodes":options.nodes})
    if error:
        print(f"Arresto dopo {len(session.game.board.move_stack)} semimosse · {error}")
        return 1
    if options.save:
        session.save(options.save)
        restored = Session(Game.load(options.save),profile)
        if restored.sim.stock != session.sim.stock or restored.game.board.fen() != session.game.board.fen():
            raise RuntimeError("Inventario differente dopo il ripristino.")
    print(f"{session.game.status} · {len(session.game.board.move_stack)} semimosse")
    print(session.game.board.fen())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
