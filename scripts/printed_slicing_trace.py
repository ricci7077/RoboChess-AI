"""Collega le copie della distinta ai parametri di slicing nominale verificati."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

from scripts.check_printed_plates_orca import expected_geometry


def trace_rows(project):
    root = project.parent.parent
    plates = project / "slicer_profiles/geometric_plates"
    evidence = json.loads((root / "reports/three_mf_plate_nominal_slicing.json").read_bytes())
    with (project / "bill_of_materials/parts.csv").open(newline="", encoding="utf-8-sig") as stream:
        bom = {row["component"]: row for row in csv.DictReader(stream) if row["sample"] == "False"}
    expected = Counter({f"{part}-{copy}": 1 for part, row in bom.items()
                        for copy in range(1, int(row["quantity"]) + 1)})
    counters = Counter()
    rows = []
    plate_paths = sorted(plates.glob("*.3mf"))
    recorded = {key for key in evidence["plates"] if key.startswith(f"variants/{project.name}/")}
    if not plate_paths or {path.relative_to(root).as_posix() for path in plate_paths} != recorded:
        raise ValueError(f"{project.name}: i piatti presenti differiscono da quelli del rapporto.")
    for path in plate_paths:
        source = evidence["plates"][path.relative_to(root).as_posix()]
        if sha256(path.read_bytes()).hexdigest() != source["input_sha256"]:
            raise ValueError(f"{path.name}: hash diverso dal piatto analizzato.")
        stock = source["stock"]
        diagnostic = stock["exit"] != 0
        outcome = source["diagnostic_retraction_mm_18"] if diagnostic else stock
        if outcome["exit"] != 0:
            raise ValueError(f"{path.name}: esito di slicing assente.")
        settings = evidence["profile_inputs"][source["vendor"]]
        objects = list(expected_geometry(path))
        if len(objects) != outcome["sliced_objects"] or settings["supports"] != outcome["supports"]:
            raise ValueError(f"{path.name}: esito incoerente con gli oggetti o con il preset.")
        for identity, bounds, _ in objects:
            component, copy = identity.rsplit("-", 1)
            item = bom[component]
            counters[identity] += 1
            rows.append({
                "component": component, "copy": int(copy), "quantity_in_assembly": item["quantity"],
                "plate_3mf": path.name, "printer": item["printer_geometric"],
                "x_mm": round(bounds[0], 5), "y_mm": round(bounds[1], 5),
                "cad_x_mm": item["x_mm"], "cad_y_mm": item["y_mm"], "cad_z_mm": item["z_mm"],
                "rotation_deg": item["plate_rotation_deg"], "joint_fit_mm_side": item["joint_fit_mm_side"],
                "cad_mass_each_g": item["mass_each_g"], "cad_batch_estimated_hours": item["estimated_hours"],
                "nominal_filament_preset": settings["filament"], "nominal_process_preset": settings["process"],
                "nominal_nozzle_mm": evidence["nominal_nozzle_mm"], "nominal_layer_mm": settings["layer_mm"],
                "nominal_walls": settings["walls"], "nominal_infill_percent": settings["infill_percent"],
                "nominal_supports": settings["supports"], "plate_diagnostic": diagnostic,
                "plate_warning_codes": " ".join(warning["error_code"] for warning in outcome["warnings"]),
            })
    if counters != expected:
        raise ValueError(f"{project.name}: le copie dei piatti non coincidono con la distinta.")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.suffix.lower() != ".csv" or args.out.resolve() == (args.project / "bill_of_materials/parts.csv").resolve():
        parser.error("Indica un CSV di uscita separato dalla distinta.")
    rows = trace_rows(args.project)
    with args.out.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} copie verificate in {args.out}")


if __name__ == "__main__":
    main()
