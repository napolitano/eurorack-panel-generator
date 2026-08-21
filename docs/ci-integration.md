# CI Integration

The intended automation sequence is source validation → tests → panel generation → KiCad DRC/export →
timestamped manufacturing ZIP artifact.

## Host-repository example

```yaml
name: Front panels

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  frontpanels:
    timeout-minutes: 30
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

      - name: Install panel font and generator
        run: |
          sudo apt-get update
          sudo apt-get install -y fonts-ubuntu-classic
          python -m pip install -e ./tools/eurorack-panel-generator

      - name: Generate
        run: |
          panelgen validate --panel frontpanel/panel.yaml
          panelgen build \
            --panel frontpanel/panel.yaml \
            --output-dir "$GITHUB_WORKSPACE/build/frontpanels"

          # Add --alternatives and/or --variants only when this host project uses them.

      - name: KiCad DRC and Gerber ZIP export
        run: |
          FONT_FILE="$(fc-match -f '%{file}' 'Ubuntu:style=Medium')"
          FONT_DIR="$(dirname "$FONT_FILE")"
          docker run --rm \
            -u "$(id -u):$(id -g)" \
            -e HOME=/tmp \
            -v "$PWD:/work" \
            -v "$FONT_DIR:$FONT_DIR:ro" \
            -w /work \
            kicad/kicad:10.0.5 \
            bash -lc 'fc-cache -f >/dev/null 2>&1 || true; bash ./tools/eurorack-panel-generator/scripts/export_kicad.sh build/frontpanels'

      - uses: actions/upload-artifact@v7
        with:
          name: frontpanels
          path: build/frontpanels/
          if-no-files-found: error
```

The helper script resolves the generator repository relative to itself and invokes its checked-in `panelgen.py`, so the KiCad container does not depend on Python packages installed only on the host. For a host project with optional matrix/variant inputs, add those CLI flags explicitly rather than creating placeholders.

## Reproducible timestamps

CI can set `SOURCE_DATE_EPOCH` to a source revision timestamp. Both generated provenance and Gerber ZIP
names then use the same reproducible UTC basis.

## Artifact policy

Do not commit normal `build/` output. CI artifacts keep reviewable generated projects and manufacturing
ZIPs available without turning source history into a binary artifact store. Release workflows can later
attach reviewed ZIPs plus checksums.

## Generator repository CI

This repository itself gates:

- compilation;
- Ruff static checks;
- source-docstring contract;
- repository/docs/YAML schema contract;
- Doxygen generation and footer injection;
- ShellCheck;
- Python 3.11–3.14 tests;
- branch coverage;
- package build/Twine validation;
- wheel smoke test;
- representative static-panel generation and advanced matrix/variant generation;
- KiCad 10 DRC;
- timestamped Gerber/drill ZIP contract;
- CodeQL.

## Wiki synchronization

The Wiki sync is separate because GitHub Wikis are separate Git repositories. `docs/` remains canonical.
The workflow first tries `GITHUB_TOKEN`; when GitHub refuses access to the separate Wiki Git remote, it
uses the repository secret `WIKI_PUSH_TOKEN`. The latter must contain a repository-scoped token with
Contents read/write permission. A missing token is therefore not confused with an uninitialized Wiki.

<p align="center">
  From Munich with 🖤
</p>
