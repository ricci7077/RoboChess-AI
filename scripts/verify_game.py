"""Partita completa offline fra un generatore legale ripetibile e Stockfish."""
from __future__ import annotations

import argparse
from pathlib import Path
import random

from robochess.engine import best_move, locate_engine
from robochess.game import Game
from robochess.session import Session


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--engine", default=locate_engine())
    options = parser.parse_args()
    player = random.Random(options.seed)
    session = Session()
    while not session.game.finished:
        board = session.game.board
        if board.turn:
            session.human_move(player.choice(list(board.legal_moves)))
        else:
            session.start_robot(best_move(board, options.engine, seconds=.05))
            while session.sim.active:
                session.tick(2)
    if options.save:
        session.save(options.save)
        restored = Session(Game.load(options.save))
        if restored.sim.inventory != session.sim.inventory:
            raise RuntimeError("Inventario differente dopo il ripristino.")
    print(f"{session.game.status} · {len(session.game.board.move_stack)} semimosse")
    print(session.game.board.fen())


if __name__ == "__main__":
    main()
