"""Modello delle partite archiviate: validazione, normalizzazione dei metadati e impronta per i duplicati.

Nessun dato viene inventato: i campi non forniti restano `None` e gli stati sono espliciti.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import hashlib
from io import StringIO
import re
import uuid

import chess
import chess.pgn


RESULTS = ("1-0", "0-1", "1/2-1/2", "*")
COMPLETIONS = ("completed", "interrupted", "aborted", "in_progress")
MODES = ("digital", "simulation", "physical", "online", "online_physical", "imported")
PLATFORMS = ("local", "lichess", "chesscom", "other")
CATEGORIES = ("ultrabullet", "bullet", "blitz", "rapid", "classical", "correspondence", "daily", "untimed")

MODE_LABELS = {
    "digital": "Digitale", "simulation": "Simulazione robotica", "physical": "Scacchiera fisica",
    "online": "Online", "online_physical": "Online · scacchiera fisica", "imported": "Importata",
}
PLATFORM_LABELS = {"local": "RoboChess", "lichess": "Lichess", "chesscom": "Chess.com", "other": "PGN"}
CATEGORY_LABELS = {
    "ultrabullet": "UltraBullet", "bullet": "Bullet", "blitz": "Blitz", "rapid": "Rapid",
    "classical": "Classical", "correspondence": "Corrispondenza", "daily": "Daily",
    "untimed": "Senza orologio",
}
COMPLETION_LABELS = {"completed": "Conclusa", "interrupted": "Interrotta", "aborted": "Annullata",
                     "in_progress": "In corso"}
OUTCOME_LABELS = {"win": "Vittoria", "draw": "Patta", "loss": "Sconfitta", None: "—"}
COLOR_LABELS = {"white": "Bianco", "black": "Nero", None: "—"}
MAX_PLIES = 1200
MAX_PGN_CHARS = 400_000


class RecordError(ValueError):
    """Partita non archiviabile (mosse illegali, variante non supportata, dati incoerenti)."""


@dataclass
class GameRecord:
    platform: str
    source: str
    mode: str
    white_name: str
    black_name: str
    result: str
    completion: str
    initial_fen: str | None
    moves_uci: tuple[str, ...]
    pgn: str
    final_fen: str = ""
    uid: str = field(default_factory=lambda: uuid.uuid4().hex)
    platform_game_id: str | None = None
    source_ref: str | None = None
    profile_id: int | None = None
    user_color: str | None = None
    opponent_kind: str | None = None
    white_rating: int | None = None
    black_rating: int | None = None
    white_rating_diff: int | None = None
    black_rating_diff: int | None = None
    white_provisional: bool | None = None
    black_provisional: bool | None = None
    termination: str | None = None
    rated: bool | None = None
    time_initial_s: int | None = None
    time_increment_s: int | None = None
    time_control: str | None = None
    time_category: str | None = None
    started_at: str | None = None
    ended_at: str | None = None
    opening_eco: str | None = None
    opening_name: str | None = None
    opening_source: str | None = None
    opening_ply: int | None = None
    site_url: str | None = None
    engine_name: str | None = None
    engine_skill: int | None = None
    # 0.4.9: livello dell'avversario Stockfish (mai il rating del giocatore) e configurazione del banco simulato.
    engine_level: str | None = None
    engine_elo: int | None = None
    engine_strength: str | None = None
    robot_configuration: str | None = None
    notes: str = ""
    extra: dict = field(default_factory=dict)
    # Account della piattaforma corrispondenti ai due colori, per l'associazione al profilo.
    white_account: str | None = None
    black_account: str | None = None

    @property
    def ply_count(self) -> int:
        return len(self.moves_uci)

    @property
    def user_outcome(self) -> str | None:
        return user_outcome(self.result, self.user_color, self.completion)

    @property
    def fingerprint(self) -> str:
        return fingerprint(self)

    def with_changes(self, **changes) -> GameRecord:
        return replace(self, **changes)


def user_outcome(result: str, color: str | None, completion: str = "completed") -> str | None:
    """Esito dal punto di vista dell'utilizzatore; `None` se il colore è ignoto o la partita non è conclusa."""
    if completion != "completed" or color not in ("white", "black") or result not in ("1-0", "0-1", "1/2-1/2"):
        return None
    if result == "1/2-1/2":
        return "draw"
    return "win" if (result == "1-0") == (color == "white") else "loss"


def time_category(initial_s: int | None, increment_s: int | None) -> str | None:
    """Categoria con la stima di Lichess: tempo iniziale + 40 × incremento."""
    if initial_s is None:
        return None
    if initial_s == 0 and not increment_s:
        return "untimed"
    estimate = initial_s + 40 * (increment_s or 0)
    if estimate < 30:
        return "ultrabullet"
    if estimate < 180:
        return "bullet"
    if estimate < 480:
        return "blitz"
    if estimate < 1500:
        return "rapid"
    return "classical"


def parse_time_control(value: str | None) -> tuple[int | None, int | None, str | None]:
    """Legge un TimeControl PGN («600+5», «180», «1/259200», «-»): tempo, incremento, categoria."""
    if not value or value in ("-", "?"):
        return None, None, None
    value = value.strip()
    if match := re.fullmatch(r"(\d{1,6})(?:\+(\d{1,4}))?", value):
        initial, increment = int(match[1]), int(match[2] or 0)
        return initial, increment, time_category(initial, increment)
    if re.fullmatch(r"1/\d{1,8}", value):
        return None, None, "daily"
    return None, None, None


def normalize_name(value: str | None) -> str:
    value = " ".join(str(value or "").split())
    return value[:80] if value else "?"


def name_key(value: str) -> str:
    return " ".join(value.split()).casefold()


def fingerprint(record: GameRecord) -> str:
    """Impronta della partita e dei metadati che la distinguono. Due partite diverse possono avere le stesse
    mosse: data, ora, giocatori, evento e risultato fanno parte dell'impronta."""
    parts = (
        record.initial_fen or chess.STARTING_FEN,
        " ".join(record.moves_uci),
        record.result,
        name_key(record.white_name),
        name_key(record.black_name),
        record.started_at or "",
        record.ended_at or "",
        str(record.extra.get("Event", "")),
        str(record.extra.get("Round", "")),
    )
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def replay(initial_fen: str | None, moves) -> chess.Board:
    """Ricostruisce la posizione verificando ogni mossa con python-chess."""
    try:
        board = chess.Board(initial_fen or chess.STARTING_FEN)
    except ValueError as exc:
        raise RecordError(f"Posizione iniziale FEN non valida: {exc}") from exc
    if not board.is_valid() or board.chess960:
        raise RecordError("Posizione iniziale non valida per gli scacchi standard.")
    if len(moves) > MAX_PLIES:
        raise RecordError(f"Partita troppo lunga (oltre {MAX_PLIES} semimosse).")
    for index, uci in enumerate(moves):
        try:
            move = chess.Move.from_uci(uci)
        except (ValueError, TypeError) as exc:
            raise RecordError(f"Mossa {index + 1} non valida: {uci!r}.") from exc
        if move not in board.legal_moves:
            raise RecordError(f"Mossa {index + 1} illegale: {uci}.")
        board.push(move)
    return board


def pgn_from_moves(initial_fen: str | None, moves, headers: dict[str, str]) -> str:
    board = replay(initial_fen, moves)
    game = chess.pgn.Game.from_board(board)
    for key, value in headers.items():
        if value is not None:
            game.headers[key] = str(value)
    return str(game) + "\n"


def iso_utc(timestamp_ms: int | float | None) -> str | None:
    if timestamp_ms is None:
        return None
    try:
        moment = datetime.fromtimestamp(float(timestamp_ms) / 1000, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def pgn_datetime(date: str | None, time: str | None = None) -> str | None:
    """«2024.01.05» e «12:34:56» → «2024-01-05T12:34:56Z»; date parziali o sconosciute → None o solo il giorno."""
    if not date or not (match := re.fullmatch(r"(\d{4})\.(\d{2})\.(\d{2})", date.strip())):
        return None
    year, month, day = map(int, match.groups())
    try:
        datetime(year, month, day)
    except ValueError:
        return None
    day_text = f"{year:04d}-{month:02d}-{day:02d}"
    if time and (clock := re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})", time.strip())):
        hour, minute, second = map(int, clock.groups())
        if hour < 24 and minute < 60 and second < 60:
            return f"{day_text}T{hour:02d}:{minute:02d}:{second:02d}Z"
    return day_text


def pgn_date(iso: str | None) -> str:
    return iso[:10].replace("-", ".") if iso else "????.??.??"


SITE_PATTERNS = (
    ("lichess", re.compile(r"^https?://(?:www\.)?lichess\.org/([A-Za-z0-9]{8})(?:[A-Za-z0-9]{4})?(?:/(?:white|black))?/?$")),
    ("chesscom", re.compile(r"^https?://(?:www\.)?chess\.com/game/(live|daily)/(\d{1,15})/?$")),
)


def platform_identity(url: str | None) -> tuple[str, str] | None:
    """Riconosce un collegamento a una partita Lichess o Chess.com."""
    if not url:
        return None
    url = url.strip()
    for platform, pattern in SITE_PATTERNS:
        if match := pattern.match(url):
            return (platform, match[1]) if platform == "lichess" else (platform, f"{match[1]}/{match[2]}")
    return None


def side_of(username: str | None, white: str | None, black: str | None) -> str | None:
    """Colore dell'account indicato; `None` se assente o ambiguo."""
    if not username:
        return None
    key = username.casefold()
    sides = [color for color, name in (("white", white), ("black", black)) if name and name.casefold() == key]
    return sides[0] if len(sides) == 1 else None


def board_after(record: GameRecord, ply: int | None = None) -> chess.Board:
    moves = record.moves_uci if ply is None else record.moves_uci[:max(0, ply)]
    return replay(record.initial_fen, moves)


SKIPPED = object()


def read_pgn_games(text: str, skip=None):
    """Itera le partite di un testo PGN (anche multiplo), senza interrompersi sugli errori.

    `skip(indice)` vero: la partita viene saltata senza analizzarla e restituita come `SKIPPED`.
    """
    stream = StringIO(text)
    index = 0
    while True:
        offset = stream.tell()
        try:
            if skip is not None and skip(index):
                if not chess.pgn.skip_game(stream):
                    return
                yield SKIPPED, None
                index += 1
                continue
            game = chess.pgn.read_game(stream)
        except (ValueError, UnicodeDecodeError) as exc:
            yield None, f"PGN illeggibile vicino al carattere {offset}: {exc}"
            return
        if game is None:
            return
        yield game, None
        index += 1
