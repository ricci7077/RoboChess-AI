"""Verify actual STL, 3MF and STEP output of an Overhead CAD generation."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from robochess.robotics.printed_cad import cad_backend


def stl_mesh(path):
    buffer = path.read_bytes()
    count, = struct.unpack_from("<I",buffer,80)
    if len(buffer) != 84+50*count:
        raise ValueError(f"Dimensione STL incoerente: {path}")
    triangles = []
    for _,_,_,*coords,flags in struct.iter_unpack("<12fH",buffer[84:]):
        triangles.append(tuple(tuple(round(value,5) for value in coords[i:i+3])
                               for i in (0,3,6)))
    return triangles


def closed_mesh(triangles):
    edges = Counter((a,b) for a,b,c in triangles for a,b in ((a,b),(b,c),(c,a)))
    return bool(triangles) and all(len(set(face))==3 for face in triangles) and all(
        n==1 and edges[b,a]==1 for (a,b),n in edges.items())


def extent(vertices):
    coordinates = tuple(zip(*vertices))
    return tuple(max(axis)-min(axis) for axis in coordinates)


def same_size(label, measured, expected, tolerance=.025):
    if any(abs(a-b)>tolerance for a,b in zip(measured,expected)):
        raise ValueError(f"Scala o quote discordanti in {label}: {measured} / {expected}")


def verify_reference_3mf(path, expected, wrapper, millimeters):
    model = wrapper.CreateModel()
    reader = model.QueryReader("3mf")
    reader.SetStrictModeActive(True)
    reader.ReadFromFile(str(path.resolve()))
    if reader.GetWarningCount() or model.GetUnit() != millimeters:
        raise ValueError(f"Importazione 3MF rigorosa con avvisi o unità errate: {path}")
    items = model.GetBuildItems()
    if not items.MoveNext():
        raise ValueError(f"Il 3MF non contiene un oggetto da fabbricare: {path}")
    item = items.GetCurrent()
    if items.MoveNext():
        raise ValueError(f"Il 3MF per un singolo componente contiene più oggetti da fabbricare: {path}")
    mesh = model.GetMeshObjectByID(item.GetObjectResourceID())
    if not mesh.IsManifoldAndOriented():
        raise ValueError(f"La mesh fabbricabile del 3MF non è chiusa e orientata: {path}")
    box = model.GetOutbox()
    same_size(path,tuple(hi-lo for lo,hi in zip(box.MinCoordinate,box.MaxCoordinate)),expected)
    return mesh.GetTriangleCount()


def verify(folder, verify_steps=True, *, reference_3mf=False):
    entries = json.loads((folder/"bill_of_materials/parts.json").read_text(encoding="utf-8"))
    cq = cad_backend() if verify_steps else None
    if reference_3mf:
        from lib3mf import ModelUnit, get_wrapper

        wrapper = get_wrapper()
    result = []
    for entry in entries:
        stem = f"SPERIMENTALE_{entry['component']}"
        stl = folder/("test_samples" if entry["sample"] else "cad/stl")/(stem+".stl")
        three = folder/"cad/3mf"/(stem+".3mf")
        step = folder/"cad/step"/(stem+".step")
        expected = [entry[f"{axis}_mm"] for axis in "xyz"]
        triangles = stl_mesh(stl)
        if not closed_mesh(triangles):
            raise ValueError(f"STL non chiuso o non orientato: {stl}")
        same_size(stl,extent(v for face in triangles for v in face),expected)
        with ZipFile(three) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
            if model.attrib["unit"] != "millimeter":
                raise ValueError(f"Unità 3MF non valida: {three}")
            points = [tuple(float(v.attrib[axis]) for axis in "xyz")
                      for v in model.findall(".//{*}vertex")]
            faces = [tuple(points[int(t.attrib[key])] for key in ("v1","v2","v3"))
                     for t in model.findall(".//{*}triangle")]
            if not closed_mesh(faces):
                raise ValueError(f"3MF non chiuso o non orientato: {three}")
            same_size(three,extent(points),expected)
        if reference_3mf:
            imported_triangles = verify_reference_3mf(three,expected,wrapper,ModelUnit.MilliMeter)
            if imported_triangles != len(faces):
                raise ValueError(f"Numero di triangoli 3MF diverso dopo l'importazione: {three}")
        if cq is not None:
            shape = cq.importers.importStep(str(step)).val()
            if not shape.isValid():
                raise ValueError(f"Solido STEP non valido: {step}")
            box = shape.BoundingBox()
            same_size(step,(box.xlen,box.ylen,box.zlen),expected)
        result.append({"part":entry["component"],"stl_triangles":len(triangles),
                       "3mf_triangles":len(faces),
                       "sha256":{p.suffix:sha256(p.read_bytes()).hexdigest()
                                 for p in (stl,three,step)}})
    if cq is not None:
        assembly = cq.importers.importStep(str(folder/"assembly/SPERIMENTALE_telaio_virtuale.step"))
        box = assembly.val().BoundingBox()
        production = json.loads((folder/"reports/production.json").read_text(encoding="utf-8"))
        same_size("assieme STEP",(box.xlen,box.ylen,box.zlen),production["assembly_bbox_mm"])
    report = {"all_step_reimported":verify_steps,"unique_parts":len(result),"parts":result}
    if reference_3mf:
        report["reference_3mf"] = {"library":"Lib3MF","version":list(wrapper.GetLibraryVersion()),
                                   "strict":True,"imported_parts":len(result)}
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--skip-step",action="store_true")
    parser.add_argument("--reference-3mf",action="store_true",
                        help="Controlla i 3MF anche con il lettore rigoroso Lib3MF, se installato.")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    result=verify(args.folder,not args.skip_step,reference_3mf=args.reference_3mf)
    args.out.write_text(json.dumps(result,indent=2)+chr(10),encoding="utf-8")
    print(result["unique_parts"],"tipi CAD verificati")


if __name__=="__main__":
    main()
