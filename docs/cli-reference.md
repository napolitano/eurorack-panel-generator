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

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --algorithms frontpanel/algorithms.yaml \
  --variants frontpanel/variants \
  --output-dir build/frontpanels
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--panel PATH` | yes | Panel YAML definition. |
| `--algorithms PATH` | yes | `eurorack-panel-algorithms/v1` bank/algorithm matrix. |
| `--variants DIR` | yes | Directory whose direct `*.yaml` children define variants. |
| `--output-dir DIR` | yes | Caller-selected output root. |
| `--out DIR` | yes | Alias for `--output-dir`. |
| `--force` | no | Replace only outputs previously registered as panelgen-managed. |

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

```bash
python panelgen.py validate --panel examples/drift/panel.yaml
python panelgen.py build --panel examples/drift/panel.yaml --algorithms examples/drift/algorithms.yaml --variants examples/drift/variants --output-dir build/drift-frontpanels
python panelgen.py export-gerbers --root build/drift-frontpanels
```

## Windows PowerShell

```powershell
python .\panelgen.py validate --panel .\examples\drift\panel.yaml

python .\panelgen.py build --panel .\examples\drift\panel.yaml --algorithms .\examples\drift\algorithms.yaml --variants .\examples\drift\variants --output-dir .\build\drift-frontpanels
```

The generation step is pure Python. Manufacturing export additionally requires KiCad's
`kicad-cli.exe` to be available through `PATH` (or an equivalent containerized invocation).

<p align="center">
  From Munich with 🖤
</p>
