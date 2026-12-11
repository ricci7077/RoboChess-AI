"""Vista web locale delle analisi complete, in sola lettura (stesso server 127.0.0.1 dell'archivio).

Mostra solo riepiloghi già salvati: nessun calcolo del motore, nessun comando, nessuna nota personale o percorso.
Durante una partita online la pagina risponde 423 e non contiene dati.
"""
from __future__ import annotations

from html import escape

from .analysis_metrics import ERRORS
from .analysis_model import PROFILE_LABELS
from .analysis_store import STATUS_LABELS
from .design import WEB_STYLE
from .fair_play import FAIR_PLAY_MESSAGE

TITLE = "RoboChess AI · Analisi delle partite"


def _accuracy(summary: dict, color: str) -> str:
    value = summary.get("sides", {}).get(color, {}).get("accuracy")
    return "—" if value is None else f"{value:.1f}".replace(".", ",")


def _date(value: str | None) -> str:
    return f"{value[8:10]}/{value[5:7]}/{value[0:4]}" if value and len(value) >= 10 else "—"


def _shell(body: str) -> str:
    return f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE}</title>
<style>{WEB_STYLE}
main{{max-width:62rem;margin:4vh auto;padding:1.5rem}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}
th,td{{text-align:left;padding:.35rem .5rem;border-bottom:1px solid var(--border);vertical-align:top}}</style>
<main><h1>Analisi delle partite</h1>
{body}
<p><a href="/analisi">Aggiorna</a> · <a href="/archivio">Archivio</a> · <a href="/">Configurazione locale</a></p>
</main></html>"""


def page(state: dict, _token: str = "", message: str = "") -> str:
    if state.get("locked"):
        return _shell(f'<p role="status">{escape(FAIR_PLAY_MESSAGE)}</p><p>Analisi, valutazioni e rapporti non '
                      "sono disponibili durante una partita online.</p>")
    if message:
        return _shell(f'<p role="status">{escape(message)}</p>')
    counts = state.get("counts", {})
    overview = ", ".join(f"{STATUS_LABELS.get(key, key).lower()} {value}" for key, value in sorted(counts.items()))
    rows = []
    for run in state.get("runs", []):
        summary = run["summary"]
        errors = sum(summary.get("sides", {}).get(color, {}).get("counts", {}).get(label, 0)
                     for color in ("white", "black") for label in ERRORS)
        rows.append(
            f"<tr><td>{_date(run['sort_date'])}</td><td>{escape(run['white_name'])} – {escape(run['black_name'])}"
            f"</td><td>{escape(run['result'].replace('1/2-1/2', '½–½'))}</td>"
            f"<td>{escape(PROFILE_LABELS.get(run['profile'], run['profile']))}</td>"
            f"<td>{escape(STATUS_LABELS.get(run['status'], run['status']))}</td>"
            f"<td>{_accuracy(summary, 'white')}</td><td>{_accuracy(summary, 'black')}</td><td>{errors}</td>"
            f"<td>{escape(run['engine_name'])}</td></tr>")
    table = ("<table><tr><th>Data</th><th>Giocatori</th><th>Risultato</th><th>Profilo</th><th>Stato</th>"
             "<th>Precisione Bianco</th><th>Precisione Nero</th><th>Imprecisioni ed errori</th><th>Motore</th></tr>"
             + "".join(rows) + "</table>") if rows else "<p>Nessuna analisi completa salvata.</p>"
    return _shell(f"<p>Stato delle analisi: {escape(overview or 'nessuna')}. Precisione RoboChess "
                  "(formula RCA-1, 0–100): metrica propria, non equivalente a Chess.com o Lichess. Le analisi "
                  "parziali non sono definitive.</p>" + table +
                  "<p>Per avviare, riprendere o esplorare un’analisi usa la pagina «Analisi partita» "
                  "nell’applicazione: questa vista è in sola lettura.</p>")
