from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from pathlib import Path
from typing import Iterable

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import GeometryCollection, Point, Polygon, box
from shapely.ops import triangulate, unary_union

from .model import Panel, dec, label_position
from .fonts import resolve_font_file


class _FlattenPen(BasePen):
    """Flatten font contours into deterministic line segments in font units."""

    def __init__(self, glyph_set, curve_steps: int = 10):
        super().__init__(glyph_set)
        self.curve_steps = curve_steps
        self.contours: list[list[tuple[float, float]]] = []
        self._contour: list[tuple[float, float]] | None = None

    def _moveTo(self, p0):
        if self._contour:
            self.contours.append(self._contour)
        self._contour = [(float(p0[0]), float(p0[1]))]

    def _lineTo(self, p1):
        assert self._contour is not None
        self._contour.append((float(p1[0]), float(p1[1])))

    def _curveToOne(self, p1, p2, p3):
        assert self._contour is not None
        p0 = self._contour[-1]
        for i in range(1, self.curve_steps + 1):
            t = i / self.curve_steps
            mt = 1.0 - t
            x = mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0]
            y = mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]
            self._contour.append((float(x), float(y)))

    def _qCurveToOne(self, p1, p2):
        assert self._contour is not None
        p0 = self._contour[-1]
        for i in range(1, self.curve_steps + 1):
            t = i / self.curve_steps
            mt = 1.0 - t
            x = mt*mt*p0[0] + 2*mt*t*p1[0] + t*t*p2[0]
            y = mt*mt*p0[1] + 2*mt*t*p1[1] + t*t*p2[1]
            self._contour.append((float(x), float(y)))

    def _closePath(self):
        if self._contour:
            if self._contour[0] != self._contour[-1]:
                self._contour.append(self._contour[0])
            self.contours.append(self._contour)
        self._contour = None

    def _endPath(self):
        if self._contour:
            self.contours.append(self._contour)
        self._contour = None


def _rounded_rect(x0: float, y0: float, width: float, height: float, radius: float):
    x1, y1 = x0 + width, y0 + height
    r = max(0.0, min(radius, width/2, height/2))
    if r == 0:
        return box(x0, y0, x1, y1)
    core_h = box(x0 + r, y0, x1 - r, y1)
    core_v = box(x0, y0 + r, x1, y1 - r)
    corners = [
        Point(x0+r, y0+r).buffer(r, quad_segs=8),
        Point(x1-r, y0+r).buffer(r, quad_segs=8),
        Point(x1-r, y1-r).buffer(r, quad_segs=8),
        Point(x0+r, y1-r).buffer(r, quad_segs=8),
    ]
    return unary_union([core_h, core_v, *corners])


def _glyph_geometry(font: TTFont, glyph_name: str, x_offset: float, baseline_y: float, scale: float):
    glyph_set = font.getGlyphSet()
    pen = _FlattenPen(glyph_set)
    glyph_set[glyph_name].draw(pen)
    result = GeometryCollection()
    for contour in pen.contours:
        if len(contour) < 4:
            continue
        points = [(x_offset + x*scale, baseline_y - y*scale) for x, y in contour]
        poly = Polygon(points)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty:
            continue
        # TrueType/CFF contours use winding to encode holes. Symmetric difference
        # implements the even-odd fill rule without depending on contour direction.
        result = result.symmetric_difference(poly)
    return result


def text_outline(panel: Panel, text: str, center_x, baseline_y, size_mm):
    """Return filled text glyph geometry in the panel's top-left coordinate system."""
    font_path = resolve_font_file(panel)
    font = TTFont(str(font_path), lazy=False)
    try:
        units = float(font["head"].unitsPerEm)
        scale = float(dec(size_mm)) / units
        cmap = font.getBestCmap() or {}
        glyph_set = font.getGlyphSet()
        names: list[str] = []
        advances: list[float] = []
        for char in text:
            glyph_name = cmap.get(ord(char))
            if glyph_name is None:
                raise RuntimeError(f"font {font_path} does not contain glyph U+{ord(char):04X} ({char!r})")
            names.append(glyph_name)
            advances.append(float(getattr(glyph_set[glyph_name], "width", 0.0)))
        total = sum(advances) * scale
        cursor = float(dec(center_x)) - total/2
        baseline = float(dec(baseline_y))
        pieces = []
        for glyph_name, advance in zip(names, advances):
            geom = _glyph_geometry(font, glyph_name, cursor, baseline, scale)
            if not geom.is_empty:
                pieces.append(geom)
            cursor += advance * scale
        return unary_union(pieces) if pieces else GeometryCollection()
    finally:
        font.close()


def output_background_geometry(panel: Panel, element):
    bg = element.raw.get("background", {})
    if not (element.raw.get("direction") == "output" and bg.get("enabled")):
        raise ValueError(f"{element.id}: output background requested for non-output element")
    label = element.raw.get("label", {})
    if not label.get("text"):
        raise ValueError(f"{element.id}: output background requires a label")

    width = float(dec(bg["width_mm"]))
    height = float(dec(bg["height_mm"]))
    radius = float(dec(bg["radius_mm"]))
    top_padding = float(dec(bg.get("top_padding_mm", "1.5000")))
    hole_clearance = float(dec(bg.get("hole_clearance_mm", "0.3500")))
    x0 = float(element.x) - width/2
    y0 = float(element.y) - float(element.diameter)/2 - top_padding

    result = _rounded_rect(x0, y0, width, height, radius)
    result = result.difference(
        Point(float(element.x), float(element.y)).buffer(
            float(element.diameter)/2 + hole_clearance,
            quad_segs=24,
        )
    )
    lx, ly = label_position(panel, element)
    glyphs = text_outline(
        panel,
        str(label["text"]),
        lx,
        ly,
        panel.style["label_size_mm"],
    )
    return result.difference(glyphs), glyphs


def simple_polygons(geometry) -> Iterable[Polygon]:
    """Decompose arbitrary polygon-with-holes geometry into KiCad-safe simple polygons."""
    if geometry.is_empty:
        return []
    polys = []
    if geometry.geom_type == "Polygon":
        source = [geometry]
    elif geometry.geom_type in {"MultiPolygon", "GeometryCollection"}:
        source = [g for g in geometry.geoms if g.geom_type == "Polygon" and not g.is_empty]
    else:
        source = []

    for poly in source:
        if not poly.interiors:
            polys.append(poly)
            continue
        # Shapely triangulation uses all boundary vertices. Keep only triangles
        # completely covered by the source polygon so holes remain empty.
        for tri in triangulate(poly):
            if poly.covers(tri) and tri.area > 1e-9:
                polys.append(tri)
    return polys
