"""Produce JSON e Markdown di compatibilità da campagne geometriche locali."""
from dataclasses import asdict
from pathlib import Path
import argparse
import time

from robochess.game import write_json
from robochess.reachability import SQUARE_SIZES, rank_mounts, reference_profile, survey


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".local/compatibilita"))
    parser.add_argument("--static", action="store_true", help="Esegue soltanto la preanalisi")
    parser.add_argument("--label", action="append", help="Limita agli identificativi indicati")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    profiles = [(f"{size:g}", size, "") for size in SQUARE_SIZES] + [("A",31.25,"A"),("B",36.,"B")]
    report = ["| Configurazione | Casella (mm) | Statiche 6/6 | Verdi | Gialle | Rosse | Grigie | Depositi completi | Base XYZ |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for label,size,name in profiles:
        if options.label and label not in options.label:
            continue
        profile = reference_profile(size,name)
        start = time.perf_counter()
        mounts = rank_mounts(profile) if name else []
        candidates = [(label, profile)]
        if mounts and mounts[0][2] != profile:
            candidates.append((f"{label} ottimizzato", mounts[0][2]))
        for title, candidate in candidates:
            result = survey(candidate, full=not options.static)
            cells = result.cells
            counts = [sum(c.status == status for c in cells) for status in ("green","yellow","red","gray")]
            stats = [sum(c.static==6 for c in cells), *counts,
                     f"{sum(c.transfer for c in result.deposits)}/{len(result.deposits)}"]
            report.append(f"| {title} | {size:g} | " + " | ".join(map(str,stats))
                          + f" | {tuple(round(v,1) for v in candidate.arm_origin)} |")
            write_json(options.out / f"{title}.json", {"survey":asdict(result),
                       "mounts":[{"sequenze_critiche":complete,"pose_statiche":valid,"origine":c.arm_origin}
                                 for complete,valid,c in mounts]})
            (options.out / "tabella.md").write_text("\n".join(report)+"\n", encoding="utf-8")
            print(f"{title} · {stats} · {time.perf_counter()-start:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
