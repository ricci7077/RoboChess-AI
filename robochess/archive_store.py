"""Accesso all'archivio SQLite: profili, partite, duplicati, ricerca, importazioni, analisi e backup.

`ArchiveStore` usa una sola connessione e va utilizzato dal thread che l'ha aperta. Tutte le query sono
parametrizzate; i nomi delle colonne nelle clausole provengono soltanto da elenchi fissi di questo modulo.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3

from chess import STARTING_FEN

from .archive_db import (
    ArchiveError, SCHEMA_VERSION, backup_to, connect, inspect_backup, integrity_check, migrate, restore_from,
    transaction, utc_now,
)
from .archive_model import (
    CATEGORIES, COMPLETIONS, MODES, PLATFORMS, GameRecord, RecordError, name_key, normalize_name, replay,
)
from .archive_openings import book, family_of, variation_of


PAGE_SIZE = 100
BACKUP_PREFIX = "archivio"
SETTING_ACTIVE_PROFILE = "active_profile"
SETTING_AUTO_BACKUP = "auto_backup"
DEFAULT_AUTO_BACKUP = {"enabled": True, "interval_hours": 24, "keep": 7}
GAME_COLUMNS = (
    "uid", "platform", "platform_game_id", "source", "source_ref", "mode", "profile_id", "user_color",
    "white_name", "black_name", "opponent_name", "opponent_key", "opponent_kind", "white_rating", "black_rating",
    "white_rating_diff", "black_rating_diff", "white_provisional", "black_provisional", "result", "user_outcome",
    "termination", "completion", "rated", "time_initial_s", "time_increment_s", "time_control", "time_category",
    "started_at", "ended_at", "sort_date", "imported_at", "updated_at", "ply_count", "initial_fen", "moves_uci",
    "final_fen", "pgn", "opening_id", "opening_source", "opening_ply", "site_url", "engine_name", "engine_skill",
    "notes", "fingerprint", "import_id", "extra", "engine_level", "engine_elo", "engine_strength",
    "robot_configuration",
)
# Campi che un aggiornamento non cancella se la nuova fonte non li fornisce.
KEEP_WHEN_MISSING = {
    "white_rating", "black_rating", "white_rating_diff", "black_rating_diff", "white_provisional",
    "black_provisional", "termination", "rated", "time_initial_s", "time_increment_s", "time_control",
    "time_category", "started_at", "ended_at", "opening_id", "opening_source", "opening_ply", "site_url",
    "engine_name", "engine_skill", "platform_game_id", "engine_level", "engine_elo", "engine_strength",
    "robot_configuration",
}
SORTS = {
    "date": "g.sort_date {dir}, g.id {dir}",
    "opponent": "g.opponent_key {dir}, g.sort_date DESC",
    "platform": "g.platform {dir}, g.sort_date DESC",
    "opening": "o.name {dir}, g.sort_date DESC",
    "rating": "user_rating {dir}, g.sort_date DESC",
    "result": "g.user_outcome {dir}, g.sort_date DESC",
    "plies": "g.ply_count {dir}, g.sort_date DESC",
    "mode": "g.mode {dir}, g.sort_date DESC",
    "color": "g.user_color {dir}, g.sort_date DESC",
    "analysis": "analyses {dir}, g.sort_date DESC",
}
USER_RATING = "CASE g.user_color WHEN 'white' THEN g.white_rating WHEN 'black' THEN g.black_rating END"
OPPONENT_RATING = "CASE g.user_color WHEN 'white' THEN g.black_rating WHEN 'black' THEN g.white_rating END"


@dataclass(frozen=True)
class ArchiveFilter:
    """Filtri combinabili. `None` o tupla vuota significano «tutti»."""
    profile_id: int | None = None
    platforms: tuple[str, ...] = ()
    modes: tuple[str, ...] = ()
    opponent: str = ""
    date_from: str | None = None
    date_to: str | None = None
    color: str | None = None
    outcomes: tuple[str, ...] = ()
    opening: str = ""
    eco: str = ""
    categories: tuple[str, ...] = ()
    time_control: str = ""
    rating_min: int | None = None
    rating_max: int | None = None
    rated: bool | None = None
    analysed: bool | str | None = None
    completions: tuple[str, ...] = ()
    text: str = ""
    opening_id: int | None = None

    def is_default(self) -> bool:
        return self == ArchiveFilter(profile_id=self.profile_id)


def _like(value: str) -> str:
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def filter_sql(selection: ArchiveFilter) -> tuple[str, list]:
    """Clausola WHERE parametrizzata per la tabella `games g` unita a `openings o`."""
    clauses, params = [], []

    def among(column, values, allowed):
        values = tuple(value for value in values if value in allowed)
        if values:
            clauses.append(f"{column} IN ({','.join('?' * len(values))})")
            params.extend(values)

    if selection.profile_id is not None:
        clauses.append("g.profile_id = ?")
        params.append(selection.profile_id)
    among("g.platform", selection.platforms, PLATFORMS)
    among("g.mode", selection.modes, MODES)
    among("g.time_category", selection.categories, CATEGORIES)
    among("g.completion", selection.completions, COMPLETIONS)
    outcomes = tuple(value for value in selection.outcomes if value in ("win", "draw", "loss", "none"))
    if outcomes:
        known = [value for value in outcomes if value != "none"]
        parts = []
        if known:
            parts.append(f"g.user_outcome IN ({','.join('?' * len(known))})")
            params.extend(known)
        if "none" in outcomes:
            parts.append("g.user_outcome IS NULL")
        clauses.append("(" + " OR ".join(parts) + ")")
    if selection.color in ("white", "black"):
        clauses.append("g.user_color = ?")
        params.append(selection.color)
    if selection.opponent.strip():
        clauses.append("g.opponent_key LIKE ? ESCAPE '\\'")
        params.append(_like(name_key(selection.opponent)))
    if selection.date_from:
        clauses.append("substr(g.sort_date, 1, 10) >= ?")
        params.append(selection.date_from[:10])
    if selection.date_to:
        clauses.append("substr(g.sort_date, 1, 10) <= ?")
        params.append(selection.date_to[:10])
    if selection.opening_id is not None:
        clauses.append("g.opening_id = ?")
        params.append(selection.opening_id)
    if selection.opening.strip():
        clauses.append("o.name LIKE ? ESCAPE '\\'")
        params.append(_like(selection.opening.strip()))
    if selection.eco.strip():
        clauses.append("o.eco LIKE ? ESCAPE '\\'")
        params.append(selection.eco.strip().upper().replace("\\", "") + "%")
    if selection.time_control.strip():
        clauses.append("g.time_control = ?")
        params.append(selection.time_control.strip())
    if selection.rating_min is not None:
        clauses.append(f"({USER_RATING}) >= ?")
        params.append(int(selection.rating_min))
    if selection.rating_max is not None:
        clauses.append(f"({USER_RATING}) <= ?")
        params.append(int(selection.rating_max))
    if selection.rated is not None:
        clauses.append("g.rated = ?")
        params.append(1 if selection.rated else 0)
    if selection.analysed in ("complete", "partial"):
        statuses = "('completed')" if selection.analysed == "complete" else \
            "('queued', 'running', 'paused', 'partial', 'cancelled')"
        clauses.append(f"EXISTS (SELECT 1 FROM analysis_runs r WHERE r.game_id = g.id AND r.status IN {statuses})")
    elif selection.analysed is not None:
        clauses.append(("" if selection.analysed else "NOT ") +
                       "(EXISTS (SELECT 1 FROM analyses a WHERE a.game_id = g.id) OR "
                       "EXISTS (SELECT 1 FROM analysis_runs r WHERE r.game_id = g.id))")
    if selection.text.strip():
        pattern = _like(selection.text.strip().casefold())
        clauses.append("(lower(g.white_name) LIKE ? ESCAPE '\\' OR lower(g.black_name) LIKE ? ESCAPE '\\' "
                       "OR lower(coalesce(o.name, '')) LIKE ? ESCAPE '\\' OR lower(g.notes) LIKE ? ESCAPE '\\' "
                       "OR coalesce(g.platform_game_id, '') LIKE ? ESCAPE '\\')")
        params.extend([pattern] * 5)
    return ("WHERE " + " AND ".join(clauses)) if clauses else "", params


@dataclass
class SaveOutcome:
    status: str  # inserted, updated, duplicate
    game_id: int


@dataclass
class ImportCounts:
    imported: int = 0
    updated: int = 0
    duplicates: int = 0
    invalid: int = 0
    skipped: int = 0
    problems: list[str] = field(default_factory=list)

    def add(self, outcome: SaveOutcome) -> None:
        if outcome.status == "inserted":
            self.imported += 1
        elif outcome.status == "updated":
            self.updated += 1
        else:
            self.duplicates += 1

    def merge(self, other: ImportCounts) -> None:
        for name in ("imported", "updated", "duplicates", "invalid", "skipped"):
            setattr(self, name, getattr(self, name) + getattr(other, name))
        self.problems.extend(other.problems)

    @property
    def total(self) -> int:
        return self.imported + self.updated + self.duplicates + self.invalid + self.skipped

    def summary(self) -> str:
        return (f"{self.imported} importate, {self.updated} aggiornate, {self.duplicates} già presenti, "
                f"{self.invalid} non valide, {self.skipped} ignorate")


class ArchiveStore:
    def __init__(self, connection: sqlite3.Connection, path: Path | None = None):
        self.connection = connection
        self.path = path
        self._openings: dict[tuple[str | None, str], int] = {}
        self._accounts = None

    @classmethod
    def open(cls, path: Path, *, backups: Path | None = None) -> ArchiveStore:
        path = Path(path)
        connection = connect(path)
        store = cls(connection, path)

        def before(version):
            if backups is not None:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                backup_to(connection, Path(backups) / f"{BACKUP_PREFIX}-pre-migrazione-v{version}-{stamp}.sqlite3")

        try:
            migrate(connection, before=before)
        except BaseException:
            connection.close()
            raise
        return store

    def close(self) -> None:
        self.connection.close()

    # Impostazioni -------------------------------------------------------------------------------------------
    def setting(self, key: str, default=None):
        row = self.connection.execute("SELECT value FROM archive_settings WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except ValueError:
            return default

    def set_setting(self, key: str, value) -> None:
        self.connection.execute("INSERT INTO archive_settings(key, value) VALUES (?, ?) "
                                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                                (key, json.dumps(value, ensure_ascii=False)))

    # Profili e account --------------------------------------------------------------------------------------
    @staticmethod
    def _profile_name(name: str) -> str:
        name = " ".join(str(name).split())
        if not 1 <= len(name) <= 60:
            raise ArchiveError("Il nome del profilo deve avere da 1 a 60 caratteri.")
        return name

    def create_profile(self, name: str) -> int:
        name = self._profile_name(name)
        now = utc_now()
        try:
            cursor = self.connection.execute(
                "INSERT INTO profiles(name, name_key, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (name, name.casefold(), now, now))
        except sqlite3.IntegrityError as exc:
            raise ArchiveError("Esiste già un profilo con questo nome.") from exc
        if self.active_profile_id() is None:
            self.set_active_profile(cursor.lastrowid)
        return cursor.lastrowid

    def rename_profile(self, profile_id: int, name: str) -> None:
        name = self._profile_name(name)
        try:
            changed = self.connection.execute(
                "UPDATE profiles SET name = ?, name_key = ?, updated_at = ? WHERE id = ?",
                (name, name.casefold(), utc_now(), profile_id)).rowcount
        except sqlite3.IntegrityError as exc:
            raise ArchiveError("Esiste già un profilo con questo nome.") from exc
        if not changed:
            raise ArchiveError("Profilo non trovato.")

    def delete_profile(self, profile_id: int) -> None:
        """Elimina il profilo e i suoi account collegati. Le partite restano, senza profilo."""
        with transaction(self.connection):
            self.connection.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            if self.active_profile_id() == profile_id:
                self.set_setting(SETTING_ACTIVE_PROFILE, None)
        self._accounts = None

    def profiles(self) -> list[dict]:
        rows = self.connection.execute(
            "SELECT p.id, p.name, p.created_at, (SELECT count(*) FROM games g WHERE g.profile_id = p.id) AS games "
            "FROM profiles p ORDER BY p.name_key").fetchall()
        return [dict(row) for row in rows]

    def active_profile_id(self) -> int | None:
        value = self.setting(SETTING_ACTIVE_PROFILE)
        if type(value) is not int:
            return None
        exists = self.connection.execute("SELECT 1 FROM profiles WHERE id = ?", (value,)).fetchone()
        return value if exists else None

    def set_active_profile(self, profile_id: int | None) -> None:
        if profile_id is not None and not self.connection.execute(
                "SELECT 1 FROM profiles WHERE id = ?", (profile_id,)).fetchone():
            raise ArchiveError("Profilo non trovato.")
        self.set_setting(SETTING_ACTIVE_PROFILE, profile_id)

    def link_account(self, profile_id: int, platform: str, username: str) -> int:
        if platform not in ("lichess", "chesscom"):
            raise ArchiveError("Piattaforma non supportata.")
        username = username.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", username):
            raise ArchiveError("Inserisci uno username valido (lettere, cifre, - e _).")
        try:
            cursor = self.connection.execute(
                "INSERT INTO platform_accounts(profile_id, platform, username, username_key, created_at) "
                "VALUES (?, ?, ?, ?, ?)", (profile_id, platform, username, username.casefold(), utc_now()))
        except sqlite3.IntegrityError as exc:
            raise ArchiveError("Questo account è già associato a un profilo.") from exc
        self._accounts = None
        return cursor.lastrowid

    def assign_existing(self, platform: str, username: str) -> int:
        """Dopo il collegamento di un nome utente associa le partite già archiviate senza profilo, solo se il nome
        compare da un solo lato e l'altro giocatore non è a sua volta un account collegato (nessuna ambiguità)."""
        accounts = self._account_map()
        key = username.strip().casefold()
        profile = accounts.get((platform, key))
        if profile is None:
            return 0
        others = sorted(name for (where, name), _ in accounts.items() if where == platform and name != key)
        marks = ", ".join("?" * len(others)) or "NULL"
        outcome = ("CASE WHEN completion != 'completed' THEN NULL WHEN result = '1/2-1/2' THEN 'draw' "
                   "WHEN result = '1-0' THEN "
                   "(CASE WHEN {color} = 'white' THEN 'win' ELSE 'loss' END) WHEN result = '0-1' THEN "
                   "(CASE WHEN {color} = 'black' THEN 'win' ELSE 'loss' END) END")
        changed = 0
        with transaction(self.connection):
            for color, mine, other in (("white", "white_name", "black_name"), ("black", "black_name", "white_name")):
                cursor = self.connection.execute(
                    f"UPDATE games SET profile_id = ?, user_color = ?, user_outcome = "
                    f"{outcome.format(color=repr(color))}, opponent_name = {other}, "
                    f"opponent_key = lower({other}), updated_at = ? "
                    f"WHERE platform = ? AND profile_id IS NULL AND lower({mine}) = ? AND lower({other}) != ? "
                    f"AND lower({other}) NOT IN ({marks}) AND (user_color IS NULL OR user_color = ?)",
                    (profile, color, utc_now(), platform, key, key, *others, color))
                changed += cursor.rowcount
        return changed

    def unlink_account(self, account_id: int) -> None:
        self.connection.execute("DELETE FROM platform_accounts WHERE id = ?", (account_id,))
        self._accounts = None

    def accounts(self, profile_id: int | None = None) -> list[dict]:
        sql = "SELECT id, profile_id, platform, username FROM platform_accounts"
        rows = (self.connection.execute(sql + " WHERE profile_id = ? ORDER BY platform, username", (profile_id,))
                if profile_id is not None else self.connection.execute(sql + " ORDER BY platform, username"))
        return [dict(row) for row in rows]

    def _account_map(self) -> dict[tuple[str, str], int]:
        if self._accounts is None:
            self._accounts = {(row["platform"], row["username"].casefold()): row["profile_id"]
                              for row in self.accounts()}
        return self._accounts

    def assign_profile(self, record: GameRecord) -> GameRecord:
        """Associa la partita a un profilo solo se un solo colore corrisponde a un account collegato."""
        if record.profile_id is not None or record.platform not in ("lichess", "chesscom"):
            return record
        accounts = self._account_map()
        matches = [(color, accounts[(record.platform, name.casefold())])
                   for color, name in (("white", record.white_account), ("black", record.black_account))
                   if name and (record.platform, name.casefold()) in accounts]
        if len(matches) != 1:
            return record
        color, profile = matches[0]
        if record.user_color not in (None, color):
            return record
        return record.with_changes(profile_id=profile, user_color=color)

    # Aperture ------------------------------------------------------------------------------------------------
    def opening_id(self, eco: str | None, name: str) -> int:
        eco = eco if eco and re.fullmatch(r"[A-E]\d\d", eco) else None
        key = (eco, name)
        if key in self._openings:
            return self._openings[key]
        row = self.connection.execute("SELECT id FROM openings WHERE eco IS ? AND name = ?", key).fetchone()
        if row is None:
            row = (self.connection.execute(
                "INSERT INTO openings(eco, name, family, variation) VALUES (?, ?, ?, ?)",
                (eco, name, family_of(name), variation_of(name))).lastrowid,)
        self._openings[key] = row[0]
        return row[0]

    def classify(self, record: GameRecord) -> tuple[int | None, str | None, int | None]:
        if record.opening_name and record.opening_source == "platform":
            return self.opening_id(record.opening_eco, record.opening_name), "platform", record.opening_ply
        found = book().classify(record.initial_fen, record.moves_uci)
        if found is None:
            return None, None, None
        opening, ply = found
        return self.opening_id(opening.eco, opening.name), "eco_dataset", ply

    # Partite -------------------------------------------------------------------------------------------------
    def _values(self, record: GameRecord, import_id: int | None) -> dict:
        if record.platform not in PLATFORMS or record.mode not in MODES or record.completion not in COMPLETIONS:
            raise RecordError("Provenienza, modalità o stato della partita non validi.")
        if record.time_category is not None and record.time_category not in CATEGORIES:
            raise RecordError("Categoria temporale non valida.")
        record = self.assign_profile(record)
        board = replay(record.initial_fen, record.moves_uci)
        opponent = None
        if record.opponent_kind is None and record.user_color and record.platform in ("lichess", "chesscom"):
            engine_side = record.extra.get("engine_side")
            record = record.with_changes(opponent_kind="engine" if engine_side and engine_side != record.user_color
                                         else "human")
        if record.user_color == "white":
            opponent = record.black_name
        elif record.user_color == "black":
            opponent = record.white_name
        opening_id, opening_source, opening_ply = self.classify(record)
        now = utc_now()
        return {
            "uid": record.uid, "platform": record.platform, "platform_game_id": record.platform_game_id,
            "source": record.source, "source_ref": record.source_ref, "mode": record.mode,
            "profile_id": record.profile_id, "user_color": record.user_color,
            "white_name": normalize_name(record.white_name), "black_name": normalize_name(record.black_name),
            "opponent_name": normalize_name(opponent) if opponent else None,
            "opponent_key": name_key(normalize_name(opponent)) if opponent else None,
            "opponent_kind": record.opponent_kind, "white_rating": record.white_rating,
            "black_rating": record.black_rating, "white_rating_diff": record.white_rating_diff,
            "black_rating_diff": record.black_rating_diff,
            "white_provisional": None if record.white_provisional is None else int(record.white_provisional),
            "black_provisional": None if record.black_provisional is None else int(record.black_provisional),
            "result": record.result, "user_outcome": record.user_outcome, "termination": record.termination,
            "completion": record.completion, "rated": None if record.rated is None else int(record.rated),
            "time_initial_s": record.time_initial_s, "time_increment_s": record.time_increment_s,
            "time_control": record.time_control, "time_category": record.time_category,
            "started_at": record.started_at, "ended_at": record.ended_at,
            "sort_date": record.ended_at or record.started_at or now, "imported_at": now, "updated_at": now,
            "ply_count": record.ply_count,
            "initial_fen": None if board.root().fen() == STARTING_FEN else board.root().fen(),
            "moves_uci": " ".join(record.moves_uci), "final_fen": board.fen(), "pgn": record.pgn,
            "opening_id": opening_id, "opening_source": opening_source, "opening_ply": opening_ply,
            "site_url": record.site_url, "engine_name": record.engine_name, "engine_skill": record.engine_skill,
            "notes": record.notes, "fingerprint": record.fingerprint, "import_id": import_id,
            "extra": json.dumps(record.extra, ensure_ascii=False, sort_keys=True),
            "engine_level": record.engine_level, "engine_elo": record.engine_elo,
            "engine_strength": record.engine_strength, "robot_configuration": record.robot_configuration,
        }

    def _existing(self, record: GameRecord, values: dict) -> sqlite3.Row | None:
        query = self.connection.execute
        if record.platform_game_id:
            row = query("SELECT * FROM games WHERE platform = ? AND platform_game_id = ?",
                        (record.platform, record.platform_game_id)).fetchone()
            if row is not None:
                return row
        row = query("SELECT * FROM games WHERE uid = ?", (record.uid,)).fetchone()
        if row is not None or record.platform == "local":
            return row
        if record.source_ref:
            row = query("SELECT * FROM games WHERE source = ? AND source_ref = ?",
                        (record.source, record.source_ref)).fetchone()
            if row is not None:
                return row
        # Stessa impronta da un'altra fonte: stesse mosse, giocatori, data, evento e risultato.
        file_key = (record.source_ref or "").split("#", 1)[0]
        for row in query("SELECT * FROM games WHERE fingerprint = ? AND platform != 'local'",
                         (values["fingerprint"],)):
            if record.platform_game_id and row["platform_game_id"] and (
                    row["platform"], row["platform_game_id"]) != (record.platform, record.platform_game_id):
                continue  # identificativi ufficiali diversi: partite distinte anche con dati identici
            if not file_key or (row["source_ref"] or "").split("#", 1)[0] != file_key:
                return row
        return None

    def save(self, record: GameRecord, *, import_id: int | None = None) -> SaveOutcome:
        """Inserisce o aggiorna una partita in una transazione. Note locali e analisi non vengono perse."""
        with transaction(self.connection):
            return self._save(record, import_id)

    def save_many(self, records, *, import_id: int | None = None) -> ImportCounts:
        """Salva un blocco di partite in una sola transazione; una partita non valida non blocca le altre."""
        counts = ImportCounts()
        with transaction(self.connection):
            for record in records:
                self.connection.execute("SAVEPOINT game")
                try:
                    counts.add(self._save(record, import_id))
                    self.connection.execute("RELEASE game")
                except (RecordError, sqlite3.IntegrityError) as exc:
                    self.connection.execute("ROLLBACK TO game")
                    self.connection.execute("RELEASE game")
                    counts.invalid += 1
                    counts.problems.append(str(exc))
        return counts

    def _save(self, record: GameRecord, import_id: int | None) -> SaveOutcome:
        values = self._values(record, import_id)
        existing = self._existing(record, values)
        if existing is None:
            columns = ", ".join(GAME_COLUMNS)
            cursor = self.connection.execute(
                f"INSERT INTO games({columns}) VALUES ({', '.join('?' * len(GAME_COLUMNS))})",
                [values[name] for name in GAME_COLUMNS])
            game_id = cursor.lastrowid
            self._rating_point(game_id, record, values)
            return SaveOutcome("inserted", game_id)
        merged = self._merge(existing, values, record)
        changes = {name: value for name, value in merged.items() if existing[name] != value}
        if not changes:
            return SaveOutcome("duplicate", existing["id"])
        changes["updated_at"] = utc_now()
        assignments = ", ".join(f"{name} = ?" for name in changes)
        self.connection.execute(f"UPDATE games SET {assignments} WHERE id = ?", [*changes.values(), existing["id"]])
        self._rating_point(existing["id"], record, {**dict(existing), **changes})
        return SaveOutcome("updated", existing["id"])

    @staticmethod
    def _merge(existing: sqlite3.Row, values: dict, record: GameRecord) -> dict:
        merged = {}
        same_moves = existing["moves_uci"] == values["moves_uci"] and existing["initial_fen"] == values["initial_fen"]
        for name in GAME_COLUMNS:
            if name in ("uid", "imported_at", "updated_at", "import_id", "source", "source_ref"):
                continue
            value = values[name]
            if name in KEEP_WHEN_MISSING and value is None:
                value = existing[name]
            merged[name] = value
        if values.get("engine_strength") == "variable":
            # Una partita diventata a difficoltà variabile non conserva l'Elo del livello iniziale.
            merged["engine_elo"] = None
        # Le annotazioni locali, il profilo scelto e un PGN commentato non si perdono.
        merged["notes"] = existing["notes"] or values["notes"]
        if existing["profile_id"] is not None:
            for name in ("profile_id", "user_color", "opponent_name", "opponent_key"):
                merged[name] = existing[name]
            merged["user_outcome"] = (record.with_changes(user_color=existing["user_color"]).user_outcome)
        if same_moves and existing["pgn"] != values["pgn"] and ("{" in existing["pgn"] or "(" in existing["pgn"]):
            merged["pgn"] = existing["pgn"]
        if existing["source"] == "autosave" and existing["mode"] in ("online_physical", "physical", "simulation"):
            merged["mode"] = existing["mode"]
        if existing["opening_source"] == "platform" and values["opening_source"] == "eco_dataset":
            for name in ("opening_id", "opening_source", "opening_ply"):
                merged[name] = existing[name]
        extra = json.loads(existing["extra"] or "{}")
        extra.update(json.loads(values["extra"]))
        merged["extra"] = json.dumps(extra, ensure_ascii=False, sort_keys=True)
        if not same_moves:
            merged["fingerprint"] = values["fingerprint"]
        return merged

    def _rating_point(self, game_id: int, record: GameRecord, values: dict) -> None:
        color = values["user_color"]
        if record.platform not in ("lichess", "chesscom") or color not in ("white", "black"):
            return
        rating = values[f"{color}_rating"]
        account = record.white_account if color == "white" else record.black_account
        category = values["time_category"]
        if rating is None or not account or not category or values["completion"] != "completed":
            return
        self.connection.execute(
            "INSERT INTO rating_history(profile_id, platform, username_key, category, game_id, rating, rating_diff, "
            "recorded_at, origin) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'game') ON CONFLICT(game_id) DO UPDATE SET "
            "profile_id = excluded.profile_id, rating = excluded.rating, rating_diff = excluded.rating_diff, "
            "category = excluded.category, recorded_at = excluded.recorded_at",
            (values["profile_id"], record.platform, account.casefold(), category, game_id, rating,
             values[f"{color}_rating_diff"], values["ended_at"] or values["started_at"] or values["sort_date"]))

    def game(self, game_id: int) -> dict:
        row = self.connection.execute(
            "SELECT g.*, o.eco AS opening_eco, o.name AS opening_name, o.family AS opening_family, "
            "o.variation AS opening_variation, p.name AS profile_name, "
            "(SELECT count(*) FROM analyses a WHERE a.game_id = g.id) AS analyses "
            "FROM games g LEFT JOIN openings o ON o.id = g.opening_id LEFT JOIN profiles p ON p.id = g.profile_id "
            "WHERE g.id = ?", (game_id,)).fetchone()
        if row is None:
            raise ArchiveError("Partita non trovata nell’archivio.")
        data = dict(row)
        data["moves"] = tuple(data["moves_uci"].split()) if data["moves_uci"] else ()
        data["extra"] = json.loads(data["extra"] or "{}")
        return data

    def find(self, *, uid: str | None = None, platform: str | None = None,
             platform_game_id: str | None = None) -> int | None:
        if uid:
            row = self.connection.execute("SELECT id FROM games WHERE uid = ?", (uid,)).fetchone()
        else:
            row = self.connection.execute("SELECT id FROM games WHERE platform = ? AND platform_game_id = ?",
                                          (platform, platform_game_id)).fetchone()
        return row[0] if row else None

    def query(self, selection: ArchiveFilter = ArchiveFilter(), *, sort: str = "date", descending: bool = True,
              limit: int = PAGE_SIZE, offset: int = 0) -> list[dict]:
        where, params = filter_sql(selection)
        order = SORTS.get(sort, SORTS["date"]).format(dir="DESC" if descending else "ASC")
        rows = self.connection.execute(
            f"SELECT g.id, g.sort_date, g.white_name, g.black_name, g.opponent_name, g.user_color, g.platform, "
            f"g.mode, g.result, g.user_outcome, g.ply_count, g.completion, g.time_category, g.rated, "
            f"g.time_control, g.platform_game_id, o.eco AS eco, o.name AS opening, ({USER_RATING}) AS user_rating, "
            f"({OPPONENT_RATING}) AS opponent_rating, "
            f"(SELECT count(*) FROM analyses a WHERE a.game_id = g.id) AS analyses, "
            f"(SELECT r.status || '|' || r.profile || '|' || r.done_positions || '|' || r.total_positions "
            f"FROM analysis_runs r WHERE r.game_id = g.id ORDER BY r.updated_at DESC, r.id DESC LIMIT 1) "
            f"AS analysis_run "
            f"FROM games g LEFT JOIN openings o ON o.id = g.opening_id {where} ORDER BY {order} LIMIT ? OFFSET ?",
            [*params, max(1, min(int(limit), 1000)), max(0, int(offset))]).fetchall()
        return [dict(row) for row in rows]

    def count(self, selection: ArchiveFilter = ArchiveFilter()) -> int:
        where, params = filter_sql(selection)
        return self.connection.execute(
            f"SELECT count(*) FROM games g LEFT JOIN openings o ON o.id = g.opening_id {where}", params).fetchone()[0]

    def ids(self, selection: ArchiveFilter = ArchiveFilter(), *, limit: int = 100_000) -> list[int]:
        where, params = filter_sql(selection)
        return [row[0] for row in self.connection.execute(
            f"SELECT g.id FROM games g LEFT JOIN openings o ON o.id = g.opening_id {where} "
            f"ORDER BY g.sort_date DESC, g.id DESC LIMIT ?", [*params, limit])]

    def delete(self, game_ids) -> int:
        game_ids = [int(value) for value in game_ids]
        removed = 0
        with transaction(self.connection):
            for start in range(0, len(game_ids), 500):
                chunk = game_ids[start:start + 500]
                removed += self.connection.execute(
                    f"DELETE FROM games WHERE id IN ({','.join('?' * len(chunk))})", chunk).rowcount
        return removed

    def set_notes(self, game_id: int, notes: str) -> None:
        if len(notes) > 20_000:
            raise ArchiveError("Le note superano 20 000 caratteri.")
        if not self.connection.execute("UPDATE games SET notes = ?, updated_at = ? WHERE id = ?",
                                       (notes, utc_now(), game_id)).rowcount:
            raise ArchiveError("Partita non trovata nell’archivio.")

    def set_profile(self, game_id: int, profile_id: int | None, color: str | None) -> None:
        """Associazione manuale, scelta dall'utilizzatore quando l'identità è ambigua."""
        if color not in (None, "white", "black"):
            raise ArchiveError("Colore non valido.")
        game = self.game(game_id)
        opponent = None if color is None else game["black_name" if color == "white" else "white_name"]
        outcome = None
        if color and game["completion"] == "completed" and game["result"] in ("1-0", "0-1", "1/2-1/2"):
            outcome = "draw" if game["result"] == "1/2-1/2" else (
                "win" if (game["result"] == "1-0") == (color == "white") else "loss")
        self.connection.execute(
            "UPDATE games SET profile_id = ?, user_color = ?, opponent_name = ?, opponent_key = ?, user_outcome = ?, "
            "updated_at = ? WHERE id = ?",
            (profile_id, color, opponent, name_key(opponent) if opponent else None, outcome, utc_now(), game_id))

    def pgn_export(self, game_ids) -> str:
        texts = []
        for start in range(0, len(game_ids), 500):
            chunk = [int(value) for value in game_ids[start:start + 500]]
            rows = self.connection.execute(
                f"SELECT id, pgn FROM games WHERE id IN ({','.join('?' * len(chunk))})", chunk).fetchall()
            order = {game_id: index for index, game_id in enumerate(chunk)}
            texts.extend(row["pgn"].strip() for row in sorted(rows, key=lambda row: order[row["id"]]))
        return "\n\n".join(texts) + ("\n" if texts else "")

    def recent(self, profile_id: int | None, limit: int = 5) -> list[dict]:
        return self.query(ArchiveFilter(profile_id=profile_id), limit=limit)

    def mark_stale_in_progress(self, session: str) -> int:
        """Partite locali rimaste «in corso» da un'esecuzione precedente: diventano interrotte e recuperabili."""
        rows = self.connection.execute(
            "SELECT id, extra FROM games WHERE platform = 'local' AND completion = 'in_progress'").fetchall()
        changed = 0
        with transaction(self.connection):
            for row in rows:
                extra = json.loads(row["extra"] or "{}")
                if extra.get("session") == session:
                    continue
                extra["recovered_after_exit"] = True
                self.connection.execute(
                    "UPDATE games SET completion = 'interrupted', termination = ?, extra = ?, updated_at = ? "
                    "WHERE id = ?", ("Chiusura imprevista del programma",
                                     json.dumps(extra, ensure_ascii=False, sort_keys=True), utc_now(), row["id"]))
                changed += 1
        return changed

    def filter_choices(self) -> dict:
        query = self.connection.execute
        return {
            "time_controls": [row[0] for row in query(
                "SELECT DISTINCT time_control FROM games WHERE time_control IS NOT NULL ORDER BY time_control")],
            "families": [row[0] for row in query(
                "SELECT DISTINCT o.family FROM openings o JOIN games g ON g.opening_id = o.id ORDER BY o.family")],
        }

    # Importazioni e sincronizzazione ------------------------------------------------------------------------
    def begin_import(self, kind: str, label: str) -> int:
        return self.connection.execute(
            "INSERT INTO imports(kind, source_label, started_at, status) VALUES (?, ?, ?, 'running')",
            (kind, label[:200], utc_now())).lastrowid

    def finish_import(self, import_id: int, status: str, counts: ImportCounts, message: str = "") -> None:
        self.connection.execute(
            "UPDATE imports SET finished_at = ?, status = ?, imported = ?, updated = ?, duplicates = ?, invalid = ?, "
            "skipped = ?, message = ? WHERE id = ?",
            (utc_now(), status, counts.imported, counts.updated, counts.duplicates, counts.invalid, counts.skipped,
             message[:500], import_id))

    def interrupted_imports(self) -> int:
        """Importazioni rimaste aperte per una chiusura imprevista: le partite già salvate restano valide."""
        return self.connection.execute(
            "UPDATE imports SET status = 'failed', finished_at = ?, message = 'Interrotta dalla chiusura del programma' "
            "WHERE status = 'running'", (utc_now(),)).rowcount

    def imports(self, limit: int = 20) -> list[dict]:
        return [dict(row) for row in self.connection.execute(
            "SELECT * FROM imports ORDER BY id DESC LIMIT ?", (limit,))]

    def known_source_indices(self, source: str, key: str) -> frozenset[int]:
        """Posizioni di un file (identificato dall'impronta `key`) già presenti nell'archivio."""
        rows = self.connection.execute(
            "SELECT source_ref FROM games WHERE source = ? AND source_ref >= ? AND source_ref < ?",
            (source, f"{key}#", f"{key}$"))
        known = set()
        for (reference,) in rows:
            tail = reference.rsplit("#", 1)[-1]
            if tail.isdigit():
                known.add(int(tail))
        return frozenset(known)

    def sync_state(self, platform: str, username: str) -> dict:
        row = self.connection.execute("SELECT * FROM sync_state WHERE platform = ? AND username_key = ?",
                                      (platform, username.casefold())).fetchone()
        return dict(row) if row else {"platform": platform, "username_key": username.casefold(), "cursor": "",
                                      "last_sync_at": None, "status": "idle", "message": ""}

    def set_sync_state(self, platform: str, username: str, *, cursor: str | None = None, status: str = "idle",
                       message: str = "") -> None:
        current = self.sync_state(platform, username)
        self.connection.execute(
            "INSERT INTO sync_state(platform, username_key, cursor, last_sync_at, status, message) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(platform, username_key) DO UPDATE SET cursor = excluded.cursor, "
            "last_sync_at = excluded.last_sync_at, status = excluded.status, message = excluded.message",
            (platform, username.casefold(), current["cursor"] if cursor is None else cursor, utc_now(), status,
             message[:500]))

    # Analisi -------------------------------------------------------------------------------------------------
    def save_analysis(self, game_id: int, ply: int, fen: str, engine: str, parameters: dict, *,
                      depth: int | None = None, score_cp: int | None = None, mate: int | None = None,
                      best_move: str | None = None, pv: str | None = None, explanation: str = "") -> int:
        parameters_text = json.dumps(parameters, sort_keys=True, ensure_ascii=False)
        return self.connection.execute(
            "INSERT INTO analyses(game_id, ply, fen, engine, parameters, depth, score_cp, mate, best_move, pv, "
            "explanation, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(game_id, ply, engine, parameters) DO UPDATE SET depth = excluded.depth, "
            "score_cp = excluded.score_cp, mate = excluded.mate, best_move = excluded.best_move, pv = excluded.pv, "
            "explanation = excluded.explanation, created_at = excluded.created_at",
            (game_id, ply, fen, engine, parameters_text, depth, score_cp, mate, best_move, pv, explanation[:4000],
             utc_now())).lastrowid

    def analyses(self, game_id: int) -> list[dict]:
        rows = self.connection.execute("SELECT * FROM analyses WHERE game_id = ? ORDER BY ply, created_at DESC",
                                       (game_id,))
        return [{**dict(row), "parameters": json.loads(row["parameters"])} for row in rows]

    # Backup e ripristino -------------------------------------------------------------------------------------
    def backup(self, folder: Path, kind: str = "manuale") -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
        return backup_to(self.connection, Path(folder) / f"{BACKUP_PREFIX}-{kind}-{stamp}.sqlite3")

    def export_copy(self, target: Path) -> Path:
        return backup_to(self.connection, Path(target))

    @staticmethod
    def backups(folder: Path) -> list[Path]:
        folder = Path(folder)
        if not folder.is_dir():
            return []
        return sorted(folder.glob(f"{BACKUP_PREFIX}-*.sqlite3"), key=lambda path: path.name, reverse=True)

    def auto_backup_settings(self) -> dict:
        value = self.setting(SETTING_AUTO_BACKUP, {})
        settings = dict(DEFAULT_AUTO_BACKUP)
        if isinstance(value, dict):
            if type(value.get("enabled")) is bool:
                settings["enabled"] = value["enabled"]
            if type(value.get("interval_hours")) is int and 1 <= value["interval_hours"] <= 24 * 30:
                settings["interval_hours"] = value["interval_hours"]
            if type(value.get("keep")) is int and 1 <= value["keep"] <= 100:
                settings["keep"] = value["keep"]
        return settings

    def set_auto_backup_settings(self, *, enabled: bool, interval_hours: int, keep: int) -> None:
        if not (1 <= interval_hours <= 24 * 30 and 1 <= keep <= 100):
            raise ArchiveError("Intervallo (1–720 ore) o numero di copie (1–100) non validi.")
        self.set_setting(SETTING_AUTO_BACKUP, {"enabled": bool(enabled), "interval_hours": int(interval_hours),
                                               "keep": int(keep)})

    def auto_backup(self, folder: Path, *, now: datetime | None = None) -> Path | None:
        """Backup automatico se è trascorso l'intervallo; conserva solo le ultime `keep` copie automatiche."""
        settings = self.auto_backup_settings()
        if not settings["enabled"]:
            return None
        now = now or datetime.now()
        automatic = [path for path in self.backups(folder) if path.name.startswith(f"{BACKUP_PREFIX}-automatico-")]
        if automatic:
            latest = datetime.fromtimestamp(automatic[0].stat().st_mtime)
            if now - latest < timedelta(hours=settings["interval_hours"]):
                return None
        if not self.count():
            return None
        created = self.backup(folder, "automatico")
        automatic = [path for path in self.backups(folder) if path.name.startswith(f"{BACKUP_PREFIX}-automatico-")]
        for old in automatic[settings["keep"]:]:
            old.unlink(missing_ok=True)
        return created

    def restore(self, source: Path, folder: Path) -> dict:
        """Ripristino: verifica il backup, conserva una copia dell'archivio corrente e poi sostituisce i dati."""
        inspect_backup(source)
        safety = self.backup(folder, "prima-del-ripristino")
        details = restore_from(self.connection, Path(source))
        self._openings.clear()
        self._accounts = None
        return {**details, "safety_copy": safety}

    def integrity(self) -> list[str]:
        return integrity_check(self.connection)

    def info(self) -> dict:
        size = self.path.stat().st_size if self.path and self.path.is_file() else 0
        return {"path": str(self.path) if self.path else "", "size": size, "schema": SCHEMA_VERSION,
                "games": self.count(), "profiles": len(self.profiles())}


def record_from_row(data: dict) -> GameRecord:
    """Ricostruisce un `GameRecord` da una riga restituita da `ArchiveStore.game`."""
    names = {item.name for item in fields(GameRecord)}
    values = {key: data[key] for key in names if key in data and key not in ("moves_uci", "extra")}
    values["moves_uci"] = tuple(data["moves"])
    values["extra"] = dict(data["extra"])
    values["opening_eco"] = data.get("opening_eco")
    values["opening_name"] = data.get("opening_name")
    for key in ("white_provisional", "black_provisional", "rated"):
        if values.get(key) is not None:
            values[key] = bool(values[key])
    return GameRecord(**values)


def default_paths(base: Path | None = None) -> tuple[Path, Path]:
    """Percorso del database e della cartella dei backup in `.local/archive/`."""
    root = (Path(base) if base else Path(".local")) / "archive"
    return root / "robochess-archive.sqlite3", root / "backups"


def utc_date(days_ago: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).date().isoformat()
