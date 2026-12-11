import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts import portability_archive as archive
from scripts.development_portability import checkpoint_status


ROOT = Path(__file__).resolve().parents[1]


def test_historical_checkpoint_hashes():
    count, missing = checkpoint_status(ROOT)
    assert count == 194
    assert set(missing) == {"C14-d4-queen-11", "C14-d4-queen-12"}


@pytest.mark.parametrize("name", [".local/../cad.json", ".local/aux.dat", ".local/cad.json:stream",
                                 ".local/CAD /value.json", "/.local/a", ".local/a\\b", "reports/a.json"])
def test_archive_rejects_nonportable_paths(name):
    with pytest.raises(ValueError):
        archive.safe_relative(name)


def test_backup_deduplicates_content_and_preserves_distinct_history(tmp_path, monkeypatch):
    project = tmp_path / "source"
    local = project / ".local"
    local.mkdir(parents=True)
    (local / "stepped-one.json").write_bytes(b'{"case":true}')
    (local / "stepped-alias.json").write_bytes(b'{"case":true}')
    (local / "settings.json").write_bytes(b"private-input")
    (local / "stepped-possible-secret.json").write_bytes(b'{"password": "fixture-long-password"}')
    (local / "stockfish").mkdir()
    (local / "stockfish" / "download.exe").write_bytes(b"external")
    (local / "printed-pdf" / "numpy").mkdir(parents=True)
    (local / "printed-pdf" / "numpy" / "fixture.py").write_bytes(b"reinstallable")
    previous = tmp_path / "migration.zip"
    with ZipFile(previous, "w") as old:
        old.writestr(".local/stepped-one.json", b'{"case":false}')

    monkeypatch.setattr(archive, "git", lambda _, operation, *args: b"a" * 40 if operation == "rev-parse" else b"")
    destination = tmp_path / "archive.zip"
    manifest = archive.build_archive(project, destination, set(), legacy=previous)
    assert {row["path"] for row in manifest["files"]} == {
        ".local/stepped-one.json", ".local/stepped-alias.json", ".local/history/migrazione/stepped-one.json",
    }
    with ZipFile(destination) as payload:
        assert len(payload.namelist()) == 3
    restore = tmp_path / "target"
    restore.mkdir()
    archive.verify_archive(destination, restore, verify_commit=False)
    archive.verify_archive(destination, restore, verify_commit=False)
    assert (restore / ".local/history/migrazione/stepped-one.json").read_bytes() == b'{"case":false}'
    assert (restore / ".local/stepped-one.json").read_bytes() == b'{"case":true}'
    assert not (restore / ".local/settings.json").exists()

    collision = tmp_path / "collision"
    (collision / ".local").mkdir(parents=True)
    (collision / ".local/stepped-one.json").write_bytes(b"different")
    with pytest.raises(ValueError, match="File esistente"):
        archive.verify_archive(destination, collision, verify_commit=False)
    assert not (collision / ".local/stepped-alias.json").exists()
    assert (collision / ".local/stepped-one.json").read_bytes() == b"different"


def test_manifest_digest_detects_payload_changes(tmp_path):
    target = tmp_path / "bad.zip"
    digest = "a" * 64
    with ZipFile(target, "w") as payload:
        payload.writestr("manifest.json", json.dumps({
            "schema": 1, "commit": "b" * 40,
            "files": [{"path": ".local/stepped.json", "sha256": digest, "bytes": 7}],
        }))
        payload.writestr("objects/" + digest, b"mutated")
    with pytest.raises(ValueError, match="SHA256 errato"):
        archive.verify_archive(target)


def test_personal_game_archive_is_classified_as_reserved():
    assert archive.classification(".local/archive/robochess-archive.sqlite3", set())[0] == "F"
    assert archive.classification(".local/archive/backups/archivio-manuale-1.sqlite3", set())[0] == "F"
    assert archive.classification(".local/archive-demo/demo.sqlite3", set())[0] == "E"
