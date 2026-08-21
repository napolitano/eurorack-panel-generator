# Examples and Usage Patterns

Panelgen is intentionally demonstrated with more than one project shape. The examples are fixtures for capabilities; none of them defines the product scope.

## Pattern 1: static panel — Quantizer

`examples/quantizer/` demonstrates the minimum normal workflow:

```text
examples/quantizer/
├── panel.yaml
└── assets/
    ├── free-modular-logo.svg
    └── note-01.svg ... note-12.svg
```

Build:

```bash
python panelgen.py build \
  --panel examples/quantizer/panel.yaml \
  --output-dir build/quantizer
```

No `algorithms.yaml` and no variant directory are involved. Panelgen therefore generates exactly one panel with the built-in **KiCad Standard** variant.

This fixture demonstrates:

- ordinary static panel generation;
- external SVG artwork;
- native circle fills/outlines;
- free-standing text;
- per-label font-size overrides;
- multiple inputs and outputs;
- complete KiCad generation without a template project.

## Pattern 2: static panel with explicit variants

A static panel may still need several manufacturing outputs:

```text
frontpanel/
├── panel.yaml
└── variants/
    ├── pcb-standard.yaml
    ├── pcb-enig.yaml
    ├── overlay.yaml
    └── metal.yaml
```

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --variants frontpanel/variants \
  --output-dir build/frontpanels
```

This produces one panel identity through every selected output policy.

## Pattern 3: matrix-driven panel — Drift fixture

`examples/drift/` demonstrates the optional build-matrix mechanism:

```text
examples/drift/
├── panel.yaml
├── algorithms.yaml
└── variants/
```

```bash
panelgen build \
  --panel examples/drift/panel.yaml \
  --algorithms examples/drift/algorithms.yaml \
  --variants examples/drift/variants \
  --output-dir build/matrix-example
```

That fixture deliberately generates many targets so CI can qualify matrix naming, identity substitution, multiple output variants, ENIG handling, overlays, metal output, and manufacturing packaging.

The presence of this fixture does **not** mean algorithms are required or that panelgen is designed specifically for Drift.

## Pattern 4: identity matrix with default KiCad output

A project can use a build matrix without defining variants:

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --algorithms frontpanel/algorithms.yaml \
  --output-dir build/frontpanels
```

Every matrix entry receives the built-in KiCad Standard policy.

## Choosing the simplest project shape

Use the least complex input set that expresses the panel:

| Requirement | Inputs |
| --- | --- |
| One normal panel | `panel.yaml` |
| One panel with logos/pictograms | `panel.yaml` + referenced assets |
| One panel with custom manufacturing outputs | `panel.yaml` + `variants/` |
| Multiple labeled editions | `panel.yaml` + `algorithms.yaml` |
| Multiple labeled editions and outputs | `panel.yaml` + `algorithms.yaml` + `variants/` |

Do not create dummy matrices or dummy variant files merely to satisfy the tool; they are not required.

<p align="center">
  From Munich with 🖤
</p>
