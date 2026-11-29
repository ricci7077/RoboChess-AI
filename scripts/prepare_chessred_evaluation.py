"""Estrae un campione del test ChessReD2K dall'archivio ufficiale con richieste HTTP Range."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import md5, sha256
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import chess
import cv2
import numpy as np


ARCHIVE = "https://data.4tu.nl/file/99b5c721-280b-450b-b058-b2900b69a90f/6329e969-616e-48e3-b893-a0379d1c15ba"
ANNOTATIONS_MD5 = "d34bca5ad46ec7a8df96a1d3c36784f3"
MAX_READ_BYTES = 16 * 1024 * 1024


class RemoteArchive(io.RawIOBase):
    def __init__(self) -> None:
        with urlopen(Request(ARCHIVE, method="HEAD"), timeout=30) as response:
            if response.headers.get("Accept-Ranges") != "bytes":
                raise OSError("L'archivio richiede il supporto HTTP Range per scaricare il campione.")
            self.length = int(response.headers["Content-Length"])
            self.tag = response.headers["ETag"]
        self.position = 0
        self.transferred = 0

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        origin = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.length}[whence]
        if origin + offset < 0:
            raise OSError("Posizione negativa nell'archivio.")
        self.position = origin + offset
        return self.position

    def read(self, size: int = -1) -> bytes:
        available = max(0, self.length - self.position)
        size = available if size < 0 else min(size, available)
        if not size:
            return b""
        if size > MAX_READ_BYTES:
            raise OSError("La richiesta supererebbe il limite del campione.")
        end = self.position + size - 1
        request = Request(ARCHIVE, headers={
            "Range": f"bytes={self.position}-{end}", "If-Match": self.tag, "Accept-Encoding": "identity",
        })
        with urlopen(request, timeout=35) as response:
            expected = f"bytes {self.position}-{end}/{self.length}"
            if (response.status != 206 or response.headers.get("Content-Range") != expected
                    or response.headers.get("ETag") != self.tag):
                raise OSError("Il server non ha restituito l'intervallo atteso dell'archivio.")
            data = response.read(size + 1)
        if len(data) != size:
            raise OSError("Risposta incompleta dall'archivio.")
        self.position += size
        self.transferred += size
        return data


def prepare(annotations: Path, destination: Path) -> None:
    raw = annotations.read_bytes()
    if md5(raw, usedforsecurity=False).hexdigest() != ANNOTATIONS_MD5:
        raise ValueError("Annotazioni diverse da quelle dichiarate dall'autore.")
    content = json.loads(raw)
    corners = {item["image_id"]: item["corners"] for item in content["annotations"]["corners"]}
    tests = set(content["splits"]["test"]["image_ids"])
    games = defaultdict(list)
    for image in content["images"]:
        if image["id"] in tests and image["id"] in corners:
            games[image["game_id"]].append(image)
    chosen = []
    for game, images in sorted(games.items()):
        images.sort(key=lambda image: image["move_id"])
        middle = len(images) // 2
        indices = sorted({0, 1, 2, len(images)//4, middle, middle+1, len(images)-1})
        chosen.extend(images[index] for index in indices)
    selected = {image["id"] for image in chosen}
    names = {"pawn": "p", "knight": "n", "bishop": "b", "rook": "r", "queen": "q", "king": "k"}
    symbols = {}
    for category in content["categories"]:
        if "-" in category["name"]:
            side, name = category["name"].split("-", 1)
            symbols[category["id"]] = names[name].upper() if side == "white" else names[name]
    positions = {image_id: chess.Board(None) for image_id in selected}
    for piece in content["annotations"]["pieces"]:
        if piece["image_id"] in selected:
            symbol = symbols.get(piece["category_id"])
            if symbol:
                positions[piece["image_id"]].set_piece_at(chess.parse_square(piece["chessboard_position"]),
                                                           chess.Piece.from_symbol(symbol))
    destination.mkdir(parents=True, exist_ok=True)
    cases = []
    order = ("top_left", "top_right", "bottom_right", "bottom_left")
    with RemoteArchive() as remote, ZipFile(remote) as archive:
        entries = {Path(item.filename).name: item for item in archive.infolist()}
        baselines = {}
        for image in chosen:
            item = entries[image["file_name"]]
            if item.file_size > MAX_READ_BYTES:
                raise ValueError(f"Fotografia oltre il limite previsto: {item.filename}.")
            original = archive.read(item)
            frame = cv2.imdecode(np.frombuffer(original, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
            if frame is None or frame.shape[:2] != (image["height"], image["width"]):
                raise ValueError(f"Fotografia diversa dalle annotazioni: {item.filename}.")
            scale = 1024 / max(frame.shape[:2])
            scaled = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            name = Path(image["file_name"]).with_suffix(".png").name
            ok, data = cv2.imencode(".png", scaled)
            if not ok:
                raise ValueError(f"Impossibile salvare: {name}.")
            data.tofile(destination / name)
            geometry = [[coord * scale for coord in corners[image["id"]][key]] for key in order]
            board = positions[image["id"]]
            game, move = image["game_id"], image["move_id"]
            board.turn = chess.WHITE if move % 2 == 0 else chess.BLACK
            if board.board_fen() == chess.Board().board_fen():
                baselines[game] = (name, geometry)
            case = {"name": name, "dataset": "ChessReD2K test", "image": name, "corners": geometry,
                    "fen": board.fen(), "game": game, "ply": move, "camera": image["camera"],
                    "original_sha256": sha256(original).hexdigest()}
            if game in baselines:
                case["baseline"], case["baseline_corners"] = baselines[game]
            cases.append(case)
            print(f"{len(cases)}/{len(chosen)} {name}", flush=True)
        print(f"Byte scaricati dall'archivio: {remote.transferred}", flush=True)
    (destination / "manifest.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    prepare(args.annotations, args.destination)
