"""Vista web locale dell'archivio, in sola lettura (stesso server 127.0.0.1 della configurazione robotica).

Mostra solo dati già calcolati dal servizio dell'archivio; durante una partita online la pagina è bloccata.
Non contiene credenziali, percorsi dei file o note personali.
"""
from __future__ import annotations

from html import escape

from .archive_model import CATEGORY_LABELS, COLOR_LABELS, COMPLETION_LABELS, MODE_LABELS, OUTCOME_LABELS, PLATFORM_LABELS
from .archive_openings import UNIDENTIFIED
from .design import WEB_STYLE
from .fair_play import FAIR_PLAY_MESSAGE

TITLE = "RoboChess AI · Archivio partite"


def _percent(value) -> str:
    return "—" if value is None else f"{value:.0f} %"


def _date(value: str | None) -> str:
    return f"{value[8:10]}/{value[5:7]}/{value[0:4]}" if value and len(value) >= 10 else "—"


def _result(row: dict) -> str:
    if row["completion"] != "completed":
        return COMPLETION_LABELS[row["completion"]]
    result = row["result"].replace("1/2-1/2", "½–½")
    return f"{OUTCOME_LABELS[row['user_outcome']]} · {result}" if row["user_outcome"] else result


def _shell(body: str) -> str:
    return f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE}</title>
<style>{WEB_STYLE}
main{{max-width:62rem;margin:4vh auto;padding:1.5rem}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}
th,td{{text-align:left;padding:.35rem .5rem;border-bottom:1px solid var(--border);vertical-align:top}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.75rem;margin:1rem 0}}
.cards div{{border:1px solid var(--border);border-radius:.5rem;padding:.6rem}}
.cards b{{display:block;font-size:1.4rem}}</style>
<main><h1>Archivio partite</h1>
{body}
<p><a href="/archivio">Aggiorna</a> · <a href="/">Configurazione locale</a></p>
</main></html>"""


def page(state: dict, _token: str = "", message: str = "") -> str:
    if state.get("locked"):
        return _shell(f'<p role="status">{escape(FAIR_PLAY_MESSAGE)}</p><p>Archivio e statistiche non sono '
                      "disponibili durante una partita online.</p>")
    if message:
        return _shell(f'<p role="status">{escape(message)}</p>')
    report = state["report"]
    summary = report["summary"]
    score = summary["score"]
    profile = state.get("profile")
    scope = f"Profilo {escape(profile)}" if profile else "Tutte le partite (nessun profilo attivo)"
    cards = "".join(f"<div>{escape(label)}<b>{escape(str(value))}</b></div>" for label, value in (
        ("Partite selezionate", summary["total"]), ("Con esito valido", score["games"]),
        ("Vittorie", f"{score['wins']} · {_percent(score['win_rate'])}"),
        ("Patte", f"{score['draws']} · {_percent(score['draw_rate'])}"),
        ("Sconfitte", f"{score['losses']} · {_percent(score['loss_rate'])}")))
    recent = "".join(
        f"<tr><td>{_date(row['sort_date'])}</td><td>{escape(row['white_name'])} – {escape(row['black_name'])}</td>"
        f"<td>{escape(COLOR_LABELS[row['user_color']])}</td><td>{escape(PLATFORM_LABELS[row['platform']])}</td>"
        f"<td>{escape(MODE_LABELS[row['mode']])}</td>"
        f"<td>{escape((row['eco'] + ' · ' + row['opening']) if row['opening'] else UNIDENTIFIED)}</td>"
        f"<td>{escape(_result(row))}</td><td>{(row['ply_count'] + 1) // 2}</td></tr>" for row in state["recent"])
    openings = "".join(
        f"<tr><td>{escape(entry['eco'] or '—')}</td><td>{escape(entry['name'])}</td><td>{entry['total']}</td>"
        f"<td>{entry['games']}</td><td>{_percent(entry['win_rate'])}{' *' if entry['small_sample'] else ''}</td></tr>"
        for entry in report["openings"])
    ratings = "".join(
        f"<tr><td>{escape(PLATFORM_LABELS[entry['platform']])}</td><td>{escape(entry['account'])}</td>"
        f"<td>{escape(CATEGORY_LABELS.get(entry['category'], entry['category']))}</td><td>{entry['first']}</td>"
        f"<td>{entry['last']}</td><td>{entry['change']:+d}</td><td>{entry['max']}</td><td>{entry['min']}</td>"
        f"<td>{entry['games']}</td></tr>" for entry in report["ratings"])
    body = (f"<p>{scope} · {state['total']} partite nell’archivio. Percentuali su {score['games']} partite "
            "concluse con esito attribuibile; annullate e interrotte sono escluse.</p>"
            f'<div class="cards">{cards}</div>'
            "<h2>Ultime partite</h2>"
            + (f"<table><tr><th>Data</th><th>Giocatori</th><th>Colore</th><th>Provenienza</th><th>Modalità</th>"
               f"<th>Apertura</th><th>Risultato</th><th>Mosse</th></tr>{recent}</table>" if recent
               else "<p>Nessuna partita archiviata.</p>")
            + "<h2>Aperture</h2>"
            + (f"<table><tr><th>ECO</th><th>Apertura</th><th>Partite</th><th>Esito valido</th><th>Vittorie</th>"
               f"</tr>{openings}</table><p>* campione inferiore a 10 partite: solo indicativo.</p>" if openings
               else "<p>Nessuna apertura classificata.</p>")
            + "<h2>Rating forniti dalle piattaforme</h2>"
            + (f"<table><tr><th>Piattaforma</th><th>Account</th><th>Cadenza</th><th>Iniziale</th><th>Finale</th>"
               f"<th>Variazione</th><th>Massimo</th><th>Minimo</th><th>Partite</th></tr>{ratings}</table>" if ratings
               else "<p>Nessun rating nelle partite archiviate. Il livello di Stockfish non è un rating.</p>"))
    return _shell(body)
