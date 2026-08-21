# Development

The project is unreleased. Changes are evaluated primarily on deterministic geometry, clear source,
manufacturing safety and documentation quality.

## Environment

```bash
python -m venv .venv
source .venv/bin/activate       # Linux/macOS
# .venv\Scripts\Activate.ps1    # PowerShell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Install the font used by any fixture you render. The Drift CI fixture uses Ubuntu Medium.

## Local quality gates

```bash
python -m compileall -q src scripts panelgen.py
ruff check src tests scripts panelgen.py
python scripts/check_source_docs.py
python scripts/check_repo.py
pytest -q
pytest --cov=eurorack_panelgen --cov-report=term-missing --cov-branch
python -m build
python -m twine check dist/*
```

Doxygen source reference:

```bash
doxygen Doxyfile
python scripts/postprocess_doxygen.py build/doxygen/html
```

The repository contract requires public-source docstrings and mandatory documentation footers, so these
are not optional cleanup steps before merge.

## Full Drift build

```bash
panelgen build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels
```

Re-run intentionally with `--force`; a second non-force run should fail by design.

With KiCad 10.x:

```bash
./scripts/export_kicad.sh build/drift-frontpanels
python scripts/check_build.py build/drift-frontpanels --require-gerbers
```

## Testing policy

Prefer numeric/geometric assertions over screenshot-only tests. A panel can look plausible while a
hole, layer, mask opening, clearance or physical output dimension is wrong.

Regression coverage should include:

- exact mechanical coordinates and dimensions;
- HP/actual-width resolution;
- opening containment and collisions;
- label placement and visible hardware clearance;
- font identity and missing-font failure;
- inverse output-jack negative geometry;
- all connection path/line styles;
- PCB semantic layer mapping and ENIG mask geometry;
- User.Comments provenance position/content;
- generated-file licensing policy;
- build collision and `--force` behavior;
- submodule/caller-selected output paths;
- fresh KiCad project generation;
- timestamped Gerber ZIP naming and collision preflight.

## Source style

Public functions/classes require docstrings. Mechanical properties should carry unit suffixes in names
where ambiguity is possible. Constants use uppercase names. Complex geometry belongs in focused helper
functions rather than inline expression chains.

A feature is not complete when only the renderer changed: update schema/runtime validation, tests,
YAML reference and usage documentation together.

## Documentation and wiki

`docs/` is canonical. Build the managed Wiki mirror with:

```bash
python scripts/build_wiki.py --output .wiki-build
```

Direct Wiki edits are intentionally overwritten. The Wiki Git repository must be initialized once in
the GitHub UI by creating the first page. The workflow first tries the repository `GITHUB_TOKEN`; if
GitHub does not grant that token access to the separate `.wiki.git` repository, create a repository
Actions secret named `WIKI_PUSH_TOKEN`. Use a repository-scoped token owned by a user with write access
to this repository and grant repository **Contents: Read and write**. The secret is used only for the
Wiki Git clone/push and is never embedded in a remote URL.

## Pull requests

Follow `CONTRIBUTING.md`. Changes affecting physical geometry, generated licensing or manufacturing
output require explicit PR checklist acknowledgement and regression tests.

<p align="center">
  From Munich with 🖤
</p>
