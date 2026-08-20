from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Iterable

from . import __version__
from .kicad import render_board, render_project
from .model import load_panel, load_yaml
from .vector import draw_dxf, draw_pdf, draw_svg

GENERATOR_VERSION = __version__
MANAGED_FILE = ".eurorack-panelgen-managed.json"


def slug(s: str) -> str:
    return s.lower().replace(" ", "-").replace("/", "-")


def _load_variants(variants_dir: str | Path) -> list[dict]:
    variants = []
    for path in sorted(Path(variants_dir).glob("*.yaml")):
        variant = load_yaml(path)
        if not variant.get("id") or not variant.get("kind"):
            raise ValueError(f"{path}: variant requires id and kind")
        variant["_source"] = path.name
        variants.append(variant)
    if not variants:
        raise ValueError("no variant definitions found")
    ids = [v["id"] for v in variants]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate variant id")
    return variants


def _contained(root: Path, relative: str | Path) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"managed output path must be relative and contained: {relative}")
    candidate = (root / rel).resolve()
    resolved_root = root.resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise ValueError(f"managed output path escapes output directory: {relative}")
    return candidate


def _variant_output_dir(root: Path, variant: dict) -> Path:
    rel = variant.get("output_dir", variant["id"])
    return _contained(root, rel)


def _read_managed_paths(out_root: Path) -> list[str]:
    marker = out_root / MANAGED_FILE
    if not marker.exists():
        return []
    data = json.loads(marker.read_text(encoding="utf-8"))
    if data.get("schema") != "eurorack-panelgen-managed/v1":
        raise ValueError(f"{marker}: unsupported managed-output schema")
    return [str(p) for p in data.get("paths", [])]


def _remove_managed_outputs(out_root: Path) -> None:
    """Remove only paths recorded by the previous panelgen build.

    The output directory itself is never recursively deleted. This makes an
    explicitly selected host-project directory safe to use even when it also
    contains files owned by another build step.
    """
    for rel in sorted(_read_managed_paths(out_root), key=lambda p: len(Path(p).parts), reverse=True):
        target = _contained(out_root, rel)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists() or target.is_symlink():
            target.unlink()


def _write_managed_paths(out_root: Path, paths: Iterable[Path]) -> None:
    rels = sorted({str(p.relative_to(out_root)) for p in paths})
    data = {
        "schema": "eurorack-panelgen-managed/v1",
        "generator": "eurorack-panelgen",
        "generator_version": GENERATOR_VERSION,
        "paths": rels,
    }
    (out_root / MANAGED_FILE).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def build(panel_path, algorithms_path, variants_dir, output_dir):
    panel_path = Path(panel_path)
    algorithms_path = Path(algorithms_path)
    variants_dir = Path(variants_dir)

    panel = load_panel(panel_path)
    algorithms = load_yaml(algorithms_path)
    variants = _load_variants(variants_dir)

    out_root = Path(output_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    _remove_managed_outputs(out_root)

    algorithm_count = 0
    generated_variants = set()
    managed_roots: set[Path] = set()

    for bank, names in algorithms["banks"].items():
        for name in names:
            algorithm_count += 1
            root = out_root / slug(bank) / slug(name)
            managed_roots.add(root)
            for variant in variants:
                kind = variant["kind"]
                dest = _variant_output_dir(root, variant)
                outputs = set(variant.get("outputs", []))

                if kind == "pcb":
                    base = f"{slug(panel.id)}-{slug(bank)}-{slug(name)}-{variant['id']}"
                    render_board(panel, bank, name, variant, dest / f"{base}.kicad_pcb")
                    render_project(dest / f"{base}.kicad_pro")
                    (dest / "fabrication.json").write_text(
                        json.dumps(variant.get("fabrication", {}), indent=2) + "\n",
                        encoding="utf-8",
                    )
                elif kind == "overlay":
                    if "print_svg" in outputs:
                        draw_svg(panel, bank, name, dest / "print-1to1.svg")
                    if "print_pdf" in outputs:
                        draw_pdf(panel, bank, name, dest / "print-1to1.pdf")
                    if "cut_svg" in outputs:
                        draw_svg(panel, bank, name, dest / "cut.svg", cut_only=True)
                elif kind == "metal":
                    if "machining_dxf" in outputs:
                        draw_dxf(panel, dest / "machining.dxf")
                    if "artwork_svg" in outputs:
                        draw_svg(panel, bank, name, dest / "artwork.svg", artwork_only=True)
                else:
                    raise ValueError(f"{variant['_source']}: unsupported variant kind {kind!r}")
                generated_variants.add(variant["id"])

    manifest = {
        "schema": "eurorack-panel-build/v1",
        "generator": "eurorack-panelgen",
        "generator_version": GENERATOR_VERSION,
        "panel": panel.id,
        "algorithm_count": algorithm_count,
        "bank_count": len(algorithms["banks"]),
        "variants": sorted(generated_variants),
        "source": {
            "panel": str(panel_path),
            "algorithms": str(algorithms_path),
            "variants": str(variants_dir),
        },
    }
    manifest_path = out_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    managed_roots.add(manifest_path)
    _write_managed_paths(out_root, managed_roots)
    return panel


def main(argv=None):
    ap = argparse.ArgumentParser(prog="panelgen")
    ap.add_argument("--version", action="version", version=f"%(prog)s {GENERATOR_VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="generate all configured panel variants")
    b.add_argument("--panel", required=True, help="panel YAML definition")
    b.add_argument("--algorithms", required=True, help="algorithm/bank YAML definition")
    b.add_argument("--variants", required=True, help="directory containing variant YAML files")
    b.add_argument(
        "--output-dir",
        "--out",
        dest="output_dir",
        required=True,
        help="host-selected output directory; only panelgen-managed paths are cleaned",
    )

    v = sub.add_parser("validate", help="validate a panel YAML definition")
    v.add_argument("--panel", required=True)


    args = ap.parse_args(argv)
    if args.cmd == "build":
        build(args.panel, args.algorithms, args.variants, args.output_dir)
    elif args.cmd == "validate":
        panel = load_panel(args.panel)
        print(f"{panel.id}: valid ({panel.width} x {panel.height} mm)")


if __name__ == "__main__":
    main()
