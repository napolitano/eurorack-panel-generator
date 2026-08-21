# CLI Reference

`eurorack-panelgen` exposes `panelgen` when installed. A source checkout provides the equivalent
`python panelgen.py ...` entry point without requiring editable installation.

The CLI is unreleased and may change before `0.1.0`.

## Global: `--version`

```bash
panelgen --version
```

Current development builds report a PEP 440 development version such as `0.1.0.dev0`.

## `validate`

```bash
panelgen validate --panel frontpanel/panel.yaml
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--panel PATH` | yes | `eurorack-panel/v1` panel definition. |

Successful validation prints the resolved physical size. Failures return a non-zero process status.

## `build`

Minimal static-panel build:

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanels
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--panel PATH` | yes | Panel YAML definition. |
| `--alternatives PATH` | no | Optional `eurorack-panel-alternatives/v1` derived-panel override file. Omit it to build the base panel directly. |
| `--variants DIR` | no | Optional directory whose direct `*.yaml` children define variants. Omit it to use the built-in **KiCad Standard** PCB variant. |
| `--output-dir DIR` | yes | Caller-selected output root. |
| `--out DIR` | yes | Alias for `--output-dir`. |
| `--force` | no | Replace only outputs previously registered as panelgen-managed. |

### Build modes

Panelgen supports four combinations without dummy YAML files:

| Alternatives | Variants | Result |
| --- | --- | --- |
| omitted | omitted | One static panel using built-in KiCad Standard. |
| supplied | omitted | Every resolved panel alternative using built-in KiCad Standard. |
| omitted | supplied | One static panel rendered through every supplied variant. |
| supplied | supplied | Every resolved panel alternative rendered through every supplied manufacturing/output variant. |

The built-in KiCad Standard variant is equivalent to:

```yaml
id: kicad-standard
kind: pcb
output_dir: kicad/standard
artwork:
  primary: F.SilkS
  accent: F.SilkS
fabrication:
  soldermask: black
  silkscreen: white
  surface_finish: HASL lead free
```

A static default build writes files such as:

```text
build/frontpanels/kicad/standard/
├── <panel-id>-kicad-standard.kicad_pro
├── <panel-id>-kicad-standard.kicad_pcb
├── fabrication.json
└── LICENSE-GENERATED.md
```

### Collision behavior

Before writing, `build` computes its complete deterministic output set. If any planned file already
exists and `--force` is absent, it aborts before generating anything:

```text
output file already exists: <path>; rerun with --force to replace panelgen-managed outputs
```

With `--force`, panelgen removes only paths recorded in:

```text
<output-dir>/.eurorack-panelgen-managed.json
```

The output directory itself is never recursively deleted, and variant output paths may not be absolute
or escape through `..`.

## `export-gerbers`

```bash
panelgen export-gerbers --root build/frontpanels
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--root DIR` | yes | Generated tree containing `.kicad_pcb` files. |
| `--force` | no | Replace an existing ZIP with the same timestamped filename. |

Requirements: `kicad-cli` must be available on `PATH`.

The command uses one UTC timestamp for the complete invocation. For each board it runs KiCad DRC,
Gerber export, Excellon drill export, and produces a ready-to-transfer ZIP. Gerber, drill, job/report
members and the ZIP carry the timestamp.

Before exporting a tree, panelgen preflights **all** target ZIP filenames. Without `--force`, one
collision aborts the complete export before any board is processed.

For deterministic/reproducible timestamps:

```bash
SOURCE_DATE_EPOCH=1787275020 panelgen export-gerbers --root build/frontpanels
```

## Exit behavior

Parsing, YAML validation, geometry validation, missing fonts, output collisions, missing KiCad, DRC
violations and manufacturing-export failures are hard errors. Automation should treat every non-zero
exit status as a failed build.

## Source-checkout invocation

Static panel — the normal minimum:

```bash
python panelgen.py validate --panel examples/FreeModular/Quantizer/panel.yaml
python panelgen.py build --panel examples/FreeModular/Quantizer/panel.yaml --output-dir build/quantizer
python panelgen.py export-gerbers --root build/quantizer
```

Static panel with explicit variants:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --variants frontpanel/variants \
  --output-dir build/frontpanels
```

Optional panel alternatives + explicit variants:

```bash
python panelgen.py build \
  --panel examples/FreeModular/Drift/panel.yaml \
  --alternatives examples/FreeModular/Drift/alternatives.yaml \
  --variants examples/FreeModular/Drift/variants \
  --output-dir build/matrix-example
```

The last form demonstrates derived panel alternatives. Alternatives may change labels, mechanics, elements, artwork, metadata, or other patchable panel sections; they are not limited to identity text.

## Windows PowerShell

```powershell
python .\panelgen.py validate --panel .\examples\FreeModular\Quantizer\panel.yaml
python .\panelgen.py build --panel .\examples\FreeModular\Quantizer\panel.yaml --output-dir .\build\quantizer

# Optional matrix example:
python .\panelgen.py build `
  --panel .\examples\FreeModular\Drift\panel.yaml `
  --alternatives .\examples\FreeModular\Drift\alternatives.yaml `
  --variants .\examples\FreeModular\Drift\variants `
  --output-dir .\build\matrix-example
```

The generation step is pure Python. Manufacturing export additionally requires KiCad's `kicad-cli.exe` to be available through `PATH` (or an equivalent containerized invocation).

<p align="center">
  From Munich with 🖤
</p>
