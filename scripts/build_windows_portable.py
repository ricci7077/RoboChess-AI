"""Assembla lo ZIP Windows da una wheel RoboChess già compilata."""
from __future__ import annotations

import argparse
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
# Percorso nel repository -> percorso nello ZIP: le guide restano nella radice della distribuzione.
WINDOWS_FILES = {"Avvia RoboChess.cmd": "Avvia RoboChess.cmd", "README.md": "README.md",
                 "docs/guide/USER_GUIDE.md": "USER_GUIDE.md", "docs/visione/MODEL_SOURCES.md": "MODEL_SOURCES.md",
                 "scripts/portable_windows.ps1": "scripts/portable_windows.ps1",
                 "scripts/portable_windows.py": "scripts/portable_windows.py",
                 "scripts/portable_windows.lock.json": "scripts/portable_windows.lock.json"}


def build(wheel: Path, output: Path) -> None:
    with ZipFile(wheel) as archive:
        if ("robochess/gui.py" not in archive.namelist()
                or not wheel.name.startswith("robochess_ai-") or wheel.suffix != ".whl"):
            raise ValueError("Indica la wheel RoboChess compilata per la distribuzione.")
    with wheel.open("rb") as stream:
        metadata = dict(file=wheel.name, size=wheel.stat().st_size, sha256=file_digest(stream, "sha256").hexdigest())
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, delete=False) as partial:
        temporary = Path(partial.name)
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as zipped:
            for source, name in WINDOWS_FILES.items():
                zipped.write(ROOT / source, name)
            zipped.write(wheel, wheel.name)
            zipped.writestr("distribuzione.json", json.dumps(metadata, indent=2) + "\n")
            zipped.writestr("distribuzione.sha256", metadata["sha256"] + "\n")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.wheel, args.output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
