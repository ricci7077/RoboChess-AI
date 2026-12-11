"""Supporti deterministici per le prove dell'analisi completa: motore UCI simulato e archivio sintetico."""
from __future__ import annotations

import time

import chess
import chess.engine as uci

from robochess.archive_model import GameRecord, pgn_from_moves
from robochess.archive_store import ArchiveStore

VALUES = {chess.PAWN: 100, chess.KNIGHT: 300, chess.BISHOP: 300, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def material(board: chess.Board, color: chess.Color) -> int:
    return sum(VALUES[piece.piece_type] * (1 if piece.color == color else -1)
               for piece in board.piece_map().values())


class MaterialEngine:
    """Simula Stockfish: valuta ogni mossa legale con il materiale dopo la mossa (e il matto immediato).

    Restituisce `InfoDict` nel formato di python-chess, con profondità, nodi, tempo e WDL.
    """
    id = {"name": "Stockfish 19 (simulato)"}
    options = {"Threads": object(), "Hash": object(), "UCI_ShowWDL": object(), "MultiPV": object()}

    def __init__(self, depth: int | None = None, delay: float = 0., name: str | None = None):
        self.depth = depth
        self.delay = delay
        self.calls = []
        self.configured = []
        self.closed = False
        if name:
            self.id = {"name": name}

    def configure(self, options):
        self.configured.append(dict(options))

    def score_move(self, board: chess.Board, move: chess.Move) -> uci.Score:
        after = board.copy(stack=False)
        after.push(move)
        if after.is_checkmate():
            return uci.Mate(1)
        if after.is_stalemate():
            return uci.Cp(0)
        # Risposta migliore dell'avversario a un semimossa: cattura di maggior valore.
        worst = material(after, board.turn)
        for reply in after.legal_moves:
            probe = after.copy(stack=False)
            probe.push(reply)
            if probe.is_checkmate():
                return uci.Mate(-1)
            worst = min(worst, material(probe, board.turn))
        return uci.Cp(worst)

    def analyse(self, board, limit, multipv=1, game=None, info=None, **_):
        if self.closed:
            raise uci.EngineTerminatedError("motore chiuso")
        if self.delay:
            time.sleep(self.delay)
        self.calls.append((board.fen(), limit, multipv))
        scored = sorted(((self.score_move(board, move), move.uci(), move) for move in board.legal_moves),
                        key=lambda item: (item[0], item[1]), reverse=True)
        depth = self.depth if self.depth is not None else (limit.depth or 12)
        infos = []
        for rank, (score, _, move) in enumerate(scored[:multipv], start=1):
            after = board.copy(stack=False)
            after.push(move)
            pv = [move]
            replies = sorted(after.legal_moves, key=lambda reply: reply.uci())
            if replies:
                pv.append(replies[0])
            infos.append({"multipv": rank, "depth": depth, "seldepth": depth + 4, "nodes": 1000 * depth,
                          "time": .01, "score": uci.PovScore(score, board.turn),
                          "wdl": uci.PovWdl(uci.Wdl(500, 400, 100), board.turn), "pv": pv})
        return infos

    def close(self):
        self.closed = True

    def reopen(self):
        self.opened = getattr(self, "opened", 0) + 1
        self.closed = False
        return self


def opener(engine: MaterialEngine):
    return lambda executable: engine.reopen()


def fake_executable(tmp_path):
    path = tmp_path / "stockfish-simulato.exe"
    path.write_bytes(b"non eseguibile: motore simulato per le prove")
    return str(path)


def engine_factory(engine: MaterialEngine):
    from robochess.analysis_engine import AnalysisEngine

    return lambda executable: AnalysisEngine(executable, opener=opener(engine))


def record(moves: str, *, uid: str = "sintetica-1", result: str = "1-0", initial_fen: str | None = None,
           completion: str = "completed", user_color: str = "white") -> GameRecord:
    moves_uci = tuple(moves.split())
    board = chess.Board(initial_fen or chess.STARTING_FEN)
    for text in moves_uci:
        board.push_uci(text)
    pgn = pgn_from_moves(initial_fen, moves_uci, {"White": "Sintetico Bianco", "Black": "Sintetico Nero",
                                                  "Result": result})
    return GameRecord(uid=uid, platform="local", source="autosave", mode="digital", white_name="Sintetico Bianco",
                      black_name="Sintetico Nero", result=result, completion=completion,
                      moves_uci=moves_uci, initial_fen=initial_fen, final_fen=board.fen(), pgn=pgn,
                      user_color=user_color, started_at="2026-12-01T10:00:00Z")


def temporary_store(tmp_path) -> ArchiveStore:
    return ArchiveStore.open(tmp_path / "archivio.sqlite3", backups=tmp_path / "backups")


class InlineService:
    """Servizio d'archivio eseguito nel thread chiamante, per prove deterministiche."""

    def __init__(self, store: ArchiveStore):
        self.store = store

    def submit(self, fn, *args, guarded: bool = False, **kwargs):
        from concurrent.futures import Future

        from robochess.fair_play import fair_play

        future = Future()
        try:
            if guarded:
                fair_play.require_local()
            future.set_result(fn(self.store, *args, **kwargs))
        except BaseException as exc:  # noqa: BLE001
            future.set_exception(exc)
        return future


SCHOLAR = "e2e4 e7e5 f1c4 b8c6 d1h5 g8f6 h5f7"
BLUNDER_GAME = "e2e4 e7e5 g1f3 d8h4 f3h4 b8c6 f1c4 g8f6 h4f5 d7d5"
