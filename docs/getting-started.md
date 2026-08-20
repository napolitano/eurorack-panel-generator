# Getting Started

## Prerequisites

You need:

- Python 3.11 or newer,
- `pip`,
- the fonts referenced by the panel YAML,
- KiCad 10.x only for DRC, Gerber, and drill export.

The generator can create KiCad source files without KiCad being installed. KiCad becomes authoritative
when the generated boards are checked and exported for PCB manufacturing.

## Clone and install

```bash
git clone https://github.com/napolitano/eurorack-panel-generator.git
cd eurorack-panel-generator
python -m pip install -e ".[dev]"
```

If `python -m pip` is unavailable on a normal CPython installation, bootstrap it with:

```bash
python -m ensurepip --upgrade
```

## Validate the Drift example

```bash
panelgen validate --panel examples/drift/panel.yaml
```

A successful validation prints the resolved panel dimensions.

## Build every Drift output

```bash
panelgen build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

The Drift example currently defines 28 algorithms and four dynamically discovered output variants.
The resulting tree is organized by bank and algorithm.

```text
build/drift-frontpanels/
├── manifest.json
├── .eurorack-panelgen-managed.json
├── classic/
│   └── perlin/
│       ├── pcb/
│       │   ├── standard/
│       │   └── enig/
│       ├── overlay/
│       └── metal/
└── ...
```

## Run directly from source

For development you do not need an editable package installation. `panelgen.py` prepends `src/` and
runs the package directly:

```bash
python panelgen.py validate --panel examples/drift/panel.yaml
```

Python runtime dependencies must still be installed.

## Export Gerbers and drill files

If `kicad-cli` is available:

```bash
./scripts/export_kicad.sh build/drift-frontpanels
```

The script finds generated `.kicad_pcb` files, runs KiCad DRC, then exports Gerber and Excellon files
into a `gerbers/` directory next to each board.

## Next steps

Read [Core Concepts](concepts.md) before creating a new panel. Then use the Drift files in
`examples/drift/` as a concrete reference for [YAML](yaml-reference.md) and [variants](variants.md).
