"""Database SQLite locale dell'archivio: connessioni, schema versionato, migrazioni, backup e ripristino.

Ogni thread apre la propria connessione con `connect`. Nessuna connessione è condivisa tra thread.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3


DEFAULT_PATH = Path(".local") / "archive" / "robochess-archive.sqlite3"
BUSY_TIMEOUT_MS = 10_000


class ArchiveError(RuntimeError):
    """Errore dell'archivio, con un messaggio in italiano per l'utilizzatore."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# Ogni migrazione è applicata in una sola transazione. Le versioni non si riscrivono: si aggiungono.
MIGRATIONS: tuple[tuple[int, str, tuple[str, ...]], ...] = (
    (1, "Schema iniziale dell'archivio 0.4.8", (
        """CREATE TABLE schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )""",
        """CREATE TABLE profiles (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 60),
            name_key TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        """CREATE TABLE platform_accounts (
            id INTEGER PRIMARY KEY,
            profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            platform TEXT NOT NULL CHECK (platform IN ('lichess', 'chesscom')),
            username TEXT NOT NULL,
            username_key TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (platform, username_key)
        )""",
        "CREATE INDEX platform_accounts_profile ON platform_accounts(profile_id)",
        """CREATE TABLE openings (
            id INTEGER PRIMARY KEY,
            eco TEXT CHECK (eco IS NULL OR eco GLOB '[A-E][0-9][0-9]'),
            name TEXT NOT NULL,
            family TEXT NOT NULL,
            variation TEXT,
            UNIQUE (eco, name)
        )""",
        "CREATE INDEX openings_family ON openings(family)",
        """CREATE TABLE imports (
            id INTEGER PRIMARY KEY,
            kind TEXT NOT NULL CHECK (kind IN ('autosave', 'pgn', 'legacy_json', 'lichess', 'chesscom')),
            source_label TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'cancelled', 'failed')),
            imported INTEGER NOT NULL DEFAULT 0,
            updated INTEGER NOT NULL DEFAULT 0,
            duplicates INTEGER NOT NULL DEFAULT 0,
            invalid INTEGER NOT NULL DEFAULT 0,
            skipped INTEGER NOT NULL DEFAULT 0,
            message TEXT NOT NULL DEFAULT ''
        )""",
        """CREATE TABLE games (
            id INTEGER PRIMARY KEY,
            uid TEXT NOT NULL UNIQUE,
            platform TEXT NOT NULL CHECK (platform IN ('local', 'lichess', 'chesscom', 'other')),
            platform_game_id TEXT,
            source TEXT NOT NULL CHECK (source IN ('autosave', 'pgn', 'legacy_json', 'lichess', 'chesscom')),
            source_ref TEXT,
            mode TEXT NOT NULL CHECK (mode IN ('digital', 'simulation', 'physical', 'online',
                                               'online_physical', 'imported')),
            profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
            user_color TEXT CHECK (user_color IN ('white', 'black')),
            white_name TEXT NOT NULL,
            black_name TEXT NOT NULL,
            opponent_name TEXT,
            opponent_key TEXT,
            opponent_kind TEXT CHECK (opponent_kind IN ('engine', 'human')),
            white_rating INTEGER,
            black_rating INTEGER,
            white_rating_diff INTEGER,
            black_rating_diff INTEGER,
            white_provisional INTEGER CHECK (white_provisional IN (0, 1)),
            black_provisional INTEGER CHECK (black_provisional IN (0, 1)),
            result TEXT NOT NULL CHECK (result IN ('1-0', '0-1', '1/2-1/2', '*')),
            user_outcome TEXT CHECK (user_outcome IN ('win', 'draw', 'loss')),
            termination TEXT,
            completion TEXT NOT NULL CHECK (completion IN ('completed', 'interrupted', 'aborted', 'in_progress')),
            rated INTEGER CHECK (rated IN (0, 1)),
            time_initial_s INTEGER CHECK (time_initial_s IS NULL OR time_initial_s >= 0),
            time_increment_s INTEGER CHECK (time_increment_s IS NULL OR time_increment_s >= 0),
            time_control TEXT,
            time_category TEXT CHECK (time_category IN ('ultrabullet', 'bullet', 'blitz', 'rapid', 'classical',
                                                        'correspondence', 'daily', 'untimed')),
            started_at TEXT,
            ended_at TEXT,
            sort_date TEXT NOT NULL,
            imported_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            ply_count INTEGER NOT NULL CHECK (ply_count >= 0),
            initial_fen TEXT,
            moves_uci TEXT NOT NULL,
            final_fen TEXT NOT NULL,
            pgn TEXT NOT NULL,
            opening_id INTEGER REFERENCES openings(id) ON DELETE SET NULL,
            opening_source TEXT CHECK (opening_source IN ('platform', 'eco_dataset')),
            opening_ply INTEGER,
            site_url TEXT,
            engine_name TEXT,
            engine_skill INTEGER CHECK (engine_skill IS NULL OR engine_skill BETWEEN 0 AND 20),
            notes TEXT NOT NULL DEFAULT '',
            fingerprint TEXT NOT NULL,
            import_id INTEGER REFERENCES imports(id) ON DELETE SET NULL,
            extra TEXT NOT NULL DEFAULT '{}'
        )""",
        """CREATE UNIQUE INDEX games_platform_identity ON games(platform, platform_game_id)
           WHERE platform_game_id IS NOT NULL""",
        "CREATE INDEX games_fingerprint ON games(fingerprint)",
        "CREATE INDEX games_profile_date ON games(profile_id, sort_date DESC, id DESC)",
        "CREATE INDEX games_date ON games(sort_date DESC, id DESC)",
        "CREATE INDEX games_platform_date ON games(platform, sort_date DESC)",
        "CREATE INDEX games_opening ON games(opening_id)",
        "CREATE INDEX games_opponent ON games(opponent_key)",
        "CREATE INDEX games_category ON games(time_category)",
        "CREATE INDEX games_completion_outcome ON games(completion, user_outcome)",
        "CREATE INDEX games_source_ref ON games(source, source_ref)",
        """CREATE TABLE rating_history (
            id INTEGER PRIMARY KEY,
            profile_id INTEGER REFERENCES profiles(id) ON DELETE CASCADE,
            platform TEXT NOT NULL CHECK (platform IN ('lichess', 'chesscom')),
            username_key TEXT NOT NULL,
            category TEXT NOT NULL,
            game_id INTEGER UNIQUE REFERENCES games(id) ON DELETE CASCADE,
            rating INTEGER NOT NULL,
            rating_diff INTEGER,
            recorded_at TEXT NOT NULL,
            origin TEXT NOT NULL CHECK (origin IN ('game', 'platform'))
        )""",
        "CREATE INDEX rating_history_series ON rating_history(platform, username_key, category, recorded_at)",
        """CREATE TABLE analyses (
            id INTEGER PRIMARY KEY,
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            ply INTEGER NOT NULL CHECK (ply >= 0),
            fen TEXT NOT NULL,
            engine TEXT NOT NULL,
            parameters TEXT NOT NULL,
            depth INTEGER,
            score_cp INTEGER,
            mate INTEGER,
            best_move TEXT,
            pv TEXT,
            explanation TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE (game_id, ply, engine, parameters)
        )""",
        "CREATE INDEX analyses_game ON analyses(game_id, ply)",
        """CREATE TABLE sync_state (
            id INTEGER PRIMARY KEY,
            platform TEXT NOT NULL CHECK (platform IN ('lichess', 'chesscom')),
            username_key TEXT NOT NULL,
            cursor TEXT NOT NULL DEFAULT '',
            last_sync_at TEXT,
            status TEXT NOT NULL DEFAULT 'idle',
            message TEXT NOT NULL DEFAULT '',
            UNIQUE (platform, username_key)
        )""",
        """CREATE TABLE archive_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )""",
    )),
    (2, "Indice di copertura per le statistiche", (
        # Le statistiche leggono solo queste colonne: la scansione evita le righe con PGN e mosse.
        """CREATE INDEX games_statistics ON games(profile_id, completion, user_outcome, user_color, sort_date,
           platform, mode, time_category, opening_id, engine_skill, opponent_kind, ply_count)""",
    )),
    (3, "Analisi completa delle partite 0.4.9", (
        # Cache delle valutazioni grezze: una riga per posizione (con lo storico rilevante) e parametri compatibili.
        """CREATE TABLE position_evals (
            id INTEGER PRIMARY KEY,
            position_key TEXT NOT NULL,
            params_key TEXT NOT NULL,
            fen TEXT NOT NULL,
            depth INTEGER,
            seldepth INTEGER,
            nodes INTEGER,
            time_ms INTEGER,
            stop_reason TEXT NOT NULL,
            terminal TEXT,
            lines TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            UNIQUE (position_key, params_key)
        )""",
        """CREATE TABLE analysis_runs (
            id INTEGER PRIMARY KEY,
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            game_hash TEXT NOT NULL,
            profile TEXT NOT NULL CHECK (profile IN ('quick', 'standard', 'deep', 'custom')),
            parameters TEXT NOT NULL,
            params_key TEXT NOT NULL,
            engine_name TEXT NOT NULL,
            engine_sha256 TEXT NOT NULL,
            analysis_format INTEGER NOT NULL,
            classification_version TEXT NOT NULL,
            accuracy_version TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'paused', 'partial', 'completed', 'failed',
                                                   'cancelled')),
            total_positions INTEGER NOT NULL CHECK (total_positions >= 1),
            done_positions INTEGER NOT NULL DEFAULT 0,
            reused_positions INTEGER NOT NULL DEFAULT 0,
            summary TEXT NOT NULL DEFAULT '{}',
            message TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT,
            UNIQUE (game_id, params_key)
        )""",
        "CREATE INDEX analysis_runs_game ON analysis_runs(game_id, updated_at DESC)",
        "CREATE INDEX analysis_runs_status ON analysis_runs(status)",
        """CREATE TABLE run_positions (
            run_id INTEGER NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
            ply INTEGER NOT NULL CHECK (ply >= 0),
            eval_id INTEGER NOT NULL REFERENCES position_evals(id),
            reused INTEGER NOT NULL DEFAULT 0 CHECK (reused IN (0, 1)),
            PRIMARY KEY (run_id, ply)
        )""",
        "CREATE INDEX run_positions_eval ON run_positions(eval_id)",
        # Le valutazioni non più collegate a nessuna analisi vengono rimosse con l'analisi o con la partita.
        """CREATE TRIGGER run_positions_release AFTER DELETE ON run_positions
           WHEN NOT EXISTS (SELECT 1 FROM run_positions WHERE eval_id = OLD.eval_id)
           BEGIN DELETE FROM position_evals WHERE id = OLD.eval_id; END""",
        """CREATE TABLE analysis_plies (
            run_id INTEGER NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
            ply INTEGER NOT NULL CHECK (ply >= 1),
            position_key TEXT NOT NULL,
            move TEXT NOT NULL,
            best_move TEXT,
            label TEXT NOT NULL,
            situation TEXT NOT NULL DEFAULT '',
            cp_loss INTEGER,
            expected_loss REAL,
            accuracy REAL,
            phase TEXT,
            moment TEXT,
            themes TEXT NOT NULL DEFAULT '[]',
            PRIMARY KEY (run_id, ply)
        )""",
        "CREATE INDEX analysis_plies_label ON analysis_plies(label)",
        """CREATE TABLE analysis_attempts (
            id INTEGER PRIMARY KEY,
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            ply INTEGER NOT NULL CHECK (ply >= 1),
            position_key TEXT NOT NULL,
            params_key TEXT NOT NULL,
            move TEXT NOT NULL,
            label TEXT NOT NULL,
            accepted INTEGER NOT NULL CHECK (accepted IN (0, 1)),
            created_at TEXT NOT NULL
        )""",
        "CREATE INDEX analysis_attempts_game ON analysis_attempts(game_id, ply)",
    )),
    (4, "Modalità di gioco e difficoltà Elo dell'avversario", (
        # Colonne nuove e facoltative: le partite precedenti restano invariate, con valori NULL.
        "ALTER TABLE games ADD COLUMN engine_level TEXT",
        "ALTER TABLE games ADD COLUMN engine_elo INTEGER CHECK (engine_elo IS NULL OR engine_elo BETWEEN 100 AND 4000)",
        """ALTER TABLE games ADD COLUMN engine_strength TEXT CHECK (engine_strength IS NULL OR engine_strength IN
           ('native', 'experimental', 'unlimited', 'skill', 'variable'))""",
        "ALTER TABLE games ADD COLUMN robot_configuration TEXT",
        """CREATE INDEX games_engine_strength ON games(profile_id, engine_strength, engine_elo, engine_level,
           completion, user_outcome, user_color)""",
    )),
)
SCHEMA_VERSION = MIGRATIONS[-1][0]


def connect(path: Path | str, *, read_only: bool = False) -> sqlite3.Connection:
    """Apre una connessione per il thread corrente, con chiavi esterne e WAL attivi."""
    path = Path(path)
    if read_only:
        if not path.is_file():
            raise ArchiveError("Archivio delle partite non ancora creato.")
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True,
                                     timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    if not read_only:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection):
    """Transazione esplicita: tutto o niente, anche in caso di eccezione."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


def schema_version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def migrate(connection: sqlite3.Connection, *, migrations=MIGRATIONS, before=None) -> list[int]:
    """Applica le migrazioni mancanti. `before(version)` è chiamato prima di modificare un archivio esistente."""
    current = schema_version(connection)
    latest = migrations[-1][0]
    if current > latest:
        raise ArchiveError(f"L’archivio usa lo schema {current}, più recente di questa versione di RoboChess "
                           f"(schema {latest}). Aggiorna il programma prima di aprirlo.")
    applied = []
    pending = [entry for entry in migrations if entry[0] > current]
    if pending and current > 0 and before is not None:
        before(current)
    for version, description, statements in pending:
        with transaction(connection):
            for statement in statements:
                connection.execute(statement)
            connection.execute("INSERT INTO schema_migrations(version, description, applied_at) VALUES (?, ?, ?)",
                               (version, description, utc_now()))
            connection.execute(f"PRAGMA user_version = {int(version)}")
        applied.append(version)
    return applied


def integrity_check(connection: sqlite3.Connection) -> list[str]:
    """Restituisce i problemi trovati; lista vuota se l'archivio è integro."""
    problems = [row[0] for row in connection.execute("PRAGMA integrity_check").fetchall() if row[0] != "ok"]
    problems += [f"Chiave esterna non valida in {row[0]} (riga {row[1]})"
                 for row in connection.execute("PRAGMA foreign_key_check").fetchall()]
    return problems


def backup_to(connection: sqlite3.Connection, target: Path) -> Path:
    """Copia coerente con l'API di backup di SQLite, valida anche con il database aperto e il WAL attivo."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise ArchiveError(f"Il file di backup {target.name} esiste già.")
    partial = target.with_name(target.name + ".parziale")
    partial.unlink(missing_ok=True)
    destination = sqlite3.connect(partial)
    try:
        connection.backup(destination)
        destination.execute("PRAGMA journal_mode = DELETE")
        problems = integrity_check(destination)
    finally:
        destination.close()
    if problems:
        partial.unlink(missing_ok=True)
        raise ArchiveError("Backup non valido: " + "; ".join(problems[:3]))
    partial.replace(target)
    return target


def inspect_backup(path: Path) -> dict:
    """Verifica un file di backup senza modificarlo: integrità, schema e numero di partite."""
    path = Path(path)
    if not path.is_file():
        raise ArchiveError("File di backup non trovato.")
    with path.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise ArchiveError("Il file scelto non è un database SQLite.")
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        problems = integrity_check(connection)
        version = schema_version(connection)
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        games = connection.execute("SELECT count(*) FROM games").fetchone()[0] if "games" in tables else None
    except sqlite3.DatabaseError as exc:
        raise ArchiveError(f"Backup illeggibile: {exc}") from exc
    finally:
        connection.close()
    if problems:
        raise ArchiveError("Backup danneggiato: " + "; ".join(problems[:3]))
    if games is None or version < 1:
        raise ArchiveError("Il file non contiene un archivio di RoboChess.")
    if version > SCHEMA_VERSION:
        raise ArchiveError(f"Backup creato con uno schema più recente ({version}).")
    return {"schema": version, "games": games}


def restore_from(connection: sqlite3.Connection, source: Path) -> dict:
    """Sostituisce il contenuto dell'archivio aperto con quello del backup, poi applica le migrazioni."""
    details = inspect_backup(source)
    origin = sqlite3.connect(f"{Path(source).resolve().as_uri()}?mode=ro", uri=True)
    try:
        origin.backup(connection)
    finally:
        origin.close()
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA foreign_keys = ON")
    migrate(connection)
    problems = integrity_check(connection)
    if problems:
        raise ArchiveError("Archivio ripristinato non integro: " + "; ".join(problems[:3]))
    return details
