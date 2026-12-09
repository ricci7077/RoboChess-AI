"""Generate and check the isolated P01 mechanical package, in millimetres."""

import json
from dataclasses import dataclass
from itertools import combinations, product
from math import hypot
from pathlib import Path
from shutil import copyfile

import cadquery as cq
import ezdxf

from viste import write_views


ROOT = Path(__file__).resolve().parent
PRINTED = ROOT.parent / "full_3d_printed" / "variants"
TRAYS = PRINTED / "vassoi_due_quote"
PARAM = json.loads((ROOT / "parametri.json").read_text(encoding="utf-8"))
MOTION = json.loads((TRAYS / "reports/synthetic_motion_profile_58_250.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Part:
    code: str
    group: str
    solid: cq.Shape
    drawing: tuple[tuple[float, float, float], ...] | None = None


def block(center, size):
    return cq.Workplane("XY").box(*size).val().translate(center)


def drilled_plate(width, depth, thickness, holes, diameter):
    plate = cq.Workplane("XY").rect(width, depth).extrude(thickness)
    return plate.faces(">Z").workplane().pushPoints(holes).hole(diameter).val()


def angle_corner(corner, first, second, width=40, thickness=5):
    # Position an envelope shared by the two legs. The remaining axis is the bracket width.
    def leg(direction, other):
        center = list(corner)
        size = [width, width, width]
        for (axis, sign), dimension in ((direction, 40), (other, thickness)):
            size[axis] = dimension
            center[axis] += sign * dimension / 2
        return block(center, size)

    return leg(first, second).fuse(leg(second, first)).clean()


def steel_strap(start, end, outward):
    width = PARAM["strap_width"]
    thickness = PARAM["strap_thickness"]
    margin = PARAM["strap_end_allowance"]
    axis = cq.Vector(*end) - cq.Vector(*start)
    length = axis.Length
    mid = (cq.Vector(*start) + cq.Vector(*end)) * 0.5
    plane = cq.Plane(mid, axis, outward)
    solid = cq.Workplane(plane).rect(length + 2 * margin, width).extrude(thickness)
    solid = solid.cut(cq.Workplane(plane).pushPoints([(-length/2, 0), (length/2, 0)]).circle(4.5).extrude(thickness))
    outline = tuple(plane.toWorldCoords((u, v, thickness)).toTuple()
                    for u, v in product((-length/2 - margin, length/2 + margin), (-width/2, width/2)))
    return solid.val(), outline


def model():
    p = PARAM
    x0, x1 = p["post_centers_x"]
    y0, y1 = p["post_centers_y"]
    section = p["post_section"]
    half = section / 2
    cx, cy = MOTION["arm_origin"][:2]
    bench = p["board_z"] - MOTION["board_thickness_mm"]
    top = p["post_top_z"]
    beam_z = p["beam_floor_z"]
    beam_h = p["beam_depth"]
    plate_z = beam_z - p["shim_total"] - p["plate_thickness"]
    assert 0 <= p["shim_total"] <= p["shim_max"] and p["shim_total"] % p["shim_step"] == 0
    assert (cx, cy) == ((x0 + x1) / 2, (y0 + y1) / 2)
    span_x, span_y = x1 - x0 - section, y1 - y0 - section
    parts = []

    def add(code, group, center, size):
        parts.append(Part(code, group, block(center, size)))

    for index, (x, y) in enumerate(product((x0, x1), (y0, y1)), 1):
        add(f"P01_{index}", "montanti", (x, y, (bench + top)/2), (section, section, top - bench))
        sx, sy = (1 if x == x0 else -1), (1 if y == y0 else -1)
        toe = block((x, y + sy * (half + 28), beam_z - 4), (40, 56, 8))
        heel = block((x, y + sy * (half + 4), beam_z - 30), (40, 8, 60))
        parts.append(Part(f"S01_{index}", "sedi", toe.fuse(heel).clean()))
        for leg, axis, sign in (("X", 0, -sx), ("Y", 1, sy)):
            corner = [x, y, bench]
            corner[axis] += sign * half
            parts.append(Part(f"A01_{index}_{leg}", "ancoraggi", angle_corner(corner, (axis, sign), (2, 1))))
        for level, z in (("basso", p["lower_rail_center_z"]), ("alto", p["upper_end_rail_center_z"])):
            solid = angle_corner((x + sx*half, y + sy*half, z), (0, sx), (1, sy))
            parts.append(Part(f"S03_{level}_{index}", "squadre", solid))
    for index, y in enumerate((y0, y1), 1):
        for label, z in (("basso", p["lower_rail_center_z"]), ("alto", p["upper_end_rail_center_z"])):
            add(f"P02_{label}_{index}", "cornice", (cx, y, z), (span_x, section, section))
    for index, x in enumerate((x0, x1), 1):
        add(f"P03_{index}", "longheroni", (x, cy, beam_z + beam_h/2), (section, span_y, beam_h))
    for index, dy in enumerate(p["beam_offsets_y"], 1):
        add(f"P04_{index}", "traverse", (cx, cy + dy, beam_z + beam_h/2), (span_x, section, beam_h))
        for n, ((x, sx), sy) in enumerate(product(((x0, 1), (x1, -1)), (1, -1)), 1):
            solid = angle_corner((x+sx*half, cy+dy+sy*half, beam_z+beam_h/2), (0, sx), (1, sy), beam_h)
            parts.append(Part(f"S02_{index}_{n}", "squadre", solid))

    low, high = p["strap_levels_z"]
    offset = p["strap_second_plane_offset"]
    rear_shift = p["strap_rear_elevation_shift"]
    for diag in range(2):
        z0, z1 = (low, high) if diag == 0 else (high, low)
        y = y1 + half + diag * offset
        solid, outline = steel_strap((x0, y, z0 + rear_shift), (x1, y, z1 + rear_shift), (0, 1, 0))
        parts.append(Part(f"D01_{diag+1}", "diagonali", solid, outline))
        for side, (x, normal) in enumerate(((x0, -1), (x1, 1)), 1):
            face = x + normal * (half + diag * offset)
            solid, outline = steel_strap((face, y0, z0), (face, y1, z1), (normal, 0, 0))
            parts.append(Part(f"D02_{side}_{diag+1}", "diagonali", solid, outline))

    holes = tuple(product(p["plate_bolt_offsets_x"], p["beam_offsets_y"]))
    plate = drilled_plate(*p["plate_xy"], p["plate_thickness"], holes, p["plate_frame_hole_diameter"])
    parts.append(Part("M01", "piastra", plate.translate((cx, cy, plate_z))))
    if p["shim_total"]:
        spacer = drilled_plate(p["shim_size"], p["shim_size"], p["shim_total"], [(0, 0)], p["plate_frame_hole_diameter"])
        for index, (x, y) in enumerate(holes, 1):
            parts.append(Part(f"M02_{index}", "spessori", spacer.translate((cx+x, cy+y, plate_z+p["plate_thickness"]))))

    camera = MOTION["printed_frame"]
    camera_length = y0 - half - camera["camera_y"]
    add("P05", "webcam", (cx, camera["camera_y"] + camera_length/2, p["upper_end_rail_center_z"]), (section, camera_length, section))
    for index, direction in enumerate((-1, 1), 1):
        corner = (cx + direction*half, y0 - half, p["upper_end_rail_center_z"])
        parts.append(Part(f"S03_webcam_{index}", "webcam", angle_corner(corner, (0, direction), (1, -1))))
    add("REF_scacchiera", "riferimenti", (cx, cy, bench/2), (MOTION["board_mm"], MOTION["board_mm"], -bench))
    add("REF_base_RoArm", "riferimenti", (cx, cy, plate_z - 1.5), (*p["robot_base_xy"], 3))
    trays = cq.importers.importStep(str(TRAYS / "assembly/SPERIMENTALE_vassoi_posizionati.step"))
    for index, solid in enumerate(trays.solids().vals(), 1):
        parts.append(Part(f"V_{index:02}", "depositi", solid))

    geometry = {
        "x_centers": [x0, x1], "y_centers": [y0, y1], "center": [cx, cy],
        "bench_z": bench, "top_z": top, "plate_z": plate_z, "plate_holes": holes,
        "historical_mount_z": MOTION["printed_frame"]["height"],
        "mount_offset_from_historical": plate_z - MOTION["printed_frame"]["height"],
        "width": x1 - x0 + section, "depth": y1 - y0 + section, "section": section,
        "post_length": top - bench, "span_x": span_x, "span_y": span_y,
        "camera_length": camera_length, "camera_xyz": [camera[f"camera_{axis}"] for axis in "xyz"],
        "adjustment": [beam_z - p["plate_thickness"] - p["shim_max"], beam_z - p["plate_thickness"]],
        "diagonal_rear": hypot(x1 - x0, high - low) + 2 * p["strap_end_allowance"],
        "diagonal_side": hypot(y1 - y0, high - low) + 2 * p["strap_end_allowance"],
    }
    return parts, geometry


COLORS = {"montanti": "#768b9b", "cornice": "#a4b8c5", "longheroni": "#447085", "traverse": "#447085",
          "sedi": "#af7652", "diagonali": "#844e35", "piastra": "#c78d36", "spessori": "#e4ad55",
          "riferimenti": "#8c9795", "depositi": "#429484", "webcam": "#8171a0",
          "squadre": "#405a6b", "ancoraggi": "#67753d"}


def write_exports(parts, geometry):
    step = ROOT / "step"
    step.mkdir(exist_ok=True)
    assembly = cq.Assembly(name="RoboChess_Hybrid_P01_studio_preliminare")
    for item in parts:
        rgb = tuple(int(COLORS[item.group][i:i+2], 16)/255 for i in (1, 3, 5))
        assembly.add(item.solid, name=item.code, color=cq.Color(*rgb))
    assembly.export(str(step / "PRELIMINARE_assieme_hybrid.step"))
    plate = next(item for item in parts if item.code == "M01")
    cx, cy = geometry["center"]
    cq.exporters.export(plate.solid.translate((-cx, -cy, -geometry["plate_z"])), str(step / "PRELIMINARE_piastra_grezza.step"))

    doc = ezdxf.new("R2010", units=4)
    doc.header["$INSUNITS"] = 4
    doc.layers.new("CUT_PLATE_ONLY")
    space = doc.modelspace()
    x, y = (value/2 for value in PARAM["plate_xy"])
    layer = {"layer": "CUT_PLATE_ONLY"}
    space.add_lwpolyline([(-x, -y), (x, -y), (x, y), (-x, y)], close=True, dxfattribs=layer)
    for hole in geometry["plate_holes"]:
        space.add_circle(hole, PARAM["plate_frame_hole_diameter"]/2, dxfattribs=layer)
    doc.saveas(ROOT / "disegni/PRELIMINARE_piastra_solo_interfaccia_telaio.dxf")


def copy_accessories():
    target = ROOT / "stl"
    target.mkdir(exist_ok=True)
    for component in ("vassoio_5_posizioni", "supporto_vassoio_rialzato_88_mm", "supporto_vassoio_rialzato_98_mm"):
        name = f"SPERIMENTALE_{component}.stl"
        copyfile(TRAYS / "cad/stl" / name, target / name)
    webcam = PRINTED / "nervato/test_samples/webcam"
    for component in ("base", "culla", "perno", "indice"):
        name = f"PROVINO_webcam_{component}.stl"
        copyfile(webcam / name, target / name)


def bbox(shape):
    b = shape.BoundingBox()
    return [(b.xmin, b.xmax), (b.ymin, b.ymax), (b.zmin, b.zmax)]


def verify(parts, data):
    frame = [part for part in parts if part.group not in {"depositi", "riferimenti"}]
    static = [part for part in parts if part.group == "depositi" or part.code == "REF_scacchiera"]
    assert len(static) == 19
    bounding_boxes = {part.code: bbox(part.solid) for part in parts}

    def overlap(first, second):
        bounds = zip(bounding_boxes[first.code], bounding_boxes[second.code], strict=True)
        return (all(min(b, d) - max(a, c) > 1e-5 for (a, b), (c, d) in bounds)
                and first.solid.intersect(second.solid).Volume() > 0.001)

    contacts = [[a.code, b.code] for a, b in product(frame, static) if overlap(a, b)]
    metal_contacts = [[a.code, b.code] for a, b in combinations(frame, 2) if overlap(a, b)]
    assert not contacts and not metal_contacts, (contacts, metal_contacts)
    assert all(part.solid.isValid() for part in parts)
    extent = bbox(cq.Compound.makeCompound([part.solid for part in frame]))
    root = ROOT / "step/PRELIMINARE_assieme_hybrid.step"
    recovered = cq.importers.importStep(str(root)).solids().size()
    assert recovered == len(parts), (recovered, len(parts))
    dxf = ezdxf.readfile(ROOT / "disegni/PRELIMINARE_piastra_solo_interfaccia_telaio.dxf")
    assert dxf.units == 4 and len(dxf.modelspace().query("CIRCLE")) == 4 and len(dxf.modelspace().query("LWPOLYLINE")) == 1
    width_depth_without_camera = bbox(cq.Compound.makeCompound([part.solid for part in frame if part.group != "webcam"]))
    evidence = {**data, "modeled_solids": len(parts), "reimported_step_solids": recovered,
                "static_pairs_checked": len(frame) * len(static), "positive_static_intersections": contacts,
                "metal_pairs_checked": len(frame) * (len(frame)-1)//2, "positive_metal_intersections": metal_contacts,
                "metal_model_extent": extent, "metal_model_extent_without_camera": width_depth_without_camera,
                "motion_cases_executed": 0}
    (ROOT / "verifiche_geometriche.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))


def main():
    parts, geometry = model()
    (ROOT / "disegni").mkdir(exist_ok=True)
    write_views(ROOT / "disegni", parts, geometry, PARAM, MOTION, COLORS)
    write_exports(parts, geometry)
    copy_accessories()
    verify(parts, geometry)


if __name__ == "__main__":
    main()
