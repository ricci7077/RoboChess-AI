"""CAD sperimentale e rapporti di produzione. CadQuery è una dipendenza opzionale."""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import asdict, dataclass
from functools import lru_cache
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .printed_beam import beam_screen
from .printed_braces import BRACE_OFFSET, BRACE_THICKNESS, BRACE_WIDTH, LAP_HALF, PIN_DIAMETER, PIN_HOLE, brace_layout
from .printed_frame import (
    KEY_RETAINED, MATERIAL_DENSITY, PRINTERS, TRAY_PLATE_LENGTH, TRAY_PLATE_THICKNESS, TRAY_PLATE_WIDTH, TRAY_STAND_LENGTH,
    TRAY_STAND_SPACING, TRAY_STAND_WIDTH, Frame, architecture_screen, bounds, foot_centers,
    locking_sites, modules, node_directions, nodes, runs, splice_centers,
)


WARNING = "SPERIMENTALE - NON APPROVATO PER CARICHI SOSPESI"
CAD_DIR = Path("hardware/overhead/full_3d_printed")
CORE_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"


def cad_backend():
    try:
        import cadquery as cq
    except ImportError as error:
        raise RuntimeError("Esportazione CAD disponibile con CadQuery 2.8 nell'ambiente di RoboChess.") from error
    return cq


def box(cq, x, y, z, xyz=(0,0,0)):
    return cq.Workplane("XY").box(x,y,z).translate(xyz)


def tube(cq, length, frame):
    section, wall = frame.section, frame.wall
    bore = section - 2*wall
    shape = box(cq,length,section,section).cut(box(cq,length+2,bore,bore))
    if frame.ribbed:
        # The bore and local wall at the locking holes stay constant across the lap.
        collar = min(38.,length/2)
        throat = frame.sleeve_bore
        pad = (bore-throat)/2
        if pad > 0:
            center = (bore+throat)/4+.01
            for offset in (-(length-collar)/2,(length-collar)/2):
                for side in (-1,1):
                    shape = shape.union(box(cq,collar,pad+.02,18.,(offset,side*center,0)))
                    shape = shape.union(box(cq,collar,26.,pad+.02,(offset,0,side*center)))
        span = length-2*collar
        if span > 0:
            rib_mid = bore/2-3.49
            for sign in (-1,1):
                for divider in (-bore/6,bore/6):
                    shape = shape.union(box(cq,span,7.,4.,(0,sign*rib_mid,divider)))
                    shape = shape.union(box(cq,span,4.,7.,(0,divider,sign*rib_mid)))
    for x in (18-length/2,length/2-18):
        shape = shape.cut(box(cq,10,10,section+2,(x,0,0)))
    return shape


def sleeve(cq, frame, fit=None, one_side=False):
    fit = frame.fit if fit is None else fit
    bore = frame.sleeve_bore - 2*fit
    length = 36. if one_side else 72.
    shape = box(cq,length,bore,bore).cut(box(cq,length+2,bore-10,bore-10))
    for x in ((0.,) if one_side else (-18.,18.)):
        shape = shape.cut(box(cq,10,10,bore+2,(x,0,0)))
    return shape


def orient(shape, axis, negative=False):
    if axis == 1:
        shape = shape.rotate((0,0,0),(0,0,1),90)
    if axis == 2:
        shape = shape.rotate((0,0,0),(0,1,0),-90)
    if negative:
        rotation_axis = (0,1,0) if axis == 2 else (0,0,1)
        shape = shape.rotate((0,0,0),rotation_axis,180)
    return shape


def retained_fasteners(cq, section):
    length = section + 18.
    tail = section/2 + 5.
    key = box(cq,length,9.4,9.4).union(box(cq,6,16,16,(-length/2+3,0,0)))
    key = key.cut(box(cq,3.4,5.4,11.,(tail,0,0)))
    keeper = box(cq,3.,5.,17.).union(box(cq,3.,10.,3.,(0,0,-7.5)))
    return key, keeper, tail


@dataclass
class Part:
    name: str
    shape: object
    quantity: int
    placement: tuple = ()
    axis: int = 0
    sample: bool = False
    flat_axis: int = 0
    positioned: tuple = ()


def brace_shape_at(cq, brace, station, shape):
    plane = cq.Plane(origin=station, xDir=brace.direction, normal=brace.normal)
    return shape.val().moved(cq.Location(plane))


def brace_parts(cq, frame):
    result = []
    pins = []
    anchors = []
    pin = cq.Workplane("XY", origin=(0,0,-BRACE_OFFSET)).circle(PIN_DIAMETER/2).extrude(20.02)
    pin = pin.union(cq.Workplane("XY", origin=(0,0,8.)).circle(5.).extrude(3.))
    depth = BRACE_OFFSET + .05
    anchor = box(cq,2*LAP_HALF,BRACE_WIDTH,depth,(0,0,-depth/2)).cut(
        cq.Workplane("XY", origin=(0,0,-depth-1)).circle(PIN_HOLE/2).extrude(depth+2))
    for side, brace in enumerate(brace_layout(frame), 1):
        stride = brace.stride
        for i in range(brace.count):
            t = BRACE_THICKNESS/2
            strip = box(cq,stride+2*LAP_HALF,BRACE_WIDTH,BRACE_THICKNESS,(stride/2,0,0))
            strip = strip.cut(box(cq,2*LAP_HALF,BRACE_WIDTH+2,t+1,(0,0,-(t+1)/2)))
            sign = -1 if i == brace.count-1 else 1
            strip = strip.cut(box(cq,2*LAP_HALF,BRACE_WIDTH+2,t+1,(stride,0,sign*(t+1)/2)))
            for x in (0.,stride):
                strip = strip.cut(cq.Workplane("XY", origin=(x,0,-t-1)).circle(PIN_HOLE/2).extrude(2*t+2))
            result.append(Part(f"controvento-{side}-{i+1}", strip, 1,
                               positioned=(brace_shape_at(cq,brace,brace.station(i),strip),)))
        pins.extend(brace_shape_at(cq,brace,brace.station(i),pin) for i in range(brace.count+1))
        for station in (brace.start,brace.end):
            post = tuple(p-n*(frame.section/2+BRACE_OFFSET) for p,n in zip(station,brace.normal))
            anchors.append((post, brace_shape_at(cq,brace,station,anchor)))
    result.append(Part("perno_controvento",pin,len(pins),flat_axis=2,positioned=tuple(pins)))
    return result, anchors


def frame_parts(cq, frame):
    counts = {}
    s = frame.section
    diagonals, anchors = brace_parts(cq,frame) if frame.architecture == "Reticolare" else ([],[])
    anchored_posts = []
    for run in runs(frame):
        for center,length in modules(frame,run):
            fittings = [part for point,part in anchors if run.axis==2 and point[:2]==center[:2]
                        and abs(point[2]-center[2]) < length/2]
            if fittings:
                placed = orient(tube(cq,length,frame),2).translate(center)
                for fitting in fittings:
                    placed = placed.union(cq.Workplane("XY").newObject([fitting]))
                local = placed.translate(tuple(-v for v in center)).rotate((0,0,0),(0,1,0),90)
                anchored_posts.append(Part(f"montante_con_attacco-{len(anchored_posts)+1}",local,1,
                                           ((center,2),)))
                continue
            key = (run.label,round(length,5))
            counts.setdefault(key,[]).append((center,run.axis))
    parts = [Part(f"{label.replace(' ','_')}-{index}",tube(cq,length,frame),len(poses),tuple(poses))
             for index,((label,length),poses) in enumerate(counts.items(),1)]
    splices = splice_centers(frame)
    parts.append(Part("manicotto_stampa",sleeve(cq,frame),len(splices),tuple(splices)))
    node_fasteners = 0
    for index, center in enumerate(nodes(frame),1):
        # A T along the side rail; three tongues enter the adjoining tube ends.
        directions = node_directions(frame, center)
        node_fasteners += len(directions)
        shape = box(cq,s,s,s)
        if frame.ribbed or frame.pocketed_nodes:
            # The cavity is accessible from above and leaves an 18 mm floor.
            pocket = s-18.
            shape = shape.cut(box(cq,s-18.,s-18.,pocket+2.,(0,0,10.)))
            web = box(cq,9.,s-17.98,pocket,(0,0,9.))
            shape = shape.union(web).union(box(cq,s-17.98,9.,pocket,(0,0,9.)))
        for axis, sign in directions:
            position = [0.,0.,0.]
            position[axis] = sign*(s/2+17.98)
            shape = shape.union(orient(sleeve(cq,frame,one_side=True),axis,sign<0).translate(position))
        parts.append(Part(f"nodo-{index}",shape,1,((center,0),)))
    if frame.joint == KEY_RETAINED:
        key, keeper, tail = retained_fasteners(cq, s)
        sites = locking_sites(frame)
        keepers = tuple(((x-tail,y,z) if axis == 2 else (x,y,z+tail),axis)
                        for (x,y,z),axis in sites)
        parts += [Part("chiavetta_forata",key,len(sites),sites,axis=2),
                  Part("fermo_trasversale",keeper,len(keepers),keepers,axis=2,flat_axis=2)]
    else:
        key_length = s + 10
        key = box(cq,key_length,9.4,9.4).union(box(cq,6,16,16,(-key_length/2+3,0,0)))
        parts.append(Part("chiavetta_prototipo",key,len(splices)*2 + node_fasteners))
    foot = box(cq,s+8,s+8,5).union(orient(sleeve(cq,frame,one_side=True),2).translate((0,0,20.5)))
    feet = foot_centers(frame)
    parts.append(Part("piedino",foot,len(feet),tuple((center,0) for center in feet)))
    return parts + anchored_posts + diagonals


def placed_solids(part):
    shape = orient(part.shape,part.axis)
    return tuple(orient(shape,axis).translate(at).val() for at,axis in part.placement) + part.positioned


@lru_cache(maxsize=3)
def assembly_triangles(frame):
    """Same articulated-free solids used in the STEP assembly, in board coordinates."""
    cq = cad_backend()
    solids = [solid for part in frame_parts(cq,frame) for solid in placed_solids(part)]
    solids.extend(part.shape.translate(center).val()
                  for part, centers in tray_stand_parts(cq,frame) for center in centers)
    triangles = []
    for solid in solids:
        vertices, faces = solid.tessellate(.3,.25)
        points = [v.toTuple() for v in vertices]
        triangles.extend(tuple(points[i] for i in face) for face in faces)
    return tuple(triangles)


def raised_tray_stand(cq, height):
    w,l = TRAY_STAND_WIDTH,TRAY_STAND_LENGTH
    cap = min(4.,height/2)
    stand = box(cq,w,l,height).cut(box(cq,w-6,l-6,height-cap+.1,(0,0,-cap/2-.05)))
    peg = cq.Workplane("XY",origin=(0,0,height/2-.02)).circle(2.5).extrude(3.02)
    return stand.union(peg)


def tray_stand_parts(cq, frame):
    if frame.tray_z == 0:
        return []
    from .overhead import printed_profile, tray_stands

    groups = {}
    for center,height in tray_stands(printed_profile(frame)):
        groups.setdefault(height,[]).append(center)
    name = "supporto_vassoio_rialzato"
    return [(Part(name if len(groups) == 1 else f"{name}_{height:g}_mm",
                  raised_tray_stand(cq,height),len(centers)),centers)
            for height,centers in sorted(groups.items())]


def accessory_parts(cq, frame):
    # Separate tray plates allow 15 locations per side, 3 plates of five.
    tray = box(cq,TRAY_PLATE_LENGTH,TRAY_PLATE_WIDTH,TRAY_PLATE_THICKNESS)
    for i in range(5):
        tray = tray.cut(cq.Workplane("XY").center((i-2)*39,0).circle(16).extrude(2).translate((0,0,1.5)))
    if frame.tray_z > 0:
        for x in (-TRAY_STAND_SPACING,TRAY_STAND_SPACING):
            socket = cq.Workplane("XY",origin=(x,0,-3.6)).circle(2.75).extrude(3.4)
            tray = tray.cut(socket)
    cradle = box(cq,72,44,4).union(box(cq,72,4,14,(0,20,8)))
    cable_clip = box(cq,24,20,4).union(box(cq,24,4,12,(0,8,7))).union(box(cq,24,10,4,(0,5,13)))
    locator = box(cq,40,40,4).union(box(cq,40,5,10,(0,-17.5,5))).union(box(cq,5,36,10,(-17.5,2,5)))
    marker = box(cq,35,35,2).cut(box(cq,20,2,3)).cut(box(cq,2,20,3))
    # A bench gauge built from the verified ROS projection. It does not carry the arm.
    gauge = box(cq,118,102,3).cut(box(cq,98.522+2*frame.fit,81.6+2*frame.fit,4,(0,0,0)))
    gauge = gauge.union(box(cq,5,20,3,(-51,0,0)))
    # Reference holes read off the official 92 x 81.6 x 3 STEP solid.
    pattern = box(cq,92,81.6,2)
    for x,y,diameter in [(x,y,3.2) for x in (-17.,17.) for y in (-17.,17.)] + [
                         (-3.01,-12.99,5.),(-3.01,12.99,5.),(-8.5,-7.5,3.),(-8.5,7.5,3.)]:
        hole = cq.Workplane("XY").center(x,y).circle(diameter/2).extrude(4).translate((0,0,-2))
        pattern = pattern.cut(hole)
    items = [Part("vassoio_5_posizioni",tray,6),
             Part("mensola_webcam_provino",cradle,1,sample=True),
             Part("guida_cavo",cable_clip,8),Part("centratore",locator,4),
             Part("riferimento_calibrazione",marker,3),Part("dima_ingombro_base",gauge,1,sample=True),
             Part("dima_fori_STEP_solo_banco",pattern,1,sample=True)]
    for gap in (.2,.35,.5):
        label = str(round(100*gap))
        items += [Part(f"femmina_tolleranza_{label}",tube(cq,55.,frame),1,sample=True),
                  Part(f"maschio_tolleranza_{label}",sleeve(cq,frame,fit=gap,one_side=True),1,sample=True)]
    return items


def mesh(shape):
    vertices, faces = shape.val().tessellate(.08,.12)
    lookup, points, remap = {}, [], []
    for v in vertices:
        xyz = tuple(round(coordinate,6) for coordinate in v.toTuple())
        if xyz not in lookup:
            lookup[xyz] = len(points)
            points.append(xyz)
        remap.append(lookup[xyz])
    triangles = [tuple(remap[index] for index in face) for face in faces]
    edges = Counter(tuple(sorted((a,b))) for a,b,c in triangles for a,b in ((a,b),(b,c),(c,a)))
    oriented = Counter((a,b) for a,b,c in triangles for a,b in ((a,b),(b,c),(c,a)))
    if (not triangles or any(len(set(face))!=3 for face in triangles)
            or any(n!=2 for n in edges.values()) or any(n!=oriented[b,a] for (a,b),n in oriented.items())):
        raise ValueError("Mesh non chiusa, degenerata o non orientata.")
    return points,triangles


def write_3mf(path, name, vertices, triangles):
    model = ET.Element("model", {"unit":"millimeter","xmlns":CORE_NS})
    meta = ET.SubElement(model,"metadata",name="Title")
    meta.text = f"{WARNING} - {name}"
    obj = ET.SubElement(ET.SubElement(model,"resources"),"object",id="1",type="model")
    shape = ET.SubElement(obj,"mesh")
    points = ET.SubElement(shape,"vertices")
    for x,y,z in vertices:
        ET.SubElement(points,"vertex",x=str(x),y=str(y),z=str(z))
    cells = ET.SubElement(shape,"triangles")
    for a,b,c in triangles:
        ET.SubElement(cells,"triangle",v1=str(a),v2=str(b),v3=str(c))
    ET.SubElement(ET.SubElement(model,"build"),"item",objectid="1")
    with ZipFile(path,"w",ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        archive.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model"/></Relationships>')
        archive.writestr("3D/3dmodel.model",ET.tostring(model,encoding="utf-8",xml_declaration=True))


def layout_summary(frame):
    line = frame.width-2*frame.section
    inner = frame.section-2*frame.wall
    inertia = (frame.section**4-inner**4)/12.
    median = frame.section-frame.wall
    flat_panel = inner/(3 if frame.ribbed else 1)
    # Polar torsion approximation of a thin closed square tube.
    torsion = frame.wall*median**3
    # Simply supported single tube under static robot self-weight only.
    load = .9735*9.80665
    estimates = [{"hypothetical_e_mpa":e, "deflection_mm":load*line**3/(48*e*inertia)}
                 for e in (500,1000,2000)]
    boxes = bounds(frame)
    dimensions = [round(max(high[i] for _,high in boxes) - min(low[i] for low,_ in boxes), 3)
                  for i in range(3)]
    return {"status":WARNING, "architecture":architecture_screen(frame),
            "dimensions_mm":dimensions,
            "section_i_mm4":inertia,"thin_shell_j_mm4":torsion,
            "assumed_flat_panel_mm":flat_panel,"panel_slenderness":flat_panel/frame.wall,
            "locking_hole_wall_mm":max(frame.wall,7.) if frame.ribbed else frame.wall,
            "static_force_n":load,
            "ideal_solid_span_mm":line,"ideal_beam_sensitivity":estimates,
            "beam_fem":beam_screen(line,inertia,load),
            "mount_adapter":"geometry and inverted rating unverified"}


def diagram(frame, path):
    def rect(x,y,w,h,fill):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#374758"/>'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="520" viewBox="0 0 980 520">',
           '<rect width="980" height="520" fill="#f0f3f8"/>',
           f'<text x="26" y="34" font-size="18" font-family="sans-serif">{WARNING}</text>']
    portal = frame.architecture == "Portale"
    depth = frame.section if portal else frame.depth
    boxes = bounds(frame)
    span = [max(high[i] for _,high in boxes) - min(low[i] for low,_ in boxes) for i in range(3)]
    svg += [rect(28,68+(frame.depth-depth)/4,frame.width/2,depth/2,"#cad6e5"),
            rect(28+(frame.width-500)/4,68+(frame.depth-500)/4,250,250,"#d6b395"),
            rect(530,70,frame.width/2,frame.section/2,"#8398b2"),
            rect(530,70+frame.section/2,frame.section/2,(frame.height+frame.board_thickness)/2,"#8398b2"),
            rect(530+(frame.width-frame.section)/2,70+frame.section/2,frame.section/2,(frame.height+frame.board_thickness)/2,"#8398b2"),
            f'<text x="28" y="468" font-family="sans-serif">Pianta profili · {frame.architecture} · {frame.width:g} × {depth:g} mm</text>',
            f'<text x="530" y="468" font-family="sans-serif">Prospetto · H {frame.height:g} mm sopra il piano di gioco</text>',
            f'<text x="530" y="496" font-family="sans-serif">Involucro L × P × H · {span[0]:g} × {span[1]:g} × {span[2]:g} mm</text>',
            '</svg>']
    path.write_text("".join(svg),encoding="utf-8")


def exploded_diagram(frame, path):
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="720" viewBox="0 0 960 720">',
                '<rect width="960" height="720" fill="#edf1f5"/>',
                f'<text x="20" y="30" font-size="17" font-family="sans-serif">{WARNING}</text>']

    def project(p):
        a,b,c = p
        return (480+.61*(a-b),610+.23*(a+b-500)-.74*c)

    paths = []
    for run in runs(frame):
        points=[]
        for center,length in modules(frame,run):
            half=[0,0,0]
            half[run.axis]=length*.43
            shift=[(v-250)*.08 for v in center[:2]]+[center[2]*.04]
            a=tuple(v-h+d for v,h,d in zip(center,half,shift))
            b=tuple(v+h+d for v,h,d in zip(center,half,shift))
            points.append((*project(a),*project(b)))
        color = "#477294" if run.axis == 2 else "#6885a4"
        paths.extend((a,b,c,d,color,21) for a,b,c,d in points)
    if frame.architecture == "Reticolare":
        for brace in brace_layout(frame):
            for i in range(brace.count):
                a,b = project(brace.station(i))
                c,d = project(brace.station(i+1))
                paths.append((a,b,c,d,"#794c89",7))
    markers = [project((x,y,z+37)) for x,y,z in nodes(frame)]
    projected = [(a,b) for a,b,_,_,_,_ in paths] + [(c,d) for _,_,c,d,_,_ in paths] + markers
    xs, ys = zip(*projected)
    # Reserve room for strokes, node markers, the warning and the legend.
    scale = min(880./(max(xs)-min(xs)+24.), 610./(max(ys)-min(ys)+24.))
    cx, cy = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
    elements.append(f'<g transform="translate(480 355) scale({scale:.6f}) translate({-cx:.4f} {-cy:.4f})">')
    for a,b,c,d,color,width in paths:
        elements.append(f'<line x1="{a:.1f}" y1="{b:.1f}" x2="{c:.1f}" y2="{d:.1f}" stroke="{color}" stroke-width="{width}"/>')
    for a,b in markers:
        elements.append(f'<rect x="{a-10:.1f}" y="{b-10:.1f}" width="20" height="20" fill="#cc914c"/>')
    elements.append('</g>')
    legend = "Moduli in blu · Nodi in ocra"
    if frame.architecture == "Reticolare":
        legend += " · Controventi in viola"
    elements.append(f'<text x="20" y="691" font-family="sans-serif">{legend} · Fissaggi nella distinta</text></svg>')
    path.write_text("".join(elements),encoding="utf-8")


def assembly_interference(stages):
    """Intersezioni di volume positivo, escludendo raccordi di faccia."""
    check = []
    bboxes = [(part,part.BoundingBox()) for part in stages]
    for i,(first,a) in enumerate(bboxes):
        for j,(second,b) in enumerate(bboxes[:i]):
            if any(min(getattr(a,k+"max"),getattr(b,k+"max")) -
                   max(getattr(a,k+"min"),getattr(b,k+"min")) <= 1e-4 for k in ("x","y","z")):
                continue
            common = first.intersect(second)
            volume = sum(s.Volume() for s in common.Solids())
            if volume > .01:
                check.append({"components":[j,i], "mm3":round(volume,3)})
    return check


def tipping_screen(frame, stages):
    """Rigid-body moment balance on a flat floor, with no sliding or anchorage."""
    density = MATERIAL_DENSITY[frame.material] / 1000000
    weights = [(part.Volume() * density, part.Center().toTuple()) for part in stages]
    weights.append((.9735, (250. + frame.offset_x, 250. + frame.offset_y, frame.height)))
    mass = sum(value for value,_ in weights)
    gravity_xy = [sum(value * point[i] for value,point in weights) / mass for i in range(2)]
    feet = foot_centers(frame)
    foot_half_side = frame.section / 2 + 4
    height = frame.height + frame.board_thickness + 5
    limits = []
    for i, axis in enumerate(("x", "y")):
        low = min(point[i] for point in feet) - foot_half_side
        high = max(point[i] for point in feet) + foot_half_side
        limits.append({"axis": axis, "support_edges_mm": [low, high],
                       "hypothetical_edge_liftoff_n": [round(mass * 9.80665 * m / height, 3)
                                                       for m in (gravity_xy[i] - low, high - gravity_xy[i])]})
    return {"assembled_model_mass_with_centered_arm_kg": round(mass, 3),
            "gravity_projection_mm": [round(value, 3) for value in gravity_xy],
            "horizontal_load_lever_mm": height, "axes": limits,
            "scope": "Ideal rigid support, CAD bodies and nominal arm, no sliding, dynamics or safety rating"}


def plate_bound(rows,frame):
    # Rectangular shelf packing, one orientation per component, with a 4 mm gap.
    counts={}
    for name,nominal in PRINTERS.items():
        p = frame.printer_settings if name==frame.printer else nominal
        boxes=sorted([(row["x_mm"]+4,row["y_mm"]+4) for row in rows
                      if row["printer_geometric"]==name and not row["sample"]
                      for _ in range(row["quantity"])],key=lambda pair:-pair[1])
        x_capacity,y_capacity=(n-2*p.margin for n in p.volume[:2])
        plates=[]
        for x,y in boxes:
            if x>x_capacity or y>y_capacity:
                x,y=y,x
            if x>x_capacity or y>y_capacity:
                continue
            for shelves in plates:
                shelf=next((i for i,(height,used) in enumerate(shelves) if y<=height and used+x<=x_capacity),None)
                if shelf is not None:
                    height,used=shelves[shelf]
                    shelves[shelf]=(height,used+x)
                    break
                if sum(height for height,_ in shelves)+y<=y_capacity:
                    shelves.append((y,x))
                    break
            else:
                plates.append([(y,x)])
        if plates:
            counts[name]=len(plates)
    return counts


def part_print_guidance(frame, component, sample, printer, rotation):
    accessory = sample or component in (
        "guida_cavo","centratore","riferimento_calibrazione","vassoio_5_posizioni")
    material = "PETG" if accessory else frame.material
    if printer is None:
        compatibility = "nessuna macchina assegnata"
    elif not printer.materials:
        compatibility = "materiali della macchina da verificare"
    elif material in printer.materials:
        compatibility = "presente nei materiali dichiarati"
    else:
        compatibility = "assente dai materiali dichiarati"
    return {
        "plate_rotation_deg":rotation,
        "material_candidate":f"{material} per prove",
        "material_status":compatibility,
        "mass_reference_material":frame.material,
        "orientation":"Base del modello esportato sul piatto XY",
        "nozzle_mm":printer.nozzle if printer else "",
    }


def slicer_guidance(frame, rows):
    printers = {**PRINTERS,frame.printer:frame.printer_settings}
    return {
        "warning":WARNING,
        "review":["nozzle","enclosure","effective build volume","filament datasheet","layer orientation"],
        "printer":asdict(frame.printer_settings),"candidate_material":frame.material,
        "coupon_layer_mm":.2,"coupon_walls":4,"coupon_infill_percent":25,
        "selected_printer":frame.printer,
        "printers":{
            name:{
                **asdict(printer),
                "settings_source":"configuration" if name==frame.printer else "nominal scenario",
                "assigned_parts":[
                    {"component":row["component"],"quantity":row["quantity"],
                     "rotation_about_z_deg":row["plate_rotation_deg"],"sample":row["sample"]}
                    for row in rows if row["printer_geometric"]==name
                ],
            }
            for name,printer in printers.items()
        },
    }


def export_project(frame, folder: Path, formats=("stl","step","3mf")):
    from .overhead import printed_profile, tray_plate_centers, tray_support_conflicts

    cq = cad_backend()
    folder = Path(folder)
    output = ("cad/source","cad/stl","cad/step","cad/3mf","assembly","drawings","slicer_profiles",
              "structural_analysis","test_samples","reports","bill_of_materials")
    for relative in output:
        (folder/relative).mkdir(parents=True,exist_ok=True)
    stands = tray_stand_parts(cq,frame)
    parts = frame_parts(cq,frame)+accessory_parts(cq,frame)+[part for part,_ in stands]
    profile = printed_profile(frame)
    printers = {**PRINTERS,frame.printer:frame.printer_settings}
    rows, stages = [], []
    trays = [part.shape.translate(center).val() for part,centers in stands for center in centers]
    for part in parts:
        shape = orient(part.shape,part.flat_axis)
        if part.name == "vassoio_5_posizioni":
            aligned = orient(shape, 1)
            trays.extend(aligned.translate(center).val() for center,_ in tray_plate_centers(profile))
        volumes = shape.solids().vals()
        if len(volumes)!=1 or not all(body.isValid() for body in volumes):
            raise ValueError(f"Solido CAD non valido: {part.name}.")
        bb = shape.val().BoundingBox()
        shape = shape.translate((0,0,-bb.zmin))
        sizes = (bb.xlen, bb.ylen, bb.zlen)
        nominal_fit = [name for name,printer in PRINTERS.items() if printer.fits_flat(sizes)]
        rotations = {name:printer.flat_rotation(sizes) for name,printer in printers.items()}
        suitable = [name for name,rotation in rotations.items() if rotation is not None]
        small = part.sample or part.name in ("guida_cavo","centratore","riferimento_calibrazione")
        if part.name.startswith("traversa_laterale") and "Creality K2" in suitable:
            printer = "Creality K2"
        elif small or part.name == "vassoio_5_posizioni":
            printer = suitable[-1] if suitable else ""
        else:
            printer = frame.printer if frame.printer in suitable else (
                "Creality K2" if "Creality K2" in suitable else (suitable[0] if suitable else ""))
        volume = shape.val().Volume()
        grams = volume*MATERIAL_DENSITY[frame.material]/1000.
        points, faces = mesh(shape)
        name = f"SPERIMENTALE_{part.name}"
        if "stl" in formats:
            stl_path = folder/("test_samples" if part.sample else "cad/stl")/(name+".stl")
            cq.exporters.export(shape,str(stl_path),tolerance=.08,angularTolerance=.12)
        if "step" in formats:
            cq.exporters.export(shape,str(folder/"cad/step"/(name+".step")))
        if "3mf" in formats:
            write_3mf(folder/"cad/3mf"/(name+".3mf"),name,points,faces)
        stages.extend(placed_solids(part))
        rows.append({"component":part.name,"quantity":part.quantity,
                     "x_mm":round(sizes[0],2),"y_mm":round(sizes[1],2),"z_mm":round(sizes[2],2),
                     "mass_each_g":round(grams,2),"quantity_grams":round(grams*part.quantity,2),
                     "printer_geometric":printer,"fit_nominal":nominal_fit,
                     **part_print_guidance(frame,part.name,part.sample,printers.get(printer),rotations.get(printer)),
                     "layer_coupon_mm":.2 if part.sample else "",
                     "walls_coupon":4 if part.sample else "",
                     "infill_coupon_percent":25 if part.sample else "",
                     "supports":"da verificare nello slicer",
                     "joint_fit_mm_side":frame.fit,
                     "sample":part.sample,"triangles":len(faces),
                     "estimated_hours":round((volume/8/3600*1.2+.15)*part.quantity,2)})
    conflicts = assembly_interference(stages)
    tray_conflicts = assembly_interference([*stages,*trays]) if frame.tray_z > 0 else []
    assembly = cq.Compound.makeCompound(stages)
    if "step" in formats:
        cq.exporters.export(assembly,str(folder/"assembly"/"SPERIMENTALE_telaio_virtuale.step"))
        cq.exporters.export(cq.Compound.makeCompound(trays),
                            str(folder/"assembly"/"SPERIMENTALE_vassoi_posizionati.step"))
    diagram(frame,folder/"drawings"/"schema_quotato.svg")
    exploded_diagram(frame,folder/"assembly"/"vista_esplosa.svg")
    summary = layout_summary(frame)
    totals = sum(row["quantity_grams"] for row in rows if not row["sample"])
    hours = sum(row["estimated_hours"] for row in rows if not row["sample"])
    boundary = assembly.BoundingBox()
    summary.update({"assembly_bbox_mm":[round(boundary.xlen,3),round(boundary.ylen,3),round(boundary.zlen,3)],
                    "plates_shelf_scenario":plate_bound(rows,frame),
                    "solid_interference_mm3":conflicts,
                    "tray_frame_envelope_conflicts":tray_support_conflicts(profile),
                    "raised_tray_assembly_interference_mm3":tray_conflicts,
                    "tipping_screen":tipping_screen(frame, stages),
                    "parts":sum(row["quantity"] for row in rows if not row["sample"]),
                    "samples":sum(row["quantity"] for row in rows if row["sample"]),
                    "grams_parts":round(totals,1),"hours_at_8_mm3_s_scenario":round(hours,1),
                    "material_eur_at_25_per_kg_scenario":round(1.12*totals/1000*25,2),
                    "energy_kwh_at_140_w_scenario":round(hours*.14,2),
                    "unassigned_sizes":[row["component"] for row in rows if not row["printer_geometric"]]})
    for file, data in (("cad/source/parameters.json",asdict(frame)),("reports/production.json",summary),
                       ("bill_of_materials/parts.json",rows),("structural_analysis/beam_screen.json",layout_summary(frame))):
        (folder/file).write_text(json.dumps(data,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    (folder/"slicer_profiles"/"geometric_only.json").write_text(
        json.dumps(slicer_guidance(frame,rows),ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    cols=[col for col in rows[0] if col!="fit_nominal"]
    with (folder/"bill_of_materials"/"parts.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        csv_writer = csv.DictWriter(stream,fieldnames=cols,extrasaction="ignore")
        csv_writer.writeheader()
        csv_writer.writerows(rows)
    return summary
