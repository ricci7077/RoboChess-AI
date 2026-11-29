"""Installa il pacchetto Windows nella propria cartella con file verificati."""
from __future__ import annotations

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile


def matches(path: Path, asset: dict) -> bool:
    if not path.is_file() or path.stat().st_size != asset["size"]:
        return False
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest() == asset["sha256"]


def verified_copy(source, destination: Path, asset: dict) -> None:
    temporary = None
    try:
        with source:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                temporary = Path(output.name)
                shutil.copyfileobj(source, output)
        if not matches(temporary, asset):
            raise ValueError(f"SHA-256 o dimensione inattesa per {destination.name}.")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class Downloads:
    def __init__(self, directory: Path, asset_cache: Path | None, offline: bool):
        self.directory = directory
        self.asset_cache = asset_cache
        self.offline = offline
        self.curl = Path(os.environ["SystemRoot"]) / "System32/curl.exe"

    def get(self, asset: dict) -> Path:
        name = asset["file"]
        path = self.directory / name
        if matches(path, asset):
            return path
        if self.asset_cache is not None:
            preloaded = self.asset_cache / name
            if matches(preloaded, asset):
                return preloaded
        if self.offline:
            raise ValueError(f"File verificato non disponibile senza connessione: {name}")
        print(f"Scarico {name}...", flush=True)
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as output:
            temporary = Path(output.name)
        try:
            subprocess.run([str(self.curl), "-fsSL", "--retry", "2", "--connect-timeout", "15",
                            "--max-time", "300", "--proto", "=https", "--proto-redir", "=https",
                            "--output", str(temporary), asset["url"]], check=True)
            if not matches(temporary, asset):
                raise ValueError(f"SHA-256 o dimensione inattesa per {name}.")
            temporary.replace(path)
            return path
        finally:
            temporary.unlink(missing_ok=True)


def prepare(root: Path, asset_cache: Path | None, offline: bool) -> None:
    lock = json.loads((root / "scripts/portable_windows.lock.json").read_text(encoding="utf-8"))
    bundle = json.loads((root / "distribuzione.json").read_text(encoding="utf-8"))
    data = root / ".local"
    readiness = data / "portable-ready.sha256"
    wheel = root / bundle["file"]
    if not matches(wheel, bundle):
        raise ValueError("Il pacchetto RoboChess nello ZIP risulta incompleto o modificato.")
    downloads = Downloads(data / "install-cache", asset_cache, offline)
    readiness.unlink(missing_ok=True)
    for asset in lock["files"]:
        target = data / asset["target"]
        if not matches(target, asset):
            verified_copy(downloads.get(asset).open("rb"), target, asset)
    for asset in lock["archives"]:
        needed = [member for member in asset["members"] if not matches(data / member["target"], member)]
        if needed:
            with ZipFile(downloads.get(asset)) as archive:
                for member in needed:
                    verified_copy(archive.open(member["entry"]), data / member["target"], member)
    package_cache = [str(downloads.get(asset)) for asset in lock["packages"]]
    command = [sys.executable, "-I", "-B"]
    build_temporary = data / "install-temp"
    build_temporary.mkdir(exist_ok=True)
    environment = os.environ | {"TEMP": str(build_temporary), "TMP": str(build_temporary)}
    subprocess.run([*command, "-m", "ensurepip", "--default-pip"], env=environment, check=True)
    pip = [*command, "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-cache-dir"]
    install = [*pip, "install", "--no-index", "--no-deps", "--no-warn-script-location"]
    bootstrap = str(downloads.get(lock["build_tool"]))
    print("Preparo l'ambiente di RoboChess...", flush=True)
    subprocess.run([*install, bootstrap], env=environment, check=True)
    subprocess.run([*install, "--no-build-isolation", *package_cache], env=environment, check=True)
    subprocess.run([*install, "--force-reinstall", str(wheel)], env=environment, check=True)
    subprocess.run([*pip, "check"], env=environment, check=True)
    subprocess.run([*command, "-c",
                    "import robochess.gui; import onnxruntime; from ai_edge_litert.interpreter import Interpreter"],
                   check=True)
    readiness.write_text(bundle["sha256"] + "\n", encoding="ascii", newline="\n")
    print("RoboChess pronto. Gli avvii successivi funzionano offline.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-cache", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    try:
        prepare(Path(__file__).resolve().parents[1], args.asset_cache, args.offline)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Installazione interrotta. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
