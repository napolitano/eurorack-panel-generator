# Git Submodule Integration

`eurorack-panelgen` is designed to be pinned as a Git submodule while every module-specific panel
configuration remains in the host repository.

For the complete copy/paste-ready workflow, including CI and release discipline, read
[`integration/README.md`](https://github.com/napolitano/eurorack-panel-generator/blob/main/integration/README.md). This page summarizes the architectural contract.

## Recommended layout

```text
my-eurorack-module/
├── frontpanel/
│   ├── panel.yaml
│   ├── alternatives.yaml             # optional
│   ├── variants/                   # optional
│   └── fonts/                      # optional project-owned fonts
├── tools/
│   └── eurorack-panel-generator/
└── build/frontpanels/
```

The host owns geometry, names, font choices, control relationships, licensing settings and manufacturing
variants. The submodule owns generator implementation only.

## Add and pin

```bash
git submodule add https://github.com/napolitano/eurorack-panel-generator.git tools/eurorack-panel-generator
git submodule update --init --recursive
```

The host repository records the exact submodule commit. Update that pointer deliberately after
reviewing generator changes.

## Run without installing the generator

```bash
python ./tools/eurorack-panel-generator/panelgen.py validate \
  --panel ./frontpanel/panel.yaml
```

Build output can go anywhere the host chooses. For a static panel, `panel.yaml` is the only design input:

```bash
python ./tools/eurorack-panel-generator/panelgen.py build \
  --panel ./frontpanel/panel.yaml \
  --output-dir ./build/frontpanels
```

`panel.yaml` is the only mandatory design input. `--alternatives` and `--variants` are additive, optional inputs. Omitting `--variants` selects the built-in KiCad Standard PCB variant; omitting `--alternatives` produces a normal static panel.

A pre-existing target file is an error. Add `--force` only for an intentional regeneration; panelgen
then replaces only paths recorded in its managed-output marker.

## Manufacturing export

With KiCad available:

```bash
python ./tools/eurorack-panel-generator/panelgen.py export-gerbers \
  --root ./build/frontpanels
```

The resulting ZIPs are timestamped, include timestamped Gerber/drill members and are ready for final
review/upload. They should normally be release/CI artifacts rather than source-controlled files.

## CI checkout

GitHub Actions must fetch the submodule:

```yaml
- uses: actions/checkout@v7
  with:
    submodules: true
    persist-credentials: false
```

Pin the submodule commit in the host repository rather than following a moving branch in manufacturing
CI.

<p align="center">
  From Munich with 🖤
</p>
