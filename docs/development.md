# Development

The project is unreleased. Contributions should preserve deterministic generation and manufacturing
semantics rather than optimizing only for visual previews.

## Environment

```bash
python -m venv .venv
source .venv/bin/activate       # Linux/macOS
# .venv\Scripts\Activate.ps1    # PowerShell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Install the Ubuntu font used by the Drift fixture when running the full example locally.

## Local quality suite

```bash
ruff check --select E9,F63,F7,F82 .
python scripts/check_repo.py
pytest --cov=eurorack_panelgen --cov-report=term-missing --cov-branch
python -m build
python -m twine check dist/*
```

For an auto-format pass:

```bash
ruff check .
ruff format .
```

## Full Drift integration build

```bash
panelgen build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/drift-frontpanels

./scripts/export_kicad.sh build/drift-frontpanels
```

The KiCad step requires `kicad-cli` and the configured font to be visible to KiCad.

## Tests

Tests should favor numeric/geometric assertions over screenshot-only comparisons. A visual rendering
can look plausible while a hole center, diameter, layer assignment, or mask opening is wrong.

Regression tests should cover:

- exact mechanical coordinates,
- panel boundaries,
- variant layer mapping,
- typography identity,
- negative output geometry,
- managed-output safety,
- fresh KiCad project generation,
- host-repository/submodule invocation.

## Documentation and wiki

`docs/` is canonical. Before committing documentation changes:

```bash
python scripts/check_repo.py
python scripts/build_wiki.py --output .wiki-build
```

The second command produces the same managed Markdown pages that the wiki workflow publishes.

### One-time GitHub Wiki setup

GitHub's wiki Git repository is not available until the wiki has been enabled and its first page has
been created once in the GitHub UI. After that initialization, configure a repository Actions secret
named `WIKI_PUSH_TOKEN` containing a dedicated credential that can push to
`https://github.com/napolitano/eurorack-panel-generator.wiki.git`.

For a public repository, a dedicated classic PAT limited to the `public_repo` scope is the conservative
fallback if your account policy permits classic PATs. Whatever credential type you choose, verify that
it can clone and push the `.wiki.git` repository before storing it as the secret.

The workflow deliberately does **not** fall back to `GITHUB_TOKEN`. It fails clearly when the wiki
credential is missing or the wiki has not been initialized.

## Pull requests

Follow `CONTRIBUTING.md` and complete the pull-request checklist. Changes that modify generated
manufacturing geometry need corresponding tests and documentation.
