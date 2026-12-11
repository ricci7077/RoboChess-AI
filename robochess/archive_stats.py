"""Statistiche calcolate dalle partite archiviate, con gli stessi filtri dell'elenco.

Le statistiche competitive usano soltanto le partite concluse con un esito noto per l'utilizzatore
(colore conosciuto). Ogni valore riporta il numero di partite su cui è calcolato.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from .archive_store import ArchiveFilter, ArchiveStore, filter_sql


COMPETITIVE = "g.completion = 'completed' AND g.user_outcome IS NOT NULL"
SMALL_SAMPLE = 10
BASE = "FROM games g LEFT JOIN openings o ON o.id = g.opening_id"


@dataclass(frozen=True)
class Score:
    games: int
    wins: int
    draws: int
    losses: int

    @staticmethod
    def percent(part: int, whole: int) -> float | None:
        return round(100 * part / whole, 1) if whole else None

    @property
    def win_rate(self) -> float | None:
        return self.percent(self.wins, self.games)

    @property
    def draw_rate(self) -> float | None:
        return self.percent(self.draws, self.games)

    @property
    def loss_rate(self) -> float | None:
        return self.percent(self.losses, self.games)

    @property
    def points(self) -> float:
        return self.wins + self.draws / 2

    @property
    def score_rate(self) -> float | None:
        return round(100 * self.points / self.games, 1) if self.games else None

    def as_dict(self) -> dict:
        return {"games": self.games, "wins": self.wins, "draws": self.draws, "losses": self.losses,
                "win_rate": self.win_rate, "draw_rate": self.draw_rate, "loss_rate": self.loss_rate}


def _score(row) -> Score:
    return Score(row["n"] or 0, row["w"] or 0, row["d"] or 0, row["l"] or 0)


SCORE_COLUMNS = (f"sum(CASE WHEN {COMPETITIVE} THEN 1 ELSE 0 END) AS n, "
                 "sum(CASE WHEN g.user_outcome = 'win' AND g.completion = 'completed' THEN 1 ELSE 0 END) AS w, "
                 "sum(CASE WHEN g.user_outcome = 'draw' AND g.completion = 'completed' THEN 1 ELSE 0 END) AS d, "
                 "sum(CASE WHEN g.user_outcome = 'loss' AND g.completion = 'completed' THEN 1 ELSE 0 END) AS l")


class ArchiveStatistics:
    def __init__(self, store: ArchiveStore):
        self.connection = store.connection

    def _where(self, selection: ArchiveFilter, extra: str = "") -> tuple[str, list]:
        where, params = filter_sql(selection)
        if extra:
            where = f"{where} AND {extra}" if where else f"WHERE {extra}"
        return where, params

    def _grouped(self, selection: ArchiveFilter, key: str, *, extra: str = "", order: str = "total DESC",
                 limit: int | None = None) -> list[dict]:
        where, params = self._where(selection, extra)
        sql = (f"SELECT {key} AS key, count(*) AS total, {SCORE_COLUMNS} {BASE} {where} GROUP BY 1 "
               f"ORDER BY {order}" + (" LIMIT ?" if limit else ""))
        rows = self.connection.execute(sql, [*params, limit] if limit else params).fetchall()
        return [{"key": row["key"], "total": row["total"], **_score(row).as_dict()} for row in rows]

    def summary(self, selection: ArchiveFilter = ArchiveFilter()) -> dict:
        where, params = self._where(selection)
        row = self.connection.execute(
            f"SELECT count(*) AS total, {SCORE_COLUMNS}, "
            "sum(CASE WHEN g.completion = 'aborted' THEN 1 ELSE 0 END) AS aborted, "
            "sum(CASE WHEN g.completion IN ('interrupted', 'in_progress') THEN 1 ELSE 0 END) AS unfinished, "
            "sum(CASE WHEN g.completion = 'completed' AND g.user_outcome IS NULL THEN 1 ELSE 0 END) AS no_color, "
            "sum(CASE WHEN g.completion = 'completed' THEN g.ply_count ELSE 0 END) AS plies, "
            f"sum(CASE WHEN g.completion = 'completed' THEN 1 ELSE 0 END) AS completed {BASE} {where}",
            params).fetchone()
        score = _score(row)
        completed = row["completed"] or 0
        return {
            "total": row["total"], "score": score.as_dict(),
            "excluded": {"aborted": row["aborted"] or 0, "unfinished": row["unfinished"] or 0,
                         "unknown_color": row["no_color"] or 0},
            "average_moves": round((row["plies"] or 0) / completed / 2, 1) if completed else None,
            "average_moves_games": completed,
        }

    def by_color(self, selection: ArchiveFilter = ArchiveFilter()) -> dict:
        rows = self._grouped(selection, "g.user_color", extra="g.user_color IS NOT NULL", order="key")
        return {row["key"]: row for row in rows}

    def by_mode(self, selection=ArchiveFilter()):
        return self._grouped(selection, "g.mode")

    def by_platform(self, selection=ArchiveFilter()):
        return self._grouped(selection, "g.platform")

    def by_category(self, selection=ArchiveFilter()):
        return self._grouped(selection, "coalesce(g.time_category, 'unknown')")

    def by_month(self, selection=ArchiveFilter()):
        return self._grouped(selection, "substr(g.sort_date, 1, 7)", order="key")

    def by_year(self, selection=ArchiveFilter()):
        return self._grouped(selection, "substr(g.sort_date, 1, 4)", order="key")

    def openings(self, selection: ArchiveFilter = ArchiveFilter(), *, limit: int = 15) -> list[dict]:
        where, params = self._where(selection, "g.opening_id IS NOT NULL")
        rows = self.connection.execute(
            f"SELECT o.id AS opening_id, o.eco, o.name, o.family, count(*) AS total, {SCORE_COLUMNS}, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'white' THEN 1 ELSE 0 END) AS wn, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'white' AND g.user_outcome = 'win' THEN 1 ELSE 0 END) AS ww, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'white' AND g.user_outcome = 'draw' THEN 1 ELSE 0 END) AS wd, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'black' THEN 1 ELSE 0 END) AS bn, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'black' AND g.user_outcome = 'win' THEN 1 ELSE 0 END) AS bw, "
            f"sum(CASE WHEN {COMPETITIVE} AND g.user_color = 'black' AND g.user_outcome = 'draw' THEN 1 ELSE 0 END) AS bd "
            f"{BASE} {where} GROUP BY o.id ORDER BY total DESC, o.name LIMIT ?", [*params, limit]).fetchall()
        result = []
        for row in rows:
            white = Score(row["wn"], row["ww"], row["wd"], row["wn"] - row["ww"] - row["wd"])
            black = Score(row["bn"], row["bw"], row["bd"], row["bn"] - row["bw"] - row["bd"])
            result.append({"opening_id": row["opening_id"], "eco": row["eco"], "name": row["name"],
                           "family": row["family"], "total": row["total"], **_score(row).as_dict(),
                           "white": white.as_dict(), "black": black.as_dict(),
                           "small_sample": (row["n"] or 0) < SMALL_SAMPLE})
        return result

    def unidentified_openings(self, selection: ArchiveFilter = ArchiveFilter()) -> int:
        where, params = self._where(selection, "g.opening_id IS NULL")
        return self.connection.execute(f"SELECT count(*) {BASE} {where}", params).fetchone()[0]

    def against_stockfish(self, selection=ArchiveFilter()):
        """Risultati contro Stockfish locale per livello di abilità; non è un rating."""
        return self._grouped(selection, "g.engine_skill",
                             extra="g.platform = 'local' AND g.opponent_kind = 'engine'", order="key")

    def against_levels(self, selection=ArchiveFilter()) -> list[dict]:
        """Risultati contro l'avversario Stockfish locale per livello: Elo nativi, sperimentali, forza non limitata,
        difficoltà variabile e abilità 0–20 delle versioni precedenti restano separati. Nessuna stima del rating
        del giocatore viene ricavata da questi risultati."""
        where, params = self._where(selection, "g.platform = 'local' AND g.opponent_kind = 'engine'")
        rows = self.connection.execute(
            "SELECT coalesce(g.engine_strength, CASE WHEN g.engine_skill IS NOT NULL THEN 'skill' END) AS kind, "
            "g.engine_elo AS elo, g.engine_level AS level, "
            "CASE WHEN g.engine_strength IS NULL THEN g.engine_skill END AS skill, g.user_color AS color, "
            f"count(*) AS total, {SCORE_COLUMNS} {BASE} {where} GROUP BY 1, 2, 3, 4, 5", params).fetchall()
        groups: dict[tuple, dict] = {}
        for row in rows:
            key = (row["kind"], row["elo"], row["level"] if row["kind"] != "custom" else None, row["skill"])
            entry = groups.setdefault(key, {"kind": row["kind"], "elo": row["elo"], "level": row["level"],
                                            "skill": row["skill"], "total": 0, "parts": []})
            entry["total"] += row["total"]
            entry["parts"].append((row["color"], _score(row)))
        order = {"experimental": 0, "native": 1, "unlimited": 2, "variable": 3, "skill": 4, None: 5}
        result = []
        for entry in groups.values():
            parts = entry.pop("parts")
            total = Score(*(sum(getattr(score, name) for _, score in parts)
                            for name in ("games", "wins", "draws", "losses")))
            by_color = {color: Score(*(sum(getattr(score, name) for c, score in parts if c == color)
                                       for name in ("games", "wins", "draws", "losses")))
                        for color in ("white", "black")}
            result.append({**entry, **total.as_dict(), "white": by_color["white"].as_dict(),
                           "black": by_color["black"].as_dict()})
        return sorted(result, key=lambda item: (order.get(item["kind"], 5), item["elo"] or 0, item["skill"] or 0,
                                                item["level"] or ""))

    def against_online(self, selection=ArchiveFilter()):
        return self._grouped(selection, "g.platform",
                             extra="g.platform IN ('lichess', 'chesscom') AND g.opponent_kind = 'human'")

    def rating_series(self, selection: ArchiveFilter = ArchiveFilter()) -> list[dict]:
        """Rating forniti dalle piattaforme, separati per piattaforma, account e categoria."""
        where, params = self._where(selection)
        rows = self.connection.execute(
            f"SELECT r.platform, r.username_key, r.category, r.rating, r.rating_diff, r.recorded_at, g.id AS game_id "
            # CROSS JOIN fissa l'ordine: scansione dell'indice delle partite, poi ricerca del rating per partita.
            f"FROM games g CROSS JOIN rating_history r ON r.game_id = g.id LEFT JOIN openings o ON o.id = g.opening_id "
            f"{where} ORDER BY r.platform, r.username_key, r.category, r.recorded_at, g.id", params).fetchall()
        series: dict[tuple, list] = {}
        for row in rows:
            series.setdefault((row["platform"], row["username_key"], row["category"]), []).append(
                (row["recorded_at"], row["rating"], row["rating_diff"], row["game_id"]))
        result = []
        for (platform, account, category), points in series.items():
            ratings = [point[1] for point in points]
            last_diff = points[-1][2]
            result.append({
                "platform": platform, "account": account, "category": category, "points": points,
                "games": len(points), "first": ratings[0], "last": ratings[-1],
                "last_after": ratings[-1] + last_diff if last_diff is not None else None,
                "change": ratings[-1] - ratings[0], "max": max(ratings), "min": min(ratings),
                "from": points[0][0], "to": points[-1][0], "origin": "Rating riportati nelle partite",
            })
        return sorted(result, key=lambda item: (-item["games"], item["platform"], item["category"]))

    def recent_results(self, selection: ArchiveFilter = ArchiveFilter(), limit: int = 10) -> list[str]:
        where, params = self._where(selection, COMPETITIVE)
        return [row[0] for row in self.connection.execute(
            f"SELECT g.user_outcome {BASE} {where} ORDER BY g.sort_date DESC, g.id DESC LIMIT ?", [*params, limit])]

    def analysis_overview(self, selection: ArchiveFilter = ArchiveFilter()) -> list[dict]:
        """Precisione RoboChess media del profilo sulle partite con analisi completata, separata per profilo di
        analisi e versione della formula: valori ottenuti con parametri o formule diversi non si mescolano."""
        where, params = self._where(selection, "r.status = 'completed'")
        rows = self.connection.execute(
            f"SELECT r.profile, r.accuracy_version, r.summary, g.user_color {BASE} "
            f"JOIN analysis_runs r ON r.game_id = g.id {where}", params).fetchall()
        groups: dict[tuple[str, str], dict] = {}
        for profile, version, summary, color in rows:
            group = groups.setdefault((profile, version), {"profile": profile, "version": version, "games": 0,
                                                           "values": []})
            group["games"] += 1
            if color in ("white", "black"):
                value = json.loads(summary or "{}").get("sides", {}).get(color, {}).get("accuracy")
                if value is not None:
                    group["values"].append(value)
        return [{"profile": group["profile"], "version": group["version"], "games": group["games"],
                 "user_games": len(group["values"]),
                 "user_accuracy": sum(group["values"]) / len(group["values"]) if group["values"] else None}
                for group in sorted(groups.values(), key=lambda item: (-item["games"], item["profile"]))]

    def report(self, selection: ArchiveFilter = ArchiveFilter()) -> dict:
        """Tutte le statistiche di una schermata in una sola lettura coerente."""
        self.connection.execute("BEGIN")
        try:
            return {
                "summary": self.summary(selection), "colors": self.by_color(selection),
                "modes": self.by_mode(selection), "platforms": self.by_platform(selection),
                "categories": self.by_category(selection), "months": self.by_month(selection),
                "years": self.by_year(selection), "openings": self.openings(selection),
                "unidentified": self.unidentified_openings(selection),
                "stockfish": self.against_stockfish(selection), "levels": self.against_levels(selection),
                "online": self.against_online(selection),
                "ratings": self.rating_series(selection), "recent": self.recent_results(selection),
                "analysis": self.analysis_overview(selection),
            }
        finally:
            self.connection.execute("COMMIT")


def spoken_summary(report: dict, label: str = "") -> str:
    """Riepilogo essenziale da leggere con l'assistente vocale."""
    summary = report["summary"]
    score = summary["score"]
    if not summary["total"]:
        return "L’archivio non contiene partite con questi filtri."
    text = f"{label + '. ' if label else ''}Partite archiviate: {summary['total']}. "
    if score["games"]:
        text += (f"Su {score['games']} partite con esito valido: {score['wins']} vittorie, {score['draws']} patte "
                 f"e {score['losses']} sconfitte, pari al {score['win_rate']:.0f} per cento di vittorie.")
    else:
        text += "Nessuna partita conclusa ha un esito attribuibile al profilo."
    return text.replace(".0 ", " ")
