# Variant Definitions

Variant YAML files separate **what the panel means** from **how a particular artifact is manufactured**.
`--variants` is optional. When it is omitted, panelgen uses the built-in **KiCad Standard** PCB variant.
When an explicit directory is supplied, every direct `*.yaml` child is discovered dynamically.
Unknown keys and unsupported output names are rejected instead of being ignored.

The project is unreleased. This page describes the current development contract.

## Built-in default: KiCad Standard

A panel that only needs a conventional KiCad PCB project requires no variant file at all:

```bash
panelgen build --panel frontpanel/panel.yaml --output-dir build/frontpanel
```

The built-in variant is equivalent to:

```yaml
id: kicad-standard
kind: pcb
output_dir: kicad/standard
artwork:
  primary: F.SilkS
  accent: F.SilkS
fabrication:
  soldermask: black
  silkscreen: white
  surface_finish: HASL lead free
```

Supply `--variants` only when the project needs ENIG, overlays, metal outputs, alternate artwork mappings, or another explicitly configured output policy.

## Common rules

Explicit variants require:

```yaml
id: pcb-standard
kind: pcb
```

`id` must be unique. `output_dir` is optional and defaults to `id`; when present it must be a relative,
contained path. Absolute paths and `..` traversal are rejected.

Current `kind` values are `pcb`, `overlay`, and `metal`.

## PCB variants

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

Allowed top-level keys: `id`, `kind`, `output_dir`, `artwork`, `fabrication`.

`artwork`:

| Key | Required | Meaning |
| --- | --- | --- |
| `primary` | yes | KiCad layer for functional labels and inverse output backing. |
| `accent` | yes | KiCad layer for identity and semantic accent artwork/connections. |
| `accent_mask_opening` | no | Layer mirroring accent geometry, normally `F.Mask` for exposed copper. |

`fabrication` is written to `fabrication.json`. Current accepted metadata keys are `soldermask`,
`silkscreen`, and `surface_finish`. These are descriptive metadata; they do not program a PCB vendor's
order form.

### Standard PCB

A conventional standard-PCB panel normally maps both semantic roles to `F.SilkS`, producing a black-solder-mask/white-silkscreen front panel.

### ENIG PCB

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

Here accent artwork is exposed front copper. With ENIG selected at the manufacturer, that exposed
copper becomes a visible gold design material. Copper connection paths are clipped around mechanical
openings using the configured copper-edge clearance.

## Overlay variant

```yaml
id: overlay
kind: overlay
output_dir: overlay
outputs:
  - print_svg
  - print_pdf
  - cut_svg
```

Allowed outputs:

| Name | File | Purpose |
| --- | --- | --- |
| `print_svg` | `print-1to1.svg` | Vector artwork at physical panel size. |
| `print_pdf` | `print-1to1.pdf` | Print-ready 1:1 PDF. |
| `cut_svg` | `cut.svg` | Mechanical cut geometry. |

At least one output is required. Print at 100%/actual size and verify a known physical dimension; a
printer driver or RIP can still rescale a mathematically correct PDF.

## Metal variant

```yaml
id: metal
kind: metal
output_dir: metal
outputs:
  - machining_dxf
  - artwork_svg
```

Allowed outputs:

| Name | File | Purpose |
| --- | --- | --- |
| `machining_dxf` | `machining.dxf` | Outer contour and openings in millimeters. |
| `artwork_svg` | `artwork.svg` | Decoration/labels separate from machining. |

The separation allows a fabricator to map artwork to UV print, screen print, laser marking, engraving,
or another finishing process without confusing decoration with cutting contours.

## PCB manufacturing packages

Gerber ZIPs are deliberately **not** variant YAML outputs. PCB variants first create reviewable KiCad
projects. Manufacturing export is a second, explicit step after review/DRC:

```bash
panelgen export-gerbers --root build/frontpanels
```

This produces timestamped ZIP packages and retains no loose Gerber directory. See
[Manufacturing](manufacturing.md).

<p align="center">
  From Munich with 🖤
</p>
