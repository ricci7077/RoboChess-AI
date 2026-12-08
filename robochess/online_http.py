"""Trasporto HTTPS asincrono per Qt, con flussi NDJSON."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
import json
from time import monotonic, time
from urllib.parse import urlencode

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest


USER_AGENT = b"RoboChess AI/0.4.7 (+https://github.com/ricci7077/RoboChess-AI)"
MAX_RESPONSE = 12 * 1024 * 1024
MAX_LINE = 1024 * 1024


@dataclass(frozen=True)
class Response:
    status: int = 0
    body: bytes = b""
    headers: dict = field(default_factory=dict)
    problem: str = ""
    sent: bool = True

    @property
    def ok(self):
        return 200 <= self.status < 300 and not self.problem

    @property
    def uncertain(self):
        return self.sent and (self.status == 0 or self.status >= 500 or bool(self.problem and self.status < 400))

    def json(self):
        return json.loads(self.body)

    @property
    def message(self):
        if self.problem:
            return self.problem
        detail = {
            400: "Richiesta rifiutata", 401: "Token scaduto, revocato o non valido",
            403: "Permessi insufficienti o operazione vietata", 404: "Risorsa non disponibile",
            429: "Limite di richieste. Attendere almeno un minuto",
        }.get(self.status, "Errore del servizio")
        return f"{detail} (HTTP {self.status})."


class NDJSON:
    def __init__(self):
        self.buffer = b""

    def feed(self, chunk, *, final=False):
        lines = (self.buffer + chunk).split(b"\n")
        self.buffer = b"" if final else lines.pop()
        if len(self.buffer) > MAX_LINE:
            raise ValueError("Record NDJSON troppo grande")
        for line in lines:
            if len(line) > MAX_LINE:
                raise ValueError("Record NDJSON troppo grande")
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("Record NDJSON non valido")
                yield value


class Request:
    def __init__(self, path, done, *, token, form, body, accept, headers, record, opened, permitted):
        self.path = path
        self.done = done
        self.token = token
        self.form = form
        self.body = body
        self.accept = accept
        self.headers = headers
        self.record = record
        self.opened = opened
        self.permitted = permitted
        self.reply = None
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        if self.reply is not None:
            self.reply.abort()


class OnlineHTTP(QObject):
    """Una coda REST per host, oltre agli stream persistenti richiesti dalla Board API."""

    def __init__(self, origin, parent=None):
        super().__init__(parent)
        self.origin = origin
        self.manager = QNetworkAccessManager(self)
        self._queue = deque()
        self._rest = None
        self._running = set()
        self.retry_at = 0.
        self.closed = False

    def send(self, path, done, *, token="", form=None, body=None, accept="application/json",
             headers=None, record=None, opened=None, permitted=None):
        job = Request(path, done, token=token, form=form, body=body, accept=accept,
                      headers=headers or {}, record=record, opened=opened, permitted=permitted)
        if record is not None:
            self._start(job)
        else:
            self._queue.append(job)
            self._pump()
        return job

    def request_delay_ms(self):
        return max(0, int((self.retry_at - monotonic()) * 1000) + 1)

    def _pump(self):
        while not self.closed and self._rest is None and self._queue:
            job = self._queue.popleft()
            if not job.cancelled:
                self._rest = job
                self._start(job)

    def _start(self, job):
        response = None
        if self.closed:
            response = Response(problem="Connessione chiusa.", sent=False)
        elif self.request_delay_ms():
            response = Response(429, problem="Attesa imposta dal servizio (HTTP 429).", sent=False)
        elif job.permitted is not None and not job.permitted():
            response = Response(problem="Invio annullato perché la partita non è sincronizzata.", sent=False)
        if response is not None:
            QTimer.singleShot(0, self, lambda: self._finish_job(job, response))
            return
        request = QNetworkRequest(QUrl(self.origin + job.path))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setTransferTimeout(25000 if job.record is not None else 15000)
        request.setRawHeader(b"User-Agent", USER_AGENT)
        request.setRawHeader(b"Accept", job.accept.encode("ascii"))
        for key, value in job.headers.items():
            request.setRawHeader(key, value)
        if job.token:
            request.setRawHeader(b"Authorization", b"Bearer " + job.token.encode("ascii"))
        if job.form is not None:
            request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/x-www-form-urlencoded")
            reply = self.manager.post(request, urlencode(job.form).encode("ascii"))
        elif job.body is not None:
            request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "text/plain")
            reply = self.manager.post(request, job.body)
        else:
            reply = self.manager.get(request)
        job.reply = reply
        self._running.add(job)
        payload = bytearray()
        ndjson = NDJSON() if job.record is not None else None
        problem = ""
        announced = False

        def status():
            return reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0

        def metadata():
            nonlocal announced
            if not announced and not job.cancelled and 200 <= status() < 300:
                announced = True
                if job.opened is not None:
                    job.opened()

        def consume(*, final=False):
            nonlocal problem
            if job.cancelled or problem:
                return
            data = bytes(reply.readAll())
            try:
                if ndjson is not None and 200 <= status() < 300:
                    for record in ndjson.feed(data, final=final):
                        if job.cancelled:
                            return
                        job.record(record)
                elif len(payload) + len(data) <= MAX_RESPONSE:
                    payload.extend(data)
                else:
                    raise ValueError("Dimensione della risposta")
            except (ValueError, KeyError, TypeError, AttributeError):
                problem = "Risposta online non valida."
                if not final:
                    reply.abort()

        def complete():
            code = status()
            if not job.cancelled:
                metadata()
                consume(final=True)
            headers = {bytes(key).lower(): bytes(value) for key, value in reply.rawHeaderPairs()}
            if code == 429:
                self._rate_limit(headers.get(b"retry-after", b""))
            error = reply.error()
            message = problem
            if not message and (not code or 200 <= code < 300) and error != reply.NetworkError.NoError:
                message = ("Connessione scaduta." if error == reply.NetworkError.TimeoutError
                           else "Connessione con il servizio interrotta.")
            job.reply = None
            self._running.discard(job)
            reply.deleteLater()
            self._finish_job(job, Response(code, bytes(payload), headers, message))

        reply.metaDataChanged.connect(metadata)
        reply.readyRead.connect(consume)
        reply.finished.connect(complete)

    def _rate_limit(self, retry_after):
        try:
            seconds = int(retry_after)
        except ValueError:
            try:
                seconds = parsedate_to_datetime(retry_after.decode("ascii")).timestamp() - time()
            except (ValueError, OverflowError, OSError):
                seconds = 0
        self.retry_at = max(self.retry_at, monotonic() + max(seconds, 60))

    def _finish_job(self, job, response):
        try:
            if not self.closed and not job.cancelled:
                job.done(response)
        finally:
            if self._rest is job:
                self._rest = None
            self._pump()

    def close(self):
        self.closed = True
        self._queue.clear()
        for job in tuple(self._running):
            job.cancel()
