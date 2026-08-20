from __future__ import annotations
from decimal import Decimal
from pathlib import Path
import math
import svgwrite
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
import ezdxf
from .model import Panel, dec, label_position
from .fonts import font_spec, reportlab_font


def bezier(points, t):
    p=[(float(dec(x)),float(dec(y))) for x,y in points]
    a=(1-t)**3;b=3*(1-t)**2*t;c=3*(1-t)*t*t;d=t**3
    return (a*p[0][0]+b*p[1][0]+c*p[2][0]+d*p[3][0], a*p[0][1]+b*p[1][1]+c*p[2][1]+d*p[3][1])

def _font_size(algorithm, wanted=3.0):
    return min(wanted, max(1.65, 15.5/(max(1,len(algorithm))*0.62)))

def _identity(panel: Panel):
    ident=panel.raw.get("identity", {})
    mp=ident.get("module", {}); ap=ident.get("algorithm", {})
    return (
        float(dec(mp.get("x_mm", panel.width/2))), float(dec(mp.get("y_mm", "10.0"))), str(mp.get("anchor", "center")),
        float(dec(ap.get("x_mm", panel.width/2))), float(dec(ap.get("y_mm", "121.0"))), str(ap.get("anchor", "center")),
    )

def draw_svg(panel: Panel, bank: str, algorithm: str, path: Path, cut_only=False, artwork_only=False):
    w,h=float(panel.width),float(panel.height)
    dwg=svgwrite.Drawing(str(path), size=(f"{w}mm",f"{h}mm"), viewBox=f"0 0 {w} {h}")
    if cut_only:
        dwg.add(dwg.rect((0,0),(w,h),fill="none",stroke="black",stroke_width=.15))
    elif not artwork_only:
        dwg.add(dwg.rect((0,0),(w,h),fill="white",stroke="black",stroke_width=.15))
    if not cut_only:
        # Artwork first; physical cut-outs are drawn last so the preview mirrors the manufactured result.
        for art in panel.artwork:
            if art.get("type")=="bezier":
                pts=[bezier(art["points"],i/48) for i in range(49)]
                dwg.add(dwg.polyline(pts,fill="none",stroke="black",stroke_width=float(dec(art.get("width_mm","0.6")))))
        for e in panel.elements:
            lab=e.raw.get("label")
            if lab and lab.get("text") and e.raw.get("direction")=="output" and e.raw.get("background",{}).get("enabled"):
                bg=e.raw["background"]; bw=float(dec(bg["width_mm"])); bh=float(dec(bg["height_mm"])); rr=float(dec(bg["radius_mm"]))
                top_padding=float(dec(bg.get("top_padding_mm", "1.5000")))
                hole_clearance=float(dec(bg.get("hole_clearance_mm", "0.3500")))
                dwg.add(dwg.rect((float(e.x)-bw/2,float(e.y)-float(e.diameter)/2-top_padding),(bw,bh),rx=rr,ry=rr,fill="black"))
                dwg.add(dwg.circle((float(e.x),float(e.y)),float(e.diameter)/2+hole_clearance,fill="white",stroke="none"))
        tx,ty,tanchor,ax,ay,aanchor=_identity(panel)
        fs=font_spec(panel)
        title_size=float(dec(panel.style["title_size_mm"]))
        algorithm_size=_font_size(algorithm, float(dec(panel.style["algorithm_size_mm"])))
        title_kwargs={"text_anchor":"middle", "font_size":title_size, "font_family":fs.family, "font_weight":fs.weight}
        algo_kwargs={"text_anchor":"middle", "font_size":algorithm_size, "font_family":fs.family, "font_weight":fs.weight}
        if tanchor == "center": title_kwargs["dominant_baseline"]="middle"
        if aanchor == "center": algo_kwargs["dominant_baseline"]="middle"
        dwg.add(dwg.text(panel.name,insert=(tx,ty),**title_kwargs))
        dwg.add(dwg.text(algorithm,insert=(ax,ay),**algo_kwargs))
        for e in panel.elements:
            lab=e.raw.get("label")
            if lab and lab.get("text"):
                lx, ly = label_position(panel, e)
                y=float(ly)
                fill="white" if e.raw.get("direction")=="output" and e.raw.get("background",{}).get("enabled") else "black"
                dwg.add(dwg.text(str(lab["text"]),insert=(float(lx),y),text_anchor="middle",font_size=float(dec(panel.style["label_size_mm"])),fill=fill,font_family=fs.family,font_weight=fs.weight))
    # Mechanical contours are included for print previews/cut files, but never as printable ink in artwork-only exports.
    if not artwork_only:
        for e in panel.elements:
            fill = "none" if cut_only else "white"
            dwg.add(dwg.circle((float(e.x),float(e.y)),float(e.diameter/2),fill=fill,stroke="black",stroke_width=.15))
    path.parent.mkdir(parents=True,exist_ok=True); dwg.save()

def draw_pdf(panel: Panel, bank: str, algorithm: str, path: Path):
    wpt=float(panel.width)*mm; hpt=float(panel.height)*mm
    c=canvas.Canvas(str(path),pagesize=(wpt,hpt),bottomup=0)
    c.setLineWidth(.15*mm); c.rect(0,0,wpt,hpt,stroke=1,fill=0)
    # Artwork and output background.
    c.setFillColorRGB(0,0,0); c.setLineWidth(float(dec(panel.style["link_width_mm"]))*mm)
    for art in panel.artwork:
        if art.get("type")!="bezier":continue
        p=[(float(dec(x))*mm,float(dec(y))*mm) for x,y in art["points"]]
        po=c.beginPath(); po.moveTo(*p[0]); po.curveTo(*p[1],*p[2],*p[3]); c.drawPath(po,stroke=1,fill=0)
    for e in panel.elements:
        lab=e.raw.get("label")
        if lab and lab.get("text") and e.raw.get("direction")=="output" and e.raw.get("background",{}).get("enabled"):
            bg=e.raw["background"]; bw=float(dec(bg["width_mm"]))*mm; bh=float(dec(bg["height_mm"]))*mm; rr=float(dec(bg["radius_mm"]))*mm
            top_padding=float(dec(bg.get("top_padding_mm", "1.5000")))
            hole_clearance=float(dec(bg.get("hole_clearance_mm", "0.3500")))
            c.setFillColorRGB(0,0,0); c.roundRect(float(e.x)*mm-bw/2,(float(e.y)-float(e.diameter)/2-top_padding)*mm,bw,bh,rr,stroke=0,fill=1)
            c.setFillColorRGB(1,1,1); c.circle(float(e.x)*mm,float(e.y)*mm,(float(e.diameter)/2+hole_clearance)*mm,stroke=0,fill=1)
    tx,ty,tanchor,ax,ay,aanchor=_identity(panel)
    pdf_font=reportlab_font(panel)
    title_size=float(dec(panel.style["title_size_mm"])) * mm
    algorithm_size=_font_size(algorithm, float(dec(panel.style["algorithm_size_mm"]))) * mm
    # ReportLab drawCentredString uses a baseline, matching baseline-anchored identity entries.
    if tanchor == "center": ty += float(dec(panel.style["title_size_mm"])) * 0.35
    if aanchor == "center": ay += _font_size(algorithm, float(dec(panel.style["algorithm_size_mm"]))) * 0.35
    c.setFillColorRGB(0,0,0); c.setFont(pdf_font,title_size); c.drawCentredString(tx*mm,ty*mm,panel.name)
    c.setFont(pdf_font,algorithm_size); c.drawCentredString(ax*mm,ay*mm,algorithm)
    for e in panel.elements:
        lab=e.raw.get("label")
        if not lab or not lab.get("text"): continue
        lx, ly = label_position(panel, e)
        y=float(ly)*mm
        if e.raw.get("direction")=="output" and e.raw.get("background",{}).get("enabled"): c.setFillColorRGB(1,1,1)
        else: c.setFillColorRGB(0,0,0)
        c.setFont(pdf_font,float(dec(panel.style["label_size_mm"]))*mm); c.drawCentredString(float(lx)*mm,y,str(lab["text"]))
    # Physical openings last, with white interior.
    c.setFillColorRGB(1,1,1); c.setStrokeColorRGB(0,0,0); c.setLineWidth(.15*mm)
    for e in panel.elements:
        c.circle(float(e.x)*mm,float(e.y)*mm,float(e.diameter/2)*mm,stroke=1,fill=1)
    c.showPage(); c.save()

def draw_dxf(panel: Panel, path: Path):
    doc=ezdxf.new("R2018"); doc.units=4
    msp=doc.modelspace(); doc.layers.add("CUT")
    msp.add_lwpolyline([(0,0),(float(panel.width),0),(float(panel.width),float(panel.height)),(0,float(panel.height))],close=True,dxfattribs={"layer":"CUT"})
    for e in panel.elements:
        # DXF is Cartesian (origin lower-left, +Y up). This transform preserves the physical top-left YAML geometry.
        msp.add_circle((float(e.x),float(panel.height - e.y)),float(e.diameter/2),dxfattribs={"layer":"CUT"})
    path.parent.mkdir(parents=True,exist_ok=True); doc.saveas(path)
