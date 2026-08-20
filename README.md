# Eurorack Panel Generator

[![CI](https://github.com/napolitano/eurorack-panel-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/napolitano/eurorack-panel-generator/actions/workflows/ci.yml)
[![CodeQL](https://github.com/napolitano/eurorack-panel-generator/actions/workflows/codeql.yml/badge.svg)](https://github.com/napolitano/eurorack-panel-generator/actions/workflows/codeql.yml)
[![Status: unreleased](https://img.shields.io/badge/status-unreleased-orange)](CHANGELOG.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![KiCad 10.x](https://img.shields.io/badge/KiCad-10.x-314CB0?logo=kicad&logoColor=white)](docs/manufacturing.md)
[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue)](LICENSE.md)

**Eurorack Panel Generator** (`eurorack-panelgen`) turns a declarative YAML panel definition into
reproducible front-panel manufacturing assets. It is built for Eurorack projects that want panel
geometry to be reviewable source code rather than a manually maintained collection of CAD copies.

> **Project status:** unreleased / pre-alpha. The file formats, schema, CLI, and generated geometry
> may still change before `0.1.0`. Do not treat the current development version as a stable
> manufacturing contract without reviewing the generated files yourself.

## What it generates

A single panel definition can produce:

- fresh KiCad PCB projects (`.kicad_pcb` + `.kicad_pro`),
- standard FR4 front-panel variants,
- ENIG artwork variants with intentional exposed-copper graphics,
- print-ready 1:1 PDF and SVG overlays,
- cut-path SVGs,
- DXF machining geometry for metal panels,
- vector artwork for metal printing/engraving workflows,
- deterministic manifests suitable for CI and release packaging.

Gerber and drill files are exported by **KiCad itself**, not by a custom Gerber writer.

## Design goals

- **One source of truth:** mechanical and visual intent lives in YAML.
- **Exact geometry:** coordinates and diameters are expressed in millimeters from the panel's upper-left corner.
- **Manufacturing separation:** panel intent is independent from standard PCB, ENIG, overlay, or metal output policy.
- **CI first:** the same inputs should produce the same output locally and in automation.
- **Safe embedding:** the generator can live as a Git submodule and writes only to an explicitly selected output directory.
- **No hidden CAD dependency:** no original or template KiCad board is required as input.
- **No silent typography fallback:** requested fonts must resolve exactly.

## Quick start

Requirements:

- Python 3.11 or newer,
- the fonts referenced by your panel definition,
- KiCad 10.x only when you want DRC/Gerber/drill export.

Run directly from a source checkout:

```bash
python -m pip install -e ".[dev]"

python panelgen.py validate \
  --panel examples/drift/panel.yaml

python panelgen.py build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

Or install the CLI and use `panelgen` directly:

```bash
python -m pip install -e .

panelgen build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

The Drift example builds seven banks × four algorithms and dynamically discovers every YAML variant
in `examples/drift/variants/`.

## Use as a Git submodule

Recommended host layout:

```text
my-module/
├── frontpanel/
│   ├── panel.yaml
│   ├── algorithms.yaml
│   └── variants/
├── tools/
│   └── eurorack-panel-generator/   # Git submodule
└── build/
    └── frontpanels/                # generated output
```

```bash
git submodule add \
  https://github.com/napolitano/eurorack-panel-generator.git \
  tools/eurorack-panel-generator

git submodule update --init --recursive

python -m pip install -e ./tools/eurorack-panel-generator

panelgen build \
  --panel ./frontpanel/panel.yaml \
  --algorithms ./frontpanel/algorithms.yaml \
  --variants ./frontpanel/variants \
  --output-dir ./build/frontpanels
```

`--output-dir` is mandatory. The generator never recursively deletes that directory; it tracks and
replaces only paths it owns.

## Documentation

The repository documentation is the canonical source. The GitHub Wiki is generated from these files.

- [Getting started](docs/getting-started.md)
- [CLI reference](docs/cli-reference.md)
- [Core concepts](docs/concepts.md)
- [YAML reference](docs/yaml-reference.md)
- [Variant definitions](docs/variants.md)
- [Manufacturing outputs](docs/manufacturing.md)
- [Git submodule integration](docs/submodule-integration.md)
- [CI integration](docs/ci-integration.md)
- [Architecture](docs/architecture.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Development and testing](docs/development.md)
- [FAQ](docs/faq.md)
- [Engineering references](docs/references.md)

## Current scope

The unreleased implementation currently focuses on **3U Eurorack**. It supports circular openings,
standardized labels, potentiometer/encoder visible-diameter clearance, jack input/output semantics,
custom font registration, Bézier artwork, inverse output-jack treatment, and four manufacturing/output
families demonstrated by the Drift example.

Planned but not yet part of the stable contract include 1U profiles, automatic scale rendering,
algorithm glyphs, additional element types, and a future PCB-to-YAML derivation workflow.

## Quality gates

Pull requests are expected to pass:

- Ruff critical static checks,
- repository/documentation consistency checks,
- tests across Python 3.11–3.14,
- branch coverage threshold,
- Python package build and metadata validation,
- full Drift example generation,
- KiCad 10 DRC plus Gerber/drill export,
- CodeQL analysis.

See [Development](docs/development.md) for exact local commands.

## License

This project is licensed under the **PolyForm Noncommercial License 1.0.0**. See
[`LICENSE.md`](LICENSE.md) and [`NOTICE`](NOTICE).

The license is intentionally noncommercial. It is not an OSI-approved open-source license and does
not grant downstream commercial use rights.

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request. The project is currently
pre-alpha, so changes to the schema and manufacturing semantics receive especially strict review.

Security-sensitive reports should follow [`SECURITY.md`](SECURITY.md), not a public issue.
