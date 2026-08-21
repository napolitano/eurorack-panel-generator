# Troubleshooting

## `No module named pip`

On a normal CPython installation:

```bash
python -m ensurepip --upgrade
python -m pip install --upgrade pip
```

If `ensurepip` is missing too, repair/reinstall the Python distribution with pip support.

## `not a valid editable requirement`

`pip install -e` must point to the directory containing `pyproject.toml`.

```powershell
Test-Path .\tools\eurorack-panel-generator\pyproject.toml
```

For a submodule checkout:

```bash
git submodule update --init --recursive
```

You can also avoid editable installation entirely and call the checked-in `panelgen.py` directly.

## `output file already exists`

This is intentional. Panelgen will not overwrite deterministic build outputs unless `--force` is
explicit.

```bash
panelgen build ... --force
```

`--force` removes only paths listed in `.eurorack-panelgen-managed.json`; unrelated host files are not
owned by the generator.

For Gerber export, the same rule applies to the exact timestamped ZIP filename. Tree export preflights
all ZIP destinations before any KiCad invocation.

## Font substitution or missing font

Panelgen requires the exact font face because PDF output and inverse artwork use real glyph outlines.
Silent substitution is deliberately rejected.

Panelgen resolves installed TTF/OTF fonts on Windows, macOS, and Linux. `fontconfig` is used when it is
available, but it is **not required on Windows**. On Windows, panelgen also searches the system and
per-user font locations.

If the requested face is not installed, either install it or point the font registry entry at an exact
font file:

```yaml
fonts:
  ubuntu_medium:
    family: Ubuntu
    style: Medium
    weight: 500
    kicad_face: Ubuntu
    file: fonts/Ubuntu-M.ttf
```

The path is resolved relative to `panel.yaml`. An absolute path is also valid for local testing. For
long-term reproducibility, prefer a project-controlled font file only when its license permits that
redistribution.

Linux diagnostic example:

```bash
fc-match 'Ubuntu:style=Medium'
```

On Windows, no `fc-match` installation is necessary. `panelgen validate` now resolves the production
font as part of validation and prints the exact file it selected.

The KiCad environment must also see the requested `kicad_face` for editable KiCad text.

## KiCad DRC fails on ENIG artwork

Exposed-copper decoration is still real copper. It must obey edge/cutout clearance. Do not waive a DRC
violation merely because the copper is decorative.

## Overlay prints at the wrong size

Print at actual size / 100%. Disable fit-to-page and printer-driver scaling. Verify a known physical
dimension before cutting or applying material.

## Connection line looks wrong

Check the jack's `connection` block:

- `path`: `bezier`, `rounded`, or `wurly`;
- `style`: `solid`, `dashed`, or `dotted`;
- `width_mm`;
- path-specific Bézier handles, rounded `corner_radius_mm`, or wurly `amplitude_mm`/`waves`.

The line starts at the control center and ends at the jack center by definition.

## Wiki workflow cannot clone or push the Wiki

There are two separate prerequisites:

1. Enable Wiki and create the first page once in the GitHub UI. This initializes `<repository>.wiki.git`.
2. Provide write credentials for that Git repository. The workflow tries `GITHUB_TOKEN` first. If that
   token cannot access the Wiki remote, add an Actions repository secret named `WIKI_PUSH_TOKEN` with a
   repository-scoped token that has **Contents: Read and write** access.

If the log says `WIKI_PUSH_TOKEN is not configured`, the problem is authentication configuration, not
Wiki initialization. If a configured token still receives `Repository not found`, verify repository
selection, write permission, expiry, and the account's actual write access to the repository.

## Doxygen fails CI

Doxygen warnings are errors. Fix the reported source documentation rather than suppressing warnings.
Public classes/functions/methods also have to pass `scripts/check_source_docs.py`.

## An HP width is rejected

Panelgen only uses explicit adopted actual-width profiles. If the requested HP count is not in that
profile table, set `panel.width_mm` from a trustworthy mechanical source instead of assuming nominal
`HP × 5.08 mm` is the finished width.

<p align="center">
  From Munich with 🖤
</p>
