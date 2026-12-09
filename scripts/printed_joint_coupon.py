"""Geometria di un provino di giunzione con ferma-chiavetta tutto stampato."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from robochess.robotics.printed_frame import Frame
from robochess.robotics.printed_cad import (
    assembly_interference, cad_backend, mesh, orient, retained_fasteners, sleeve, tube, write_3mf,
)


def build(out):
    cq = cad_backend()
    f = Frame.ribbed_candidate()
    out.mkdir(parents=True,exist_ok=True)
    half = tube(cq,110.,f)
    coupling = sleeve(cq,f)
    pin, keeper, stop_x = retained_fasteners(cq, f.section)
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
    seated = keeper.translate((stop_x,0,0))
    pull = assembly_interference([pin.translate((-2,0,0)).val(), seated.val()])
    withdrawal_checks = [{"travel_mm":travel,"interference":assembly_interference(
        [pin.val(),seated.translate((0,0,-travel)).val()])} for travel in range(1,19)]
    if not pull or any(check["interference"] for check in withdrawal_checks):
        raise ValueError("La prova digitale di estrazione del fermo non corrisponde al profilo atteso.")
    record={"status":"Solo provino sperimentale, fuori dalla distinta del telaio",
            "parts_placed":len(copies),"positive_volume_interference":interference,
            "lock_slot_mm":[3.4,5.4],"keeper_shaft_mm":[3.,5.],
            "retention":"fermo trasversale attraverso la coda, con testa di battuta",
            "key_withdrawal_2_mm_interference":pull,
            "keeper_withdrawal_samples":withdrawal_checks,
            "remaining":"Verificare sfilamento del fermo, fatica, taglio, gioco e usura su banco protetto."}
    (out/"assembly_check.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    print(record)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    build(parser.parse_args().out)


if __name__=="__main__":
    main()
