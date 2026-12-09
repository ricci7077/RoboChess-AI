"""Draw preliminary SVG sheets from the same datums as the STEP model."""

from html import escape
from itertools import product


INK = "#172a3a"
GRAY = "#516572"
BLUE = "#145978"


def label(x, y, value, size=16, fill=INK, anchor="start", weight="normal"):
    return (f'<text x="{x:g}" y="{y:g}" fill="{fill}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def line(a, b, color=INK, extra=""):
    return f'<path d="M {a[0]:.2f} {a[1]:.2f} L {b[0]:.2f} {b[1]:.2f}" fill="none" stroke="{color}" {extra}/>'


def rect(x, y, width, height, fill, extra=""):
    return (f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" '
            f'fill="{fill}" stroke="{INK}" {extra}/>')


def circle(x, y, radius, fill="none", extra=""):
    return f'<circle cx="{x:g}" cy="{y:g}" r="{radius:g}" fill="{fill}" stroke="{INK}" {extra}/>'


def horizontal(x0, x1, y, name):
    arrows = 'marker-start="url(#arrow)" marker-end="url(#arrow)"'
    return ([line((x, y-8), (x, y+5), BLUE) for x in (x0, x1)]
            + [line((x0, y), (x1, y), BLUE, arrows), label((x0+x1)/2, y-7, name, 13, BLUE, "middle")])


def vertical(x, y0, y1, name):
    arrows = 'marker-start="url(#arrow)" marker-end="url(#arrow)"'
    return ([line((x-5, y), (x+5, y), BLUE) for y in (y0, y1)]
            + [line((x, y0), (x, y1), BLUE, arrows), label(x+8, (y0+y1)/2+4, name, 13, BLUE)])


def sheet(path, title, caption, body, width=1280, height=920):
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
                f"<title>{escape(title)}</title>",
                '<defs><marker id="arrow" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="7" '
                'markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8" fill="none" stroke="#145978"/></marker></defs>',
                f'<rect width="{width}" height="{height}" fill="#fff"/>',
                '<g font-family="Arial">', label(40, 35, "ROBOCHESS AI  /  OVERHEAD HYBRID  /  P01", 13, BLUE, weight="bold"),
                label(40, 75, title, 30, weight="bold"), label(41, 101, caption, 15, GRAY),
                line((40, 120), (width-40, 120), "#b0c1cc"), *body,
                line((40, height-47), (width-40, height-47), "#b0c1cc"),
                label(40, height-25, "PRELIMINARE   •   QUOTE IN mm   •   ELABORATO PER REVISIONE", 13, BLUE, weight="bold"),
                "</g></svg>"]
    path.write_text("\n".join(elements) + "\n", encoding="utf-8")


def bounds(part):
    box = part.solid.BoundingBox()
    return tuple((getattr(box, f"{axis}min"), getattr(box, f"{axis}max")) for axis in "xyz")


def project(plan, part, axes, flip=False):
    if part.drawing:
        order = (0, 1, 3, 2)
        pts = [plan(part.drawing[i][axes[0]], part.drawing[i][axes[1]]) for i in order]
        if abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) < 0.1:
            return ""
        return f'<polygon points="{" ".join(f"{a:.2f},{b:.2f}" for a, b in pts)}" fill="#ad7c60" opacity=".55"/>'
    box = bounds(part)
    a = plan(box[axes[0]][0], box[axes[1]][int(flip)])
    b = plan(box[axes[0]][1], box[axes[1]][int(not flip)])
    fill = "#8ab5a8" if part.group == "depositi" else "#bccdd7"
    fills = {"piastra": "#d39b46", "spessori": "#e4ad55", "riferimenti": "#e7ebea", "webcam": "#a597be",
             "squadre": "#718896", "ancoraggi": "#9ba871"}
    return rect(a[0], a[1], b[0]-a[0], b[1]-a[1], fills.get(part.group, fill), 'opacity=".8"')


def write_frame(path, parts, g, p, motion):
    front = lambda x, z: (125 + (x+130)*.57, 580 - (z-g["bench_z"])*.57)
    plan = lambda x, y: (730 + (x+130)*.51, 208 + (y+300)*.51)
    side = lambda y, z: (68 + (y+300)*.29, 841 - (z-g["bench_z"])*.29)
    body = [label(53, 148, "01  Prospetto anteriore", 19, weight="bold"),
            label(673, 148, "02  Pianta", 19, weight="bold"),
            label(53, 621, "03  Prospetto laterale", 19, weight="bold")]
    order = sorted(parts, key=lambda a: a.group in {"depositi", "piastra", "spessori", "diagonali"})
    for part in order:
        body.extend([project(front, part, (0, 2), True), project(plan, part, (0, 1)), project(side, part, (1, 2), True)])
    x0, x1 = g["x_centers"]
    y0, y1 = g["y_centers"]
    half = g["section"]/2
    body += horizontal(front(x0-half, 0)[0], front(x1+half, 0)[0], 600, f'{g["width"]:g} perimetro dei profilati')
    body += vertical(78, front(x0, g["top_z"])[1], front(x0, g["bench_z"])[1], f'{g["post_length"]:g}')
    body += vertical(576, front(x1, g["plate_z"])[1], front(x1, 0)[1], f'{g["plate_z"]:g}')
    body += horizontal(plan(x0, 0)[0], plan(x1, 0)[0], 705, f'{x1-x0:g} interasse X')
    body += vertical(1143, plan(0, y0-half)[1], plan(0, y1+half)[1], f'{g["depth"]:g}')
    body += vertical(709, plan(0, -300)[1], plan(0, y0-half)[1], f'{g["camera_length"]:g}')
    anchors = [bounds(item)[0] for item in parts if item.group == "ancoraggi"]
    left = min(a[0] for a in anchors)
    right = max(a[1] for a in anchors)
    body += horizontal(plan(left, 0)[0], plan(right, 0)[0], 185, f'{right-left:g} ingombro con squadre al banco')
    x, y = g["center"]
    body += [rect(*plan(30, 30), 440*.51, 440*.51, "none", 'stroke-dasharray="5 4"'),
             line(plan(x-39, y), plan(x+39, y), BLUE, 'stroke-dasharray="5 3"'),
             line(plan(x, y-39), plan(x, y+39), BLUE, 'stroke-dasharray="5 3"'),
             label(694, 741, "Sistema di riferimento", 17, weight="bold"),
             label(694, 765, f'Z = 0 piano di gioco  ·  banco Z = {g["bench_z"]:g}  ·  origine al bordo della tavola', 15),
             label(694, 788, f'Piano di montaggio Z = {g["plate_z"]:g}  ·  origine cinematica Z = {motion["arm_origin"][2]:g}', 15),
             label(694, 811, 'Tavola 500 × 500  ·  gioco 440 × 440  ·  caselle 55 × 55', 15),
             label(694, 834, 'Squadre al banco, diagonali e webcam sporgono dal telaio.', 15)]
    sheet(path, "Struttura a quattro montanti", "Viste ortogonali schematiche · fondo di banco e quote nominali del candidato", body)


def write_plate(path, g, p):
    cx, cy, s = 336, 351, 2
    transform = lambda x, y: (cx + x*s, cy - y*s)
    dx, dy = p["plate_xy"]
    x0, y0 = transform(-dx/2, dy/2)
    body = [label(65, 155, "01  Vista dal basso · origine C", 19, weight="bold"), rect(x0, y0, dx*s, dy*s, "#e1e9ed")]
    body.extend(line(transform(*a), transform(*b), BLUE, 'stroke-dasharray="6 3"')
                for a, b in [((-100, 0), (115, 0)), ((0, -109), (0, 109))])
    for x, y in g["plate_holes"]:
        body.append(circle(*transform(x, y), p["plate_frame_hole_diameter"]*s/2, "white"))
    base_x, base_y = p["robot_base_xy"]
    body.append(rect(*transform(-base_x/2, base_y/2), base_x*s, base_y*s, "none", 'stroke-dasharray="5 4"'))
    ref = p["robot_reference_offset_xy"]
    for x, y in product((-ref, ref), repeat=2):
        px, py = transform(x, y)
        body.append(circle(px, py, p["robot_reference_diameter"]*s/2, "none", 'stroke-dasharray="2 1"'))
        body.append(line((px-8, py), (px+8, py), "#844e35"))
    body += horizontal(x0, x0+dx*s, 580, f'{dx:g}')
    body += vertical(95, y0, y0+dy*s, f'{dy:g}')
    x_pitch = max(p["plate_bolt_offsets_x"]) - min(p["plate_bolt_offsets_x"])
    y_pitch = max(p["beam_offsets_y"]) - min(p["beam_offsets_y"])
    body += [label(352, 338, "C", 15, BLUE, weight="bold"), label(690, 157, "02  Quote dal centro C", 19, weight="bold"),
             label(690, 198, f'Taglio proposto · 4 × Ø{p["plate_frame_hole_diameter"]:g}', 17),
             label(690, 231, f'Interassi della foratura centrata {x_pitch:g} × {y_pitch:g}', 17),
             label(690, 264, f'Riferimento STEP da banco · 4 × Ø{p["robot_reference_diameter"]:g} a X,Y ±{ref:g}', 17, "#844e35"),
             label(690, 297, f'Involucro della base sul riferimento STEP {base_x:g} × {base_y:g}', 16),
             label(690, 338, 'Acciaio S235JR candidato · sbavare tutti i bordi', 16),
             label(690, 372, 'Il DXF contiene contorno e soli quattro fori telaio.', 16),
             label(690, 405, 'La foratura del robot resta subordinata a misura e verifica.', 16),
             rect(690, 479, 335, 16, "#bccdd7"), *vertical(1053, 479, 495, f'{p["plate_thickness"]:g}')]
    sheet(path, "Piastra metallica M01", "Studio della lamiera grezza · fissaggio del robot rappresentato come riferimento geometrico", body, height=670)


def explode(path, parts, colors):
    offsets = {"montanti": (0, 0, 0), "cornice": (0, 0, 25), "longheroni": (0, 0, 150),
               "traverse": (0, 0, 235), "sedi": (0, 0, 78), "diagonali": (35, 44, 13),
               "piastra": (0, 0, -75), "spessori": (0, 0, 85), "webcam": (0, -85, 100),
               "depositi": (0, 0, 135), "riferimenti": (0, 0, 0), "squadre": (0, 0, 90),
               "ancoraggi": (0, 0, -22)}
    def iso(point):
        x, y, z = point
        return 473 + .48*(x-y), 620 + .16*(x+y) - .48*z
    def shape(points, fill):
        return (f'<polygon points="{" ".join(f"{a:.1f},{b:.1f}" for a,b in map(iso, points))}" '
                f'fill="{fill}" stroke="{INK}" stroke-width=".65" fill-opacity=".87"/>')
    body = []
    groups = {part.group for part in parts}
    for body_part in sorted(parts, key=lambda a: (a.group == "diagonali", sum(b[1] for b in bounds(a)))):
        if body_part.code == "REF_base_RoArm":
            continue
        delta = offsets[body_part.group]
        if body_part.drawing:
            points = [tuple(a+b for a,b in zip(pt, delta)) for pt in body_part.drawing]
            body.append(shape([points[i] for i in (0, 1, 3, 2)], colors[body_part.group]))
        else:
            b = [tuple(v + d for v in dim) for dim, d in zip(bounds(body_part), delta)]
            v = list(product(*b))
            for facet in ((0, 1, 5, 4), (4, 5, 7, 6), (1, 3, 7, 5)):
                body.append(shape([v[i] for i in facet], colors[body_part.group]))
    rows = [("traverse", "P03–P04  Profilati portanti 4080"), ("montanti", "P01  Quattro montanti 4040"),
            ("cornice", "P02  Quattro traverse terminali"), ("diagonali", "D01–D02  Tre controventi a X"),
            ("sedi", "S01  Quattro sedi metalliche"), ("spessori", "M02  Quattro pacchi spessore"),
            ("piastra", "M01  Piastra metallica grezza"), ("depositi", "V  Vassoi e piedistalli riutilizzati"),
            ("webcam", "P05  Braccio webcam opzionale"), ("squadre", "S02–S03  Squadre di giunzione"),
            ("ancoraggi", "A01  Otto squadre al banco")]
    for i, (group, description) in enumerate((row for row in rows if row[0] in groups)):
        y = 199 + 32*i
        body.extend([rect(945, y-13, 16, 16, colors[group]), label(974, y, description, 15)])
    body += [label(945, 583, "Ritegno su punto esterno", 17, weight="bold"),
             label(945, 607, "Attacco e percorso da definire a banco.", 14),
             label(945, 649, "Schema per gruppi di montaggio", 15, weight="bold"),
             label(945, 673, "Distanziali e giunzioni semplificati.", 14)]
    sheet(path, "Vista esplosa", "Assonometria schematica · spostamenti convenzionali, non in scala di montaggio", body)


def write_views(folder, parts, geometry, params, motion, colors):
    write_frame(folder / "PRELIMINARE_struttura_quotata.svg", parts, geometry, params, motion)
    write_plate(folder / "PRELIMINARE_piastra_quotata.svg", geometry, params)
    explode(folder / "PRELIMINARE_vista_esplosa.svg", parts, colors)
