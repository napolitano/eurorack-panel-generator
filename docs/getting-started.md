# Getting Started

This guide starts with the normal case: a single declaratively described Eurorack panel. Optional build matrices and manufacturing variants are introduced only after that base workflow is clear.

The project is currently **unreleased / pre-alpha**. Review generated manufacturing files before ordering hardware.

## 1. Requirements

For YAML validation and vector/KiCad source generation:

- Python 3.11 or newer;
- the runtime Python dependencies from `pyproject.toml`;
- every font referenced by your panel definition.

For PCB manufacturing export:

- KiCad 10.x with `kicad-cli` available on `PATH`, or an equivalent pinned container.

Panelgen resolves exact fonts and does not silently substitute another family when glyph geometry matters. On Windows and macOS it can discover installed TTF/OTF fonts without `fontconfig`; a project can also reference an exact font file through `fonts.<id>.file`.

## 2. Run directly from source

Editable installation is convenient but not required. From the generator repository root:

```bash
python -m pip install PyYAML reportlab ezdxf svgwrite fonttools shapely
python panelgen.py --version
```

`panelgen.py` adds the local `src/` directory to Python's import path, so source edits take effect on the next invocation.

For development/testing dependencies instead:

```bash
python -m pip install -e ".[dev]"
```

## 3. Understand the project inputs

A typical host repository looks like this:

```text
my-module/
├── frontpanel/
│   ├── panel.yaml                  # required
│   ├── assets/                     # optional SVG/font assets
│   ├── alternatives.yaml             # optional panel alternatives
│   └── variants/                   # optional output policies
├── tools/
│   └── eurorack-panel-generator/  # optional pinned submodule
└── build/
```

Only `panel.yaml` is mandatory.

- Add `assets/` when the panel references external artwork or project-owned fonts.
- Add `alternatives.yaml` only when one mechanical design intentionally produces multiple labeled editions.
- Add `variants/` only when the built-in KiCad Standard output is not sufficient.

## 4. Start from the static Quantizer example

The Quantizer fixture is the clearest complete example of the normal static workflow:

```bash
python panelgen.py validate --panel examples/FreeModular/Quantizer/panel.yaml

python panelgen.py build \
  --panel examples/FreeModular/Quantizer/panel.yaml \
  --output-dir build/quantizer
```

It requires no panel alternatives and no explicit variant directory. It also demonstrates external SVG pictograms, circle artwork, free-standing text, and per-label typography.

The generated tree contains one directly openable KiCad Standard project.

## 5. Create your own static panel

Create a project-owned source directory:

```text
frontpanel/
└── panel.yaml
```

At minimum, define the panel, a font registry, style, identity, and the physical elements. Use the [Complete YAML Reference](yaml-reference.md) as the normative field reference.

Validate continuously:

```bash
python panelgen.py validate --panel frontpanel/panel.yaml
```

Then build:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanel
```

Without `--variants`, panelgen uses the built-in **KiCad Standard** policy. Without `--alternatives`, exactly one panel is generated.

## 6. Add reusable vector artwork when needed

Keep SVG assets beside the panel source:

```text
frontpanel/
├── panel.yaml
└── assets/
    ├── symbol.svg
    └── mode-icon.svg
```

Reference them from `panel.yaml` rather than embedding large path strings in code. Asset paths are relative to the panel source tree and are validated to remain portable.

## 7. Add custom output variants only when needed

A static panel can be rendered through several output policies:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --variants frontpanel/variants \
  --output-dir build/frontpanel
```

Typical explicit variants are standard PCB, ENIG PCB, overlay, and metal fabrication. See [Variant Definitions](variants.md).

## 8. Add a alternative set only when the product needs one

If one mechanical panel design intentionally produces multiple labeled identities, supply `alternatives.yaml`:

```bash
python panelgen.py build \
  --panel examples/FreeModular/Drift/panel.yaml \
  --alternatives examples/FreeModular/Drift/alternatives.yaml \
  --variants examples/FreeModular/Drift/variants \
  --output-dir build/matrix-example
```

The Drift example exists to exercise this optional matrix path and multiple variants. It is an advanced fixture, not the default mental model for panelgen.

## 9. Understand overwrite safety

Panelgen does not overwrite planned outputs by default. Running the same build into an occupied destination returns an error such as:

```text
output file already exists: ...; rerun with --force to replace panelgen-managed outputs
```

To intentionally rebuild:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanel \
  --force
```

`--force` does **not** grant permission to erase the entire output directory. Panelgen records managed paths in `.eurorack-panelgen-managed.json` and removes only those outputs.

## 10. Inspect the generated KiCad project

Open the generated `.kicad_pro` directly in KiCad. No original/template KiCad project is required.

A generated board includes:

- the panel on the KiCad sheet;
- the grid origin aligned to the physical upper-left panel origin;
- native KiCad title-block metadata;
- build-specific project variables;
- a provenance/license block on `Cmts.User`, outside `Edge.Cuts`.

The project remains editable and reviewable even though it is generated.

## 11. Export manufacturing files

With KiCad 10.x available:

```bash
python panelgen.py export-gerbers --root build/frontpanel
```

For every generated PCB, panelgen asks KiCad to:

1. run DRC with error-severity violations treated as failure;
2. export the configured Gerber layers;
3. export Excellon drill data and a PDF drill map;
4. package the result into a timestamped ZIP.

A static project might produce:

```text
my-module-kicad-standard-gerbers-20260821T011700Z.zip
```

No loose Gerber directory is retained by the exporter.

If the same timestamped ZIP already exists, export is rejected unless `--force` is explicit. For reproducible automation, set `SOURCE_DATE_EPOCH`.

## 12. Recommended production flow

```text
edit panel.yaml / assets
        ↓
panelgen validate
        ↓
review / tests
        ↓
panelgen build
        ↓
open generated .kicad_pro in KiCad
        ↓
kicad-cli DRC + timestamped Gerber ZIP
        ↓
independent manufacturing review
        ↓
order
```

For a catalog of static, multi-variant, and alternative-derived configurations, see [Examples and Usage Patterns](examples.md). For embedding panelgen in a module repository, use the [Best-Practice Submodule Integration](https://github.com/napolitano/eurorack-panel-generator/blob/main/integration/README.md) guide.

<p align="center">
  From Munich with 🖤
</p>
