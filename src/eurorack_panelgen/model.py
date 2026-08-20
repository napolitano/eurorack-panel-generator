from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any
import yaml

D = Decimal

# Published Doepfer A-100 actual 3U panel widths. Values not in this table
# require an explicit width_mm so the generator never invents a production dimension.
EURORACK_3U_ACTUAL_WIDTHS_MM = {
    1: D("5.0000"),
    2: D("9.8000"),
    4: D("20.0000"),
    6: D("30.0000"),
    8: D("40.3000"),
    10: D("50.5000"),
    12: D("60.6000"),
    14: D("70.8000"),
    16: D("80.9000"),
    18: D("91.3000"),
    20: D("101.3000"),
    21: D("106.3000"),
    22: D("111.4000"),
    28: D("141.9000"),
    42: D("213.0000"),
}


def eurorack_3u_width(hp: int, explicit_width=None) -> Decimal:
    if explicit_width is not None:
        return dec(explicit_width)
    try:
        return EURORACK_3U_ACTUAL_WIDTHS_MM[hp]
    except KeyError as exc:
        raise ValueError(
            f"no published actual-width profile for {hp} HP in the current schema; specify panel.width_mm explicitly"
        ) from exc

def dec(v: Any) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(str(v))

@dataclass(frozen=True)
class Element:
    id: str
    type: str
    x: Decimal
    y: Decimal
    diameter: Decimal
    raw: dict[str, Any]

@dataclass(frozen=True)
class Panel:
    id: str
    name: str
    format: str
    hp: int
    width: Decimal
    height: Decimal
    thickness: Decimal
    fonts: dict[str, Any]
    style: dict[str, Any]
    elements: tuple[Element, ...]
    artwork: tuple[dict[str, Any], ...]
    raw: dict[str, Any]
    source_dir: Path

    def by_id(self, element_id: str) -> Element:
        return next(e for e in self.elements if e.id == element_id)


def load_yaml(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_panel(path: str | Path) -> Panel:
    raw = load_yaml(path)
    if raw.get("schema") != "eurorack-panel/v1":
        raise ValueError("unsupported panel schema")
    p = raw["panel"]
    elements = []
    for item in raw.get("elements", []):
        elements.append(Element(
            id=str(item["id"]), type=str(item["type"]),
            x=dec(item["x_mm"]), y=dec(item["y_mm"]),
            diameter=dec(item["diameter_mm"]), raw=item,
        ))
    panel = Panel(
        id=str(p["id"]), name=str(p["name"]), format=str(p["format"]), hp=int(p["hp"]),
        width=eurorack_3u_width(int(p["hp"]), p.get("width_mm")), height=dec(p["height_mm"]), thickness=dec(p["thickness_mm"]),
        fonts=raw.get("fonts", {}), style=raw.get("style", {}),
        elements=tuple(elements), artwork=tuple(raw.get("artwork", [])), raw=raw,
        source_dir=Path(path).resolve().parent,
    )
    validate_panel(panel)
    return panel


def validate_panel(panel: Panel) -> None:
    if panel.format != "eurorack-3u":
        raise ValueError("the current schema supports eurorack-3u only")
    if panel.height != D("128.5000"):
        raise ValueError("eurorack-3u panel height must be 128.5000 mm")
    if not (1 <= panel.hp <= 84):
        raise ValueError("hp out of supported range")
    if panel.width <= 0 or panel.thickness <= 0:
        raise ValueError("panel dimensions must be positive")
    font_id = panel.style.get("font_id", "default")
    if font_id not in panel.fonts:
        raise ValueError(f"unknown style.font_id {font_id!r}")
    font = panel.fonts[font_id]
    if not font.get("family") and not font.get("kicad_face"):
        raise ValueError(f"font {font_id!r}: family or kicad_face is required")
    ids = [e.id for e in panel.elements]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate element id")
    for e in panel.elements:
        if e.diameter <= 0:
            raise ValueError(f"{e.id}: diameter must be positive")
        r = e.diameter / 2
        if e.x-r < 0 or e.x+r > panel.width or e.y-r < 0 or e.y+r > panel.height:
            raise ValueError(f"{e.id}: opening exceeds panel boundary")
        if e.type == "jack":
            direction = e.raw.get("direction")
            if direction not in {"input", "output"}:
                raise ValueError(f"{e.id}: jack direction must be input/output")
            background = e.raw.get("background", {})
            if direction == "input" and background.get("enabled"):
                raise ValueError(f"{e.id}: input jack must not use output background")
            if background.get("enabled"):
                label = e.raw.get("label", {})
                if not label.get("text"):
                    raise ValueError(f"{e.id}: output background requires label text")
                for key in ("width_mm", "height_mm", "radius_mm"):
                    if key not in background or dec(background[key]) <= 0:
                        raise ValueError(f"{e.id}: output background {key} must be positive")
                if dec(background.get("top_padding_mm", "1.5000")) < 0:
                    raise ValueError(f"{e.id}: output background top_padding_mm must not be negative")
                if dec(background.get("hole_clearance_mm", "0.3500")) < 0:
                    raise ValueError(f"{e.id}: output background hole_clearance_mm must not be negative")
                bw, bh = dec(background["width_mm"]), dec(background["height_mm"])
                if dec(background["radius_mm"]) > min(bw, bh) / 2:
                    raise ValueError(f"{e.id}: output background radius exceeds half its size")
                top = e.y - e.diameter/2 - dec(background.get("top_padding_mm", "1.5000"))
                left = e.x - bw/2
                if left < 0 or left+bw > panel.width or top < 0 or top+bh > panel.height:
                    raise ValueError(f"{e.id}: output background exceeds panel boundary")
    # Mechanical collision check.
    for i, a in enumerate(panel.elements):
        for b in panel.elements[i+1:]:
            dx, dy = a.x-b.x, a.y-b.y
            if dx*dx + dy*dy < ((a.diameter+b.diameter)/2) ** 2:
                raise ValueError(f"mechanical openings overlap: {a.id}, {b.id}")


def label_position(panel: Panel, element: Element) -> tuple[Decimal, Decimal]:
    """Resolve a label anchor from Eurorack element semantics.

    Explicit x/y offsets remain an escape hatch, but the normal path derives
    clearance from the visible knob cap or jack opening so labels do not sit
    underneath hardware.
    """
    label = element.raw.get("label") or {}
    placement = str(label.get("placement", "below"))
    if placement == "custom":
        return dec(label["x_mm"]), dec(label["y_mm"])

    if "offset_mm" in label:
        distance = abs(dec(label["offset_mm"]))
    elif element.type in {"potentiometer", "encoder"}:
        visible_diameter = dec(element.raw.get("cap_diameter_mm", element.diameter))
        key = "potentiometer_label_baseline_gap_mm" if element.type == "potentiometer" else "encoder_label_baseline_gap_mm"
        distance = visible_diameter / 2 + dec(panel.style.get(key, "4.3500"))
    elif element.type == "jack":
        distance = element.diameter / 2 + dec(panel.style.get("jack_label_baseline_gap_mm", "4.8500"))
    else:
        distance = element.diameter / 2 + dec(panel.style.get("generic_label_baseline_gap_mm", "2.0000"))

    x, y = element.x, element.y
    if placement == "below":
        return x, y + distance
    if placement == "above":
        return x, y - distance
    if placement == "left":
        return x - distance, y
    if placement == "right":
        return x + distance, y
    raise ValueError(f"{element.id}: unsupported label placement {placement!r}")
