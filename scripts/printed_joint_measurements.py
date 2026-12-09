"""Stima le rigidezze dei manicotti da un CSV e le applica al FEM Overhead."""
import argparse
import csv
from dataclasses import asdict
import json
from math import degrees, isfinite, radians, sqrt
from pathlib import Path
from statistics import median

import numpy as np

from robochess.game import write_json
from robochess.robotics.printed_frame import Frame
from robochess.robotics.printed_spaceframe import SpliceStiffness, directional_splice_response


MODES = ("bending", "twisting")
COLUMNS = ("mode", "run", "moment_nmm", "relative_deg")


def _fit_run(points, mode, run):
    moments, angles = np.asarray(points, dtype=float).T
    if len(set(angles)) < 2:
        raise ValueError(f"{mode}/{run}: servono almeno due rotazioni distinte.")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        centered_angles = angles - angles.mean()
        centered_moments = moments - moments.mean()
        slope = float(np.dot(centered_angles, centered_moments) / np.dot(centered_angles, centered_angles))
        zero_moment = float(moments.mean() - slope * angles.mean())
        residuals = centered_moments - slope * centered_angles
        rms = sqrt(float(np.mean(residuals**2)))
    if not isfinite(slope) or slope <= 0. or not isfinite(zero_moment):
        raise ValueError(f"{mode}/{run}: la pendenza deve essere finita e positiva.")
    return {
        "run": run,
        "samples": len(points),
        "stiffness_nmm_rad": slope,
        "moment_at_zero_nmm": zero_moment,
        "rms_residual_nmm": rms,
        "moment_range_nmm": [float(moments.min()), float(moments.max())],
        "angle_range_deg": [degrees(angles.min()), degrees(angles.max())],
    }


def fit_measurements(rows):
    reader = csv.DictReader(rows)
    if reader.fieldnames is None or sorted(reader.fieldnames) != sorted(COLUMNS):
        raise ValueError("Il CSV deve contenere mode, run, moment_nmm, relative_deg.")
    runs = {mode: {} for mode in MODES}
    for row in reader:
        try:
            mode = row["mode"].strip()
            run = row["run"].strip()
            moment = float(row["moment_nmm"])
            angle = radians(float(row["relative_deg"]))
            if None in row or mode not in runs or not run or not all(map(isfinite, (moment, angle))):
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            raise ValueError(f"CSV, riga {reader.line_num}: modalità, prova o misure non valide.") from None
        runs[mode].setdefault(run, []).append((moment, angle))
    result = {}
    for mode, series in runs.items():
        if not series:
            raise ValueError(f"Mancano le misure per {mode}.")
        fits = [_fit_run(points, mode, run) for run, points in sorted(series.items())]
        slopes = [fit["stiffness_nmm_rad"] for fit in fits]
        result[mode] = {
            "median_nmm_rad": median(slopes),
            "range_nmm_rad": [min(slopes), max(slopes)],
            "runs": fits,
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True, help="Parametri del telaio (oggetto Frame JSON).")
    parser.add_argument("--source", choices=("synthetic", "bench"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.resolve() in (args.csv.resolve(), args.config.resolve()):
            raise ValueError("Scegli un file di uscita separato dagli input.")
        frame = Frame(**json.loads(args.config.read_text(encoding="utf-8-sig")))
        with args.csv.open(encoding="utf-8-sig", newline="") as rows:
            fits = fit_measurements(rows)
        stiffness = SpliceStiffness(*(fits[mode]["median_nmm_rad"] for mode in MODES))
        response = directional_splice_response(frame, stiffness)
        write_json(args.out, {
            "source_declared": args.source,
            "hardware_qualified": False,
            "frame": asdict(frame),
            "fits": fits,
            "stiffness_nmm_rad": asdict(stiffness),
            "response": response,
        })
    except (OSError, ValueError, TypeError, csv.Error, FloatingPointError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
