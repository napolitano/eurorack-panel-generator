"""Load portable external SVG artwork into panel-coordinate geometry."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
from shapely import affinity
from shapely.geometry import GeometryCollection, Polygon
from shapely.ops import unary_union

from .model import Panel, to_decimal

_LENGTH_RE = re.compile(r"^\s*([-+0-9.eE]+)\s*(mm)?\s*$")


class _SvgFlattenPen(BasePen):
    """Flatten SVG path commands into closed contours in source SVG units."""

    def __init__(self, curve_steps: int = 16):
        """Initialize a path collector with deterministic curve subdivision."""

        super().__init__(None)
        self.curve_steps = curve_steps
        self.contours: list[list[tuple[float, float]]] = []
        self._active_contour: list[tuple[float, float]] | None = None

    def _moveTo(self, point):
        """Start one contour."""

        if self._active_contour:
            self.contours.append(self._active_contour)
        self._active_contour = [(float(point[0]), float(point[1]))]

    def _lineTo(self, point):
        """Append one line endpoint."""

        assert self._active_contour is not None
        self._active_contour.append((float(point[0]), float(point[1])))

    def _curveToOne(self, control_1, control_2, end):
        """Flatten one cubic Bézier segment."""

        assert self._active_contour is not None
        start = self._active_contour[-1]
        for step_index in range(1, self.curve_steps + 1):
            position = step_index / self.curve_steps
            inverse = 1.0 - position
            self._active_contour.append(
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

    def _qCurveToOne(self, control, end):
        """Flatten one quadratic Bézier segment."""

        assert self._active_contour is not None
        start = self._active_contour[-1]
        for step_index in range(1, self.curve_steps + 1):
            position = step_index / self.curve_steps
            inverse = 1.0 - position
            self._active_contour.append(
                (
                    inverse * inverse * start[0]
                    + 2 * inverse * position * control[0]
                    + position * position * end[0],
                    inverse * inverse * start[1]
                    + 2 * inverse * position * control[1]
                    + position * position * end[1],
                )
            )

    def _closePath(self):
        """Close and store the current contour."""

        if self._active_contour:
            if self._active_contour[0] != self._active_contour[-1]:
                self._active_contour.append(self._active_contour[0])
            self.contours.append(self._active_contour)
        self._active_contour = None

    def _endPath(self):
        """Store one open contour and reset the collector."""

        if self._active_contour:
            self.contours.append(self._active_contour)
        self._active_contour = None


def _filled_contours(contours: list[list[tuple[float, float]]]):
    """Convert SVG non-zero-style nested contours into filled geometry."""

    polygons: list[Polygon] = []
    for contour in contours:
        if len(contour) < 4:
            continue
        polygon = Polygon(contour)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if polygon.is_empty:
            continue
        if polygon.geom_type == "Polygon":
            polygons.append(polygon)
        elif polygon.geom_type == "MultiPolygon":
            polygons.extend(item for item in polygon.geoms if not item.is_empty)
    if not polygons:
        return GeometryCollection()

    additive: list[Polygon] = []
    subtractive: list[Polygon] = []
    for index, polygon in enumerate(polygons):
        probe = polygon.representative_point()
        nesting_depth = sum(
            1
            for other_index, other in enumerate(polygons)
            if other_index != index and other.contains(probe) and other.area > polygon.area
        )
        (additive if nesting_depth % 2 == 0 else subtractive).append(polygon)

    geometry = unary_union(additive)
    if subtractive:
        geometry = geometry.difference(unary_union(subtractive))
    return geometry.buffer(0)


def _parse_length_mm(value: str | None) -> float | None:
    """Parse a unitless/mm SVG length used by portable panel assets."""

    if value is None:
        return None
    match = _LENGTH_RE.match(value)
    if not match:
        return None
    return float(match.group(1))


def _svg_viewbox(root: ET.Element) -> tuple[float, float, float, float]:
    """Return the SVG viewBox, falling back to explicit mm width and height."""

    view_box = root.get("viewBox")
    if view_box:
        values = [float(item) for item in re.split(r"[\s,]+", view_box.strip()) if item]
        if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
            raise ValueError("SVG viewBox must contain four values with positive width/height")
        return values[0], values[1], values[2], values[3]
    width = _parse_length_mm(root.get("width"))
    height = _parse_length_mm(root.get("height"))
    if width is None or height is None or width <= 0 or height <= 0:
        raise ValueError("SVG artwork requires a viewBox or explicit mm width and height")
    return 0.0, 0.0, width, height


def resolve_svg_asset_path(panel: Panel, artwork: dict) -> Path:
    """Resolve a relative SVG reference while preventing escape from the panel directory."""

    relative_path = Path(str(artwork["file"]))
    if relative_path.is_absolute():
        raise ValueError(f"{artwork['id']}: SVG asset path must be relative")
    root = panel.source_dir.resolve()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError(f"{artwork['id']}: SVG asset path escapes the panel source directory")
    if candidate.suffix.lower() != ".svg":
        raise ValueError(f"{artwork['id']}: SVG asset must use the .svg extension")
    if not candidate.is_file():
        raise ValueError(f"{artwork['id']}: SVG asset does not exist: {relative_path}")
    return candidate


def svg_asset_geometry(panel: Panel, artwork: dict):
    """Return filled geometry from a path-only external SVG positioned on the panel."""

    asset_path = resolve_svg_asset_path(panel, artwork)
    root = ET.parse(asset_path).getroot()
    min_x, min_y, source_width, source_height = _svg_viewbox(root)
    target_width = float(to_decimal(artwork["width_mm"]))
    target_height = float(to_decimal(artwork["height_mm"]))
    target_x = float(to_decimal(artwork["x_mm"]))
    target_y = float(to_decimal(artwork["y_mm"]))
    anchor = str(artwork.get("anchor", "top-left"))
    if anchor == "center":
        target_x -= target_width / 2
        target_y -= target_height / 2

    path_geometries = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "path":
            continue
        fill = element.get("fill", "black").strip().lower()
        style = element.get("style", "").replace(" ", "").lower()
        if fill == "none" or "fill:none" in style:
            continue
        path_data = element.get("d")
        if not path_data:
            continue
        pen = _SvgFlattenPen()
        parse_path(path_data, pen)
        geometry = _filled_contours(pen.contours)
        if not geometry.is_empty:
            path_geometries.append(geometry)
    if not path_geometries:
        raise ValueError(f"{artwork['id']}: SVG contains no filled path geometry")

    geometry = unary_union(path_geometries)
    geometry = affinity.translate(geometry, xoff=-min_x, yoff=-min_y)
    geometry = affinity.scale(
        geometry,
        xfact=target_width / source_width,
        yfact=target_height / source_height,
        origin=(0, 0),
    )
    return affinity.translate(geometry, xoff=target_x, yoff=target_y).buffer(0)
