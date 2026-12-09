"""Generate the nonstructural three-position webcam mount coupon."""
from __future__ import annotations

import argparse
import json
from math import cos, radians, sin
from pathlib import Path

from robochess.robotics.printed_cad import assembly_interference, box, cad_backend, mesh, write_3mf


ANGLES = (-20, 0, 20)
PIVOT = (0, 0, 36)
INDEX_RADIUS = 18


def axle(cq, diameter, length, x, y, z):
    return cq.Workplane("YZ", origin=(x - length / 2, y, z)).circle(diameter / 2).extrude(length)


def build(output):
    cq = cad_backend()
    base = box(cq, 40, 54, 6, (0, 0, 3))
    for x in (-10, 10):
        base = base.union(box(cq, 5, 48, 53, (x, 0, 28.5)))
    base = base.cut(axle(cq, 6.6, 30, *PIVOT))
    for angle in ANGLES:
        y = INDEX_RADIUS * cos(radians(angle))
        z = PIVOT[2] + INDEX_RADIUS * sin(radians(angle))
        base = base.cut(axle(cq, 3.8, 30, 0, y, z))
    platform = box(cq, 34, 32, 4, (0, 0, 69))
    platform = platform.cut(cq.Workplane("XY", origin=(0, 0, 65)).circle(2).extrude(8))
    cradle = axle(cq, 43, 8, *PIVOT).union(box(cq, 8, 14, 20, (0, 0, 58))).union(platform)
    cradle = cradle.cut(axle(cq, 6.6, 30, *PIVOT))
    cradle = cradle.cut(axle(cq, 3.8, 30, 0, INDEX_RADIUS, PIVOT[2]))
    pin = axle(cq, 6, 28, 0, 0, 0).union(axle(cq, 11, 3, -15, 0, 0))
    index = axle(cq, 3.2, 28, 0, 0, 0).union(axle(cq, 8, 3, -15, 0, 0))

    placements = []
    for angle in ANGLES:
        y = INDEX_RADIUS * cos(radians(angle))
        z = PIVOT[2] + INDEX_RADIUS * sin(radians(angle))
        moving = cradle.rotate(PIVOT, (1, 0, PIVOT[2]), angle)
        solids = [base.val(), moving.val(), pin.translate(PIVOT).val(), index.translate((0, y, z)).val()]
        if assembly_interference(solids):
            raise ValueError(f"Interferenza nella posizione a {angle}°.")
        placements.append((angle, solids))

    output.mkdir(parents=True, exist_ok=True)
    parts = {"base": base, "culla": cradle, "perno": pin, "indice": index}
    sizes = {}
    for name, part in parts.items():
        if len(part.solids().vals()) != 1 or not part.val().isValid():
            raise ValueError(f"Solido non valido: {name}")
        bounds = part.val().BoundingBox()
        sizes[name] = [round(v, 3) for v in (bounds.xlen, bounds.ylen, bounds.zlen)]
        oriented = part.translate((0, 0, -bounds.zmin))
        prefix = output / f"PROVINO_webcam_{name}"
        cq.exporters.export(oriented, str(prefix.with_suffix(".stl")), tolerance=.08, angularTolerance=.12)
        cq.exporters.export(oriented, str(prefix.with_suffix(".step")))
        points, triangles = mesh(oriented)
        write_3mf(prefix.with_suffix(".3mf"), name, points, triangles)
    for angle, solids in placements:
        cq.exporters.export(cq.Compound.makeCompound(solids), str(output / f"PROVINO_webcam_{angle:+d}deg.step"))
    record = {
        "scope": "Solo provino da banco, escluso dalla distinta e da carichi sospesi",
        "indexed_angles_deg": ANGLES,
        "positive_volume_interference": False,
        "parts_size_mm": sizes,
        "platform_mm": [34, 32, 4],
        "camera_pilot_hole_mm": 4,
        "remaining": "Misurare corpo, lente, attacco e cavo della webcam. Provare fissaggio e ritenzione dei perni.",
    }
    (output / "assembly_check.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + chr(10),
                                                 encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)


if __name__ == "__main__":
    main()
