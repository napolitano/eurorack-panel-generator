# Best-Practice Integration into a Eurorack Project

This is the recommended layout when `eurorack-panel-generator` is consumed as a Git submodule by a module repository.

## Repository layout

```text
my-eurorack-module/
├── frontpanel/
│   ├── panel.yaml
│   ├── alternatives.yaml              # optional
│   └── variants/                    # optional
│       ├── pcb-standard.yaml
│       ├── pcb-enig.yaml
│       ├── overlay.yaml
│       └── metal.yaml
├── tools/
│   └── eurorack-panel-generator/   # pinned Git submodule
├── build/
│   └── frontpanels/                # generated; normally gitignored
└── .github/workflows/
    └── frontpanel.yml
```

The host repository owns every project-specific YAML file. The submodule owns only the generator implementation. Generated output is never used as source input.

## Add and pin the submodule

```bash
git submodule add https://github.com/napolitano/eurorack-panel-generator.git tools/eurorack-panel-generator
git submodule update --init --recursive
```

The host repository records the exact generator commit. Update intentionally:

```bash
git -C tools/eurorack-panel-generator fetch origin
git -C tools/eurorack-panel-generator checkout <reviewed-commit>
git add tools/eurorack-panel-generator
git commit -m "chore(frontpanel): update panel generator"
```

Do not track the submodule's moving branch implicitly in production CI.

## Install from the checked-out source

```bash
python -m pip install -e ./tools/eurorack-panel-generator
```

For local generator development, the host can call the submodule entry point directly:

```bash
python ./tools/eurorack-panel-generator/panelgen.py validate --panel ./frontpanel/panel.yaml
```

## Validate and build

```bash
panelgen validate --panel ./frontpanel/panel.yaml
```

For a static panel, this is the complete build command:

```bash
panelgen build \
  --panel ./frontpanel/panel.yaml \
  --output-dir ./build/frontpanels
```

It uses the built-in KiCad Standard PCB variant. Add `--alternatives` only when the panel has alternative-derived identity labels, and add `--variants` only when the project needs explicit alternate output policies:

```bash
panelgen build \
  --panel ./frontpanel/panel.yaml \
  --alternatives ./frontpanel/alternatives.yaml \
  --variants ./frontpanel/variants \
  --output-dir ./build/frontpanels
```

A second build targeting existing generated filenames fails by default. Replace only generator-owned files explicitly:

```bash
panelgen build \
  --panel ./frontpanel/panel.yaml \
  --output-dir ./build/frontpanels \
  --force
```

`--force` does not grant permission to delete arbitrary host files. It removes only paths recorded in `.eurorack-panelgen-managed.json`.

## Export manufacturing ZIPs

After the generated `.kicad_pcb` files have been reviewed:

```bash
panelgen export-gerbers --root ./build/frontpanels
```

Each board is DRC-checked by KiCad and exported into one timestamped ZIP. The Gerber/drill members inside the archive use the same timestamped basename. No loose Gerber directory is retained.

## GitHub Actions

A minimal host workflow is:

```yaml
name: Front panel

on:
  push:
    paths:
      - "frontpanel/**"
      - ".gitmodules"
      - "tools/eurorack-panel-generator"
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: true
          persist-credentials: false

      - uses: actions/setup-python@v7
        with:
          python-version: "3.13"
          cache: pip
          cache-dependency-path: tools/eurorack-panel-generator/pyproject.toml

      - name: Install generator and panel font
        run: |
          sudo apt-get update
          sudo apt-get install -y fonts-ubuntu-classic
          python -m pip install -e ./tools/eurorack-panel-generator

      - name: Validate and generate
        run: |
          panelgen validate --panel frontpanel/panel.yaml
          panelgen build \
            --panel frontpanel/panel.yaml \
            --output-dir build/frontpanels

          # Add --alternatives and/or --variants only if this module uses them.

      - uses: actions/upload-artifact@v7
        with:
          name: frontpanels
          path: build/frontpanels
          if-no-files-found: error
```

For Gerber export, run `panelgen export-gerbers` in an environment where `kicad-cli` is available, or use the same pinned KiCad container strategy as this repository's own CI.

## Configuration ownership

Keep the following in the host repository:

- panel dimensions and openings,
- labels and fonts,
- control-to-jack connections,
- generated-file licensing metadata,
- optional build-matrix lists,
- manufacturing variants.

Do not patch the generator merely to customize one module. A project-specific requirement should first be expressed in YAML; generator code should change only when the capability is reusable across Eurorack projects.

## Release discipline

For a module release, pin every input actually used:

1. the host repository commit,
2. the submodule commit,
3. `panel.yaml`,
4. `alternatives.yaml` when present,
5. explicit variant YAML files when present.

Store checksums of the final timestamped Gerber ZIPs with the release artifacts. This makes the manufactured panel traceable back to reviewed source and generator code.

<p align="center">
  From Munich with 🖤
</p>
