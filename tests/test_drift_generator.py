from __future__ import annotations
import json
import re
from decimal import Decimal
from pathlib import Path
import subprocess
import yaml

from eurorack_panelgen.cli import build
from eurorack_panelgen.kicad import render_board, render_project
from eurorack_panelgen.model import load_panel, load_yaml

D = Decimal
ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples/drift"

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
    data["fonts"]["ubuntu_medium"]["file"] = str(TEST_FONT)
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


def test_algorithm_registry_is_7_by_4():
    data = load_yaml(EXAMPLE / "algorithms.yaml")
    assert len(data["banks"]) == 7
    names = [name for names in data["banks"].values() for name in names]
    assert len(names) == 28
    assert len(set(names)) == 28


def test_rendered_board_reproduces_yaml_mechanics(tmp_path):
    panel = _panel_with_test_font(tmp_path)
    variant = load_yaml(EXAMPLE / "variants/pcb-standard.yaml")
    out = tmp_path / "drift.kicad_pcb"
    render_board(panel, "classic", "Perlin", variant, out)
    board_text = out.read_text()
    assert '(generator_version "0.1.0.dev0")' in board_text
    rect, circles = _edge_geometry(board_text)
    assert rect == (D("0"), D("0"), D("20"), D("128.5"))
    assert len(circles) == len(panel.elements) == 9
    actual = []
    for cx, cy, ex, ey in circles:
        actual.append((cx, cy, (ex - cx) * 2))
    expected = [(e.x, e.y, e.diameter) for e in panel.elements]
    assert actual == expected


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

    # Layer table declarations are different syntax; these strings match rendered objects.
    assert '(layer "F.Cu")' not in std_text
    assert '(layer "F.Mask")' not in std_text
    assert '(layer "F.Cu")' in eng_text
    assert '(layer "F.Mask")' in eng_text
    assert '(layer "F.SilkS")' in std_text
    assert '(layer "F.SilkS")' in eng_text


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
    algorithms = tmp_path / "algorithms.yaml"
    algorithms.write_text("schema: eurorack-panel-algorithms/v1\nbanks:\n  classic: [Perlin]\n")
    out = tmp_path / "generated"

    build(
        _panel_yaml_with_test_font(tmp_path),
        algorithms,
        variants,
        out,
    )

    dest = out / "classic/perlin/pcb/custom-enig"
    assert list(dest.glob("*.kicad_pcb"))
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["algorithm_count"] == 1
    assert manifest["variants"] == ["pcb-custom-enig"]


def test_standard_label_placement_uses_visible_hardware_keepout():
    from eurorack_panelgen.model import label_position
    panel = load_panel(EXAMPLE / "panel.yaml")
    assert label_position(panel, panel.by_id("speed")) == (D("10.0000"), D("32.1200"))
    assert label_position(panel, panel.by_id("texture")) == (D("10.0000"), D("54.9800"))
    assert label_position(panel, panel.by_id("output")) == (D("15.0800"), D("112.4400"))


def test_cut_svg_is_geometry_only_and_metal_dxf_uses_cartesian_y(tmp_path):
    import xml.etree.ElementTree as ET
    import ezdxf
    from eurorack_panelgen.vector import draw_svg, draw_dxf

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

    for vals in lines:
        x1, y1, x2, y2 = map(float, vals)
        for e in panel.elements:
            required = float(e.diameter) / 2 + clearance + half_width
            assert segment_distance(float(e.x), float(e.y), x1, y1, x2, y2) >= required - 0.0002


def test_4hp_width_is_derived_from_published_3u_profile():
    panel = load_panel(EXAMPLE / "panel.yaml")
    assert panel.hp == 4
    assert panel.width == D("20.0000")


def test_unprofiled_hp_requires_explicit_width(tmp_path):
    import pytest
    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    data["panel"]["hp"] = 25
    target = tmp_path / "panel.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    with pytest.raises(ValueError, match="specify panel.width_mm explicitly"):
        load_panel(target)
    data["panel"]["width_mm"] = "126.7000"
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    assert load_panel(target).width == D("126.7000")


def test_user_selected_output_dir_preserves_unmanaged_files(tmp_path):
    output = tmp_path / "host" / "artifacts" / "frontpanels"
    output.mkdir(parents=True)
    sentinel = output / "owned-by-host.txt"
    sentinel.write_text("keep me\n")

    algorithms = tmp_path / "algorithms.yaml"
    algorithms.write_text("schema: eurorack-panel-algorithms/v1\nbanks:\n  classic: [Perlin]\n")
    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "overlay.yaml").write_text(
        "id: overlay-test\nkind: overlay\noutput_dir: overlay\noutputs: [print_svg]\n"
    )

    build(EXAMPLE / "panel.yaml", algorithms, variants, output)
    assert sentinel.read_text() == "keep me\n"
    assert (output / "classic/perlin/overlay/print-1to1.svg").exists()

    # A rebuild cleans only paths recorded by panelgen and still preserves host content.
    build(EXAMPLE / "panel.yaml", algorithms, variants, output)
    assert sentinel.read_text() == "keep me\n"
    assert (output / ".eurorack-panelgen-managed.json").exists()


def test_cli_works_from_host_repository_with_submodule_style_paths(tmp_path, monkeypatch):
    from eurorack_panelgen.cli import main

    host = tmp_path / "host-repository"
    config = host / "frontpanel"
    config.mkdir(parents=True)
    (config / "panel.yaml").write_text((EXAMPLE / "panel.yaml").read_text())
    (config / "algorithms.yaml").write_text(
        "schema: eurorack-panel-algorithms/v1\nbanks:\n  classic: [Perlin]\n"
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
        "--algorithms", "frontpanel/algorithms.yaml",
        "--variants", "frontpanel/variants",
        "--output-dir", "dist/frontpanels",
    ])

    assert (host / "dist/frontpanels/classic/perlin/overlay/print-1to1.svg").exists()




def test_kicad_project_is_generated_from_scratch(tmp_path):
    project = tmp_path / "fresh.kicad_pro"
    render_project(project)
    data = json.loads(project.read_text())
    assert data["meta"] == {"filename": "fresh.kicad_pro", "version": 1}
    assert data["board"]["design_settings"]["defaults"] == {}
    assert data["text_variables"] == {}
    assert "reference" not in project.read_text().lower()


def test_full_pcb_build_writes_fresh_project_without_reference_input(tmp_path):
    algorithms = tmp_path / "algorithms.yaml"
    algorithms.write_text("schema: eurorack-panel-algorithms/v1\nbanks:\n  classic: [Perlin]\n")
    variants = tmp_path / "variants"
    variants.mkdir()
    (variants / "standard.yaml").write_text((EXAMPLE / "variants/pcb-standard.yaml").read_text())
    out = tmp_path / "generated"
    build(_panel_yaml_with_test_font(tmp_path), algorithms, variants, out)
    pcb_dir = out / "classic/perlin/pcb/standard"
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
    assert panel.raw["identity"]["algorithm"] == {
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
    assert not geometry.covers(Point(float(output.x), float(output.y)))
    bg = output.raw["background"]
    assert bg["top_padding_mm"] == "1.5000"
    assert bg["hole_clearance_mm"] == "0.3500"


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
    assert panel.width == D(fixture["panel"]["width_mm"])
    assert panel.height == D(fixture["panel"]["height_mm"])
    assert panel.thickness == D(fixture["panel"]["thickness_mm"])
    expected = {
        row["id"]: (D(row["x_mm"]), D(row["y_mm"]), D(row["diameter_mm"]))
        for row in fixture["elements"]
    }
    actual = {e.id: (e.x, e.y, e.diameter) for e in panel.elements}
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
    import pytest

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
    import pytest

    data = yaml.safe_load((EXAMPLE / "panel.yaml").read_text())
    speed = next(item for item in data["elements"] if item["id"] == "speed")
    speed["x_mm"] = "1.0000"
    target = tmp_path / "outside.yaml"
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
    import pytest

    from eurorack_panelgen.cli import _load_variants, _variant_output_dir

    variants = tmp_path / "variants"
    variants.mkdir()
    with pytest.raises(ValueError, match="no variant definitions found"):
        _load_variants(variants)

    (variants / "a.yaml").write_text("id: same\nkind: overlay\n")
    (variants / "b.yaml").write_text("id: same\nkind: metal\n")
    with pytest.raises(ValueError, match="duplicate variant id"):
        _load_variants(variants)

    with pytest.raises(ValueError, match="contained"):
        _variant_output_dir(tmp_path, {"id": "bad", "output_dir": "../escape"})


def test_cli_validate_and_version(capsys):
    import pytest

    from eurorack_panelgen.cli import main

    main(["validate", "--panel", str(EXAMPLE / "panel.yaml")])
    assert "drift: valid (20.0000 x 128.5000 mm)" in capsys.readouterr().out

    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "panelgen 0.1.0.dev0" in capsys.readouterr().out


def test_font_file_override_and_missing_file(tmp_path):
    import pytest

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
