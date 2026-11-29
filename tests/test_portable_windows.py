from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json

import pytest

from scripts.build_windows_portable import build
from scripts.portable_windows import verified_copy


def test_corrupt_asset_cannot_replace_an_existing_file(tmp_path: Path):
    target = tmp_path / "model.onnx"
    target.write_bytes(b"previous")
    verified = b"correct"
    asset = {"size": len(verified), "sha256": sha256(verified).hexdigest()}
    with pytest.raises(ValueError, match="SHA-256"):
        verified_copy(BytesIO(b"altered"), target, asset)
    assert target.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [target]
    verified_copy(BytesIO(verified), target, asset)
    assert target.read_bytes() == verified


def test_windows_archive_contains_the_launcher_and_exact_wheel(tmp_path: Path):
    wheel = tmp_path / "robochess_ai-0.4.2.dev0-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("robochess/gui.py", "# fixture")
    bundle = tmp_path / "RoboChess Windows.zip"
    build(wheel, bundle)
    with ZipFile(bundle) as archive:
        manifest = json.loads(archive.read("distribuzione.json"))
        assert manifest["file"] == wheel.name
        assert manifest["sha256"] == sha256(wheel.read_bytes()).hexdigest()
        assert archive.read("distribuzione.sha256") == (manifest["sha256"] + "\n").encode("ascii")
        assert archive.read(wheel.name) == wheel.read_bytes()
        assert "Avvia RoboChess.cmd" in archive.namelist()
        assert "scripts/portable_windows.lock.json" in archive.namelist()
        assert all(not name.startswith(".local/") for name in archive.namelist())
