"""Compare the verified envelope and beam scenarios with CAD-derived self-weight."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from robochess.robotics.printed_beam import midpoint_deflection
from robochess.robotics.printed_frame import Frame
from robochess.robotics.printed_spaceframe import study


def read(folder, file):
    return json.loads((folder/file).read_text(encoding="utf-8"))


def summary(folder):
    p = read(folder,"reports/production.json")
    parts = read(folder,"bill_of_materials/parts.json")
    frame = read(folder,"cad/source/parameters.json")
    span = p["ideal_solid_span_mm"]
    inertia = p["section_i_mm4"]
    central = [row for row in parts if row["component"].startswith("traversa_centrale")]
    coupler = next(row for row in parts if row["component"]=="manicotto_stampa")
    key = next(row for row in parts if row["component"]=="chiavetta_prototipo")
    splices = sum(row["quantity"] for row in central)-1
    mass = (sum(row["quantity_grams"] for row in central) +
            splices*(coupler["mass_each_g"]+2*key["mass_each_g"]))/1000.
    gravity = 9.80665
    uniform = mass*gravity/span
    force = p["static_force_n"]
    scenarios = []
    for multiple in (1.,2.,3.):
        for spring in (None,1.,.1):
            values = [midpoint_deflection(span,1000.*inertia,force*multiple,n,spring,uniform)
                      for n in (6,12,24)]
            scenarios.append({"arm_force_multiple":multiple,"spring_over_ei_l":spring,"elements":[6,12,24],
                              "combined_deflection_mm":values})
    return {"height":frame["height"],"section":frame["section"],"wall":frame["wall"],
            "base_module_mass_g":p["grams_parts"],"beam_span_mm":span,
            "beam_mass_kg":mass,"uniform_self_weight_n_mm":uniform,
            "hypothetical_modulus_mpa":1000.,"vertical_load_cases":scenarios}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders",type=Path,nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--spaceframe",type=Path)
    args=parser.parse_args()
    cases=[summary(folder) for folder in args.folders]
    args.out.write_text(json.dumps(cases,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    if args.spaceframe:
        studies=[study(Frame(**read(folder,"cad/source/parameters.json"))) for folder in args.folders]
        args.spaceframe.write_text(json.dumps(studies,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")


if __name__=="__main__":
    main()
