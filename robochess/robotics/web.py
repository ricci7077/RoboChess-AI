"""Vista locale della configurazione. Le richieste passano dal thread Qt."""
from __future__ import annotations

from concurrent.futures import Future, TimeoutError
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import compare_digest, token_urlsafe
from threading import Thread
from urllib.parse import parse_qs

from PySide6.QtCore import QObject, Qt, Signal


class RobotWebView(QObject):
    dispatch = Signal(object, object)

    def __init__(self, window, switch):
        super().__init__(window)
        self.window = window
        self.switch = switch
        self.dispatch.connect(self.process, Qt.ConnectionType.QueuedConnection)
        token = token_urlsafe(32)
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def respond(self, code, text, content_type="text/plain; charset=utf-8"):
                body = text.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(body)

            def route(self, selection=None):
                if self.path != "/" or self.headers.get("Host") != bridge.host:
                    self.respond(404, "Pagina non disponibile.")
                    return
                result = Future()
                bridge.dispatch.emit(selection, result)
                try:
                    active, message = result.result(timeout=12)
                except TimeoutError:
                    result.cancel()
                    self.respond(503, "RoboChess occupato.")
                    return
                options = "".join(
                    f'<option value="{k}" {"selected" if k == active else ""}>{label}</option>'
                    for k, label in (("DESKTOP", "RoArm-M3-S — Appoggiato"),
                                     ("OVERHEAD", "RoArm-M3-S — Sospeso")))
                self.respond(409 if message else 200, f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RoboChess AI · Configurazione robotica</title>
<style>body{{font:1rem system-ui;color:#e5ebf6;background:#141a24;margin:0}}
main{{max-width:35rem;margin:12vh auto;padding:1.5rem}}form{{display:grid;gap:1rem}}
select,button{{font:inherit;padding:.75rem;border-radius:.4rem}}button{{background:#2461d8;color:white;border:0}}</style>
<main><h1>Configurazione robotica</h1><p>Attiva: {escape(active)} · Simulazione</p>
<p role="status">{escape(message)}</p><form method="post">
<label for="mode">RoArm-M3-S</label><select id="mode" name="mode">{options}</select>
<input type="hidden" name="token" value="{token}"><button>Applica configurazione</button></form>
<p><a href="/" style="color:#9bc3ff">Aggiorna stato</a></p></main></html>""", "text/html; charset=utf-8")

            def do_GET(self):
                self.route()

            def do_POST(self):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= size <= 512:
                        raise ValueError
                    self.connection.settimeout(2)
                    raw = self.rfile.read(size)
                    if self.headers.get("Host") != bridge.host or self.headers.get("Origin") != bridge.url.rstrip("/"):
                        self.respond(403, "Origine non autorizzata.")
                        return
                    body = parse_qs(raw.decode("ascii"), strict_parsing=True)
                    sent, = body.get("token", ())
                    mode, = body.get("mode", ())
                    if not compare_digest(sent, token) or mode not in ("DESKTOP", "OVERHEAD"):
                        raise ValueError
                except (ValueError, UnicodeError, OSError):
                    self.respond(400, "Richiesta non valida.")
                    return
                self.route(mode)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.url = f"http://{self.host}/"
        self.thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval":.1}, daemon=True)
        self.thread.start()

    def process(self, mode, result):
        if not result.set_running_or_notify_cancel():
            return
        message = ""
        if mode is not None:
            try:
                if self.window.session.game.board.move_stack:
                    raise ValueError("Termina la partita aperta nella finestra desktop prima del cambio.")
                self.switch(mode)
            except (ValueError, OSError, RuntimeError) as error:
                message = str(error)
        result.set_result((self.window.session.sim.profile.configuration, message))

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
