# Troubleshooting

## `No module named pip`

On a normal CPython installation:

```bash
python -m ensurepip --upgrade
python -m pip install --upgrade pip
```

If `ensurepip` is missing as well, repair or reinstall the Python distribution with pip support.

## `not a valid editable requirement`

The argument to `pip install -e` must point to the directory that contains `pyproject.toml`.

```powershell
Test-Path .\tools\eurorack-panel-generator\pyproject.toml
```

For a submodule checkout, initialize it first:

```bash
git submodule update --init --recursive
```

## Font substitution or missing font

The generator intentionally refuses silent PDF font substitution. Install the family requested by
`style.font_id`, or configure a valid host-owned font file path.

Check fontconfig on Linux:

```bash
fc-match 'Ubuntu:style=Medium'
```

KiCad must see the same family when KiCad text is used in generated boards.

## KiCad DRC fails on ENIG artwork

Exposed-copper graphics are real copper. They must obey copper-to-edge and cutout clearances. Do not
silence a DRC error merely because the copper is decorative.

## Overlay prints at the wrong size

Use actual-size / 100% printing. Disable fit-to-page, shrink-to-fit, or printer-driver scaling. Verify a
known panel dimension with a ruler or caliper before cutting material.

## The wiki workflow says `Repository not found`

The wiki Git repository does not exist until the GitHub Wiki is enabled and a first page has been
created once through GitHub. Initialize the wiki, then rerun the workflow.

If the wiki already exists, verify `WIKI_PUSH_TOKEN` by cloning the `.wiki.git` repository with the same
credential. A token that can write the source repository is not automatically proof that the wiki Git
remote accepts it.

## The build removed files from my output directory

The tool should remove only paths listed in `.eurorack-panelgen-managed.json`. If an unmanaged file is
removed, treat that as a bug and include the marker file plus a minimal directory layout in the report.

## An HP width is rejected

That is intentional when the current width profile has no explicit actual manufacturing width for the
requested HP count. Add `panel.width_mm` rather than assuming nominal `HP × 5.08 mm` is the finished
panel width.
