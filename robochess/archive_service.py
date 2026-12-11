"""Servizio condiviso dell'archivio: un thread dedicato con la propria connessione SQLite e un ponte Qt.

Tutte le letture e scritture passano da `ArchiveService.submit`, che esegue una funzione `fn(store, ...)` nel
thread dell'archivio. Il thread Qt non apre mai il database e non attende le scritture.
"""
from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import uuid

from PySide6.QtCore import QObject, Signal

from .archive_db import ArchiveError
from .archive_stats import ArchiveStatistics
from .archive_store import ArchiveStore, default_paths
from .fair_play import FAIR_PLAY_MESSAGE, FairPlayError, fair_play


class ArchiveService:
    def __init__(self, path: Path | None = None, backups: Path | None = None):
        default_db, default_backups = default_paths()
        self.path = Path(path) if path else default_db
        self.backups = Path(backups) if backups else default_backups
        self.session = uuid.uuid4().hex
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="robochess-archive")
        self._store: ArchiveStore | None = None
        self.closed = False
        self.problem = ""

    def _open(self) -> ArchiveStore:
        if self._store is None:
            self._store = ArchiveStore.open(self.path, backups=self.backups)
        return self._store

    def _run(self, fn, guarded, args, kwargs):
        if guarded:
            fair_play.require_local()
        result = fn(self._open(), *args, **kwargs)
        if guarded:
            fair_play.require_local()
        return result

    def submit(self, fn, *args, guarded: bool = False, **kwargs) -> Future:
        """`guarded=True` per le letture che forniscono materiale scacchistico: bloccate dal Fair Play."""
        if self.closed:
            future = Future()
            future.set_exception(ArchiveError("Archivio chiuso."))
            return future
        return self.executor.submit(self._run, fn, guarded, args, kwargs)

    def startup(self, store: ArchiveStore) -> dict:
        """Avvio: partite rimaste «in corso» e importazioni aperte da un'esecuzione precedente, backup automatico."""
        recovered = store.mark_stale_in_progress(self.session)
        stopped = store.interrupted_imports()
        backup = problem = None
        try:
            backup = store.auto_backup(self.backups)
        except (OSError, ArchiveError) as exc:
            problem = f"Backup automatico non riuscito: {exc}"
        return {"recovered": recovered, "imports": stopped, "backup": backup, "problem": problem,
                "active_profile": store.active_profile_id(), "profiles": store.profiles()}

    def start(self) -> Future:
        return self.submit(self.startup)

    def close(self, timeout: float | None = 10) -> None:
        """Attende le scritture in coda, poi chiude la connessione nel suo thread."""
        if self.closed:
            return
        self.closed = True

        def finish():
            if self._store is not None:
                self._store.close()
                self._store = None

        self.executor.submit(finish)
        self.executor.shutdown(wait=True, cancel_futures=False)


class ArchiveClient(QObject):
    """Consegna nel thread Qt i risultati del servizio. Le letture protette vengono scartate se nel frattempo
    è iniziata una partita online."""
    delivered = Signal(object)
    changed = Signal(str)
    error = Signal(str)

    def __init__(self, service: ArchiveService, parent=None):
        super().__init__(parent)
        self.service = service
        self.delivered.connect(self._deliver)

    def call(self, fn, *args, done=None, failed=None, guarded: bool = False, change: str = "", **kwargs) -> Future:
        future = self.service.submit(fn, *args, guarded=guarded, **kwargs)
        future.add_done_callback(lambda finished: self.delivered.emit((finished, done, failed, guarded, change)))
        return future

    def _deliver(self, item):
        future, done, failed, guarded, change = item
        if future.cancelled():
            return
        exception = future.exception()
        if exception is None and guarded and fair_play.active:
            exception = FairPlayError(FAIR_PLAY_MESSAGE)
        if exception is not None:
            message = str(exception) if isinstance(exception, (ArchiveError, FairPlayError, ValueError, OSError)) \
                else f"Errore dell’archivio: {exception}"
            if failed is not None:
                failed(message)
            else:
                self.error.emit(message)
            return
        if done is not None:
            done(future.result())
        if change:
            self.changed.emit(change)

    def statistics(self, selection, done, failed=None) -> Future:
        return self.call(lambda store: ArchiveStatistics(store).report(selection), done=done, failed=failed,
                         guarded=True)
