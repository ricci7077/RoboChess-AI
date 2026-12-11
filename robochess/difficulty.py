"""Livelli dell'avversario Stockfish con forza obiettivo in Elo.

Tre famiglie, sempre distinte nell'interfaccia e nell'archivio:

- **native**: forza limitata da Stockfish con `UCI_LimitStrength` e `UCI_Elo`, nell'intervallo dichiarato
  dall'eseguibile (Stockfish 19: 1320–3190, scala CCRL Blitz secondo il sorgente del motore);
- **experimental**: obiettivi sotto il minimo del motore (800, 1000, 1200 e i valori personalizzati inferiori).
  RoboChess chiede a Stockfish più varianti e sceglie fra quelle entro una perdita massima, con probabilità che
  crescono con il livello. È una riduzione controllata, **non calibrata**: l'Elo è solo indicativo;
- **unlimited**: nessuna limitazione (`UCI_LimitStrength` disattivato, `Skill Level` 20): nessun Elo dichiarato.

`skill` descrive le partite e le preferenze precedenti, giocate con il solo `Skill Level` 0–20: nessun Elo viene
attribuito a quei livelli.
"""
from __future__ import annotations

from dataclasses import dataclass
import random

import chess


class DifficultyError(ValueError):
    """Livello o valore Elo non valido per il motore disponibile."""


NATIVE = "native"
EXPERIMENTAL = "experimental"
UNLIMITED = "unlimited"
SKILL = "skill"
KINDS = (NATIVE, EXPERIMENTAL, UNLIMITED, SKILL)
KIND_LABELS = {NATIVE: "Elo nativo di Stockfish", EXPERIMENTAL: "Elo indicativo · sperimentale",
               UNLIMITED: "Forza non limitata", SKILL: "Abilità 0–20 · senza Elo"}

# Intervallo atteso per Stockfish 19; quello effettivo si legge sempre dalle opzioni UCI del motore.
EXPECTED_ELO_RANGE = (1320, 3190)
EXPERIMENTAL_MIN_ELO = 800
CUSTOM = "custom"
MAXIMUM = "maximum"
LEGACY = "legacy"
DEFAULT_LEVEL = "intermediate"

# Parametri di gioco dell'avversario: un processo, valori predefiniti di Stockfish registrati nell'archivio.
GAME_THREADS = 1
GAME_HASH_MB = 16


@dataclass(frozen=True)
class Level:
    key: str
    name: str
    elo: int | None
    kind: str


LEVELS = (
    Level("first_steps", "Primi passi", 800, EXPERIMENTAL),
    Level("beginner", "Principiante", 1000, EXPERIMENTAL),
    Level("advanced_beginner", "Principiante avanzato", 1200, EXPERIMENTAL),
    Level("casual", "Giocatore occasionale", 1400, NATIVE),
    Level("intermediate", "Intermedio", 1600, NATIVE),
    Level("upper_intermediate", "Intermedio avanzato", 1800, NATIVE),
    Level("expert", "Esperto", 2000, NATIVE),
    Level("advanced", "Avanzato", 2200, NATIVE),
    Level("strong", "Molto avanzato", 2400, NATIVE),
    Level("master", "Maestro", 2600, NATIVE),
    Level("grandmaster", "Grande maestro", 2800, NATIVE),
    Level("super", "Super esperto", 3190, NATIVE),
    Level(MAXIMUM, "Stockfish al massimo", None, UNLIMITED),
    Level(CUSTOM, "Personalizzato", None, CUSTOM),
)
LEVEL_BY_KEY = {level.key: level for level in LEVELS}


@dataclass(frozen=True)
class EngineCaps:
    """Opzioni di forza dichiarate dall'eseguibile UCI."""
    name: str = "Stockfish"
    elo_range: tuple[int, int] | None = EXPECTED_ELO_RANGE
    skill: bool = True
    multipv: bool = True
    verified: bool = False

    @property
    def elo_min(self) -> int | None:
        return self.elo_range[0] if self.elo_range else None

    @property
    def elo_max(self) -> int | None:
        return self.elo_range[1] if self.elo_range else None

    @classmethod
    def from_options(cls, name: str, options) -> EngineCaps:
        elo = options.get("UCI_Elo")
        limited = "UCI_LimitStrength" in options and elo is not None and elo.min is not None and elo.max is not None
        return cls(name=name or "Stockfish", elo_range=(int(elo.min), int(elo.max)) if limited else None,
                   skill="Skill Level" in options, multipv="MultiPV" in options, verified=True)


@dataclass(frozen=True)
class Strength:
    """Forza effettivamente richiesta al motore per una partita."""
    level: str
    name: str
    elo: int | None
    kind: str
    skill: int | None = None

    def __post_init__(self):
        if self.kind not in KINDS:
            raise DifficultyError("Tipo di limitazione della forza sconosciuto.")
        if self.kind in (NATIVE, EXPERIMENTAL) and (type(self.elo) is not int or self.elo < EXPERIMENTAL_MIN_ELO):
            raise DifficultyError("Elo obiettivo non valido.")
        if self.kind == SKILL and (type(self.skill) is not int or not 0 <= self.skill <= 20):
            raise DifficultyError("Abilità Stockfish non valida.")

    @property
    def elo_text(self) -> str:
        if self.kind == NATIVE:
            return f"{self.elo} Elo"
        if self.kind == EXPERIMENTAL:
            return f"circa {self.elo} Elo · indicativo, sperimentale"
        if self.kind == UNLIMITED:
            return "Forza non limitata"
        return "nessun Elo associato"

    @property
    def label(self) -> str:
        if self.kind == SKILL:
            return f"Abilità {self.skill}/20 (impostazione precedente)"
        if self.kind == UNLIMITED:
            return f"{self.name} — Forza non limitata"
        return f"{self.name} — {self.elo_text}"

    @property
    def short(self) -> str:
        if self.kind == EXPERIMENTAL:
            return f"{self.name} — ~{self.elo} Elo (sperimentale)"
        if self.kind == NATIVE:
            return f"{self.name} — {self.elo} Elo"
        return self.label

    def to_settings(self) -> dict:
        return {"level": self.level, "name": self.name, "elo": self.elo, "kind": self.kind, "skill": self.skill}

    @classmethod
    def from_settings(cls, value) -> Strength | None:
        """Ricostruisce la forza salvata in una partita; None se assente (partite precedenti alla 0.4.9)."""
        if value is None:
            return None
        if not isinstance(value, dict):
            raise DifficultyError("Difficoltà salvata non valida.")
        try:
            return cls(level=str(value["level"]), name=str(value["name"]), elo=value.get("elo"),
                       kind=value["kind"], skill=value.get("skill"))
        except (KeyError, TypeError) as exc:
            raise DifficultyError(f"Difficoltà salvata non valida: {exc}") from exc

    @classmethod
    def legacy(cls, skill: int) -> Strength:
        """Livello 0–20 delle versioni precedenti. Il 20 coincide con la forza non limitata."""
        if type(skill) is not int or not 0 <= skill <= 20:
            raise DifficultyError("La difficoltà deve essere compresa tra 0 e 20.")
        if skill == 20:
            return resolve(MAXIMUM)
        return cls(LEGACY, f"Abilità {skill}/20", None, SKILL, skill)


def kind_for_elo(elo: int, caps: EngineCaps) -> str:
    if caps.elo_range and caps.elo_min <= elo <= caps.elo_max:
        return NATIVE
    if elo < (caps.elo_min or EXPECTED_ELO_RANGE[0]):
        return EXPERIMENTAL
    if caps.elo_range is None:
        raise DifficultyError("Il motore non dichiara UCI_Elo e UCI_LimitStrength: Elo nativo non disponibile.")
    raise DifficultyError(f"{elo} Elo supera il massimo del motore ({caps.elo_max}).")


def custom_range(caps: EngineCaps) -> tuple[int, int]:
    """Intervallo del selettore personalizzato: dal minimo sperimentale al massimo nativo del motore."""
    return EXPERIMENTAL_MIN_ELO, caps.elo_max or EXPECTED_ELO_RANGE[1]


def available(level: Level, caps: EngineCaps) -> tuple[bool, str]:
    """Indica se il livello è giocabile con il motore e, in caso contrario, perché."""
    if level.kind == NATIVE:
        if caps.elo_range is None:
            return False, "Il motore non dichiara UCI_Elo e UCI_LimitStrength."
        if not caps.elo_min <= level.elo <= caps.elo_max:
            return False, f"Fuori dall'intervallo del motore ({caps.elo_min}–{caps.elo_max})."
    if level.kind == EXPERIMENTAL and not caps.multipv:
        return False, "Il motore non dichiara MultiPV: livelli sperimentali non disponibili."
    return True, ""


def resolve(level_key: str, custom_elo: int | None = None, caps: EngineCaps = EngineCaps()) -> Strength:
    """Forza per un livello dell'elenco o un Elo personalizzato. Un valore non valido è rifiutato, mai sostituito."""
    level = LEVEL_BY_KEY.get(level_key)
    if level is None:
        raise DifficultyError("Livello dell'avversario sconosciuto.")
    if level.kind == UNLIMITED:
        return Strength(level.key, level.name, None, UNLIMITED)
    if level.kind == CUSTOM:
        if type(custom_elo) is not int:
            raise DifficultyError("Inserisci un valore Elo intero.")
        low, high = custom_range(caps)
        if not low <= custom_elo <= high:
            raise DifficultyError(f"L'Elo personalizzato deve essere compreso fra {low} e {high}.")
        kind = kind_for_elo(custom_elo, caps)
        if kind == EXPERIMENTAL and not caps.multipv:
            raise DifficultyError("Il motore non dichiara MultiPV: livelli sperimentali non disponibili.")
        return Strength(CUSTOM, "Personalizzato", custom_elo, kind)
    ok, reason = available(level, caps)
    if not ok:
        raise DifficultyError(f"{level.name}: {reason}")
    return Strength(level.key, level.name, level.elo, level.kind)


# ---------------------------------------------------------------------------------------------------------------
# Riduzione sperimentale sotto il minimo nativo
# ---------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ExperimentalPlan:
    multipv: int          # varianti richieste a Stockfish
    depth: int            # profondità massima della ricerca
    loss_cap_cp: int      # perdita massima ammessa rispetto alla mossa migliore
    best_probability: float  # probabilità di giocare comunque la mossa migliore


# Ancore della riduzione: i valori intermedi si interpolano linearmente. Più il livello è basso, più varianti,
# ricerca meno profonda, perdita ammessa maggiore e minore probabilità di scegliere la mossa migliore.
ANCHORS = (
    (800, ExperimentalPlan(8, 4, 400, .25)),
    (1000, ExperimentalPlan(6, 6, 250, .40)),
    (1200, ExperimentalPlan(5, 8, 150, .55)),
    (1320, ExperimentalPlan(4, 10, 100, .65)),
)
MATE_CP = 10_000


def experimental_plan(elo: int) -> ExperimentalPlan:
    if type(elo) is not int or elo < ANCHORS[0][0]:
        raise DifficultyError("Elo sperimentale non valido.")
    if elo >= ANCHORS[-1][0]:
        return ANCHORS[-1][1]
    for (low, a), (high, b) in zip(ANCHORS, ANCHORS[1:]):
        if low <= elo <= high:
            t = (elo - low) / (high - low)
            return ExperimentalPlan(round(a.multipv + (b.multipv - a.multipv) * t),
                                    round(a.depth + (b.depth - a.depth) * t),
                                    round(a.loss_cap_cp + (b.loss_cap_cp - a.loss_cap_cp) * t),
                                    a.best_probability + (b.best_probability - a.best_probability) * t)
    raise DifficultyError("Elo sperimentale non valido.")


def candidate_scores(board: chess.Board, infos) -> list[tuple[chess.Move, int]]:
    """Mosse legali e valutazioni dal punto di vista di chi muove, dalle varianti di Stockfish."""
    seen: dict[chess.Move, int] = {}
    for info in infos:
        pv, score = info.get("pv"), info.get("score")
        if not pv or score is None or pv[0] not in board.legal_moves or pv[0] in seen:
            continue
        seen[pv[0]] = score.pov(board.turn).score(mate_score=MATE_CP)
    return sorted(seen.items(), key=lambda item: item[1], reverse=True)


def choose_experimental(board: chess.Board, infos, elo: int, rng: random.Random) -> chess.Move:
    """Sceglie una mossa legale fra le varianti, entro la perdita ammessa per il livello."""
    plan = experimental_plan(elo)
    candidates = candidate_scores(board, infos)
    if not candidates:
        raise DifficultyError("Stockfish non ha restituito varianti legali.")
    best_move, best = candidates[0]
    alternatives = [(move, best - score) for move, score in candidates[1:] if best - score <= plan.loss_cap_cp]
    if not alternatives or rng.random() < plan.best_probability:
        return best_move
    weights = [1. / (1. + loss / 100.) for _, loss in alternatives]
    return rng.choices([move for move, _ in alternatives], weights=weights)[0]


def search_settings(strength: Strength) -> dict:
    """Parametri registrati nell'archivio insieme alla partita."""
    data = {"threads": GAME_THREADS, "hash_mb": GAME_HASH_MB}
    if strength.kind == EXPERIMENTAL:
        plan = experimental_plan(strength.elo)
        data.update(multipv=plan.multipv, depth=plan.depth, loss_cap_cp=plan.loss_cap_cp,
                    best_probability=round(plan.best_probability, 3))
    elif strength.kind == NATIVE:
        data.update(uci_limit_strength=True, uci_elo=strength.elo)
    elif strength.kind == UNLIMITED:
        data.update(uci_limit_strength=False, skill_level=20)
    else:
        data.update(skill_level=strength.skill)
    return data


def full_strength_options(options) -> dict:
    """Opzioni che garantiscono la forza non limitata ad Allenatore e analisi, se il motore le dichiara.
    La difficoltà della partita non passa mai a questi processi; questa è una garanzia esplicita in più."""
    chosen = {}
    if "UCI_LimitStrength" in options:
        chosen["UCI_LimitStrength"] = False
    if "Skill Level" in options:
        chosen["Skill Level"] = 20
    return chosen


def archived_opponent_text(row: dict) -> str | None:
    """Descrizione dell'avversario Stockfish di una partita archiviata. L'Elo è quello obiettivo dell'avversario,
    mai il rating del giocatore."""
    kind = row.get("engine_strength")
    engine = row.get("engine_name") or "Stockfish"
    level = LEVEL_BY_KEY.get(row.get("engine_level") or "")
    name = level.name if level and level.kind != CUSTOM else "Personalizzato"
    if kind == "variable":
        return f"{engine} · difficoltà variabile (più livelli nella partita, nessun Elo unico)"
    if kind == NATIVE:
        return f"{engine} · {name} — {row.get('engine_elo')} Elo obiettivo dell'avversario (non un tuo rating)"
    if kind == EXPERIMENTAL:
        return f"{engine} · {name} — circa {row.get('engine_elo')} Elo, indicativo e sperimentale"
    if kind == UNLIMITED:
        return f"{engine} · forza non limitata"
    if row.get("engine_skill") is not None:
        return f"{engine}: abilità {row['engine_skill']}/20 (livello, non un rating)"
    return None


def level_statistics_label(entry: dict) -> tuple[str, str]:
    """Nome del livello e tipo di limitazione per una riga delle statistiche."""
    kind, elo = entry.get("kind"), entry.get("elo")
    level = LEVEL_BY_KEY.get(entry.get("level") or "")
    name = level.name if level and level.kind not in (CUSTOM, UNLIMITED) else "Personalizzato"
    if kind == NATIVE:
        return f"{name} — {elo} Elo", KIND_LABELS[NATIVE]
    if kind == EXPERIMENTAL:
        return f"{name} — ~{elo} Elo", KIND_LABELS[EXPERIMENTAL]
    if kind == UNLIMITED:
        return "Stockfish al massimo", KIND_LABELS[UNLIMITED]
    if kind == "variable":
        return "Difficoltà variabile", "Più livelli nella partita"
    if kind == SKILL and entry.get("skill") is not None:
        return f"Abilità {entry['skill']}/20", "Versioni precedenti · senza Elo"
    return "Non indicato", "—"
