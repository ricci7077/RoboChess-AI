"""Partite sintetiche ripetibili per prove, benchmark e schermate dell'archivio.

Tutti i nomi sono chiaramente fittizi («Sintetico …»). Nessuna partita reale viene generata o imitata.

    python -m scripts.archive_synthetic --games 1000 --output .local/archive-demo/demo.sqlite3
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import random
import sys

import chess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from robochess.difficulty import resolve  # noqa: E402
from robochess.archive_model import GameRecord, pgn_date, pgn_from_moves, time_category  # noqa: E402


OPENING_LINES = (
    "e2e4 e7e5 g1f3 b8c6 f1b5", "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6",
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6", "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6",
    "e2e4 e7e6 d2d4 d7d5", "e2e4 c7c6 d2d4 d7d5", "c2c4 e7e5", "g1f3 d7d5 g2g3",
    "e2e4 d7d5 e4d5 d8d5", "d2d4 d7d5 c1f4",
)
OPPONENTS = ("Sintetico Alfa", "Sintetico Beta", "Sintetico Gamma", "Sintetico Delta", "Sintetico Epsilon")
CONTROLS = ((60, 0), (180, 2), (300, 0), (600, 5), (900, 10), (1800, 0))


def random_game(rng: random.Random, opening: str, max_plies: int) -> tuple[list[str], str]:
    board = chess.Board()
    moves = []
    for uci in opening.split():
        board.push_uci(uci)
        moves.append(uci)
    while not board.is_game_over() and len(moves) < max_plies:
        legal = list(board.legal_moves)
        captures = [move for move in legal if board.is_capture(move)]
        move = rng.choice(captures if captures and rng.random() < .6 else legal)
        board.push(move)
        moves.append(move.uci())
    outcome = board.outcome()
    result = outcome.result() if outcome else rng.choice(("1-0", "0-1", "1/2-1/2"))
    return moves, result


def synthetic_records(count: int, *, seed: int = 48, profile_name: str = "Sintetico Utente",
                      start: datetime | None = None) -> list[GameRecord]:
    rng = random.Random(seed)
    # Generatore separato per i livelli Elo (0.4.9): gli altri campi restano identici alle versioni precedenti.
    levels = random.Random(seed + 4900)
    level_keys = ("first_steps", "beginner", "advanced_beginner", "casual", "intermediate", "upper_intermediate",
                  "expert", "advanced", "maximum")
    start = start or datetime(2025, 1, 1, tzinfo=timezone.utc)
    ratings = {"lichess": {"blitz": 1500, "rapid": 1550, "bullet": 1450, "classical": 1600},
               "chesscom": {"blitz": 1200, "rapid": 1250, "bullet": 1150}}
    records = []
    for index in range(count):
        moment = start + timedelta(hours=index * 7 + rng.randint(0, 5))
        platform = rng.choices(("local", "lichess", "chesscom", "other"), (4, 3, 2, 1))[0]
        color = rng.choice(("white", "black"))
        moves, result = random_game(rng, rng.choice(OPENING_LINES), rng.randint(30, 120))
        opponent = rng.choice(OPPONENTS)
        initial, increment = rng.choice(CONTROLS)
        category = time_category(initial, increment)
        user_name = profile_name if platform in ("local", "other") else "sintetico_utente"
        white, black = (user_name, opponent) if color == "white" else (opponent, user_name)
        user_rating = opponent_rating = diff = None
        if platform in ("lichess", "chesscom") and category in ratings[platform]:
            user_rating = ratings[platform][category]
            opponent_rating = user_rating + rng.randint(-150, 150)
            score = {"1-0": 1, "0-1": 0, "1/2-1/2": .5}[result]
            score = score if color == "white" else 1 - score
            diff = round(16 * (score - .5) * 2) + rng.randint(-2, 2)
            ratings[platform][category] = max(600, user_rating + diff)
        elif platform in ("lichess", "chesscom"):
            category = "blitz"
            initial, increment = 180, 2
            user_rating = ratings[platform]["blitz"]
            opponent_rating = user_rating + rng.randint(-100, 100)
        mode = {"local": rng.choice(("digital", "simulation", "physical")), "lichess": "online",
                "chesscom": "online", "other": "imported"}[platform]
        engine = platform == "local"
        if engine:
            opponent = "Stockfish"
            white, black = (user_name, opponent) if color == "white" else (opponent, user_name)
        aborted = rng.random() < .02
        completion = "aborted" if aborted else "completed"
        game_result = "*" if aborted else result
        ratings_by_color = {color: user_rating, ("black" if color == "white" else "white"): opponent_rating}
        headers = {"Event": "Partita sintetica di prova", "Site": "RoboChess AI · dati sintetici",
                   "Date": pgn_date(moment.isoformat()), "White": white, "Black": black, "Result": game_result}
        skill = rng.choice((1, 5, 10, 15, 20)) if engine else None
        strength = None
        if engine and levels.random() > .2:  # una partita su cinque resta con l'abilità 0–20 delle versioni precedenti
            strength = resolve(levels.choice(level_keys))
            skill = 20 if strength.kind == "unlimited" else None
        records.append(GameRecord(
            platform=platform, source={"local": "autosave", "lichess": "lichess", "chesscom": "chesscom",
                                       "other": "pgn"}[platform],
            mode=mode, white_name=white, black_name=black, result=game_result, completion=completion,
            initial_fen=None, moves_uci=tuple(moves), pgn=pgn_from_moves(None, moves, headers),
            platform_game_id=f"S{index:07d}" if platform == "lichess" else (
                f"live/{900000000 + index}" if platform == "chesscom" else None),
            source_ref=f"sintetico#{index}" if platform == "other" else None,
            user_color=color, opponent_kind="engine" if engine else "human",
            white_rating=ratings_by_color["white"], black_rating=ratings_by_color["black"],
            white_rating_diff=diff if color == "white" else None, black_rating_diff=diff if color == "black" else None,
            rated=None if platform in ("local", "other") else rng.random() < .8,
            time_initial_s=initial, time_increment_s=increment, time_control=f"{initial}+{increment}",
            time_category=category, started_at=moment.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            ended_at=(moment + timedelta(minutes=20)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            engine_name=("Stockfish 19" if strength else "Stockfish") if engine else None, engine_skill=skill,
            engine_level=strength.level if strength else None, engine_elo=strength.elo if strength else None,
            engine_strength=strength.kind if strength else None,
            robot_configuration=levels.choice(("DESKTOP", "DESKTOP_LATERAL_500", "OVERHEAD", "OVERHEAD_HYBRID"))
            if mode == "simulation" else None,
            white_account=white if platform in ("lichess", "chesscom") else None,
            black_account=black if platform in ("lichess", "chesscom") else None,
            extra={"synthetic": True},
        ))
    return records


def build_demo(path: Path, count: int, seed: int = 48) -> Path:
    from robochess.archive_store import ArchiveStore

    store = ArchiveStore.open(path)
    try:
        profile = store.create_profile("Sintetico Utente")
        for platform in ("lichess", "chesscom"):
            store.link_account(profile, platform, "sintetico_utente")
        records = [record.with_changes(profile_id=profile) for record in synthetic_records(count, seed=seed)]
        for start in range(0, len(records), 500):
            store.save_many(records[start:start + 500])
    finally:
        store.close()
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--games", type=int, default=300)
    parser.add_argument("--seed", type=int, default=48)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("Il file di destinazione esiste già: scegli un nuovo percorso.")
    build_demo(args.output, args.games, args.seed)
    print(f"{args.games} partite sintetiche in {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
