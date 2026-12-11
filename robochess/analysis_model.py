"""Dati dell'analisi completa delle partite: profili, valutazioni grezze del motore e chiavi della cache.

Il modulo è puro (nessun processo, nessun database, nessun Qt). Le valutazioni sono conservate come le
restituisce Stockfish, dalla prospettiva del giocatore al tratto; le metriche derivate (classificazioni,
precisione, momenti decisivi) sono calcolate da `analysis_metrics` e hanno una versione propria.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import os

import chess
import chess.engine as uci

# Formato dei dati grezzi salvati nella cache delle posizioni: cambia solo se cambia il modo di interrogare il motore.
ANALYSIS_FORMAT = 1
PROFILE_LABELS = {"quick": "Rapida", "standard": "Standard", "deep": "Approfondita", "custom": "Personalizzata"}
STOP_LABELS = {
    "depth": "profondità richiesta raggiunta",
    "time": "tempo massimo per ricerca",
    "nodes": "numero massimo di nodi",
    "mate": "matto individuato prima dei limiti",
    "engine": "conclusa dal motore prima dei limiti",
    "terminal": "posizione già conclusa (nessuna ricerca)",
}
TERMINAL_LABELS = {
    "checkmate": "Scacco matto", "stalemate": "Stallo", "insufficient_material": "Materiale insufficiente",
    "seventyfive_moves": "Regola delle 75 mosse", "fivefold_repetition": "Quintupla ripetizione",
}
MAX_LINE = 12
CPU_COUNT = os.cpu_count() or 1


class AnalysisInputError(ValueError):
    """Partita o parametri non validi per l'analisi; messaggio in italiano."""


@dataclass(frozen=True)
class AnalysisProfile:
    """Limiti di una ricerca. La ricerca termina al primo limite raggiunto fra profondità, tempo e nodi."""
    key: str = "standard"
    depth: int = 16
    seconds: float = 1.0
    nodes: int | None = None
    multipv: int = 3
    threads: int = 1
    hash_mb: int = 128

    def __post_init__(self):
        if self.key not in PROFILE_LABELS:
            raise AnalysisInputError("Profilo di analisi sconosciuto.")
        if type(self.depth) is not int or not 1 <= self.depth <= 40:
            raise AnalysisInputError("La profondità deve essere compresa tra 1 e 40.")
        if not isinstance(self.seconds, (int, float)) or not .05 <= float(self.seconds) <= 60:
            raise AnalysisInputError("Il tempo per ricerca deve essere compreso tra 0,05 e 60 secondi.")
        if self.nodes is not None and (type(self.nodes) is not int or not 1_000 <= self.nodes <= 10_000_000_000):
            raise AnalysisInputError("Il limite di nodi deve essere compreso tra 1 000 e 10 miliardi.")
        if type(self.multipv) is not int or not 1 <= self.multipv <= 5:
            raise AnalysisInputError("Le varianti MultiPV devono essere da 1 a 5.")
        if type(self.threads) is not int or not 1 <= self.threads <= max(1, CPU_COUNT):
            raise AnalysisInputError(f"I thread devono essere da 1 a {max(1, CPU_COUNT)}.")
        if type(self.hash_mb) is not int or not 16 <= self.hash_mb <= 4096:
            raise AnalysisInputError("La memoria Hash deve essere compresa tra 16 e 4096 MB.")

    @property
    def label(self) -> str:
        return PROFILE_LABELS[self.key]

    def parameters(self) -> dict:
        """Parametri canonici: fanno parte della chiave di compatibilità della cache."""
        return {"depth": self.depth, "seconds": round(float(self.seconds), 3), "nodes": self.nodes,
                "multipv": self.multipv, "threads": self.threads, "hash_mb": self.hash_mb}

    def limit(self) -> uci.Limit:
        return uci.Limit(depth=self.depth, time=float(self.seconds), nodes=self.nodes)

    def describe(self) -> str:
        nodes = "" if self.nodes is None else f" · {self.nodes:,} nodi".replace(",", " ")
        seconds = f"{float(self.seconds):g}".replace(".", ",")
        return (f"{self.label}: profondità {self.depth}, {seconds} s per ricerca{nodes}, MultiPV {self.multipv}, "
                f"{self.threads} thread, Hash {self.hash_mb} MB")

    @classmethod
    def from_parameters(cls, key: str, parameters: dict) -> AnalysisProfile:
        if not isinstance(parameters, dict):
            raise AnalysisInputError("Parametri del profilo non validi.")
        try:
            return cls(key, int(parameters["depth"]), float(parameters["seconds"]),
                       None if parameters.get("nodes") is None else int(parameters["nodes"]),
                       int(parameters["multipv"]), int(parameters["threads"]), int(parameters["hash_mb"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise AnalysisInputError("Parametri del profilo non validi.") from exc


# Valori iniziali (da confermare con il benchmark, vedi docs/analisi/ENGINE_ANALYSIS_PROFILES.md).
PROFILES = {
    "quick": AnalysisProfile("quick", depth=12, seconds=.25, multipv=2, threads=1, hash_mb=64),
    "standard": AnalysisProfile("standard", depth=16, seconds=1.0, multipv=3, threads=min(2, CPU_COUNT), hash_mb=128),
    "deep": AnalysisProfile("deep", depth=20, seconds=3.0, multipv=3, threads=min(4, CPU_COUNT), hash_mb=256),
}


@dataclass(frozen=True)
class EngineIdentity:
    name: str
    sha256: str

    def short(self) -> str:
        return f"{self.name} · {self.sha256[:12]}"


def params_key(identity: EngineIdentity, profile: AnalysisProfile) -> str:
    """Chiave di compatibilità: motore (nome e impronta dell'eseguibile), formato e parametri della ricerca."""
    canonical = json.dumps({"engine": identity.name, "sha256": identity.sha256, "format": ANALYSIS_FORMAT,
                            **profile.parameters()}, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()[:32]


def position_key(board: chess.Board) -> str:
    """Posizione completa più lo storico che conta per le regole: posizioni precedenti dall'ultima mossa
    irreversibile (ripetizioni) e contatore delle 50 mosse. Il numero della mossa non conta."""
    earlier = []
    probe = board.copy()
    while probe.move_stack and probe.halfmove_clock > 0:
        probe.pop()
        earlier.append(probe.epd())
    text = f"{board.epd()}|{board.halfmove_clock}|{'/'.join(sorted(earlier))}"
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def game_hash(initial_fen: str | None, moves) -> str:
    text = f"{initial_fen or chess.STARTING_FEN}|{' '.join(moves)}"
    return hashlib.sha256(text.encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Line:
    """Una variante MultiPV, dalla prospettiva del giocatore al tratto nella posizione analizzata."""
    moves: tuple[str, ...]
    cp: int | None
    mate: int | None
    depth: int
    wdl: tuple[int, int, int] | None = None

    def score(self) -> uci.Score:
        return uci.Mate(self.mate) if self.mate is not None else uci.Cp(self.cp)

    def to_json(self) -> dict:
        return {"moves": list(self.moves), "cp": self.cp, "mate": self.mate, "depth": self.depth,
                "wdl": list(self.wdl) if self.wdl else None}

    @classmethod
    def from_json(cls, data: dict) -> Line:
        wdl = data.get("wdl")
        return cls(tuple(data["moves"]), data.get("cp"), data.get("mate"), int(data.get("depth") or 0),
                   tuple(int(value) for value in wdl) if wdl else None)


@dataclass(frozen=True)
class PositionEval:
    """Risultato grezzo per una posizione. `terminal` vale per le posizioni concluse, senza ricerca."""
    key: str
    fen: str
    lines: tuple[Line, ...] = ()
    terminal: str | None = None
    depth: int = 0
    seldepth: int | None = None
    nodes: int | None = None
    time_ms: int | None = None
    stop_reason: str = "engine"
    cached: bool = field(default=False, compare=False)

    @property
    def turn(self) -> chess.Color:
        return self.fen.split()[1] == "w"

    def best(self) -> Line | None:
        return self.lines[0] if self.lines else None

    def score(self) -> uci.Score | None:
        """Valutazione della posizione per il giocatore al tratto (esatta se la posizione è conclusa)."""
        if self.terminal == "checkmate":
            return uci.Mate(0)
        if self.terminal is not None:
            return uci.Cp(0)
        return self.lines[0].score() if self.lines else None

    def white_score(self) -> uci.Score | None:
        score = self.score()
        if score is None:
            return None
        return score if self.turn == chess.WHITE else -score

    def lines_json(self) -> str:
        return json.dumps([line.to_json() for line in self.lines], separators=(",", ":"))

    @classmethod
    def from_row(cls, row: dict) -> PositionEval:
        lines = tuple(Line.from_json(item) for item in json.loads(row["lines"] or "[]"))
        return cls(row["position_key"], row["fen"], lines, row["terminal"], row["depth"] or 0, row["seldepth"],
                   row["nodes"], row["time_ms"], row["stop_reason"], cached=True)


def terminal_kind(board: chess.Board) -> str | None:
    """Esiti automatici (senza richiesta di patta): la posizione non va cercata."""
    outcome = board.outcome(claim_draw=False)
    if outcome is None:
        return None
    return outcome.termination.name.lower()


def expected_score(score: uci.Score | None) -> float | None:
    """Punteggio atteso (0–1) per il giocatore della prospettiva: logistica Elo dei centipawn.

    I matti non diventano centipawn: un matto favorevole vale 1, uno avverso 0 (limiti della scala).
    """
    if score is None:
        return None
    if score.is_mate():
        return 1.0 if score > uci.Cp(0) else 0.0
    return 1 / (1 + 10 ** (-score.score() / 400))


@dataclass(frozen=True)
class GameInput:
    """Partita da analizzare, ricostruita e verificata con python-chess."""
    game_id: int | None
    initial_fen: str | None
    moves: tuple[str, ...]
    completion: str = "completed"
    result: str = "*"
    white: str = "Bianco"
    black: str = "Nero"

    def boards(self) -> list[chess.Board]:
        """Posizioni 0…N (prima di ogni semimossa e dopo l'ultima), con lo storico completo."""
        try:
            board = chess.Board(self.initial_fen or chess.STARTING_FEN)
        except ValueError as exc:
            raise AnalysisInputError("Posizione iniziale non valida.") from exc
        if board.chess960 or not board.is_valid():
            raise AnalysisInputError("Serve una posizione iniziale valida di scacchi standard.")
        positions = [board.copy()]
        for index, text in enumerate(self.moves, start=1):
            try:
                move = chess.Move.from_uci(text)
            except ValueError as exc:
                raise AnalysisInputError(f"Semimossa {index} non leggibile: {text}.") from exc
            if move not in board.legal_moves:
                raise AnalysisInputError(f"Semimossa {index} illegale ({text}): la partita non è analizzabile.")
            board.push(move)
            positions.append(board.copy())
        return positions

    @property
    def concluded(self) -> bool:
        return self.completion == "completed" and self.result in ("1-0", "0-1", "1/2-1/2")

    def to_json(self) -> dict:
        return asdict(self)
