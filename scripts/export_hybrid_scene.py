"""Extract lightweight render and collision data from the Phase 1 STEP."""

import gzip
import hashlib
import json
from itertools import product
from pathlib import Path

import cadquery as cq


ROOT = Path(__file__).resolve().parents[1]
P01 = ROOT / "hardware/overhead/hybrid"
STEP = P01 / "step/PRELIMINARE_assieme_hybrid.step"
ASSET = ROOT / "robochess/robotics/data/hybrid_p01.json.gz"
PROFILE = P01.parent / ("full_3d_printed/variants/vassoi_due_quote/reports/"
                       "synthetic_motion_profile_58_250.json")


def rounded(values):
    return tuple(round(value, 6) for value in values)


def envelopes(name, solid):
    vertices = [vertex.Center() for vertex in solid.Vertices()]
    axes = tuple(tuple(sorted({round(v.toTuple()[i], 6) for v in vertices})) for i in range(3))
    if name.startswith(("D01_", "D02_")):
        # A world AABB would close most of the access through an X brace.
        edge = max((edge for edge in solid.Edges() if edge.geomType() == "LINE"),
                   key=lambda edge: edge.Length())
        longitudinal = (edge.endPoint() - edge.startPoint()).normalized()
        normal = cq.Vector(0, 1, 0) if name.startswith("D01") else cq.Vector(1, 0, 0)
        basis = (longitudinal, normal.cross(longitudinal), normal)
        projections = [tuple(vertex.dot(axis) for vertex in vertices) for axis in basis]
        low = tuple(min(values) for values in projections)
        high = tuple(max(values) for values in projections)
        center = sum((axis * ((a + b)/2) for axis, a, b in zip(basis, low, high)), cq.Vector())
        return [], [rounded(center.toTuple()), rounded((b-a)/2 for a, b in zip(low, high)),
                    [rounded(axis.toTuple()) for axis in basis]]
    if name.startswith(("S01_", "S02_", "S03_", "A01_")):
        cells = product(*(zip(axis, axis[1:]) for axis in axes))
        boxes = [(tuple(a for a, _ in cell), tuple(b for _, b in cell)) for cell in cells
                 if solid.isInside(tuple((a + b)/2 for a, b in cell))]
        assert abs(sum((hi[0]-lo[0])*(hi[1]-lo[1])*(hi[2]-lo[2]) for lo, hi in boxes)
                   - solid.Volume()) < .01, name
        return boxes, None
    bounds = solid.BoundingBox()
    return [(rounded((bounds.xmin, bounds.ymin, bounds.zmin)),
             rounded((bounds.xmax, bounds.ymax, bounds.zmax)))], None


def main():
    assembly = cq.Assembly.load(str(STEP))
    params = json.loads((P01 / "parametri.json").read_text(encoding="utf-8"))
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    frame = profile.pop("printed_frame")
    asset = {
        "revision": params["revision"],
        "step_sha256": hashlib.sha256(STEP.read_bytes()).hexdigest(),
        "profile": profile,
        "camera": [frame[f"camera_{axis}"] for axis in "xyz"],
        "outer_tray_z": frame["outer_tray_z"],
        "shim": {key: params[key] for key in ("beam_floor_z", "plate_thickness",
                                             "shim_total", "shim_step", "shim_max")},
        "parts": {},
    }
    assert len(assembly.children) == 74
    for child in assembly.children:
        name = child.name
        if name.startswith("REF_"):
            continue
        solid = child.obj.moved(child.loc)
        vertices, triangles = solid.tessellate(.35, .2)
        boxes, oriented = envelopes(name, solid)
        asset["parts"][name] = {
            "vertices": [rounded(vertex.toTuple()) for vertex in vertices],
            "triangles": triangles, "boxes": boxes, "oriented": oriented,
        }
    ASSET.parent.mkdir(exist_ok=True)
    ASSET.write_bytes(gzip.compress(json.dumps(asset, separators=(",", ":")).encode(), mtime=0))
    print(f"{len(asset['parts'])} solidi P01 · {ASSET.stat().st_size} byte")


if __name__ == "__main__":
    main()
