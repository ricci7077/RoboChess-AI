"""Confronta l'importazione geometrica di ciascun piatto con il suo 3MF."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from scripts.printed_plate_3mf import MODEL_PATH, NS


TOLERANCE_MM = 0.001


def expected_geometry(path):
    with ZipFile(path) as archive:
        model = ET.fromstring(archive.read(MODEL_PATH))
    meshes = {}
    for node in model.findall(f"{NS}resources/{NS}object"):
        vertices = node.findall(f"{NS}mesh/{NS}vertices/{NS}vertex")
        axes = [[float(vertex.get(axis)) for vertex in vertices] for axis in "xyz"]
        bounds = [min(axis) for axis in axes] + [max(axis) for axis in axes]
        meshes[node.get("id")] = (bounds, len(node.findall(f"{NS}mesh/{NS}triangles/{NS}triangle")))
    for item in model.findall(f"{NS}build/{NS}item"):
        transform = [float(value) for value in item.get("transform").split()]
        if transform[:9] != [1, 0, 0, 0, 1, 0, 0, 0, 1] or len(transform) != 12:
            raise ValueError(f"Trasformazione inattesa in {path}.")
        bounds, triangles = meshes[item.get("objectid")]
        placed = [value + offset for value, offset in zip(bounds, transform[9:] * 2, strict=True)]
        yield item.get("partnumber"), placed, triangles


def verify_plate(path, slicer, scratch):
    command = [str(slicer), "--datadir", str(scratch / "data"), "--outputdir",
               str(scratch / "output"), "--arrange", "0", "--inspect-mesh", str(path.resolve())]
    result = subprocess.run(command, cwd=scratch, capture_output=True, encoding="utf-8",
                            errors="replace", timeout=60, check=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise ValueError(f"OrcaSlicer ha rifiutato {path}: {result.stderr.strip()}")
    actual = json.loads(result.stdout)["objects"]
    expected = list(expected_geometry(path))
    if len(actual) != len(expected) or not all(item["instance_count"] == 1 for item in actual):
        raise ValueError(f"Numero di oggetti o istanze diverso dal 3MF in {path}.")
    max_error = 0.0
    for name, bounds, triangles in expected:
        for index, item in enumerate(actual):
            imported = item["bbox_world"]
            error = max(abs(a - b) for a, b in zip(bounds, imported["min"] + imported["max"], strict=True))
            if item["triangle_count"] == triangles and error <= TOLERANCE_MM:
                max_error = max(max_error, error)
                actual.pop(index)
                break
        else:
            raise ValueError(f"Ingombro o triangoli diversi per {name} in {path}.")
    return {"sha256": sha256(path.read_bytes()).hexdigest(), "objects_verified": len(expected),
            "max_coordinate_error_mm": round(max_error, 9)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--orca", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    scratch = args.scratch.resolve()
    for folder in ("data", "output"):
        (scratch / folder).mkdir(parents=True, exist_ok=True)
    slicer = args.orca.resolve()
    paths = sorted(args.root.glob("variants/*/slicer_profiles/geometric_plates/*.3mf"))
    if not paths:
        parser.error("Nessun piatto 3MF multioggetto trovato.")
    plates = {path.relative_to(args.root).as_posix(): verify_plate(path, slicer, scratch)
              for path in paths}
    report = {"slicer_executable_sha256": sha256(slicer.read_bytes()).hexdigest(),
              "arrange": False, "coordinate_tolerance_mm": TOLERANCE_MM,
              "plates_verified": len(plates),
              "objects_verified": sum(plate["objects_verified"] for plate in plates.values()),
              "plates": plates}
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Importati {report['plates_verified']} piatti e {report['objects_verified']} oggetti.")


if __name__ == "__main__":
    main()
