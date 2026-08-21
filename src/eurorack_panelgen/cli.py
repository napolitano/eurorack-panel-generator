"""Command-line interface and output ownership contract for eurorack-panelgen."""

from __future__ import annotations

import argparse
import json
import shutil
from collections.abc import Iterable
from copy import deepcopy
from pathlib import Path

from . import __version__
from .fonts import resolve_font_file
from .generation import generated_license_document, make_generation_metadata
from .kicad import render_board, render_project
from .manufacturing import export_tree_gerbers
from .model import load_panel, load_yaml
from .vector import draw_dxf, draw_pdf, draw_svg

GENERATOR_VERSION = __version__
MANAGED_FILE = ".eurorack-panelgen-managed.json"
BUILD_MANIFEST_FILE = "manifest.json"
GENERATED_LICENSE_FILE = "LICENSE-GENERATED.md"


def slug(value: str) -> str:
    """Convert a display identifier to the stable lowercase output-path form."""

    return value.lower().replace(" ", "-").replace("/", "-")


PCB_VARIANT_KEYS = {"id", "kind", "output_dir", "artwork", "fabrication"}
OVERLAY_VARIANT_KEYS = {"id", "kind", "output_dir", "outputs"}
METAL_VARIANT_KEYS = {"id", "kind", "output_dir", "outputs"}
PCB_ARTWORK_KEYS = {"primary", "accent", "accent_mask_opening"}
PCB_FABRICATION_KEYS = {"soldermask", "silkscreen", "surface_finish"}
OVERLAY_OUTPUTS = {"print_svg", "print_pdf", "cut_svg"}
METAL_OUTPUTS = {"machining_dxf", "artwork_svg"}

DEFAULT_KICAD_STANDARD_VARIANT = {
    "id": "kicad-standard",
    "kind": "pcb",
    "output_dir": "kicad/standard",
    "artwork": {
        "primary": "F.SilkS",
        "accent": "F.SilkS",
    },
    "fabrication": {
        "soldermask": "black",
        "silkscreen": "white",
        "surface_finish": "HASL lead free",
    },
    "_source": "builtin:kicad-standard",
}


def _reject_unknown_keys(mapping: dict, allowed_keys: set[str], context: str) -> None:
    """Reject misspelled or unsupported YAML keys instead of silently ignoring them."""

    unknown_keys = sorted(set(mapping) - allowed_keys)
    if unknown_keys:
        raise ValueError(f"{context}: unsupported key(s): {', '.join(unknown_keys)}")


def _validate_variant(variant: dict, source_name: str) -> None:
    """Validate one manufacturing/output variant against the current renderer contract."""

    if not variant.get("id") or not variant.get("kind"):
        raise ValueError(f"{source_name}: variant requires id and kind")
    variant_kind = str(variant["kind"])
    if variant_kind == "pcb":
        _reject_unknown_keys(variant, PCB_VARIANT_KEYS, source_name)
        artwork = variant.get("artwork")
        if not isinstance(artwork, dict):
            raise ValueError(f"{source_name}: pcb variant requires artwork mapping")
        _reject_unknown_keys(artwork, PCB_ARTWORK_KEYS, f"{source_name}: artwork")
        for required_key in ("primary", "accent"):
            if not artwork.get(required_key):
                raise ValueError(f"{source_name}: artwork.{required_key} is required")
        fabrication = variant.get("fabrication", {})
        if not isinstance(fabrication, dict):
            raise ValueError(f"{source_name}: fabrication must be a mapping")
        _reject_unknown_keys(fabrication, PCB_FABRICATION_KEYS, f"{source_name}: fabrication")
    elif variant_kind == "overlay":
        _reject_unknown_keys(variant, OVERLAY_VARIANT_KEYS, source_name)
        requested_outputs = set(variant.get("outputs", []))
        unsupported_outputs = sorted(requested_outputs - OVERLAY_OUTPUTS)
        if unsupported_outputs:
            raise ValueError(
                f"{source_name}: unsupported overlay output(s): {', '.join(unsupported_outputs)}"
            )
        if not requested_outputs:
            raise ValueError(f"{source_name}: overlay variant requires at least one output")
    elif variant_kind == "metal":
        _reject_unknown_keys(variant, METAL_VARIANT_KEYS, source_name)
        requested_outputs = set(variant.get("outputs", []))
        unsupported_outputs = sorted(requested_outputs - METAL_OUTPUTS)
        if unsupported_outputs:
            raise ValueError(
                f"{source_name}: unsupported metal output(s): {', '.join(unsupported_outputs)}"
            )
        if not requested_outputs:
            raise ValueError(f"{source_name}: metal variant requires at least one output")
    else:
        raise ValueError(f"{source_name}: unsupported variant kind {variant_kind!r}")


def _load_variants(variants_directory: str | Path | None) -> list[dict]:
    """Load explicit variants or return the built-in KiCad Standard PCB variant."""

    if variants_directory is None:
        return [deepcopy(DEFAULT_KICAD_STANDARD_VARIANT)]

    variants: list[dict] = []
    for variant_path in sorted(Path(variants_directory).glob("*.yaml")):
        variant = load_yaml(variant_path)
        _validate_variant(variant, variant_path.name)
        variant["_source"] = variant_path.name
        variants.append(variant)
    if not variants:
        raise ValueError("no variant definitions found")
    variant_ids = [variant["id"] for variant in variants]
    if len(variant_ids) != len(set(variant_ids)):
        raise ValueError("duplicate variant id")
    return variants


def _load_algorithms(algorithms_path: str | Path | None) -> dict | None:
    """Load an optional bank/algorithm matrix and reject malformed definitions."""

    if algorithms_path is None:
        return None

    algorithms = load_yaml(algorithms_path)
    _reject_unknown_keys(algorithms, {"schema", "banks"}, str(algorithms_path))
    if algorithms.get("schema") != "eurorack-panel-algorithms/v1":
        raise ValueError(f"{algorithms_path}: unsupported algorithms schema")
    banks = algorithms.get("banks")
    if not isinstance(banks, dict) or not banks:
        raise ValueError(f"{algorithms_path}: banks must be a non-empty mapping")
    for bank_id, names in banks.items():
        if not isinstance(bank_id, str) or not bank_id.strip():
            raise ValueError(f"{algorithms_path}: bank identifiers must be non-empty strings")
        if not isinstance(names, list) or not names:
            raise ValueError(f"{algorithms_path}: bank {bank_id!r} must contain algorithms")
        normalized_names = [str(name).strip() for name in names]
        if any(not name for name in normalized_names):
            raise ValueError(f"{algorithms_path}: algorithm names must not be empty")
        if len(normalized_names) != len(set(normalized_names)):
            raise ValueError(f"{algorithms_path}: duplicate algorithm in bank {bank_id!r}")
        banks[bank_id] = normalized_names
    return algorithms


def _contained(root: Path, relative_path: str | Path) -> Path:
    """Resolve a relative managed output path and prevent traversal outside ``root``."""

    relative = Path(relative_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"managed output path must be relative and contained: {relative_path}")
    candidate = (root / relative).resolve()
    resolved_root = root.resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise ValueError(f"managed output path escapes output directory: {relative_path}")
    return candidate


def _variant_output_dir(root: Path, variant: dict) -> Path:
    """Resolve one variant's configured output directory below an algorithm root."""

    relative = variant.get("output_dir", variant["id"])
    return _contained(root, relative)


def _read_managed_paths(output_root: Path) -> list[str]:
    """Read the previous build's managed-output marker if present."""

    marker = output_root / MANAGED_FILE
    if not marker.exists():
        return []
    data = json.loads(marker.read_text(encoding="utf-8"))
    if data.get("schema") != "eurorack-panelgen-managed/v1":
        raise ValueError(f"{marker}: unsupported managed-output schema")
    return [str(path) for path in data.get("paths", [])]


def _remove_managed_outputs(output_root: Path) -> None:
    """Remove only paths owned by the previous panelgen build."""

    for relative in sorted(
        _read_managed_paths(output_root), key=lambda path: len(Path(path).parts), reverse=True
    ):
        target = _contained(output_root, relative)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists() or target.is_symlink():
            target.unlink()
    for fixed_file in (output_root / BUILD_MANIFEST_FILE, output_root / MANAGED_FILE):
        if fixed_file.exists():
            fixed_file.unlink()


def _write_managed_paths(output_root: Path, paths: Iterable[Path]) -> None:
    """Record exactly which roots/files a future ``--force`` build may replace."""

    relative_paths = sorted({str(path.relative_to(output_root)) for path in paths})
    marker_data = {
        "schema": "eurorack-panelgen-managed/v1",
        "generator": "eurorack-panelgen",
        "generator_version": GENERATOR_VERSION,
        "paths": relative_paths,
    }
    (output_root / MANAGED_FILE).write_text(
        json.dumps(marker_data, indent=2) + "\n", encoding="utf-8"
    )


def _build_targets(algorithms: dict | None, output_root: Path):
    """Yield ``(bank, algorithm, root)`` tuples for static or algorithmic panels."""

    if algorithms is None:
        yield "", "", output_root
        return

    for bank, algorithm_names in algorithms["banks"].items():
        for algorithm_name in algorithm_names:
            yield bank, algorithm_name, output_root / slug(bank) / slug(algorithm_name)


def _target_base_name(panel, bank: str, algorithm_name: str, variant_id: str) -> str:
    """Return a stable filename stem without synthetic bank/algorithm placeholders."""

    parts = [slug(panel.id)]
    if bank:
        parts.append(slug(bank))
    if algorithm_name:
        parts.append(slug(algorithm_name))
    parts.append(slug(variant_id))
    return "-".join(parts)


def _planned_files(
    panel, algorithms: dict | None, variants: list[dict], output_root: Path
) -> set[Path]:
    """Calculate all deterministic build outputs before any file is written."""

    planned: set[Path] = {output_root / BUILD_MANIFEST_FILE, output_root / MANAGED_FILE}
    for bank, algorithm_name, target_root in _build_targets(algorithms, output_root):
        for variant in variants:
            destination = _variant_output_dir(target_root, variant)
            outputs = set(variant.get("outputs", []))
            if variant["kind"] == "pcb":
                base_name = _target_base_name(panel, bank, algorithm_name, variant["id"])
                planned.update(
                    {
                        destination / f"{base_name}.kicad_pcb",
                        destination / f"{base_name}.kicad_pro",
                        destination / "fabrication.json",
                        destination / GENERATED_LICENSE_FILE,
                    }
                )
            elif variant["kind"] == "overlay":
                if "print_svg" in outputs:
                    planned.add(destination / "print-1to1.svg")
                if "print_pdf" in outputs:
                    planned.add(destination / "print-1to1.pdf")
                if "cut_svg" in outputs:
                    planned.add(destination / "cut.svg")
            elif variant["kind"] == "metal":
                if "machining_dxf" in outputs:
                    planned.add(destination / "machining.dxf")
                if "artwork_svg" in outputs:
                    planned.add(destination / "artwork.svg")
            else:
                raise ValueError(
                    f"{variant['_source']}: unsupported variant kind {variant['kind']!r}"
                )
    return planned


def _fail_on_existing_outputs(planned_files: Iterable[Path]) -> None:
    """Reject a build before writing anything when any planned output already exists."""

    collisions = sorted(path for path in planned_files if path.exists())
    if collisions:
        first = collisions[0]
        raise FileExistsError(
            f"output file already exists: {first}; rerun with --force to replace "
            "panelgen-managed outputs"
        )


def build(
    panel_path: str | Path,
    output_directory: str | Path,
    *,
    algorithms_path: str | Path | None = None,
    variants_directory: str | Path | None = None,
    force: bool = False,
):
    """Generate a static or algorithmic panel using explicit or built-in variants."""

    panel_source = Path(panel_path)
    algorithms_source = Path(algorithms_path) if algorithms_path is not None else None
    variants_source = Path(variants_directory) if variants_directory is not None else None
    panel = load_panel(panel_source)
    algorithms = _load_algorithms(algorithms_source)
    variants = _load_variants(variants_source)
    output_root = Path(output_directory).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    planned_files = _planned_files(panel, algorithms, variants, output_root)
    if force:
        _remove_managed_outputs(output_root)
    else:
        _fail_on_existing_outputs(planned_files)

    metadata = make_generation_metadata(panel_source)
    algorithm_count = 0
    generated_variant_ids: set[str] = set()
    managed_roots: set[Path] = set()

    for bank, algorithm_name, target_root in _build_targets(algorithms, output_root):
        if algorithm_name:
            algorithm_count += 1
        for variant in variants:
            destination = _variant_output_dir(target_root, variant)
            managed_roots.add(destination)
            outputs = set(variant.get("outputs", []))
            if variant["kind"] == "pcb":
                base_name = _target_base_name(panel, bank, algorithm_name, variant["id"])
                render_board(
                    panel,
                    bank,
                    algorithm_name,
                    variant,
                    destination / f"{base_name}.kicad_pcb",
                    metadata,
                )
                render_project(
                    panel,
                    bank,
                    algorithm_name,
                    variant,
                    destination / f"{base_name}.kicad_pro",
                    metadata,
                )
                (destination / "fabrication.json").write_text(
                    json.dumps(variant.get("fabrication", {}), indent=2) + "\n",
                    encoding="utf-8",
                )
                (destination / GENERATED_LICENSE_FILE).write_text(
                    generated_license_document(panel.raw, metadata), encoding="utf-8"
                )
            elif variant["kind"] == "overlay":
                if "print_svg" in outputs:
                    draw_svg(panel, bank, algorithm_name, destination / "print-1to1.svg")
                if "print_pdf" in outputs:
                    draw_pdf(panel, bank, algorithm_name, destination / "print-1to1.pdf")
                if "cut_svg" in outputs:
                    draw_svg(
                        panel, bank, algorithm_name, destination / "cut.svg", cut_only=True
                    )
            elif variant["kind"] == "metal":
                if "machining_dxf" in outputs:
                    draw_dxf(panel, destination / "machining.dxf")
                if "artwork_svg" in outputs:
                    draw_svg(
                        panel,
                        bank,
                        algorithm_name,
                        destination / "artwork.svg",
                        artwork_only=True,
                    )
            generated_variant_ids.add(variant["id"])

    manifest = {
        "schema": "eurorack-panel-build/v1",
        "generator": "eurorack-panelgen",
        "generator_version": GENERATOR_VERSION,
        "generated_at": metadata.iso_timestamp,
        "panel": panel.id,
        "algorithm_count": algorithm_count,
        "bank_count": len(algorithms["banks"]) if algorithms is not None else 0,
        "variants": sorted(generated_variant_ids),
        "source": {
            "panel": str(panel_source),
            "algorithms": str(algorithms_source) if algorithms_source is not None else None,
            "variants": str(variants_source) if variants_source is not None else "builtin:kicad-standard",
        },
    }
    manifest_path = output_root / BUILD_MANIFEST_FILE
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    managed_roots.add(manifest_path)
    _write_managed_paths(output_root, managed_roots)
    return panel


def main(argv: list[str] | None = None) -> None:
    """Parse command-line arguments and dispatch the selected panelgen command."""

    parser = argparse.ArgumentParser(prog="panelgen")
    parser.add_argument("--version", action="version", version=f"%(prog)s {GENERATOR_VERSION}")
    subcommands = parser.add_subparsers(dest="command", required=True)

    build_parser = subcommands.add_parser("build", help="generate all configured panel variants")
    build_parser.add_argument("--panel", required=True, help="panel YAML definition")
    build_parser.add_argument(
        "--algorithms", help="optional algorithm/bank YAML definition"
    )
    build_parser.add_argument(
        "--variants",
        help="optional variant directory; defaults to the built-in KiCad Standard PCB variant",
    )
    build_parser.add_argument(
        "--output-dir",
        "--out",
        dest="output_dir",
        required=True,
        help="host-selected output directory",
    )
    build_parser.add_argument(
        "--force",
        action="store_true",
        help="replace only outputs previously managed by panelgen",
    )

    validate_parser = subcommands.add_parser("validate", help="validate a panel YAML definition")
    validate_parser.add_argument("--panel", required=True)

    gerber_parser = subcommands.add_parser(
        "export-gerbers",
        help="run KiCad DRC and create timestamped Gerber/drill ZIP packages",
    )
    gerber_parser.add_argument("--root", required=True, help="generated tree containing .kicad_pcb files")
    gerber_parser.add_argument("--force", action="store_true", help="replace same-named ZIP packages")

    arguments = parser.parse_args(argv)
    if arguments.command == "build":
        build(
            arguments.panel,
            arguments.output_dir,
            algorithms_path=arguments.algorithms,
            variants_directory=arguments.variants,
            force=arguments.force,
        )
    elif arguments.command == "validate":
        panel = load_panel(arguments.panel)
        font_path = resolve_font_file(panel)
        print(
            f"{panel.id}: valid ({panel.width_mm} x {panel.height_mm} mm); "
            f"font: {font_path}"
        )
    elif arguments.command == "export-gerbers":
        for archive in export_tree_gerbers(arguments.root, force=arguments.force):
            print(archive)


if __name__ == "__main__":
    main()
