"""Produce JSON e Markdown di compatibilità da campagne geometriche locali."""
from dataclasses import asdict
from pathlib import Path
import argparse
import time

from robochess.game import write_json
from robochess.reachability import SQUARE_SIZES, bench_dimensions, optimize_layout, reference_profile, survey


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".local/compatibilita"))
    parser.add_argument("--static", action="store_true", help="Esegue soltanto la preanalisi")
    parser.add_argument("--label", action="append", help="Limita agli identificativi indicati")
    parser.add_argument("--max-alternatives",type=int,default=5,help="Budget di alternative per sequenza")
    parser.add_argument("--optimize", action="store_true", help="Ottimizza anche le misure generiche selezionate")
    parser.add_argument("--only-optimized", action="store_true", help="Esporta soltanto i montaggi selezionati")
    parser.add_argument("--clear-board", action="store_true", help="Confronto con tavola libera e senza prova dei vassoi")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    profiles = [("B",36.,"B"),("A",31.25,"A")] + [(f"{size:g}", size, "") for size in SQUARE_SIZES]
    report = ["| Configurazione | Casella (mm) | Statiche 6/6 | Complete 6/6 | Deposito | Recupero | Entrambi | Ingombro XY (mm) | Base XYZ (mm) |",
              "|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for label,size,name in profiles:
        if options.label and label not in options.label:
            continue
        profile = reference_profile(size,name)
        start = time.perf_counter()
        mounts = optimize_layout(profile) if (name or options.optimize) and not (options.static or options.clear_board) else []
        candidates = [] if options.only_optimized else [(label, profile)]
        if mounts:
            candidates.append((f"{label} ottimizzato",mounts[0].profile))
        for title, candidate in candidates:
            print(f"Inizio {title}",flush=True)
            result = survey(candidate,full=not options.static,max_alternatives=options.max_alternatives,
                            crowded=not options.clear_board,include_deposits=not options.clear_board)
            cells = result.cells
            count = len(result.deposits)
            stats = [sum(c.static==6 for c in cells),sum(c.transfer for c in cells),
                     f"{sum(c.transfer for c in result.deposits)}/{count}" if count else "—",
                     f"{sum(c.recoverable for c in result.deposits)}/{count}" if count else "—",
                     f"{sum(c.transfer and c.recoverable for c in result.deposits)}/{count}" if count else "—"]
            report.append(f"| {title} | {size:g} | " + " | ".join(map(str,stats))
                          + f" | {tuple(round(v,1) for v in bench_dimensions(candidate))}"
                          + f" | {tuple(round(v,1) for v in candidate.arm_origin)} |")
            write_json(options.out / f"{title}.json", {"survey":asdict(result),
                       "mounts":[asdict(rank) for rank in mounts],"max_alternatives":options.max_alternatives})
            (options.out / "tabella.md").write_text("\n".join(report)+"\n", encoding="utf-8")
            print(f"{title} · {stats} · {time.perf_counter()-start:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
