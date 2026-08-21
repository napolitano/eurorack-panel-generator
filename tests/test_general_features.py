"""Coverage and regression tests for generic panel features beyond the Drift fixture."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from eurorack_panelgen.alternatives import load_alternatives, resolve_alternative
from eurorack_panelgen.cli import DEFAULT_KICAD_STANDARD_VARIANT, build
from eurorack_panelgen.kicad import render_board
from eurorack_panelgen.model import load_panel
from eurorack_panelgen.vector import draw_dxf, draw_pdf, draw_svg

ROOT = Path(__file__).resolve().parents[1]
QUANTIZER = ROOT / "examples/FreeModular/Quantizer"
PERFORMER = ROOT / "examples/Westlicht/Performer"
DRIFT = ROOT / "examples/FreeModular/Drift"
TEST_FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def _with_test_font(source: Path, tmp_path: Path) -> Path:
    """Copy a panel YAML to a temporary directory and pin an available font file."""

    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    first_font = next(iter(data["fonts"].values()))
    first_font.update({"family": "DejaVu Sans", "style": "Book", "weight": 400, "kicad_face": "DejaVu Sans", "file": str(TEST_FONT)})
    target = tmp_path / source.name
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return target


def test_alternative_overrides_can_modify_add_and_remove(tmp_path: Path):
    """Resolve a real alternative into a fully independent validated panel."""

    base = load_panel(DRIFT / "panel.yaml")
    alternative = {
        "id": "alt",
        "name": "Alternate",
        "overrides": {
            "metadata": {"revision": "Alt"},
            "elements": {"speed": {"label": {"text": "Rate"}}},
        },
        "remove": {"elements": ["status_led"]},
        "add": {
            "artwork": [
                {
                    "id": "direction",
                    "type": "arrow",
                    "semantic": "primary",
                    "start": ["5.0000", "80.0000"],
                    "end": ["15.0000", "80.0000"],
                    "head": "both",
                }
            ]
        },
    }
    resolved = resolve_alternative(base, alternative)
    assert resolved.by_id("speed").raw["label"]["text"] == "Rate"
    assert all(element.id != "status_led" for element in resolved.elements)
    assert any(item["id"] == "direction" for item in resolved.artwork)


def test_alternative_file_and_build(tmp_path: Path):
    """Exercise the alternatives CLI path and output naming without manufacturing variants."""

    alternatives = load_alternatives(DRIFT / "alternatives.yaml")[:1]
    alt_file = tmp_path / "alternatives.yaml"
    alt_file.write_text(yaml.safe_dump({"schema": "eurorack-panel-alternatives/v1", "alternatives": alternatives}, sort_keys=False), encoding="utf-8")
    panel_file = _with_test_font(DRIFT / "panel.yaml", tmp_path)
    output = tmp_path / "out"
    build(panel_file, output, alternatives_path=alt_file)
    assert list(output.rglob("*.kicad_pcb"))


def test_quantizer_vector_outputs(tmp_path: Path):
    """Render static SVG/PDF/DXF outputs with extracted pictograms and ring artwork."""

    # Keep assets beside the copied YAML because SVG references are deliberately relative.
    target_dir = tmp_path / "quantizer"
    target_dir.mkdir()
    shutil.copytree(QUANTIZER / "assets", target_dir / "assets")
    panel_file = _with_test_font(QUANTIZER / "panel.yaml", target_dir)
    panel = load_panel(panel_file)
    draw_svg(panel, "", "", tmp_path / "quantizer.svg")
    draw_pdf(panel, "", "", tmp_path / "quantizer.pdf")
    draw_dxf(panel, tmp_path / "quantizer.dxf")
    assert (tmp_path / "quantizer.svg").stat().st_size > 1000
    assert (tmp_path / "quantizer.pdf").stat().st_size > 1000
    assert (tmp_path / "quantizer.dxf").stat().st_size > 1000


def test_performer_is_fully_declarative_and_mechanically_complete(tmp_path: Path):
    """Reconstruct Performer mechanics and labels without a monolithic silkscreen SVG."""

    target_dir = tmp_path / "performer"
    target_dir.mkdir()
    shutil.copytree(PERFORMER / "assets", target_dir / "assets")
    panel_file = _with_test_font(PERFORMER / "panel.yaml", target_dir)
    panel = load_panel(panel_file)

    assert len(panel.elements) == 104
    assert sum(element.shape == "rectangle" for element in panel.elements) == 8
    assert all(item.get("file") != "assets/performer-silkscreen.svg" for item in panel.artwork)
    assert {item.get("file") for item in panel.artwork if item.get("type") == "svg"} == {
        "assets/signal-in.svg",
        "assets/signal-out.svg",
    }

    board = tmp_path / "performer.kicad_pcb"
    render_board(panel, "", "", DEFAULT_KICAD_STANDARD_VARIANT, board)
    text = board.read_text(encoding="utf-8")
    assert text.count("np_thru_hole") == 96
    assert text.count("(gr_rect") >= 9  # panel outline plus eight rectangular cutouts
    for visible_label in (
        "MIDI IN",
        "CLK OUT",
        "GATE8",
        "CV8",
        "PLAY",
        "F5",
        "T8",
        "S16",
        "MONITOR",
    ):
        assert visible_label in text


def test_all_primitive_artwork_renderers(tmp_path: Path):
    """Exercise line, rectangle, circle, arrow, text and Bézier primitive paths."""

    data = yaml.safe_load((DRIFT / "panel.yaml").read_text(encoding="utf-8"))
    data["fonts"]["ubuntu_medium"].update({"family": "DejaVu Sans", "style": "Book", "weight": 400, "kicad_face": "DejaVu Sans", "file": str(TEST_FONT)})
    data["artwork"] = [
        {"id": "line", "type": "line", "semantic": "primary", "start": ["2", "75"], "end": ["18", "75"], "width_mm": "0.4", "style": "dashed"},
        {"id": "rect", "type": "rectangle", "semantic": "primary", "x_mm": "10", "y_mm": "80", "width_mm": "8", "height_mm": "4", "fill": True, "stroke": True, "stroke_width_mm": "0.3"},
        {"id": "circle", "type": "circle", "semantic": "primary", "x_mm": "10", "y_mm": "88", "diameter_mm": "5", "fill": False, "stroke": True, "stroke_width_mm": "0.3"},
        {"id": "arrow", "type": "arrow", "semantic": "primary", "start": ["2", "95"], "end": ["18", "95"], "width_mm": "0.4", "head": "both"},
        {"id": "text", "type": "text", "semantic": "primary", "text": "A", "x_mm": "10", "y_mm": "100", "size_mm": "2", "anchor": "center"},
        {"id": "curve", "type": "bezier", "semantic": "primary", "width_mm": "0.4", "style": "dotted", "points": [["2", "105"], ["6", "102"], ["14", "108"], ["18", "105"]]},
    ]
    panel_file = tmp_path / "primitives.yaml"
    panel_file.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    panel = load_panel(panel_file)
    render_board(panel, "", "", DEFAULT_KICAD_STANDARD_VARIANT, tmp_path / "primitives.kicad_pcb")
    draw_svg(panel, "", "", tmp_path / "primitives.svg")
    draw_pdf(panel, "", "", tmp_path / "primitives.pdf")
