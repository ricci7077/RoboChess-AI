"""Misura 64 caselle e 30 siti per profilo, con salvataggio al termine di ogni scenario."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
import json
from pathlib import Path
from time import perf_counter

from robochess.game import write_json
from robochess.reachability import SQUARE_SIZES, bench_dimensions, reference_profile, survey


def profiles():
    size_35 = reference_profile(35.)
    return {"35": size_35, "B": reference_profile(36., "B"),
            "35-variante": replace(size_35, arm_origin=(-38., 151., -35.), arm_yaw_deg=-15.),
            "A": reference_profile(31.25, "A"),
            **{f"{pitch:g}": reference_profile(pitch) for pitch in SQUARE_SIZES if pitch != 35.}}


def run_profile(label, profile, budget, output):
    started = perf_counter()
    result = survey(profile, max_alternatives=budget)
    summary = {
        "static": sum(cell.static == 6 for cell in result.cells),
        "moving": sum(cell.transfer for cell in result.cells),
        "deposit": sum(cell.transfer for cell in result.deposits),
        "recovery": sum(cell.recoverable for cell in result.deposits),
        "both": sum(cell.transfer and cell.recoverable for cell in result.deposits),
        "extent": bench_dimensions(profile),
    }
    write_json(output / f"{label}.json", {
        "label": label, "budget": budget, "elapsed_s": perf_counter() - started,
        "summary": summary, "survey": asdict(result),
    })
    return label, summary


def main():
    catalog = profiles()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--budget", type=int, default=5)
    parser.add_argument("--label", action="append", choices=(*catalog, "35-ovest"))
    args = parser.parse_args()
    if args.budget < 0 or args.workers < 1:
        parser.error("Il budget deve essere non negativo e i worker almeno uno.")
    args.out.mkdir(parents=True, exist_ok=True)
    chosen = args.label or list(catalog)
    if "35-ovest" in chosen:
        from robochess.reachability import _side_mounts

        catalog["35-ovest"] = _side_mounts(catalog["35"])[0]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run_profile, label, catalog[label], args.budget, args.out) for label in chosen}
        for job in as_completed(pending):
            label, summary = job.result()
            print(label, summary, flush=True)
    counts = [json.loads((args.out / f"{label}.json").read_text(encoding="utf-8"))
              for label in chosen]
    write_json(args.out / "summary.json", [{"label": item["label"], **item["summary"]} for item in counts])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
