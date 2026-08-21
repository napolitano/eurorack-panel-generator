# Getting Started

This guide goes from a fresh source checkout to a generated, directly openable KiCad front-panel
project and then to timestamped Gerber/drill ZIP packages.

The project is currently **unreleased / pre-alpha**. Review generated manufacturing files before
ordering hardware.

## 1. Requirements

For YAML validation and vector/KiCad source generation:

- Python 3.11 or newer,
- the runtime Python dependencies from `pyproject.toml`,
- every font referenced by your panel definition.

For PCB manufacturing export:

- KiCad 10.x with `kicad-cli` available on `PATH`.

The Drift example expects Ubuntu Medium. On Ubuntu CI hosts the repository installs
`fonts-ubuntu-classic` explicitly. On Windows and macOS, panelgen discovers installed TTF/OTF fonts
without requiring `fontconfig`. If Ubuntu Medium is not installed, configure `fonts.<id>.file` with an
exact font file path before building.

## 2. Run directly from source

Editable installation is convenient but not required. From the generator repository root:

```bash
python -m pip install PyYAML reportlab ezdxf svgwrite fonttools shapely
python panelgen.py --version
```

`panelgen.py` adds the local `src/` directory to Python's import path, so source edits take effect on
the next invocation.

For development/testing dependencies instead:

```bash
python -m pip install -e ".[dev]"
```

## 3. Inspect the input model

A normal project keeps generator inputs outside the generator itself:

```text
my-module/
├── frontpanel/
│   ├── panel.yaml
│   ├── algorithms.yaml
│   ├── variants/
│   │   ├── pcb-standard.yaml
│   │   ├── pcb-enig.yaml
│   │   ├── overlay.yaml
│   │   └── metal.yaml
│   └── fonts/                  # optional project-owned font files
├── tools/
│   └── eurorack-panel-generator/
└── build/
```

`panel.yaml` is the only mandatory design input. `algorithms.yaml` is optional and supplies a text matrix only for algorithm-specific panels. `variants/` is optional and maps semantic artwork to custom manufacturing/output policies; without it, panelgen uses KiCad Standard.

Read the [YAML Reference](yaml-reference.md) before creating a production definition.

## 4. Validate the panel

From a generator checkout:

```bash
python panelgen.py validate --panel examples/drift/panel.yaml
```

Installed CLI equivalent:

```bash
panelgen validate --panel frontpanel/panel.yaml
```

Validation checks the panel format, actual dimensions, the exact render font, mechanical containment
and collisions, jack semantics, output backing, connection references and generated-file licensing
settings. It prints the resolved font file so host-specific font problems are caught before a full
variant build starts.

## 5. Generate a static panel

For a panel without algorithm-specific identities or custom variants:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanel
```

That produces one directly openable KiCad Standard project below `build/frontpanel/kicad/standard/`. No dummy algorithm file and no variant directory are necessary.

## 6. Generate the Drift example

```bash
python panelgen.py build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

The current example produces seven banks × four algorithms and dynamically applies every variant file.

A PCB result contains a matching pair:

```text
.../pcb/standard/
├── drift-classic-perlin-pcb-standard.kicad_pro
├── drift-classic-perlin-pcb-standard.kicad_pcb
├── fabrication.json
└── LICENSE-GENERATED.md
```

Open the `.kicad_pro` file directly in KiCad. No original/template KiCad project is required.

## 7. Understand overwrite safety

Panelgen does not overwrite planned outputs by default.

Running the same build again into the same directory returns an error such as:

```text
output file already exists: ...; rerun with --force to replace panelgen-managed outputs
```

To intentionally rebuild:

```bash
python panelgen.py build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels \
  --force
```

`--force` does **not** grant permission to erase the whole output directory. Panelgen stores
`.eurorack-panelgen-managed.json` and removes only paths it previously recorded as its own outputs.
Unmanaged host files are preserved.

## 8. Inspect generated KiCad provenance

Each generated board contains a `Cmts.User` (`User.Comments`) block outside the physical panel. It
starts 5 mm to the right of the panel edge and is top-aligned. It records:

- generator name and development version,
- UTC generation timestamp,
- source `panel.yaml` path,
- generated-design license,
- MOQ additional permission when enabled.

These comments are outside `Edge.Cuts`; they are project documentation, not panel artwork.

## 9. Export manufacturing files

With KiCad 10.x installed:

```bash
python panelgen.py export-gerbers --root build/drift-frontpanels
```

or:

```bash
./scripts/export_kicad.sh build/drift-frontpanels
```

For every generated board, panelgen asks KiCad to:

1. run PCB DRC with violations treated as failure,
2. export the configured Gerber layer set,
3. export Excellon drill data and a PDF drill map,
4. package the results into a ZIP.

The package and every manufacturing member use one UTC timestamp, for example:

```text
drift-classic-perlin-pcb-standard-gerbers-20260821T011700Z.zip
```

The ZIP contains names such as:

```text
drift-classic-perlin-pcb-standard-20260821T011700Z-F_Cu.gtl
...
drift-classic-perlin-pcb-standard-20260821T011700Z.drl
```

No loose Gerber directory is retained by the exporter.

If the same timestamped ZIP already exists, the entire tree export is rejected before KiCad begins.
Use `--force` only when replacing that exact manufacturing package is intentional.

For reproducible automation, set `SOURCE_DATE_EPOCH`; panelgen uses it for generation and manufacturing
timestamps.

## 10. Build your own project

Start by copying the YAML examples, not generated CAD:

```bash
mkdir -p frontpanel/variants
cp examples/drift/panel.yaml frontpanel/panel.yaml
cp examples/drift/algorithms.yaml frontpanel/algorithms.yaml
cp examples/drift/variants/*.yaml frontpanel/variants/
```

Then change, in this order:

1. `panel.id`, `panel.name`, HP/actual width and panel thickness;
2. font registry and identity positions;
3. mechanical element centers and opening diameters from actual component drawings/PCB coordinates;
4. visible knob/cap sizes used for label clearance;
5. jack `direction` and any `connection` blocks;
6. output backing, if desired;
7. generated-file license holder/policy;
8. algorithm matrix;
9. manufacturing variants.

Validate after each mechanical edit. Do not use a successful preview as evidence that a physical
opening is correct.

## 11. Recommended production flow

```text
edit YAML
   ↓
panelgen validate
   ↓
tests/review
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

For embedding the tool in a module repository, use the dedicated
[Best-Practice Submodule Integration](https://github.com/napolitano/eurorack-panel-generator/blob/main/integration/README.md) guide.

## Static panel with reusable SVG artwork

For a static module with no algorithms and no custom manufacturing variants, only `panel.yaml` is required. External artwork stays next to that file:

```text
frontpanel/
├── panel.yaml
└── assets/
    ├── icon-a.svg
    └── icon-b.svg
```

Build it with the built-in KiCad Standard variant:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanel
```

The Quantizer example under `examples/quantizer/` is a complete reference for this pattern, including ring graphics and SVG pictograms extracted from a legacy Python faceplate generator.

<p align="center">
  From Munich with 🖤
</p>
