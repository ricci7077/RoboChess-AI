"""Persistenza dell'analisi completa nell'archivio SQLite (schema 3).

Funzioni da eseguire nel thread dell'archivio (`ArchiveService.submit`), con la connessione di `ArchiveStore`.
Le valutazioni grezze stanno in `position_evals` (cache condivisa fra partite, chiave posizione + parametri);
`analysis_runs` descrive ogni elaborazione; `run_positions` collega le posizioni di una partita alle valutazioni;
`analysis_plies` conserva i risultati derivati per le funzioni future dell'Allenatore. Il PGN non viene toccato.
"""
from __future__ import annotations

import json

from .analysis_metrics import ACCURACY_VERSION, CLASSIFICATION_VERSION, GameReport
from .analysis_model import ANALYSIS_FORMAT, AnalysisProfile, EngineIdentity, PositionEval
from .archive_db import ArchiveError, transaction, utc_now
from .archive_store import ArchiveStore

ACTIVE = ("queued", "running", "paused")
STATUS_LABELS = {
    "queued": "In attesa", "running": "In corso", "paused": "Sospesa", "partial": "Parziale",
    "completed": "Completata", "failed": "Errore", "cancelled": "Annullata",
}


def _run(row) -> dict:
    data = dict(row)
    data["parameters"] = json.loads(data["parameters"])
    data["summary"] = json.loads(data["summary"] or "{}")
    return data


def cached_evals(store: ArchiveStore, keys, params_key: str) -> dict[str, PositionEval]:
    keys = list(dict.fromkeys(keys))
    found = {}
    for start in range(0, len(keys), 400):
        chunk = keys[start:start + 400]
        rows = store.connection.execute(
            f"SELECT * FROM position_evals WHERE params_key = ? AND position_key IN ({','.join('?' * len(chunk))})",
            [params_key, *chunk]).fetchall()
        found.update({row["position_key"]: PositionEval.from_row(row) for row in rows})
    return found


def open_run(store: ArchiveStore, game_id: int, game_hash: str, profile: AnalysisProfile, params_key: str,
             identity: EngineIdentity, total: int, *, force: bool = False) -> dict:
    """Crea o riprende l'elaborazione della partita con questi parametri. Una partita con mosse cambiate
    riparte da zero (la cache delle posizioni resta valida)."""
    if not store.connection.execute("SELECT 1 FROM games WHERE id = ?", (game_id,)).fetchone():
        raise ArchiveError("Partita non trovata nell’archivio.")
    now = utc_now()
    previous = None
    with transaction(store.connection):
        row = store.connection.execute("SELECT * FROM analysis_runs WHERE game_id = ? AND params_key = ?",
                                       (game_id, params_key)).fetchone()
        previous = row["status"] if row is not None else None
        if row is not None and (row["game_hash"] != game_hash or row["total_positions"] != total):
            store.connection.execute("DELETE FROM analysis_runs WHERE id = ?", (row["id"],))
            row = previous = None
        if row is None:
            run_id = store.connection.execute(
                "INSERT INTO analysis_runs(game_id, game_hash, profile, parameters, params_key, engine_name, "
                "engine_sha256, analysis_format, classification_version, accuracy_version, status, total_positions, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?)",
                (game_id, game_hash, profile.key, json.dumps(profile.parameters(), sort_keys=True), params_key,
                 identity.name, identity.sha256, ANALYSIS_FORMAT, CLASSIFICATION_VERSION, ACCURACY_VERSION, total,
                 now, now)).lastrowid
        else:
            run_id = row["id"]
            store.connection.execute(
                "UPDATE analysis_runs SET status = 'running', message = '', updated_at = ?, completed_at = NULL, "
                "classification_version = ?, accuracy_version = ? WHERE id = ?",
                (now, CLASSIFICATION_VERSION, ACCURACY_VERSION, run_id))
        if force:
            store.connection.execute("UPDATE analysis_runs SET done_positions = 0, reused_positions = 0 WHERE id = ?",
                                     (run_id,))
            store.connection.execute("DELETE FROM analysis_plies WHERE run_id = ?", (run_id,))
    return {**run(store, run_id), "previous_status": None if force else previous}


def run(store: ArchiveStore, run_id: int) -> dict:
    row = store.connection.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise ArchiveError("Analisi non trovata.")
    return _run(row)


def save_positions(store: ArchiveStore, run_id: int, params_key: str, items, *, overwrite: bool = False) -> int:
    """Salva valutazioni e collegamenti in una transazione. `items`: (semimossa, PositionEval, riusata)."""
    now = utc_now()
    update = ("DO UPDATE SET fen = excluded.fen, depth = excluded.depth, seldepth = excluded.seldepth, "
              "nodes = excluded.nodes, time_ms = excluded.time_ms, stop_reason = excluded.stop_reason, "
              "terminal = excluded.terminal, lines = excluded.lines, created_at = excluded.created_at"
              if overwrite else "DO NOTHING")
    with transaction(store.connection):
        for ply, position, reused in items:
            store.connection.execute(
                "INSERT INTO position_evals(position_key, params_key, fen, depth, seldepth, nodes, time_ms, stop_reason, "
                f"terminal, lines, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                f"ON CONFLICT(position_key, params_key) {update}",
                (position.key, params_key, position.fen, position.depth, position.seldepth, position.nodes,
                 position.time_ms, position.stop_reason, position.terminal, position.lines_json(), now))
            eval_id = store.connection.execute(
                "SELECT id FROM position_evals WHERE position_key = ? AND params_key = ?",
                (position.key, params_key)).fetchone()[0]
            store.connection.execute(
                "INSERT INTO run_positions(run_id, ply, eval_id, reused) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(run_id, ply) DO UPDATE SET eval_id = excluded.eval_id, reused = excluded.reused",
                (run_id, ply, eval_id, int(bool(reused))))
        done, reused = store.connection.execute(
            "SELECT count(*), coalesce(sum(reused), 0) FROM run_positions WHERE run_id = ?", (run_id,)).fetchone()
        store.connection.execute("UPDATE analysis_runs SET done_positions = ?, reused_positions = ?, updated_at = ? "
                                 "WHERE id = ?", (done, reused, now, run_id))
    return done


def run_evals(store: ArchiveStore, run_id: int) -> dict[int, PositionEval]:
    rows = store.connection.execute(
        "SELECT rp.ply, pe.* FROM run_positions rp JOIN position_evals pe ON pe.id = rp.eval_id "
        "WHERE rp.run_id = ? ORDER BY rp.ply", (run_id,)).fetchall()
    return {row["ply"]: PositionEval.from_row(row) for row in rows}


def set_status(store: ArchiveStore, run_id: int, status: str, message: str = "") -> None:
    if status not in STATUS_LABELS:
        raise ArchiveError("Stato dell’analisi non valido.")
    store.connection.execute("UPDATE analysis_runs SET status = ?, message = ?, updated_at = ? WHERE id = ?",
                             (status, message[:500], utc_now(), run_id))


def finish_run(store: ArchiveStore, run_id: int, report: GameReport, explanations: dict[int, list]) -> dict:
    """Salva riepilogo e risultati per semimossa. Completata solo se tutte le posizioni sono valutate."""
    moments = {moment.ply: moment.kind for moment in report.moments}
    summary = summary_json(report)
    status = "completed" if report.complete else "partial"
    now = utc_now()
    with transaction(store.connection):
        store.connection.execute("DELETE FROM analysis_plies WHERE run_id = ?", (run_id,))
        for move in report.moves:
            position = report.positions[move.ply - 1]
            store.connection.execute(
                "INSERT INTO analysis_plies(run_id, ply, position_key, move, best_move, label, situation, cp_loss, "
                "expected_loss, accuracy, phase, moment, themes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (run_id, move.ply, position.key if position else "", move.move, move.best_move, move.label,
                 move.situation, move.cp_loss, move.expected_loss, move.accuracy, move.phase, moments.get(move.ply),
                 json.dumps(explanations.get(move.ply, []))))
        store.connection.execute(
            "UPDATE analysis_runs SET status = ?, summary = ?, classification_version = ?, accuracy_version = ?, "
            "updated_at = ?, completed_at = ?, message = '' WHERE id = ?",
            (status, json.dumps(summary, sort_keys=True), CLASSIFICATION_VERSION, ACCURACY_VERSION, now,
             now if status == "completed" else None, run_id))
    return run(store, run_id)


def summary_json(report: GameReport) -> dict:
    sides = {}
    for color, side in report.sides.items():
        sides["white" if color else "black"] = {
            "accuracy": None if side.accuracy is None else round(side.accuracy, 2),
            "acpl": None if side.acpl is None else round(side.acpl, 1), "moves": side.total,
            "analysed": side.analysed, "included": side.included, "counts": side.counts,
            "phases": {key: [round(value, 2), count] for key, (value, count) in side.phases.items()},
            "note": side.note,
        }
    return {"sides": sides, "positions": len(report.positions), "evaluated": report.evaluated,
            "moments": [[moment.ply, moment.kind] for moment in report.moments], **report.versions}


def latest_run(store: ArchiveStore, game_id: int, params_key: str | None = None) -> dict | None:
    if params_key:
        row = store.connection.execute("SELECT * FROM analysis_runs WHERE game_id = ? AND params_key = ?",
                                       (game_id, params_key)).fetchone()
    else:
        row = store.connection.execute("SELECT * FROM analysis_runs WHERE game_id = ? "
                                       "ORDER BY updated_at DESC, id DESC LIMIT 1", (game_id,)).fetchone()
    return _run(row) if row else None


def runs_for_game(store: ArchiveStore, game_id: int) -> list[dict]:
    return [_run(row) for row in store.connection.execute(
        "SELECT * FROM analysis_runs WHERE game_id = ? ORDER BY updated_at DESC, id DESC", (game_id,))]


def delete_runs(store: ArchiveStore, game_ids) -> int:
    """Elimina le analisi complete (e i tentativi) delle partite indicate; le partite restano intatte."""
    game_ids = [int(value) for value in game_ids]
    removed = 0
    with transaction(store.connection):
        for start in range(0, len(game_ids), 400):
            chunk = game_ids[start:start + 400]
            marks = ",".join("?" * len(chunk))
            removed += store.connection.execute(f"DELETE FROM analysis_runs WHERE game_id IN ({marks})",
                                                chunk).rowcount
            store.connection.execute(f"DELETE FROM analysis_attempts WHERE game_id IN ({marks})", chunk)
    return removed


def mark_interrupted(store: ArchiveStore) -> int:
    """All'avvio: le elaborazioni rimaste aperte da una chiusura imprevista diventano parziali e riprendibili."""
    return store.connection.execute(
        "UPDATE analysis_runs SET status = 'partial', message = 'Interrotta da una chiusura del programma: "
        "riprendibile.', updated_at = ? WHERE status IN ('queued', 'running', 'paused')", (utc_now(),)).rowcount


def save_attempt(store: ArchiveStore, game_id: int, ply: int, position_key: str, params_key: str, move: str,
                 label: str, accepted: bool) -> int:
    return store.connection.execute(
        "INSERT INTO analysis_attempts(game_id, ply, position_key, params_key, move, label, accepted, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (game_id, ply, position_key, params_key, move, label, int(bool(accepted)), utc_now())).lastrowid


def attempts(store: ArchiveStore, game_id: int, ply: int | None = None) -> list[dict]:
    if ply is None:
        rows = store.connection.execute("SELECT * FROM analysis_attempts WHERE game_id = ? ORDER BY id", (game_id,))
    else:
        rows = store.connection.execute("SELECT * FROM analysis_attempts WHERE game_id = ? AND ply = ? ORDER BY id",
                                        (game_id, ply))
    return [dict(row) for row in rows]


def overview(store: ArchiveStore, game_ids=None) -> dict:
    """Precisione media delle partite con analisi completata, separata per profilo e versione della formula:
    valori ottenuti con parametri o formule diversi non vengono mescolati."""
    rows = store.connection.execute(
        "SELECT r.game_id, r.profile, r.accuracy_version, r.summary, g.user_color FROM analysis_runs r "
        "JOIN games g ON g.id = r.game_id WHERE r.status = 'completed'").fetchall()
    allowed = None if game_ids is None else set(game_ids)
    groups: dict[tuple[str, str], dict] = {}
    for row in rows:
        if allowed is not None and row["game_id"] not in allowed:
            continue
        summary = json.loads(row["summary"] or "{}")
        group = groups.setdefault((row["profile"], row["accuracy_version"]), {"games": 0, "user": []})
        group["games"] += 1
        color = row["user_color"]
        if color:
            value = summary.get("sides", {}).get(color, {}).get("accuracy")
            if value is not None:
                group["user"].append(value)
    return {f"{profile}|{version}": {"profile": profile, "version": version, "games": data["games"],
                                     "user_games": len(data["user"]),
                                     "user_accuracy": sum(data["user"]) / len(data["user"]) if data["user"] else None}
            for (profile, version), data in sorted(groups.items())}


def counts(store: ArchiveStore) -> dict:
    """Numero di partite per stato dell'ultima analisi completa."""
    rows = store.connection.execute(
        "SELECT status, count(*) FROM (SELECT r.status FROM analysis_runs r WHERE r.id = (SELECT r2.id FROM "
        "analysis_runs r2 WHERE r2.game_id = r.game_id ORDER BY r2.updated_at DESC, r2.id DESC LIMIT 1)) "
        "GROUP BY status").fetchall()
    return {row[0]: row[1] for row in rows}
