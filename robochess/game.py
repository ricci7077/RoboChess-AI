"""Posizione confermata, regole FIDE standard e persistenza con replay."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import tempfile

import chess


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
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass
class Game:
    board: chess.Board = field(default_factory=chess.Board)
    draw_claimed: bool = False
    intended_draw_move: chess.Move | None = None

    def __post_init__(self) -> None:
        if not self.board.is_valid() or self.board.chess960:
            raise GameError("Posizione iniziale non valida per gli scacchi standard.")

    @property
    def finished(self) -> bool:
        return self.draw_claimed or self.board.is_game_over()

    @property
    def status(self) -> str:
        if self.draw_claimed:
            return "Patta reclamata · ½–½"
        outcome = self.board.outcome()
        if outcome:
            return f"{OUTCOMES[outcome.termination]} · {outcome.result()}"
        turn = "Bianco" if self.board.turn else "Nero"
        return f"{turn} sotto scacco" if self.board.is_check() else f"Muove il {turn}"

    def commit(self, move: chess.Move) -> None:
        if self.finished or move not in self.board.legal_moves:
            raise GameError("Mossa illegale o partita terminata.")
        self.board.push(move)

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
        })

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
            return game
        except (KeyError, ValueError, TypeError) as exc:
            raise GameError(f"Impossibile ripristinare la partita: {exc}") from exc
