"""KiCad PCB/project rendering for validated Eurorack panel models."""

from __future__ import annotations

import json
import math
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from . import __version__
from .connections import iter_segments, resolve_connections
from .fonts import font_spec
from .generation import GenerationMetadata, kicad_comment_lines, make_generation_metadata
from .model import Panel, label_position, label_text_size, to_decimal
from .primitives import arrow_head, point
from .negative import output_background_geometry, simple_polygons
from .svg_assets import svg_asset_geometry

UUID_NAMESPACE = uuid.UUID("e4b25d75-e386-4ab8-9a82-76365c2ebc54")
KICAD_BOARD_FORMAT_VERSION = "20240108"
USER_COMMENT_LAYER = "Cmts.User"
COMMENT_OFFSET_X_MM = Decimal("5.0000")
COMMENT_START_Y_MM = Decimal("0.0000")
COMMENT_LINE_SPACING_MM = Decimal("1.8000")
COMMENT_FONT_SIZE_MM = Decimal("1.2700")
COMMENT_FONT_THICKNESS_MM = Decimal("0.1500")
DEFAULT_PANEL_ORIGIN_X_MM = Decimal("20.0000")
DEFAULT_PANEL_ORIGIN_Y_MM = Decimal("20.0000")
DRAWING_SHEET_MARGIN_MM = Decimal("10.0000")
KICAD_PAPER_SIZES_MM = {
    "A4": (Decimal("297.0000"), Decimal("210.0000")),
    "A3": (Decimal("420.0000"), Decimal("297.0000")),
    "A2": (Decimal("594.0000"), Decimal("420.0000")),
    "A1": (Decimal("841.0000"), Decimal("594.0000")),
    "A0": (Decimal("1189.0000"), Decimal("841.0000")),
}


@dataclass(frozen=True)
class KiCadLayout:
    """Placement of the logical panel coordinate system on a KiCad drawing sheet."""

    paper: str
    panel_origin_x_mm: Decimal
    panel_origin_y_mm: Decimal
    grid_origin_mode: str

    def point(self, x_mm: object, y_mm: object) -> tuple[Decimal, Decimal]:
        """Translate one panel-local point into KiCad page coordinates."""

        return (
            self.panel_origin_x_mm + to_decimal(x_mm),
            self.panel_origin_y_mm + to_decimal(y_mm),
        )

KICAD_LAYER_TABLE = '''\t(layers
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

KICAD_SETUP_TEMPLATE = '''\t(setup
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


def _estimated_comment_width_mm(lines: Iterable[str]) -> Decimal:
    """Estimate the provenance block width for drawing-sheet selection."""

    longest_line = max((len(line) for line in lines), default=0)
    return COMMENT_FONT_SIZE_MM * Decimal("0.6200") * longest_line


def _resolve_paper(
    requested_paper: str,
    required_width_mm: Decimal,
    required_height_mm: Decimal,
) -> str:
    """Resolve an explicit or automatic ISO drawing-sheet size."""

    if requested_paper != "auto":
        if requested_paper not in KICAD_PAPER_SIZES_MM:
            raise ValueError(f"unsupported KiCad paper size {requested_paper!r}")
        width_mm, height_mm = KICAD_PAPER_SIZES_MM[requested_paper]
        if required_width_mm > width_mm or required_height_mm > height_mm:
            raise ValueError(
                f"generated panel does not fit on requested KiCad {requested_paper} sheet; "
                "use kicad.paper: auto or select a larger ISO sheet"
            )
        return requested_paper

    for paper, (width_mm, height_mm) in KICAD_PAPER_SIZES_MM.items():
        if required_width_mm <= width_mm and required_height_mm <= height_mm:
            return paper
    raise ValueError("generated panel/provenance does not fit on supported KiCad A0-A4 sheets")


def resolve_kicad_layout(panel: Panel, metadata: GenerationMetadata) -> KiCadLayout:
    """Resolve sheet placement so generated boards open inside the KiCad drawing sheet."""

    settings = panel.raw.get("kicad", {})
    origin = settings.get("panel_origin", {})
    origin_x_mm = to_decimal(origin.get("x_mm", DEFAULT_PANEL_ORIGIN_X_MM))
    origin_y_mm = to_decimal(origin.get("y_mm", DEFAULT_PANEL_ORIGIN_Y_MM))
    grid_origin_mode = str(settings.get("grid_origin", "panel"))
    requested_paper = str(settings.get("paper", "auto"))

    comment_lines = kicad_comment_lines(panel.raw, metadata)
    comment_left_mm = origin_x_mm + panel.width_mm + COMMENT_OFFSET_X_MM
    comment_right_mm = comment_left_mm + _estimated_comment_width_mm(comment_lines)
    panel_right_mm = origin_x_mm + panel.width_mm
    panel_bottom_mm = origin_y_mm + panel.height_mm
    comment_bottom_mm = (
        origin_y_mm
        + COMMENT_START_Y_MM
        + COMMENT_LINE_SPACING_MM * max(0, len(comment_lines) - 1)
        + COMMENT_FONT_SIZE_MM
    )
    required_width_mm = max(panel_right_mm, comment_right_mm) + DRAWING_SHEET_MARGIN_MM
    required_height_mm = max(panel_bottom_mm, comment_bottom_mm) + DRAWING_SHEET_MARGIN_MM
    paper = _resolve_paper(requested_paper, required_width_mm, required_height_mm)
    return KiCadLayout(paper, origin_x_mm, origin_y_mm, grid_origin_mode)


def _render_kicad_setup(layout: KiCadLayout) -> str:
    """Render board setup with the grid aligned to the panel-local coordinate origin."""

    if layout.grid_origin_mode == "panel":
        grid_line = (
            f"\t\t(grid_origin {format_mm(layout.panel_origin_x_mm)} "
            f"{format_mm(layout.panel_origin_y_mm)})\n"
        )
    elif layout.grid_origin_mode == "page":
        grid_line = ""
    else:
        raise ValueError("kicad.grid_origin must be 'panel' or 'page'")
    return KICAD_SETUP_TEMPLATE.replace(
        "\t\t(pad_to_mask_clearance 0)\n",
        "\t\t(pad_to_mask_clearance 0)\n" + grid_line,
        1,
    )


def deterministic_uuid(name: str) -> str:
    """Return a stable UUID derived from a semantic object name."""

    return str(uuid.uuid5(UUID_NAMESPACE, name))


def format_mm(value: object) -> str:
    """Format millimeter values with deterministic 0.0001 mm precision."""

    quantized = to_decimal(value).quantize(Decimal("0.0001"))
    text = format(quantized, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def escape_kicad_text(text: str) -> str:
    """Escape text for a KiCad quoted string."""

    return text.replace("\\", "\\\\").replace('"', '\\"')


def _stroke(width_mm: object, line_style: str = "solid") -> str:
    """Render a KiCad stroke block."""

    style_token = {"solid": "solid", "dashed": "dash", "dotted": "dot"}[line_style]
    return (
        "(stroke\n"
        f"\t\t\t(width {format_mm(width_mm)})\n"
        f"\t\t\t(type {style_token})\n"
        "\t\t)"
    )


def _npth_opening(name: str, element: Element, layout: KiCadLayout) -> str:
    """Render a circular or slotted non-plated mechanical opening as a board-only footprint."""

    x_mm, y_mm = layout.point(element.x_mm, element.y_mm)
    width_mm = element.opening_width_mm
    height_mm = element.opening_height_mm
    pad_shape = "circle" if element.shape == "circle" else "oval"
    drill = format_mm(width_mm) if pad_shape == "circle" else f"oval {format_mm(width_mm)} {format_mm(height_mm)}"
    return (
        f'\t(footprint "PanelGen:{escape_kicad_text(name)}"\n'
        f'\t\t(layer "F.Cu")\n'
        f'\t\t(uuid "{deterministic_uuid(name)}")\n'
        f'\t\t(at {format_mm(x_mm)} {format_mm(y_mm)})\n'
        '\t\t(attr board_only exclude_from_pos_files exclude_from_bom)\n'
        f'\t\t(pad "" np_thru_hole {pad_shape}\n'
        '\t\t\t(at 0 0)\n'
        f'\t\t\t(size {format_mm(width_mm)} {format_mm(height_mm)})\n'
        f'\t\t\t(drill {drill})\n'
        '\t\t\t(layers "*.Cu" "*.Mask")\n'
        '\t\t)\n'
        '\t)'
    )


def _rectangular_cutout(name: str, element: Element, layout: KiCadLayout) -> str:
    """Render a rectangular panel cutout on Edge.Cuts from its center and dimensions."""

    half_width = element.opening_width_mm / 2
    half_height = element.opening_height_mm / 2
    return _graphic_rectangle(
        name,
        element.x_mm - half_width,
        element.y_mm - half_height,
        element.x_mm + half_width,
        element.y_mm + half_height,
        "Edge.Cuts",
        "0.0500",
        layout=layout,
    )


def _graphic_circle(
    name: str,
    center_x: object,
    center_y: object,
    diameter_mm: object,
    layer: str = "Edge.Cuts",
    width_mm: object = "0.0500",
    fill: str | None = None,
    layout: KiCadLayout | None = None,
) -> str:
    """Render one KiCad graphic circle."""

    radius = to_decimal(diameter_mm) / 2
    layout = layout or KiCadLayout("A4", Decimal("0"), Decimal("0"), "page")
    translated_x, translated_y = layout.point(center_x, center_y)
    result = (
        "\t(gr_circle\n"
        f"\t\t(center {format_mm(translated_x)} {format_mm(translated_y)})\n"
        f"\t\t(end {format_mm(translated_x + radius)} {format_mm(translated_y)})\n"
        f"\t\t{_stroke(width_mm)}\n"
        f"\t\t(layer \"{layer}\")"
    )
    if fill:
        result += f"\n\t\t(fill {fill})"
    return result + f'\n\t\t(uuid "{deterministic_uuid(name)}")\n\t)'


def _graphic_rectangle(
    name: str,
    x1: object,
    y1: object,
    x2: object,
    y2: object,
    layer: str,
    width_mm: object = "0.0500",
    fill: str | None = None,
    layout: KiCadLayout | None = None,
) -> str:
    """Render one KiCad graphic rectangle."""

    layout = layout or KiCadLayout("A4", Decimal("0"), Decimal("0"), "page")
    start_x, start_y = layout.point(x1, y1)
    end_x, end_y = layout.point(x2, y2)
    result = (
        "\t(gr_rect\n"
        f"\t\t(start {format_mm(start_x)} {format_mm(start_y)})\n"
        f"\t\t(end {format_mm(end_x)} {format_mm(end_y)})\n"
        f"\t\t{_stroke(width_mm)}\n"
        f"\t\t(layer \"{layer}\")"
    )
    if fill:
        result += f"\n\t\t(fill {fill})"
    return result + f'\n\t\t(uuid "{deterministic_uuid(name)}")\n\t)'


def _graphic_polygon(
    name: str,
    points: Iterable[tuple[object, object]],
    layer: str,
    layout: KiCadLayout | None = None,
) -> str:
    """Render a filled KiCad polygon from a simple exterior ring."""

    layout = layout or KiCadLayout("A4", Decimal("0"), Decimal("0"), "page")
    translated_points = [layout.point(x, y) for x, y in points]
    point_text = " ".join(
        f"(xy {format_mm(x)} {format_mm(y)})" for x, y in translated_points
    )
    return (
        "\t(gr_poly\n"
        f"\t\t(pts {point_text})\n"
        "\t\t(stroke\n"
        "\t\t\t(width 0)\n"
        "\t\t\t(type solid)\n"
        "\t\t)\n"
        "\t\t(fill solid)\n"
        f"\t\t(layer \"{layer}\")\n"
        f"\t\t(uuid \"{deterministic_uuid(name)}\")\n"
        "\t)"
    )


def _graphic_line(
    name: str,
    start_x: object,
    start_y: object,
    end_x: object,
    end_y: object,
    layer: str,
    width_mm: object,
    line_style: str = "solid",
    layout: KiCadLayout | None = None,
) -> str:
    """Render one KiCad graphic line segment."""

    layout = layout or KiCadLayout("A4", Decimal("0"), Decimal("0"), "page")
    translated_start_x, translated_start_y = layout.point(start_x, start_y)
    translated_end_x, translated_end_y = layout.point(end_x, end_y)
    return f'''\t(gr_line
\t\t(start {format_mm(translated_start_x)} {format_mm(translated_start_y)})
\t\t(end {format_mm(translated_end_x)} {format_mm(translated_end_y)})
\t\t{_stroke(width_mm, line_style)}
\t\t(layer "{layer}")
\t\t(uuid "{deterministic_uuid(name)}")
\t)'''


def _graphic_text(
    name: str,
    text: str,
    x_mm: object,
    y_mm: object,
    size_mm: object,
    thickness_mm: object,
    layer: str,
    face: str = "KiCad Font",
    justify: str | None = None,
    layout: KiCadLayout | None = None,
) -> str:
    """Render one KiCad graphic text object."""

    layout = layout or KiCadLayout("A4", Decimal("0"), Decimal("0"), "page")
    translated_x, translated_y = layout.point(x_mm, y_mm)
    justification = f"\n\t\t\t(justify {justify})" if justify else ""
    return f'''\t(gr_text "{escape_kicad_text(text)}"
\t\t(at {format_mm(translated_x)} {format_mm(translated_y)})
\t\t(layer "{layer}")
\t\t(uuid "{deterministic_uuid(name)}")
\t\t(effects
\t\t\t(font
\t\t\t\t(face "{escape_kicad_text(face)}")
\t\t\t\t(size {format_mm(size_mm)} {format_mm(size_mm)})
\t\t\t\t(thickness {format_mm(thickness_mm)})
\t\t\t){justification}
\t\t)
\t)'''


def _subtract_interval(
    intervals: list[tuple[float, float]], cut: tuple[float, float]
) -> list[tuple[float, float]]:
    """Subtract one parametric interval from a list of visible intervals."""

    cut_start, cut_end = cut
    remaining: list[tuple[float, float]] = []
    for interval_start, interval_end in intervals:
        if cut_end <= interval_start or cut_start >= interval_end:
            remaining.append((interval_start, interval_end))
            continue
        if cut_start > interval_start:
            remaining.append((interval_start, min(cut_start, interval_end)))
        if cut_end < interval_end:
            remaining.append((max(cut_end, interval_start), interval_end))
    return [interval for interval in remaining if interval[1] - interval[0] > 1e-9]


def _clip_segment_outside_circles(
    start: tuple[float, float],
    end: tuple[float, float],
    circles: Iterable[tuple[float, float, float]],
) -> list[tuple[float, float]]:
    """Return portions of one segment that remain outside all circular keepouts."""

    start_x, start_y = start
    end_x, end_y = end
    delta_x = end_x - start_x
    delta_y = end_y - start_y
    quadratic_a = delta_x * delta_x + delta_y * delta_y
    if quadratic_a <= 1e-18:
        return []

    visible_intervals = [(0.0, 1.0)]
    for center_x, center_y, radius in circles:
        offset_x = start_x - center_x
        offset_y = start_y - center_y
        quadratic_b = 2.0 * (offset_x * delta_x + offset_y * delta_y)
        quadratic_c = offset_x * offset_x + offset_y * offset_y - radius * radius
        discriminant = quadratic_b * quadratic_b - 4.0 * quadratic_a * quadratic_c
        if discriminant <= 0:
            continue
        root = math.sqrt(discriminant)
        first = (-quadratic_b - root) / (2.0 * quadratic_a)
        second = (-quadratic_b + root) / (2.0 * quadratic_a)
        cut_start = max(0.0, min(first, second))
        cut_end = min(1.0, max(first, second))
        if cut_end > cut_start:
            visible_intervals = _subtract_interval(visible_intervals, (cut_start, cut_end))
            if not visible_intervals:
                break
    return visible_intervals


def _render_sampled_path(
    object_name: str,
    points: Iterable[tuple[float, float]],
    layer: str,
    width_mm: object,
    line_style: str,
    keepout_circles: Iterable[tuple[float, float, float]] = (),
    layout: KiCadLayout | None = None,
) -> list[str]:
    """Render a sampled path, optionally clipping copper away from mechanical openings."""

    objects: list[str] = []
    for segment_index, (start, end) in enumerate(iter_segments(points)):
        visible_intervals = (
            _clip_segment_outside_circles(start, end, keepout_circles)
            if keepout_circles
            else [(0.0, 1.0)]
        )
        for part_index, (visible_start, visible_end) in enumerate(visible_intervals):
            start_x = start[0] + (end[0] - start[0]) * visible_start
            start_y = start[1] + (end[1] - start[1]) * visible_start
            end_x = start[0] + (end[0] - start[0]) * visible_end
            end_y = start[1] + (end[1] - start[1]) * visible_end
            objects.append(
                _graphic_line(
                    f"{object_name}-{segment_index:03d}-{part_index:02d}-{layer}",
                    start_x,
                    start_y,
                    end_x,
                    end_y,
                    layer,
                    width_mm,
                    line_style,
                    layout,
                )
            )
    return objects


def _copper_keepouts(panel: Panel, artwork_width_mm: Decimal) -> tuple[tuple[float, float, float], ...]:
    """Build circular copper keepouts around every panel opening."""

    edge_clearance = to_decimal(panel.style.get("copper_edge_clearance_mm", "0.5000"))
    return tuple(
        (
            float(element.x_mm),
            float(element.y_mm),
            float(element.diameter_mm / 2 + edge_clearance + artwork_width_mm / 2),
        )
        for element in panel.elements
    )


def _identity_objects(panel: Panel, algorithm: str, variant: dict, layout: KiCadLayout) -> list[str]:
    """Render module and optional alternative identity typography for one PCB variant."""

    style = panel.style
    silk_thickness = to_decimal(style["silk_thickness_mm"])
    title_size = to_decimal(style["title_size_mm"])
    algorithm_size = to_decimal(style.get("alternative_size_mm", style.get("algorithm_size_mm", "3.0000")))
    face = font_spec(panel).kicad_face
    accent_layer = variant["artwork"]["accent"]
    mask_layer = variant["artwork"].get("accent_mask_opening")
    mask_expansion = to_decimal(style["enig_mask_expansion_mm"])
    identity = panel.raw.get("identity", {})
    module_position = identity.get("module", {})
    algorithm_position = identity.get("alternative", identity.get("algorithm", {}))
    title_x = to_decimal(module_position.get("x_mm", panel.width_mm / 2))
    title_y = to_decimal(module_position.get("y_mm", "10.0000"))
    algorithm_x = to_decimal(algorithm_position.get("x_mm", panel.width_mm / 2))
    algorithm_y = to_decimal(algorithm_position.get("y_mm", "121.0000"))

    if module_position.get("anchor", "center") == "baseline":
        title_y -= title_size * to_decimal("0.3500")
    effective_algorithm_size = min(
        algorithm_size,
        max(
            to_decimal("1.6500"),
            to_decimal("15.5000")
            / (to_decimal(str(max(1, len(algorithm)))) * to_decimal("0.62")),
        ),
    )
    if algorithm_position.get("anchor", "center") == "baseline":
        algorithm_y -= effective_algorithm_size * to_decimal("0.3500")

    objects = [
        _graphic_text(
            "title",
            panel.name,
            title_x,
            title_y,
            title_size,
            silk_thickness,
            accent_layer,
            face,
            layout=layout,
        )
    ]
    if algorithm:
        objects.append(
            _graphic_text(
                "algorithm",
                algorithm,
                algorithm_x,
                algorithm_y,
                effective_algorithm_size,
                silk_thickness,
                accent_layer,
                face,
                layout=layout,
            )
        )
    if mask_layer:
        objects.append(
            _graphic_text(
                "title-mask",
                panel.name,
                title_x,
                title_y,
                title_size,
                silk_thickness + mask_expansion * 2,
                mask_layer,
                face,
                layout=layout,
            )
        )
        if algorithm:
            objects.append(
                _graphic_text(
                    "algorithm-mask",
                    algorithm,
                    algorithm_x,
                    algorithm_y,
                    effective_algorithm_size,
                    silk_thickness + mask_expansion * 2,
                    mask_layer,
                    face,
                    layout=layout,
                )
            )
    return objects


def _functional_label_objects(panel: Panel, variant: dict, layout: KiCadLayout) -> list[str]:
    """Render functional labels and inverse output-jack backgrounds."""

    primary_layer = variant["artwork"]["primary"]
    face = font_spec(panel).kicad_face
    thickness = to_decimal(panel.style["silk_thickness_mm"])
    objects: list[str] = []
    for element in panel.elements:
        label = element.raw.get("label")
        if not label or not label.get("text"):
            continue
        inverse_output = (
            element.raw.get("direction") == "output"
            and element.raw.get("background", {}).get("enabled")
        )
        if inverse_output:
            background_geometry, _ = output_background_geometry(panel, element)
            for polygon_index, polygon in enumerate(simple_polygons(background_geometry)):
                exterior = list(polygon.exterior.coords)[:-1]
                objects.append(
                    _graphic_polygon(
                        f"output-bg-{element.id}-{polygon_index:03d}",
                        exterior,
                        primary_layer,
                        layout,
                    )
                )
            continue
        label_x, label_y = label_position(panel, element)
        objects.append(
            _graphic_text(
                f"label-{element.id}",
                str(label["text"]),
                label_x,
                label_y,
                label_text_size(panel, element),
                thickness,
                primary_layer,
                face,
                layout=layout,
            )
        )
    return objects


def _connection_objects(panel: Panel, variant: dict, layout: KiCadLayout) -> list[str]:
    """Render YAML-declared jack-to-control connections for a PCB variant."""

    primary_layer = variant["artwork"]["primary"]
    accent_layer = variant["artwork"]["accent"]
    mask_layer = variant["artwork"].get("accent_mask_opening")
    mask_expansion = to_decimal(panel.style.get("enig_mask_expansion_mm", "0.0000"))
    objects: list[str] = []
    for connection in resolve_connections(panel):
        layer = accent_layer if connection.semantic == "accent" else primary_layer
        width = to_decimal(connection.width_mm)
        keepouts = _copper_keepouts(panel, width) if layer.endswith(".Cu") else ()
        objects.extend(
            _render_sampled_path(
                connection.id,
                connection.points,
                layer,
                width,
                connection.line_style,
                keepouts,
                layout,
            )
        )
        if mask_layer and connection.semantic == "accent":
            objects.extend(
                _render_sampled_path(
                    f"{connection.id}-mask",
                    connection.points,
                    mask_layer,
                    width + mask_expansion * 2,
                    connection.line_style,
                    keepouts,
                    layout,
                )
            )
    return objects


def _filled_geometry_objects(
    name: str, geometry, layer: str, layout: KiCadLayout
) -> list[str]:
    """Convert filled Shapely geometry into KiCad-safe graphic polygons."""

    objects: list[str] = []
    for polygon_index, polygon in enumerate(simple_polygons(geometry)):
        points = list(polygon.exterior.coords)[:-1]
        if len(points) >= 3:
            objects.append(
                _graphic_polygon(f"{name}-{polygon_index}", points, layer, layout=layout)
            )
    return objects


def _manual_artwork_objects(panel: Panel, variant: dict, layout: KiCadLayout) -> list[str]:
    """Render freeform Bézier, circle, and external SVG artwork blocks."""

    objects: list[str] = []
    primary_layer = variant["artwork"]["primary"]
    accent_layer = variant["artwork"]["accent"]
    mask_layer = variant["artwork"].get("accent_mask_opening")
    mask_expansion = to_decimal(panel.style.get("enig_mask_expansion_mm", "0.0000"))
    for artwork in panel.artwork:
        artwork_type = str(artwork.get("type"))
        semantic = str(artwork.get("semantic", "primary"))
        layer = accent_layer if semantic == "accent" else primary_layer

        if artwork_type == "bezier":
            points = artwork["points"]
            numeric_points = [(float(to_decimal(x)), float(to_decimal(y))) for x, y in points]
            start, control_1, control_2, end = numeric_points
            sampled_points: list[tuple[float, float]] = []
            for index in range(49):
                position = index / 48
                inverse = 1.0 - position
                sampled_points.append(
                    (
                        inverse**3 * start[0]
                        + 3 * inverse * inverse * position * control_1[0]
                        + 3 * inverse * position * position * control_2[0]
                        + position**3 * end[0],
                        inverse**3 * start[1]
                        + 3 * inverse * inverse * position * control_1[1]
                        + 3 * inverse * position * position * control_2[1]
                        + position**3 * end[1],
                    )
                )
            width = to_decimal(artwork.get("width_mm", "0.6000"))
            line_style = str(artwork.get("style", "solid"))
            keepouts = _copper_keepouts(panel, width) if layer.endswith(".Cu") else ()
            objects.extend(
                _render_sampled_path(
                    str(artwork["id"]), sampled_points, layer, width, line_style, keepouts, layout
                )
            )
            if mask_layer and semantic == "accent":
                objects.extend(
                    _render_sampled_path(
                        f"{artwork['id']}-mask",
                        sampled_points,
                        mask_layer,
                        width + mask_expansion * 2,
                        line_style,
                        keepouts,
                        layout,
                    )
                )
            continue

        if artwork_type in {"line", "arrow"}:
            start = point(artwork["start"])
            end = point(artwork["end"])
            width = to_decimal(artwork.get("width_mm", "0.4000"))
            line_style = str(artwork.get("style", "solid"))
            objects.append(_graphic_line(str(artwork["id"]), start[0], start[1], end[0], end[1], layer, width, line_style, layout))
            if artwork_type == "arrow":
                head_mode = str(artwork.get("head", "end"))
                head_length = float(to_decimal(artwork.get("head_length_mm", "2.0000")))
                head_width = float(to_decimal(artwork.get("head_width_mm", "1.6000")))
                if head_mode in {"end", "both"}:
                    objects.append(_graphic_polygon(f"{artwork['id']}-head-end", arrow_head(end, start, head_length, head_width), layer, layout))
                if head_mode in {"start", "both"}:
                    objects.append(_graphic_polygon(f"{artwork['id']}-head-start", arrow_head(start, end, head_length, head_width), layer, layout))
            continue

        if artwork_type == "rectangle":
            width = to_decimal(artwork["width_mm"])
            height = to_decimal(artwork["height_mm"])
            x_mm = to_decimal(artwork["x_mm"])
            y_mm = to_decimal(artwork["y_mm"])
            if str(artwork.get("anchor", "center")) == "center":
                x1, y1 = x_mm - width / 2, y_mm - height / 2
            else:
                x1, y1 = x_mm, y_mm
            x2, y2 = x1 + width, y1 + height
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            if fill_enabled:
                objects.append(_graphic_rectangle(str(artwork["id"]), x1, y1, x2, y2, layer, 0, fill="solid", layout=layout))
            if stroke_enabled:
                objects.append(_graphic_rectangle(f"{artwork['id']}-outline", x1, y1, x2, y2, layer, artwork.get("stroke_width_mm", "0.3000"), layout=layout))
            continue

        if artwork_type == "circle":
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            stroke_width = to_decimal(artwork.get("stroke_width_mm", "0.3000")) if stroke_enabled else Decimal("0")
            objects.append(
                _graphic_circle(
                    str(artwork["id"]),
                    artwork["x_mm"],
                    artwork["y_mm"],
                    artwork["diameter_mm"],
                    layer,
                    stroke_width,
                    fill="solid" if fill_enabled else None,
                    layout=layout,
                )
            )
            if mask_layer and semantic == "accent":
                expanded_diameter = to_decimal(artwork["diameter_mm"]) + mask_expansion * 2
                expanded_stroke = stroke_width + mask_expansion * 2 if stroke_enabled else Decimal("0")
                objects.append(
                    _graphic_circle(
                        f"{artwork['id']}-mask",
                        artwork["x_mm"],
                        artwork["y_mm"],
                        expanded_diameter,
                        mask_layer,
                        expanded_stroke,
                        fill="solid" if fill_enabled else None,
                        layout=layout,
                    )
                )
            continue

        if artwork_type == "text":
            text_size = to_decimal(artwork["size_mm"])
            text_y = to_decimal(artwork["y_mm"])
            if str(artwork.get("anchor", "baseline-center")) == "baseline-center":
                text_y -= text_size * Decimal("0.3500")
            objects.append(
                _graphic_text(
                    str(artwork["id"]),
                    str(artwork["text"]),
                    artwork["x_mm"],
                    text_y,
                    text_size,
                    panel.style.get("silk_thickness_mm", "0.3000"),
                    layer,
                    font_spec(panel).kicad_face,
                    layout=layout,
                )
            )
            if mask_layer and semantic == "accent":
                objects.append(
                    _graphic_text(
                        f"{artwork['id']}-mask",
                        str(artwork["text"]),
                        artwork["x_mm"],
                        text_y,
                        text_size,
                        panel.style.get("silk_thickness_mm", "0.3000"),
                        mask_layer,
                        font_spec(panel).kicad_face,
                        layout=layout,
                    )
                )
            continue

        if artwork_type == "svg":
            geometry = svg_asset_geometry(panel, artwork)
            objects.extend(_filled_geometry_objects(str(artwork["id"]), geometry, layer, layout))
            if mask_layer and semantic == "accent":
                mask_geometry = (
                    geometry.buffer(float(mask_expansion), join_style=2)
                    if mask_expansion > 0
                    else geometry
                )
                objects.extend(
                    _filled_geometry_objects(
                        f"{artwork['id']}-mask", mask_geometry, mask_layer, layout
                    )
                )
    return objects


def _provenance_comment_objects(
    panel: Panel, metadata: GenerationMetadata, layout: KiCadLayout
) -> list[str]:
    """Place top-aligned generation provenance 5 mm to the right of the panel."""

    comment_x = panel.width_mm + COMMENT_OFFSET_X_MM
    objects: list[str] = []
    for line_index, comment_line in enumerate(kicad_comment_lines(panel.raw, metadata)):
        comment_y = COMMENT_START_Y_MM + COMMENT_LINE_SPACING_MM * line_index
        objects.append(
            _graphic_text(
                f"generation-comment-{line_index}",
                comment_line,
                comment_x,
                comment_y,
                COMMENT_FONT_SIZE_MM,
                COMMENT_FONT_THICKNESS_MM,
                USER_COMMENT_LAYER,
                "KiCad Font",
                justify="left top",
                layout=layout,
            )
        )
    return objects



def _human_date(metadata: GenerationMetadata) -> str:
    """Return the KiCad title-block issue date in ISO YYYY-MM-DD form."""

    return metadata.generated_at.strftime("%Y-%m-%d")


def _sheet_metadata(panel: Panel, bank: str, algorithm: str, variant: dict) -> dict[str, object]:
    """Resolve drawing-sheet metadata from YAML and the concrete build target."""

    configured = panel.raw.get("metadata", {})
    company = str(
        configured.get(
            "company",
            panel.raw.get("generated_files_license", {}).get("copyright_holder", ""),
        )
    )
    target_title = f"{panel.name} — {algorithm}" if algorithm else panel.name
    return {
        "title": f"{target_title} [{variant['id']}]",
        "revision": str(configured.get("revision", "")),
        "company": company,
        "comments": [str(comment) for comment in configured.get("comments", [])],
    }


def _render_title_block(
    panel: Panel,
    bank: str,
    algorithm: str,
    variant: dict,
    metadata: GenerationMetadata,
) -> str:
    """Render KiCad's native drawing-sheet title block for one generated board."""

    sheet = _sheet_metadata(panel, bank, algorithm, variant)
    comments = []
    if bank:
        comments.append(f"Bank: {bank}")
    comments.extend(
        [
            f"Variant: {variant['id']}",
            f"Generated by eurorack-panelgen {__version__}",
            f"Source: {metadata.panel_source}",
        ]
    )
    license_id = panel.raw.get("generated_files_license", {}).get("license_id")
    if license_id:
        comments.append(f"License: {license_id}")
    comments.extend(sheet["comments"])
    comments = comments[:9]

    lines = [
        "\t(title_block",
        f'\t\t(title "{escape_kicad_text(str(sheet["title"]))}")',
        f'\t\t(date "{_human_date(metadata)}")',
    ]
    if sheet["revision"]:
        lines.append(f'\t\t(rev "{escape_kicad_text(str(sheet["revision"]))}")')
    if sheet["company"]:
        lines.append(f'\t\t(company "{escape_kicad_text(str(sheet["company"]))}")')
    lines.extend(
        f'\t\t(comment {index} "{escape_kicad_text(comment)}")'
        for index, comment in enumerate(comments, start=1)
    )
    lines.append("\t)")
    return "\n".join(lines)

def render_board(
    panel: Panel,
    bank: str,
    algorithm: str,
    variant: dict,
    output: Path,
    metadata: GenerationMetadata | None = None,
) -> None:
    """Render a complete KiCad PCB document from the YAML panel model."""

    generation_metadata = metadata or make_generation_metadata(panel.source_dir / "panel.yaml")
    layout = resolve_kicad_layout(panel, generation_metadata)
    board_objects: list[str] = [
        _graphic_rectangle(
            "panel-outline",
            0,
            0,
            panel.width_mm,
            panel.height_mm,
            "Edge.Cuts",
            "0.0500",
            layout=layout,
        )
    ]
    for element in panel.elements:
        if element.shape in {"circle", "slot"}:
            board_objects.append(_npth_opening(f"opening-{element.id}", element, layout))
        elif element.shape == "rectangle":
            board_objects.append(_rectangular_cutout(f"opening-{element.id}", element, layout))
        else:
            raise ValueError(f"{element.id}: unsupported opening shape {element.shape!r}")
    board_objects.extend(_identity_objects(panel, algorithm, variant, layout))
    board_objects.extend(_functional_label_objects(panel, variant, layout))
    board_objects.extend(_connection_objects(panel, variant, layout))
    board_objects.extend(_manual_artwork_objects(panel, variant, layout))
    board_objects.extend(_provenance_comment_objects(panel, generation_metadata, layout))

    content = "\n".join(
        [
            "(kicad_pcb",
            f"\t(version {KICAD_BOARD_FORMAT_VERSION})",
            '\t(generator "eurorack-panelgen")',
            f'\t(generator_version "{__version__}")',
            f"\t(general\n\t\t(thickness {format_mm(panel.thickness_mm)})\n\t)",
            f'\t(paper "{layout.paper}")',
            _render_title_block(panel, bank, algorithm, variant, generation_metadata),
            KICAD_LAYER_TABLE,
            _render_kicad_setup(layout),
            '\t(net 0 "")',
            *board_objects,
            ")",
            "",
        ]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


def render_project(
    panel: Panel,
    bank: str,
    algorithm: str,
    variant: dict,
    output: Path,
    metadata: GenerationMetadata,
) -> None:
    """Write a directly openable KiCad project carrying build-target metadata."""

    project_data = {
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
        "meta": {"filename": output.name, "version": 1},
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
        "text_variables": {
            "PANEL_ID": panel.id,
            "PANEL_NAME": panel.name,
            "VARIANT": str(variant["id"]),
            "GENERATOR": f"eurorack-panelgen {__version__}",
            "GENERATED_AT": metadata.iso_timestamp,
            "REVISION": str(panel.raw.get("metadata", {}).get("revision", "")),
            **({"BANK": bank} if bank else {}),
            **({"ALGORITHM": algorithm} if algorithm else {}),
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(project_data, indent=2) + "\n", encoding="utf-8")
