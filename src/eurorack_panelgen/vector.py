"""Vector renderers for 1:1 SVG/PDF overlays and DXF machining files."""

from __future__ import annotations

from pathlib import Path

import ezdxf
import svgwrite
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .connections import reportlab_dash_pattern, resolve_connections, svg_dash_array
from .fonts import font_spec, reportlab_font
from .model import Panel, label_position, label_text_size, to_decimal
from .negative import simple_polygons
from .primitives import arrow_head, point
from .svg_assets import svg_asset_geometry


def _alternative_font_size(alternative: str, requested_size_mm: float = 3.0) -> float:
    """Reduce long alternative names so they remain inside narrow panels."""

    return min(requested_size_mm, max(1.65, 15.5 / (max(1, len(alternative)) * 0.62)))


def _identity_positions(panel: Panel) -> tuple[float, float, str, float, float, str]:
    """Return module/alternative identity positions and anchor modes."""

    identity = panel.raw.get("identity", {})
    module_position = identity.get("module", {})
    alternative_position = identity.get("alternative", identity.get("algorithm", {}))
    return (
        float(to_decimal(module_position.get("x_mm", panel.width_mm / 2))),
        float(to_decimal(module_position.get("y_mm", "10.0000"))),
        str(module_position.get("anchor", "center")),
        float(to_decimal(alternative_position.get("x_mm", panel.width_mm / 2))),
        float(to_decimal(alternative_position.get("y_mm", "121.0000"))),
        str(alternative_position.get("anchor", "center")),
    )


def _draw_svg_connections(drawing: svgwrite.Drawing, panel: Panel) -> None:
    """Draw semantic jack-to-control connections into SVG artwork."""

    for connection in resolve_connections(panel):
        attributes = {
            "fill": "none",
            "stroke": "black",
            "stroke_width": connection.width_mm,
            "stroke_linecap": "round",
            "stroke_linejoin": "round",
        }
        dash_array = svg_dash_array(connection.line_style, connection.width_mm)
        if dash_array:
            attributes["stroke_dasharray"] = dash_array
        drawing.add(drawing.polyline(connection.points, **attributes))


def _draw_svg_manual_artwork(drawing: svgwrite.Drawing, panel: Panel) -> None:
    """Draw freeform Bézier, circle, and external SVG artwork into an SVG."""

    for artwork in panel.artwork:
        artwork_type = str(artwork.get("type"))
        if artwork_type == "bezier":
            points = [
                (float(to_decimal(x_value)), float(to_decimal(y_value)))
                for x_value, y_value in artwork["points"]
            ]
            start, control_1, control_2, end = points
            path_data = (
                f"M {start[0]},{start[1]} C {control_1[0]},{control_1[1]} "
                f"{control_2[0]},{control_2[1]} {end[0]},{end[1]}"
            )
            width_mm = float(to_decimal(artwork.get("width_mm", "0.6000")))
            line_style = str(artwork.get("style", "solid"))
            attributes = {
                "fill": "none",
                "stroke": "black",
                "stroke_width": width_mm,
                "stroke_linecap": "round",
            }
            dash_array = svg_dash_array(line_style, width_mm)
            if dash_array:
                attributes["stroke_dasharray"] = dash_array
            drawing.add(drawing.path(path_data, **attributes))
            continue

        if artwork_type in {"line", "arrow"}:
            start = point(artwork["start"])
            end = point(artwork["end"])
            width_mm = float(to_decimal(artwork.get("width_mm", "0.4000")))
            attributes = {
                "stroke": "black",
                "stroke_width": width_mm,
                "stroke_linecap": "round",
            }
            dash_array = svg_dash_array(str(artwork.get("style", "solid")), width_mm)
            if dash_array:
                attributes["stroke_dasharray"] = dash_array
            drawing.add(drawing.line(start, end, **attributes))
            if artwork_type == "arrow":
                head_mode = str(artwork.get("head", "end"))
                head_length = float(to_decimal(artwork.get("head_length_mm", "2.0000")))
                head_width = float(to_decimal(artwork.get("head_width_mm", "1.6000")))
                if head_mode in {"end", "both"}:
                    drawing.add(drawing.polygon(arrow_head(end, start, head_length, head_width), fill="black"))
                if head_mode in {"start", "both"}:
                    drawing.add(drawing.polygon(arrow_head(start, end, head_length, head_width), fill="black"))
            continue

        if artwork_type == "rectangle":
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            width = float(to_decimal(artwork["width_mm"]))
            height = float(to_decimal(artwork["height_mm"]))
            x = float(to_decimal(artwork["x_mm"]))
            y = float(to_decimal(artwork["y_mm"]))
            anchor = str(artwork.get("anchor", "center"))
            insert = (x - width / 2, y - height / 2) if anchor == "center" else (x, y)
            drawing.add(drawing.rect(insert, (width, height), fill="black" if fill_enabled else "none", stroke="black" if stroke_enabled else "none", stroke_width=float(to_decimal(artwork.get("stroke_width_mm", "0.3000"))) if stroke_enabled else 0))
            continue

        if artwork_type == "circle":
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            drawing.add(
                drawing.circle(
                    (float(to_decimal(artwork["x_mm"])), float(to_decimal(artwork["y_mm"]))),
                    float(to_decimal(artwork["diameter_mm"])) / 2,
                    fill="black" if fill_enabled else "none",
                    stroke="black" if stroke_enabled else "none",
                    stroke_width=(
                        float(to_decimal(artwork.get("stroke_width_mm", "0.3000")))
                        if stroke_enabled
                        else 0
                    ),
                )
            )
            continue

        if artwork_type == "text":
            font = font_spec(panel)
            attributes = {
                "text_anchor": "middle",
                "font_size": float(to_decimal(artwork["size_mm"])),
                "font_family": font.family,
                "font_weight": font.weight,
            }
            if str(artwork.get("anchor", "baseline-center")) == "center":
                attributes["dominant_baseline"] = "middle"
            drawing.add(
                drawing.text(
                    str(artwork["text"]),
                    insert=(
                        float(to_decimal(artwork["x_mm"])),
                        float(to_decimal(artwork["y_mm"])),
                    ),
                    **attributes,
                )
            )
            continue

        if artwork_type == "svg":
            geometry = svg_asset_geometry(panel, artwork)
            for polygon in simple_polygons(geometry):
                drawing.add(drawing.polygon(list(polygon.exterior.coords)[:-1], fill="black"))


def _draw_pdf_manual_artwork(pdf: canvas.Canvas, panel: Panel) -> None:
    """Draw freeform Bézier, circle, and external SVG artwork into a PDF."""

    for artwork in panel.artwork:
        artwork_type = str(artwork.get("type"))
        if artwork_type == "bezier":
            points = [
                (float(to_decimal(x_value)) * mm, float(to_decimal(y_value)) * mm)
                for x_value, y_value in artwork["points"]
            ]
            line_width_mm = float(to_decimal(artwork.get("width_mm", "0.6000")))
            pdf.setLineWidth(line_width_mm * mm)
            dash_pattern = reportlab_dash_pattern(
                str(artwork.get("style", "solid")), line_width_mm
            )
            pdf.setDash(*([value * mm for value in dash_pattern] if dash_pattern else []))
            path_object = pdf.beginPath()
            path_object.moveTo(*points[0])
            path_object.curveTo(*points[1], *points[2], *points[3])
            pdf.drawPath(path_object, stroke=1, fill=0)
            continue

        if artwork_type in {"line", "arrow"}:
            start = point(artwork["start"])
            end = point(artwork["end"])
            width_mm = float(to_decimal(artwork.get("width_mm", "0.4000")))
            pdf.setLineWidth(width_mm * mm)
            dash_pattern = reportlab_dash_pattern(str(artwork.get("style", "solid")), width_mm)
            pdf.setDash(*([value * mm for value in dash_pattern] if dash_pattern else []))
            pdf.line(start[0] * mm, start[1] * mm, end[0] * mm, end[1] * mm)
            if artwork_type == "arrow":
                head_mode = str(artwork.get("head", "end"))
                head_length = float(to_decimal(artwork.get("head_length_mm", "2.0000")))
                head_width = float(to_decimal(artwork.get("head_width_mm", "1.6000")))
                for tip, tail in ((end, start), (start, end)):
                    enabled = (tip == end and head_mode in {"end", "both"}) or (tip == start and head_mode in {"start", "both"})
                    if enabled:
                        polygon = arrow_head(tip, tail, head_length, head_width)
                        path_object = pdf.beginPath()
                        path_object.moveTo(polygon[0][0] * mm, polygon[0][1] * mm)
                        for px, py in polygon[1:]:
                            path_object.lineTo(px * mm, py * mm)
                        path_object.close()
                        pdf.drawPath(path_object, stroke=0, fill=1)
            continue

        if artwork_type == "rectangle":
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            width = float(to_decimal(artwork["width_mm"]))
            height = float(to_decimal(artwork["height_mm"]))
            x = float(to_decimal(artwork["x_mm"]))
            y = float(to_decimal(artwork["y_mm"]))
            if str(artwork.get("anchor", "center")) == "center":
                x -= width / 2
                y -= height / 2
            pdf.setLineWidth(float(to_decimal(artwork.get("stroke_width_mm", "0.3000"))) * mm)
            pdf.rect(x * mm, y * mm, width * mm, height * mm, stroke=1 if stroke_enabled else 0, fill=1 if fill_enabled else 0)
            continue

        if artwork_type == "circle":
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            pdf.setLineWidth(float(to_decimal(artwork.get("stroke_width_mm", "0.3000"))) * mm)
            pdf.circle(
                float(to_decimal(artwork["x_mm"])) * mm,
                float(to_decimal(artwork["y_mm"])) * mm,
                float(to_decimal(artwork["diameter_mm"])) / 2 * mm,
                stroke=1 if stroke_enabled else 0,
                fill=1 if fill_enabled else 0,
            )
            continue

        if artwork_type == "text":
            font_name = reportlab_font(panel)
            text_size = float(to_decimal(artwork["size_mm"]))
            text_y = float(to_decimal(artwork["y_mm"]))
            if str(artwork.get("anchor", "baseline-center")) == "center":
                text_y += text_size * 0.35
            pdf.setFont(font_name, text_size * mm)
            pdf.drawCentredString(
                float(to_decimal(artwork["x_mm"])) * mm,
                text_y * mm,
                str(artwork["text"]),
            )
            continue

        if artwork_type == "svg":
            geometry = svg_asset_geometry(panel, artwork)
            for polygon in simple_polygons(geometry):
                path_object = pdf.beginPath()
                points = list(polygon.exterior.coords)[:-1]
                if not points:
                    continue
                path_object.moveTo(points[0][0] * mm, points[0][1] * mm)
                for x_value, y_value in points[1:]:
                    path_object.lineTo(x_value * mm, y_value * mm)
                path_object.close()
                pdf.drawPath(path_object, stroke=0, fill=1)
    pdf.setDash()


def draw_svg(
    panel: Panel,
    bank: str,
    algorithm: str,
    path: Path,
    cut_only: bool = False,
    artwork_only: bool = False,
) -> None:
    """Render a dimensionally exact SVG overlay/cut/artwork file."""

    del bank  # Reserved for future bank-aware graphics while keeping a stable renderer signature.
    panel_width = float(panel.width_mm)
    panel_height = float(panel.height_mm)
    drawing = svgwrite.Drawing(
        str(path),
        size=(f"{panel_width}mm", f"{panel_height}mm"),
        viewBox=f"0 0 {panel_width} {panel_height}",
    )
    if cut_only:
        drawing.add(
            drawing.rect(
                (0, 0),
                (panel_width, panel_height),
                fill="none",
                stroke="black",
                stroke_width=0.15,
            )
        )
    elif not artwork_only:
        drawing.add(
            drawing.rect(
                (0, 0),
                (panel_width, panel_height),
                fill="white",
                stroke="black",
                stroke_width=0.15,
            )
        )

    if not cut_only:
        _draw_svg_connections(drawing, panel)
        _draw_svg_manual_artwork(drawing, panel)

        for element in panel.elements:
            label = element.raw.get("label")
            inverse_background = (
                label
                and label.get("text")
                and element.raw.get("direction") == "output"
                and element.raw.get("background", {}).get("enabled")
            )
            if not inverse_background:
                continue
            background = element.raw["background"]
            background_width = float(to_decimal(background["width_mm"]))
            background_height = float(to_decimal(background["height_mm"]))
            corner_radius = float(to_decimal(background["radius_mm"]))
            top_padding = float(to_decimal(background.get("top_padding_mm", "1.5000")))
            hole_clearance = float(to_decimal(background.get("hole_clearance_mm", "0.3500")))
            drawing.add(
                drawing.rect(
                    (
                        float(element.x_mm) - background_width / 2,
                        float(element.y_mm) - float(element.diameter_mm) / 2 - top_padding,
                    ),
                    (background_width, background_height),
                    rx=corner_radius,
                    ry=corner_radius,
                    fill="black",
                )
            )
            drawing.add(
                drawing.circle(
                    (float(element.x_mm), float(element.y_mm)),
                    float(element.diameter_mm) / 2 + hole_clearance,
                    fill="white",
                    stroke="none",
                )
            )

        (
            title_x,
            title_y,
            title_anchor,
            alternative_x,
            alternative_y,
            alternative_anchor,
        ) = _identity_positions(panel)
        font = font_spec(panel)
        title_size = float(to_decimal(panel.style["title_size_mm"]))
        alternative_size = _alternative_font_size(
            algorithm, float(to_decimal(panel.style.get("alternative_size_mm", panel.style.get("algorithm_size_mm", "3.0000"))))
        )
        title_attributes = {
            "text_anchor": "middle",
            "font_size": title_size,
            "font_family": font.family,
            "font_weight": font.weight,
        }
        alternative_attributes = {
            "text_anchor": "middle",
            "font_size": alternative_size,
            "font_family": font.family,
            "font_weight": font.weight,
        }
        if title_anchor == "center":
            title_attributes["dominant_baseline"] = "middle"
        if alternative_anchor == "center":
            alternative_attributes["dominant_baseline"] = "middle"
        drawing.add(drawing.text(panel.name, insert=(title_x, title_y), **title_attributes))
        if algorithm:
            drawing.add(
                drawing.text(
                    algorithm, insert=(alternative_x, alternative_y), **alternative_attributes
                )
            )

        for element in panel.elements:
            label = element.raw.get("label")
            if not label or not label.get("text"):
                continue
            label_x, label_y = label_position(panel, element)
            inverse_output = (
                element.raw.get("direction") == "output"
                and element.raw.get("background", {}).get("enabled")
            )
            drawing.add(
                drawing.text(
                    str(label["text"]),
                    insert=(float(label_x), float(label_y)),
                    text_anchor="middle",
                    font_size=float(label_text_size(panel, element)),
                    fill="white" if inverse_output else "black",
                    font_family=font.family,
                    font_weight=font.weight,
                )
            )

    if not artwork_only:
        for element in panel.elements:
            if element.shape == "circle":
                drawing.add(drawing.circle((float(element.x_mm), float(element.y_mm)), float(element.opening_width_mm / 2), fill="none" if cut_only else "white", stroke="black", stroke_width=0.15))
            else:
                width = float(element.opening_width_mm)
                height = float(element.opening_height_mm)
                drawing.add(drawing.rect((float(element.x_mm) - width / 2, float(element.y_mm) - height / 2), (width, height), rx=(height / 2 if element.shape == "slot" else 0), ry=(height / 2 if element.shape == "slot" else 0), fill="none" if cut_only else "white", stroke="black", stroke_width=0.15))

    path.parent.mkdir(parents=True, exist_ok=True)
    drawing.save()


def _draw_pdf_connections(pdf: canvas.Canvas, panel: Panel) -> None:
    """Draw semantic connections into a ReportLab canvas."""

    for connection in resolve_connections(panel):
        pdf.setLineWidth(connection.width_mm * mm)
        dash_pattern = reportlab_dash_pattern(connection.line_style, connection.width_mm)
        pdf.setDash(*([value * mm for value in dash_pattern] if dash_pattern else []))
        pdf_path = pdf.beginPath()
        first_point = connection.points[0]
        pdf_path.moveTo(first_point[0] * mm, first_point[1] * mm)
        for point_x, point_y in connection.points[1:]:
            pdf_path.lineTo(point_x * mm, point_y * mm)
        pdf.drawPath(pdf_path, stroke=1, fill=0)
    pdf.setDash()


def draw_pdf(panel: Panel, bank: str, algorithm: str, path: Path) -> None:
    """Render a print-ready, 1:1 PDF overlay using the configured physical font."""

    del bank
    width_points = float(panel.width_mm) * mm
    height_points = float(panel.height_mm) * mm
    pdf = canvas.Canvas(str(path), pagesize=(width_points, height_points), bottomup=0)
    pdf.setLineWidth(0.15 * mm)
    pdf.rect(0, 0, width_points, height_points, stroke=1, fill=0)
    pdf.setFillColorRGB(0, 0, 0)
    _draw_pdf_connections(pdf, panel)

    _draw_pdf_manual_artwork(pdf, panel)

    for element in panel.elements:
        label = element.raw.get("label")
        inverse_background = (
            label
            and label.get("text")
            and element.raw.get("direction") == "output"
            and element.raw.get("background", {}).get("enabled")
        )
        if not inverse_background:
            continue
        background = element.raw["background"]
        background_width = float(to_decimal(background["width_mm"])) * mm
        background_height = float(to_decimal(background["height_mm"])) * mm
        corner_radius = float(to_decimal(background["radius_mm"])) * mm
        top_padding = float(to_decimal(background.get("top_padding_mm", "1.5000")))
        hole_clearance = float(to_decimal(background.get("hole_clearance_mm", "0.3500")))
        pdf.setFillColorRGB(0, 0, 0)
        pdf.roundRect(
            float(element.x_mm) * mm - background_width / 2,
            (float(element.y_mm) - float(element.diameter_mm) / 2 - top_padding) * mm,
            background_width,
            background_height,
            corner_radius,
            stroke=0,
            fill=1,
        )
        pdf.setFillColorRGB(1, 1, 1)
        pdf.circle(
            float(element.x_mm) * mm,
            float(element.y_mm) * mm,
            (float(element.diameter_mm) / 2 + hole_clearance) * mm,
            stroke=0,
            fill=1,
        )

    (
        title_x,
        title_y,
        title_anchor,
        alternative_x,
        alternative_y,
        alternative_anchor,
    ) = _identity_positions(panel)
    pdf_font = reportlab_font(panel)
    title_size_mm = float(to_decimal(panel.style["title_size_mm"]))
    alternative_size_mm = _alternative_font_size(
        algorithm, float(to_decimal(panel.style.get("alternative_size_mm", panel.style.get("algorithm_size_mm", "3.0000"))))
    )
    if title_anchor == "center":
        title_y += title_size_mm * 0.35
    if alternative_anchor == "center":
        alternative_y += alternative_size_mm * 0.35
    pdf.setFillColorRGB(0, 0, 0)
    pdf.setFont(pdf_font, title_size_mm * mm)
    pdf.drawCentredString(title_x * mm, title_y * mm, panel.name)
    if algorithm:
        pdf.setFont(pdf_font, alternative_size_mm * mm)
        pdf.drawCentredString(alternative_x * mm, alternative_y * mm, algorithm)

    for element in panel.elements:
        label = element.raw.get("label")
        if not label or not label.get("text"):
            continue
        label_x, label_y = label_position(panel, element)
        inverse_output = (
            element.raw.get("direction") == "output"
            and element.raw.get("background", {}).get("enabled")
        )
        pdf.setFillColorRGB(1, 1, 1) if inverse_output else pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont(pdf_font, float(label_text_size(panel, element)) * mm)
        pdf.drawCentredString(float(label_x) * mm, float(label_y) * mm, str(label["text"]))

    pdf.setFillColorRGB(1, 1, 1)
    pdf.setStrokeColorRGB(0, 0, 0)
    pdf.setLineWidth(0.15 * mm)
    for element in panel.elements:
        if element.shape == "circle":
            pdf.circle(float(element.x_mm) * mm, float(element.y_mm) * mm, float(element.opening_width_mm / 2) * mm, stroke=1, fill=1)
        else:
            width = float(element.opening_width_mm)
            height = float(element.opening_height_mm)
            radius = height / 2 if element.shape == "slot" else 0
            pdf.roundRect((float(element.x_mm) - width / 2) * mm, (float(element.y_mm) - height / 2) * mm, width * mm, height * mm, radius * mm, stroke=1, fill=1)
    pdf.showPage()
    pdf.save()


def draw_dxf(panel: Panel, path: Path) -> None:
    """Render panel outline and openings as millimeter DXF machining geometry."""

    document = ezdxf.new("R2018")
    document.units = 4  # DXF enum for millimeters.
    modelspace = document.modelspace()
    document.layers.add("CUT")
    modelspace.add_lwpolyline(
        [
            (0, 0),
            (float(panel.width_mm), 0),
            (float(panel.width_mm), float(panel.height_mm)),
            (0, float(panel.height_mm)),
        ],
        close=True,
        dxfattribs={"layer": "CUT"},
    )
    for element in panel.elements:
        center = (float(element.x_mm), float(panel.height_mm - element.y_mm))
        if element.shape == "circle":
            modelspace.add_circle(center, float(element.opening_width_mm / 2), dxfattribs={"layer": "CUT"})
        else:
            width = float(element.opening_width_mm)
            height = float(element.opening_height_mm)
            left = center[0] - width / 2
            bottom = center[1] - height / 2
            if element.shape == "rectangle":
                modelspace.add_lwpolyline([(left,bottom),(left+width,bottom),(left+width,bottom+height),(left,bottom+height)], close=True, dxfattribs={"layer":"CUT"})
            else:
                # Slotted openings are represented as two semicircular ends joined by tangent lines.
                radius = min(width, height) / 2
                if width >= height:
                    x1, x2 = center[0] - width/2 + radius, center[0] + width/2 - radius
                    modelspace.add_arc((x1,center[1]), radius, 90, 270, dxfattribs={"layer":"CUT"})
                    modelspace.add_arc((x2,center[1]), radius, -90, 90, dxfattribs={"layer":"CUT"})
                    modelspace.add_line((x1,center[1]+radius),(x2,center[1]+radius), dxfattribs={"layer":"CUT"})
                    modelspace.add_line((x1,center[1]-radius),(x2,center[1]-radius), dxfattribs={"layer":"CUT"})
                else:
                    y1, y2 = center[1] - height/2 + radius, center[1] + height/2 - radius
                    modelspace.add_arc((center[0],y1), radius, 180, 360, dxfattribs={"layer":"CUT"})
                    modelspace.add_arc((center[0],y2), radius, 0, 180, dxfattribs={"layer":"CUT"})
                    modelspace.add_line((center[0]-radius,y1),(center[0]-radius,y2), dxfattribs={"layer":"CUT"})
                    modelspace.add_line((center[0]+radius,y1),(center[0]+radius,y2), dxfattribs={"layer":"CUT"})
    path.parent.mkdir(parents=True, exist_ok=True)
    document.saveas(path)
