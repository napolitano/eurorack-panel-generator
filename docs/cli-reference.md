# CLI Reference

`eurorack-panelgen` exposes the `panelgen` command when installed and the equivalent `panelgen.py`
entry point when running directly from a source checkout.

The project is unreleased. Command names and options are documented as the current development
contract, not as a stable compatibility promise.

## Version

```bash
panelgen --version
```

The development build currently reports a PEP 440 development version such as `0.1.0.dev0`.

## `validate`

Validate the panel definition and its semantic geometry:

```bash
panelgen validate --panel frontpanel/panel.yaml
```

Arguments:

| Option | Required | Meaning |
| --- | --- | --- |
| `--panel PATH` | yes | Panel YAML definition. |

A successful command prints the resolved physical width and height. Validation currently covers the
panel model. Algorithm and variant files are loaded and checked when `build` runs.

## `build`

Generate every configured algorithm × variant combination:

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --algorithms frontpanel/algorithms.yaml \
  --variants frontpanel/variants \
  --output-dir build/frontpanels
```

Arguments:

| Option | Required | Meaning |
| --- | --- | --- |
| `--panel PATH` | yes | Panel YAML definition. |
| `--algorithms PATH` | yes | Bank/algorithm matrix YAML. |
| `--variants DIR` | yes | Directory containing variant `*.yaml` files. |
| `--output-dir DIR` | yes | Caller-owned root beneath which generated files are written. |
| `--out DIR` | yes | Alias for `--output-dir`. |

Variant definitions are discovered dynamically. The command does not contain a fixed list of variant
names.

## Output ownership

`build` creates a marker at:

```text
<output-dir>/.eurorack-panelgen-managed.json
```

Before a subsequent build, only paths recorded in that marker are removed. The output root itself is
never recursively deleted. Absolute variant destinations and destinations containing `..` are
rejected.

This behavior is part of the submodule-integration safety contract: a host repository may place other
artifacts in the same parent output directory without granting the generator ownership of them.

## Exit behavior

The CLI returns a non-zero process status when parsing, validation, variant discovery, font resolution,
or generation raises an error. CI should treat any non-zero status as a hard failure.

KiCad DRC and Gerber/drill export are intentionally separate from `panelgen build`; use
`scripts/export_kicad.sh` or an equivalent host-specific KiCad CLI step after generation.

## Running without installing the CLI

From a source checkout:

```bash
python panelgen.py validate --panel examples/drift/panel.yaml

python panelgen.py build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

`panelgen.py` adds the local `src/` directory to Python's import path. Runtime dependencies must still
be installed.

## Windows PowerShell

The same commands work on Windows. A single-line form avoids shell-continuation differences:

```powershell
python .\panelgen.py build --panel .\examples\drift\panel.yaml --algorithms .\examples\drift\algorithms.yaml --variants .\examples\drift\variants --output-dir .\build\drift-frontpanels
```

The Python generation step does not require KiCad. For manufacturing export on Windows, invoke the
installed `kicad-cli.exe` directly or run the provided shell export helper from an environment such as
Git Bash or WSL.
