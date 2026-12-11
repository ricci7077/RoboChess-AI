"""Costruisce e verifica il dataset ECO dell'archivio da lichess-org/chess-openings (CC0).

Uso:
    python -m scripts.eco_dataset build CARTELLA_TSV     # verifica a.tsv … e.tsv e rigenera il file compresso
    python -m scripts.eco_dataset verify                 # controlla il file versionato e la provenienza

I file sorgente si scaricano dal commit fissato in SOURCE (vedi docs/archivio/GAME_ARCHIVE.md).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys

import chess


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "robochess" / "data" / "eco_openings.tsv.gz"
PROVENANCE = ROOT / "robochess" / "data" / "eco_openings.json"
SOURCE = {
    "repository": "https://github.com/lichess-org/chess-openings",
    "commit": "48a8c0e733facfdc9a3723fe882e51ec28014074",
    "commit_date": "2026-11-20T22:34:56Z",
    "license": "CC0-1.0 (pubblico dominio; vedi README del repository, sezione Copyright)",
    "files": {
        "a.tsv": "3282e4c9155289a29224f9a85fba0decb46efa35c2fa5e39662d2ac48fb0f793",
        "b.tsv": "2744a3890879bd9dce79093147fe5b6c3a9d9d42a3388af698e67b6829be1c48",
        "c.tsv": "447bbd4b15d68067b150faf12bf66aa14b18582cf80d736aaa7c0081131806ef",
        "d.tsv": "1cf4057a8aece94f27bb3f278ad410ee2844831a642364eeceaafa091dbcceda",
        "e.tsv": "48c6f6645b031a5937c8386839debab0e2e48837251687ba1afb6369677f8546",
    },
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rows_from_sources(folder: Path):
    for name, digest in SOURCE["files"].items():
        data = (folder / name).read_bytes()
        if sha256(data) != digest:
            raise SystemExit(f"SHA-256 di {name} diverso da quello del commit fissato.")
        lines = data.decode("utf-8").splitlines()
        if lines[0].split("\t") != ["eco", "name", "pgn"]:
            raise SystemExit(f"Intestazione inattesa in {name}.")
        for line in lines[1:]:
            eco, title, moves = line.split("\t")
            board = chess.Board()
            ply = 0
            for token in moves.split():
                if token.endswith("."):
                    continue
                board.push_san(token)
                ply += 1
            yield eco, title, board.epd(), ply, " ".join(move.uci() for move in board.move_stack)


def build(folder: Path) -> None:
    rows = sorted(rows_from_sources(folder), key=lambda row: (row[0], row[3], row[1]))
    text = "eco\tname\tepd\tply\tuci\n" + "".join("\t".join(map(str, row)) + "\n" for row in rows)
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=9, filename="") as stream:
        stream.write(text.encode("utf-8"))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(buffer.getvalue())
    PROVENANCE.write_text(json.dumps({**SOURCE, "entries": len(rows), "content_sha256": sha256(text.encode()),
                                      "gzip_sha256": sha256(buffer.getvalue())},
                                     indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(rows)} aperture scritte in {OUTPUT.relative_to(ROOT)}")


def verify() -> int:
    provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))
    data = OUTPUT.read_bytes()
    content = gzip.decompress(data)
    problems = []
    if sha256(content) != provenance["content_sha256"]:
        problems.append("contenuto diverso dalla provenienza registrata")
    if provenance["commit"] != SOURCE["commit"] or provenance["files"] != SOURCE["files"]:
        problems.append("provenienza diversa dal commit fissato nello script")
    entries = content.decode("utf-8").count("\n") - 1
    if entries != provenance["entries"]:
        problems.append("numero di aperture diverso")
    print("Dataset ECO verificato." if not problems else "Problemi: " + "; ".join(problems))
    return 1 if problems else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build").add_argument("folder", type=Path)
    commands.add_parser("verify")
    args = parser.parse_args(argv)
    if args.command == "build":
        build(args.folder)
        return 0
    return verify()


if __name__ == "__main__":
    sys.exit(main())
