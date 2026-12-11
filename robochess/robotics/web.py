"""Vista locale della configurazione. Le richieste passano dal thread Qt."""
from __future__ import annotations

from concurrent.futures import Future, TimeoutError
from gzip import compress
from html import escape
import json
from .hybrid import CONFIGURATIONS, HYBRID, PRINTED, configuration_id, envelope_vertices, mount_heights
from .hybrid_controls import DOCUMENTS, EXPERIMENTAL, FIELDS, FLAGS, camera_status, document_path, values as hybrid_values
from .printed_controls import (
    EXPORT_FORMATS, FRAME_FIELD_GROUPS, FRAME_FIELDS, OPERATIONS, PRINTER_OVERRIDE_KEYS, PrintedSettings, StructuralDisplay, control,
    current_settings, decode_settings, export_report, structural_display,
)
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import compare_digest, token_urlsafe
from threading import Thread
from urllib.parse import parse_qs

from PySide6.QtCore import QObject, Qt, Signal
from ..design import WEB_STYLE

from ..teach import MAX_PROFILE_BYTES
from ..teach_web import page as teach_page
from ..protocol import ArmFault
from ..robot_diagnostics_views import diagnostics_page
from ..guided_calibration_views import guided_page
from ..coach_qt import TITLE as COACH_TITLE
from ..online_web import page as online_page, snapshot as online_snapshot
from ..analysis_web import page as analysis_page
from ..archive_web import page as archive_page
from ..fair_play import FAIR_PLAY_MESSAGE, fair_play


def coach_page(state, _token, _message):
    return f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{COACH_TITLE}</title>
<style>{WEB_STYLE}
main{{max-width:45rem;margin:10vh auto;padding:1.5rem}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}}</style>
<main><h1>{COACH_TITLE}</h1>
<p>{escape(state["mode"])}</p><p role="status">{escape(state["status"])}</p>
<pre>{escape(state["result"])}</pre>
<p><a href="/allenatore">Aggiorna risultato</a> · <a href="/">Configurazione locale</a></p>
</main></html>"""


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


def hybrid_plan(profile):
    """Top projection of the active solid envelopes and the playing surfaces."""
    bounds = [(box[:, :2].min(axis=0), box[:, :2].max(axis=0)) for box in envelope_vertices(profile)]
    center = profile.a1
    along = tuple((b-a)/7 for a, b in zip(center, profile.square_xyz(7)))
    across = tuple((b-a)/7 for a, b in zip(center, profile.square_xyz(56)))
    margin = (profile.board_mm/profile.square_mm - 7)/2
    board = [(center[0]+x*along[0]+y*across[0], center[1]+x*along[1]+y*across[1])
             for x,y in ((-margin,-margin),(7+margin,-margin),(7+margin,7+margin),(-margin,7+margin))]
    seats = [profile.site_xyz(site)[:2] for site in profile.deposit_sites]
    home, camera = profile.home_xyz[:2], profile.hybrid_frame.camera[:2]
    points = [point for pair in bounds for point in pair] + board + seats + [home, camera]
    x, y = (min(point[i] for point in points)-20 for i in range(2))
    w, h = max(point[0] for point in points)+20-x, max(point[1] for point in points)+20-y
    steel = "".join(f'<rect x="{lo[0]:.2f}" y="{lo[1]:.2f}" width="{hi[0]-lo[0]:.2f}" '
                    f'height="{hi[1]-lo[1]:.2f}" fill="#9bc3ff" fill-opacity=".26"/>' for lo,hi in bounds)
    wells = "".join(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="11" fill="#70c6a9"/>' for a,b in seats)
    polygon = " ".join(f"{a:.2f},{b:.2f}" for a,b in board)
    return (f'<svg width="100%" height="340" viewBox="{x:.2f} {y:.2f} {w:.2f} {h:.2f}" role="img">'
            '<title>Pianta Hybrid attiva con tavola, depositi, parcheggio e webcam</title>'
            f'<polygon points="{polygon}" fill="#695743" stroke="#dac69e" stroke-width="2"/>'
            f'{steel}{wells}<circle cx="{home[0]}" cy="{home[1]}" r="12" fill="#7cb5fa"/>'
            f'<circle cx="{camera[0]}" cy="{camera[1]}" r="12" fill="#dcaaff"/></svg>')


def hybrid_form(profile, display, sight, token):
    values = hybrid_values(profile, display)
    heights = "".join(f'<option value="{height}" {"selected" if values["height"] == height else ""}>'
                      f'{str(height).replace(".", ",")} mm{" · nominale" if height == 567.5 else ""}</option>'
                      for height in mount_heights())
    fields = "".join(f'<label for="{key}">{label} (mm)</label><input id="{key}" name="{key}" '
                     f'inputmode="decimal" value="{values[key]}" required>' for key,label in FIELDS)
    flags = "".join(f'<label><input type="checkbox" name="{key}" value="1" '
                    f'{"checked" if values[key] else ""}> {label}</label>' for key,label in FLAGS)
    links = "".join(f'<li><a href="/ibrido/{key}">{label}</a></li>' for key,(label,_) in DOCUMENTS.items())
    return f'''<h2>Overhead Hybrid — Telaio metallico</h2><p>{EXPERIMENTAL}</p>
<p>{escape(sight)}</p>
{hybrid_plan(profile)}
<p>Posizioni attive · verde depositi, azzurro parcheggio, viola webcam.</p>
<form method="post"><div class="frame-fields"><label for="height">Piano di montaggio</label>
<select id="height" name="height">{heights}</select>{fields}</div>{flags}
<input type="hidden" name="token" value="{token}">
<button name="hybrid" value="apply">Applica parametri Hybrid</button>
<button name="hybrid" value="reset" formnovalidate>Ripristina nominale</button></form>
<details><summary>Documenti P01</summary><ul>{links}</ul></details>'''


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
                body = text if isinstance(text, bytes) else text.encode("utf-8")
                encodings = self.headers.get("Accept-Encoding", "").lower().split(",")
                encoded = (attachment is not None and content_type.startswith("application/json")
                           and any(token.strip()=="gzip" for token in encodings))
                if encoded:
                    body = compress(body)
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                if attachment is not None:
                    self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
                    self.send_header("Vary", "Accept-Encoding")
                if encoded:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
                self.end_headers()
                for start in range(0, len(body), 65536):
                    self.wfile.write(body[start:start+65536])

            def route(self, selection=None, *, report_only=False):
                target = report_path if report_only else "/"
                if self.path != target or self.headers.get("Host") != bridge.host:
                    self.respond(404, "Pagina non disponibile.")
                    return
                result = Future()
                bridge.dispatch.emit(selection, result)
                try:
                    active, message, config, analysis, hybrid = result.result(timeout=12)
                except TimeoutError:
                    result.cancel()
                    self.respond(503, "RoboChess occupato.")
                    return
                if report_only:
                    if active == PRINTED and isinstance(message, StructuralDisplay):
                        self.respond(200, message.data, "application/json; charset=utf-8",
                                     attachment="RoboChess-Overhead-struttura.json")
                    else:
                        self.respond(404, "Rapporto non disponibile.")
                    return
                options = "".join(
                    f'<option value="{k}" {"selected" if k == active else ""}>{label}</option>'
                    for k, label in CONFIGURATIONS)
                frame_form = ""
                if active == PRINTED:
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
                elif hybrid is not None:
                    frame_form = hybrid_form(*hybrid, token)
                if isinstance(message, StructuralDisplay):
                    status = (f'<p role="status">{escape(message.summary)}</p>'
                              f'<p><a href="{report_path}">Scarica dati del rapporto (JSON)</a></p>')
                else:
                    status = f'<p role="status">{escape(message[0] if isinstance(message,tuple) else message)}</p>'
                self.respond(409 if message and isinstance(message,tuple) else 200, f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RoboChess AI · Configurazione robotica</title>
<style>{WEB_STYLE}
main{{max-width:35rem;margin:12vh auto;padding:1.5rem}}form{{display:grid;gap:1rem}}
.frame-fields{{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:.5rem;padding:.75rem 0;align-items:center}}
textarea{{box-sizing:border-box;width:100%}}select,input,button{{font:inherit;padding:.75rem;border-radius:.4rem}}
select,input{{background:var(--control);color:var(--text);border:1px solid var(--border)}}
[role=status]{{white-space:pre-wrap;overflow-wrap:anywhere}}button{{background:var(--accent);color:var(--on-accent);border:0}}</style>
<main><h1>Configurazione robotica</h1><p>Attiva: {escape(active)} · Simulazione</p>
{status}<form method="post">
<label for="mode">RoArm-M3-S</label><select id="mode" name="mode">{options}</select>
<input type="hidden" name="token" value="{token}"><button>Applica configurazione</button></form>
{frame_form}<nav aria-label="Vista web locale"><p><a href="/teach">Teach &amp; Playback</a></p>
<p><a href="/diagnostica">Connessione e diagnostica robot</a></p>
<p><a href="/calibrazione">Calibrazione guidata intelligente</a></p>
<p><a href="/allenatore">Allenatore AI</a></p>
<p><a href="/online">Gioca online</a></p>
<p><a href="/archivio">Archivio partite (sola lettura)</a></p>
<p><a href="/analisi">Analisi delle partite (sola lettura)</a></p>
<p><a href="/">Aggiorna stato</a></p></nav></main></html>""", "text/html; charset=utf-8")

            def auxiliary_route(self, panel, action=None, fields=None):
                if self.headers.get("Host") != bridge.host:
                    self.respond(404, "Pagina non disponibile.")
                    return
                result = Future()
                bridge.dispatch.emit((panel, action, fields or {}), result)
                try:
                    status, state, message = result.result(timeout=12)
                except TimeoutError:
                    result.cancel()
                    self.respond(503, "RoboChess occupato.")
                    return
                if panel in ("teach", "calibration") and action == "export" and status == 200:
                    name = "Teach" if panel == "teach" else "Calibrazione"
                    self.respond(200, message, "application/json; charset=utf-8",
                                 attachment=f"{name}-{state['configuration']}.json")
                    return
                render = {"teach": teach_page, "diagnostics": diagnostics_page, "calibration": guided_page,
                          "coach": coach_page, "online": online_page, "archive": archive_page,
                          "analysis": analysis_page}[panel]
                self.respond(status, render(state, token, message), "text/html; charset=utf-8")

            def do_GET(self):
                if self.path == "/teach":
                    self.auxiliary_route("teach")
                    return
                if self.path == "/diagnostica":
                    self.auxiliary_route("diagnostics")
                    return
                if self.path == "/calibrazione":
                    self.auxiliary_route("calibration")
                    return
                if self.path == "/allenatore":
                    self.auxiliary_route("coach")
                    return
                if self.path == "/online":
                    self.auxiliary_route("online")
                    return
                if self.path == "/archivio":
                    self.auxiliary_route("archive")
                    return
                if self.path == "/analisi":
                    self.auxiliary_route("analysis")
                    return
                if self.path == f"/calibrazione/export?token={token}":
                    self.auxiliary_route("calibration", "export")
                    return
                if self.path == f"/teach/export?token={token}":
                    self.auxiliary_route("teach", "export")
                    return
                if self.path.startswith("/ibrido/") and self.headers.get("Host") == bridge.host:
                    try:
                        asset = document_path(self.path.removeprefix("/ibrido/"))
                        data = asset.read_bytes()
                    except (ValueError, OSError):
                        self.respond(404, "Documento non disponibile.")
                        return
                    content_types = {".svg": "image/svg+xml", ".md": "text/plain; charset=utf-8",
                                     ".json": "application/json; charset=utf-8"}
                    mime = content_types.get(asset.suffix)
                    self.respond(200, data, mime or "application/octet-stream",
                                 attachment=None if mime else asset.name)
                    return
                self.route(report_only=self.path==report_path)

            def do_POST(self):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    teaching = self.path == "/teach"
                    diagnostics = self.path == "/diagnostica"
                    calibrating = self.path == "/calibrazione"
                    read_only = self.path in ("/allenatore", "/online", "/archivio", "/analisi")
                    if not (0 if read_only else 1) <= size <= (3*MAX_PROFILE_BYTES + 4096 if teaching else 4096):
                        raise ValueError
                    self.connection.settimeout(2)
                    raw = self.rfile.read(size)
                    if read_only:
                        self.respond(405, "La vista locale è in sola lettura.")
                        return
                    if self.headers.get("Host") != bridge.host or self.headers.get("Origin") != bridge.url.rstrip("/"):
                        self.respond(403, "Origine non autorizzata.")
                        return
                    extra_page = teaching or diagnostics or calibrating
                    body = parse_qs(raw.decode("ascii"), strict_parsing=True, keep_blank_values=extra_page,
                                    errors="strict", max_num_fields=16 if extra_page else None)
                    sent, = body.get("token", ())
                    if not compare_digest(sent,token):
                        raise ValueError
                    if extra_page:
                        fields = {}
                        for key, values in body.items():
                            value, = values
                            fields[key] = value
                        action = fields.pop("action")
                        if diagnostics:
                            self.auxiliary_route("diagnostics", action, fields)
                            return
                        if action == "export" or (action == "import" and "payload" not in fields):
                            raise ValueError
                        if action.startswith("select:"):
                            _, fields["site"] = action.split(":", 1)
                            action = "select"
                        elif action == "deposit":
                            fields["site"] = fields["deposit"]
                            action = "select"
                        elif calibrating and action == "select-deposit":
                            fields["site"] = fields["deposit"]
                            action = "select"
                        self.auxiliary_route("calibration" if calibrating else "teach", action, fields)
                        return
                    if "hybrid" in body:
                        action, = body["hybrid"]
                        if action not in ("apply", "reset"):
                            raise ValueError
                        payload = {}
                        if action == "apply":
                            for key in ("height", *(key for key, _ in FIELDS)):
                                value, = body[key]
                                payload[key] = value
                            for key, _ in FLAGS:
                                if key in body and body[key] != ["1"]:
                                    raise ValueError
                                payload[key] = key in body
                        mode = ("hybrid", action, payload)
                    elif "operation" in body:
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
                        mode = configuration_id(mode)
                        if mode not in dict(CONFIGURATIONS):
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
        if isinstance(mode, tuple) and mode[0] == "coach":
            result.set_result((200, self.window.coach_web_snapshot(), ""))
            return
        if isinstance(mode, tuple) and mode[0] == "online":
            result.set_result((200, online_snapshot(self.window.online), ""))
            return
        if isinstance(mode, tuple) and mode[0] in ("archive", "analysis"):
            self.process_archive(result, mode[0])
            return
        if isinstance(mode, tuple) and mode[0] == "teach":
            _, action, fields = mode
            result.set_result(self.process_teach(action, fields))
            return
        if isinstance(mode, tuple) and mode[0] == "calibration":
            _, action, fields = mode
            result.set_result(self.process_calibration(action, fields))
            return
        if isinstance(mode, tuple) and mode[0] == "diagnostics":
            _, action, fields = mode
            diagnostics = self.window.robot_diagnostics
            try:
                message = diagnostics.dispatch(action, fields) if action is not None else ""
                result.set_result((200, diagnostics.snapshot(), message))
            except (ArmFault, ValueError, OSError) as error:
                result.set_result((409, diagnostics.snapshot(), str(error)))
            return
        message = ""
        if mode is not None:
            try:
                if isinstance(mode, tuple) and mode[0] == "hybrid":
                    _, action, changes = mode
                    message = self.window.apply_hybrid_controls(changes, reset=action == "reset")
                elif isinstance(mode,tuple):
                    operation, parameters, overrides = mode
                    settings = decode_settings(parameters,overrides)
                    frame = settings.frame
                    if operation=="struttura" or operation in EXPORT_FORMATS:
                        if self.window.session.sim.profile.configuration != PRINTED:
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
        elif self.printed_job is not None and self.window.session.sim.profile.configuration == PRINTED:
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
            if active==PRINTED and applied==form_settings:
                form_settings = draft
            else:
                self.printed_draft = None
        analysis = ""
        if active == PRINTED:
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
        hybrid = None
        if active == HYBRID:
            profile = self.window.session.sim.profile
            hybrid = profile, self.window.hybrid_display, camera_status(profile, self.window.session.arm_pose)
        result.set_result((active,message,config,analysis,hybrid))

    def process_archive(self, result, panel="archive"):
        """Archivio e analisi in sola lettura: letti nel thread dell'archivio, mai durante una partita online."""
        if fair_play.active:
            result.set_result((423, {"locked": True}, ""))
            return
        owner = self.window.analysis if panel == "analysis" else self.window.archive
        snapshot = owner.web_snapshot()

        def deliver(finished):
            if result.done():
                return
            error = finished.exception()
            if error is None and fair_play.active:
                result.set_result((423, {"locked": True}, ""))
            elif error is None:
                result.set_result((200, finished.result(), ""))
            else:
                message = FAIR_PLAY_MESSAGE if fair_play.active else f"Archivio non disponibile: {error}"
                result.set_result((503, {}, message))

        snapshot.add_done_callback(deliver)

    def process_teach(self, action, fields):
        state = None
        try:
            self.window.bind_teach()
            controller = self.window.teach
            state = controller.snapshot()
            if action is None:
                return 200, state, ""
            if action == "export":
                return 200, state, controller.export()
            if fields.get("signature") != controller.signature:
                raise ValueError("Configurazione o geometria cambiata. Verifica il profilo attivo.")
            if not action:
                raise ValueError("Operazione Teach sconosciuta.")
            message = controller.dispatch(action, fields)
            return 200, controller.snapshot(), message
        except (ValueError, OSError, RuntimeError) as error:
            return 409, self.window.teach.snapshot() if state is not None else None, str(error)

    def process_calibration(self, action, fields):
        state = None
        try:
            state = self.window.guided_state()
            if action is None:
                return 200, state, ""
            if action == "export":
                mapping = self.window.guided_export(state["signature"])
                return 200, state, json.dumps(mapping, ensure_ascii=False, indent=2, allow_nan=False)
            message = self.window.run_guided(action, fields, web=True)
            return 200, self.window.guided_state(), message
        except (ValueError, OSError, RuntimeError) as error:
            return 409, self.window.guided.snapshot() if state is not None else None, str(error)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
