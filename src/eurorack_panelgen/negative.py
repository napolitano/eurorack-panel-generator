"""Negative typography and polygon decomposition for inverse PCB silkscreen artwork."""

from __future__ import annotations

from typing import Iterable

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import GeometryCollection, Point, Polygon, box
from shapely.ops import triangulate, unary_union

from .fonts import resolve_font_file
from .model import Panel, label_position, to_decimal


class _FlattenPen(BasePen):
    """Flatten font contours into deterministic line segments in font units."""

    def __init__(self, glyph_set, curve_steps: int = 10):
        """Initialize a contour collector with fixed curve subdivision."""

        super().__init__(glyph_set)
        self.curve_steps = curve_steps
        self.contours: list[list[tuple[float, float]]] = []
        self._active_contour: list[tuple[float, float]] | None = None

    def _moveTo(self, point):
        """Start a new contour at ``point``."""

        if self._active_contour:
            self.contours.append(self._active_contour)
        self._active_contour = [(float(point[0]), float(point[1]))]

    def _lineTo(self, point):
        """Append one straight segment endpoint to the active contour."""

        assert self._active_contour is not None
        self._active_contour.append((float(point[0]), float(point[1])))

    def _curveToOne(self, control_1, control_2, end):
        """Flatten one cubic curve into fixed linear subdivisions."""

        assert self._active_contour is not None
        start = self._active_contour[-1]
        for step_index in range(1, self.curve_steps + 1):
            position = step_index / self.curve_steps
            inverse = 1.0 - position
            x_coordinate = (
                inverse**3 * start[0]
                + 3 * inverse * inverse * position * control_1[0]
                + 3 * inverse * position * position * control_2[0]
                + position**3 * end[0]
            )
            y_coordinate = (
                inverse**3 * start[1]
                + 3 * inverse * inverse * position * control_1[1]
                + 3 * inverse * position * position * control_2[1]
                + position**3 * end[1]
            )
            self._active_contour.append((float(x_coordinate), float(y_coordinate)))

    def _qCurveToOne(self, control, end):
        """Flatten one quadratic curve into fixed linear subdivisions."""

        assert self._active_contour is not None
        start = self._active_contour[-1]
        for step_index in range(1, self.curve_steps + 1):
            position = step_index / self.curve_steps
            inverse = 1.0 - position
            x_coordinate = (
                inverse * inverse * start[0]
                + 2 * inverse * position * control[0]
                + position * position * end[0]
            )
            y_coordinate = (
                inverse * inverse * start[1]
                + 2 * inverse * position * control[1]
                + position * position * end[1]
            )
            self._active_contour.append((float(x_coordinate), float(y_coordinate)))

    def _closePath(self):
        """Close and store the active contour."""

        if self._active_contour:
            if self._active_contour[0] != self._active_contour[-1]:
                self._active_contour.append(self._active_contour[0])
            self.contours.append(self._active_contour)
        self._active_contour = None

    def _endPath(self):
        """Store an open contour and clear the active contour."""

        if self._active_contour:
            self.contours.append(self._active_contour)
        self._active_contour = None


def _rounded_rectangle(x: float, y: float, width: float, height: float, radius: float):
    """Return a Shapely geometry for one rounded rectangle."""

    right = x + width
    bottom = y + height
    effective_radius = max(0.0, min(radius, width / 2, height / 2))
    if effective_radius == 0:
        return box(x, y, right, bottom)
    horizontal_core = box(x + effective_radius, y, right - effective_radius, bottom)
    vertical_core = box(x, y + effective_radius, right, bottom - effective_radius)
    corners = [
        Point(x + effective_radius, y + effective_radius).buffer(effective_radius, quad_segs=8),
        Point(right - effective_radius, y + effective_radius).buffer(
            effective_radius, quad_segs=8
        ),
        Point(right - effective_radius, bottom - effective_radius).buffer(
            effective_radius, quad_segs=8
        ),
        Point(x + effective_radius, bottom - effective_radius).buffer(
            effective_radius, quad_segs=8
        ),
    ]
    return unary_union([horizontal_core, vertical_core, *corners])


def _glyph_geometry(
    font: TTFont,
    glyph_name: str,
    x_offset: float,
    baseline_y: float,
    scale: float,
):
    """Convert one font glyph to filled Shapely geometry in panel coordinates."""

    glyph_set = font.getGlyphSet()
    flatten_pen = _FlattenPen(glyph_set)
    glyph_set[glyph_name].draw(flatten_pen)
    result = GeometryCollection()
    for contour in flatten_pen.contours:
        if len(contour) < 4:
            continue
        transformed_points = [
            (x_offset + x_value * scale, baseline_y - y_value * scale)
            for x_value, y_value in contour
        ]
        polygon = Polygon(transformed_points)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if polygon.is_empty:
            continue
        result = result.symmetric_difference(polygon)
    return result


def text_outline(panel: Panel, text: str, center_x, baseline_y, size_mm):
    """Return filled text glyph geometry in the panel's top-left coordinate system."""

    font_path = resolve_font_file(panel)
    font = TTFont(str(font_path), lazy=False)
    try:
        units_per_em = float(font["head"].unitsPerEm)
        scale = float(to_decimal(size_mm)) / units_per_em
        character_map = font.getBestCmap() or {}
        glyph_set = font.getGlyphSet()
        glyph_names: list[str] = []
        advances: list[float] = []
        for character in text:
            glyph_name = character_map.get(ord(character))
            if glyph_name is None:
                raise RuntimeError(
                    f"font {font_path} does not contain glyph U+{ord(character):04X} ({character!r})"
                )
            glyph_names.append(glyph_name)
            advances.append(float(getattr(glyph_set[glyph_name], "width", 0.0)))
        total_width = sum(advances) * scale
        cursor_x = float(to_decimal(center_x)) - total_width / 2
        baseline = float(to_decimal(baseline_y))
        glyph_geometries = []
        for glyph_name, advance in zip(glyph_names, advances):
            geometry = _glyph_geometry(font, glyph_name, cursor_x, baseline, scale)
            if not geometry.is_empty:
                glyph_geometries.append(geometry)
            cursor_x += advance * scale
        return unary_union(glyph_geometries) if glyph_geometries else GeometryCollection()
    finally:
        font.close()


def output_background_geometry(panel: Panel, element):
    """Return inverse output background geometry and the removed label glyph geometry."""

    background = element.raw.get("background", {})
    if not (element.raw.get("direction") == "output" and background.get("enabled")):
        raise ValueError(f"{element.id}: output background requested for non-output element")
    label = element.raw.get("label", {})
    if not label.get("text"):
        raise ValueError(f"{element.id}: output background requires a label")

    background_width = float(to_decimal(background["width_mm"]))
    background_height = float(to_decimal(background["height_mm"]))
    corner_radius = float(to_decimal(background["radius_mm"]))
    top_padding = float(to_decimal(background.get("top_padding_mm", "1.5000")))
    hole_clearance = float(to_decimal(background.get("hole_clearance_mm", "0.3500")))
    left = float(element.x_mm) - background_width / 2
    top = float(element.y_mm) - float(element.diameter_mm) / 2 - top_padding

    result = _rounded_rectangle(left, top, background_width, background_height, corner_radius)
    result = result.difference(
        Point(float(element.x_mm), float(element.y_mm)).buffer(
            float(element.diameter_mm) / 2 + hole_clearance,
            quad_segs=24,
        )
    )
    label_x, label_y = label_position(panel, element)
    glyphs = text_outline(
        panel,
        str(label["text"]),
        label_x,
        label_y,
        panel.style["label_size_mm"],
    )
    return result.difference(glyphs), glyphs


def simple_polygons(geometry) -> Iterable[Polygon]:
    """Decompose arbitrary polygon-with-holes geometry into KiCad-safe simple polygons."""

    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        source_polygons = [geometry]
    elif geometry.geom_type in {"MultiPolygon", "GeometryCollection"}:
        source_polygons = [
            item for item in geometry.geoms if item.geom_type == "Polygon" and not item.is_empty
        ]
    else:
        source_polygons = []

    simple: list[Polygon] = []
    for polygon in source_polygons:
        if not polygon.interiors:
            simple.append(polygon)
            continue
        for triangle in triangulate(polygon):
            if polygon.covers(triangle) and triangle.area > 1e-9:
                simple.append(triangle)
    return simple
