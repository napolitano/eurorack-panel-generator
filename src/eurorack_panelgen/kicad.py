from __future__ import annotations
from decimal import Decimal
from pathlib import Path
import json, math, uuid
from . import __version__
from .model import Panel, dec, label_position
from .fonts import font_spec
from .negative import output_background_geometry, simple_polygons

NS = uuid.UUID("e4b25d75-e386-4ab8-9a82-76365c2ebc54")

def uid(name: str) -> str:
    return str(uuid.uuid5(NS, name))

def fmt(v) -> str:
    d = dec(v).quantize(Decimal("0.0001"))
    s = format(d, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s

def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')

def stroke(width) -> str:
    return f'(stroke\n\t\t\t(width {fmt(width)})\n\t\t\t(type solid)\n\t\t)'

def gr_circle(name, cx, cy, diameter, layer="Edge.Cuts", width="0.0500", fill=None):
    r = dec(diameter)/2
    f = f'\t(gr_circle\n\t\t(center {fmt(cx)} {fmt(cy)})\n\t\t(end {fmt(dec(cx)+r)} {fmt(cy)})\n\t\t{stroke(width)}\n\t\t(layer "{layer}")'
    if fill:
        f += f'\n\t\t(fill {fill})'
    f += f'\n\t\t(uuid "{uid(name)}")\n\t)'
    return f

def gr_rect(name, x1,y1,x2,y2,layer,width="0.0500",fill=None):
    f = f'\t(gr_rect\n\t\t(start {fmt(x1)} {fmt(y1)})\n\t\t(end {fmt(x2)} {fmt(y2)})\n\t\t{stroke(width)}\n\t\t(layer "{layer}")'
    if fill:
        f += f'\n\t\t(fill {fill})'
    f += f'\n\t\t(uuid "{uid(name)}")\n\t)'
    return f


def gr_poly(name, points, layer):
    pts = " ".join(f"(xy {fmt(x)} {fmt(y)})" for x, y in points)
    return (
        "\t(gr_poly\n"
        f"\t\t(pts {pts})\n"
        "\t\t(stroke\n"
        "\t\t\t(width 0)\n"
        "\t\t\t(type solid)\n"
        "\t\t)\n"
        "\t\t(fill solid)\n"
        f"\t\t(layer \"{layer}\")\n"
        f"\t\t(uuid \"{uid(name)}\")\n"
        "\t)"
    )

def gr_line(name,x1,y1,x2,y2,layer,width):
    return f'''\t(gr_line
\t\t(start {fmt(x1)} {fmt(y1)})
\t\t(end {fmt(x2)} {fmt(y2)})
\t\t{stroke(width)}
\t\t(layer "{layer}")
\t\t(uuid "{uid(name)}")
\t)'''

def gr_text(name,text,x,y,size,thickness,layer,face="KiCad Font"):
    return f'''\t(gr_text "{esc(text)}"
\t\t(at {fmt(x)} {fmt(y)})
\t\t(layer "{layer}")
\t\t(uuid "{uid(name)}")
\t\t(effects
\t\t\t(font
\t\t\t\t(face "{esc(face)}")
\t\t\t\t(size {fmt(size)} {fmt(size)})
\t\t\t\t(thickness {fmt(thickness)})
\t\t\t)
\t\t)
\t)'''

def bezier_point(points, t: float):
    p = [(float(dec(x)), float(dec(y))) for x,y in points]
    a=(1-t)**3; b=3*(1-t)**2*t; c=3*(1-t)*t*t; d=t**3
    return (a*p[0][0]+b*p[1][0]+c*p[2][0]+d*p[3][0], a*p[0][1]+b*p[1][1]+c*p[2][1]+d*p[3][1])

def _subtract_interval(intervals, cut):
    lo, hi = cut
    result = []
    for a, b in intervals:
        if hi <= a or lo >= b:
            result.append((a, b))
            continue
        if lo > a:
            result.append((a, min(lo, b)))
        if hi < b:
            result.append((max(hi, a), b))
    return [(a, b) for a, b in result if b - a > 1e-9]


def _clip_segment_outside_circles(p0, p1, circles):
    """Return parametric intervals of p0->p1 lying outside every circle."""
    x0, y0 = p0; x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    a = dx * dx + dy * dy
    if a <= 1e-18:
        return []
    intervals = [(0.0, 1.0)]
    for cx, cy, radius in circles:
        fx, fy = x0 - cx, y0 - cy
        b = 2.0 * (fx * dx + fy * dy)
        c = fx * fx + fy * fy - radius * radius
        disc = b * b - 4.0 * a * c
        if disc <= 0:
            continue
        root = math.sqrt(disc)
        t1 = (-b - root) / (2.0 * a)
        t2 = (-b + root) / (2.0 * a)
        lo, hi = max(0.0, min(t1, t2)), min(1.0, max(t1, t2))
        if hi > lo:
            intervals = _subtract_interval(intervals, (lo, hi))
            if not intervals:
                break
    return intervals


def sampled_bezier(name, points, layer, width, segments=24, keepout_circles=()):
    out=[]
    prev=bezier_point(points,0)
    for i in range(1,segments+1):
        cur=bezier_point(points,i/segments)
        intervals = _clip_segment_outside_circles(prev, cur, keepout_circles) if keepout_circles else [(0.0, 1.0)]
        for part, (a, b) in enumerate(intervals):
            x1 = prev[0] + (cur[0] - prev[0]) * a
            y1 = prev[1] + (cur[1] - prev[1]) * a
            x2 = prev[0] + (cur[0] - prev[0]) * b
            y2 = prev[1] + (cur[1] - prev[1]) * b
            out.append(gr_line(f"{name}-{i:02d}-{part:02d}-{layer}", x1, y1, x2, y2, layer, width))
        prev=cur
    return out

LAYERS = '''\t(layers
\t\t(0 "F.Cu" signal)
\t\t(31 "B.Cu" signal)
\t\t(32 "B.Adhes" user "B.Adhesive")
\t\t(33 "F.Adhes" user "F.Adhesive")
\t\t(34 "B.Paste" user)
\t\t(35 "F.Paste" user)
\t\t(36 "B.SilkS" user "B.Silkscreen")
\t\t(37 "F.SilkS" user "F.Silkscreen")
\t\t(38 "B.Mask" user)
\t\t(39 "F.Mask" user)
\t\t(40 "Dwgs.User" user "User.Drawings")
\t\t(41 "Cmts.User" user "User.Comments")
\t\t(42 "Eco1.User" user "User.Eco1")
\t\t(43 "Eco2.User" user "User.Eco2")
\t\t(44 "Edge.Cuts" user)
\t\t(45 "Margin" user)
\t\t(46 "B.CrtYd" user "B.Courtyard")
\t\t(47 "F.CrtYd" user "F.Courtyard")
\t\t(48 "B.Fab" user)
\t\t(49 "F.Fab" user)
\t\t(50 "User.1" user)
\t\t(51 "User.2" user)
\t\t(52 "User.3" user)
\t\t(53 "User.4" user)
\t\t(54 "User.5" user)
\t\t(55 "User.6" user)
\t\t(56 "User.7" user)
\t\t(57 "User.8" user)
\t\t(58 "User.9" user)
\t)'''

def render_board(panel: Panel, bank: str, algorithm: str, variant: dict, output: Path):
    style=panel.style
    t=dec(style["silk_thickness_mm"])
    title_size=dec(style["title_size_mm"])
    algo_size=dec(style["algorithm_size_mm"])
    label_size=dec(style["label_size_mm"])
    face=font_spec(panel).kicad_face
    primary=variant["artwork"]["primary"]
    accent=variant["artwork"]["accent"]
    mask_layer=variant["artwork"].get("accent_mask_opening")
    mask_exp=dec(style["enig_mask_expansion_mm"])
    objs=[]
    # Mechanical geometry: exact YAML coordinates.
    objs.append(gr_rect("panel-outline",0,0,panel.width,panel.height,"Edge.Cuts","0.0500"))
    for e in panel.elements:
        objs.append(gr_circle(f"opening-{e.id}",e.x,e.y,e.diameter,"Edge.Cuts","0.0500"))
    # Identity / algorithm typography.
    identity=panel.raw.get("identity", {})
    module_pos=identity.get("module", {})
    algo_pos=identity.get("algorithm", {})
    title_x=dec(module_pos.get("x_mm", panel.width/2)); title_y=dec(module_pos.get("y_mm", "10.0000"))
    algo_x=dec(algo_pos.get("x_mm", panel.width/2)); algo_y=dec(algo_pos.get("y_mm", "121.0000"))
    # KiCad gr_text is centre-anchored. Identity coordinates may use the original
    # SVG baseline convention; convert that baseline to an optical centre.
    if module_pos.get("anchor", "center") == "baseline":
        title_y -= title_size * dec("0.3500")
    objs.append(gr_text("title", panel.name, title_x, title_y, title_size, t, accent, face))
    # Algorithm size is bounded so long names remain inside the 20 mm panel.
    sz=min(algo_size, max(dec("1.6500"), dec("15.5000")/(dec(str(max(1,len(algorithm))))*dec("0.62"))))
    if algo_pos.get("anchor", "center") == "baseline":
        algo_y -= sz * dec("0.3500")
    objs.append(gr_text("algorithm", algorithm, algo_x, algo_y, sz, t, accent, face))
    if mask_layer:
        objs.append(gr_text("title-mask", panel.name, title_x, title_y, title_size, t+mask_exp*2, mask_layer, face))
        objs.append(gr_text("algorithm-mask", algorithm, algo_x, algo_y, sz, t+mask_exp*2, mask_layer, face))
    # Functional labels. Output jacks may use the original Free Modular inverse
    # treatment: a filled backing with both jack opening and label glyphs knocked out.
    for e in panel.elements:
        label=e.raw.get("label")
        if not label or not label.get("text"):
            continue
        is_inverse_output = (
            e.raw.get("direction") == "output"
            and e.raw.get("background", {}).get("enabled")
        )
        if is_inverse_output:
            geometry, _glyphs = output_background_geometry(panel, e)
            for index, poly in enumerate(simple_polygons(geometry)):
                points = list(poly.exterior.coords)[:-1]
                objs.append(gr_poly(f"output-bg-{e.id}-{index:03d}", points, primary))
            continue
        lx, ly = label_position(panel, e)
        objs.append(gr_text(f"label-{e.id}", str(label["text"]), lx, ly, label_size, t, primary, face))
    # Original Drift connection curves, sampled to 24 line segments each (48 lines total).
    for art in panel.artwork:
        if art.get("type") != "bezier": continue
        layer=accent if art.get("semantic")=="accent" else primary
        art_width = dec(art.get("width_mm", "0.6"))
        keepouts = ()
        if layer.endswith(".Cu"):
            edge_clearance = dec(style.get("copper_edge_clearance_mm", "0.5000"))
            keepouts = tuple(
                (float(e.x), float(e.y), float(e.diameter / 2 + edge_clearance + art_width / 2))
                for e in panel.elements
            )
        objs.extend(sampled_bezier(art["id"], art["points"], layer, art_width, 24, keepouts))
        if mask_layer and art.get("semantic")=="accent":
            # The mask follows the already-clipped copper centreline; its extra width exposes the ENIG artwork.
            objs.extend(sampled_bezier(art["id"]+"-mask", art["points"], mask_layer, art_width+mask_exp*2, 24, keepouts))
    setup='''\t(setup
\t\t(pad_to_mask_clearance 0)
\t\t(allow_soldermask_bridges_in_footprints no)
\t\t(pcbplotparams
\t\t\t(layerselection 0x00010fc_ffffffff)
\t\t\t(plot_on_all_layers_selection 0x0000000_00000000)
\t\t\t(disableapertmacros no)
\t\t\t(usegerberextensions no)
\t\t\t(usegerberattributes yes)
\t\t\t(usegerberadvancedattributes yes)
\t\t\t(creategerberjobfile yes)
\t\t\t(svgprecision 6)
\t\t\t(plotframeref no)
\t\t\t(viasonmask no)
\t\t\t(mode 1)
\t\t\t(useauxorigin no)
\t\t\t(plotreference no)
\t\t\t(plotvalue no)
\t\t\t(plotfptext yes)
\t\t\t(plotinvisibletext no)
\t\t\t(subtractmaskfromsilk no)
\t\t\t(mirror no)
\t\t\t(drillshape 2)
\t\t\t(scaleselection 1)
\t\t\t(outputdirectory "")
\t\t)
\t)'''
    content='\n'.join([
        '(kicad_pcb', '\t(version 20240108)', '\t(generator "eurorack-panelgen")', f'\t(generator_version "{__version__}")',
        f'\t(general\n\t\t(thickness {fmt(panel.thickness)})\n\t)', '\t(paper "A4")', LAYERS, setup, '\t(net 0 "")',
        *objs, ')', ''
    ])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


def render_project(output: Path):
    """Write a fresh KiCad project shell with no template/reference input.

    KiCad keeps editor/project settings in JSON .kicad_pro files.  The
    intentionally small structure mirrors KiCad's own blank-project template:
    defaults that KiCad owns stay empty so opening the project can populate
    version-appropriate defaults without importing settings from another board.
    """
    data = {
        "board": {
            "design_settings": {
                "defaults": {},
                "diff_pair_dimensions": [],
                "drc_exclusions": [],
                "rules": {},
                "track_widths": [],
                "via_dimensions": [],
            }
        },
        "boards": [],
        "libraries": {
            "pinned_footprint_libs": [],
            "pinned_symbol_libs": [],
        },
        "meta": {
            "filename": output.name,
            "version": 1,
        },
        "net_settings": {
            "classes": [
                {
                    "clearance": 0.2,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "nets": [],
                    "track_width": 0.25,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                }
            ],
            "meta": {"version": 0},
        },
        "pcbnew": {"page_layout_descr_file": ""},
        "sheets": [],
        "text_variables": {},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
