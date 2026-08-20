# Variant Definitions

Variant YAML files are discovered dynamically from the directory passed with `--variants`. Adding a
new supported variant definition expands the build matrix without modifying the algorithm list or
hard-coding a variant name in Python.

The project is unreleased. The structures below are the current development contract.

## Common fields

Every variant requires:

```yaml
id: pcb-standard
kind: pcb
```

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique variant identifier within the supplied variant directory. |
| `kind` | yes | Current renderer family: `pcb`, `overlay`, or `metal`. |
| `output_dir` | no | Relative destination beneath each algorithm root; defaults to `id`. |
| `outputs` | renderer-specific | Explicit vector/metal outputs requested by non-PCB variants. |

`output_dir` must be relative. Absolute paths and parent traversal (`..`) are rejected.

## PCB variants

A PCB variant maps semantic artwork onto KiCad layers and records manufacturing intent.

```yaml
id: pcb-standard
kind: pcb
output_dir: pcb/standard
artwork:
  primary: F.SilkS
  accent: F.SilkS
fabrication:
  soldermask: black
  silkscreen: white
  surface_finish: HASL lead free
```

The current PCB renderer consumes:

| Key | Meaning |
| --- | --- |
| `artwork.primary` | Layer for functional labels and output backing. |
| `artwork.accent` | Layer for module/algorithm identity and accent artwork. |
| `artwork.accent_mask_opening` | Optional mask layer following accent artwork, used for exposed-copper designs. |
| `fabrication` | Descriptive manufacturing metadata copied to `fabrication.json`. |

`fabrication.json` is documentation for humans and downstream automation. A PCB manufacturer does not
automatically infer order settings from it; the actual board order must still match the recorded
intent.

### Standard PCB example

Drift's standard variant maps both primary and accent artwork to `F.SilkS`. With black solder mask and
white silkscreen this gives a conventional low-cost front panel.

### ENIG PCB example

```yaml
id: pcb-enig
kind: pcb
output_dir: pcb/enig
artwork:
  primary: F.SilkS
  accent: F.Cu
  accent_mask_opening: F.Mask
fabrication:
  soldermask: black
  silkscreen: white
  surface_finish: ENIG
```

Here selected identity/accent artwork becomes exposed front copper. The board finish therefore becomes
a visible design material rather than merely an electrical surface treatment.

Drift currently uses `enig_mask_expansion_mm: "0.0000"` in panel style, so generated copper and mask
accent contours are coincident. This describes design geometry only; actual mask registration has
fabrication tolerances.

Copper Bézier artwork is clipped away from mechanical openings using the configured
`copper_edge_clearance_mm` plus half the artwork stroke width.

## Overlay variants

```yaml
id: overlay
kind: overlay
output_dir: overlay
outputs:
  - print_svg
  - print_pdf
  - cut_svg
scale: "1.0000"
```

Current recognized output names:

| Output | File |
| --- | --- |
| `print_svg` | `print-1to1.svg` |
| `print_pdf` | `print-1to1.pdf` |
| `cut_svg` | `cut.svg` |

The print outputs use the panel's physical millimeter dimensions. A PDF viewer, print driver, RIP, or
plotter may still apply scaling, so production must use actual-size/100% output and verify a known
physical dimension.

`cut.svg` contains mechanical contours rather than printable panel artwork.

## Metal variants

```yaml
id: metal
kind: metal
output_dir: metal
outputs:
  - machining_dxf
  - artwork_svg
units: mm
```

Current recognized output names:

| Output | File | Purpose |
| --- | --- | --- |
| `machining_dxf` | `machining.dxf` | Outer panel contour and physical openings in millimeters. |
| `artwork_svg` | `artwork.svg` | Decoration/label artwork kept separate from machining. |

Keeping artwork separate from machining lets a fabricator map it to UV printing, screen printing,
engraving, laser marking, or another process without treating decoration as a cutting contour.

## Dynamic discovery contract

The build reads every `*.yaml` file directly inside the selected variant directory. Variant IDs must
be unique. Files in nested subdirectories are not discovered by the current loader.

A new supported variant therefore requires no Python change when it can be expressed using an existing
`kind` and its current keys.

## Adding a variant safely

1. Copy the nearest example from `examples/drift/variants/`.
2. Give the file and `id` a descriptive, unique name.
3. Select an existing renderer `kind`.
4. Define only supported layer mappings/output names.
5. Build into a scratch `--output-dir`.
6. Inspect generated geometry and metadata.
7. For PCB output, run KiCad DRC and Gerber/drill export.
8. Add a regression test if the new definition exercises a new manufacturing contract.

Do not infer production readiness from a successful vector preview alone.
