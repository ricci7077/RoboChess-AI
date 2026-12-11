"""Conversione in `GameRecord` dei formati supportati: PGN, salvataggi JSON di RoboChess, Lichess e Chess.com.

Le funzioni non scrivono sul database e non leggono cartelle non scelte dall'utilizzatore.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re

import chess
import chess.pgn

from .archive_model import (
    GameRecord, RecordError, iso_utc, normalize_name, parse_time_control, pgn_date, pgn_datetime,
    SKIPPED, pgn_from_moves, platform_identity, read_pgn_games, replay, side_of, time_category,
)
from .game import Game, GameError
from .online import FINISH_LABELS


MAX_PGN_FILE = 50 * 1024 * 1024
MAX_JSON_FILE = 4 * 1024 * 1024
MAX_SCAN_FILES = 5000
SKIPPED_FOLDERS = {".git", ".venv", "venv", "__pycache__", "node_modules", "$RECYCLE.BIN"}
MAPPED_HEADERS = {
    "White", "Black", "WhiteElo", "BlackElo", "WhiteRatingDiff", "BlackRatingDiff", "Result", "Date", "UTCDate",
    "UTCTime", "StartTime", "EndDate", "EndTime", "TimeControl", "Termination", "Site", "Link", "FEN", "SetUp",
    "Variant", "ECO", "Opening",
}
STANDARD_VARIANTS = {"", "standard", "from position", "fromposition"}
CHESS_COM_RESULTS = {
    "checkmated": "Scacco matto", "resigned": "Abbandono", "timeout": "Tempo esaurito",
    "abandoned": "Partita abbandonata", "agreed": "Patta d’accordo", "repetition": "Ripetizione",
    "stalemate": "Stallo", "insufficient": "Materiale insufficiente", "50move": "Regola delle 50 mosse",
    "timevsinsufficient": "Tempo esaurito con materiale insufficiente",
}
CHESS_COM_DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
LICHESS_SPEEDS = {"ultraBullet": "ultrabullet", "bullet": "bullet", "blitz": "blitz", "rapid": "rapid",
                  "classical": "classical", "correspondence": "correspondence"}


@dataclass(frozen=True)
class Identity:
    """Scelta dell'utilizzatore per un'importazione: profilo e nomi con cui compare nei PGN locali."""
    profile_id: int | None = None
    names: tuple[str, ...] = ()


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _int(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d{1,5}", value.strip()):
        return int(value)
    return None


def _apply_identity(record: GameRecord, identity: Identity | None) -> GameRecord:
    # I nomi indicati dall'utilizzatore fissano il colore anche senza profilo; mai se entrambi i lati corrispondono.
    if identity is None or record.profile_id is not None or record.user_color is not None:
        return record
    names = {name.casefold() for name in identity.names if name.strip()}
    sides = [color for color, name in (("white", record.white_name), ("black", record.black_name))
             if name.casefold() in names]
    if len(sides) != 1:
        return record
    return record.with_changes(profile_id=identity.profile_id, user_color=sides[0])


# PGN --------------------------------------------------------------------------------------------------------
def record_from_pgn_game(game: chess.pgn.Game, *, source: str = "pgn", source_ref: str | None = None,
                         identity: Identity | None = None) -> GameRecord:
    headers = game.headers
    if headers.get("Variant", "").strip().casefold() not in STANDARD_VARIANTS:
        raise RecordError(f"Variante non supportata: {headers.get('Variant')}.")
    if game.errors:
        raise RecordError(f"Mossa illegale o PGN non valido: {game.errors[0]}")
    board = game.board()
    if type(board) is not chess.Board or board.chess960 or not board.is_valid():
        raise RecordError("Posizione iniziale non valida per gli scacchi standard.")
    moves = tuple(move.uci() for move in game.mainline_moves())
    if not moves:
        raise RecordError("Partita senza mosse.")
    initial = board.fen()
    replay(initial, moves)
    result = headers.get("Result", "*")
    result = result if result in ("1-0", "0-1", "1/2-1/2") else "*"
    termination = headers.get("Termination") or None
    completion = "completed" if result != "*" and termination != "Unterminated" else "interrupted"
    initial_s, increment_s, category = parse_time_control(headers.get("TimeControl"))
    site = headers.get("Link") or headers.get("Site")
    identity_url = platform_identity(headers.get("Link")) or platform_identity(headers.get("Site"))
    platform, platform_id = identity_url if identity_url else ("other", None)
    started = (pgn_datetime(headers.get("UTCDate"), headers.get("UTCTime"))
               or pgn_datetime(headers.get("Date"), headers.get("StartTime") or headers.get("Time")))
    ended = pgn_datetime(headers.get("EndDate"), headers.get("EndTime"))
    event = headers.get("Event", "")
    rated = True if re.match(r"(?i)rated\b", event) else False if re.match(r"(?i)casual\b", event) else None
    extra = {key: value for key, value in headers.items() if key not in MAPPED_HEADERS and value not in ("?", "")}
    opening_name = opening_eco = opening_source = None
    if platform == "lichess" and headers.get("Opening") and headers.get("Opening") != "?":
        opening_name, opening_eco, opening_source = headers["Opening"], headers.get("ECO"), "platform"
    elif headers.get("ECO") or headers.get("Opening"):
        extra["platform_opening"] = " · ".join(filter(None, (headers.get("ECO"), headers.get("Opening"))))
    exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
    pgn = game.accept(exporter).strip() + "\n"
    if len(pgn) > 400_000:
        raise RecordError("PGN della partita troppo grande.")
    white, black = normalize_name(headers.get("White")), normalize_name(headers.get("Black"))
    record = GameRecord(
        platform=platform, source=source, mode="online" if platform in ("lichess", "chesscom") else "imported",
        white_name=white, black_name=black, result=result, completion=completion,
        initial_fen=None if initial == chess.STARTING_FEN else initial, moves_uci=moves, pgn=pgn,
        platform_game_id=platform_id, source_ref=source_ref,
        white_rating=_int(headers.get("WhiteElo")), black_rating=_int(headers.get("BlackElo")),
        white_rating_diff=_int(headers.get("WhiteRatingDiff")), black_rating_diff=_int(headers.get("BlackRatingDiff")),
        termination=termination, rated=rated, time_initial_s=initial_s, time_increment_s=increment_s,
        time_control=headers.get("TimeControl") if headers.get("TimeControl") not in (None, "?", "-") else None,
        time_category=category, started_at=started, ended_at=ended,
        opening_eco=opening_eco, opening_name=opening_name, opening_source=opening_source,
        site_url=site if site and site.startswith("https://") else None, extra=extra,
        white_account=white if platform in ("lichess", "chesscom") else None,
        black_account=black if platform in ("lichess", "chesscom") else None,
    )
    return _apply_identity(record, identity)


def records_from_pgn_text(text: str, *, source_key: str, source: str = "pgn", identity: Identity | None = None,
                          known: frozenset[int] = frozenset()):
    """Restituisce `(record, problema)` per ogni partita. Le partite non valide hanno `record` None.

    `known`: posizioni del file (stessa impronta) già archiviate, restituite come `SKIPPED` senza rileggerle.
    """
    skip = (lambda index: index in known) if known else None
    for index, (game, problem) in enumerate(read_pgn_games(text, skip)):
        if problem:
            yield None, problem
            return
        if game is SKIPPED:
            yield SKIPPED, None
            continue
        label = f"partita {index + 1}"
        try:
            yield record_from_pgn_game(game, source=source, source_ref=f"{source_key}#{index}", identity=identity), None
        except RecordError as exc:
            white, black = game.headers.get("White", "?"), game.headers.get("Black", "?")
            yield None, f"{label} ({white} – {black}): {exc}"


# Salvataggi JSON di RoboChess ------------------------------------------------------------------------------
def record_from_saved_game(path: Path, *, identity: Identity | None = None) -> GameRecord:
    path = Path(path)
    if path.stat().st_size > MAX_JSON_FILE:
        raise RecordError("File JSON troppo grande per un salvataggio di partita.")
    try:
        game = Game.load(path)
    except (GameError, OSError, UnicodeDecodeError) as exc:
        raise RecordError(str(exc)) from exc
    digest = file_digest(path)
    settings = game.settings
    human = settings.get("human", chess.WHITE)
    if human is not None and type(human) is not bool:
        human = None
    if settings.get("physical_assisted") is True:
        mode = "physical"
    elif type(settings.get("digital")) is bool:
        mode = "digital" if settings["digital"] else "simulation"
    else:
        mode = "simulation" if game.physical else "digital"
    color = None if human is None else ("white" if human else "black")
    player = "Giocatore"
    names = {"white": "Stockfish", "black": "Stockfish"}
    if color:
        names[color] = player
    archive_id = settings.get("archive_id")
    uid = archive_id if isinstance(archive_id, str) and re.fullmatch(r"[0-9a-f]{32}", archive_id) else f"json-{digest[:32]}"
    board = game.board
    moves = tuple(move.uci() for move in board.move_stack)
    initial = board.root().fen()
    finished = game.finished
    clock = settings.get("clock") if type(settings.get("clock")) is int else None
    headers = {"Event": "Partita RoboChess", "Site": "RoboChess AI", "White": names["white"],
               "Black": names["black"], "Result": game.result if finished else "*"}
    record = GameRecord(
        platform="local", source="legacy_json", mode=mode, white_name=names["white"], black_name=names["black"],
        result=game.result if finished else "*", completion="completed" if finished else "interrupted",
        initial_fen=None if initial == chess.STARTING_FEN else initial, moves_uci=moves,
        pgn=pgn_from_moves(initial, moves, headers), uid=uid, source_ref=digest,
        user_color=color, opponent_kind="engine" if color else None,
        termination=game.status if finished else "Salvataggio di una partita non conclusa",
        time_initial_s=clock, time_increment_s=0 if clock is not None else None,
        time_category=time_category(clock, 0) if clock is not None else None,
        engine_name="Stockfish" if color else None,
        extra={"file_name": path.name, "file_modified_at": iso_utc(path.stat().st_mtime * 1000),
               "mode_inferred_from_save": True},
    )
    if identity and identity.profile_id is not None and color:
        record = record.with_changes(profile_id=identity.profile_id)
    return record


def looks_like_saved_game(path: Path) -> bool:
    try:
        if path.stat().st_size > MAX_JSON_FILE:
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    return isinstance(data, dict) and data.get("version") == 1 and "moves" in data and "initial_fen" in data


def scan_folder(folder: Path, *, recursive: bool = True, limit: int = MAX_SCAN_FILES) -> list[Path]:
    """File PGN e JSON della sola cartella scelta, senza seguire collegamenti e senza cartelle di sistema."""
    folder = Path(folder)
    if not folder.is_dir():
        raise RecordError("Cartella non trovata.")
    found = []
    for root, directories, files in os.walk(folder, followlinks=False):
        directories[:] = sorted(name for name in directories
                                if name not in SKIPPED_FOLDERS and not name.startswith(".") and recursive)
        for name in sorted(files):
            if name.lower().endswith((".pgn", ".json")):
                path = Path(root) / name
                if not path.is_symlink():
                    found.append(path)
                    if len(found) >= limit:
                        return found
    return found


# Lichess ---------------------------------------------------------------------------------------------------
def record_from_lichess(data: dict) -> GameRecord | None:
    """Partita dall'esportazione NDJSON ufficiale. `None` per le partite non ancora concluse."""
    identifier = data.get("id")
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9]{8}", identifier):
        raise RecordError("Identificativo Lichess non valido.")
    variant = data.get("variant")
    if variant not in ("standard", "fromPosition"):
        raise RecordError(f"Variante non supportata: {variant}.")
    status = data.get("status")
    if status in ("created", "started"):
        return None
    if status not in FINISH_LABELS:
        raise RecordError("Stato della partita Lichess sconosciuto.")
    initial = data.get("initialFen") or chess.STARTING_FEN
    board = chess.Board(initial)
    moves = []
    for san in str(data.get("moves") or "").split():
        try:
            move = board.parse_san(san)
        except ValueError as exc:
            raise RecordError(f"Mossa non valida nell’esportazione Lichess: {san}.") from exc
        moves.append(move.uci())
        board.push(move)
    players = data.get("players") or {}
    sides = {}
    for color in ("white", "black"):
        player = players.get(color) or {}
        user = player.get("user") or {}
        if "aiLevel" in player:
            name, account, kind = f"Stockfish Lichess livello {player['aiLevel']}", None, "engine"
        else:
            name = user.get("name") or user.get("id") or player.get("name") or "Anonimo"
            account, kind = user.get("id") or user.get("name"), "human"
        sides[color] = {"name": name, "account": account, "kind": kind, "rating": _int(player.get("rating")),
                        "diff": _int(player.get("ratingDiff")),
                        "provisional": player.get("provisional") if type(player.get("provisional")) is bool else None}
    winner = data.get("winner")
    if status in ("aborted", "noStart"):
        result, completion = "*", "aborted"
    elif winner == "white":
        result, completion = "1-0", "completed"
    elif winner == "black":
        result, completion = "0-1", "completed"
    else:
        result, completion = "1/2-1/2", "completed"
    clock = data.get("clock") if isinstance(data.get("clock"), dict) else {}
    initial_s, increment_s = _int(clock.get("initial")), _int(clock.get("increment"))
    speed = LICHESS_SPEEDS.get(data.get("speed"))
    opening = data.get("opening") if isinstance(data.get("opening"), dict) else {}
    url = f"https://lichess.org/{identifier}"
    started, ended = iso_utc(data.get("createdAt")), iso_utc(data.get("lastMoveAt"))
    headers = {"Event": ("Rated " if data.get("rated") else "Casual ") + str(data.get("speed", "")) + " game",
               "Site": url, "Date": pgn_date(started), "White": sides["white"]["name"],
               "Black": sides["black"]["name"], "Result": result}
    pgn = data.get("pgn") if isinstance(data.get("pgn"), str) and len(data["pgn"]) < 400_000 else None
    record = GameRecord(
        platform="lichess", source="lichess", mode="online", white_name=sides["white"]["name"],
        black_name=sides["black"]["name"], result=result, completion=completion,
        initial_fen=None if initial in (chess.STARTING_FEN, "startpos") else initial, moves_uci=tuple(moves),
        pgn=pgn or pgn_from_moves(initial, moves, headers), platform_game_id=identifier,
        white_rating=sides["white"]["rating"], black_rating=sides["black"]["rating"],
        white_rating_diff=sides["white"]["diff"], black_rating_diff=sides["black"]["diff"],
        white_provisional=sides["white"]["provisional"], black_provisional=sides["black"]["provisional"],
        termination=FINISH_LABELS[status], rated=data.get("rated") if type(data.get("rated")) is bool else None,
        time_initial_s=initial_s, time_increment_s=increment_s,
        time_control=f"{initial_s}+{increment_s}" if initial_s is not None and increment_s is not None else None,
        time_category=speed or time_category(initial_s, increment_s), started_at=started, ended_at=ended,
        opening_eco=opening.get("eco"), opening_name=opening.get("name"),
        opening_source="platform" if opening.get("name") else None, opening_ply=_int(opening.get("ply")),
        site_url=url, white_account=sides["white"]["account"], black_account=sides["black"]["account"],
        extra={"lichess_status": status, "lichess_perf": data.get("perf"),
               **{"engine_side": color for color in ("white", "black") if sides[color]["kind"] == "engine"}},
    )
    return record


def lichess_analysis(data: dict, record: GameRecord) -> list[dict]:
    """Valutazioni già calcolate dal server Lichess, quando presenti nell'esportazione."""
    entries = data.get("analysis")
    if not isinstance(entries, list) or not entries:
        return []
    board = replay(record.initial_fen, ())
    results = []
    for ply, (entry, uci) in enumerate(zip(entries, record.moves_uci), start=1):
        board.push_uci(uci)
        if not isinstance(entry, dict):
            continue
        judgment = entry.get("judgment") if isinstance(entry.get("judgment"), dict) else {}
        results.append({"ply": ply, "fen": board.fen(), "score_cp": _int(entry.get("eval")),
                        "mate": _int(entry.get("mate")), "best_move": entry.get("best") if isinstance(
                            entry.get("best"), str) else None,
                        "pv": entry.get("variation") if isinstance(entry.get("variation"), str) else None,
                        "explanation": str(judgment.get("comment") or "")[:500]})
    return results


# Chess.com -------------------------------------------------------------------------------------------------
def record_from_chess_com(data: dict) -> GameRecord | None:
    """Partita di un archivio mensile della PubAPI. `None` per regole diverse dagli scacchi standard."""
    if data.get("rules") != "chess":
        return None
    pgn_text = data.get("pgn")
    if not isinstance(pgn_text, str) or len(pgn_text) > 400_000:
        raise RecordError("PGN Chess.com assente o troppo grande.")
    games = list(read_pgn_games(pgn_text))
    if len(games) != 1 or games[0][0] is None:
        raise RecordError("PGN Chess.com non valido.")
    record = record_from_pgn_game(games[0][0], source="chesscom")
    url = data.get("url") if isinstance(data.get("url"), str) else None
    identity = platform_identity(url)
    if identity is None and record.platform != "chesscom":
        raise RecordError("Collegamento Chess.com non riconosciuto.")
    white = data.get("white") if isinstance(data.get("white"), dict) else {}
    black = data.get("black") if isinstance(data.get("black"), dict) else {}
    white_result, black_result = white.get("result"), black.get("result")
    if white_result == "win":
        result, code = "1-0", black_result
    elif black_result == "win":
        result, code = "0-1", white_result
    elif white_result in CHESS_COM_DRAWS:
        result, code = "1/2-1/2", white_result
    else:
        result, code = record.result, None
    time_class = data.get("time_class")
    category = time_class if time_class in ("bullet", "blitz", "rapid", "daily") else record.time_category
    extra = dict(record.extra)
    if isinstance(data.get("eco"), str):
        extra["platform_opening_url"] = data["eco"][:300]
    if isinstance(data.get("accuracies"), dict):
        extra["chesscom_accuracies"] = {key: value for key, value in data["accuracies"].items()
                                        if key in ("white", "black") and isinstance(value, (int, float))}
    return record.with_changes(
        platform="chesscom", platform_game_id=identity[1] if identity else record.platform_game_id,
        mode="online", result=result, completion="completed" if result != "*" else "interrupted",
        termination=CHESS_COM_RESULTS.get(code, record.termination),
        white_name=normalize_name(white.get("username") or record.white_name),
        black_name=normalize_name(black.get("username") or record.black_name),
        white_rating=_int(white.get("rating")) if _int(white.get("rating")) is not None else record.white_rating,
        black_rating=_int(black.get("rating")) if _int(black.get("rating")) is not None else record.black_rating,
        white_account=white.get("username") or record.white_account,
        black_account=black.get("username") or record.black_account,
        rated=data.get("rated") if type(data.get("rated")) is bool else record.rated,
        time_category=category, ended_at=iso_utc(data["end_time"] * 1000) if type(data.get("end_time")) is int
        else record.ended_at, site_url=url or record.site_url, extra=extra,
    )


def same_account(record: GameRecord, username: str) -> str | None:
    return side_of(username, record.white_account, record.black_account)
