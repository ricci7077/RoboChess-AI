"""Salva un piatto geometrico RoboChess 3MF come singolo STL con più solidi."""
from __future__ import annotations

import argparse
from math import isfinite
from pathlib import Path
import struct
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from scripts.printed_plate_3mf import MODEL_PATH, NS


def grouped_stl(path: Path) -> tuple[bytes,int,int]:
    with ZipFile(path) as archive:
        model = ET.fromstring(archive.read(MODEL_PATH))
    if model.get("unit") != "millimeter":
        raise ValueError(f"Unità 3MF diversa da millimetri in {path}.")
    meshes = {}
    for node in model.findall(f"{NS}resources/{NS}object"):
        vertices = [tuple(float(vertex.attrib[axis]) for axis in "xyz")
                    for vertex in node.findall(f"{NS}mesh/{NS}vertices/{NS}vertex")]
        if not vertices or not all(isfinite(value) for xyz in vertices for value in xyz):
            raise ValueError(f"Vertici assenti o non validi in {path}.")
        faces = []
        for face in node.findall(f"{NS}mesh/{NS}triangles/{NS}triangle"):
            indices = tuple(int(face.attrib[key]) for key in ("v1","v2","v3"))
            if not all(0<=index<len(vertices) for index in indices):
                raise ValueError(f"Indici dei triangoli non validi in {path}.")
            faces.append(tuple(vertices[index] for index in indices))
        if not faces:
            raise ValueError(f"Mesh 3MF senza triangoli in {path}.")
        meshes[node.attrib["id"]] = faces
    triangles = []
    placements = model.findall(f"{NS}build/{NS}item")
    for item in placements:
        transform = [float(value) for value in item.attrib["transform"].split()]
        if len(transform)!=12 or transform[:9]!=[1,0,0,0,1,0,0,0,1] or not all(map(isfinite,transform[9:])):
            raise ValueError(f"Trasformazione 3MF diversa dalla traslazione prevista per i piatti RoboChess: {path}.")
        for face in meshes[item.attrib["objectid"]]:
            xyz = [value+offset for point in face for value,offset in zip(point,transform[9:],strict=True)]
            triangles.append(struct.pack("<12fH",0.,0.,0.,*xyz,0))
    if not placements:
        raise ValueError(f"Il piatto non contiene oggetti da fabbricare: {path}.")
    return bytes(80)+struct.pack("<I",len(triangles))+b"".join(triangles),len(placements),len(triangles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plate",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    if args.out.suffix.lower()!=".stl" or args.out.resolve()==args.plate.resolve():
        parser.error("Indicare un file STL di destinazione separato dal 3MF.")
    data,objects,triangles = grouped_stl(args.plate)
    args.out.write_bytes(data)
    print(f"Esportati {objects} solidi e {triangles} triangoli.")


if __name__ == "__main__":
    main()
