"""Posizione confermata, regole FIDE standard e persistenza con replay."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import tempfile
from time import sleep

import chess
import chess.pgn


class GameError(ValueError):
    """Posizione, azione o archivio non valido."""


OUTCOMES = {
    chess.Termination.CHECKMATE: "Scacco matto",
    chess.Termination.STALEMATE: "Stallo",
    chess.Termination.INSUFFICIENT_MATERIAL: "Materiale insufficiente",
    chess.Termination.SEVENTYFIVE_MOVES: "Regola delle 75 mosse",
    chess.Termination.FIVEFOLD_REPETITION: "Quinta ripetizione",
}


def write_json(path: Path, value: object) -> None:
    """Sostituzione atomica sullo stesso volume dopo flush del contenuto."""
    path = Path(path)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                     prefix=f".{path.name}.", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, allow_nan=False, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        _replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


# Windows may hold a just-written file open for a moment (antivirus, indexing): os.replace then
# fails with "access denied". A short bounded retry keeps the save atomic; a lasting lock still raises.
REPLACE_WAITS = (.01, .02, .05, .1, .2, .4, .6)


def _replace(source: Path, target: Path) -> None:
    for wait in REPLACE_WAITS:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            sleep(wait)
    os.replace(source, target)


@dataclass
class Game:
    board: chess.Board = field(default_factory=chess.Board)
    draw_claimed: bool = False
    intended_draw_move: chess.Move | None = None
    timeout_color: chess.Color | None = None
    settings: dict = field(default_factory=dict)
    physical: list[dict[str,str]] | None = None
    physical_profile: dict | None = None

    def __post_init__(self) -> None:
        if not self.board.is_valid() or self.board.chess960:
            raise GameError("Posizione iniziale non valida per gli scacchi standard.")

    @property
    def finished(self) -> bool:
        return self.draw_claimed or self.timeout_color is not None or self.board.is_game_over()

    @property
    def result(self) -> str:
        if self.timeout_color is not None:
            if self.board.has_insufficient_material(not self.timeout_color):
                return "1/2-1/2"
            return "0-1" if self.timeout_color else "1-0"
        return "1/2-1/2" if self.draw_claimed else self.board.result()

    @property
    def status(self) -> str:
        if self.draw_claimed:
            return "Patta reclamata · ½–½"
        if self.timeout_color is not None:
            return f"Tempo esaurito · {self.result}"
        outcome = self.board.outcome()
        if outcome:
            return f"{OUTCOMES[outcome.termination]} · {outcome.result()}"
        turn = "Bianco" if self.board.turn else "Nero"
        return f"{turn} sotto scacco" if self.board.is_check() else f"Muove il {turn}"

    def commit(self, move: chess.Move) -> None:
        if self.finished or move not in self.board.legal_moves:
            raise GameError("Mossa illegale o partita terminata.")
        self.board.push(move)
        self.physical = None

    def claim_draw(self, intended: chess.Move | None = None) -> None:
        trial = self.board.copy()
        if intended is not None:
            if intended not in trial.legal_moves:
                raise GameError("La mossa dichiarata per la patta deve essere legale.")
            trial.push(intended)
        if self.finished or not (trial.is_repetition(3) or trial.is_fifty_moves()):
            raise GameError("La posizione non permette di reclamare la patta.")
        self.intended_draw_move = intended
        self.draw_claimed = True

    def save(self, path: Path) -> None:
        write_json(path, {
            "version": 1,
            "initial_fen": self.board.root().fen(),
            "moves": [m.uci() for m in self.board.move_stack],
            "draw_claimed": self.draw_claimed,
            "intended_draw_move": self.intended_draw_move.uci() if self.intended_draw_move else None,
            "timeout_color": self.timeout_color,
            "settings": self.settings,
            "physical_inventory": self.physical,
            "physical_profile": self.physical_profile,
        })

    def export_pgn(self, path: Path, white: str, black: str) -> None:
        game = chess.pgn.Game.from_board(self.board)
        game.headers.update(White=white, Black=black, Result=self.result)
        Path(path).write_text(str(game)+"\n\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Game:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if (type(data) is not dict or type(data.get("version")) is not int
                    or data["version"] != 1 or type(data["moves"]) is not list
                    or type(data["initial_fen"]) is not str
                    or type(data["draw_claimed"]) is not bool):
                raise GameError("Formato di partita non valido.")
            game = cls(chess.Board(data["initial_fen"]))
            for uci in data["moves"]:
                if not isinstance(uci, str):
                    raise GameError("Mossa registrata non valida.")
                game.commit(chess.Move.from_uci(uci))
            if data["draw_claimed"]:
                intended = data.get("intended_draw_move")
                if intended is not None and not isinstance(intended, str):
                    raise GameError("Mossa dichiarata per la patta non valida.")
                game.claim_draw(chess.Move.from_uci(intended) if intended is not None else None)
            elif data.get("intended_draw_move") is not None:
                raise GameError("Archivio con dichiarazione di patta incoerente.")
            flagged = data.get("timeout_color")
            if flagged is not None and (type(flagged) is not bool or game.finished or flagged != game.board.turn):
                raise GameError("Archivio con scadenza del tempo incoerente.")
            game.timeout_color = flagged
            game.settings = data.get("settings", {})
            if type(game.settings) is not dict:
                raise GameError("Preferenze archiviate non valide.")
            game.physical = data.get("physical_inventory")
            if game.physical is not None and type(game.physical) is not list:
                raise GameError("Inventario archiviato non valido.")
            game.physical_profile = data.get("physical_profile")
            if game.physical_profile is not None and type(game.physical_profile) is not dict:
                raise GameError("Profilo fisico archiviato non valido.")
            return game
        except (KeyError, ValueError, TypeError) as exc:
            raise GameError(f"Impossibile ripristinare la partita: {exc}") from exc
