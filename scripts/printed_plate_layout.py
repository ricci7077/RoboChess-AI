"""Disposizione geometrica riproducibile dei componenti Overhead sugli STL esportati."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from math import ceil, floor, isfinite
from pathlib import Path
import struct

from robochess.robotics.printed_frame import Frame, PRINTERS


UNITS_PER_MM = 100
GAP_MM = 4


def _contains(outer, inner):
    x, y, width, depth = outer
    left, front, inner_width, inner_depth = inner
    return (x <= left and y <= front
            and left + inner_width <= x + width and front + inner_depth <= y + depth)


def _intersects(first, second):
    x, y, width, depth = first
    left, front, other_width, other_depth = second
    return x < left + other_width and left < x + width and y < front + other_depth and front < y + depth


def _remaining_rectangles(free_rectangles, used):
    left, front, width, depth = used
    right, back = left + width, front + depth
    remaining = []
    for rect in free_rectangles:
        x, y, w, h = rect
        if not _intersects(rect, used):
            remaining.append(rect)
            continue
        if x < left:
            remaining.append((x, y, left - x, h))
        if right < x + w:
            remaining.append((right, y, x + w - right, h))
        if y < front:
            remaining.append((x, y, w, front - y))
        if back < y + h:
            remaining.append((x, back, w, y + h - back))
    unique = sorted(set(remaining))
    return [rect for rect in unique if not any(other != rect and _contains(other, rect) for other in unique)]


def _mesh_extents(path):
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"STL binario non valido: {path}")
    count = struct.unpack_from("<I", data, 80)[0]
    if not count or len(data) != 84 + 50 * count:
        raise ValueError(f"STL binario non valido: {path}")
    vertices = [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * j)
                for i in range(count) for j in range(3)]
    if not all(isfinite(value) for vertex in vertices for value in vertex):
        raise ValueError(f"Coordinate STL non valide: {path}")
    sizes = tuple(max(axis) - min(axis) for axis in zip(*vertices, strict=True))
    return sizes, sha256(data).hexdigest()


def _pack(items, width, depth, order, score):
    plates = []
    for identifier, item_width, item_depth in sorted(items, key=order):
        candidates = [
            (score(w - item_width, h - item_depth, w * h - item_width * item_depth), index, y, x)
            for index, (free_rectangles, _) in enumerate(plates)
            for x, y, w, h in free_rectangles
            if item_width <= w and item_depth <= h
        ]
        if candidates:
            _, index, y, x = min(candidates)
        else:
            if item_width > width or item_depth > depth:
                raise ValueError(f"Ingombro fuori piatto per {identifier[0]}.")
            plates.append(([(0, 0, width, depth)], []))
            index, x, y = len(plates) - 1, 0, 0
        free_rectangles, placed = plates[index]
        footprint = (x, y, item_width, item_depth)
        placed.append((identifier, footprint))
        plates[index] = (_remaining_rectangles(free_rectangles, footprint), placed)
    return [placed for _, placed in plates]


def _group_layout(machine, material, items, spec):
    width, depth = (floor(UNITS_PER_MM * (size - 2 * spec.margin)) for size in spec.volume[:2])
    if width <= 0 or depth <= 0:
        raise ValueError(f"Dimensioni utili non valide per {machine}.")
    orders = (
        lambda item: (-item[1] * item[2], item[0]),
        lambda item: (-max(item[1:]), -min(item[1:]), item[0]),
        lambda item: (-item[1], -item[2], item[0]),
        lambda item: (-item[2], -item[1], item[0]),
    )
    scores = (
        lambda x, y, area: (min(x, y), max(x, y), area),
        lambda x, y, area: (area, min(x, y), max(x, y)),
    )
    plates = min((_pack(items, width, depth, order, score) for order in orders for score in scores), key=len)
    if Counter(tag for plate in plates for tag, _ in plate) != Counter(tag for tag, _, _ in items):
        raise ValueError(f"Quantità non verificata per {machine}, {material}.")
    for plate in plates:
        for index, (identifier, footprint) in enumerate(plate):
            if (not _contains((0, 0, width, depth), footprint)
                    or any(_intersects(footprint, earlier) for _, earlier in plate[:index])):
                raise ValueError(f"Posizione non valida per {identifier[0]} su {machine}.")
    return {
        "printer": machine, "material": material, "machine_volume_mm": spec.volume,
        "edge_margin_mm": spec.margin, "plate_count": len(plates),
        "area_lower_bound": ceil(sum(w * h for _, w, h in items) / (width * depth)),
        "plates": [[{"part": tag[0], "copy": tag[1],
                     "x_mm": x / UNITS_PER_MM + spec.margin, "y_mm": y / UNITS_PER_MM + spec.margin}
                    for tag, (x, y, _, _) in plate] for plate in plates],
    }


def plate_layout(folder: Path) -> dict:
    """Place all assembly parts using the exact exported STL envelopes."""
    config = Frame(**json.loads((folder / "cad/source/parameters.json").read_text(encoding="utf-8")))
    printer_specs = {**PRINTERS, config.printer: config.printer_settings}
    with (folder / "bill_of_materials/parts.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["sample"] == "False"]
    groups = defaultdict(list)
    components = {}
    gap = GAP_MM * UNITS_PER_MM
    for row in rows:
        part, machine, material = row["component"], row["printer_geometric"], row["material_candidate"]
        sizes, digest = _mesh_extents(folder / "cad/stl" / f"SPERIMENTALE_{part}.stl")
        if any(abs(actual - float(row[axis + "_mm"])) >= .02 for axis, actual in zip("xyz", sizes)):
            raise ValueError(f"Ingombri STL diversi dalla distinta per {part}.")
        rotation = int(row["plate_rotation_deg"])
        if rotation not in (0, 90):
            raise ValueError(f"Rotazione non supportata per {part}.")
        if rotation == 90:
            sizes = (sizes[1], sizes[0], sizes[2])
        if machine not in printer_specs:
            raise ValueError(f"Stampante non assegnata per {part}.")
        printer = printer_specs[machine]
        x, y, z = (ceil(size * UNITS_PER_MM) for size in sizes)
        if z > UNITS_PER_MM * (printer.volume[2] - 2 * printer.margin):
            raise ValueError(f"Altezza fuori volume per {part} su {machine}.")
        quantity = int(row["quantity"])
        if quantity <= 0 or part in components:
            raise ValueError(f"Quantità o identificativo non valido per {part}.")
        components[part] = {
            "printer": machine, "material": material, "stl_sha256": digest, "quantity": quantity,
            "rotation_deg": rotation, "envelope_mm": [x / UNITS_PER_MM, y / UNITS_PER_MM, z / UNITS_PER_MM],
        }
        groups[machine, material].extend(((part, index), x + gap, y + gap) for index in range(1, quantity + 1))
    reference = json.loads((folder / "reports/production.json").read_text(encoding="utf-8"))
    return {
        "scenario": "fixed printer assignment and STL orientation, geometric bounding boxes only",
        "gap_mm": GAP_MM, "part_count": sum(part["quantity"] for part in components.values()),
        "baseline_shelf_plate_counts": reference["plates_shelf_scenario"], "parts": components,
        "groups": [_group_layout(machine, material, items, printer_specs[machine])
                   for (machine, material), items in sorted(groups.items())],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = plate_layout(args.project)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
