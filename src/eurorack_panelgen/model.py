"""Typed Eurorack panel model, YAML loading, and semantic validation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

MILLIMETER = Decimal

# Published Doepfer A-100 actual 3U panel widths. Values not in this table
# require an explicit width_mm so the generator never invents a production dimension.
EURORACK_3U_ACTUAL_WIDTHS_MM: dict[int, Decimal] = {
    1: MILLIMETER("5.0000"),
    2: MILLIMETER("9.8000"),
    4: MILLIMETER("20.0000"),
    6: MILLIMETER("30.0000"),
    8: MILLIMETER("40.3000"),
    10: MILLIMETER("50.5000"),
    12: MILLIMETER("60.6000"),
    14: MILLIMETER("70.8000"),
    16: MILLIMETER("80.9000"),
    18: MILLIMETER("91.3000"),
    20: MILLIMETER("101.3000"),
    21: MILLIMETER("106.3000"),
    22: MILLIMETER("111.4000"),
    28: MILLIMETER("141.9000"),
    42: MILLIMETER("213.0000"),
}

SUPPORTED_ELEMENT_TYPES = {
    "mounting_hole",
    "potentiometer",
    "encoder",
    "jack",
    "led",
    "button",
    "switch",
    "hole",
    "display",
    "connector",
    "cutout",
}
CONTROL_ELEMENT_TYPES = {"potentiometer", "encoder", "button", "switch"}
CONNECTION_PATH_TYPES = {"bezier", "rounded", "wurly"}
CONNECTION_LINE_STYLES = {"solid", "dashed", "dotted"}
SUPPORTED_ARTWORK_TYPES = {"bezier", "line", "rectangle", "circle", "arrow", "svg", "text"}
ARTWORK_SEMANTICS = {"primary", "accent"}


def to_decimal(value: Any) -> Decimal:
    """Convert YAML/string/numeric input to Decimal without binary-float drift."""

    return value if isinstance(value, Decimal) else Decimal(str(value))


def eurorack_3u_width(hp: int, explicit_width: Any | None = None) -> Decimal:
    """Resolve a published actual 3U width or use an explicit manufacturing width."""

    if explicit_width is not None:
        return to_decimal(explicit_width)
    try:
        return EURORACK_3U_ACTUAL_WIDTHS_MM[hp]
    except KeyError as exc:
        raise ValueError(
            f"no published actual-width profile for {hp} HP in the current schema; "
            "specify panel.width_mm explicitly"
        ) from exc


@dataclass(frozen=True)
class Element:
    """One physical front-panel element with a circle, rectangle, or slot opening."""

    id: str
    type: str
    x_mm: Decimal
    y_mm: Decimal
    diameter_mm: Decimal
    raw: dict[str, Any]

    @property
    def shape(self) -> str:
        """Return the mechanical opening shape (circle, rectangle, or slot)."""

        return str(self.raw.get("shape", "circle"))

    @property
    def opening_width_mm(self) -> Decimal:
        """Return the physical opening width in millimeters."""

        return to_decimal(self.raw.get("width_mm", self.diameter_mm))

    @property
    def opening_height_mm(self) -> Decimal:
        """Return the physical opening height in millimeters."""

        return to_decimal(self.raw.get("height_mm", self.diameter_mm))


@dataclass(frozen=True)
class Panel:
    """Validated, immutable panel model loaded from one YAML template."""

    id: str
    name: str
    format: str
    hp: int
    width_mm: Decimal
    height_mm: Decimal
    thickness_mm: Decimal
    fonts: dict[str, Any]
    style: dict[str, Any]
    elements: tuple[Element, ...]
    artwork: tuple[dict[str, Any], ...]
    raw: dict[str, Any]
    source_dir: Path

    def by_id(self, element_id: str) -> Element:
        """Return one element by stable ID or raise StopIteration if it does not exist."""

        return next(element for element in self.elements if element.id == element_id)


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Load one UTF-8 YAML mapping from disk."""

    with Path(path).open(encoding="utf-8") as yaml_file:
        data = yaml.safe_load(yaml_file)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: YAML document must contain a mapping at its root")
    return data


def load_panel_mapping(raw_panel: dict[str, Any], source_dir: str | Path) -> Panel:
    """Build and validate a panel model from an already loaded YAML mapping."""

    if raw_panel.get("schema") != "eurorack-panel/v1":
        raise ValueError("unsupported panel schema")
    panel_settings = raw_panel["panel"]

    elements: list[Element] = []
    for item in raw_panel.get("elements", []):
        shape = str(item.get("shape", "circle"))
        if shape == "circle":
            diameter = to_decimal(item["diameter_mm"])
        elif shape in {"rectangle", "slot"}:
            width = to_decimal(item["width_mm"])
            height = to_decimal(item["height_mm"])
            diameter = max(width, height)
        else:
            raise ValueError(f"{item.get('id', '<unnamed>')}: unsupported opening shape {shape!r}")
        elements.append(
            Element(
                id=str(item["id"]),
                type=str(item["type"]),
                x_mm=to_decimal(item["x_mm"]),
                y_mm=to_decimal(item["y_mm"]),
                diameter_mm=diameter,
                raw=item,
            )
        )

    panel = Panel(
        id=str(panel_settings["id"]),
        name=str(panel_settings["name"]),
        format=str(panel_settings["format"]),
        hp=int(panel_settings["hp"]),
        width_mm=eurorack_3u_width(int(panel_settings["hp"]), panel_settings.get("width_mm")),
        height_mm=to_decimal(panel_settings["height_mm"]),
        thickness_mm=to_decimal(panel_settings["thickness_mm"]),
        fonts=raw_panel.get("fonts", {}),
        style=raw_panel.get("style", {}),
        elements=tuple(elements),
        artwork=tuple(raw_panel.get("artwork", [])),
        raw=raw_panel,
        source_dir=Path(source_dir).resolve(),
    )
    validate_panel(panel)
    return panel


def load_panel(path: str | Path) -> Panel:
    """Load and semantically validate a ``eurorack-panel/v1`` panel definition."""

    source_path = Path(path)
    return load_panel_mapping(load_yaml(source_path), source_path.resolve().parent)


def _validate_connection(panel: Panel, jack: Element, element_ids: dict[str, Element]) -> None:
    """Validate a jack-to-control connection declaration."""

    connection = jack.raw.get("connection")
    if connection is None:
        return
    if jack.type != "jack":
        raise ValueError(f"{jack.id}: connection is only valid on jack elements")
    control_id = str(connection.get("control", ""))
    if not control_id:
        raise ValueError(f"{jack.id}: connection.control is required")
    if control_id not in element_ids:
        raise ValueError(f"{jack.id}: connection.control references unknown element {control_id!r}")
    control = element_ids[control_id]
    if control.type not in CONTROL_ELEMENT_TYPES:
        raise ValueError(
            f"{jack.id}: connection.control must reference a control element, got {control.type!r}"
        )
    path_type = str(connection.get("path", "bezier")).lower()
    if path_type not in CONNECTION_PATH_TYPES:
        raise ValueError(
            f"{jack.id}: connection.path must be one of {sorted(CONNECTION_PATH_TYPES)}"
        )
    line_style = str(connection.get("style", "solid")).lower()
    if line_style not in CONNECTION_LINE_STYLES:
        raise ValueError(
            f"{jack.id}: connection.style must be one of {sorted(CONNECTION_LINE_STYLES)}"
        )
    if to_decimal(connection.get("width_mm", panel.style.get("link_width_mm", "0.6000"))) <= 0:
        raise ValueError(f"{jack.id}: connection.width_mm must be positive")
    if path_type == "rounded" and to_decimal(connection.get("corner_radius_mm", "2.0000")) < 0:
        raise ValueError(f"{jack.id}: connection.corner_radius_mm must not be negative")
    if path_type == "wurly":
        if to_decimal(connection.get("amplitude_mm", "1.2000")) < 0:
            raise ValueError(f"{jack.id}: connection.amplitude_mm must not be negative")
        if int(connection.get("waves", 5)) < 1:
            raise ValueError(f"{jack.id}: connection.waves must be at least 1")



def _mechanical_opening_geometry(element: Element):
    """Return an exact-enough Shapely geometry for overlap validation of one opening."""

    from shapely.geometry import LineString, Point, box

    center_x = float(element.x_mm)
    center_y = float(element.y_mm)
    width = float(element.opening_width_mm)
    height = float(element.opening_height_mm)

    if element.shape == "circle":
        return Point(center_x, center_y).buffer(width / 2, quad_segs=32)
    if element.shape == "rectangle":
        return box(center_x - width / 2, center_y - height / 2, center_x + width / 2, center_y + height / 2)
    if element.shape == "slot":
        if width >= height:
            half_axis = max(0.0, (width - height) / 2)
            return LineString([(center_x - half_axis, center_y), (center_x + half_axis, center_y)]).buffer(height / 2, quad_segs=32)
        half_axis = max(0.0, (height - width) / 2)
        return LineString([(center_x, center_y - half_axis), (center_x, center_y + half_axis)]).buffer(width / 2, quad_segs=32)
    raise ValueError(f"{element.id}: unsupported opening shape {element.shape!r}")


def _mechanical_openings_overlap(first: Element, second: Element) -> bool:
    """Return True only when two physical openings have a non-zero overlapping area."""

    intersection = _mechanical_opening_geometry(first).intersection(_mechanical_opening_geometry(second))
    return not intersection.is_empty and intersection.area > 1e-12

def validate_panel(panel: Panel) -> None:
    """Validate Eurorack geometry, fonts, element semantics, links, and licensing metadata."""

    if panel.format != "eurorack-3u":
        raise ValueError("the current schema supports eurorack-3u only")
    if not MILLIMETER("128.0000") <= panel.height_mm <= MILLIMETER("128.5000"):
        raise ValueError("eurorack-3u panel height must be between 128.0000 and 128.5000 mm")
    if not 1 <= panel.hp <= 84:
        raise ValueError("hp out of supported range")
    if panel.width_mm <= 0 or panel.thickness_mm <= 0:
        raise ValueError("panel dimensions must be positive")

    kicad_settings = panel.raw.get("kicad", {})
    requested_paper = str(kicad_settings.get("paper", "auto"))
    if requested_paper not in {"auto", "A4", "A3", "A2", "A1", "A0"}:
        raise ValueError("kicad.paper must be auto or one of A4, A3, A2, A1, A0")
    grid_origin = str(kicad_settings.get("grid_origin", "panel"))
    if grid_origin not in {"panel", "page"}:
        raise ValueError("kicad.grid_origin must be panel or page")
    panel_origin = kicad_settings.get("panel_origin", {})
    for axis_name in ("x_mm", "y_mm"):
        if axis_name in panel_origin and to_decimal(panel_origin[axis_name]) < 0:
            raise ValueError(f"kicad.panel_origin.{axis_name} must not be negative")

    metadata_settings = panel.raw.get("metadata", {})
    metadata_comments = metadata_settings.get("comments", [])
    if not isinstance(metadata_comments, list) or len(metadata_comments) > 4:
        raise ValueError("metadata.comments must be a list containing at most 4 entries")

    font_id = panel.style.get("font_id", "default")
    if font_id not in panel.fonts:
        raise ValueError(f"unknown style.font_id {font_id!r}")
    font = panel.fonts[font_id]
    if not font.get("family") and not font.get("kicad_face"):
        raise ValueError(f"font {font_id!r}: family or kicad_face is required")

    element_ids = [element.id for element in panel.elements]
    if len(element_ids) != len(set(element_ids)):
        raise ValueError("duplicate element id")
    indexed_elements = {element.id: element for element in panel.elements}

    for element in panel.elements:
        if element.type not in SUPPORTED_ELEMENT_TYPES:
            raise ValueError(f"{element.id}: unsupported element type {element.type!r}")
        if element.opening_width_mm <= 0 or element.opening_height_mm <= 0:
            raise ValueError(f"{element.id}: opening dimensions must be positive")
        half_width = element.opening_width_mm / 2
        half_height = element.opening_height_mm / 2
        if (
            element.x_mm - half_width < 0
            or element.x_mm + half_width > panel.width_mm
            or element.y_mm - half_height < 0
            or element.y_mm + half_height > panel.height_mm
        ):
            raise ValueError(f"{element.id}: opening exceeds panel boundary")

        if element.type == "jack":
            direction = element.raw.get("direction")
            if direction not in {"input", "output"}:
                raise ValueError(f"{element.id}: jack direction must be input/output")
            background = element.raw.get("background", {})
            if direction == "input" and background.get("enabled"):
                raise ValueError(f"{element.id}: input jack must not use output background")
            if background.get("enabled"):
                label = element.raw.get("label", {})
                if not label.get("text"):
                    raise ValueError(f"{element.id}: output background requires label text")
                for key in ("width_mm", "height_mm", "radius_mm"):
                    if key not in background or to_decimal(background[key]) <= 0:
                        raise ValueError(f"{element.id}: output background {key} must be positive")
                if to_decimal(background.get("top_padding_mm", "1.5000")) < 0:
                    raise ValueError(
                        f"{element.id}: output background top_padding_mm must not be negative"
                    )
                if to_decimal(background.get("hole_clearance_mm", "0.3500")) < 0:
                    raise ValueError(
                        f"{element.id}: output background hole_clearance_mm must not be negative"
                    )
                background_width = to_decimal(background["width_mm"])
                background_height = to_decimal(background["height_mm"])
                if to_decimal(background["radius_mm"]) > min(background_width, background_height) / 2:
                    raise ValueError(f"{element.id}: output background radius exceeds half its size")
                background_top = (
                    element.y_mm
                    - element.diameter_mm / 2
                    - to_decimal(background.get("top_padding_mm", "1.5000"))
                )
                background_left = element.x_mm - background_width / 2
                if (
                    background_left < 0
                    or background_left + background_width > panel.width_mm
                    or background_top < 0
                    or background_top + background_height > panel.height_mm
                ):
                    raise ValueError(f"{element.id}: output background exceeds panel boundary")

        _validate_connection(panel, element, indexed_elements)

    artwork_ids: set[str] = set()
    for artwork in panel.artwork:
        artwork_id = str(artwork.get("id", ""))
        artwork_type = str(artwork.get("type", ""))
        if not artwork_id:
            raise ValueError("artwork.id is required")
        if artwork_id in artwork_ids:
            raise ValueError(f"duplicate artwork id {artwork_id!r}")
        artwork_ids.add(artwork_id)
        if artwork_type not in SUPPORTED_ARTWORK_TYPES:
            raise ValueError(f"{artwork_id}: unsupported artwork type {artwork_type!r}")
        semantic = str(artwork.get("semantic", "primary"))
        if semantic not in ARTWORK_SEMANTICS:
            raise ValueError(f"{artwork_id}: artwork.semantic must be primary or accent")

        if artwork_type == "bezier":
            points = artwork.get("points", [])
            if not isinstance(points, list) or len(points) != 4:
                raise ValueError(f"{artwork_id}: bezier artwork requires exactly four points")
            if to_decimal(artwork.get("width_mm", "0.6000")) <= 0:
                raise ValueError(f"{artwork_id}: width_mm must be positive")
            if str(artwork.get("style", "solid")) not in CONNECTION_LINE_STYLES:
                raise ValueError(f"{artwork_id}: invalid line style")

        elif artwork_type in {"line", "arrow"}:
            for key in ("start", "end"):
                point = artwork.get(key)
                if not isinstance(point, list) or len(point) != 2:
                    raise ValueError(f"{artwork_id}: {key} must contain exactly two coordinates")
            if to_decimal(artwork.get("width_mm", "0.4000")) <= 0:
                raise ValueError(f"{artwork_id}: width_mm must be positive")
            if str(artwork.get("style", "solid")) not in CONNECTION_LINE_STYLES:
                raise ValueError(f"{artwork_id}: invalid line style")
            if artwork_type == "arrow":
                if str(artwork.get("head", "end")) not in {"start", "end", "both"}:
                    raise ValueError(f"{artwork_id}: arrow head must be start, end, or both")
                if to_decimal(artwork.get("head_length_mm", "2.0000")) <= 0:
                    raise ValueError(f"{artwork_id}: head_length_mm must be positive")
                if to_decimal(artwork.get("head_width_mm", "1.6000")) <= 0:
                    raise ValueError(f"{artwork_id}: head_width_mm must be positive")

        elif artwork_type == "rectangle":
            if to_decimal(artwork["width_mm"]) <= 0 or to_decimal(artwork["height_mm"]) <= 0:
                raise ValueError(f"{artwork_id}: width_mm and height_mm must be positive")
            if not bool(artwork.get("fill", False)) and not bool(artwork.get("stroke", True)):
                raise ValueError(f"{artwork_id}: rectangle must enable fill and/or stroke")
            if bool(artwork.get("stroke", True)) and to_decimal(artwork.get("stroke_width_mm", "0.3000")) <= 0:
                raise ValueError(f"{artwork_id}: stroke_width_mm must be positive")

        elif artwork_type == "circle":
            diameter = to_decimal(artwork["diameter_mm"])
            x_position = to_decimal(artwork["x_mm"])
            y_position = to_decimal(artwork["y_mm"])
            if diameter <= 0:
                raise ValueError(f"{artwork_id}: diameter_mm must be positive")
            radius = diameter / 2
            if (
                x_position - radius < 0
                or x_position + radius > panel.width_mm
                or y_position - radius < 0
                or y_position + radius > panel.height_mm
            ):
                raise ValueError(f"{artwork_id}: circle artwork exceeds panel boundary")
            fill_enabled = bool(artwork.get("fill", False))
            stroke_enabled = bool(artwork.get("stroke", True))
            if not fill_enabled and not stroke_enabled:
                raise ValueError(f"{artwork_id}: circle must enable fill and/or stroke")
            if stroke_enabled and to_decimal(artwork.get("stroke_width_mm", "0.3000")) <= 0:
                raise ValueError(f"{artwork_id}: stroke_width_mm must be positive")

        elif artwork_type == "text":
            if not str(artwork.get("text", "")):
                raise ValueError(f"{artwork_id}: text artwork requires non-empty text")
            if to_decimal(artwork["size_mm"]) <= 0:
                raise ValueError(f"{artwork_id}: size_mm must be positive")
            anchor = str(artwork.get("anchor", "baseline-center"))
            if anchor not in {"baseline-center", "center"}:
                raise ValueError(f"{artwork_id}: text anchor must be baseline-center or center")

        elif artwork_type == "svg":
            from .svg_assets import resolve_svg_asset_path

            resolve_svg_asset_path(panel, artwork)
            width = to_decimal(artwork["width_mm"])
            height = to_decimal(artwork["height_mm"])
            if width <= 0 or height <= 0:
                raise ValueError(f"{artwork_id}: width_mm and height_mm must be positive")
            anchor = str(artwork.get("anchor", "top-left"))
            if anchor not in {"top-left", "center"}:
                raise ValueError(f"{artwork_id}: anchor must be top-left or center")
            x_position = to_decimal(artwork["x_mm"])
            y_position = to_decimal(artwork["y_mm"])
            left = x_position - width / 2 if anchor == "center" else x_position
            top = y_position - height / 2 if anchor == "center" else y_position
            if left < 0 or top < 0 or left + width > panel.width_mm or top + height > panel.height_mm:
                raise ValueError(f"{artwork_id}: SVG placement rectangle exceeds panel boundary")

    for index, first_element in enumerate(panel.elements):
        for second_element in panel.elements[index + 1 :]:
            if _mechanical_openings_overlap(first_element, second_element):
                raise ValueError(
                    f"mechanical openings overlap: {first_element.id}, {second_element.id}"
                )

    license_settings = panel.raw.get("generated_files_license", {})
    exception = license_settings.get("minimum_order_exception", {})
    if exception.get("enabled") and int(exception.get("batches_per_calendar_year", 1)) < 1:
        raise ValueError(
            "generated_files_license.minimum_order_exception.batches_per_calendar_year must be >= 1"
        )



def label_text_size(panel: Panel, element: Element) -> Decimal:
    """Return the element label size, honoring an optional per-label override."""

    label = element.raw.get("label") or {}
    return to_decimal(label.get("size_mm", panel.style["label_size_mm"]))

def label_position(panel: Panel, element: Element) -> tuple[Decimal, Decimal]:
    """Resolve a label anchor from visible Eurorack hardware geometry."""

    label = element.raw.get("label") or {}
    placement = str(label.get("placement", "below"))
    if placement == "custom":
        return to_decimal(label["x_mm"]), to_decimal(label["y_mm"])

    if "offset_mm" in label:
        distance = abs(to_decimal(label["offset_mm"]))
    elif element.type in {"potentiometer", "encoder"}:
        visible_diameter = to_decimal(element.raw.get("cap_diameter_mm", element.diameter_mm))
        style_key = (
            "potentiometer_label_baseline_gap_mm"
            if element.type == "potentiometer"
            else "encoder_label_baseline_gap_mm"
        )
        distance = visible_diameter / 2 + to_decimal(panel.style.get(style_key, "4.3500"))
    elif element.type == "jack":
        distance = element.diameter_mm / 2 + to_decimal(
            panel.style.get("jack_label_baseline_gap_mm", "4.8500")
        )
    else:
        distance = element.diameter_mm / 2 + to_decimal(
            panel.style.get("generic_label_baseline_gap_mm", "2.0000")
        )

    if placement == "below":
        return element.x_mm, element.y_mm + distance
    if placement == "above":
        return element.x_mm, element.y_mm - distance
    if placement == "left":
        return element.x_mm - distance, element.y_mm
    if placement == "right":
        return element.x_mm + distance, element.y_mm
    raise ValueError(f"{element.id}: unsupported label placement {placement!r}")
