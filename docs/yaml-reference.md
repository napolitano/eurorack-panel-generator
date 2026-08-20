# YAML Reference

The current panel schema identifier is:

```yaml
schema: eurorack-panel/v1
```

The machine-readable JSON Schema lives at `schema/eurorack-panel-v1.schema.json`. Runtime validation
adds semantic checks that are easier to express in Python, such as opening collisions and panel
containment.

The project is unreleased. This page documents the current development contract and may change before
the first release.

## Numeric convention

Panel geometry is expressed in millimeters. For reviewable, deterministic source files, use quoted
decimal strings and four decimal places:

```yaml
x_mm: "10.0000"
y_mm: "20.6200"
diameter_mm: "7.3000"
```

The YAML origin is the physical **upper-left corner** of the front panel. X increases to the right and
Y increases downward. Every circular opening is positioned by its center point.

## Panel block

```yaml
panel:
  id: drift
  name: Drift
  format: eurorack-3u
  hp: 4
  height_mm: "128.5000"
  thickness_mm: "1.6000"
```

| Field | Meaning |
| --- | --- |
| `id` | Stable machine identifier used in generated filenames. |
| `name` | Human-readable module name. |
| `format` | Currently `eurorack-3u`. |
| `hp` | Eurorack width in HP. |
| `width_mm` | Optional explicit actual width. Required when the current profile table has no published width for the requested HP value. |
| `height_mm` | Physical panel height. Currently exactly `128.5000` mm for 3U. |
| `thickness_mm` | Panel/PCB thickness metadata written into generated KiCad boards. |

The generator deliberately does not invent an actual manufacturing width for an HP value that is not
present in its known-width table. Supply `width_mm` explicitly in that case.

## Font registry

```yaml
fonts:
  ubuntu_medium:
    family: Ubuntu
    style: Medium
    weight: 500
    kicad_face: Ubuntu
    # Optional file owned by the host project:
    # file: fonts/Ubuntu-M.ttf

style:
  font_id: ubuntu_medium
```

The `font_id` selects one entry from `fonts`. `file` is resolved relative to `panel.yaml` unless it is
absolute. Font binaries are intentionally not bundled in this repository.

Typography is not allowed to silently fall back for renderers that need exact glyph geometry. A
missing configured font is an error rather than permission to produce a visually different panel.

## Identity positions

```yaml
identity:
  module:
    x_mm: "10.0000"
    y_mm: "10.0000"
    anchor: baseline
  algorithm:
    x_mm: "10.0000"
    y_mm: "121.0000"
    anchor: baseline
```

The current renderer centers identity text horizontally on the supplied X coordinate. `anchor` may be
`baseline` or `center`. Long algorithm names are reduced by the current development renderer's sizing
rule to stay within the narrow Drift identity area.

## Style block

The current Drift example demonstrates the style keys consumed by the renderers:

```yaml
style:
  font_id: ubuntu_medium
  title_size_mm: "4.6000"
  algorithm_size_mm: "3.0000"
  label_size_mm: "2.1000"
  silk_thickness_mm: "0.3000"
  link_width_mm: "0.6000"
  enig_mask_expansion_mm: "0.0000"
  copper_edge_clearance_mm: "0.5000"
  potentiometer_label_baseline_gap_mm: "4.3500"
  encoder_label_baseline_gap_mm: "4.3500"
  jack_label_baseline_gap_mm: "4.8500"
  generic_label_baseline_gap_mm: "2.0000"
```

The gap values are added to visible hardware radius/diameter semantics when labels use automatic
placement. `enig_mask_expansion_mm` is design-side expansion only; real solder-mask registration
tolerance remains a manufacturing property.

## Elements

Every current element has a stable `id`, a type, a center coordinate, and a circular opening diameter.

```yaml
- id: speed
  type: potentiometer
  x_mm: "10.0000"
  y_mm: "20.6200"
  diameter_mm: "7.3000"
  cap_diameter_mm: "14.3000"
  label:
    text: Speed
    placement: below
```

Recognized element type names in the current schema are:

- `mounting_hole`,
- `potentiometer`,
- `encoder`,
- `jack`,
- `led`,
- `button`,
- `switch`,
- `hole`.

Not every type has a specialized visual renderer yet. The schema vocabulary is broader than the
current Drift example; production use should be verified against the renderer behavior and tests.

### Labels

Supported placements are:

- `above`,
- `below`,
- `left`,
- `right`,
- `custom`.

For potentiometers and encoders, automatic placement considers `cap_diameter_mm`; for jacks it uses
the opening diameter. A label may provide `offset_mm` to override the automatic distance.

Custom placement uses explicit coordinates:

```yaml
label:
  text: Rate
  placement: custom
  x_mm: "10.0000"
  y_mm: "31.0000"
```

### Jack direction

Every jack must declare `direction: input` or `direction: output`.

```yaml
- id: speed_cv
  type: jack
  direction: input
  x_mm: "4.9200"
  y_mm: "89.2000"
  diameter_mm: "6.3000"
```

An output may request an inverse backing:

```yaml
- id: output
  type: jack
  direction: output
  x_mm: "15.0800"
  y_mm: "104.4400"
  diameter_mm: "6.3000"
  label:
    text: Out
    placement: below
  background:
    enabled: true
    width_mm: "9.3000"
    height_mm: "15.0000"
    radius_mm: "1.5000"
    top_padding_mm: "1.5000"
    hole_clearance_mm: "0.3500"
```

For PCB output, this is real negative geometry: the backing is emitted as a filled shape with the jack
clearance and label glyphs removed. An input jack may not use output backing.

## Artwork

The current artwork primitive used by Drift is a cubic Bézier:

```yaml
artwork:
  - id: speed_link
    type: bezier
    semantic: accent
    width_mm: "0.6000"
    points:
      - ["10.0000", "20.6200"]
      - ["-5.0000", "35.6200"]
      - ["4.9200", "49.2000"]
      - ["4.9200", "89.2000"]
```

`semantic: accent` is significant for PCB variants: the variant maps accent artwork independently
from primary functional artwork. Drift's standard variant maps both to silkscreen; its ENIG variant
maps accents to exposed front copper plus a matching front-mask opening.

## Algorithm matrix

Algorithms are intentionally separate from panel geometry. The current algorithm schema is:

```yaml
schema: eurorack-panel-algorithms/v1
banks:
  classic: [Perlin, Brownian, Bezier, LFO]
  organic: [Fractal, Vector, Rain, Attractor]
```

`banks` is an ordered mapping from bank identifier to a non-empty list of display names. Each name is
rendered into the panel's algorithm identity position. Build output uses a lowercase slug derived from
the bank/name for directories and filenames.

The Drift example contains seven banks with four algorithms each, producing 28 algorithm roots.

## Variant files

Variant definitions live as separate `*.yaml` files in the directory supplied to `--variants`. They
must contain at least a unique `id` and one supported `kind`:

- `pcb`,
- `overlay`,
- `metal`.

Detailed keys and examples are documented in [Variant Definitions](variants.md).

## Semantic validation

Runtime validation currently rejects, among other things:

- unsupported panel format/height combinations,
- unknown font IDs,
- duplicate element IDs,
- non-positive openings,
- openings outside the panel,
- overlapping mechanical openings,
- jacks without a valid input/output direction,
- output backing on input jacks,
- invalid or out-of-bounds output backings,
- empty or duplicate variant IDs,
- unsupported variant kinds during build,
- variant output paths that are absolute or escape through `..`.

The JSON Schema and runtime validator are complementary. Repository CI validates the checked-in Drift
fixture against the JSON Schema and exercises semantic failures through tests.
