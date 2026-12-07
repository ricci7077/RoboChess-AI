"""Server-rendered controls and trajectory preview for the local web app."""
from html import escape

import chess

from .teach import JOINTS, PIECES, REFERENCES, STAGES, TITLE, PoseKey, deposit_label, describe_pose


def trajectory(points, vertical_axis):
    pairs = [(point[0], point[vertical_axis]) for point in points]
    lo_x, lo_y = map(min, zip(*pairs))
    hi_x, hi_y = map(max, zip(*pairs))
    scale = min(280/max(hi_x-lo_x, 1), 104/max(hi_y-lo_y, 1))
    mapped = [(160+(x-(lo_x+hi_x)/2)*scale, 68-(y-(lo_y+hi_y)/2)*scale) for x, y in pairs]
    polyline = " ".join(f"{x:.2f},{y:.2f}" for x, y in mapped)
    start, end = mapped[0], mapped[-1]
    projection = "XY" if vertical_axis == 1 else "XZ"
    return (f'<svg viewBox="0 0 320 136" width="100%" role="img" aria-label="Proiezione {projection}">'
            f'<text x="8" y="18" fill="#e5ebf6">{projection}</text>'
            f'<polyline points="{polyline}" fill="none" stroke="#9bc3ff" stroke-width="2"/>'
            f'<circle cx="{start[0]:.2f}" cy="{start[1]:.2f}" r="5" fill="#e5ebf6"/>'
            f'<circle cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="4" fill="#70c6a9"/></svg>')


def page(state, token, message):
    title = escape(TITLE)
    refresh = '<meta http-equiv="refresh" content="1;url=/teach">' if state and state["busy"] else ""
    header = f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>{refresh}
<style>
body{{font:1rem system-ui;color:#e5ebf6;background:#141a24;margin:0}}
main{{max-width:64rem;margin:2rem auto;padding:0 1rem}}
a{{color:#9bc3ff}}button,select,input,textarea{{font:inherit;border-radius:.35rem;padding:.45rem}}
button{{background:#2461d8;color:white;border:1px solid transparent;cursor:pointer}}
button[disabled]{{opacity:.55;cursor:default}}fieldset{{margin:.75rem 0;border:1px solid #53627a}}
.content,.views{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,23rem),1fr));gap:1rem}}
.board{{display:grid;grid-template-columns:repeat(8,1fr);gap:2px}}
.board button{{padding:.42rem .1rem;background:#3d526e;color:white}}
.board .light{{background:#b4c3d6;color:#17233a}}.board button[aria-pressed=true]{{outline:2px solid #6be3be;z-index:1}}
.row{{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap;margin:.45rem 0}}
.jog{{display:grid;gap:.3rem;grid-template-columns:1fr max-content max-content;align-items:center;margin:.45rem 0}}
textarea{{width:100%;box-sizing:border-box}}pre{{white-space:pre-wrap}}
svg{{background:#202b3b}}[role=status]{{overflow-wrap:anywhere}}
</style><main><p><a href="/">Configurazione robotica</a></p><h1>{title}</h1>
<p role="status">{escape(message)}</p>"""
    if state is None:
        return header + "</main></html>"
    site, stage, piece = (state[field] for field in ("site", "stage", "piece"))
    key = PoseKey(site, stage, piece)
    keys = set(state["keys"])
    sites = {key.site for key in keys}
    stored = key in keys
    status = "registrata" if stored else "mancante"
    if state["capture_method"] == "roarm-emulator":
        status += " da feedback emulato"
    busy = state["busy"]

    def button(label, action, *, enabled=True, attributes=""):
        disabled = busy if action != "stop" else not busy
        flag = " disabled" if disabled or not enabled else ""
        return f'<button name="action" value="{action}"{flag}{attributes}>{escape(label)}</button>'

    def options(items, current):
        return "".join(f'<option value="{escape(value)}"{" selected" if value == current else ""}>'
                       f'{escape(label)}</option>' for value, label in items)

    hidden = (f'<input type="hidden" name="token" value="{token}">'
              f'<input type="hidden" name="signature" value="{state["signature"]}">')
    squares = []
    for rank in range(7, -1, -1):
        for file in range(8):
            square = chess.square_name(chess.square(file, rank))
            label = square + (" ✓" if square in sites else "")
            attributes = (f' class="{"light" if (rank+file)%2 else "dark"}"'
                          f' aria-pressed="{str(site == square).lower()}"'
                          f' aria-label="{square} · {"registrata" if square in sites else "mancante"}"')
            squares.append(button(label, f"select:{square}", attributes=attributes))
    deposits = [(s, deposit_label(s, state["first"])) for s in state["deposits"]]
    references = [("", "Seleziona un deposito o un riferimento"),
                  *((s, label + (" ✓" if s in sites else "")) for s, label in (*REFERENCES.items(), *deposits))]
    jog = []
    for label, action in ([(axis.upper(), f"xyz:{axis}") for axis in "xyz"] +
                          [(f"J{i+1} {name}", f"joint:{i}") for i, name in enumerate(JOINTS)]):
        jog.append(f'<span>{label}</span>' + "".join(
            button(sign, f"{action}:{sign}", attributes=f' aria-label="{label} {sign}"') for sign in ("-", "+")))
    disabled = " disabled" if site in REFERENCES or busy else ""
    preview = ""
    if state["planned"]:
        preview = ('<h2>Traiettoria virtuale</h2><p>Bianco · partenza. Verde · arrivo.</p><div class="views">'
                   + "".join(trajectory(state["planned"], axis) for axis in (1, 2)) + "</div>")
    return header + f"""
<p>{state['configuration']} · Robot virtuale · {'In movimento' if busy else 'Fermo'}</p>
<form method="post" action="/teach">{hidden}<input type="hidden" name="site" value="{site}">
<div class="content"><section><h2>Postazioni · {len(sites)}/{66 + len(deposits)}</h2>
<p>✓ Almeno una posa registrata</p><div class="board">{''.join(squares)}</div>
<div class="row"><label for="deposit">Depositi e riferimenti</label>
<select id="deposit" name="deposit">{options(references, site)}</select>{button("Seleziona", "deposit")}</div>
<div class="row"><label for="stage">Tipo di posa</label>
<select id="stage" name="stage"{disabled}>{options(STAGES.items() if site in REFERENCES else
    ((k, v) for k, v in STAGES.items() if k != "reference"), stage)}</select>
<label for="piece">Tipo di pezzo</label><select id="piece" name="piece"{disabled}>{options(PIECES.items(), piece)}</select>
{button("Applica", "select", enabled=site not in REFERENCES)}</div>
<p>{escape(key.label)} · {status}</p>
<div class="row">{button("Registra", "record", enabled=not stored)}
{button("Aggiorna", "update", enabled=stored)}{button("Elimina", "delete", enabled=stored)}</div>
<div class="row">{button("Registra da emulatore", "record-feedback", enabled=not stored)}
{button("Aggiorna da emulatore", "update-feedback", enabled=stored)}
<a href="/diagnostica">Connessione e diagnostica</a></div>
<div class="row">{button("Richiama posa", "recall", enabled=stored)}
{button("Aggiungi alla sequenza", "queue", enabled=stored)}{button("Svuota", "clear")}</div>
<p>Sequenza · {escape(" → ".join(state["queue"]) or "vuota")}</p>
<div class="row">{button("Anteprima", "preview")}{button("Riproduci", "play")}{button("Arresta", "stop")}</div>
</section><section><h2>Posa attuale</h2><pre>{escape(describe_pose(state['pose']))}</pre>
<div class="row"><label for="mm">Passo cartesiano (mm)</label>
<input id="mm" name="mm" type="number" step=".1" min=".1" max="50" value="{state['mm']}">
<label for="deg">Passo articolare (°)</label>
<input id="deg" name="deg" type="number" step=".1" min=".1" max="30" value="{state['deg']}"></div>
<div class="jog">{''.join(jog)}</div>
<div class="row">{button("Apri pinza", "open")}{button("Chiudi pinza", "close")}
{button("Sopra il riferimento", "reference")}{button("Quota di presa", "contact")}</div>
<div class="row">{button("Salva", "save")}{button("Carica", "load")}
<a href="/teach/export?token={token}">Esporta JSON</a></div>
</section></div></form>{preview}
<details><summary>Importa profilo JSON</summary><form method="post" action="/teach">{hidden}
<p><label for="payload">Incolla il contenuto del profilo esportato</label></p>
<textarea name="payload" id="payload" rows="6" required></textarea>{button("Importa", "import")}
</form></details><p><a href="/teach">Aggiorna stato</a></p></main></html>"""
