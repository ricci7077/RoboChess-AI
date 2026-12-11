"""Processo Stockfish dedicato all'analisi delle partite archiviate.

Un solo processo UCI persistente, aperto quando serve e chiuso dopo un periodo di inattività. Ogni ricerca
passa dal blocco Fair Play (`fair_play.calculation`): l'inizio di una partita online chiude il processo e
interrompe la ricerca in corso. Il modulo non dipende da Qt e non accede al database.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from threading import Lock
import time

import chess
import chess.engine as uci

from .difficulty import full_strength_options
from .analysis_model import (
    MAX_LINE, AnalysisProfile, EngineIdentity, Line, PositionEval, position_key, terminal_kind,
)
from .engine import EngineError, SearchCancellation
from .fair_play import FairPlayError, fair_play

_HASHES: dict[tuple[str, int, int], str] = {}
_HASH_LOCK = Lock()


def executable_sha256(executable: str) -> str:
    """Impronta SHA-256 dell'eseguibile, calcolata una volta per percorso, dimensione e data di modifica."""
    path = Path(executable)
    try:
        stat = path.stat()
    except OSError as exc:
        raise EngineError(f"Eseguibile Stockfish non leggibile: {exc}") from exc
    key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
    with _HASH_LOCK:
        if key in _HASHES:
            return _HASHES[key]
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    value = digest.hexdigest()
    with _HASH_LOCK:
        _HASHES[key] = value
    return value


def _open_uci(executable: str):
    return uci.SimpleEngine.popen_uci(executable, timeout=8)


def stop_reason(profile: AnalysisProfile, depth: int, nodes: int | None, seconds: float | None,
                mate: bool) -> str:
    """Quale limite ha concluso la ricerca (il primo raggiunto)."""
    if profile.nodes is not None and nodes is not None and nodes >= profile.nodes * .95:
        return "nodes"
    if depth >= profile.depth:
        return "depth"
    if seconds is not None and seconds >= float(profile.seconds) * .9:
        return "time"
    if mate:
        return "mate"
    return "engine"


def parse_lines(board: chess.Board, infos, count: int) -> tuple[Line, ...]:
    """Varianti legali, una per prima mossa, ordinate per punteggio dalla prospettiva del giocatore al tratto."""
    found: dict[chess.Move, tuple[uci.Score, Line]] = {}
    for info in infos:
        pv = tuple(info.get("pv", ()))
        if not pv or "score" not in info:
            continue
        probe = board.copy(stack=False)
        legal = True
        for move in pv:
            if move not in probe.legal_moves:
                legal = False
                break
            probe.push(move)
        if not legal or pv[0] in found:
            continue
        score = info["score"].pov(board.turn)
        wdl = info["wdl"].pov(board.turn) if "wdl" in info else None
        line = Line(tuple(move.uci() for move in pv[:MAX_LINE]), score.score(), score.mate(), int(info.get("depth", 0)),
                    (wdl.wins, wdl.draws, wdl.losses) if wdl is not None else None)
        found[pv[0]] = (score, line)
    ranked = sorted(found.values(), key=lambda item: item[0], reverse=True)
    return tuple(line for _, line in ranked[:count])


class AnalysisEngine:
    """Un processo Stockfish per le analisi; da usare da un solo thread (il lavoratore dell'analisi)."""

    def __init__(self, executable: str, *, opener=_open_uci, idle_seconds: float = 30.):
        self.executable = executable
        self.opener = opener
        self.idle_seconds = idle_seconds
        self._engine = None
        self._configured: tuple | None = None
        self.identity: EngineIdentity | None = None
        self.last_used = 0.

    def _ensure(self):
        if self._engine is None:
            if not self.executable:
                raise EngineError("Seleziona l’eseguibile locale di Stockfish nelle impostazioni.")
            engine = self.opener(self.executable)
            name = engine.id.get("name", "")
            if "stockfish" not in name.lower():
                engine.close()
                raise EngineError("L’eseguibile UCI selezionato non si identifica come Stockfish.")
            self._engine = engine
            self._configured = None
            self.identity = EngineIdentity(name, executable_sha256(self.executable))
        return self._engine

    def identify(self) -> EngineIdentity:
        """Nome dichiarato e impronta dell'eseguibile, aprendo il processo se necessario."""
        fair_play.require_local()
        try:
            self._ensure()
        except (OSError, TimeoutError, uci.EngineError) as exc:
            self.close()
            raise EngineError(f"Avvio di Stockfish non riuscito: {exc}") from exc
        return self.identity

    def _configure(self, engine, profile: AnalysisProfile):
        wanted = (profile.threads, profile.hash_mb)
        if wanted == self._configured:
            return
        options = {}
        if "Threads" in engine.options:
            options["Threads"] = profile.threads
        if "Hash" in engine.options:
            options["Hash"] = profile.hash_mb
        if "UCI_ShowWDL" in engine.options:
            options["UCI_ShowWDL"] = True
        options.update(full_strength_options(engine.options))
        if options:
            engine.configure(options)
        self._configured = wanted

    def evaluate(self, board: chess.Board, profile: AnalysisProfile, cancellation: SearchCancellation,
                 *, key: str | None = None, game: object = None) -> PositionEval:
        """Analizza una posizione con il profilo indicato. Le posizioni concluse non avviano il motore.

        `game` identifica la partita: python-chess invia `ucinewgame` (e svuota la tabella Hash) quando cambia.
        """
        key = key or position_key(board)
        terminal = terminal_kind(board)
        if terminal is not None:
            return PositionEval(key, board.fen(), terminal=terminal, stop_reason="terminal")
        if cancellation.event.is_set():
            raise EngineError("Analisi annullata.")
        try:
            with fair_play.calculation(cancellation.cancel):
                engine = self._ensure()
                self._configure(engine, profile)
                with cancellation.attached(engine):
                    started = time.perf_counter()
                    infos = engine.analyse(board, profile.limit(), multipv=profile.multipv, game=game,
                                           info=uci.INFO_ALL)
                    elapsed = time.perf_counter() - started
                fair_play.require_local()
        except FairPlayError as exc:
            self.close()
            raise EngineError(str(exc)) from exc
        except (OSError, TimeoutError, uci.EngineError, uci.EngineTerminatedError) as exc:
            self.close()
            if cancellation.event.is_set():
                raise EngineError("Analisi annullata.") from exc
            raise EngineError(f"Comunicazione con Stockfish interrotta: {exc}") from exc
        except EngineError:
            self.close()
            raise
        finally:
            self.last_used = time.monotonic()
        if cancellation.event.is_set():
            # L'annullamento chiude il processo anche se la ricerca era appena terminata.
            self.close()
            raise EngineError("Analisi annullata.")
        infos = infos if isinstance(infos, list) else [infos]
        lines = parse_lines(board, infos, profile.multipv)
        if not lines:
            raise EngineError("Stockfish non ha restituito varianti legali.")
        main = infos[0]
        depth = int(main.get("depth", lines[0].depth))
        nodes = main.get("nodes")
        seconds = main.get("time", elapsed)
        return PositionEval(key, board.fen(), lines, None, depth, main.get("seldepth"), nodes,
                            int(round(seconds * 1000)) if seconds is not None else None,
                            stop_reason(profile, depth, nodes, seconds, lines[0].mate is not None))

    def close_if_idle(self) -> bool:
        if self._engine is not None and time.monotonic() - self.last_used > self.idle_seconds:
            self.close()
            return True
        return False

    def close(self):
        engine, self._engine = self._engine, None
        self._configured = None
        if engine is not None:
            try:
                engine.close()
            except Exception:  # noqa: BLE001 - il processo può essere già terminato
                pass
