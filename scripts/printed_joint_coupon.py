"""Geometria di un provino di giunzione con ferma-chiavetta tutto stampato."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from robochess.robotics.printed_frame import Frame
from robochess.robotics.printed_cad import (
    assembly_interference, box, cad_backend, mesh, orient, sleeve, tube, write_3mf,
)


def build(out):
    cq = cad_backend()
    f = Frame.ribbed_candidate()
    s = f.section
    out.mkdir(parents=True,exist_ok=True)
    half = tube(cq,110.,f)
    coupling = sleeve(cq,f)
    travel_length = s+18.
    stop_x = s/2+5.
    pin = box(cq,travel_length,9.4,9.4).union(box(cq,6,16,16,(-travel_length/2+3,0,0)))
    pin = pin.cut(box(cq,3.4,5.4,11.,(stop_x,0,0)))
    keeper = box(cq,3.,5.,17.).union(box(cq,3.,10.,3.,(0,0,-7.5)))
    products = {"tubo":half,"manicotto":coupling,"chiavetta_forata":pin,"fermo_trasversale":keeper}
    copies = [half.translate((-55.,0,0)).val(),half.translate((55.,0,0)).val(),coupling.val()]
    for x in (-18.,18.):
        copies.append(orient(pin,2).translate((x,0,0)).val())
        # The keeper runs through the tail slot, perpendicular to the key.
        copies.append(orient(keeper.translate((stop_x,0,0)),2).translate((x,0,0)).val())
    interference = assembly_interference(copies)
    if interference:
        raise ValueError(f"Sovrapposizione non prevista nel provino: {interference}")
    for name,part in products.items():
        if len(part.solids().vals())!=1 or not part.val().isValid():
            raise ValueError(f"Solido di provino non valido: {name}")
        bb=part.val().BoundingBox()
        plate=part.translate((0,0,-bb.zmin))
        points,triangles=mesh(plate)
        prefix = out / f"PROVINO_{name}"
        cq.exporters.export(plate,str(prefix.with_suffix(".stl")),tolerance=.08,angularTolerance=.12)
        cq.exporters.export(plate,str(prefix.with_suffix(".step")))
        write_3mf(prefix.with_suffix(".3mf"),name,points,triangles)
    cq.exporters.export(cq.Compound.makeCompound(copies),str(out/"PROVINO_assieme.step"))
    record={"status":"Solo provino sperimentale, fuori dalla distinta del telaio",
            "parts_placed":len(copies),"positive_volume_interference":interference,
            "lock_slot_mm":[3.4,5.4],"keeper_shaft_mm":[3.,5.],
            "retention":"fermo trasversale attraverso la coda, con testa di battuta",
            "remaining":"Verificare sfilamento del fermo, fatica, taglio, gioco e usura su banco protetto."}
    (out/"assembly_check.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    print(record)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    build(parser.parse_args().out)


if __name__=="__main__":
    main()
