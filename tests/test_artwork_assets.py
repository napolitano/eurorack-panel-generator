"""Regression tests for reusable artwork primitives and external SVG assets."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from eurorack_panelgen.cli import DEFAULT_KICAD_STANDARD_VARIANT
from eurorack_panelgen.kicad import render_board
from eurorack_panelgen.model import load_panel
from eurorack_panelgen.svg_assets import svg_asset_geometry

ROOT = Path(__file__).parents[1]
QUANTIZER = ROOT / "examples/FreeModular/Quantizer"


def _test_font() -> Path:
    """Return a deterministic installed font suitable for geometry tests."""

    result = subprocess.run(
        ["fc-match", "-f", "%{file}", "DejaVu Sans:style=Book"],
        check=True,
        capture_output=True,
        text=True,
    )
    path = Path(result.stdout.strip())
    assert path.is_file()
    return path


def _quantizer_with_test_font(tmp_path: Path):
    """Load the Quantizer example using an installed test font for inverse labels."""

    data = yaml.safe_load((QUANTIZER / "panel.yaml").read_text(encoding="utf-8"))
    data["fonts"]["ubuntu_medium"].update(
        {
            "family": "DejaVu Sans",
            "style": "Book",
            "weight": 400,
            "file": str(_test_font()),
        }
    )
    panel_path = tmp_path / "panel.yaml"
    panel_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    assets_target = tmp_path / "assets"
    assets_target.mkdir()
    for asset in (QUANTIZER / "assets").glob("*.svg"):
        (assets_target / asset.name).write_bytes(asset.read_bytes())
    return load_panel(panel_path)


def test_quantizer_example_contains_ring_and_external_svg_assets():
    """Keep legacy ring backgrounds/outlines and all extracted inline pictograms."""

    panel = load_panel(QUANTIZER / "panel.yaml")
    circles = [item for item in panel.artwork if item["type"] == "circle"]
    svg_assets = [item for item in panel.artwork if item["type"] == "svg"]

    assert len(circles) == 12
    assert sum(bool(item.get("fill")) for item in circles) == 5
    assert len(svg_assets) == 12  # Twelve extracted note pictograms; examples intentionally contain no logos.
    assert all((QUANTIZER / item["file"]).is_file() for item in svg_assets)


def test_quantizer_jack_labels_use_compact_override():
    """Prevent the Quantizer jack typography from reverting to the global label size."""

    panel = load_panel(QUANTIZER / "panel.yaml")
    jack_labels = [element.raw["label"] for element in panel.elements if element.type == "jack"]
    assert len(jack_labels) == 8
    assert {label["size_mm"] for label in jack_labels} == {"2.2000"}


def test_quantizer_control_and_channel_labels_use_intended_sizes():
    """Lock the compact menu-button and channel-heading typography used by the example."""

    panel = load_panel(QUANTIZER / "panel.yaml")
    assert panel.style["title_size_mm"] == "4.0000"

    button_labels = {
        element.id: element.raw["label"]["size_mm"]
        for element in panel.elements
        if element.id in {"shift", "load", "save"}
    }
    assert button_labels == {"shift": "2.0000", "load": "2.0000", "save": "2.0000"}

    channel_text = {
        item["id"]: item["size_mm"]
        for item in panel.artwork
        if item["id"] in {"channel-a-label", "channel-b-label"}
    }
    assert channel_text == {"channel-a-label": "2.7500", "channel-b-label": "2.7500"}


def test_svg_asset_geometry_preserves_requested_panel_placement():
    """Map an external SVG viewBox deterministically into the YAML placement rectangle."""

    panel = load_panel(QUANTIZER / "panel.yaml")
    icon = next(item for item in panel.artwork if item["id"] == "note-icon-01")
    geometry = svg_asset_geometry(panel, icon)

    assert not geometry.is_empty
    min_x, min_y, max_x, max_y = geometry.bounds
    # The source path is intentionally allowed to extend beyond its nominal 3x3 viewBox,
    # but its translation must remain anchored to the requested top-left placement.
    assert min_x >= float(icon["x_mm"]) - 0.6
    assert min_y >= float(icon["y_mm"]) - 0.2
    assert max_x <= float(icon["x_mm"]) + float(icon["width_mm"]) + 0.6
    assert max_y <= float(icon["y_mm"]) + float(icon["height_mm"]) + 0.2


def test_svg_reference_cannot_escape_panel_source_directory(tmp_path: Path):
    """Reject non-portable asset references that escape the panel project directory."""

    data = yaml.safe_load((QUANTIZER / "panel.yaml").read_text(encoding="utf-8"))
    svg_item = next(item for item in data["artwork"] if item["type"] == "svg")
    svg_item["file"] = "../outside.svg"
    (tmp_path.parent / "outside.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><path d="M0 0h1v1z"/></svg>',
        encoding="utf-8",
    )
    panel_path = tmp_path / "panel.yaml"
    panel_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    with pytest.raises(ValueError, match="escapes the panel source directory"):
        load_panel(panel_path)


def test_kicad_renderer_emits_svg_polygons_and_ring_circles(tmp_path: Path):
    """Ensure external filled SVGs and decorative circles reach the KiCad PCB output."""

    panel = _quantizer_with_test_font(tmp_path)
    board = tmp_path / "quantizer.kicad_pcb"
    render_board(panel, "", "", DEFAULT_KICAD_STANDARD_VARIANT, board)
    text = board.read_text(encoding="utf-8")

    assert text.count("(gr_poly") > 100
    assert text.count("(gr_circle") >= 12
    assert text.count("np_thru_hole") >= len(panel.elements)
    assert 'layer "F.SilkS"' in text
