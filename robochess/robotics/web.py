"""Vista locale della configurazione. Le richieste passano dal thread Qt."""
from __future__ import annotations

from concurrent.futures import Future, TimeoutError
from gzip import compress
from html import escape
from .printed_controls import (
    EXPORT_FORMATS, FRAME_FIELD_GROUPS, FRAME_FIELDS, OPERATIONS, PRINTER_OVERRIDE_KEYS, PrintedSettings, StructuralDisplay, control,
    current_settings, decode_settings, export_report, structural_display,
)
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import compare_digest, token_urlsafe
from threading import Thread
from urllib.parse import parse_qs

from PySide6.QtCore import QObject, Qt, Signal


def frame_editors(config):
    values = decode_settings(config).values()
    groups = []
    for title,fields in FRAME_FIELD_GROUPS:
        opened = " open" if not groups else ""
        editors = []
        for field in fields:
            name = escape(field.key)
            label = escape(field.label)
            suggestion = escape(field.suggestion(values))
            if field.choices:
                options = "".join(f'<option value="{escape(token)}">{escape(text)}</option>'
                                  for token,text in field.choices)
                editor = (f'<select id="{name}" name="{name}"><option value="">Dal profilo · {suggestion}</option>'
                          f'{options}</select>')
            else:
                inputmode = "text" if field.key in PRINTER_OVERRIDE_KEYS else "decimal"
                editor = f'<input id="{name}" name="{name}" inputmode="{inputmode}" placeholder="{suggestion}">'
            editors.append(f'<label for="{name}">{label}</label>{editor}')
        groups.append(f'<details{opened}><summary>{escape(title)}</summary><div class="frame-fields">'
                      f'{"".join(editors)}</div></details>')
    return "".join(groups)


class RobotWebView(QObject):
    dispatch = Signal(object, object)

    def __init__(self, window, switch):
        super().__init__(window)
        self.window = window
        self.switch = switch
        self.printed_job = None
        self.printed_pending = ""
        self.printed_draft = None
        self.dispatch.connect(self.process, Qt.ConnectionType.QueuedConnection)
        token = token_urlsafe(32)
        report_path = f"/?rapporto={token}"
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def respond(self, code, text, content_type="text/plain; charset=utf-8", *, attachment=None):
                body = text.encode("utf-8")
                encodings = self.headers.get("Accept-Encoding", "").lower().split(",")
                encoded = attachment is not None and any(token.strip()=="gzip" for token in encodings)
                if encoded:
                    body = compress(body)
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                if attachment is not None:
                    self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
                    self.send_header("Vary", "Accept-Encoding")
                if encoded:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(body)

            def route(self, selection=None, *, report_only=False):
                target = report_path if report_only else "/"
                if self.path != target or self.headers.get("Host") != bridge.host:
                    self.respond(404, "Pagina non disponibile.")
                    return
                result = Future()
                bridge.dispatch.emit(selection, result)
                try:
                    active, message, config, analysis = result.result(timeout=12)
                except TimeoutError:
                    result.cancel()
                    self.respond(503, "RoboChess occupato.")
                    return
                if report_only:
                    if active == "OVERHEAD" and isinstance(message, StructuralDisplay):
                        self.respond(200, message.data, "application/json; charset=utf-8",
                                     attachment="RoboChess-Overhead-struttura.json")
                    else:
                        self.respond(404, "Rapporto non disponibile.")
                    return
                options = "".join(
                    f'<option value="{k}" {"selected" if k == active else ""}>{label}</option>'
                    for k, label in (("DESKTOP", "RoArm-M3-S — Appoggiato"),
                                     ("OVERHEAD", "RoArm-M3-S — Sospeso")))
                frame_form = ""
                if active == "OVERHEAD":
                    actions = "".join(f'<option value="{action}">{escape(label)}</option>'
                                      for action,label in OPERATIONS.items())
                    frame_form = f'''<h2>Overhead — Struttura 100% stampata in 3D</h2>
<p role="status">{escape(analysis)}</p>
<form method="post"><p>I campi vuoti usano il profilo JSON.</p>
{frame_editors(config)}
<details><summary>Profilo JSON</summary><label for="frame">Parametri avanzati</label>
<textarea name="frame" id="frame" rows="16">{escape(config)}</textarea></details>
<label for="operation">Operazione</label><select id="operation" name="operation">{actions}</select>
<input type="hidden" name="token" value="{token}"><button>Esegui</button></form>'''
                if isinstance(message, StructuralDisplay):
                    status = (f'<p role="status">{escape(message.summary)}</p>'
                              f'<p><a href="{report_path}">Scarica dati del rapporto (JSON)</a></p>')
                else:
                    status = f'<p role="status">{escape(message[0] if isinstance(message,tuple) else message)}</p>'
                self.respond(409 if message and isinstance(message,tuple) else 200, f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RoboChess AI · Configurazione robotica</title>
<style>body{{font:1rem system-ui;color:#e5ebf6;background:#141a24;margin:0}}
main{{max-width:35rem;margin:12vh auto;padding:1.5rem}}form{{display:grid;gap:1rem}}
a{{color:#9bc3ff}}.frame-fields{{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:.5rem;padding:.75rem 0;align-items:center}}
textarea{{box-sizing:border-box;width:100%}}select,input,button{{font:inherit;padding:.75rem;border-radius:.4rem}}[role=status]{{white-space:pre-wrap;overflow-wrap:anywhere}}button{{background:#2461d8;color:white;border:0}}</style>
<main><h1>Configurazione robotica</h1><p>Attiva: {escape(active)} · Simulazione</p>
{status}<form method="post">
<label for="mode">RoArm-M3-S</label><select id="mode" name="mode">{options}</select>
<input type="hidden" name="token" value="{token}"><button>Applica configurazione</button></form>
{frame_form}<p><a href="/" style="color:#9bc3ff">Aggiorna stato</a></p></main></html>""", "text/html; charset=utf-8")

            def do_GET(self):
                self.route(report_only=self.path==report_path)

            def do_POST(self):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= size <= 4096:
                        raise ValueError
                    self.connection.settimeout(2)
                    raw = self.rfile.read(size)
                    if self.headers.get("Host") != bridge.host or self.headers.get("Origin") != bridge.url.rstrip("/"):
                        self.respond(403, "Origine non autorizzata.")
                        return
                    body = parse_qs(raw.decode("ascii"), strict_parsing=True)
                    sent, = body.get("token", ())
                    if not compare_digest(sent,token):
                        raise ValueError
                    if "operation" in body:
                        action, = body["operation"]
                        params, = body["frame"]
                        if action not in OPERATIONS:
                            raise ValueError
                        overrides = {}
                        for key in FRAME_FIELDS.keys() & body.keys():
                            value, = body[key]
                            overrides[key] = value
                        mode = (action,params,overrides)
                    else:
                        mode, = body.get("mode", ())
                        if mode not in ("DESKTOP","OVERHEAD"):
                            raise ValueError
                except (ValueError, KeyError, UnicodeError, OSError):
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
                if isinstance(mode,tuple):
                    operation, parameters, overrides = mode
                    settings = decode_settings(parameters,overrides)
                    frame = settings.frame
                    if operation=="struttura" or operation in EXPORT_FORMATS:
                        if self.window.session.sim.profile.configuration != "OVERHEAD":
                            raise ValueError("Seleziona Overhead prima di eseguire l'operazione.")
                        if self.printed_job is not None and not self.printed_job.done():
                            raise ValueError("Un'operazione sul telaio è già in corso.")
                        if operation == "struttura":
                            self.printed_job = self.window.executor.submit(structural_display,frame)
                            self.printed_pending = "Analisi strutturale in corso."
                        else:
                            self.printed_job = self.window.executor.submit(export_report,operation,frame)
                            self.printed_pending = "Esportazione in corso."
                        message = self.printed_pending + " Aggiorna stato per vedere il risultato."
                    else:
                        message = control(self.window,operation,settings)
                    applied = current_settings(self.window)
                    self.printed_draft = (applied,settings) if applied!=settings else None
                else:
                    if self.window.session.game.board.move_stack:
                        raise ValueError("Termina la partita aperta nella finestra desktop prima del cambio.")
                    self.switch(mode)
            except (ValueError, OSError, RuntimeError) as error:
                message = (str(error),)
        elif self.printed_job is not None and self.window.session.sim.profile.configuration == "OVERHEAD":
            if self.printed_job.done():
                try:
                    message = self.printed_job.result()
                except (ValueError,OSError,RuntimeError) as error:
                    message = (str(error),)
            else:
                message = self.printed_pending
        active = self.window.session.sim.profile.configuration
        form_settings = current_settings(self.window)
        if self.printed_draft is not None:
            applied,draft = self.printed_draft
            if active=="OVERHEAD" and applied==form_settings:
                form_settings = draft
            else:
                self.printed_draft = None
        analysis = ""
        if active == "OVERHEAD":
            panel = self.window.hardware
            analysis = panel.status.text()
            if panel.future is None and panel.result is not None:
                survey = panel.result
                cells = sum(cell.transfer for cell in survey.cells)
                deposits = sum(slot.transfer and slot.recoverable for slot in survey.deposits)
                frame = survey.profile.printed_frame
                height = f" · altezza del telaio {frame.height:g} mm" if frame else ""
                analysis += (f"\nSequenze complete su {cells}/{len(survey.cells)} caselle · "
                             f"{deposits}/{len(survey.deposits)} depositi bidirezionali{height}.")
                if frame is not None and frame != form_settings.frame:
                    form_settings = PrintedSettings(frame, survey.profile.mount_correction)
                    analysis += "\nIl modulo contiene il profilo suggerito. Applica al simulatore per usarlo."
        config = form_settings.to_json()
        result.set_result((active,message,config,analysis))

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
