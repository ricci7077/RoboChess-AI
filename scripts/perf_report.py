"""Tabelle Markdown e CSV dai rapporti JSON di ``scripts/perf_baseline.py``.

Uso:
  python -m scripts.perf_report --before A.json [B.json ...] [--after C.json ...] --markdown OUT.md [--csv OUT.csv]

Con soli ``--before`` produce la tabella delle misure di riferimento; con ``--after`` aggiunge mediane dopo,
differenza e intervalli. Le metriche assenti in uno dei due lati compaiono come «non misurato».
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

LABELS = {
    "startup.import_s": ("Avvio", "Importazione dell'interfaccia", "s"),
    "startup.window_s": ("Avvio", "Costruzione della finestra", "s"),
    "startup.show_s": ("Avvio", "Prima visualizzazione", "s"),
    "startup.close_s": ("Chiusura", "Chiusura della finestra", "s"),
    "startup.memory_ready.working_set_mib": ("Memoria", "Working set a finestra pronta", "MiB"),
    "startup.memory_ready.private_mib": ("Memoria", "Memoria privata impegnata a finestra pronta", "MiB"),
    "startup.memory_after_idle.working_set_mib": ("Memoria", "Working set dopo 24 s di inattività", "MiB"),
    "startup.idle_dashboard.cpu_percent_one_core": ("CPU a riposo", "Panoramica", "% di un core"),
    "startup.idle_play_preview.cpu_percent_one_core": ("CPU a riposo", "Partita con anteprima 3D", "% di un core"),
    "startup.idle_simulator.cpu_percent_one_core": ("CPU a riposo", "Simulatore 3D", "% di un core"),
    "local_game.on_tick.median_ms": ("Partita locale", "Ciclo del timer, mediana", "ms"),
    "local_game.on_tick.p95_ms": ("Partita locale", "Ciclo del timer, 95° percentile", "ms"),
    "local_game.refresh.median_ms": ("Partita locale", "refresh(), mediana", "ms"),
    "local_game.bench_paint.median_ms": ("Partita locale", "Disegno del banco 3D, mediana", "ms"),
    "local_game.bench_paint.p95_ms": ("Partita locale", "Disegno del banco 3D, 95° percentile", "ms"),
    "local_game.bench_paint.total_ms": ("Partita locale", "Disegno del banco 3D, totale su 3 mosse", "ms"),
    "local_game.memory.working_set_mib": ("Memoria", "Working set dopo 3 mosse simulate", "MiB"),
    "persistence.save_ms": ("Persistenza", "Salvataggio partita di 44 semimosse", "ms"),
    "persistence.load_ms": ("Persistenza", "Caricamento partita di 44 semimosse", "ms"),
    "persistence.save_failures_per_100": ("Persistenza", "Salvataggi non riusciti su 100", "n"),
    "python_heap.window_current_mib": ("Memoria", "Heap Python allocato dalla finestra (tracemalloc)", "MiB"),
    "planning.memory.private_mib": ("Memoria", "Memoria privata, processo di pianificazione", "MiB"),
}


def _stats(report: dict) -> dict[str, dict]:
    """Metriche con mediana, minimo, massimo e numero di ripetizioni, con chiave a punti."""
    found = {}

    def walk(value, path):
        if isinstance(value, dict) and {"median", "min", "max"} <= set(value):
            found[path] = value
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(item, f"{path}.{key}" if path else key)

    walk(report["scenarios"], "")
    for move in report["scenarios"].get("local_game", {}).get("moves", []):
        found[f"local_game.move.{move['move']}.wall_s"] = move["wall_s"]
        found[f"local_game.move.{move['move']}.cpu"] = move["cpu_percent_one_core"]
    for case, result in report["scenarios"].get("planning", {}).get("cases", {}).items():
        found[f"planning.case.{case}"] = result["seconds"] | {"outcome": result["outcome"]}
    return found


def _label(key: str) -> tuple[str, str, str]:
    if key in LABELS:
        return LABELS[key]
    parts = key.split(".")
    if parts[:2] == ["local_game", "move"]:
        return ("Partita locale", f"Mossa simulata {parts[2]}, " + ("durata" if parts[3] == "wall_s" else "CPU"),
                "s" if parts[3] == "wall_s" else "% di un core")
    if parts[:2] == ["planning", "case"]:
        return ("Pianificazione", f"Traiettoria {'.'.join(parts[2:])}", "s")
    return ("", "", "")


def load(paths: list[Path]) -> tuple[dict, dict]:
    metrics, environment = {}, {}
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        environment = environment or report.get("environment", {})
        metrics |= _stats(report)
    return metrics, environment


def _fmt(value: float) -> str:
    return f"{value:.3g}" if abs(value) < 100 else f"{value:.0f}"


def rows(before: dict, after: dict | None) -> list[dict]:
    keys = [key for key in (*LABELS, *sorted(before)) if _label(key)[0]]
    result = []
    for key in dict.fromkeys(keys):
        group, name, unit = _label(key)
        a, b = before.get(key), (after or {}).get(key)
        if a is None and b is None:
            continue
        row = {"gruppo": group, "metrica": name, "unità": unit,
               "prima": _fmt(a["median"]) if a else "non misurato",
               "prima_intervallo": f"{_fmt(a['min'])}–{_fmt(a['max'])} (n={a['n']})" if a else ""}
        if after is not None:
            row["dopo"] = _fmt(b["median"]) if b else "non misurato"
            row["dopo_intervallo"] = f"{_fmt(b['min'])}–{_fmt(b['max'])} (n={b['n']})" if b else ""
            row["variazione"] = (f"{100 * (b['median'] - a['median']) / a['median']:+.0f} %"
                                 if a and b and a["median"] else "—")
            if "outcome" in (a or {}) or "outcome" in (b or {}):
                same = (a or {}).get("outcome") == (b or {}).get("outcome")
                row["esito"] = (a or b)["outcome"][:40] + ("" if same else " → " + (b or {}).get("outcome", "")[:40])
        elif "outcome" in (a or {}):
            row["esito"] = a["outcome"][:60]
        result.append(row)
    return result


def markdown(table: list[dict], environment: dict) -> str:
    after = "dopo" in table[0]
    header = ["Gruppo", "Metrica", "Unità", "Prima (mediana)", "Intervallo"]
    header += ["Dopo (mediana)", "Intervallo", "Variazione"] if after else []
    header += ["Esito"]
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in table:
        cells = [row["gruppo"], row["metrica"], row["unità"], row["prima"], row["prima_intervallo"]]
        cells += [row["dopo"], row["dopo_intervallo"], row["variazione"]] if after else []
        cells += [row.get("esito", "")]
        out.append("| " + " | ".join(cells) + " |")
    env = ", ".join(f"{key} {value}" for key, value in environment.items())
    return "\n".join(out) + f"\n\nAmbiente: {env}.\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", type=Path, nargs="+", required=True)
    parser.add_argument("--after", type=Path, nargs="+")
    parser.add_argument("--markdown", type=Path, required=True)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args(argv)
    before, environment = load(args.before)
    after = load(args.after)[0] if args.after else None
    table = rows(before, after)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(markdown(table, environment), encoding="utf-8")
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]) + (["esito"] if "esito" not in table[0] else []))
            writer.writeheader()
            writer.writerows(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
