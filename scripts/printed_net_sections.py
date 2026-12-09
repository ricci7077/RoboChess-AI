"""Measure gross and net sections from the published Overhead STEP solids."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from robochess.robotics.printed_cad import cad_backend


def section_at(cq, solid, x):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    bounds = solid.BoundingBox()
    center = bounds.center
    wire = cq.Workplane("YZ", origin=(x, center.y, center.z)).rect(
        bounds.ylen + 2, bounds.zlen + 2
    ).val()
    section = solid.intersect(cq.Face.makeFromWires(wire))
    properties = GProp_GProps()
    BRepGProp.SurfaceProperties_s(section.wrapped, properties, 1e-10)
    area = properties.Mass()
    if area <= 0:
        raise ValueError(f"Sezione vuota a x={x:g} mm.")
    centroid = properties.CentreOfMass()
    inertia = properties.MatrixOfInertia()
    extent = section.BoundingBox()
    tolerance = 1e-6
    if (abs(inertia.Value(2, 3)) > tolerance
            or not isclose(centroid.Y(), center.y, abs_tol=tolerance)
            or not isclose(centroid.Z(), center.z, abs_tol=tolerance)):
        raise ValueError(f"Sezione fuori dalle ipotesi di simmetria a x={x:g} mm.")
    iy, iz = inertia.Value(2, 2), inertia.Value(3, 3)
    return {
        "area_mm2": area,
        "iy_mm4": iy,
        "iz_mm4": iz,
        "wy_mm3": iy / max(extent.zmax - centroid.Z(), centroid.Z() - extent.zmin),
        "wz_mm3": iz / max(extent.ymax - centroid.Y(), centroid.Y() - extent.ymin),
    }


def compare(cq, solid):
    bounds = solid.BoundingBox()
    hole_sites = (bounds.xmin + 18., bounds.xmax - 18.)
    intact_sites = (bounds.xmin + 24., bounds.xmax - 24.)
    results = []
    for hole_x, intact_x in zip(hole_sites, intact_sites):
        gross = section_at(cq, solid, intact_x)
        net = section_at(cq, solid, hole_x)
        results.append({
            "hole_x_mm": hole_x,
            "intact_x_mm": intact_x,
            "gross": gross,
            "net": net,
            "nominal_stress_ratio": {
                "axial": gross["area_mm2"] / net["area_mm2"],
                "bending_about_y": gross["wy_mm3"] / net["wy_mm3"],
                "bending_about_z": gross["wz_mm3"] / net["wz_mm3"],
            },
        })
    return results


def study(folder):
    cq = cad_backend()
    parts = json.loads((folder / "bill_of_materials/parts.json").read_text(encoding="utf-8"))
    results = []
    for row in parts:
        name = row["component"]
        # These exported bodies keep the longitudinal axis along X. Branching nodes
        # and reticular posts with external attachments require their own stations.
        if not (name == "manicotto_stampa" or name.startswith(("montante-", "traversa_"))):
            continue
        path = folder / "cad" / "step" / f"SPERIMENTALE_{name}.step"
        solids = cq.importers.importStep(str(path)).solids().vals()
        if len(solids) != 1 or not solids[0].isValid():
            raise ValueError(f"STEP privo di solido singolo valido: {path}")
        results.append({
            "component": name,
            "quantity": row["quantity"],
            "step": path.relative_to(folder).as_posix(),
            "sha256": sha256(path.read_bytes()).hexdigest(),
            "ends": compare(cq, solids[0]),
        })
    if not results:
        raise ValueError("Nessuna sezione compatibile nel progetto.")
    return {
        "basis": "Sezioni piane dei singoli solidi STEP. X longitudinale, Y e Z del file.",
        "comparison": "A parità di carico, N/A e M/W. Sezione integra 6 mm verso il centro.",
        "exclusions": "Contatto, concentrazioni locali, taglio, torsione, anisotropia e dinamica.",
        "components": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.folder), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
