"""Scarica la voce neurale italiana Piper in .local/voice/piper con verifica SHA-256.

Uso: .\\.venv\\Scripts\\python scripts\\piper_voice.py [--folder CARTELLA]
Richiede prima: .\\.venv\\Scripts\\python -m pip install "piper-tts==1.9.0"
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

# Commit fisso del repository rhasspy/piper-voices (dataset Paola: CC0).
COMMIT = "7e394cbe8861b97c4b4bccbae60f2ce57dcd916f"
BASE = f"https://huggingface.co/rhasspy/piper-voices/resolve/{COMMIT}/it/it_IT/paola/medium/"
FILES = {
    "it_IT-paola-medium.onnx": (63221984, "f9b8658aa8c01f8280aa88488f6e7643a639b6225a81514c40440a01f6364a20"),
    "it_IT-paola-medium.onnx.json": (6114, "10e46e8534dd2d4051f1534ba6542f189f854454acea44a6d45ff464a83260fa"),
}


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def install(folder: Path, opener=urlopen) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    report = []
    for name, (size, sha256) in FILES.items():
        target = folder / name
        if target.is_file() and target.stat().st_size == size and _digest(target) == sha256:
            report.append(f"{name}: già presente e verificato")
            continue
        partial = target.with_name(name + ".parziale")
        with opener(BASE + name + "?download=true") as response, partial.open("wb") as output:
            for block in iter(lambda: response.read(1 << 20), b""):
                output.write(block)
        if partial.stat().st_size != size or _digest(partial) != sha256:
            partial.unlink()
            raise ValueError(f"{name}: dimensione o SHA-256 non corrispondenti, file scartato.")
        partial.replace(target)
        report.append(f"{name}: scaricato e verificato")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, default=Path(".local") / "voice" / "piper")
    args = parser.parse_args()
    try:
        for line in install(args.folder):
            print(line)
    except (OSError, ValueError) as exc:
        print(f"Installazione della voce non riuscita: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
