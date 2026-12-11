"""Salvataggio automatico delle partite nell'archivio.

Partite locali: un'istantanea leggera (FEN iniziale, mosse, impostazioni) viene presa nel thread Qt e convertita
nel thread dell'archivio. Le partite non concluse sono salvate «in corso» al più ogni `INTERVAL_S` secondi, così
restano recuperabili dopo una chiusura imprevista. Partite online: solo dopo la conclusione confermata dal server.
"""
from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
import uuid

import chess

from .archive_model import GameRecord, iso_utc, pgn_date, pgn_from_moves, time_category
from .archive_store import ArchiveStore
from .archive_db import utc_now
from .online import FINISH_LABELS


INTERVAL_S = 5.0
ARCHIVE_ID = "archive_id"
STARTED = "archive_started"


@dataclass(frozen=True)
class LocalSnapshot:
    uid: str
    initial_fen: str
    moves: tuple[str, ...]
    finished: bool
    result: str
    status: str
    human: bool | None
    mode: str
    engine_skill: int | None
    clock_s: int | None
    started_at: str | None
    completion: str
    session: str
    profile_id: int | None
    profile_name: str | None
    # 0.4.9: avversario (forza, ricerca, cambi di livello), incremento e configurazione robotica simulata.
    engine: dict | None = None
    increment_s: int = 0
    robot_configuration: str | None = None


def local_snapshot(game, *, human, mode, engine_skill, profile_id, profile_name, session,
                   completion: str | None = None, engine: dict | None = None,
                   robot_configuration: str | None = None) -> LocalSnapshot:
    """Istantanea della partita locale. Assegna alla partita un identificativo stabile salvato nelle impostazioni."""
    settings = game.settings
    uid = settings.get(ARCHIVE_ID)
    if not isinstance(uid, str) or len(uid) != 32:
        uid = settings[ARCHIVE_ID] = uuid.uuid4().hex
    if not isinstance(settings.get(STARTED), str):
        settings[STARTED] = utc_now()
    clock = settings.get("clock")
    increment = settings.get("increment", 0)
    finished = game.finished
    return LocalSnapshot(
        uid=uid, initial_fen=game.board.root().fen(), moves=tuple(move.uci() for move in game.board.move_stack),
        finished=finished, result=game.result if finished else "*", status=game.status, human=human, mode=mode,
        engine_skill=engine_skill, clock_s=clock if type(clock) is int else None, started_at=settings[STARTED],
        completion=completion or ("completed" if finished else "in_progress"), session=session,
        profile_id=profile_id, profile_name=profile_name, engine=engine,
        increment_s=increment if type(increment) is int and clock else 0,
        robot_configuration=robot_configuration if mode == "simulation" else None)


def engine_columns(snapshot: LocalSnapshot) -> dict:
    """Colonne dell'avversario. Una partita con più livelli non riceve un unico Elo."""
    engine = snapshot.engine or {}
    strength = engine.get("strength")
    if engine.get("changes"):
        return {"engine_level": "variable", "engine_elo": None, "engine_strength": "variable", "engine_skill": None}
    if not isinstance(strength, dict):
        return {"engine_skill": snapshot.engine_skill}
    kind = strength.get("kind")
    skill = strength.get("skill") if kind == "skill" else 20 if kind == "unlimited" else None
    return {"engine_level": strength.get("level"), "engine_elo": strength.get("elo"), "engine_strength": kind,
            "engine_skill": skill}


def record_from_local(snapshot: LocalSnapshot) -> GameRecord:
    color = None if snapshot.human is None else ("white" if snapshot.human else "black")
    player = snapshot.profile_name or "Giocatore"
    names = {"white": "Stockfish", "black": "Stockfish"}
    if color:
        names[color] = player
    ended = utc_now() if snapshot.completion == "completed" else None
    headers = {"Event": "Partita RoboChess", "Site": "RoboChess AI", "Date": pgn_date(snapshot.started_at),
               "White": names["white"], "Black": names["black"], "Result": snapshot.result}
    increment = snapshot.increment_s
    if snapshot.clock_s:
        headers["TimeControl"] = f"{snapshot.clock_s}+{increment}"
    if snapshot.completion == "completed":
        headers["Termination"] = snapshot.status
    initial = None if snapshot.initial_fen == chess.STARTING_FEN else snapshot.initial_fen
    extra = {"session": snapshot.session} if snapshot.completion == "in_progress" else {}
    if snapshot.engine and color:
        extra["engine"] = snapshot.engine
    engine = engine_columns(snapshot) if color else {}
    return GameRecord(
        platform="local", source="autosave", mode=snapshot.mode, white_name=names["white"],
        black_name=names["black"], result=snapshot.result, completion=snapshot.completion, initial_fen=initial,
        moves_uci=snapshot.moves, pgn=pgn_from_moves(initial, snapshot.moves, headers), uid=snapshot.uid,
        profile_id=snapshot.profile_id if color else None, user_color=color,
        opponent_kind="engine" if color else None,
        termination=snapshot.status if snapshot.completion == "completed" else (
            "Partita interrotta" if snapshot.completion == "interrupted" else None),
        time_initial_s=snapshot.clock_s, time_increment_s=increment if snapshot.clock_s is not None else None,
        time_control=f"{snapshot.clock_s}+{increment}" if snapshot.clock_s else None,
        time_category=time_category(snapshot.clock_s, increment) if snapshot.clock_s is not None else None,
        started_at=snapshot.started_at, ended_at=ended,
        engine_name=((snapshot.engine or {}).get("name") or "Stockfish") if color else None,
        engine_skill=engine.get("engine_skill"), engine_level=engine.get("engine_level"),
        engine_elo=engine.get("engine_elo"), engine_strength=engine.get("engine_strength"),
        robot_configuration=snapshot.robot_configuration, extra=extra,
    )


def save_local(store: ArchiveStore, snapshot: LocalSnapshot) -> dict:
    """Salva l'istantanea. Se l'identificativo appartiene a una partita con mosse diverse (stesso file riaperto e
    giocato diversamente) la nuova partita riceve un nuovo identificativo, senza sovrascrivere la precedente."""
    uid = snapshot.uid
    existing = store.find(uid=uid)
    if existing is not None:
        previous = store.game(existing)
        stored = previous["moves"]
        if stored != snapshot.moves[:len(stored)] or (previous["initial_fen"] or chess.STARTING_FEN) != snapshot.initial_fen:
            uid = uuid.uuid4().hex
        elif previous["completion"] == "completed" and (snapshot.completion != "completed" or stored == snapshot.moves):
            return {"uid": uid, "status": "unchanged", "game_id": existing}
    record = record_from_local(snapshot if uid == snapshot.uid else LocalSnapshot(**{**snapshot.__dict__, "uid": uid}))
    outcome = store.save(record)
    return {"uid": uid, "status": outcome.status, "game_id": outcome.game_id}


class LocalRecorder:
    """Decide quando salvare la partita locale. Non accede al database: invia le istantanee al servizio."""

    def __init__(self, submit, clock=monotonic):
        self.submit = submit
        self.clock = clock
        self.last_key = None
        self.last_time = -INTERVAL_S
        self.pending = None

    def observe(self, game, snapshot_factory, *, force: bool = False) -> bool:
        moves = len(game.board.move_stack)
        if not moves:
            return False
        key = (id(game), moves, game.finished, game.result if game.finished else "*")
        if key == self.last_key and not force:
            return False
        now = self.clock()
        if not game.finished and not force and now - self.last_time < INTERVAL_S:
            self.pending = (game, snapshot_factory)
            return False
        self.pending = None
        self.last_key = key
        self.last_time = now
        self.submit(snapshot_factory())
        return True

    def flush(self) -> bool:
        if self.pending is None:
            return False
        game, factory = self.pending
        return self.observe(game, factory)

    def close_game(self, game, snapshot_factory) -> bool:
        """Partita sostituita o programma chiuso: le partite non concluse restano «interrotte»."""
        if not game.board.move_stack:
            return False
        self.pending = None
        if game.finished:
            saved = self.observe(game, snapshot_factory, force=False)
            self.last_key = None
            return saved
        self.last_key = None
        self.submit(snapshot_factory("interrupted"))
        return True


def record_from_online(game, *, account: str, mode: str, profile_id: int | None) -> GameRecord | None:
    """Partita Lichess giocata in RoboChess, solo se il server ha confermato la conclusione."""
    if not game.finished or game.status not in FINISH_LABELS:
        return None
    color = "white" if game.color == chess.WHITE else "black"
    white, black = game.players[chess.WHITE], game.players[chess.BLACK]
    if game.status in ("aborted", "noStart"):
        result, completion = "*", "aborted"
    elif game.winner == "white":
        result, completion = "1-0", "completed"
    elif game.winner == "black":
        result, completion = "0-1", "completed"
    else:
        result, completion = "1/2-1/2", "completed"
    initial = None if game.initial_fen == chess.STARTING_FEN else game.initial_fen
    clock = getattr(game, "clock", None) or {}
    initial_s = clock.get("initial") // 1000 if type(clock.get("initial")) is int else None
    increment_s = clock.get("increment") // 1000 if type(clock.get("increment")) is int else None
    started = iso_utc(getattr(game, "created_at", None))
    url = f"https://lichess.org/{game.id}"
    headers = {"Event": "Partita Lichess", "Site": url, "Date": pgn_date(started), "White": white.name,
               "Black": black.name, "Result": result}
    rated = getattr(game, "rated", None)
    speed = game.speed if game.speed in ("ultraBullet", "bullet", "blitz", "rapid", "classical",
                                         "correspondence") else None
    return GameRecord(
        platform="lichess", source="autosave", mode=mode, white_name=white.name, black_name=black.name,
        result=result, completion=completion, initial_fen=initial, moves_uci=tuple(game.moves),
        pgn=pgn_from_moves(initial, game.moves, headers), platform_game_id=game.id, profile_id=profile_id,
        user_color=color, opponent_kind="engine" if (white if color == "black" else black).name.startswith("Livello")
        else "human", white_rating=white.rating, black_rating=black.rating,
        termination=FINISH_LABELS[game.status], rated=rated if type(rated) is bool else None,
        time_initial_s=initial_s, time_increment_s=increment_s,
        time_control=f"{initial_s}+{increment_s}" if initial_s is not None and increment_s is not None else None,
        time_category=(speed.lower() if speed != "ultraBullet" else "ultrabullet") if speed else
        time_category(initial_s, increment_s),
        started_at=started, ended_at=utc_now(), site_url=url,
        white_account=account if color == "white" else None, black_account=account if color == "black" else None,
        extra={"recorded_by": "RoboChess", "lichess_status": game.status},
    )
