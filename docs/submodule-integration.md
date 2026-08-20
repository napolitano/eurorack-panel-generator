# Git Submodule Integration

`eurorack-panelgen` is designed to live inside an existing module repository while project-specific
panel definitions remain owned by the host.

## Recommended layout

```text
my-eurorack-module/
├── frontpanel/
│   ├── panel.yaml
│   ├── algorithms.yaml
│   └── variants/
│       ├── pcb-standard.yaml
│       ├── pcb-enig.yaml
│       ├── overlay.yaml
│       └── metal.yaml
├── tools/
│   └── eurorack-panel-generator/   # Git submodule
└── build/
    └── frontpanels/
```

## Add the submodule

```bash
git submodule add \
  https://github.com/napolitano/eurorack-panel-generator.git \
  tools/eurorack-panel-generator

git submodule update --init --recursive
```

Pinning happens naturally through the host repository's submodule commit pointer. Updating the tool is
a reviewable source change rather than an implicit dependency update.

## Install and run

```bash
python -m pip install -e ./tools/eurorack-panel-generator

panelgen build \
  --panel ./frontpanel/panel.yaml \
  --algorithms ./frontpanel/algorithms.yaml \
  --variants ./frontpanel/variants \
  --output-dir ./build/frontpanels
```

All supplied paths are resolved from the caller's working directory. The host definitions do not need
to live inside the submodule.

## Safe output ownership

`--output-dir` is required. The generator does not recursively delete it. Instead it writes:

```text
<output-dir>/.eurorack-panelgen-managed.json
```

A rebuild removes only generator-owned paths recorded by the previous build. Unmanaged files in the
same output root remain untouched.

Paths declared by variants are also containment-checked so `../` or absolute paths cannot escape the
selected output directory.

## Fonts

A host project owns its font policy. Install the configured family in both the Python environment and
the KiCad export environment, or reference a host-owned font file where supported by the renderer.
The generator repository deliberately does not distribute third-party font binaries.

## CI checkout

GitHub Actions must fetch submodules explicitly:

```yaml
- uses: actions/checkout@v7
  with:
    submodules: true
```

Then install the checked-out tool from the local path. See [CI Integration](ci-integration.md) for a
complete host example.
