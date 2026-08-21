"""Geometry generation for visual control-to-jack connections."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from math import hypot, pi, sin

from .model import Element, Panel, to_decimal

Point2D = tuple[float, float]


@dataclass(frozen=True)
class ConnectionGeometry:
    """Resolved connection style and sampled path geometry."""

    id: str
    jack: Element
    control: Element
    path_type: str
    line_style: str
    width_mm: float
    semantic: str
    points: tuple[Point2D, ...]


def _cubic_bezier_point(
    start: Point2D,
    control_1: Point2D,
    control_2: Point2D,
    end: Point2D,
    position: float,
) -> Point2D:
    """Evaluate one cubic Bézier point."""

    inverse = 1.0 - position
    start_weight = inverse**3
    control_1_weight = 3.0 * inverse * inverse * position
    control_2_weight = 3.0 * inverse * position * position
    end_weight = position**3
    return (
        start_weight * start[0]
        + control_1_weight * control_1[0]
        + control_2_weight * control_2[0]
        + end_weight * end[0],
        start_weight * start[1]
        + control_1_weight * control_1[1]
        + control_2_weight * control_2[1]
        + end_weight * end[1],
    )


def _vector(value: object, fallback: Point2D) -> Point2D:
    """Parse a two-value millimeter vector from YAML."""

    if value is None:
        return fallback
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("connection handle vectors must contain exactly two values")
    return float(to_decimal(value[0])), float(to_decimal(value[1]))


def _bezier_path(control: Element, jack: Element, connection: dict) -> tuple[Point2D, ...]:
    """Sample a cubic Bézier route from a control center to a jack center."""

    start = (float(control.x_mm), float(control.y_mm))
    end = (float(jack.x_mm), float(jack.y_mm))
    vertical_distance = end[1] - start[1]
    horizontal_distance = end[0] - start[0]
    default_start_handle = (horizontal_distance * 0.35, vertical_distance * 0.30)
    default_end_handle = (-horizontal_distance * 0.10, -vertical_distance * 0.45)
    bezier_settings = connection.get("bezier", {})
    start_handle = _vector(bezier_settings.get("control_handle_mm"), default_start_handle)
    end_handle = _vector(bezier_settings.get("jack_handle_mm"), default_end_handle)
    control_1 = (start[0] + start_handle[0], start[1] + start_handle[1])
    control_2 = (end[0] + end_handle[0], end[1] + end_handle[1])
    segment_count = int(bezier_settings.get("segments", 48))
    if segment_count < 4:
        raise ValueError("connection.bezier.segments must be at least 4")
    return tuple(
        _cubic_bezier_point(start, control_1, control_2, end, index / segment_count)
        for index in range(segment_count + 1)
    )


def _quadratic_corner(
    before: Point2D,
    corner: Point2D,
    after: Point2D,
    radius: float,
    samples: int = 6,
) -> list[Point2D]:
    """Return a quadratic rounded corner clipped to the adjacent line lengths."""

    incoming_x = before[0] - corner[0]
    incoming_y = before[1] - corner[1]
    outgoing_x = after[0] - corner[0]
    outgoing_y = after[1] - corner[1]
    incoming_length = hypot(incoming_x, incoming_y)
    outgoing_length = hypot(outgoing_x, outgoing_y)
    if incoming_length == 0 or outgoing_length == 0 or radius <= 0:
        return [corner]

    effective_radius = min(radius, incoming_length / 2, outgoing_length / 2)
    incoming_unit = (incoming_x / incoming_length, incoming_y / incoming_length)
    outgoing_unit = (outgoing_x / outgoing_length, outgoing_y / outgoing_length)
    start = (
        corner[0] + incoming_unit[0] * effective_radius,
        corner[1] + incoming_unit[1] * effective_radius,
    )
    end = (
        corner[0] + outgoing_unit[0] * effective_radius,
        corner[1] + outgoing_unit[1] * effective_radius,
    )
    points: list[Point2D] = []
    for index in range(samples + 1):
        position = index / samples
        inverse = 1.0 - position
        points.append(
            (
                inverse * inverse * start[0]
                + 2 * inverse * position * corner[0]
                + position * position * end[0],
                inverse * inverse * start[1]
                + 2 * inverse * position * corner[1]
                + position * position * end[1],
            )
        )
    return points


def _rounded_path(control: Element, jack: Element, connection: dict) -> tuple[Point2D, ...]:
    """Create an orthogonal route with rounded corners."""

    start = (float(control.x_mm), float(control.y_mm))
    end = (float(jack.x_mm), float(jack.y_mm))
    corner_radius = float(to_decimal(connection.get("corner_radius_mm", "2.0000")))
    # Route vertically first and perform the rounded turn on the target object's Y level.
    # This keeps the visual bend associated with the connector rather than floating mid-panel.
    skeleton = [start, (start[0], end[1]), end]

    result: list[Point2D] = [start]
    for index in range(1, len(skeleton) - 1):
        corner_points = _quadratic_corner(
            skeleton[index - 1],
            skeleton[index],
            skeleton[index + 1],
            corner_radius,
        )
        if corner_points:
            if result[-1] != corner_points[0]:
                result.append(corner_points[0])
            result.extend(corner_points[1:])
    if result[-1] != end:
        result.append(end)
    return tuple(result)


def _wurly_path(control: Element, jack: Element, connection: dict) -> tuple[Point2D, ...]:
    """Create a sinusoidal thread-like route between a control and jack."""

    start = (float(control.x_mm), float(control.y_mm))
    end = (float(jack.x_mm), float(jack.y_mm))
    delta_x = end[0] - start[0]
    delta_y = end[1] - start[1]
    length = hypot(delta_x, delta_y)
    if length == 0:
        return (start, end)

    amplitude = float(to_decimal(connection.get("amplitude_mm", "1.2000")))
    waves = int(connection.get("waves", 5))
    sample_count = max(48, waves * 16)
    perpendicular = (-delta_y / length, delta_x / length)
    points: list[Point2D] = []
    for index in range(sample_count + 1):
        position = index / sample_count
        baseline_x = start[0] + delta_x * position
        baseline_y = start[1] + delta_y * position
        displacement = amplitude * sin(2.0 * pi * waves * position)
        points.append(
            (
                baseline_x + perpendicular[0] * displacement,
                baseline_y + perpendicular[1] * displacement,
            )
        )
    return tuple(points)


def resolve_connections(panel: Panel) -> tuple[ConnectionGeometry, ...]:
    """Resolve every jack ``connection`` block to deterministic path geometry."""

    resolved: list[ConnectionGeometry] = []
    for jack in panel.elements:
        connection = jack.raw.get("connection")
        if not connection:
            continue
        control = panel.by_id(str(connection["control"]))
        path_type = str(connection.get("path", "bezier")).lower()
        if path_type == "bezier":
            points = _bezier_path(control, jack, connection)
        elif path_type == "rounded":
            points = _rounded_path(control, jack, connection)
        elif path_type == "wurly":
            points = _wurly_path(control, jack, connection)
        else:  # validate_panel should have rejected this already.
            raise ValueError(f"unsupported connection path: {path_type}")
        resolved.append(
            ConnectionGeometry(
                id=f"{control.id}-to-{jack.id}",
                jack=jack,
                control=control,
                path_type=path_type,
                line_style=str(connection.get("style", "solid")).lower(),
                width_mm=float(
                    to_decimal(connection.get("width_mm", panel.style.get("link_width_mm", "0.6000")))
                ),
                semantic=str(connection.get("semantic", "accent")),
                points=points,
            )
        )
    return tuple(resolved)


def iter_segments(points: Iterable[Point2D]) -> Iterable[tuple[Point2D, Point2D]]:
    """Yield consecutive line segments from a sampled path."""

    point_list = list(points)
    return zip(point_list, point_list[1:], strict=False)


def svg_dash_array(line_style: str, width_mm: float) -> str | None:
    """Return an SVG dash-array for a supported semantic line style."""

    if line_style == "solid":
        return None
    if line_style == "dashed":
        return f"{4.0 * width_mm},{2.0 * width_mm}"
    if line_style == "dotted":
        return f"{0.25 * width_mm},{2.0 * width_mm}"
    raise ValueError(f"unsupported line style: {line_style}")


def reportlab_dash_pattern(line_style: str, width_mm: float) -> list[float] | None:
    """Return a ReportLab dash pattern in millimeters before unit conversion."""

    if line_style == "solid":
        return None
    if line_style == "dashed":
        return [4.0 * width_mm, 2.0 * width_mm]
    if line_style == "dotted":
        return [0.25 * width_mm, 2.0 * width_mm]
    raise ValueError(f"unsupported line style: {line_style}")
