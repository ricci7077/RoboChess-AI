"""Schema 3: migrazione dalla versione 2, cache delle posizioni, salvataggi parziali, ripresa ed eliminazione."""
import json
import sqlite3

import chess
import pytest

from robochess import analysis_store as persistence
from robochess.analysis_metrics import assess_game
from robochess.analysis_model import PROFILES, EngineIdentity, GameInput, PositionEval, game_hash, params_key
from robochess import archive_store
from robochess.archive_db import MIGRATIONS, SCHEMA_VERSION, connect, integrity_check, migrate, schema_version
from robochess.archive_store import ArchiveStore

from analysis_support import SCHOLAR, record, temporary_store
from test_analysis_metrics import ev

IDENTITY = EngineIdentity("Stockfish 19", "0" * 64)


def schema_two(path, *, games=3):
    connection = connect(path)
    migrate(connection, migrations=MIGRATIONS[:2])
    store = ArchiveStore(connection, path)
    # Le colonne della migrazione 4 non esistono ancora nello schema 2.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(archive_store, "GAME_COLUMNS", archive_store.GAME_COLUMNS[:-4])
        ids = [store.save(record(SCHOLAR, uid=f"v2-{index}")).game_id for index in range(games)]
    store.save_analysis(ids[0], 2, chess.Board().fen(), "Stockfish 19", {"action": "review", "depth": 16},
                        depth=16, score_cp=30, best_move="e2e4", pv="e2e4 e7e5", explanation="Ottima mossa")
    profile = store.create_profile("Sintetico")
    store.set_setting("active_profile", profile)
    connection.close()
    return ids


def test_schema_two_archive_is_migrated_with_backup_and_data_intact(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    ids = schema_two(path)
    store = ArchiveStore.open(path, backups=tmp_path / "backups")
    assert schema_version(store.connection) == SCHEMA_VERSION >= 3
    backups = list((tmp_path / "backups").glob("archivio-pre-migrazione-v2-*.sqlite3"))
    assert len(backups) == 1
    old = sqlite3.connect(backups[0])
    assert old.execute("PRAGMA user_version").fetchone()[0] == 2
    assert old.execute("SELECT count(*) FROM games").fetchone()[0] == 3
    old.close()
    assert store.count() == 3 and [row["id"] for row in store.query()] == sorted(ids, reverse=True)
    assert store.analyses(ids[0])[0]["explanation"] == "Ottima mossa"
    assert store.profiles()[0]["name"] == "Sintetico" and store.active_profile_id() is not None
    assert {row[0] for row in store.connection.execute("SELECT version FROM schema_migrations")} == set(
        range(1, SCHEMA_VERSION + 1))
    assert integrity_check(store.connection) == []
    store.close()


def test_interrupted_migration_keeps_schema_two_and_can_be_repeated(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    schema_two(path)
    broken = MIGRATIONS[:2] + ((3, MIGRATIONS[2][1], MIGRATIONS[2][2] + ("CREATE TABLE games (x)",)),)
    connection = connect(path)
    with pytest.raises(sqlite3.OperationalError):
        migrate(connection, migrations=broken)
    assert schema_version(connection) == 2
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "analysis_runs" not in tables and "position_evals" not in tables
    connection.close()
    store = ArchiveStore.open(path, backups=tmp_path / "backups")
    assert schema_version(store.connection) == SCHEMA_VERSION and store.count() == 3
    store.close()


def _evaluations(game: GameInput):
    boards = game.boards()
    return boards, [ev(board, (next(iter(sorted(m.uci() for m in board.legal_moves))), 10 * index))
                    if not board.is_game_over() else PositionEval(ev(board).key, board.fen(), terminal="checkmate",
                                                                  stop_reason="terminal")
                    for index, board in enumerate(boards)]


def test_progressive_saves_resume_cache_and_completion(tmp_path):
    store = temporary_store(tmp_path)
    game_id = store.save(record(SCHOLAR)).game_id
    game = GameInput(game_id, None, tuple(SCHOLAR.split()))
    boards, evaluations = _evaluations(game)
    key = params_key(IDENTITY, PROFILES["quick"])
    digest = game_hash(None, game.moves)
    run = persistence.open_run(store, game_id, digest, PROFILES["quick"], key, IDENTITY, len(boards))
    assert run["status"] == "running" and run["done_positions"] == 0
    persistence.save_positions(store, run["id"], key, [(index, evaluations[index], False) for index in range(3)])
    assert persistence.run(store, run["id"])["done_positions"] == 3
    # Ripresa dopo una chiusura imprevista: lo stato diventa parziale e le posizioni restano.
    assert persistence.mark_interrupted(store) == 1
    assert persistence.run(store, run["id"])["status"] == "partial"
    resumed = persistence.open_run(store, game_id, digest, PROFILES["quick"], key, IDENTITY, len(boards))
    assert resumed["id"] == run["id"] and resumed["done_positions"] == 3
    linked = persistence.run_evals(store, run["id"])
    assert sorted(linked) == [0, 1, 2] and linked[1].lines[0].cp == 10 and linked[1].cached
    cached = persistence.cached_evals(store, [position.key for position in evaluations], key)
    assert len(cached) == 3
    assert persistence.cached_evals(store, [evaluations[0].key], params_key(IDENTITY, PROFILES["deep"])) == {}
    persistence.save_positions(store, run["id"], key, [(index, evaluations[index], False)
                                                       for index in range(3, len(boards))])
    report = assess_game(game, [persistence.run_evals(store, run["id"])[index] for index in range(len(boards))],
                         boards)
    finished = persistence.finish_run(store, run["id"], report, {1: [["fork", "best"]]})
    assert finished["status"] == "completed" and finished["completed_at"]
    assert finished["summary"]["sides"]["white"]["moves"] == 4 and finished["summary"]["classification"]
    plies = store.connection.execute("SELECT * FROM analysis_plies WHERE run_id = ? ORDER BY ply",
                                     (run["id"],)).fetchall()
    assert len(plies) == 7 and json.loads(plies[0]["themes"]) == [["fork", "best"]]
    assert persistence.counts(store) == {"completed": 1}
    assert persistence.latest_run(store, game_id)["id"] == run["id"]
    overview = persistence.overview(store)
    assert list(overview.values())[0]["games"] == 1


def test_changed_moves_restart_run_and_shared_cache_survives_partial_deletion(tmp_path):
    store = temporary_store(tmp_path)
    first = store.save(record(SCHOLAR, uid="a")).game_id
    second = store.save(record(SCHOLAR, uid="b")).game_id
    game = GameInput(first, None, tuple(SCHOLAR.split()))
    boards, evaluations = _evaluations(game)
    key = params_key(IDENTITY, PROFILES["quick"])
    runs = []
    for game_id in (first, second):
        run = persistence.open_run(store, game_id, game_hash(None, game.moves), PROFILES["quick"], key, IDENTITY,
                                   len(boards))
        persistence.save_positions(store, run["id"], key, [(i, position, game_id == second)
                                                           for i, position in enumerate(evaluations)])
        runs.append(run["id"])
    assert store.connection.execute("SELECT count(*) FROM position_evals").fetchone()[0] == len(boards)
    assert persistence.run(store, runs[1])["reused_positions"] == len(boards)
    # Eliminare l'analisi della prima partita lascia la cache condivisa con la seconda.
    assert persistence.delete_runs(store, [first]) == 1
    assert store.connection.execute("SELECT count(*) FROM position_evals").fetchone()[0] == len(boards)
    assert store.count() == 2 and store.game(first)["pgn"]
    # Eliminando la partita rimasta, la cache non più usata viene rimossa (trigger).
    store.delete([second])
    assert store.connection.execute("SELECT count(*) FROM position_evals").fetchone()[0] == 0
    assert store.connection.execute("SELECT count(*) FROM run_positions").fetchone()[0] == 0
    # Una partita con mosse diverse riparte da un'elaborazione nuova.
    third = store.save(record(SCHOLAR, uid="c")).game_id
    run = persistence.open_run(store, third, "x", PROFILES["quick"], key, IDENTITY, 8)
    persistence.save_positions(store, run["id"], key, [(0, evaluations[0], False)])
    again = persistence.open_run(store, third, "y", PROFILES["quick"], key, IDENTITY, 8)
    assert again["game_hash"] == "y" and again["done_positions"] == 0
    assert integrity_check(store.connection) == []


def test_attempts_and_forced_rerun(tmp_path):
    store = temporary_store(tmp_path)
    game_id = store.save(record(SCHOLAR)).game_id
    attempt = persistence.save_attempt(store, game_id, 5, "k", "p", "d1f3", "Buona mossa", True)
    assert persistence.attempts(store, game_id, 5)[0]["id"] == attempt
    key = params_key(IDENTITY, PROFILES["quick"])
    game = GameInput(game_id, None, tuple(SCHOLAR.split()))
    boards, evaluations = _evaluations(game)
    run = persistence.open_run(store, game_id, game_hash(None, game.moves), PROFILES["quick"], key, IDENTITY,
                               len(boards))
    persistence.save_positions(store, run["id"], key, [(0, evaluations[0], False)])
    forced = persistence.open_run(store, game_id, game_hash(None, game.moves), PROFILES["quick"], key, IDENTITY,
                                  len(boards), force=True)
    assert forced["id"] == run["id"] and forced["done_positions"] == 0
    changed = PositionEval(evaluations[0].key, evaluations[0].fen, evaluations[0].lines, None, 25)
    persistence.save_positions(store, run["id"], key, [(0, changed, False)], overwrite=True)
    assert persistence.run_evals(store, run["id"])[0].depth == 25
    persistence.delete_runs(store, [game_id])
    assert persistence.attempts(store, game_id) == [] and store.count() == 1
    with pytest.raises(Exception):
        persistence.set_status(store, 1, "sconosciuto")
