"""Configurazione di una nuova partita locale: modalità, avversario, colore, tempo e Allenatore.

Due categorie principali: **Senza robot** (scacchiera digitale oppure scacchiera fisica assistita dalla webcam)
e **Con robot** (simulazione del braccio in una delle quattro configurazioni). Il robot reale resta escluso.
Le preferenze si leggono in modo tollerante: un valore obsoleto o non valido torna al predefinito, con una nota.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from .difficulty import DEFAULT_LEVEL, LEGACY, LEVEL_BY_KEY, MAXIMUM

DIGITAL = "digital"
PHYSICAL = "physical"
ROBOT = "robot"
MODES = (DIGITAL, PHYSICAL, ROBOT)
MODE_TITLES = {
    DIGITAL: "Senza robot · Scacchiera digitale",
    PHYSICAL: "Senza robot · Scacchiera fisica con webcam",
    ROBOT: "Con robot · Simulazione robotica",
}
# Testo breve mostrato durante la partita.
MODE_STATUS = {
    DIGITAL: "Modalità digitale — Senza robot",
    PHYSICAL: "Scacchiera fisica assistita — Senza robot",
    ROBOT: "Simulazione robotica — Con robot (virtuale)",
}

WHITE, BLACK, RANDOM = "white", "black", "random"
COLORS = (WHITE, BLACK, RANDOM)
COLOR_LABELS = {WHITE: "♔  Bianco", BLACK: "♚  Nero", RANDOM: "⚄  Casuale"}

# (etichetta, minuti, incremento in secondi); None indica il tempo personalizzato.
TIME_CONTROLS = (
    ("Senza limite di tempo", 0, 0),
    ("3 minuti", 3, 0),
    ("5 minuti", 5, 0),
    ("10 minuti", 10, 0),
    ("15 minuti", 15, 0),
    ("15 minuti + 10 secondi", 15, 10),
    ("30 minuti", 30, 0),
    ("60 minuti", 60, 0),
    ("Personalizzato", None, None),
)
MAX_MINUTES = 180
MAX_INCREMENT = 60


@dataclass(frozen=True)
class GameConfig:
    mode: str = DIGITAL
    configuration: str = "DESKTOP"
    level: str = DEFAULT_LEVEL
    custom_elo: int = 1500
    legacy_skill: int | None = None
    color: str = WHITE
    minutes: int = 0
    increment: int = 0
    coach: bool = False

    def validate(self) -> GameConfig:
        if self.mode not in MODES:
            raise ValueError("Modalità di gioco sconosciuta.")
        if self.color not in COLORS:
            raise ValueError("Colore sconosciuto.")
        if type(self.minutes) is not int or not 0 <= self.minutes <= MAX_MINUTES:
            raise ValueError(f"Il tempo per giocatore deve essere compreso fra 0 e {MAX_MINUTES} minuti.")
        if type(self.increment) is not int or not 0 <= self.increment <= MAX_INCREMENT:
            raise ValueError(f"L'incremento deve essere compreso fra 0 e {MAX_INCREMENT} secondi.")
        if self.increment and not self.minutes:
            raise ValueError("L'incremento richiede un tempo di partita.")
        if self.level != LEGACY and self.level not in LEVEL_BY_KEY:
            raise ValueError("Livello dell'avversario sconosciuto.")
        if self.level == LEGACY and (type(self.legacy_skill) is not int or not 0 <= self.legacy_skill <= 19):
            raise ValueError("Abilità precedente non valida.")
        if type(self.custom_elo) is not int:
            raise ValueError("Elo personalizzato non valido.")
        return self

    @property
    def time_label(self) -> str:
        if not self.minutes:
            return "Senza limite di tempo"
        return f"{self.minutes} min" + (f" + {self.increment} s" if self.increment else "")

    def to_preferences(self) -> dict:
        return asdict(self)

    @classmethod
    def from_preferences(cls, value: dict) -> tuple[GameConfig, list[str]]:
        """Legge le preferenze, comprese quelle delle versioni precedenti. Restituisce anche le note sui valori
        scartati. Una nuova installazione parte da «Senza robot · digitale»."""
        notes: list[str] = []
        config = cls()
        if not isinstance(value, dict):
            return config, notes
        saved = value.get("new_game")
        if saved is None:
            # Preferenze precedenti alla 0.4.9: si conservano le scelte esistenti senza inventare un Elo.
            legacy = {}
            if type(value.get("digital")) is bool:
                legacy["mode"] = DIGITAL if value["digital"] else ROBOT
            if value.get("mode") in (0, 1):
                legacy["color"] = (WHITE, BLACK)[value["mode"]]
            if type(value.get("minutes")) is int and 0 <= value["minutes"] <= MAX_MINUTES:
                legacy["minutes"] = value["minutes"]
            skill = value.get("skill")
            if type(skill) is int and 0 <= skill <= 19:
                legacy.update(level=LEGACY, legacy_skill=skill)
            elif skill == 20:
                legacy["level"] = MAXIMUM
            saved = legacy
        if not isinstance(saved, dict):
            notes.append("Preferenze della nuova partita non valide: valori predefiniti.")
            return config, notes
        for name in ("mode", "configuration", "legacy_skill", "level", "custom_elo", "color", "minutes",
                     "increment", "coach"):
            if name not in saved:
                continue
            trial = replace(config, **{name: saved[name]})
            try:
                trial.validate()
            except (ValueError, TypeError):
                if name != "legacy_skill":
                    notes.append(f"Valore non valido per «{name}» ignorato.")
                continue
            config = trial
        if type(config.coach) is not bool:
            config = replace(config, coach=False)
        if config.level == LEGACY and config.legacy_skill is None:
            config = replace(config, level=DEFAULT_LEVEL)
        return config, notes


def human_color(choice: str, chooser=None):
    """Colore del giocatore; `chooser` (per esempio `random.choice`) decide il colore casuale."""
    import chess
    import random

    if choice == WHITE:
        return chess.WHITE
    if choice == BLACK:
        return chess.BLACK
    return (chooser or random.choice)((chess.WHITE, chess.BLACK))

