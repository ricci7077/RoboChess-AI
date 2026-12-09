"""Esporta un 3MF geometrico con gli oggetti già disposti per ogni piatto Overhead."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from scripts.printed_plate_layout import plate_layout


MODEL_PATH = "3D/3dmodel.model"
CONTAINER_PATHS = ("[Content_Types].xml", "_rels/.rels")
CORE_NAMESPACE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
NS = "{" + CORE_NAMESPACE + "}"


def _load_part(folder, name, part):
    path = folder / "cad/3mf" / f"SPERIMENTALE_{name}.3mf"
    with ZipFile(path) as archive:
        source = ET.fromstring(archive.read(MODEL_PATH))
        container = {key: archive.read(key) for key in CONTAINER_PATHS}
    items = source.findall(f"{NS}build/{NS}item")
    if source.get("unit") != "millimeter" or len(items) != 1 or items[0].get("transform"):
        raise ValueError(f"Sorgente 3MF non valida per {name}.")
    obj = source.find(f"{NS}resources/{NS}object[@id='{items[0].get('objectid')}']")
    if obj is None or obj.find(f"{NS}mesh") is None:
        raise ValueError(f"Mesh 3MF assente per {name}.")
    nodes = obj.findall(f"{NS}mesh/{NS}vertices/{NS}vertex")
    points = [tuple(Decimal(node.get(axis)) for axis in "xyz") for node in nodes]
    if not points or not all(v.is_finite() for point in points for v in point):
        raise ValueError(f"Vertici 3MF non validi per {name}.")
    if part["rotation_deg"] == 90:
        points = [(-y, x, z) for x, y, z in points]
    axes = tuple(zip(*points, strict=True))
    origin = tuple(min(axis) for axis in axes)
    extent = (max(axis) - low for axis, low in zip(axes, origin, strict=True))
    if any(size > limit + Decimal(".0001")
           for size, limit in zip(extent, part["envelope_mm"], strict=True)):
        raise ValueError(f"Ingombro 3MF oltre il layout STL per {name}.")
    for node, point in zip(nodes, points, strict=True):
        node.attrib.update({axis: str(value - low)
                            for axis, value, low in zip("xyz", point, origin, strict=True)})
    for element in obj.iter():
        element.tag = element.tag.removeprefix(NS)
    obj.set("name", name)
    return obj, container


def _write_plate(path, title, placements, parts, container):
    # Some slicers expect unprefixed Core tags. The default namespace keeps them qualified.
    model = ET.Element("model", xmlns=CORE_NAMESPACE, unit="millimeter")
    ET.SubElement(model, "metadata", name="Title").text = f"SPERIMENTALE - NON APPROVATO PER CARICHI SOSPESI - {title}"
    resources = ET.SubElement(model, "resources")
    build = ET.SubElement(model, "build")
    names = dict.fromkeys(item["part"] for item in placements)
    identifiers = {name: str(i) for i, name in enumerate(names, 1)}
    for name, identifier in identifiers.items():
        obj = parts[name]
        obj.set("id", identifier)
        resources.append(obj)
    for item in placements:
        name = item["part"]
        transform = f"1 0 0 0 1 0 0 0 1 {item['x_mm']} {item['y_mm']} 0"
        ET.SubElement(build, "item", objectid=identifiers[name], transform=transform,
                      partnumber=f"{name}-{item['copy']}")
    documents = {**container, MODEL_PATH: ET.tostring(model, encoding="utf-8", xml_declaration=True)}
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in documents.items():
            entry = ZipInfo(name)
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, data)


def export_plates(folder: Path, destination: Path) -> list[Path]:
    layout_file = folder / "reports/geometric_plate_layout.json"
    layout = json.loads(layout_file.read_text(encoding="utf-8"), parse_float=Decimal)
    calculated = json.loads(json.dumps(plate_layout(folder)), parse_float=Decimal)
    if calculated != layout:
        raise ValueError("Il layout salvato non coincide con la distinta e gli STL correnti.")
    parts, containers = {}, {}
    for name, part in layout["parts"].items():
        parts[name], containers[name] = _load_part(folder, name, part)
    destination.mkdir(parents=True, exist_ok=True)
    exported = []
    for group_index, group in enumerate(layout["groups"], 1):
        machine = re.sub(r"[^a-z0-9]+", "-", group["printer"].lower()).strip("-")
        for plate_index, placements in enumerate(group["plates"], 1):
            path = destination / f"{group_index:02d}-{machine}-{plate_index:02d}.3mf"
            title = f"{group['printer']} - {group['material']} - piatto {plate_index}"
            _write_plate(path, title, placements, parts, containers[placements[0]["part"]])
            exported.append(path)
    return exported


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(len(export_plates(args.project, args.out)), "piatti 3MF esportati.")


if __name__ == "__main__":
    main()
