"""Importazioni nell'archivio: file scelti dall'utilizzatore, Lichess (esportazione ufficiale) e Chess.com (PubAPI).

Una sola importazione alla volta, richieste online in serie e salvataggi a blocchi nel thread dell'archivio.
L'annullamento conserva le partite già salvate; il cursore incrementale avanza solo dopo un blocco salvato.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, Signal

from .archive_import import (
    MAX_PGN_FILE, Identity, file_digest, lichess_analysis, looks_like_saved_game, record_from_chess_com,
    record_from_lichess, record_from_saved_game, records_from_pgn_text,
)
from .archive_model import SKIPPED, RecordError
from .archive_store import ArchiveStore, ImportCounts
from .fair_play import FAIR_PLAY_MESSAGE, fair_play
from .online import OnlineError, username_part


BATCH = 100
LICHESS_EPOCH_MS = 1356998400070


def import_files(store: ArchiveStore, paths, identity: Identity | None, cancel: Event, progress=None) -> ImportCounts:
    """Importa i file indicati dall'utilizzatore. I file originali sono solo letti."""
    counts = ImportCounts()
    paths = [Path(path) for path in paths]
    import_id = store.begin_import("pgn" if all(p.suffix.lower() == ".pgn" for p in paths) else "legacy_json",
                                   ", ".join(path.name for path in paths[:3]) + (" …" if len(paths) > 3 else ""))
    status = "completed"
    try:
        for index, path in enumerate(paths, start=1):
            if cancel.is_set():
                status = "cancelled"
                break
            counts.merge(_import_file(store, path, identity, import_id, cancel))
            if progress:
                progress(index, len(paths), path.name, counts)
    except BaseException as exc:
        store.finish_import(import_id, "failed", counts, str(exc))
        raise
    if cancel.is_set():
        status = "cancelled"
    store.finish_import(import_id, status, counts, counts.summary())
    counts.problems = counts.problems[:200]
    return counts


def _import_file(store, path: Path, identity, import_id, cancel) -> ImportCounts:
    counts = ImportCounts()
    try:
        size = path.stat().st_size
        if path.suffix.lower() == ".json":
            if not looks_like_saved_game(path):
                counts.skipped += 1
                counts.problems.append(f"{path.name}: non è un salvataggio di partita RoboChess.")
                return counts
            counts.add(store.save(record_from_saved_game(path, identity=identity), import_id=import_id))
            return counts
        if size > MAX_PGN_FILE:
            counts.skipped += 1
            counts.problems.append(f"{path.name}: file oltre {MAX_PGN_FILE // (1024 * 1024)} MiB.")
            return counts
        text = path.read_bytes().decode("utf-8-sig", errors="replace")
        key = file_digest(path)[:32]
        # Stesso file già importato: le partite già archiviate non vengono rilette (contenuto identico).
        known = store.known_source_indices("pgn", key)
        batch = []
        for record, problem in records_from_pgn_text(text, source_key=key, identity=identity, known=known):
            if cancel.is_set():
                break
            if record is SKIPPED:
                counts.duplicates += 1
                continue
            if problem:
                counts.invalid += 1
                counts.problems.append(f"{path.name}: {problem}")
                continue
            batch.append(record)
            if len(batch) >= BATCH:
                counts.merge(store.save_many(batch, import_id=import_id))
                batch = []
        if batch:
            counts.merge(store.save_many(batch, import_id=import_id))
    except (OSError, RecordError) as exc:
        counts.invalid += 1
        counts.problems.append(f"{path.name}: {exc}")
    return counts


def save_lichess_batch(store: ArchiveStore, items: list[dict], import_id: int, username: str,
                       advance_cursor: bool) -> ImportCounts:
    counts = ImportCounts()
    records, analyses = [], []
    newest = None
    for data in items:
        created = data.get("createdAt")
        if type(created) is int:
            newest = created if newest is None else max(newest, created)
        try:
            record = record_from_lichess(data)
        except (RecordError, ValueError, TypeError, AttributeError, KeyError) as exc:
            counts.invalid += 1
            counts.problems.append(f"Lichess {data.get('id', '?')}: {exc}")
            continue
        if record is None:
            counts.skipped += 1
            continue
        records.append(record)
        analyses.append(lichess_analysis(data, record))
    counts.merge(store.save_many(records, import_id=import_id))
    for record, entries in zip(records, analyses):
        if entries and (game_id := store.find(platform="lichess", platform_game_id=record.platform_game_id)):
            for entry in entries:
                store.save_analysis(game_id, entry["ply"], entry["fen"], "Lichess (analisi del server)",
                                    {"source": "lichess", "evals": True}, score_cp=entry["score_cp"],
                                    mate=entry["mate"], best_move=entry["best_move"], pv=entry["pv"],
                                    explanation=entry["explanation"])
    if advance_cursor and newest is not None:
        cursor = store.sync_state("lichess", username)["cursor"]
        if not cursor.isdigit() or int(cursor) < newest:
            store.set_sync_state("lichess", username, cursor=str(newest), status="running")
    return counts


def save_chess_com_month(store: ArchiveStore, games: list, import_id: int, username: str, month: str) -> ImportCounts:
    counts = ImportCounts()
    records = []
    for data in games:
        try:
            record = record_from_chess_com(data) if isinstance(data, dict) else None
        except (RecordError, ValueError, TypeError, AttributeError, KeyError) as exc:
            counts.invalid += 1
            counts.problems.append(f"Chess.com {month}: {exc}")
            continue
        if record is None:
            counts.skipped += 1
            continue
        records.append(record)
    counts.merge(store.save_many(records, import_id=import_id))
    store.set_sync_state("chesscom", username, cursor=month, status="running")
    return counts


@dataclass(frozen=True)
class LichessRequest:
    username: str
    mode: str  # update, all, period, latest
    since: date | None = None
    until: date | None = None
    latest: int = 50


def _epoch_ms(day: date, *, end=False) -> int:
    moment = datetime(day.year, day.month, day.day, 23 if end else 0, 59 if end else 0, 59 if end else 0,
                      tzinfo=timezone.utc)
    return max(LICHESS_EPOCH_MS, int(moment.timestamp() * 1000) + (999 if end else 0))


class ImportJob(QObject):
    """Base comune: avanzamento, annullamento ed esito in italiano."""
    progress = Signal(str)
    finished = Signal(str, object)  # stato, ImportCounts

    def __init__(self, client, label: str, kind: str, parent=None):
        super().__init__(parent)
        self.client = client
        self.label = label
        self.kind = kind
        self.counts = ImportCounts()
        self.cancelled = Event()
        self.import_id = None
        self.done = False
        self.pending = 0
        self.ended = None

    def _begin(self, then):
        def started(identifier):
            self.import_id = identifier
            then()

        self.client.call(lambda store: store.begin_import(self.kind, self.label), done=started,
                         failed=lambda message: self._end("failed", message))

    def _saved(self, counts: ImportCounts):
        self.pending -= 1
        self.counts.merge(counts)
        self.counts.problems = self.counts.problems[:200]
        self.progress.emit(self.counts.summary())
        self._maybe_close()

    def _failed_batch(self, message):
        self.pending -= 1
        self.counts.problems.append(message)
        self._end("failed", message)

    def _maybe_close(self):
        if self.ended is not None and self.pending == 0 and not self.done:
            status, message = self.ended
            self.done = True
            counts = self.counts

            def close(store: ArchiveStore):
                if self.import_id is not None:
                    store.finish_import(self.import_id, status, counts, message or counts.summary())
                self._after_close(store, status)

            self.client.call(close, done=lambda _: self.finished.emit(status, counts),
                             failed=lambda error: self.finished.emit("failed", counts), change="import")

    def _after_close(self, store, status):
        pass

    def _end(self, status, message=""):
        if self.ended is None:
            self.ended = (status, message)
            if message:
                self.progress.emit(message)
        self._maybe_close()

    def cancel(self):
        self.cancelled.set()
        self._end("cancelled", "Importazione annullata. Le partite già salvate restano nell’archivio.")


class FileImportJob(ImportJob):
    def __init__(self, client, paths, identity: Identity | None, parent=None):
        names = ", ".join(Path(path).name for path in paths[:3])
        super().__init__(client, names, "pgn", parent)
        self.paths = list(paths)
        self.identity = identity

    def start(self):
        self.pending = 1

        def work(store):
            return import_files(store, self.paths, self.identity, self.cancelled,
                                lambda index, total, name, counts: None)

        def done(counts):
            self.pending = 0
            self.counts = counts
            self.done = True
            self.progress.emit(counts.summary())
            self.finished.emit("cancelled" if self.cancelled.is_set() else "completed", counts)

        def failed(message):
            self.pending = 0
            self.done = True
            self.counts.problems.append(message)
            self.finished.emit("failed", self.counts)

        self.client.call(work, done=done, failed=failed, change="import")

    def cancel(self):
        self.cancelled.set()
        self.progress.emit("Annullamento richiesto: termina il file in corso.")


class LichessImportJob(ImportJob):
    def __init__(self, client, api, request: LichessRequest, parent=None):
        self.username = username_part(request.username)
        super().__init__(client, f"Lichess · {self.username}", "lichess", parent)
        self.api = api
        self.request = request
        self.buffer = []
        self.received = 0
        self.stream = None
        self.advance = request.mode in ("update", "all")

    def start(self):
        if fair_play.active:
            raise OnlineError(FAIR_PLAY_MESSAGE)
        self._begin(self._open)

    def _open(self):
        request = self.request

        def opened(state):
            since = until = maximum = None
            newest_first = False
            if request.mode == "update" and state["cursor"].isdigit():
                since = int(state["cursor"]) + 1
            elif request.mode == "period":
                since = _epoch_ms(request.since) if request.since else None
                until = _epoch_ms(request.until, end=True) if request.until else None
            elif request.mode == "latest":
                maximum, newest_first = max(1, min(int(request.latest), 1000)), True
            self.progress.emit("Richiesta delle partite pubbliche a Lichess…")
            try:
                self.stream = self.api.export_games(self.username, self._stream_done, self._record, since=since,
                                                    until=until, maximum=maximum, newest_first=newest_first)
            except OnlineError as exc:
                self._end("failed", str(exc))

        self.client.call(lambda store: store.sync_state("lichess", self.username), done=opened,
                         failed=lambda message: self._end("failed", message))

    def _record(self, data):
        if self.cancelled.is_set():
            return
        self.received += 1
        self.buffer.append(data)
        if len(self.buffer) >= BATCH:
            self._flush()
        elif self.received % 10 == 0:
            self.progress.emit(f"{self.received} partite ricevute da Lichess…")

    def _flush(self):
        if not self.buffer:
            return
        items, self.buffer = self.buffer, []
        self.pending += 1
        import_id, username, advance = self.import_id, self.username, self.advance
        self.client.call(lambda store: save_lichess_batch(store, items, import_id, username, advance),
                         done=self._saved, failed=self._failed_batch, change="import")

    def _stream_done(self, response):
        self.stream = None
        if self.cancelled.is_set():
            return
        if response.ok:
            self._flush()
            self._end("completed", f"Lichess: {self.received} partite ricevute. Salvataggio completato.")
        else:
            self._flush()
            message = response.message
            if response.status == 404:
                message = "Account Lichess non trovato."
            self._end("failed", f"Importazione Lichess interrotta: {message} "
                                "Le partite salvate restano; «Aggiorna» riprende dall’ultima salvata.")

    def _after_close(self, store, status):
        if self.advance:
            store.set_sync_state("lichess", self.username, status=status)

    def cancel(self):
        self.cancelled.set()
        if self.stream is not None:
            self.stream.cancel()
            self.stream = None
        self.buffer = []
        self._end("cancelled", "Importazione annullata. Le partite già salvate restano nell’archivio.")


class ChessComImportJob(ImportJob):
    def __init__(self, client, api, username: str, first: str | None = None, last: str | None = None,
                 update: bool = False, parent=None):
        self.username = username_part(username)
        super().__init__(client, f"Chess.com · {self.username}", "chesscom", parent)
        self.api = api
        self.first, self.last, self.update = first, last, update
        self.months = []
        self.position = 0

    def start(self):
        if fair_play.active:
            raise OnlineError(FAIR_PLAY_MESSAGE)
        self._begin(self._list)

    def _list(self):
        def chosen(state):
            cursor = state["cursor"] if self.update else ""
            self.progress.emit("Lettura dell’elenco degli archivi mensili Chess.com…")

            def archives(months, error):
                if self.cancelled.is_set():
                    return
                if error:
                    self._end("failed", f"Chess.com: {error}")
                    return
                selected = sorted(month for month in months
                                  if (not cursor or month >= cursor)
                                  and (not self.first or month >= self.first)
                                  and (not self.last or month <= self.last))
                self.months = selected
                if not selected:
                    self._end("completed", "Nessun archivio mensile nel periodo scelto.")
                    return
                self._next()

            self.api.archives(self.username, archives)

        self.client.call(lambda store: store.sync_state("chesscom", self.username), done=chosen,
                         failed=lambda message: self._end("failed", message))

    def _next(self):
        if self.cancelled.is_set():
            return
        if self.position >= len(self.months):
            self._end("completed", f"Chess.com: {len(self.months)} archivi mensili letti.")
            return
        month = self.months[self.position]
        self.progress.emit(f"Archivio {month} ({self.position + 1} di {len(self.months)})…")

        def received(games, error):
            if self.cancelled.is_set():
                return
            if error:
                self._end("failed", f"Chess.com {month}: {error} Le partite salvate restano.")
                return
            self.pending += 1
            import_id, username = self.import_id, self.username

            def saved(counts):
                self._saved(counts)
                self.position += 1
                self._next()

            self.client.call(lambda store: save_chess_com_month(store, games, import_id, username, month),
                             done=saved, failed=self._failed_batch, change="import")

        self.api.month_games(self.username, month, received)

    def _after_close(self, store, status):
        store.set_sync_state("chesscom", self.username, status=status)
