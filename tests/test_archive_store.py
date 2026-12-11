"""Database dell'archivio: schema, migrazioni, duplicati, filtri, transazioni, backup e ripristino."""
from __future__ import annotations

import sqlite3

import chess
import pytest

from robochess import archive_db
from robochess.archive_db import ArchiveError, connect, migrate, schema_version
from robochess.archive_model import GameRecord, RecordError, pgn_from_moves
from robochess.archive_store import ArchiveFilter, ArchiveStore, record_from_row
from scripts.archive_synthetic import synthetic_records

pytestmark = pytest.mark.core

SCHOLAR = ("e2e4", "e7e5", "f1c4", "b8c6", "d1h5", "g8f6", "h5f7")


def record(moves=SCHOLAR, **changes):
    values = dict(platform="other", source="pgn", mode="imported", white_name="Sintetico Bianco",
                  black_name="Sintetico Nero", result="1-0", completion="completed", initial_fen=None,
                  moves_uci=tuple(moves), pgn=pgn_from_moves(None, moves, {"Result": "1-0"}),
                  started_at="2025-03-01T10:00:00Z")
    values.update(changes)
    return GameRecord(**values)


@pytest.fixture
def store(tmp_path):
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3", backups=tmp_path / "backups")
    yield store
    store.close()


def test_schema_is_created_with_version_and_foreign_keys(store):
    tables = {row[0] for row in store.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"profiles", "platform_accounts", "games", "openings", "rating_history", "analyses", "imports",
            "sync_state", "schema_migrations", "archive_settings"} <= tables
    assert schema_version(store.connection) == archive_db.SCHEMA_VERSION
    assert store.connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert store.connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert store.integrity() == []


def test_reopening_does_not_migrate_twice(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    ArchiveStore.open(path).close()
    connection = connect(path)
    assert migrate(connection) == []
    assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == len(archive_db.MIGRATIONS)
    connection.close()


def test_new_migration_backs_up_existing_archive_first(tmp_path, monkeypatch):
    path = tmp_path / "archivio.sqlite3"
    store = ArchiveStore.open(path)
    store.save(record())
    store.close()
    following = archive_db.SCHEMA_VERSION + 1
    extended = archive_db.MIGRATIONS + ((following, "Prova", ("CREATE TABLE prova (id INTEGER PRIMARY KEY)",)),)
    monkeypatch.setattr(archive_db, "MIGRATIONS", extended)
    connection = connect(path)
    copies = []
    applied = migrate(connection, migrations=extended,
                      before=lambda version: copies.append(archive_db.backup_to(
                          connection, tmp_path / f"pre-v{version}.sqlite3")))
    assert applied == [following] and copies and archive_db.inspect_backup(copies[0])["games"] == 1
    assert schema_version(connection) == following
    connection.close()


def test_archive_from_a_newer_version_is_refused(tmp_path):
    path = tmp_path / "futuro.sqlite3"
    ArchiveStore.open(path).close()
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 99")
    connection.close()
    with pytest.raises(ArchiveError, match="più recente"):
        ArchiveStore.open(path)


def test_failed_migration_leaves_previous_schema(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    ArchiveStore.open(path).close()
    following = archive_db.SCHEMA_VERSION + 1
    broken = archive_db.MIGRATIONS + ((following, "Errata", ("CREATE TABLE nuova (id INTEGER)", "SELECT * FROM assente")),)
    connection = connect(path)
    with pytest.raises(sqlite3.OperationalError):
        migrate(connection, migrations=broken)
    assert schema_version(connection) == archive_db.SCHEMA_VERSION
    assert not connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'nuova'").fetchone()
    connection.close()


def test_insert_read_and_round_trip(store):
    outcome = store.save(record(user_color="white", profile_id=None))
    assert outcome.status == "inserted"
    game = store.game(outcome.game_id)
    assert game["ply_count"] == 7 and game["result"] == "1-0" and game["user_outcome"] == "win"
    assert game["final_fen"] == chess.Board("r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4").fen()
    assert game["opening_source"] == "eco_dataset" and game["opening_eco"] == "C23"
    again = record_from_row(game)
    assert again.moves_uci == SCHOLAR and again.white_name == "Sintetico Bianco"


def test_illegal_moves_are_rejected_without_writing(store):
    with pytest.raises(RecordError, match="illegale"):
        store.save(record().with_changes(moves_uci=("e2e4", "e2e4")))
    assert store.count() == 0


def test_platform_identifier_prevents_duplicates_and_updates_metadata(store):
    first = store.save(record(platform="lichess", source="lichess", platform_game_id="AbCdEfGh", mode="online"))
    store.set_notes(first.game_id, "Nota locale")
    store.save_analysis(first.game_id, 3, chess.Board().fen(), "Stockfish 19", {"depth": 12}, score_cp=35)
    second = store.save(record(platform="lichess", source="pgn", platform_game_id="AbCdEfGh", mode="online",
                               white_rating=1540, termination="Normal"))
    assert second.status == "updated" and second.game_id == first.game_id
    game = store.game(first.game_id)
    assert game["white_rating"] == 1540 and game["notes"] == "Nota locale" and game["analyses"] == 1
    third = store.save(record(platform="lichess", source="lichess", platform_game_id="AbCdEfGh", mode="online",
                              white_rating=None, termination="Normal"))
    assert third.status == "duplicate" and store.game(first.game_id)["white_rating"] == 1540
    assert store.count() == 1


def test_same_moves_but_different_games_are_kept(store):
    store.save(record(source_ref="a#0", started_at="2025-03-01T10:00:00Z"))
    store.save(record(source_ref="a#1", started_at="2025-03-02T10:00:00Z"))
    store.save(record(source_ref="b#0", white_name="Sintetico Altro"))
    assert store.count() == 3


def test_different_platform_ids_are_never_merged(store):
    store.save(record(platform="chesscom", source="chesscom", platform_game_id="live/1", mode="online"))
    second = store.save(record(platform="chesscom", source="chesscom", platform_game_id="live/2", mode="online"))
    assert second.status == "inserted" and store.count() == 2


def test_same_file_entries_with_identical_data_are_distinct_but_reimport_is_not(store):
    first = [record(source_ref="file#0"), record(source_ref="file#1")]
    counts = store.save_many(first)
    assert counts.imported == 2
    again = store.save_many([record(source_ref="file#0"), record(source_ref="file#1")])
    assert again.imported == 0 and again.duplicates == 2
    copy = store.save_many([record(source_ref="other#0")])
    assert copy.duplicates == 1 and store.count() == 2


def test_local_games_are_identified_only_by_uid(store):
    first = store.save(record(platform="local", source="autosave", mode="digital", uid="a" * 32))
    second = store.save(record(platform="local", source="autosave", mode="digital", uid="b" * 32))
    assert first.game_id != second.game_id and store.count() == 2
    update = store.save(record(platform="local", source="autosave", mode="digital", uid="a" * 32,
                               completion="interrupted", result="*"))
    assert update.status == "updated" and store.game(first.game_id)["completion"] == "interrupted"


def test_batch_is_transactional_per_game(store):
    broken = record(source_ref="x#1").with_changes(moves_uci=("e2e5",))
    counts = store.save_many([record(source_ref="x#0"), broken, record(source_ref="x#2", started_at="2025-04-01")])
    assert counts.imported == 2 and counts.invalid == 1 and "illegale" in counts.problems[0]


def test_whole_transaction_rolls_back_on_error(store, monkeypatch):
    original = store._save

    def failing(value, import_id):
        if value.source_ref == "y#1":
            raise RuntimeError("guasto simulato")
        return original(value, import_id)

    monkeypatch.setattr(store, "_save", failing)
    with pytest.raises(RuntimeError):
        store.save_many([record(source_ref="y#0"), record(source_ref="y#1")])
    assert store.count() == 0


def test_profiles_accounts_and_ambiguous_identity(store):
    me = store.create_profile("Sintetico Utente")
    other = store.create_profile("Sintetico Ospite")
    assert store.active_profile_id() == me
    store.link_account(me, "lichess", "sint_me")
    store.link_account(other, "lichess", "sint_ospite")
    with pytest.raises(ArchiveError, match="già associato"):
        store.link_account(other, "lichess", "SINT_ME")
    with pytest.raises(ArchiveError, match="già un profilo"):
        store.create_profile("sintetico utente")
    mine = store.save(record(platform="lichess", source="lichess", platform_game_id="Mine0001", mode="online",
                             white_name="sint_me", black_name="Sintetico Nero", white_account="sint_me",
                             black_account="Sintetico Nero"))
    both = store.save(record(platform="lichess", source="lichess", platform_game_id="Both0001", mode="online",
                             white_name="sint_me", black_name="sint_ospite", white_account="sint_me",
                             black_account="sint_ospite"))
    nobody = store.save(record(platform="lichess", source="lichess", platform_game_id="None0001", mode="online",
                               white_account="x", black_account="y"))
    assert (store.game(mine.game_id)["profile_id"], store.game(mine.game_id)["user_color"]) == (me, "white")
    assert store.game(both.game_id)["profile_id"] is None
    assert store.game(nobody.game_id)["profile_id"] is None
    store.set_profile(both.game_id, other, "black")
    assert store.game(both.game_id)["user_outcome"] == "loss"
    store.rename_profile(me, "Sintetico Rinominato")
    store.delete_profile(me)
    assert store.game(mine.game_id)["profile_id"] is None and store.accounts(me) == []
    assert store.active_profile_id() is None


def test_filters_combine_and_reset(store):
    profile = store.create_profile("Sintetico Utente")
    records = [r.with_changes(profile_id=profile) for r in synthetic_records(60, seed=3)]
    counts = store.save_many(records)
    assert counts.imported == 60
    total = store.count(ArchiveFilter(profile_id=profile))
    lichess_wins = ArchiveFilter(profile_id=profile, platforms=("lichess",), outcomes=("win",), color="white")
    expected = sum(1 for r in records if r.platform == "lichess" and r.user_outcome == "win" and r.user_color == "white")
    assert store.count(lichess_wins) == expected
    by_text = store.count(ArchiveFilter(opponent="sintetico alfa"))
    assert by_text == sum(1 for r in records if "Sintetico Alfa" in (r.white_name, r.black_name))
    dated = ArchiveFilter(date_from="2025-01-05", date_to="2025-01-10")
    assert store.count(dated) == sum(1 for r in records if "2025-01-05" <= r.ended_at[:10] <= "2025-01-10")
    assert store.count(ArchiveFilter(categories=("blitz",), rated=True)) == sum(
        1 for r in records if r.time_category == "blitz" and r.rated is True)
    assert store.count(ArchiveFilter(analysed=True)) == 0
    assert store.count(ArchiveFilter(eco="Z")) == 0
    assert store.count(ArchiveFilter(text="%")) == 0
    assert store.count(ArchiveFilter(profile_id=profile)) == total == 60


def test_pagination_and_sorting(store):
    store.save_many(synthetic_records(250, seed=4))
    first = store.query(limit=100)
    second = store.query(limit=100, offset=100)
    third = store.query(limit=100, offset=200)
    ids = [row["id"] for row in first + second + third]
    assert len(ids) == len(set(ids)) == 250
    dates = [row["sort_date"] for row in first]
    assert dates == sorted(dates, reverse=True)
    plies = [row["ply_count"] for row in store.query(sort="plies", descending=False, limit=50)]
    assert plies == sorted(plies)


def test_delete_cascades_to_analyses_and_ratings(store):
    profile = store.create_profile("Sintetico")
    store.link_account(profile, "lichess", "sint")
    saved = store.save(record(platform="lichess", source="lichess", platform_game_id="Del00001", mode="online",
                              white_name="sint", white_account="sint", white_rating=1500, white_rating_diff=7,
                              time_category="blitz"))
    store.save_analysis(saved.game_id, 1, chess.Board().fen(), "Stockfish", {})
    assert store.connection.execute("SELECT count(*) FROM rating_history").fetchone()[0] == 1
    assert store.delete([saved.game_id]) == 1
    assert store.connection.execute("SELECT count(*) FROM analyses").fetchone()[0] == 0
    assert store.connection.execute("SELECT count(*) FROM rating_history").fetchone()[0] == 0
    assert store.integrity() == []


def test_backup_restore_and_safety_copy(store, tmp_path):
    store.save_many(synthetic_records(20, seed=5))
    backup = store.backup(tmp_path / "backups")
    assert archive_db.inspect_backup(backup) == {"schema": archive_db.SCHEMA_VERSION, "games": 20}
    store.delete(store.ids())
    store.save(record(source_ref="dopo#0"))
    details = store.restore(backup, tmp_path / "backups")
    assert store.count() == 20 and details["games"] == 20
    assert archive_db.inspect_backup(details["safety_copy"])["games"] == 1
    assert store.integrity() == []
    assert store.connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_backup_of_open_database_with_pending_wal(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    writer = ArchiveStore.open(path)
    writer.save_many(synthetic_records(15, seed=6))
    reader = ArchiveStore(connect(path), path)
    copy = reader.backup(tmp_path / "backups")
    assert archive_db.inspect_backup(copy)["games"] == 15
    reader.close()
    writer.close()


def test_restore_refuses_invalid_files(store, tmp_path):
    fake = tmp_path / "falso.sqlite3"
    fake.write_bytes(b"non un database")
    with pytest.raises(ArchiveError, match="non è un database"):
        store.restore(fake, tmp_path / "backups")
    other = tmp_path / "altro.sqlite3"
    connection = sqlite3.connect(other)
    connection.execute("CREATE TABLE altro (x)")
    connection.close()
    with pytest.raises(ArchiveError, match="non contiene un archivio"):
        store.restore(other, tmp_path / "backups")
    assert not list((tmp_path / "backups").glob("*prima-del-ripristino*"))


def test_automatic_backups_respect_interval_and_retention(store, tmp_path):
    from datetime import datetime, timedelta
    import os

    folder = tmp_path / "backups"
    store.save(record())
    store.set_auto_backup_settings(enabled=True, interval_hours=1, keep=2)
    created = []
    for hours in range(4):
        path = store.auto_backup(folder, now=datetime.now() + timedelta(hours=hours * 2))
        assert path is not None
        stamp = (datetime.now() + timedelta(hours=hours * 2)).timestamp()
        os.utime(path, (stamp, stamp))
        created.append(path)
    assert store.auto_backup(folder, now=datetime.now() + timedelta(hours=6, minutes=10)) is None
    remaining = [path for path in store.backups(folder) if "automatico" in path.name]
    assert len(remaining) == 2
    store.set_auto_backup_settings(enabled=False, interval_hours=1, keep=2)
    assert store.auto_backup(folder, now=datetime.now() + timedelta(days=3)) is None
    with pytest.raises(ArchiveError):
        store.set_auto_backup_settings(enabled=True, interval_hours=0, keep=2)


def test_stale_in_progress_games_become_recoverable(store):
    store.save(record(platform="local", source="autosave", mode="digital", uid="c" * 32, completion="in_progress",
                      result="*", extra={"session": "precedente"}))
    store.save(record(platform="local", source="autosave", mode="digital", uid="d" * 32, completion="in_progress",
                      result="*", extra={"session": "attuale"}))
    assert store.mark_stale_in_progress("attuale") == 1
    stale = store.game(store.find(uid="c" * 32))
    assert stale["completion"] == "interrupted" and stale["extra"]["recovered_after_exit"] is True
    assert store.game(store.find(uid="d" * 32))["completion"] == "in_progress"


def test_import_log_and_sync_state(store):
    from robochess.archive_store import ImportCounts

    identifier = store.begin_import("pgn", "prova.pgn")
    counts = ImportCounts(imported=3, duplicates=1)
    store.finish_import(identifier, "completed", counts, counts.summary())
    assert store.imports()[0]["imported"] == 3
    running = store.begin_import("lichess", "sint")
    assert store.interrupted_imports() == 1
    assert store.imports()[0]["id"] == running and store.imports()[0]["status"] == "failed"
    store.set_sync_state("lichess", "Sint", cursor="1700000000000", status="completed")
    assert store.sync_state("lichess", "sint")["cursor"] == "1700000000000"


def test_pgn_export_keeps_selection_order(store):
    ids = [store.save(r).game_id for r in synthetic_records(5, seed=7)]
    text = store.pgn_export(list(reversed(ids)))
    assert text.count("[Event ") == 5
    assert text.index(store.game(ids[-1])["pgn"].strip()) < text.index(store.game(ids[0])["pgn"].strip())


def test_linking_an_account_assigns_only_unambiguous_existing_games(store):
    profile = store.create_profile("Sintetico")
    other = store.create_profile("Altro")
    store.link_account(other, "lichess", "sint_amico")
    plain = store.save(record(platform="lichess", source="lichess", platform_game_id="aaaaaaaa", mode="online",
                              white_name="Sint_Me", black_name="sint_rivale", result="0-1"))
    ambiguous = store.save(record(platform="lichess", source="lichess", platform_game_id="bbbbbbbb", mode="online",
                                  white_name="sint_amico", black_name="sint_me", result="0-1"))
    store.link_account(profile, "lichess", "sint_me")
    assert store.assign_existing("lichess", "SINT_ME") == 1
    row = store.game(plain.game_id)
    assert (row["profile_id"], row["user_color"], row["user_outcome"], row["opponent_name"]) == (
        profile, "white", "loss", "sint_rivale")
    assert store.game(ambiguous.game_id)["profile_id"] is None
    assert store.assign_existing("lichess", "sint_me") == 0


def test_archive_at_version_1_is_upgraded_to_the_statistics_index(tmp_path):
    path = tmp_path / "archivio.sqlite3"
    connection = connect(path)
    migrate(connection, migrations=archive_db.MIGRATIONS[:1])
    connection.close()
    store = ArchiveStore.open(path)
    try:
        assert schema_version(store.connection) == archive_db.SCHEMA_VERSION >= 2
        assert store.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = 'games_statistics'").fetchone()
        assert store.integrity() == []
    finally:
        store.close()
