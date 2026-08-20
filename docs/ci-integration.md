# CI Integration

The intended production model is: validate source YAML, generate panels, run KiCad DRC/export, then
publish the resulting files as ephemeral CI artifacts until a release process is established.

## Host-repository example

```yaml
name: Front panels

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  frontpanels:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: true

      - uses: actions/setup-python@v7
        with:
          python-version: "3.13"
          cache: pip

      - name: Install configured font
        run: |
          sudo apt-get update
          sudo apt-get install -y fonts-ubuntu-classic

      - name: Install generator
        run: python -m pip install -e ./tools/eurorack-panel-generator

      - name: Validate and generate
        run: |
          panelgen validate --panel ./frontpanel/panel.yaml
          panelgen build \
            --panel ./frontpanel/panel.yaml \
            --algorithms ./frontpanel/algorithms.yaml \
            --variants ./frontpanel/variants \
            --output-dir "$GITHUB_WORKSPACE/build/frontpanels"

      - name: KiCad DRC and manufacturing export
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
            bash -lc 'fc-cache -f >/dev/null 2>&1 || true; ./tools/eurorack-panel-generator/scripts/export_kicad.sh build/frontpanels'

      - uses: actions/upload-artifact@v7
        with:
          name: frontpanels
          path: build/frontpanels/
          if-no-files-found: error
```

## Pinning

For a host repository, the preferred generator pin is the Git submodule commit itself. For external
GitHub Actions, Dependabot is configured in this repository to surface new action versions for review.

## Branch protection

For this repository, configure the default branch to require the aggregate `CI / Gate` status before
merge. CodeQL can be required separately if your repository settings expose its analysis status as a
required check.

## Generated files

Do not commit `build/` during normal development. CI artifacts make reviews reproducible without
polluting source history with regenerated binary/vector outputs.

## Wiki synchronization

The wiki has a separate workflow and credential because GitHub Wiki content lives in a separate Git
repository. See [Development](development.md#documentation-and-wiki) for maintainer setup.
