"""Esportazione dell'analisi completa: PGN annotato con varianti, rapporto HTML offline, CSV e JSON.

Funzioni pure: ricevono partita, rapporto e provenienza e restituiscono testo. Il PGN originale nell'archivio non
viene mai modificato; ogni esportazione dichiara motore, parametri, profondità, versioni e limitazioni.
"""
from __future__ import annotations

import csv
from html import escape
from io import StringIO
import json

import chess
import chess.pgn

from .analysis_explain import explain, summary_lines
from .analysis_metrics import (
    ACCURACY_DECAY, ACCURACY_VERSION, CLASSIFICATION_VERSION, ERRORS, NAGS, PHASES, SITUATIONS, GameReport,
)
from .analysis_model import PROFILE_LABELS, STOP_LABELS, TERMINAL_LABELS
from .coach import score_text
from .design import VERSION

LIMITATIONS = (
    "Le valutazioni sono stime di Stockfish entro i limiti indicati; ricerche con parametri diversi possono dare "
    "valori diversi.",
    "La Precisione RoboChess (RCA-1) è una metrica propria di RoboChess AI: non equivale alla precisione di "
    "Chess.com o Lichess.",
    "Le mosse forzate, quelle senza valutazione e quelle con profondità inferiore a 10 sono escluse dalla precisione.",
    "Nessuna stima di rating viene ricavata da una singola partita.",
)


def provenance(run: dict | None, report: GameReport) -> dict:
    run = run or {}
    return {
        "program": f"RoboChess AI {VERSION}",
        "engine": run.get("engine_name", "non disponibile"),
        "engine_sha256": run.get("engine_sha256", ""),
        "profile": PROFILE_LABELS.get(run.get("profile", ""), run.get("profile", "")),
        "parameters": run.get("parameters", {}),
        "status": run.get("status", "complete" if report.complete else "partial"),
        "classification_version": CLASSIFICATION_VERSION,
        "accuracy_version": ACCURACY_VERSION,
        "accuracy_formula": f"precisione mossa = 100 · e^(−{ACCURACY_DECAY:g} · perdita di punteggio atteso); "
                            "punteggio atteso = 1 / (1 + 10^(−cp/400)); matto favorevole 1, avverso 0",
        "positions": len(report.positions), "evaluated": report.evaluated,
    }


def _pawns(score) -> str:
    if score is None:
        return ""
    if score.is_mate():
        return f"#{score.mate()}"
    return f"{score.score() / 100:.2f}"


def annotated_pgn(game: dict, report: GameReport, boards, run: dict | None = None) -> str:
    """PGN con valutazioni `[%eval]` (prospettiva del Bianco), giudizi, NAG e la variante migliore dopo gli errori."""
    source = None
    try:
        source = chess.pgn.read_game(StringIO(game.get("pgn") or ""))
    except (ValueError, TypeError):
        source = None
    exported = chess.pgn.Game()
    if source is not None:
        for key, value in source.headers.items():
            exported.headers[key] = value
    exported.headers["White"] = game.get("white_name") or exported.headers.get("White", "?")
    exported.headers["Black"] = game.get("black_name") or exported.headers.get("Black", "?")
    exported.headers["Result"] = game.get("result") or "*"
    if game.get("initial_fen"):
        exported.setup(chess.Board(game["initial_fen"]))
    info = provenance(run, report)
    exported.headers["Annotator"] = f"{info['program']} · {info['engine']}"
    exported.comment = (f"Analisi {info['profile']} {json.dumps(info['parameters'], ensure_ascii=False)} · "
                        f"classificazione {CLASSIFICATION_VERSION} · precisione {ACCURACY_VERSION} · "
                        f"posizioni analizzate {report.evaluated}/{len(report.positions)}")
    node = exported
    for move_info in report.moves:
        board = boards[move_info.ply - 1]
        move = boards[move_info.ply].peek()
        previous = node
        node = node.add_variation(move)
        position = report.positions[move_info.ply]
        white = position.white_score() if position is not None else None
        parts = []
        if white is not None:
            parts.append(f"[%eval {_pawns(white)}]")
        parts.append(f"{move_info.label}" + (f" · {SITUATIONS[move_info.situation]}" if
                                              SITUATIONS.get(move_info.situation) else ""))
        if move_info.depth is not None:
            parts.append(f"profondità {move_info.depth}")
        node.comment = " ".join(parts)
        if move_info.label in NAGS:
            node.nags.add(NAGS[move_info.label])
        before = report.positions[move_info.ply - 1]
        if move_info.label in ERRORS and before is not None and before.lines:
            line = [chess.Move.from_uci(text) for text in before.lines[0].moves]
            if line and line[0] != move and line[0] in board.legal_moves:
                variation = previous.add_variation(line[0])
                variation.comment = f"Migliore secondo il motore: {score_text(before.lines[0].score())}"
                probe = board.copy()
                probe.push(line[0])
                for extra in line[1:]:
                    if extra not in probe.legal_moves:
                        break
                    variation = variation.add_variation(extra)
                    probe.push(extra)
    exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
    return exported.accept(exporter) + "\n"


CSV_COLUMNS = ("semimossa", "mossa", "notazione", "colore", "classificazione", "motivo", "situazione",
               "migliore", "valutazione_prima", "valutazione_dopo", "valutazione_bianco", "perdita_cp",
               "perdita_attesa", "precisione", "profondita", "fase", "momento")


def csv_text(report: GameReport) -> str:
    moments = {moment.ply: moment.title for moment in report.moments}
    buffer = StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for move in report.moves:
        position = report.positions[move.ply]
        white = position.white_score() if position is not None else None
        writer.writerow((move.ply, move.move, move.numbered, "Bianco" if move.color else "Nero", move.label,
                         move.reason, SITUATIONS.get(move.situation, ""), move.best_move or "",
                         score_text(move.best_score) if move.best_score is not None else "",
                         score_text(move.played_score) if move.played_score is not None else "",
                         score_text(white) if white is not None else "",
                         "" if move.cp_loss is None else move.cp_loss,
                         "" if move.expected_loss is None else f"{move.expected_loss:.4f}",
                         "" if move.accuracy is None else f"{move.accuracy:.2f}",
                         "" if move.depth is None else move.depth, PHASES[move.phase], moments.get(move.ply, "")))
    return buffer.getvalue()


def _score_json(score):
    if score is None:
        return None
    return {"mate": score.mate()} if score.is_mate() else {"cp": score.score()}


def json_data(game: dict, report: GameReport, boards, run: dict | None = None) -> dict:
    """Dati completi in JSON (senza note personali né percorsi dei file)."""
    moves = []
    for move in report.moves:
        try:
            themes = [list(item) for item in explain(report, move.ply, boards).themes]
        except ValueError:
            themes = []
        moves.append({"ply": move.ply, "uci": move.move, "san": move.san, "color": "white" if move.color else "black",
                      "label": move.label, "reason": move.reason, "situation": move.situation,
                      "best_move": move.best_move, "best_score": _score_json(move.best_score),
                      "played_score": _score_json(move.played_score), "cp_loss": move.cp_loss,
                      "expected_loss": move.expected_loss, "accuracy": move.accuracy, "depth": move.depth,
                      "phase": move.phase, "excluded": move.excluded, "themes": themes})
    positions = []
    for index, position in enumerate(report.positions):
        if position is None:
            positions.append({"index": index, "fen": boards[index].fen(), "evaluated": False})
            continue
        positions.append({"index": index, "fen": position.fen, "evaluated": True, "key": position.key,
                          "terminal": position.terminal, "depth": position.depth, "seldepth": position.seldepth,
                          "nodes": position.nodes, "time_ms": position.time_ms, "stop_reason": position.stop_reason,
                          "white_score": _score_json(position.white_score()),
                          "lines": [line.to_json() for line in position.lines]})
    sides = {}
    for color, side in report.sides.items():
        sides["white" if color else "black"] = {
            "accuracy": side.accuracy, "acpl": side.acpl, "acpl_moves": side.acpl_moves, "moves": side.total,
            "analysed": side.analysed, "included": side.included, "excluded": side.excluded,
            "coverage": side.coverage, "counts": side.counts, "phases": {key: {"accuracy": value, "moves": count}
                                                                         for key, (value, count) in side.phases.items()},
            "note": side.note}
    return {"format": "robochess-analysis", "format_version": 1, "provenance": provenance(run, report),
            "game": {key: game.get(key) for key in ("white_name", "black_name", "white_rating", "black_rating",
                                                     "result", "completion", "termination", "initial_fen",
                                                     "started_at", "opening_eco", "opening_name", "platform", "mode")},
            "moves_uci": list(report.game.moves), "positions": positions, "moves": moves, "sides": sides,
            "moments": [{"ply": moment.ply, "kind": moment.kind, "title": moment.title, "start": moment.start,
                         "end": moment.end, "weight": moment.weight} for moment in report.moments],
            "limitations": list(LIMITATIONS)}


def _svg_chart(report: GameReport, width: int = 760, height: int = 180) -> str:
    points = report.curve()
    if len(points) < 2:
        return ""
    step = width / (len(points) - 1)
    segments, current = [], []
    for index, (value, _) in enumerate(points):
        if value is None:
            if current:
                segments.append(current)
            current = []
            continue
        current.append(f"{index * step:.1f},{height - value * height:.1f}")
    if current:
        segments.append(current)
    lines = "".join(f'<polyline fill="none" stroke="currentColor" stroke-width="1.6" points="{" ".join(segment)}"/>'
                    for segment in segments)
    labels = {move.ply: move.label for move in report.moves}
    marks = "".join(
        f'<circle cx="{index * step:.1f}" cy="{height - value * height:.1f}" r="4" fill="'
        f'{"#E5484D" if labels.get(index) == "Grave errore" else "#F08C2B"}"><title>{escape(labels[index])}</title>'
        f"</circle>" for index, (value, _) in enumerate(points)
        if value is not None and labels.get(index) in ("Errore", "Grave errore"))
    return (f'<svg role="img" aria-label="Grafico della valutazione, prospettiva del Bianco" viewBox="0 0 {width} '
            f'{height}" width="100%" style="max-width:{width}px;border:1px solid #889AB3;border-radius:6px">'
            f'<line x1="0" x2="{width}" y1="{height / 2}" y2="{height / 2}" stroke="#889AB3" stroke-dasharray="4"/>'
            f"{lines}{marks}</svg>")


def html_report(game: dict, report: GameReport, boards, run: dict | None = None) -> str:
    """Rapporto leggibile offline, senza risorse esterne."""
    info = provenance(run, report)
    opening = game.get("opening_name")
    summary = summary_lines(report, {"opening": f"{game.get('opening_eco') or '—'} · {opening}" if opening else ""},
                            boards)
    rows = []
    moments = {moment.ply: moment.title for moment in report.moments}
    for move in report.moves:
        position = report.positions[move.ply]
        white = position.white_score() if position is not None else None
        accuracy = "" if move.accuracy is None else f"{move.accuracy:.1f}"
        rows.append(f"<tr><td>{escape(move.numbered)}</td><td>{escape(move.symbol)} {escape(move.label)}</td>"
                    f"<td>{escape(score_text(white)) if white is not None else '—'}</td><td>{accuracy}</td>"
                    f"<td>{escape(move.best_move or '')}</td><td>{escape(moments.get(move.ply, ''))}</td></tr>")
    stops = sorted({position.stop_reason for position in report.positions if position is not None})
    terminal = report.positions[-1].terminal if report.positions and report.positions[-1] else None
    details = "".join(f"<li>{escape(item)}</li>" for item in (
        f"Motore: {info['engine']} (SHA-256 {info['engine_sha256'][:16]}…)",
        f"Profilo: {info['profile']} · parametri {json.dumps(info['parameters'], ensure_ascii=False)}",
        f"Limiti che hanno concluso le ricerche: {', '.join(STOP_LABELS.get(stop, stop) for stop in stops) or '—'}",
        f"Classificazione {CLASSIFICATION_VERSION} · Precisione {ACCURACY_VERSION}: {info['accuracy_formula']}",
        f"Posizioni analizzate: {report.evaluated} su {len(report.positions)}",
        *( [f"Posizione finale: {TERMINAL_LABELS.get(terminal, terminal)}"] if terminal else [])))
    limits = "".join(f"<li>{escape(item)}</li>" for item in LIMITATIONS)
    title = f"{game.get('white_name', 'Bianco')} – {game.get('black_name', 'Nero')}"
    summary_html = "".join(f"<li>{escape(line)}</li>" for line in summary)
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Analisi · {escape(title)}</title>
<style>body{{font:15px system-ui,sans-serif;margin:2rem auto;max-width:62rem;padding:0 1rem;color:#15243B}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ccd5e1;padding:.3rem;text-align:left}}
h1{{font-size:1.5rem}}.muted{{color:#465A75}}</style>
<h1>Analisi della partita · {escape(title)}</h1>
<p class="muted">{escape(info['program'])} · rapporto generato localmente, leggibile offline.</p>
<h2>Riepilogo</h2><ul>{summary_html}</ul>
<h2>Grafico della valutazione</h2>{_svg_chart(report)}
<h2>Mosse</h2><table><tr><th>Mossa</th><th>Classificazione</th><th>Valutazione (Bianco)</th><th>Precisione</th>
<th>Migliore</th><th>Momento</th></tr>{''.join(rows)}</table>
<h2>Provenienza</h2><ul>{details}</ul>
<h2>Limitazioni</h2><ul>{limits}</ul>
</html>
"""
