"""Geometry helpers shared by primitive artwork renderers."""

from __future__ import annotations

from math import hypot
from typing import Any

from .model import to_decimal

Point2D = tuple[float, float]


def point(value: Any) -> Point2D:
    """Convert a two-item YAML coordinate into a floating-point millimeter point."""

    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("point must contain exactly two coordinates")
    return float(to_decimal(value[0])), float(to_decimal(value[1]))


def arrow_head(tip: Point2D, tail: Point2D, length_mm: float, width_mm: float) -> tuple[Point2D, ...]:
    """Return a triangular arrow head whose tip is ``tip`` and axis points away from ``tail``."""

    delta_x = tip[0] - tail[0]
    delta_y = tip[1] - tail[1]
    axis_length = hypot(delta_x, delta_y)
    if axis_length == 0:
        raise ValueError("arrow start and end must differ")
    unit_x = delta_x / axis_length
    unit_y = delta_y / axis_length
    base_x = tip[0] - unit_x * length_mm
    base_y = tip[1] - unit_y * length_mm
    perp_x = -unit_y * width_mm / 2.0
    perp_y = unit_x * width_mm / 2.0
    return (
        tip,
        (base_x + perp_x, base_y + perp_y),
        (base_x - perp_x, base_y - perp_y),
    )
