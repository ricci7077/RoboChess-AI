"""Blocco condiviso da tutti gli ingressi all'assistenza scacchistica."""
from contextlib import contextmanager
from threading import RLock


FAIR_PLAY_MESSAGE = "PARTITA ONLINE — FAIR PLAY ATTIVO"


class FairPlayError(RuntimeError):
    pass


class FairPlay:
    def __init__(self):
        self._lock = RLock()
        self._owners = set()
        self._jobs = set()

    @property
    def active(self):
        with self._lock:
            return bool(self._owners)

    def set(self, owner, active):
        with self._lock:
            was_active = bool(self._owners)
            if active:
                self._owners.add(owner)
            else:
                self._owners.discard(owner)
            jobs = tuple(self._jobs) if active and not was_active else ()
        for cancel in jobs:
            cancel()

    def require_local(self):
        if self.active:
            raise FairPlayError(FAIR_PLAY_MESSAGE)

    @contextmanager
    def calculation(self, cancel):
        with self._lock:
            self.require_local()
            self._jobs.add(cancel)
        try:
            yield
            self.require_local()
        finally:
            with self._lock:
                self._jobs.discard(cancel)


fair_play = FairPlay()
