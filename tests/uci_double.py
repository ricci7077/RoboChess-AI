"""Doppio UCI per le prove della difficoltà: registra le opzioni ricevute e risponde in modo deterministico.

Valutazione: materiale dopo la mossa, dal punto di vista di chi muove. Con `MultiPV` restituisce le migliori
varianti ordinate; senza limitazione gioca la prima. Con `UCI_LimitStrength` attivo gioca invece l'ultima delle
mosse legali ordinate, così le prove possono verificare che la limitazione arrivi davvero alla ricerca.

Uso: python uci_double.py LOG [--no-elo] [--elo-min N] [--elo-max N] [--no-multipv]
"""
from __future__ import annotations

import sys

import chess

VALUES = {chess.PAWN: 100, chess.KNIGHT: 300, chess.BISHOP: 300, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def material(board: chess.Board, color: chess.Color) -> int:
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values())


def ranked(board: chess.Board) -> list[tuple[chess.Move, int]]:
    mover = board.turn
    scores = []
    for move in board.legal_moves:
        board.push(move)
        score = 10_000 if board.is_checkmate() else material(board, mover)
        board.pop()
        scores.append((move, score))
    return sorted(scores, key=lambda item: (-item[1], item[0].uci()))


def main(argv: list[str]) -> None:
    log_path = argv[0]
    elo = "--no-elo" not in argv
    multipv_supported = "--no-multipv" not in argv
    elo_min = int(argv[argv.index("--elo-min") + 1]) if "--elo-min" in argv else 1320
    elo_max = int(argv[argv.index("--elo-max") + 1]) if "--elo-max" in argv else 3190
    options = {"MultiPV": 1, "UCI_LimitStrength": False}
    board = chess.Board()
    log = open(log_path, "a", encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if line == "uci":
            print("id name Stockfish 19 (doppio di prova)")
            print("id author RoboChess")
            print("option name Threads type spin default 1 min 1 max 1024")
            print("option name Hash type spin default 16 min 1 max 33554432")
            if multipv_supported:
                print("option name MultiPV type spin default 1 min 1 max 256")
            print("option name Skill Level type spin default 20 min 0 max 20")
            if elo:
                print("option name UCI_LimitStrength type check default false")
                print(f"option name UCI_Elo type spin default {elo_min} min {elo_min} max {elo_max}")
            print("uciok")
        elif line == "isready":
            print("readyok")
        elif line.startswith("setoption name "):
            rest = line[len("setoption name "):]
            name, _, value = rest.partition(" value ")
            options[name] = value
            log.write(f"setoption {name}={value}\n")
        elif line.startswith("position"):
            parts = line.split()
            if parts[1] == "startpos":
                board = chess.Board()
                rest = parts[2:]
            else:
                board = chess.Board(" ".join(parts[2:8]))
                rest = parts[8:]
            if rest and rest[0] == "moves":
                for uci in rest[1:]:
                    board.push_uci(uci)
        elif line.startswith("go"):
            moves = ranked(board)
            limited = str(options.get("UCI_LimitStrength")).lower() == "true"
            log.write(f"go limited={limited} elo={options.get('UCI_Elo')} multipv={options.get('MultiPV')}\n")
            count = max(1, int(options.get("MultiPV", 1)))
            for index, (move, score) in enumerate(moves[:count], 1):
                print(f"info depth 1 multipv {index} score cp {score} nodes 1 pv {move.uci()}")
            chosen = moves[-1][0] if limited else moves[0][0]
            print(f"bestmove {chosen.uci()}")
        elif line == "quit":
            break
        sys.stdout.flush()
        log.flush()


if __name__ == "__main__":
    main(sys.argv[1:])
