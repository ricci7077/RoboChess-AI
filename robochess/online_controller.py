"""Coordinamento Qt del gioco online. La sessione locale non riceve le mosse online."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

import chess
from PySide6.QtCore import QObject, QTimer, Signal

from .fair_play import FAIR_PLAY_MESSAGE, fair_play
from .game import write_json
from .online import FINISH_LABELS, OnlineError, OnlineGame, game_id, read_history, username_part
from .voice import spoken_move, turn_text


@dataclass(frozen=True)
class PendingMove:
    before: tuple[str, ...]
    uci: str


class OnlineController(QObject):
    changed = Signal()
    safety_changed = Signal(bool)
    announcement = Signal(str, str)
    history_ready = Signal(object)
    move_event = Signal(str)
    # Partita conclusa e verificata dal server: solo per il salvataggio passivo nell'archivio.
    game_concluded = Signal(object)

    def __init__(self, api, safety_path=None, credentials=None, parent=None):
        super().__init__(parent)
        self.api = api
        self.safety_path = safety_path
        self.credentials = credentials
        self.profile = None
        self.scopes = ()
        self.authenticating = False
        self.message = "Collega un account Lichess per giocare."
        self._token = ""
        self._epoch = 0
        self._guard = object()
        self._safety_active = False
        self._saved_safety = None
        self.account_id = ""
        self.recovery = False
        self.event_ready = False
        self.synchronized = False
        self.events = None
        self.sync_request = None
        self.game_stream = None
        self.match_stream = None
        self.matchmaking = ""
        self.challenge_id = ""
        self._match_result = ""
        self.intent = False
        self._auto_resume = False
        self.active_games = {}
        self.finished_ids = set()
        self.challenges = {}
        self.selected_id = ""
        self.game = None
        self.pending = None
        self.move_issue = ""
        self.confirmation_late = False
        self.action_pending = False
        self._checking_results = set()
        self._event_backoff = 1000
        self._game_backoff = 1000
        self._event_retry = self._timer(self._open_events)
        self._game_retry = self._timer(self._open_game_stream)
        self._sync_timer = self._timer(self.refresh_games)
        self._move_timer = self._timer(self._refresh_uncertain_move)
        self._closed = False
        self._load_safety()
        self._update_safety()

    def _timer(self, slot):
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(slot)
        return timer

    def _load_safety(self):
        if self.safety_path is None:
            return
        try:
            data = json.loads(self.safety_path.read_text(encoding="utf-8"))
            owner = username_part(data["account"]).casefold()
            games = {game_id(identifier): {} for identifier in data["games"]}
            self.account_id = owner
            self.active_games = games
            self.recovery = bool(data["reconcile"])
            self._saved_safety = (owner, tuple(sorted(games)), self.recovery)
            self.message = "Ricollega lo stesso account per verificare le partite in corso."
        except FileNotFoundError:
            return
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.recovery = True
            self.message = "Recupero Fair Play da verificare. Ricollega l’account Lichess."

    def _update_safety(self):
        active = bool(self.active_games or self.intent or self.recovery or (self.profile and not self.ready))
        if active != self._safety_active:
            self._safety_active = active
            fair_play.set(self._guard, active)
            self.safety_changed.emit(active)
        if self.safety_path is None:
            return
        retained = bool(self.intent or self.recovery)
        saved = self.account_id, tuple(sorted(self.active_games)), retained
        if saved == self._saved_safety:
            return
        try:
            if self.account_id and (self.active_games or retained):
                self.safety_path.parent.mkdir(parents=True, exist_ok=True)
                write_json(self.safety_path, {"account": self.account_id, "games": list(saved[1]), "reconcile": retained})
            elif not active:
                self.safety_path.unlink(missing_ok=True)
            self._saved_safety = saved
        except OSError:
            self.message = "Impossibile salvare il recupero Fair Play su disco."

    def _publish(self, message=None):
        if self._closed:
            return
        if message is not None:
            self.message = message
        self._update_safety()
        self.changed.emit()

    def _current(self, callback):
        epoch = self._epoch

        def guarded(*args):
            if not self._closed and epoch == self._epoch:
                callback(*args)

        return guarded

    def _permitted(self, condition):
        epoch = self._epoch
        return lambda: not self._closed and epoch == self._epoch and condition()

    @property
    def ready(self):
        return self.profile is not None and self.event_ready and self.synchronized

    @property
    def can_pair(self):
        return self.ready and not (self.active_games or self.intent or self.recovery)

    @property
    def can_act(self):
        return self._connected_game(self.selected_id) and not self.action_pending and self.pending is None

    def _connected_game(self, identifier):
        game = self.game
        # Le notifiche dell'account servono alla lobby. La posizione giocabile
        # e la conferma delle mosse arrivano dallo stream della singola partita.
        return bool(self.profile and self.game_stream is not None and identifier in self.active_games
                    and game and game.id == identifier and game.connected and not game.finished)

    @property
    def can_move(self):
        return self.can_act and self.game.board.turn == self.game.color and self.game.status == "started"

    @property
    def connection(self):
        if self.authenticating:
            return "Verifica dell’account"
        if not self.profile:
            return "Account disconnesso"
        if not self.ready:
            if self._connected_game(self.selected_id):
                return "Partita collegata · notifiche account in ripristino"
            return "Connessione in ripristino"
        if self.selected_id and (self.game is None or not self.game.connected and not self.game.finished):
            return "Sincronizzazione della partita"
        return "Collegato"

    def login(self, token, *, remember=False):
        if self.profile or self.authenticating:
            raise OnlineError("Disconnetti l’account corrente prima di collegarne un altro.")
        token = token.strip()
        if not token and self.credentials is not None:
            token = self.credentials.read() or ""
        if not re.fullmatch(r"[a-zA-Z0-9_\-.]{8,256}", token):
            raise OnlineError("Inserisci un token Lichess valido.")
        self.authenticating = True
        self._publish("Verifica del token e dei permessi…")

        def fail(message):
            self.authenticating = False
            self._publish(message)

        def account_checked(response):
            if not response.ok:
                fail(response.message)
                return
            try:
                profile = response.json()
                owner = username_part(profile["id"]).casefold()
                if owner != identity or profile.get("title") == "BOT":
                    raise OnlineError("Serve un account Lichess personale con Board API.")
                if self.account_id and self.account_id != owner and (self.active_games or self.recovery):
                    raise OnlineError(f"Per il recupero Fair Play accedi come {self.account_id}.")
            except OnlineError as exc:
                fail(str(exc))
                return
            except (ValueError, KeyError, TypeError, AttributeError):
                fail("Profilo Lichess non valido.")
                return
            self.profile, self.account_id, self.scopes = profile, owner, scopes
            self._token = token
            self.authenticating = False
            self.recovery = True
            message = "Account verificato. Recupero delle partite in corso…"
            if remember and self.credentials is not None:
                try:
                    self.credentials.save(token, profile.get("username") or owner)
                except OSError:
                    message = "Gestore credenziali non disponibile. Token valido per questa sessione."
            self._publish(message)
            self._open_events()

        identity = ""
        scopes = ()

        def token_checked(response):
            nonlocal identity, scopes
            if not response.ok:
                fail(response.message)
                return
            try:
                detail = response.json().get(token)
                if not detail:
                    fail("Token non valido o revocato.")
                    return
                identity = username_part(detail["userId"]).casefold()
                scopes = tuple(sorted(scope.strip() for scope in detail["scopes"].split(",") if scope.strip()))
            except (ValueError, KeyError, TypeError, AttributeError):
                fail("Impossibile verificare i permessi del token.")
                return
            if "board:play" not in scopes:
                fail("Il token richiede il permesso board:play.")
                return
            self.api.account(token, self._current(account_checked),
                             permitted=self._permitted(lambda: self.authenticating))

        self.api.test_token(token, self._current(token_checked),
                            permitted=self._permitted(lambda: self.authenticating))

    def logout(self, *, forget=True):
        if self.profile and not self.ready:
            self.recovery = True
        self._epoch += 1
        for attr in ("events", "sync_request", "game_stream", "match_stream"):
            self._cancel(attr)
        for timer in (self._event_retry, self._game_retry, self._sync_timer, self._move_timer):
            timer.stop()
        if self.intent:
            self.recovery = True
        self.profile, self._token, self.scopes = None, "", ()
        self.authenticating = self.event_ready = self.synchronized = self.intent = False
        self._auto_resume = False
        self.matchmaking = self.challenge_id = ""
        self.action_pending = False
        self.pending = None
        self.challenges.clear()
        self.finished_ids.clear()
        self._checking_results.clear()
        if self.game:
            self.game.disconnect()
        if not self.active_games:
            self.selected_id = ""
            self.game = None
        message = ("Account disconnesso. Ricollegalo per verificare la conclusione della partita."
                   if self.active_games or self.recovery else "Account disconnesso.")
        if forget and self.credentials is not None:
            try:
                self.credentials.delete()
            except OSError:
                message += " Il Gestore credenziali non ha rimosso il token salvato."
        self._publish(message)

    def _cancel(self, attr):
        if (job := getattr(self, attr)) is not None:
            setattr(self, attr, None)
            job.cancel()

    def _auth_failed(self, response):
        if response.status != 401:
            return False
        self.logout(forget=False)
        self._publish(response.message + " Ricollega l’account.")
        return True

    def _retry(self, timer, delay):
        timer.start(max(delay, self.api.http.request_delay_ms()))

    def _open_events(self):
        if not self.profile or self.events is not None:
            return

        def opened():
            self.event_ready = True
            self.refresh_games()

        def disconnected(response):
            self.events = None
            self.event_ready = self.synchronized = False
            self.recovery = True
            self._sync_timer.stop()
            self._cancel("sync_request")
            self.challenges.clear()
            self._cancel("match_stream")
            self.matchmaking = self.challenge_id = ""
            self.intent = False
            if self._auth_failed(response):
                return
            self._publish("Eventi Lichess interrotti. " + (response.message if not response.ok else "Riconnessione in corso."))
            self.announcement.emit("Collegamento Lichess interrotto.", "warnings")
            self._retry(self._event_retry, self._event_backoff)
            self._event_backoff = min(self._event_backoff * 2, 30000)

        self.events = self.api.events(self._token, self._current(disconnected),
                                      self._current(self._account_event), self._current(opened))

    @staticmethod
    def _identifier(game):
        return game_id(game.get("gameId") or game.get("id"))

    @staticmethod
    def playable(record):
        return (record.get("variant", {}).get("key") == "standard"
                and record.get("speed") in ("blitz", "rapid", "classical")
                and record.get("compat", {}).get("board", True))

    def _account_event(self, record):
        kind = record.get("type")
        if kind == "gameStart":
            game = record["game"]
            identifier = self._identifier(game)
            if identifier in self.finished_ids:
                return
            self.active_games[identifier] = game
            self.challenges.pop(identifier, None)
            was_pairing = self._auto_resume
            self._cancel("match_stream")
            self.matchmaking = self.challenge_id = ""
            self.intent = False
            self._auto_resume = False
            self._publish("Partita Lichess disponibile.")
            if (was_pairing or self.selected_id == identifier) and self.playable(game):
                self.resume(identifier)
        elif kind == "gameFinish":
            game = record["game"]
            identifier = self._identifier(game)
            if game.get("status", {}).get("name") in FINISH_LABELS:
                self.finished_ids.add(identifier)
                if identifier == self.selected_id and not (self.game and self.game.finished):
                    if self.game_stream is None:
                        self._check_finished(identifier)
                else:
                    self._finish_game(identifier)
        elif kind in ("challenge", "challengeCanceled", "challengeDeclined"):
            challenge = record["challenge"]
            identifier = game_id(challenge["id"])
            challenger = challenge.get("challenger") or {}
            dest = challenge.get("destUser") or {}
            if kind == "challenge" and dest.get("id", "").casefold() == self.account_id:
                self.challenges[identifier] = {**challenge, "compat": record.get("compat", {})}
            elif kind == "challenge" and challenger.get("id", "").casefold() == self.account_id:
                if self.matchmaking == "Sfida inviata":
                    self.challenge_id = identifier
            elif kind != "challenge":
                self.challenges.pop(identifier, None)
                if self.challenge_id == identifier and self.match_stream is not None:
                    self._end_matching("Sfida rifiutata o annullata.")
            self._publish()

    def refresh_games(self):
        if not self.profile or not self.event_ready or self.sync_request is not None:
            return
        events = self.events

        def done(response):
            self.sync_request = None
            if self.events is not events or not self.event_ready:
                return
            if self._auth_failed(response):
                return
            try:
                current = {self._identifier(game): game for game in response.json()["nowPlaying"]} if response.ok else None
            except (ValueError, KeyError, TypeError, AttributeError):
                current = None
            if current is None:
                self.synchronized = False
                self.recovery = True
                self._publish("Verifica delle partite in corso fallita. " +
                              ("Risposta Lichess non valida." if response.ok else response.message))
                self._retry(self._sync_timer, self._event_backoff)
                self._event_backoff = min(self._event_backoff * 2, 30000)
                return
            fresh = {identifier: game for identifier, game in current.items() if identifier not in self.finished_ids}
            previously_known = self.active_games.keys() - fresh.keys()
            self.active_games.update(fresh)
            self.synchronized = True
            self._event_backoff = 1000
            self.recovery = False
            if self.active_games and not any(map(self.playable, self.active_games.values())):
                self._publish("Ci sono partite da verificare. Nessuna è riprendibile dalla scacchiera online.")
            else:
                self._publish("Partite in corso aggiornate." if self.active_games
                              else "Account collegato. Scegli come giocare.")
            if self._auto_resume:
                if pair := next((identifier for identifier, game in fresh.items() if self.playable(game)), None):
                    self._auto_resume = False
                    self.resume(pair)
                elif not self.intent:
                    self._auto_resume = False
            for identifier in previously_known:
                self._check_finished(identifier)
            if self.selected_id in fresh and self.game_stream is None:
                self._open_game_stream()

        self.sync_request = self.api.ongoing(self._token, self._current(done))

    def _check_finished(self, identifier):
        if identifier in self._checking_results or identifier not in self.active_games or not self.profile:
            return
        self._checking_results.add(identifier)

        def done(response):
            self._checking_results.discard(identifier)
            if identifier not in self.active_games or self._auth_failed(response):
                return
            try:
                record = response.json() if response.ok else {}
                if record.get("id") != identifier or record.get("status") not in FINISH_LABELS:
                    self._retry(self._sync_timer, 15000)
                    return
                if identifier == self.selected_id and self.game:
                    replay = chess.Board(self.game.initial_fen)
                    for san in record["moves"].split():
                        replay.push_san(san)
                    self.game.update({"moves": " ".join(move.uci() for move in replay.move_stack),
                                      "status": record["status"], "winner": record.get("winner")})
                self._finish_game(identifier)
            except (ValueError, KeyError, TypeError, AttributeError):
                self._retry(self._sync_timer, 15000)

        self.api.game_result(self._token, identifier, self._current(done),
                             permitted=self._permitted(lambda: identifier in self.active_games))

    def start_search(self, control):
        self._begin_matching("Ricerca avversario", control)
        self.match_stream = self.api.search(
            self._token, control, self._current(self._match_ended),
            self._current(lambda: self._publish("Ricerca avversario in corso…")))

    def send_challenge(self, opponent, control, *, confirmed=False):
        if not confirmed:
            raise OnlineError("Conferma l’invio della sfida.")
        opponent = username_part(opponent)
        if opponent.casefold() == self.account_id:
            raise OnlineError("Scegli uno sfidante diverso dal tuo account.")
        self._begin_matching("Sfida inviata", control, direct=True)

        def record(item):
            if "challenge" in item:
                self.challenge_id = game_id(item["challenge"]["id"])
            elif "id" in item:
                self.challenge_id = game_id(item["id"])
            elif "done" in item:
                self._match_result = {"accepted": "Sfida accettata.", "declined": "Sfida rifiutata.",
                                      "canceled": "Sfida annullata."}.get(item["done"], "")
            self._publish()

        self.match_stream = self.api.challenge(self._token, opponent, control,
                                               self._current(self._match_ended), self._current(record))
        kind = "classificata" if control.rated else "amichevole"
        self._publish(f"Sfida inviata a {opponent} · {control.minutes}+{control.increment} · {kind}.")

    def _begin_matching(self, title, control, *, direct=False):
        if not self.can_pair:
            raise OnlineError("Il collegamento o una partita in corso impedisce una nuova ricerca.")
        control.fields(direct=direct)
        self.intent = True
        self._auto_resume = True
        self.matchmaking = title
        self._match_result = ""
        self._publish(title + "…")

    def _match_ended(self, response):
        self.match_stream = None
        if self._auth_failed(response):
            return
        message = self._match_result or "Richiesta chiusa. Verifica dell’abbinamento…"
        self._end_matching(message if response.ok else response.message)

    def _end_matching(self, message):
        self._cancel("match_stream")
        self._cancel("sync_request")
        self.intent = False
        self.recovery = True
        self.matchmaking = self.challenge_id = ""
        self._publish(message)
        self._retry(self._sync_timer, 900)

    def cancel_matching(self):
        if self.match_stream is None:
            raise OnlineError("Nessuna ricerca o sfida da annullare.")
        self._end_matching("Richiesta annullata. Verifica delle partite in corso…")

    def respond_challenge(self, identifier, accept, *, confirmed=False):
        challenge = self.challenges.get(identifier)
        if not self.ready or not challenge:
            raise OnlineError("La sfida non è più disponibile.")
        if accept:
            if not confirmed or not self.can_pair or not self.playable(challenge):
                raise OnlineError("Conferma una sfida compatibile quando il collegamento è pronto.")
            if challenge.get("timeControl", {}).get("type") != "clock":
                raise OnlineError("La sfida deve avere un orologio da partita in tempo reale.")
            self.intent = True
            self._auto_resume = True
            self.matchmaking = "Accettazione sfida"
        self._publish("Invio risposta alla sfida…")

        def done(response):
            if self._auth_failed(response):
                return
            if response.ok:
                self.challenges.pop(identifier, None)
                self._publish("Sfida accettata." if accept else "Sfida rifiutata.")
            else:
                self._publish(response.message)
            if accept and self.intent:
                if response.ok and identifier not in self.finished_ids:
                    self.intent = self._auto_resume = False
                    self.matchmaking = ""
                    self.active_games.setdefault(identifier, challenge)
                    self.resume(identifier)
                else:
                    self._end_matching(self.message)

        self.api.reply_to_challenge(self._token, identifier, "accept" if accept else "decline", self._current(done),
                                    permitted=self._permitted(lambda: self.ready and identifier in self.challenges
                                                              and (not accept or self.intent and not self.active_games)))

    def resume(self, identifier):
        game_id(identifier)
        if not self.profile or identifier not in self.active_games or not self.playable(self.active_games[identifier]):
            raise OnlineError("Partita standard in tempo reale non disponibile per la Board API.")
        if self.selected_id == identifier and self.game_stream is not None:
            return
        if self.pending is not None and self.selected_id != identifier:
            raise OnlineError("Attendi la riconciliazione della mossa prima di cambiare partita.")
        self._cancel("game_stream")
        self._game_retry.stop()
        self._move_timer.stop()
        if self.selected_id != identifier:
            self.game = None
            self.action_pending = False
            self.move_issue = ""
        self.selected_id = identifier
        self._game_backoff = 1000
        self._open_game_stream()
        self._publish("Allineamento alla partita Lichess…")

    def _open_game_stream(self):
        identifier = self.selected_id
        if not self.profile or identifier not in self.active_games or self.game_stream is not None:
            return
        if self.game:
            self.game.disconnect()
        loaded = False

        def record(data):
            nonlocal loaded
            previous = self.game.moves if self.game and self.game.id == identifier else None
            kind = data.get("type")
            if kind == "gameFull":
                if data.get("id") != identifier:
                    raise OnlineError("Partita inattesa nello stream.")
                self.game = OnlineGame(data, self.account_id)
                loaded = True
                self._game_backoff = 1000
            elif kind == "gameState":
                if not loaded:
                    raise OnlineError("Istantanea iniziale mancante.")
                self.game.update(data)
            else:
                return
            has_pending = self.pending is not None
            self._confirm_move(full=kind == "gameFull")
            moves = self.game.moves
            if (previous is not None and moves[:len(previous)] == previous and len(moves) > len(previous)
                    and self.game.board.turn == self.game.color):
                position = self.game.board.copy()
                move = position.pop()
                notice = spoken_move(position, move)
                self.announcement.emit(notice if self.game.finished else notice + " Tocca a te.", "online")
            elif previous is None and not self.game.finished:
                side = "Bianco" if self.game.color else "Nero"
                self.announcement.emit(f"Giochi con il {side}. {turn_text(self.game)}", "online")
            if self.game.finished:
                self._finish_game(identifier)
            else:
                self._publish("Partita sincronizzata." if kind == "gameFull" and not has_pending else None)

        def disconnected(response):
            self.game_stream = None
            if identifier not in self.active_games:
                return
            if self.game:
                self.game.disconnect()
            if self._auth_failed(response):
                return
            self._publish("Stream della partita interrotto. " +
                          (response.message if not response.ok else "Riconnessione in corso."))
            self.announcement.emit("Collegamento alla partita interrotto.", "warnings")
            if response.status in (403, 404) or identifier in self.finished_ids:
                self._check_finished(identifier)
            self._retry(self._game_retry, self._game_backoff)
            self._game_backoff = min(self._game_backoff * 2, 30000)

        self.game_stream = self.api.game_stream(self._token, identifier, self._current(disconnected),
                                                self._current(record))
        self._publish()

    def _finish_game(self, identifier):
        self.finished_ids.add(identifier)
        known = identifier in self.active_games
        self.active_games.pop(identifier, None)
        if identifier == self.selected_id:
            self._cancel("game_stream")
            self._game_retry.stop()
            self._move_timer.stop()
            if self.pending is not None:
                self.move_issue = self.move_issue or "La partita è terminata prima della conferma della mossa."
            self.pending = None
            self.action_pending = False
            if not self.game:
                self.selected_id = ""
            if known and self.game:
                self.announcement.emit(f"Partita conclusa. {self.game.result}.", "online")
            if known and self.game and self.game.id == identifier and self.game.finished:
                self.game_concluded.emit(self.game)
        self._publish("Conclusione verificata da Lichess.")

    def play(self, move):
        if not self.can_move or move not in self.game.board.legal_moves:
            raise OnlineError("Mossa non disponibile. Attendi il tuo turno e la sincronizzazione.")
        pending = PendingMove(self.game.moves, move.uci())
        identifier = self.game.id
        self.pending = pending
        self.move_issue = ""
        self.confirmation_late = False
        self.move_event.emit("Mossa in coda per l’invio.")
        self._publish("Mossa in attesa di conferma da Lichess…")

        def done(response):
            if self.selected_id == identifier:
                if not response.sent:
                    self.move_event.emit("Invio sospeso prima della spedizione.")
                elif response.status:
                    self.move_event.emit(f"Risposta all’invio: HTTP {response.status}.")
                else:
                    self.move_event.emit("Nessuna risposta HTTP all’invio.")
            if self._auth_failed(response) or self.pending is not pending:
                return
            if response.ok:
                self._move_timer.start(6000)
            elif response.uncertain or response.status in (400, 409):
                self.move_issue = response.message
                self._refresh_uncertain_move()
                if not response.uncertain:
                    self._publish(response.message + " Recupero la posizione dal server.")
            else:
                self.pending = None
                self.move_issue = response.message
                self._publish(response.message)

        self.api.move(self._token, identifier, move, self._current(done), permitted=self._permitted(lambda: (
            self.pending is pending and self._connected_game(identifier) and self.game.moves == pending.before)))

    def _confirm_move(self, *, full):
        pending = self.pending
        if pending is None:
            return
        ply = len(pending.before)
        if self.game.moves[:ply] != pending.before or len(self.game.moves) > ply:
            confirmed = self.game.moves[:ply + 1] == (*pending.before, pending.uci)
            self.move_event.emit("Mossa confermata nello stream." if confirmed
                                 else "Cronologia dello stream diversa dall’invio.")
            self.pending = None
            self._move_timer.stop()
            if self.game.finished and not confirmed:
                self.move_issue = self.move_issue or "La partita è terminata prima della conferma della mossa."
            else:
                self.move_issue = "" if confirmed else "Il server ha confermato una cronologia diversa."
            self._publish("Mossa confermata da Lichess." if confirmed
                          else f"{self.move_issue} Scacchiera riallineata.")
        elif full and self.confirmation_late:
            self.move_event.emit("Mossa assente nello stato recuperato.")
            self.pending = None
            self._move_timer.stop()
            if self.game.finished and not self.move_issue:
                self.move_issue = "La partita è terminata prima della conferma della mossa."
            self._publish("Mossa assente nello stato recuperato. Controlla la posizione prima di giocare.")

    def _refresh_uncertain_move(self):
        if self.pending is None:
            return
        self.confirmation_late = True
        self._cancel("game_stream")
        self._game_retry.stop()
        self._open_game_stream()
        self._publish("Conferma della mossa incerta. Recupero dello stato dal server…")

    def perform(self, action):
        if not self.can_act:
            raise OnlineError("Attendi la sincronizzazione della partita.")
        if action == "draw/no" and not self.game.draw_offers[not self.game.color]:
            raise OnlineError("L’avversario non ha offerto la patta.")
        if action not in ("resign", "abort", "draw/yes", "draw/no"):
            raise OnlineError("Azione della partita non valida.")
        self.action_pending = True
        identifier = self.game.id
        self._publish("Richiesta inviata a Lichess…")

        def done(response):
            self.action_pending = False
            if not self._auth_failed(response) and self.game and not self.game.finished:
                self._publish("Richiesta ricevuta dal server." if response.ok else response.message)

        self.api.game_action(self._token, identifier, action, self._current(done), permitted=self._permitted(lambda: (
            self._connected_game(identifier) and (action != "draw/no" or self.game.draw_offers[not self.game.color]))))

    def history(self):
        if not self.profile or fair_play.active:
            raise OnlineError(FAIR_PLAY_MESSAGE if fair_play.active else "Collega un account Lichess.")
        self._publish("Caricamento delle partite concluse…")

        def done(response):
            if self._auth_failed(response) or fair_play.active:
                return
            if not response.ok:
                self._publish(response.message)
                return
            try:
                entries = read_history(response.body.decode("utf-8"))
            except (ValueError, UnicodeError):
                self._publish("Storico Lichess non valido.")
                return
            self.history_ready.emit(entries)
            self._publish(f"{len(entries)} partite standard concluse disponibili.")

        self.api.history(self._token, self.account_id, self._current(done),
                         permitted=self._permitted(lambda: bool(self.profile and not fair_play.active)))

    def close(self):
        if self._closed:
            return
        self.logout(forget=False)
        self._closed = True
        self.api.http.close()
        fair_play.set(self._guard, False)
