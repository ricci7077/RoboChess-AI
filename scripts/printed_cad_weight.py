"""Confronta peso proprio e frequenze ideali usando le masse dei solidi STEP."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from math import inf
from pathlib import Path

from robochess.game import write_json
from robochess.robotics.printed_cad import cad_backend
from robochess.robotics.printed_frame import Frame, MATERIAL_DENSITY
from robochess.robotics.printed_spaceframe import GRAVITY, directional_splice_study, solve


PARAMETERS = Path("cad/source/parameters.json")
ASSEMBLY = Path("assembly/SPERIMENTALE_telaio_virtuale.step")


def compare(project, *, joint_reference=None, subdivisions=(4,8)):
    parameter_path = project / PARAMETERS
    assembly_path = project / ASSEMBLY
    raw_parameters = parameter_path.read_bytes()
    frame = Frame(**json.loads(raw_parameters))
    solids = cad_backend().importers.importStep(str(assembly_path)).solids().vals()
    density_kg_mm3 = MATERIAL_DENSITY[frame.material]/1e6
    masses = [(solid.Volume()*density_kg_mm3,solid.Center().toTuple()) for solid in solids]
    mass = sum(weight for weight,_ in masses)
    if not mass > 0.:
        raise ValueError("L'assieme STEP non contiene solidi con massa positiva.")
    center = [sum(weight*point[i] for weight,point in masses)/mass for i in range(3)]
    scenarios = []
    for elements in subdivisions:
        opts = {"point_force":(0.,3.,-9.5468),"splice_stiffness":inf,"member_actions":True,"modal":True}
        scenarios.append({"subdivisions_per_centerline":elements,
                          "ideal_member_weight":solve(frame,elements,**opts),
                          "step_frame_weight":solve(frame,elements,**opts,cad_masses=masses)})
    return {
        "frame":asdict(frame), "cad_material_scenario":frame.material,
        "source_sha256":{PARAMETERS.as_posix():sha256(raw_parameters).hexdigest(),
                         ASSEMBLY.as_posix():sha256(assembly_path.read_bytes()).hexdigest()},
        "step_body_count":len(solids), "step_mass_kg":mass, "step_center_of_mass_mm":center,
        "step_weight_n":mass*GRAVITY,
        "scope":"Gravity and undamped modes from point masses at positioned STEP solid centers. Solid intrinsic inertia is excluded. Virtual robot point mass and fixed feet. Trays and parts outside the frame STEP are excluded.",
        "scenarios":scenarios,
        "step_splice_sensitivity":directional_splice_study(frame,joint_reference,cad_masses=masses,
                                                          subdivisions=subdivisions),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--joint-reference",type=float,help="Rigidezza di riferimento dei manicotti in N mm/rad.")
    parser.add_argument("--elements",type=int,action="append",help="Suddivisione per asse. Ripetibile.")
    args = parser.parse_args()
    if args.out.resolve() in {(args.project / source).resolve() for source in (PARAMETERS,ASSEMBLY)}:
        parser.error("Scegli un file di uscita separato dai file CAD di ingresso.")
    subdivisions = tuple(sorted(set(args.elements))) if args.elements else (4,8)
    if any(n < 2 or n % 2 for n in subdivisions):
        parser.error("Le suddivisioni devono essere pari e almeno 2.")
    write_json(args.out,compare(args.project,joint_reference=args.joint_reference,subdivisions=subdivisions))


if __name__ == "__main__":
    main()
