"""Export the dimensioned nominal layout as a vector top view."""
from pathlib import Path

from robochess.articulated import BASE_HIGH, BASE_LOW
from robochess.reachability import bench_dimensions
from robochess.robotics.lateral import lateral_profile

OUTPUT = Path("hardware/desktop/lateral_500/PIANTA_QUOTATA.svg")


def main():
    p = lateral_profile()
    board, pitch, tray = p.board_mm, p.square_mm, p.tray_pitch_mm
    left, floor = 105., 685.
    right, top = left+board, floor-board
    pad = (board-8*pitch)/2
    arm_x, arm_y, _ = p.arm_origin
    axis_x, axis_y = left+arm_x, floor-arm_y
    base_x0, base_x1 = axis_x-BASE_HIGH[0], axis_x-BASE_LOW[0]
    base_y0, base_y1 = axis_y+BASE_LOW[1], axis_y+BASE_HIGH[1]
    width, length = bench_dimensions(p)
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="805" viewBox="0 0 1000 805"
 role="img" aria-labelledby="tit desc">
<title id="tit">Desktop Laterale 50 cm · pianta quotata</title>
<desc id="desc">Scacchiera a sinistra, RoArm al centro del bordo destro e due depositi sullo stesso lato.</desc>
<defs>
  <marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto-start-reverse">
    <path d="M0 0L7 3.5L0 7Z" fill="#275b91"/>
  </marker>
</defs>
<style>
text{font-family:Segoe UI,Arial,sans-serif;fill:#192b40}
.title{font-size:29px;font-weight:700}.subtitle{font-size:16px;fill:#435b73}
.dim{font-size:14px;fill:#275b91;font-weight:650}.note{font-size:14px;fill:#435b73}
.strong{font-size:17px;font-weight:700}.slot{font-size:9px;fill:#1e3549;text-anchor:middle}
.extension{stroke:#90a2b3;stroke-width:1}.dimension{stroke:#275b91;stroke-width:1.25}
</style>
<rect width="100%" height="100%" fill="#f7fafc"/>
<text x="54" y="52" class="title">Desktop Laterale 50 cm</text>
<text x="54" y="80" class="subtitle">Pianta nominale del banco virtuale · quote in millimetri</text>''']

    def line(x1, y1, x2, y2, style="extension", arrows=""):
        parts.append(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" class="{style}" {arrows}/>')

    def horizontal(x1, x2, y, start, label):
        for x in (x1, x2):
            line(x, start, x, y)
        line(x1, y, x2, y, "dimension", 'marker-start="url(#arrow)" marker-end="url(#arrow)"')
        parts.append(f'<text x="{(x1+x2)/2:g}" y="{y-6:g}" class="dim" text-anchor="middle">{label}</text>')

    def vertical(y1, y2, x, start, label):
        for y in (y1, y2):
            line(start, y, x, y)
        line(x, y1, x, y2, "dimension", 'marker-start="url(#arrow)" marker-end="url(#arrow)"')
        y = (y1+y2)/2
        parts.append(f'<text x="{x-6:g}" y="{y:g}" class="dim" text-anchor="middle" '
                     f'transform="rotate(-90 {x-6:g} {y:g})">{label}</text>')

    parts.append(f'<rect x="{left:g}" y="{top:g}" width="{board:g}" height="{board:g}" rx="2" '
                 'fill="#9a6d4d" stroke="#694630" stroke-width="2"/>')
    for rank in range(8):
        for file in range(8):
            x, y = left+pad+file*pitch, floor-pad-(rank+1)*pitch
            fill = "#e7c89e" if (file+rank)%2 else "#b28662"
            parts.append(f'<rect x="{x:g}" y="{y:g}" width="{pitch:g}" height="{pitch:g}" fill="{fill}"/>')
        parts.append(f'<text x="{left+15:g}" y="{floor-pad-(rank+.5)*pitch+5:g}" text-anchor="middle" '
                     f'font-size="13">{rank+1}</text>')
        parts.append(f'<text x="{left+pad+(rank+.5)*pitch:g}" y="{floor-11:g}" text-anchor="middle" '
                     f'font-size="13">{chr(97+rank)}</text>')
    horizontal(left, right, 132, top, f"{board:g}")
    horizontal(left+pad, right-pad, 169, top+pad, f"{8*pitch:g}")
    vertical(top, floor, 52, left, f"{board:g}")
    vertical(top+pad, floor-pad, 84, left+pad, f"{8*pitch:g}")
    horizontal(left, left+pad, 710, floor, f"{pad:g}")
    horizontal(left+pad, left+pad+pitch, 710, floor, f"{pitch:g}")
    horizontal(left, left+width, 754, floor+32, f"{width:g} · ingombro complessivo")

    for origin, start, count, cols, sign in p.trays:
        rows = (count+cols-1)//cols
        x0 = left+origin[0]-tray/2
        y0 = floor-(origin[1]+(rows-.5 if sign == 1 else .5)*tray)
        shade = "#dbeef2" if sign == 1 else "#9cb9ce"
        parts.append(f'<rect x="{x0:g}" y="{y0:g}" width="{cols*tray:g}" height="{rows*tray:g}" rx="3" '
                     f'fill="{shade}" stroke="#476882" stroke-width="2"/>')
        for site in p.deposit_sites[start:start+count]:
            x, y, _ = p.site_xyz(site)
            sx, sy = left+x, floor-y
            parts.append(f'<circle cx="{sx:g}" cy="{sy:g}" r="14" fill="#f0f7fa" stroke="#68879e"/>'
                         f'<text x="{sx:g}" y="{sy+3:g}" class="slot">{site}</text>')
        side = "bianchi" if sign == 1 else "neri"
        callout_y = y0+rows*tray/2
        line(x0+cols*tray, callout_y, 773, callout_y)
        parts.append(f'<text x="782" y="{callout_y-18:g}" class="strong">Deposito {side}</text>'
                     f'<text x="782" y="{callout_y+7:g}" class="note">{cols*tray:g} × {rows*tray:g} · {cols} × {rows} sedi</text>'
                     f'<text x="782" y="{callout_y+30:g}" class="note">Passo centri {tray:g} mm</text>')

    parts.append(f'<rect x="{base_x0:g}" y="{base_y0:g}" width="{base_x1-base_x0:g}" height="{base_y1-base_y0:g}" '
                 'rx="7" fill="#bdcbd8" stroke="#415c72" stroke-width="2"/>')
    line(axis_x, axis_y, right-12, axis_y, "dimension", 'marker-end="url(#arrow)"')
    parts.append(f'<circle cx="{axis_x:g}" cy="{axis_y:g}" r="5" fill="#275b91"/>')
    horizontal(right, axis_x, 413, axis_y, f"{arm_x-board:g}")
    line(base_x1, axis_y, 773, axis_y)
    parts.append(f'<text x="782" y="{axis_y-20:g}" class="strong">RoArm-M3-S</text>'
                 '<text x="782" y="440" class="note">Base 98,52 × 81,60 mm</text>'
                 '<text x="782" y="462" class="note">Asse a metà lato, orientato a 180°</text>'
                 f'<text x="54" y="788" class="note">Ingombro statico {width:g} × {length:g} mm. '
                 'Piano di appoggio comune, senza rialzo nel candidato selezionato.</text></svg>')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(parts)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
