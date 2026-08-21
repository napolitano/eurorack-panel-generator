from __future__ import annotations

import json
import re
import subprocess
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from eurorack_panelgen.cli import build
from eurorack_panelgen.generation import make_generation_metadata
from eurorack_panelgen.kicad import render_board, render_project
from eurorack_panelgen.model import load_panel, load_yaml

D = Decimal
ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples/FreeModular/Drift"

def _test_font() -> Path:
    result = subprocess.run(
        ["fc-match", "-f", "%{file}", "DejaVu Sans:style=Book"],
        check=True,
        capture_output=True,
        text=True,
    )
    path = Path(result.stdout.strip())
    assert path.is_file()
    return path


TEST_FONT = _test_font()

def _panel_yaml_with_test_font(tmp_path: Path) -> Path:
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["fonts"]["ubuntu_medium"].update({
        "family": "DejaVu Sans",
        "style": "Book",
        "weight": 400,
        "kicad_face": "Ubuntu",
        "file": str(TEST_FONT),
    })
    target = tmp_path / "panel-with-test-font.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    return target

def _panel_with_test_font(tmp_path: Path):
    return load_panel(_panel_yaml_with_test_font(tmp_path))



def _edge_geometry(text: str):
    rect = re.search(
        r'\(gr_rect\s+\(start\s+([-0-9.]+)\s+([-0-9.]+)\).*?'
        r'\(end\s+([-0-9.]+)\s+([-0-9.]+)\).*?\(layer "Edge.Cuts"\)',
        text,
        re.S,
    )
    assert rect
    circles = re.findall(
        r'\(gr_circle\s+\(center\s+([-0-9.]+)\s+([-0-9.]+)\)\s+'
        r'\(end\s+([-0-9.]+)\s+([-0-9.]+)\).*?\(layer "Edge.Cuts"\)',
        text,
        re.S,
    )
    return tuple(map(D, rect.groups())), [tuple(map(D, c)) for c in circles]


def test_alternative_registry_contains_28_drift_panels():
    data = load_yaml(EXAMPLE / "alternatives.yaml")
    alternatives = data["alternatives"]
    assert len(alternatives) == 28
    ids = [entry["id"] for entry in alternatives]
    assert len(set(ids)) == 28




def test_static_build_needs_only_panel_and_output_directory(tmp_path):
    panel_yaml = _panel_yaml_with_test_font(tmp_path)
    output = tmp_path / "static-panel"

    build(panel_yaml, output_directory=output)

    destination = output / "kicad/standard"
    boards = list(destination.glob("*.kicad_pcb"))
    projects = list(destination.glob("*.kicad_pro"))
    assert [path.name for path in boards] == ["drift-kicad-standard.kicad_pcb"]
    assert [path.name for path in projects] == ["drift-kicad-standard.kicad_pro"]

    board_text = boards[0].read_text(encoding="utf-8")
    assert '(title "Drift [kicad-standard]")' in board_text
    assert '(gr_text "Perlin"' not in board_text
    assert 'Bank:' not in board_text

    project_data = json.loads(projects[0].read_text(encoding="utf-8"))
    assert "BANK" not in project_data["text_variables"]
    assert "ALTERNATIVE" not in project_data["text_variables"]
    assert project_data["text_variables"]["VARIANT"] == "kicad-standard"

    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["alternative_count"] == 0
    assert manifest["variants"] == ["kicad-standard"]
    assert manifest["source"]["alternatives"] is None
    assert manifest["source"]["variants"] == "builtin:kicad-standard"


def test_algorithms_are_optional_but_can_use_builtin_standard_variant(tmp_path):
    algorithms = tmp_path / "alternatives.yaml"
    algorithms.write_text(
        "schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n",
        encoding="utf-8",
    )
    output = tmp_path / "algorithmic-default-variant"

    build(
        _panel_yaml_with_test_font(tmp_path),
        alternatives_path=algorithms,
        output_directory=output,
    )

    destination = output / "perlin/kicad/standard"
    assert (destination / "drift-perlin-kicad-standard.kicad_pcb").exists()
    assert (destination / "drift-perlin-kicad-standard.kicad_pro").exists()


def test_cli_static_build_does_not_require_algorithms_or_variants(tmp_path):
    from eurorack_panelgen.cli import main

    panel_yaml = _panel_yaml_with_test_font(tmp_path)
    output = tmp_path / "cli-static"
    main(
        [
            "build",
            "--panel",
            str(panel_yaml),
            "--output-dir",
            str(output),
        ]
    )

    assert (output / "kicad/standard/drift-kicad-standard.kicad_pcb").exists()

def test_rendered_board_reproduces_yaml_mechanics(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    out = tmp_path / "drift.kicad_pcb"
    render_board(panel, "classic", "Perlin", variant, out)
    board_text = out.read_text()
    assert '(generator_version "0.1.0.dev0")' in board_text
    rect, circles = _edge_geometry(board_text)
    origin_x = D(panel.raw["kicad"]["panel_origin"]["x_mm"])
    origin_y = D(panel.raw["kicad"]["panel_origin"]["y_mm"])
    assert rect == (origin_x, origin_y, origin_x + D("20"), origin_y + D("128.5"))
    assert "(grid_origin 20 20)" in board_text
    assert '(paper "A4")' in board_text
    assert '(title "Drift — Perlin [pcb-standard]")' in board_text
    assert '(rev "Unreleased")' in board_text
    assert '(company "Axel Napolitano")' in board_text
    assert '(comment 1 "Bank: classic")' in board_text
    assert '(comment 2 "Variant: pcb-standard")' in board_text
    assert board_text.count("np_thru_hole") == len(panel.elements) == 9
    for element in panel.elements:
        expected_at = f"(at {float(origin_x + element.x_mm):g} {float(origin_y + element.y_mm):g})"
        assert expected_at in board_text


def test_standard_and_enig_have_distinct_semantic_layers(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    standard = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    enig = load_yaml(EXAMPLE / "variants/pcb-enig.yaml")
    std = tmp_path / "std.kicad_pcb"
    eng = tmp_path / "enig.kicad_pcb"
    render_board(panel, "classic", "Perlin", standard, std)
    render_board(panel, "classic", "Perlin", enig, eng)
    std_text = std.read_text()
    eng_text = eng.read_text()

    # NPTH footprints live on F.Cu in both builds; compare artwork rather than footprint layers.
    assert '(gr_text "Drift"' in std_text
    assert '(gr_text "Drift"' in eng_text
    assert '(layer "F.Mask")' not in std_text
    assert '(layer "F.Mask")' in eng_text
    assert '(layer "F.SilkS")' in std_text
    assert '(layer "F.Cu")' in eng_text


def test_new_pcb_variant_is_discovered_without_code_change(tmp_path):
    variants = tmp_path / "variants"
    variants.mkdir()
    custom = {
        "id": "pcb-custom-enig",
        "kind": "pcb",
        "output_dir": "pcb/custom-enig",
        "artwork": {
            "primary": "F.SilkS",
            "accent": "F.Cu",
            "accent_mask_opening": "F.Mask",
        },
        "fabrication": {"surface_finish": "ENIG"},
    }
    (variants / "custom.yaml").write_text(yaml.safe_dump(custom, sort_keys=False))
    algorithms = tmp_path / "alternatives.yaml"
    algorithms.write_text("schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n")
    out = tmp_path / "generated"

    build(
        _panel_yaml_with_test_font(tmp_path),
        out,
        alternatives_path=algorithms,
        variants_directory=variants,
    )

    dest = out / "perlin/pcb/custom-enig"
    assert list(dest.glob("*.kicad_pcb"))
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["alternative_count"] == 1
    assert manifest["variants"] == ["pcb-custom-enig"]


def test_standard_label_placement_uses_visible_hardware_keepout():
    from eurorack_panelgen.model import label_position
    panel = load_panel(EXAMPLE / "panel.yaml")
    assert label_position(panel, panel.by_id("speed")) == (D("10.0000"), D("32.1200"))
    assert label_position(panel, panel.by_id("texture")) == (D("10.0000"), D("54.9800"))
    assert label_position(panel, panel.by_id("output")) == (D("15.0800"), D("112.4400"))
    assert panel.by_id("output").raw["label"]["size_mm"] == "3.0000"


def test_cut_svg_is_geometry_only_and_metal_dxf_uses_cartesian_y(tmp_path):
    import xml.etree.ElementTree as ET

    import ezdxf

    from eurorack_panelgen.vector import draw_dxf, draw_svg

    panel = load_panel(EXAMPLE / "panel.yaml")
    cut = tmp_path / "cut.svg"
    draw_svg(panel, "classic", "Perlin", cut, cut_only=True)
    tree = ET.parse(cut)
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    assert not root.findall(".//svg:text", ns)
    for node in root.findall(".//svg:rect", ns) + root.findall(".//svg:circle", ns):
        assert node.attrib.get("fill") == "none"

    dxf = tmp_path / "machining.dxf"
    draw_dxf(panel, dxf)
    doc = ezdxf.readfile(dxf)
    circles = list(doc.modelspace().query("CIRCLE[layer=='CUT']"))
    speed = next(c for c in circles if abs(c.dxf.center.x - 10.0) < 1e-9 and abs(c.dxf.radius - 3.65) < 1e-9)
    assert abs(speed.dxf.center.y - (128.5 - 20.62)) < 1e-9


def test_enig_copper_curves_respect_mechanical_edge_clearance(tmp_path):
    import math
    panel = _panel_with_test_font(tmp_path)
    enig = load_yaml(EXAMPLE / "variants/pcb-enig.yaml")
    out = tmp_path / "enig.kicad_pcb"
    render_board(panel, "classic", "Perlin", enig, out)
    text = out.read_text()
    lines = re.findall(
        r'\(gr_line\s+\(start\s+([-0-9.]+)\s+([-0-9.]+)\)\s+'
        r'\(end\s+([-0-9.]+)\s+([-0-9.]+)\).*?\(layer "F.Cu"\)',
        text,
        re.S,
    )
    assert lines
    clearance = float(panel.style["copper_edge_clearance_mm"])
    half_width = float(panel.style["link_width_mm"]) / 2

    def segment_distance(cx, cy, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 and dy == 0:
            return math.hypot(cx - x1, cy - y1)
        t = ((cx - x1) * dx + (cy - y1) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        px, py = x1 + t * dx, y1 + t * dy
        return math.hypot(cx - px, cy - py)

    origin_x = float(panel.raw["kicad"]["panel_origin"]["x_mm"])
    origin_y = float(panel.raw["kicad"]["panel_origin"]["y_mm"])
    for vals in lines:
        x1, y1, x2, y2 = map(float, vals)
        for e in panel.elements:
            required = float(e.diameter_mm) / 2 + clearance + half_width
            assert segment_distance(
                float(e.x_mm) + origin_x,
                float(e.y_mm) + origin_y,
                x1,
                y1,
                x2,
                y2,
            ) >= required - 0.0002


def test_4hp_width_is_derived_from_published_3u_profile():
    panel = load_panel(EXAMPLE / "panel.yaml")
    assert panel.hp == 4
    assert panel.width_mm == D("20.0000")


def test_kicad_sheet_origin_and_grid_origin_are_configurable(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["kicad"]["panel_origin"] = {"x_mm": "30.0000", "y_mm": "25.0000"}
    data["kicad"]["paper"] = "A3"
    data["fonts"]["ubuntu_medium"].update({
        "family": "DejaVu Sans",
        "style": "Book",
        "weight": 400,
        "file": str(TEST_FONT),
    })
    target = tmp_path / "panel.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    panel = load_panel(target)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    board = tmp_path / "placed.kicad_pcb"
    render_board(panel, "classic", "Perlin", variant, board)
    text = board.read_text()
    assert '(paper "A3")' in text
    assert '(grid_origin 30 25)' in text
    rect, _ = _edge_geometry(text)
    assert rect == (D("30"), D("25"), D("50"), D("153.5"))


def test_kicad_explicit_sheet_rejects_panel_that_does_not_fit(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["panel"]["hp"] = 84
    data["panel"]["width_mm"] = "426.0000"
    data["kicad"]["paper"] = "A4"
    target = tmp_path / "too-wide.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    panel = load_panel(target)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    with pytest.raises(ValueError, match="does not fit on requested KiCad A4 sheet"):
        render_board(panel, "classic", "Perlin", variant, tmp_path / "too-wide.kicad_pcb")


def test_unprofiled_hp_requires_explicit_width(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["panel"]["hp"] = 25
    target = tmp_path / "panel.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="specify panel.width_mm explicitly"):
        load_panel(target)
    data["panel"]["width_mm"] = "126.7000"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    assert load_panel(target).width_mm == D("126.7000")


def test_user_selected_output_dir_preserves_unmanaged_files(tmp_path):
    output = tmp_path / "host" / "artifacts" / "frontpanels"
    output.mkdir(parents=True)
    sentinel = output / "owned-by-host.txt"
    sentinel.write_text("keep me\n")

    algorithms = tmp_path / "alternatives.yaml"
    algorithms.write_text("schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n")
    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "overlay.yaml").write_text(
        "id: overlay-test\nkind: overlay\noutput_dir: overlay\noutputs: [print_svg]\n"
    )

    build(
        EXAMPLE / "panel.yaml",
        output,
        alternatives_path=algorithms,
        variants_directory=variants,
    )
    assert sentinel.read_text() == "keep me\n"
    assert (output / "perlin/overlay/print-1to1.svg").exists()

    # Reusing the same filenames without --force is rejected before anything is overwritten.
    with pytest.raises(FileExistsError, match="output file already exists"):
        build(
        EXAMPLE / "panel.yaml",
        output,
        alternatives_path=algorithms,
        variants_directory=variants,
    )

    # --force replaces only panelgen-managed outputs and still preserves host content.
    build(
        EXAMPLE / "panel.yaml",
        output,
        alternatives_path=algorithms,
        variants_directory=variants,
        force=True,
    )
    assert sentinel.read_text() == "keep me\n"
    assert (output / ".eurorack-panelgen-managed.json").exists()


def test_cli_works_from_host_repository_with_submodule_style_paths(tmp_path, monkeypatch):
    from eurorack_panelgen.cli import main

    host = tmp_path / "host-repository"
    config = host / "frontpanel"
    config.mkdir(parents=True)
    (config / "panel.yaml").write_text((EXAMPLE / "panel.yaml").read_text())
    (config / "alternatives.yaml").write_text(
        "schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n"
    )
    variants = config / "variants"
    variants.mkdir()
    (variants / "overlay.yaml").write_text(
        "id: overlay-test\nkind: overlay\noutput_dir: overlay\noutputs: [print_svg]\n"
    )
    monkeypatch.chdir(host)

    main([
        "build",
        "--panel", "frontpanel/panel.yaml",
        "--alternatives", "frontpanel/alternatives.yaml",
        "--variants", "frontpanel/variants",
        "--output-dir", "dist/frontpanels",
    ])

    assert (host / "dist/frontpanels/perlin/overlay/print-1to1.svg").exists()




def test_kicad_project_is_generated_from_scratch(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    project = tmp_path / "fresh.kicad_pro"
    metadata = make_generation_metadata(EXAMPLE / "panel.yaml")
    render_project(panel, "classic", "Perlin", variant, project, metadata)
    data = json.loads(project.read_text())
    assert data["meta"] == {"filename": "fresh.kicad_pro", "version": 1}
    assert data["board"]["design_settings"]["defaults"] == {}
    assert data["text_variables"]["PANEL_NAME"] == "Drift"
    assert data["text_variables"]["BANK"] == "classic"
    assert data["text_variables"]["ALGORITHM"] == "Perlin"
    assert data["text_variables"]["VARIANT"] == "pcb-standard"
    assert data["text_variables"]["REVISION"] == "Unreleased"
    assert "reference" not in project.read_text().lower()


def test_full_pcb_build_writes_fresh_project_without_reference_input(tmp_path):
    algorithms = tmp_path / "alternatives.yaml"
    algorithms.write_text("schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n")
    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "standard.yaml").write_text((EXAMPLE / "variants/pcb-standard.yaml").read_text())
    out = tmp_path / "generated"
    build(
        _panel_yaml_with_test_font(tmp_path),
        out,
        alternatives_path=algorithms,
        variants_directory=variants,
    )
    pcb_dir = out / "perlin/pcb/standard"
    projects = list(pcb_dir.glob("*.kicad_pro"))
    boards = list(pcb_dir.glob("*.kicad_pcb"))
    assert len(projects) == 1
    assert len(boards) == 1
    manifest = json.loads((out / "manifest.json").read_text())
    assert "reference_project" not in manifest["source"]

def test_drift_identity_uses_original_title_zone_bottom_algorithm_and_ubuntu(tmp_path):
    import xml.etree.ElementTree as ET

    from eurorack_panelgen.fonts import font_spec
    from eurorack_panelgen.vector import draw_svg

    panel = load_panel(EXAMPLE / "panel.yaml")
    spec = font_spec(panel)
    assert spec.family == "Ubuntu"
    assert spec.style == "Medium"
    assert spec.weight == 500
    assert spec.kicad_face == "Ubuntu"
    assert panel.style["title_size_mm"] == "4.6000"
    assert panel.raw["identity"]["module"] == {
        "x_mm": "10.0000", "y_mm": "10.0000", "anchor": "baseline"
    }
    assert panel.raw["identity"]["alternative"] == {
        "x_mm": "10.0000", "y_mm": "121.0000", "anchor": "baseline"
    }

    svg = tmp_path / "drift.svg"
    draw_svg(panel, "classic", "Perlin", svg)
    root = ET.parse(svg).getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    texts = {node.text: node for node in root.findall(".//svg:text", ns)}
    assert texts["Drift"].attrib["x"] == "10.0"
    assert texts["Drift"].attrib["y"] == "10.0"
    assert texts["Drift"].attrib["font-family"] == "Ubuntu"
    assert texts["Drift"].attrib["font-weight"] == "500"
    assert texts["Perlin"].attrib["x"] == "10.0"
    assert texts["Perlin"].attrib["y"] == "121.0"
    assert texts["Perlin"].attrib["font-family"] == "Ubuntu"


def test_output_background_is_true_negative_geometry(tmp_path):
    from shapely.geometry import Point

    from eurorack_panelgen.negative import output_background_geometry

    panel = _panel_with_test_font(tmp_path)
    output = panel.by_id("output")
    geometry, glyphs = output_background_geometry(panel, output)

    assert geometry.area > 0
    assert glyphs.area > 0
    assert geometry.intersection(glyphs).area < 1e-9
    assert not geometry.covers(Point(float(output.x_mm), float(output.y_mm)))
    bg = output.raw["background"]
    assert bg["top_padding_mm"] == "1.5000"
    assert bg["hole_clearance_mm"] == "0.3500"


def test_inverse_output_polygon_decomposition_preserves_negative_glyph_boundaries(tmp_path):
    """Ensure KiCad polygon decomposition does not create Delaunay gaps around glyph holes."""

    from shapely.ops import unary_union

    from eurorack_panelgen.negative import output_background_geometry, simple_polygons

    panel = _panel_with_test_font(tmp_path)
    output = panel.by_id("output")
    background_geometry, _ = output_background_geometry(panel, output)

    decomposed_geometry = unary_union(list(simple_polygons(background_geometry)))

    assert background_geometry.symmetric_difference(decomposed_geometry).area < 1e-9


def test_output_background_replaces_positive_out_text_on_both_pcb_variants(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    for variant_name in ("pcb-standard.yaml", "pcb-enig.yaml"):
        variant = load_yaml(EXAMPLE / "variants" / variant_name)
        out = tmp_path / variant_name.replace(".yaml", ".kicad_pcb")
        render_board(panel, "classic", "Perlin", variant, out)
        text = out.read_text()
        assert '(gr_text "Out"' not in text
        assert text.count("(gr_poly") > 0
        # Current Drift variants intentionally keep the inverse output block in white silk.
        poly_layers = re.findall(r'\(gr_poly.*?\(layer "([^"]+)"\)', text, re.S)
        assert poly_layers
        assert set(poly_layers) == {"F.SilkS"}


def test_generated_kicad_uses_ubuntu_and_zero_enig_halo(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    enig = load_yaml(EXAMPLE / "variants/pcb-enig.yaml")
    out = tmp_path / "enig.kicad_pcb"
    render_board(panel, "classic", "Perlin", enig, out)
    text = out.read_text()

    assert '(face "Ubuntu")' in text
    assert '(gr_text "Drift"' in text
    assert '(gr_text "Perlin"' in text
    assert panel.style["enig_mask_expansion_mm"] == "0.0000"

    # With zero design expansion, matching copper/mask text strokes have the same width.
    def text_thickness(name):
        m = re.search(
            rf'\(gr_text "{name}".*?\(thickness\s+([-0-9.]+)\).*?\(layer "(F\\.Cu|F\\.Mask)"\)',
            text,
            re.S,
        )
        assert m, name
        return D(m.group(1))

    # Layer appears before effects in KiCad syntax, so compare by extracting complete objects.
    def object_thickness(label, layer):
        pattern = rf'\(gr_text "{label}".*?\(layer "{re.escape(layer)}"\).*?\(thickness\s+([-0-9.]+)\)'
        m = re.search(pattern, text, re.S)
        assert m, (label, layer)
        return D(m.group(1))

    assert object_thickness("Drift", "F.Cu") == object_thickness("Drift", "F.Mask")
    assert object_thickness("Perlin", "F.Cu") == object_thickness("Perlin", "F.Mask")

    copper_widths = re.findall(
        r'\(gr_line.*?\(width\s+([-0-9.]+)\).*?\(layer "F\.Cu"\)', text, re.S
    )
    mask_widths = re.findall(
        r'\(gr_line.*?\(width\s+([-0-9.]+)\).*?\(layer "F\.Mask"\)', text, re.S
    )
    assert copper_widths and mask_widths
    assert set(copper_widths) == set(mask_widths)


def test_drift_yaml_matches_committed_mechanical_fixture():
    fixture = json.loads((ROOT / "tests/fixtures/drift-mechanics.json").read_text())
    panel = load_panel(EXAMPLE / "panel.yaml")
    assert panel.width_mm == D(fixture["panel"]["width_mm"])
    assert panel.height_mm == D(fixture["panel"]["height_mm"])
    assert panel.thickness_mm == D(fixture["panel"]["thickness_mm"])
    expected = {
        row["id"]: (D(row["x_mm"]), D(row["y_mm"]), D(row["diameter_mm"]))
        for row in fixture["elements"]
    }
    actual = {e.id: (e.x_mm, e.y_mm, e.diameter_mm) for e in panel.elements}
    assert actual == expected


def test_pdf_and_artwork_svg_render_with_explicit_font_file(tmp_path):
    import xml.etree.ElementTree as ET

    from eurorack_panelgen.vector import draw_pdf, draw_svg

    panel = _panel_with_test_font(tmp_path)
    pdf = tmp_path / "print.pdf"
    artwork = tmp_path / "artwork.svg"

    draw_pdf(panel, "classic", "Perlin", pdf)
    draw_svg(panel, "classic", "Perlin", artwork, artwork_only=True)

    assert pdf.read_bytes().startswith(b"%PDF")
    assert pdf.stat().st_size > 1000

    root = ET.parse(artwork).getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    assert root.findall(".//svg:text", ns)
    circles = root.findall(".//svg:circle", ns)
    # Artwork-only output omits mechanical contours; the one remaining circle is
    # the white negative clearance inside the backed output-jack artwork.
    assert len(circles) == 1
    assert circles[0].attrib.get("fill") == "white"
    assert circles[0].attrib.get("stroke") == "none"


def test_label_position_supports_all_automatic_directions_and_custom(tmp_path):
    from eurorack_panelgen.model import label_position

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    speed = next(item for item in data["elements"] if item["id"] == "speed")
    target = tmp_path / "panel.yaml"

    expected = {
        "above": (D("10.0000"), D("9.1200")),
        "below": (D("10.0000"), D("32.1200")),
        "left": (D("-1.5000"), D("20.6200")),
        "right": (D("21.5000"), D("20.6200")),
    }
    for placement, position in expected.items():
        speed["label"]["placement"] = placement
        target.write_text(yaml.safe_dump(data, sort_keys=False))
        panel = load_panel(target)
        assert label_position(panel, panel.by_id("speed")) == position

    speed["label"] = {
        "text": "Speed",
        "placement": "custom",
        "x_mm": "9.2500",
        "y_mm": "31.7500",
    }
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    panel = load_panel(target)
    assert label_position(panel, panel.by_id("speed")) == (D("9.2500"), D("31.7500"))


def test_panel_validation_rejects_bad_jack_semantics(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    output = next(item for item in data["elements"] if item["id"] == "output")
    output["direction"] = "sideways"
    target = tmp_path / "bad-direction.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="jack direction must be input/output"):
        load_panel(target)

    output["direction"] = "input"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="input jack must not use output background"):
        load_panel(target)


def test_panel_validation_rejects_boundary_and_overlap_errors(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    speed = next(item for item in data["elements"] if item["id"] == "speed")
    speed["x_mm"] = "1.0000"
    target = tmp_path / "outside.y_mmaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="opening exceeds panel boundary"):
        load_panel(target)

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    texture = next(item for item in data["elements"] if item["id"] == "texture")
    speed = next(item for item in data["elements"] if item["id"] == "speed")
    texture["x_mm"], texture["y_mm"] = speed["x_mm"], speed["y_mm"]
    target = tmp_path / "overlap.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="mechanical openings overlap"):
        load_panel(target)


def test_variant_loader_rejects_missing_duplicate_and_escape_paths(tmp_path):
    from eurorack_panelgen.cli import _load_variants, _variant_output_dir

    variants = tmp_path / "variants"
    variants.mkdir()
    with pytest.raises(ValueError, match="no variant definitions found"):
        _load_variants(variants)

    (variants / "a.yaml").write_text("id: same\nkind: overlay\noutputs: [print_svg]\n")
    (variants / "b.yaml").write_text("id: same\nkind: metal\noutputs: [machining_dxf]\n")
    with pytest.raises(ValueError, match="duplicate variant id"):
        _load_variants(variants)

    with pytest.raises(ValueError, match="contained"):
        _variant_output_dir(tmp_path, {"id": "bad", "output_dir": "../escape"})


def test_cli_validate_and_version(tmp_path, capsys):

    from eurorack_panelgen.cli import main

    main(["validate", "--panel", str(_panel_yaml_with_test_font(tmp_path))])
    validate_output = capsys.readouterr().out
    assert "drift: valid (20.0000 x 128.5000 mm)" in validate_output
    assert "font:" in validate_output

    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "panelgen 0.1.0.dev0" in capsys.readouterr().out


def test_font_file_override_and_missing_file(tmp_path):

    from eurorack_panelgen.fonts import resolve_font_file

    panel = _panel_with_test_font(tmp_path)
    assert resolve_font_file(panel) == TEST_FONT.resolve()

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["fonts"]["ubuntu_medium"]["file"] = "missing.ttf"
    target = tmp_path / "missing-font.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    bad = load_panel(target)
    with pytest.raises(RuntimeError, match="configured font file does not exist"):
        resolve_font_file(bad)



def test_exact_font_matching_uses_font_metadata():
    from eurorack_panelgen.fonts import _font_file_matches

    assert _font_file_matches(TEST_FONT, "DejaVu Sans", "Book", 400)
    assert not _font_file_matches(TEST_FONT, "Ubuntu", "Medium", 500)


def test_system_font_resolution_does_not_require_fontconfig(monkeypatch):
    from eurorack_panelgen import fonts

    fonts._exact_system_font_match.cache_clear()
    monkeypatch.setattr(fonts, "_fontconfig_match", lambda *args: None)
    monkeypatch.setattr(fonts, "_candidate_system_font_files", lambda: [TEST_FONT])
    resolved = fonts._exact_system_font_match("DejaVu Sans", "Book", 400)
    assert resolved == TEST_FONT.resolve()
    fonts._exact_system_font_match.cache_clear()

def test_connection_routes_support_bezier_rounded_wurly_and_line_styles(tmp_path):
    from eurorack_panelgen.connections import resolve_connections

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    speed_cv = next(item for item in data["elements"] if item["id"] == "speed_cv")
    texture_cv = next(item for item in data["elements"] if item["id"] == "texture_cv")
    output = next(item for item in data["elements"] if item["id"] == "output")

    speed_cv["connection"] = {
        "control": "speed",
        "path": "rounded",
        "style": "dashed",
        "width_mm": "0.7000",
        "corner_radius_mm": "2.5000",
        "semantic": "accent",
    }
    texture_cv["connection"] = {
        "control": "texture",
        "path": "wurly",
        "style": "dotted",
        "width_mm": "0.5000",
        "amplitude_mm": "1.1000",
        "waves": 4,
        "semantic": "primary",
    }
    output["connection"] = {
        "control": "atten",
        "path": "bezier",
        "style": "solid",
        "width_mm": "0.6000",
        "semantic": "accent",
    }
    panel_path = tmp_path / "connections.yaml"
    data["fonts"]["ubuntu_medium"].update({
        "family": "DejaVu Sans",
        "style": "Book",
        "weight": 400,
        "file": str(TEST_FONT),
    })
    panel_path.write_text(yaml.safe_dump(data, sort_keys=False))
    panel = load_panel(panel_path)
    connections = resolve_connections(panel)

    assert [connection.path_type for connection in connections] == ["rounded", "wurly", "bezier"]
    assert [connection.line_style for connection in connections] == ["dashed", "dotted", "solid"]
    assert all(len(connection.points) > 4 for connection in connections)

    standard = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    board = tmp_path / "connections.kicad_pcb"
    render_board(panel, "classic", "Perlin", standard, board)
    board_text = board.read_text()
    assert "(type dash)" in board_text
    assert "(type dot)" in board_text


def test_connection_validation_rejects_unknown_control_and_bad_style(tmp_path):
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    speed_cv = next(item for item in data["elements"] if item["id"] == "speed_cv")
    speed_cv["connection"]["control"] = "missing-control"
    target = tmp_path / "bad-control.y_mmaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="unknown element"):
        load_panel(target)

    speed_cv["connection"]["control"] = "speed"
    speed_cv["connection"]["style"] = "morse"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="connection.style"):
        load_panel(target)


def test_generated_board_contains_top_aligned_provenance_on_user_comments(tmp_path):
    from eurorack_panelgen.generation import GenerationMetadata

    panel = _panel_with_test_font(tmp_path)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    metadata = GenerationMetadata(
        generated_at=datetime(2026, 8, 21, 1, 17, tzinfo=UTC),
        panel_source="frontpanel/panel.yaml",
    )
    board = tmp_path / "provenance.kicad_pcb"
    render_board(panel, "classic", "Perlin", variant, board, metadata)
    board_text = board.read_text()

    assert '(layer "Cmts.User")' in board_text
    assert 'Generated by: eurorack-panelgen 0.1.0.dev0' in board_text
    assert 'Generated at: 2026-08-21T01:17:00Z' in board_text
    assert 'Source template: frontpanel/panel.yaml' in board_text
    assert 'License: CC-BY-NC-4.0' in board_text
    assert 'MOQ exception:' in board_text
    # Drift starts at (20,20); provenance begins 5 mm to the right of the 20 mm panel.
    assert '(at 45 20)' in board_text
    assert '(justify left top)' in board_text
    assert '(grid_origin 20 20)' in board_text


def test_generated_kicad_license_uses_cc_by_nc_with_narrow_moq_permission(tmp_path):
    algorithms = tmp_path / "alternatives.yaml"
    algorithms.write_text("schema: eurorack-panel-alternatives/v1\nalternatives:\n  - id: perlin\n    name: Perlin\n")
    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "standard.yaml").write_text((EXAMPLE / "variants/pcb-standard.yaml").read_text())
    output = tmp_path / "generated"
    build(
        _panel_yaml_with_test_font(tmp_path),
        output,
        alternatives_path=algorithms,
        variants_directory=variants,
    )
    license_file = next(output.rglob("LICENSE-GENERATED.md"))
    license_text = license_file.read_text()

    assert "Creative Commons Attribution-NonCommercial 4.0 International" in license_text
    assert "Additional Permission — Minimum Order Quantity (MOQ)" in license_text
    assert "up to 1 manufacturing batch per calendar year" in license_text
    assert "must not exceed that manufacturer's then-current minimum order quantity" in license_text
    assert "Surplus physical units" in license_text


def test_source_date_epoch_makes_generation_timestamp_reproducible(monkeypatch):
    from eurorack_panelgen.generation import make_generation_metadata

    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1787275020")
    metadata = make_generation_metadata("frontpanel/panel.yaml")
    assert metadata.iso_timestamp == "2026-08-21T01:17:00Z"
    assert metadata.filename_timestamp == "20260821T011700Z"


def test_gerber_export_is_timestamped_zipped_and_refuses_same_name_without_force(tmp_path, monkeypatch):
    import zipfile

    import eurorack_panelgen.manufacturing as manufacturing

    board = tmp_path / "panel.kicad_pcb"
    board.write_text("(kicad_pcb)\n")
    monkeypatch.setattr(manufacturing.shutil, "which", lambda name: "/usr/bin/kicad-cli")

    def fake_run(command):
        if "drc" in command:
            report = Path(command[command.index("--output") + 1])
            report.write_text("DRC OK\n")
        elif "gerbers" in command:
            export_dir = Path(command[command.index("--output") + 1])
            source_board = Path(command[-1])
            (export_dir / f"{source_board.stem}-F_Cu.gtl").write_text("G04 copper*\n")
            (export_dir / f"{source_board.stem}-job.gbrjob").write_text("{}\n")
        elif "drill" in command:
            export_dir = Path(command[command.index("--output") + 1])
            source_board = Path(command[-1])
            (export_dir / f"{source_board.stem}.drl").write_text("M48\n")

    monkeypatch.setattr(manufacturing, "_run", fake_run)
    timestamp = datetime(2026, 8, 21, 1, 17, tzinfo=UTC)
    archive = manufacturing.export_board_gerbers(board, timestamp=timestamp)

    assert archive.name == "panel-gerbers-20260821T011700Z.zip"
    assert not (tmp_path / "gerbers").exists()
    with zipfile.ZipFile(archive) as package:
        members = package.namelist()
    assert members
    assert all("20260821T011700Z" in member for member in members)

    with pytest.raises(FileExistsError, match="output file already exists"):
        manufacturing.export_board_gerbers(board, timestamp=timestamp)

    replaced = manufacturing.export_board_gerbers(board, timestamp=timestamp, force=True)
    assert replaced == archive


def test_variant_loader_rejects_unknown_keys_and_outputs(tmp_path):
    from eurorack_panelgen.cli import _load_variants

    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "bad-overlay.yaml").write_text(
        "id: overlay\nkind: overlay\noutputs: [print_svg]\nscale: '1.0000'\n"
    )
    with pytest.raises(ValueError, match="unsupported key"):
        _load_variants(variants)

    (variants / "bad-overlay.yaml").write_text(
        "id: overlay\nkind: overlay\noutputs: [unknown_output]\n"
    )
    with pytest.raises(ValueError, match="unsupported overlay output"):
        _load_variants(variants)


def test_gerber_tree_preflights_all_archive_collisions(tmp_path, monkeypatch):
    import eurorack_panelgen.manufacturing as manufacturing

    first = tmp_path / "a" / "first.kicad_pcb"
    second = tmp_path / "b" / "second.kicad_pcb"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_text("(kicad_pcb)\n")
    second.write_text("(kicad_pcb)\n")
    timestamp = datetime(2026, 8, 21, 1, 17, tzinfo=UTC)
    collision = second.parent / "second-gerbers-20260821T011700Z.zip"
    collision.write_bytes(b"existing")

    called: list[Path] = []
    monkeypatch.setattr(
        manufacturing,
        "export_board_gerbers",
        lambda board, **kwargs: called.append(Path(board)) or Path(board).with_suffix(".zip"),
    )
    with pytest.raises(FileExistsError, match="output file already exists"):
        manufacturing.export_tree_gerbers(tmp_path, timestamp=timestamp)
    assert called == []


def test_font_platform_discovery_helpers(monkeypatch, tmp_path):
    from eurorack_panelgen import fonts

    assert fonts._normalize_name("Ubuntu-Medium") == "ubuntu medium"
    assert fonts._windows_registry_font_files() == []

    monkeypatch.setattr(fonts.platform, "system", lambda: "Windows")
    monkeypatch.setenv("WINDIR", str(tmp_path / "Windows"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    windows_dirs = fonts._platform_font_directories()
    assert windows_dirs[0].name == "Fonts"
    assert "Microsoft" in str(windows_dirs[1])

    monkeypatch.setattr(fonts.platform, "system", lambda: "Darwin")
    mac_dirs = fonts._platform_font_directories()
    assert Path("/System/Library/Fonts") in mac_dirs

    monkeypatch.setattr(fonts.platform, "system", lambda: "Linux")
    linux_dirs = fonts._platform_font_directories()
    assert Path("/usr/share/fonts") in linux_dirs


def test_fontconfig_and_system_scan_resolve_exact_installed_face(monkeypatch):
    from eurorack_panelgen import fonts

    direct = fonts._fontconfig_match("DejaVu Sans", "Book", 400)
    assert direct == TEST_FONT.resolve()

    candidates = fonts._candidate_system_font_files()
    assert TEST_FONT.resolve() in candidates

    fonts._exact_system_font_match.cache_clear()
    monkeypatch.setattr(fonts, "_fontconfig_match", lambda *args: None)
    monkeypatch.setattr(fonts, "_candidate_system_font_files", lambda: [])
    monkeypatch.setattr(fonts.platform, "system", lambda: "TestOS")
    with pytest.raises(RuntimeError, match="cannot be resolved on TestOS"):
        fonts._exact_system_font_match("Missing Family", "Regular", 400)
    fonts._exact_system_font_match.cache_clear()


def test_configured_font_file_rejects_wrong_face(tmp_path):
    from eurorack_panelgen.fonts import resolve_font_file

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["fonts"]["ubuntu_medium"]["file"] = str(TEST_FONT)
    target = tmp_path / "wrong-font.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    panel = load_panel(target)
    with pytest.raises(RuntimeError, match="does not match"):
        resolve_font_file(panel)


def test_negative_glyph_fill_unions_overlapping_contours_and_preserves_counters():
    from shapely.geometry import box

    from eurorack_panelgen.negative import _filled_contour_geometry

    overlapping = _filled_contour_geometry([box(0, 0, 2, 2), box(1, 0, 3, 2)])
    assert overlapping.area == pytest.approx(6.0)
    assert overlapping.covers(box(1, 0, 2, 2))

    with_counter = _filled_contour_geometry([box(0, 0, 4, 4), box(1, 1, 3, 3)])
    assert with_counter.area == pytest.approx(12.0)
    assert not with_counter.covers(box(1.25, 1.25, 2.75, 2.75))
