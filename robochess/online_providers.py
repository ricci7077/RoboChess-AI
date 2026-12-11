"""Client delle API ufficiali per Lichess.org e Chess.com."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import re
from time import monotonic
from urllib.parse import urlencode, urlsplit

from .online import OnlineError, Provider, game_id, read_history, username_part
from .online_http import Response


LICHESS_ORIGIN = "https://lichess.org"
CHESS_COM_ORIGIN = "https://api.chess.com"
TOKEN_PAGE = LICHESS_ORIGIN + "/account/oauth/token"
CHESS_COM_APPLICATION = "https://www.chess.com/blog/CHESScom/chess-com-oauth-login-connected-board-application"
NDJSON_ACCEPT = "application/x-ndjson"
PGN_ACCEPT = "application/x-chess-pgn"


class LichessAPI:
    provider = Provider.LICHESS

    def __init__(self, http):
        self.http = http

    def test_token(self, token, done, *, permitted):
        return self.http.send("/api/token/test", done, body=token.encode("ascii"), permitted=permitted)

    def account(self, token, done, *, permitted):
        return self.http.send("/api/account", done, token=token, permitted=permitted)

    def events(self, token, done, record, opened):
        return self.http.send("/api/stream/event", done, token=token, accept=NDJSON_ACCEPT,
                              record=record, opened=opened)

    def ongoing(self, token, done):
        return self.http.send("/api/account/playing?nb=50", done, token=token)

    def game_stream(self, token, identifier, done, record):
        return self.http.send(f"/api/board/game/stream/{game_id(identifier)}", done, token=token,
                              accept=NDJSON_ACCEPT, record=record)

    def search(self, token, control, done, opened):
        return self.http.send("/api/board/seek", done, token=token, form=control.fields(),
                              accept=NDJSON_ACCEPT, record=lambda _: None, opened=opened)

    def challenge(self, token, opponent, control, done, record):
        return self.http.send(f"/api/challenge/{username_part(opponent)}", done, token=token,
                              form={**control.fields(direct=True), "keepAliveStream": "true"},
                              accept=NDJSON_ACCEPT, record=record)

    def reply_to_challenge(self, token, identifier, action, done, *, permitted):
        if action not in ("accept", "decline"):
            raise OnlineError("Azione della sfida non valida.")
        return self.http.send(f"/api/challenge/{game_id(identifier)}/{action}", done, token=token, form={},
                              permitted=permitted)

    def move(self, token, identifier, move, done, *, permitted):
        return self.http.send(f"/api/board/game/{game_id(identifier)}/move/{move.uci()}", done,
                              token=token, form={}, permitted=permitted)

    def game_action(self, token, identifier, action, done, *, permitted):
        if action not in ("resign", "abort", "draw/yes", "draw/no"):
            raise OnlineError("Azione della partita non valida.")
        return self.http.send(f"/api/board/game/{game_id(identifier)}/{action}", done, token=token, form={},
                              permitted=permitted)

    def game_result(self, token, identifier, done, *, permitted):
        return self.http.send(f"/game/export/{game_id(identifier)}?moves=true&evals=false&opening=false",
                              done, token=token, permitted=permitted)

    def export_games(self, user, done, record, *, since=None, until=None, maximum=None, newest_first=False):
        """Esportazione pubblica delle partite concluse in NDJSON, senza token: solo partite pubbliche."""
        params = dict(moves="true", pgnInJson="true", tags="true", clocks="false", evals="true",
                      opening="true", finished="true", ongoing="false", sort="dateDesc" if newest_first else "dateAsc",
                      perfType="ultraBullet,bullet,blitz,rapid,classical,correspondence")
        for key, value in (("since", since), ("until", until), ("max", maximum)):
            if value is not None:
                if type(value) is not int or value < 1:
                    raise OnlineError("Parametro di esportazione non valido.")
                params[key] = str(value)
        return self.http.send(f"/api/games/user/{username_part(user)}?{urlencode(params)}", done,
                              accept=NDJSON_ACCEPT, record=record)

    def history(self, token, user, done, *, permitted):
        params = urlencode(dict(max=25, finished="true", ongoing="false", evals="false", opening="false"))
        return self.http.send(f"/api/games/user/{username_part(user)}?{params}", done, token=token,
                              accept=PGN_ACCEPT, permitted=permitted)


@dataclass(frozen=True)
class CachedData:
    data: dict
    headers: dict
    until: float


class ChessComAPI:
    provider = Provider.CHESS_COM

    def __init__(self, http):
        self.http = http
        self.cache: OrderedDict[str, CachedData] = OrderedDict()

    def _json(self, path, done):
        cached = self.cache.get(path)
        if cached and monotonic() < cached.until:
            self.cache.move_to_end(path)
            done(cached.data, "")
            return
        headers = {}
        if cached:
            for source, target in ((b"etag", b"If-None-Match"), (b"last-modified", b"If-Modified-Since")):
                if source in cached.headers:
                    headers[target] = cached.headers[source]

        def finish(response: Response):
            if response.status == 304 and cached:
                data = cached.data
                metadata = {**cached.headers, **response.headers}
            elif response.ok:
                try:
                    data = response.json()
                    if not isinstance(data, dict):
                        raise ValueError
                except ValueError:
                    done(None, "Risposta Chess.com non valida.")
                    return
                metadata = response.headers
            else:
                done(None, response.message)
                return
            cache_control = metadata.get(b"cache-control", b"").lower()
            match = re.search(rb"\bmax-age=(\d+)", cache_control)
            max_age = int(match[1]) if match else 300
            age_header = response.headers.get(b"age", b"")
            age = int(age_header) if age_header.isdigit() else 0
            if b"no-store" in cache_control:
                self.cache.pop(path, None)
            else:
                seconds = 0 if b"no-cache" in cache_control else max(0, max_age - age)
                self.cache[path] = CachedData(data, metadata, monotonic() + seconds)
                self.cache.move_to_end(path)
                if len(self.cache) > 24:
                    self.cache.popitem(last=False)
            done(data, "")

        self.http.send(path, finish, headers=headers)

    @staticmethod
    def _player(username):
        return f"/pub/player/{username_part(username).lower()}"

    def profile(self, username, done):
        path = self._player(username)

        def profile_result(profile, error):
            if error:
                done(None, None, error)
            else:
                self._json(path + "/stats", lambda stats, error: done(profile, stats, error))

        self._json(path, profile_result)

    def archives(self, username, done):
        base = self._player(username) + "/games/"

        def result(data, error):
            months = []
            if data:
                for url in data.get("archives", []):
                    if not isinstance(url, str):
                        continue
                    link = urlsplit(url)
                    if (link.scheme == "https" and link.netloc == "api.chess.com" and link.path.startswith(base)
                            and re.fullmatch(r"\d{4}/(?:0[1-9]|1[0-2])", month := link.path[len(base):])):
                        months.append(month)
            done(tuple(reversed(months)), error)

        self._json(base + "archives", result)

    def month_games(self, username, month, done):
        """Partite di un archivio mensile come fornite dalla PubAPI (per l'archivio locale)."""
        if not re.fullmatch(r"\d{4}/(?:0[1-9]|1[0-2])", month):
            raise OnlineError("Mese dell’archivio non valido.")

        def result(data, error):
            games = data.get("games") if data else None
            done(games if isinstance(games, list) else [], error or ("" if games is not None or not data
                                                                      else "Archivio Chess.com non valido."))

        self._json(self._player(username) + f"/games/{month}", result)

    def history(self, username, month, done):
        if not re.fullmatch(r"\d{4}/(?:0[1-9]|1[0-2])", month):
            raise OnlineError("Mese dell’archivio non valido.")

        def result(data, error):
            entries = []
            if data:
                try:
                    games = sorted(data.get("games", []), key=lambda game: game.get("end_time", 0), reverse=True)
                    for game in games:
                        if game.get("rules") == "chess" and isinstance(pgn := game.get("pgn"), str):
                            entries.extend(read_history(pgn))
                except (ValueError, TypeError, AttributeError):
                    error = "Archivio Chess.com non valido."
            done(entries, error)

        self._json(self._player(username) + f"/games/{month}", result)
