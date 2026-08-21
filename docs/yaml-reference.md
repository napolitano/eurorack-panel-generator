# YAML Reference

This page is the normative human-readable reference for the YAML inputs accepted by the current
unreleased development version of Eurorack Panel Generator. The checked-in JSON Schema at
`schema/eurorack-panel-v1.schema.json` provides machine validation for `panel.yaml`; runtime validation
adds cross-field and geometric rules that JSON Schema alone does not express conveniently.

The project is **unreleased / pre-alpha**. Schema names already carry a version so incompatible changes
can be made deliberately before the first stable release.


## Input roles: required versus optional

Panelgen has one required project input: `panel.yaml`. Other inputs extend the build rather than define the core panel model:

| Input | Required | Purpose |
| --- | --- | --- |
| `panel.yaml` | yes | Physical panel, labels, typography, artwork, metadata, and licensing policy. |
| referenced SVG/font assets | no | Reusable graphics or exact project-owned fonts. |
| `alternatives.yaml` | no | Expand one panel into multiple labeled matrix entries. |
| `variants/*.yaml` | no | Replace the built-in KiCad Standard output with explicit output/manufacturing policies. |

A static panel is therefore a complete first-class project, not a degenerate identity matrix.

> **Naming note:** the current optional matrix file and CLI flag are named `alternatives.yaml` / `--alternatives` because that feature was introduced for alternative-labeled panel editions. They are an optional build-expansion mechanism, not a requirement or the core abstraction of panelgen.

## 1. Coordinate and number conventions

All physical coordinates and dimensions are millimeters.

```text
(0, 0) = upper-left physical corner of the panel
+x     = right
+y     = down
```

Circular openings are always specified by **center coordinate plus diameter**. Use quoted decimal
strings with four decimal places in source YAML:

```yaml
x_mm: "10.0000"
y_mm: "20.6200"
diameter_mm: "7.3000"
```

The loader uses `Decimal` for mechanical source values, avoiding binary floating-point drift in the
canonical geometry model. The schema accepts up to six fractional decimal places, but four are the
recommended project convention.

## 2. `panel.yaml` top level

A panel definition has this structure:

```yaml
schema: eurorack-panel/v1
panel: {}
metadata: {}               # optional KiCad drawing-sheet metadata
fonts: {}
identity: {}
style: {}
elements: []
artwork: []                 # optional declarative panel artwork
generated_files_license: {} # optional; defaults are defined by panelgen
```

Unknown top-level keys are rejected by the JSON Schema used in repository CI.

## 3. `schema`

Required literal value:

```yaml
schema: eurorack-panel/v1
```

Any other value is rejected by the runtime loader.

## 4. `panel`

Example:

```yaml
panel:
  id: example-module
  name: Example Module
  format: eurorack-3u
  hp: 8
  height_mm: "128.5000"
  thickness_mm: "1.6000"
```

| Key | Required | Type | Meaning |
| --- | --- | --- | --- |
| `id` | yes | string | Stable machine identifier used in generated paths and filenames. |
| `name` | yes | string | Human-readable module name. |
| `format` | yes | string | Currently exactly `eurorack-3u`. |
| `hp` | yes | integer | Eurorack width in HP, currently 1–84. |
| `width_mm` | conditional | mm | Explicit actual width. Required if panelgen has no published-width entry for the selected HP value. |
| `height_mm` | yes | mm | For `eurorack-3u`, currently exactly `128.5000`. |
| `thickness_mm` | yes | mm | Board/panel thickness written into the generated KiCad board. |

Panelgen deliberately does not derive an unknown actual fabrication width from `hp × 5.08 mm`. If a
published actual-width entry is unavailable, supply `width_mm` explicitly. This prevents a convenient
nominal rack pitch from silently becoming an invented manufacturing dimension.

### KiCad drawing-sheet metadata

Use the optional top-level `metadata` block to populate KiCad's native title block:

```yaml
metadata:
  company: Example Builder
  revision: Unreleased
  comments:
    - Declaratively generated Eurorack front panel
```

| Key | Required | Meaning |
| --- | --- | --- |
| `company` | no | Company/author string written to the KiCad title block. If omitted, panelgen falls back to `generated_files_license.copyright_holder`. |
| `revision` | no | Revision text written to the KiCad title block. |
| `comments` | no | Up to four additional title-block comments. Panelgen uses remaining comment slots for applicable build identity, variant, generator/source, and license traceability. |

For every generated PCB, panelgen also writes the build-specific title, generation date, applicable matrix identity, variant, generator version, source YAML, and license into the native KiCad title block. The matching `.kicad_pro` always contains core variables such as `PANEL_NAME`, `VARIANT`, `GENERATED_AT`, and `REVISION`; matrix-specific variables such as `BANK` and `ALGORITHM` are only meaningful when a matrix is supplied.

## 5. `fonts`

Fonts are registered by project-local IDs:

```yaml
fonts:
  ubuntu_medium:
    family: Ubuntu
    style: Medium
    weight: 500
    kicad_face: Ubuntu
    # Optional exact font file, relative to panel.yaml:
    # file: fonts/Ubuntu-M.ttf
```

| Key | Required | Meaning |
| --- | --- | --- |
| `family` | one of `family`/`kicad_face` | Font family used when resolving an installed font. |
| `style` | no | Requested face/style, for example `Medium`. |
| `weight` | no | Numeric font weight, 1–1000. |
| `kicad_face` | one of `family`/`kicad_face` | TrueType family name emitted into KiCad text objects. |
| `file` | no | Exact `.ttf`/`.otf` input. Relative paths are resolved from the directory containing `panel.yaml`. |

Renderers that require glyph outlines do **not** silently substitute another font. If the requested
font cannot be resolved, the build fails.

For long-term reproducibility, a host repository should reference a legally redistributable font file
under its own `frontpanel/fonts/` directory rather than depend on whatever happens to be installed on a
workstation.

## 6. `identity`

`identity` positions panel identity text. The module identity is part of every build. The `alternative` identity is optional and is rendered only when a resolved alternative has a display name; static base panels do not need it.

```yaml
identity:
  module:
    x_mm: "10.0000"
    y_mm: "10.0000"
    anchor: baseline
  alternative:
    x_mm: "10.0000"
    y_mm: "121.0000"
    anchor: baseline
```

Each entry accepts:

| Key | Required | Values | Meaning |
| --- | --- | --- | --- |
| `x_mm` | no | mm | Horizontal text reference point. |
| `y_mm` | no | mm | Vertical text reference point. |
| `anchor` | no | `baseline`, `center` | Vertical interpretation of the supplied position. |

The current renderer centers identity text horizontally around `x_mm`. The module name comes from `panel.name`. When an alternative is resolved, its `name` can be rendered at the optional `identity.alternative` position. A static base-panel build does not generate a synthetic alternative label.

## 7. `style`

Example:

```yaml
style:
  font_id: ubuntu_medium
  title_size_mm: "4.6000"
  alternative_size_mm: "3.0000"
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

| Key | Required | Meaning |
| --- | --- | --- |
| `font_id` | yes | ID from the `fonts` registry. |
| `title_size_mm` | yes | Module-name text size. |
| `alternative_size_mm` | yes | Optional alternative-name text size before any narrow-panel fit adjustment. |
| `label_size_mm` | yes | Functional label size. |
| `silk_thickness_mm` | yes | Stroke thickness used for generated KiCad text. |
| `link_width_mm` | no | Default connection-line thickness when a `connection` does not specify `width_mm`; default `0.6000`. |
| `enig_mask_expansion_mm` | no | Design-side expansion around accent mask openings; default `0.0000`. |
| `copper_edge_clearance_mm` | no | Clearance applied when accent connections/artwork are rendered on copper; default `0.5000`. |
| `potentiometer_label_baseline_gap_mm` | no | Additional baseline gap beyond visible pot-cap radius. |
| `encoder_label_baseline_gap_mm` | no | Additional baseline gap beyond visible encoder-cap radius. |
| `jack_label_baseline_gap_mm` | no | Additional baseline gap beyond jack opening radius. |
| `generic_label_baseline_gap_mm` | no | Baseline gap for other circular elements. |

`enig_mask_expansion_mm` describes intentional design geometry only. Solder-mask registration tolerance
is a fabrication property and is not eliminated by setting this value to zero.

## 8. `elements`

Every physical element requires:

```yaml
- id: speed
  type: potentiometer
  x_mm: "10.0000"
  y_mm: "20.6200"
  diameter_mm: "7.3000"
```

Common keys:

| Key | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique stable identifier within the panel. |
| `type` | yes | Element type. |
| `x_mm` | yes | Opening center X. |
| `y_mm` | yes | Opening center Y. |
| `diameter_mm` | yes | Physical circular opening diameter. |
| `cap_diameter_mm` | pot/encoder optional | Visible knob/cap diameter used for automatic label clearance. |
| `label` | no | Functional label definition. |
| `direction` | jack only | `input` or `output`. |
| `background` | output jack only | Optional inverse output backing. |
| `connection` | jack only | Semantic relationship from this jack to a control. |
| `scale` | reserved | Reserved for future encoder/pot scale rendering; no stable renderer contract yet. |

Current element type vocabulary:

- `mounting_hole`
- `potentiometer`
- `encoder`
- `jack`
- `led`
- `button`
- `switch`
- `hole`

All current element openings are circular. Openings must fit fully inside the panel and may not overlap.

### 8.1 Potentiometers and encoders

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

`diameter_mm` is the cutout. `cap_diameter_mm` is the visible hardware envelope. Keeping those values
separate prevents labels from being positioned correctly relative to the hole but hidden by the knob.

### 8.2 Jacks

Every jack declares direction:

```yaml
- id: speed_cv
  type: jack
  direction: input
  x_mm: "4.9200"
  y_mm: "89.2000"
  diameter_mm: "6.3000"
```

`direction` is semantically significant. Output jacks may use an inverse background; input jacks may
not.

### 8.3 Labels

Example:

```yaml
label:
  text: Speed
  placement: below
```

Keys:

| Key | Required | Meaning |
| --- | --- | --- |
| `text` | yes | Display text. May be empty when no visible text is desired. |
| `placement` | no | `above`, `below`, `left`, `right`, or `custom`; default `below`. |
| `size_mm` | no | Per-label font-size override; defaults to `style.label_size_mm`. |
| `offset_mm` | no | Explicit distance from the element center for non-custom placement. |
| `x_mm` | custom only | Explicit X for `placement: custom`. |
| `y_mm` | custom only | Explicit Y for `placement: custom`. |

Without `offset_mm`, automatic placement is derived from visible hardware geometry plus the
corresponding style gap.

A label can override the panel-wide `style.label_size_mm` directly. This is useful for dense panels:

```yaml
- id: shift
  type: button
  x_mm: "7.4700"
  y_mm: "64.0700"
  diameter_mm: "5.1000"
  label:
    text: Shift
    placement: below
    size_mm: "2.0000"
```

Free-standing `artwork` text uses its own mandatory `size_mm`, for example `2.7500` for a channel heading.

### 8.4 Inverse output-jack backing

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
    size_mm: "3.0000"
  background:
    enabled: true
    width_mm: "9.3000"
    height_mm: "15.0000"
    radius_mm: "1.5000"
    top_padding_mm: "1.5000"
    hole_clearance_mm: "0.3500"
```

| Background key | Meaning |
| --- | --- |
| `enabled` | Enables true inverse output geometry. |
| `width_mm` | Total backing width. |
| `height_mm` | Total backing height. |
| `radius_mm` | Corner radius. |
| `top_padding_mm` | Distance from the top of the jack opening to the backing top. |
| `hole_clearance_mm` | Additional clearance around the physical jack opening. |

For PCB variants this is not simulated by placing dark text over a light rectangle. Panelgen creates a
filled backing and subtracts both the jack clearance and the actual configured-font glyph outlines.
The resulting negative label therefore exposes the underlying surface, for example black solder mask.

## 9. Jack-to-control connections

A `connection` belongs to a `jack` and references a control element by ID. It works for both input and
output jacks. The referenced control must currently be a `potentiometer`, `encoder`, `button`, or
`switch`.

Minimal example:

```yaml
- id: speed_cv
  type: jack
  direction: input
  x_mm: "4.9200"
  y_mm: "89.2000"
  diameter_mm: "6.3000"
  connection:
    control: speed
```

Defaults are `path: bezier`, `style: solid`, `semantic: accent`, and the panel-level
`style.link_width_mm`.

### 9.1 Common connection keys

| Key | Required | Values/default | Meaning |
| --- | --- | --- | --- |
| `control` | yes | element ID | Control this jack belongs to. |
| `path` | no | `bezier`, `rounded`, `wurly`; default `bezier` | Geometric route style. |
| `width_mm` | no | positive mm | Line thickness; defaults to `style.link_width_mm`. |
| `style` | no | `solid`, `dashed`, `dotted`; default `solid` | Stroke pattern. |
| `semantic` | no | `primary`, `accent`; default `accent` | Manufacturing layer role selected by the active variant. |
| `corner_radius_mm` | rounded only | non-negative mm; default `2.0000` | Rounded orthogonal corner radius. |
| `amplitude_mm` | wurly only | non-negative mm; default `1.2000` | Wave amplitude. |
| `waves` | wurly only | integer ≥ 1; default `5` | Number of complete waves. |
| `bezier` | bezier only | mapping | Optional explicit Bézier handles/sampling. |

The line starts at the referenced control center and ends at the jack center. Mechanical holes are
still independent geometry. When an accent connection is rendered onto copper, the PCB renderer clips
it around mechanical openings using `copper_edge_clearance_mm` plus half the line width.

### 9.2 Bézier connection

```yaml
connection:
  control: speed
  path: bezier
  width_mm: "0.6000"
  style: solid
  semantic: accent
  bezier:
    control_handle_mm: ["-15.0000", "15.0000"]
    jack_handle_mm: ["0.0000", "-40.0000"]
    segments: 48
```

The two handle vectors are offsets from the control center and jack center respectively. If omitted,
panelgen derives deterministic handles from the relative control/jack position. `segments` controls the
sampled approximation and must be at least four.

### 9.3 Straight/orthogonal connection with rounded corners

```yaml
connection:
  control: cutoff
  path: rounded
  width_mm: "0.5000"
  style: dashed
  semantic: primary
  corner_radius_mm: "2.5000"
```

The route is orthogonal with a deterministic intermediate track and quadratic rounded corners. Use
this when the visual language should resemble a clean routed trace rather than an organic curve.

### 9.4 Wurly connection

```yaml
connection:
  control: amount
  path: wurly
  width_mm: "0.4500"
  style: dotted
  semantic: accent
  amplitude_mm: "1.1000"
  waves: 5
```

`wurly` creates a sinusoidal, thread-like route between control and jack. `amplitude_mm: 0` degenerates
to a straight sampled line.

### 9.5 Line styles

```yaml
style: solid
style: dashed
style: dotted
```

SVG/PDF and KiCad use renderer-appropriate dash representations. KiCad receives native stroke types
(`solid`, `dash`, `dot`) rather than a visual raster approximation.

## 10. Freeform `artwork` (advanced/legacy)

Semantic jack connections should normally use `element.connection`. Freeform artwork remains available
for decoration that is not a relationship between a jack and a control.

Current primitive:

```yaml
artwork:
  - id: decorative_curve
    type: bezier
    semantic: accent
    width_mm: "0.6000"
    style: solid
    points:
      - ["10.0000", "20.0000"]
      - ["5.0000", "30.0000"]
      - ["15.0000", "50.0000"]
      - ["10.0000", "70.0000"]
```

Exactly four points define start, control point 1, control point 2, and end. `semantic` and `style`
follow the same meaning as connection artwork.

## 11. `generated_files_license`

The generator software itself is licensed separately under PolyForm Noncommercial 1.0.0. Generated
KiCad panel-design files can carry this hardware-design-oriented declaration:

```yaml
generated_files_license:
  license_id: CC-BY-NC-4.0
  license_name: Creative Commons Attribution-NonCommercial 4.0 International
  license_url: https://creativecommons.org/licenses/by-nc/4.0/
  copyright_holder: Example Name
  minimum_order_exception:
    enabled: true
    batches_per_calendar_year: 1
```

Current keys:

| Key | Meaning |
| --- | --- |
| `license_id` | `CC-BY-NC-4.0` or `CC-BY-NC-SA-4.0`. Use the license that you actually have the right to grant; imported or derived example content may require ShareAlike. |
| `license_name` | Human-readable license name. |
| `license_url` | Canonical license URL. |
| `copyright_holder` | Holder named in generated `LICENSE-GENERATED.md`. |
| `minimum_order_exception.enabled` | Enables the additional MOQ permission. |
| `minimum_order_exception.batches_per_calendar_year` | Maximum number of qualifying MOQ-only manufacturing batches per calendar year. |

When enabled, panelgen adds a separate additional permission allowing the stated number of
manufacturing batches solely to satisfy the manufacturer's then-current minimum order quantity;
surplus physical panels from those permitted batches may be sold or transferred. It does not permit
recurring production above MOQ or general commercial exploitation. The generated notice explicitly
states that this is an additional permission and does not alter the standard CC license text.

This mechanism is intended as a precise project policy, not legal advice. The copyright holder remains
responsible for choosing terms they have the right to grant.

## 12. `alternatives.yaml`

`alternatives.yaml` is optional. It derives related front-panel designs from one base `panel.yaml`; it is not an algorithm registry. Each alternative may deeply override normal mapping sections and may modify, add, or remove `elements` and `artwork` by stable ID. The fully resolved panel is validated again before rendering.

```yaml
schema: eurorack-panel-alternatives/v1

alternatives:
  - id: performance
    name: Performance
    output_dir: editions/performance

    overrides:
      metadata:
        revision: Performance
      elements:
        cutoff_cv:
          label:
            text: FM
            size_mm: "1.8000"
      artwork:
        mode-title:
          text: Performance

    remove:
      artwork:
        - legacy-marker

    add:
      artwork:
        - id: signal-flow
          type: arrow
          semantic: accent
          start: ["10.0000", "70.0000"]
          end: ["24.0000", "70.0000"]
          width_mm: "0.4000"
          head: end
```

| Key | Required | Meaning |
| --- | --- | --- |
| `schema` | yes | Exactly `eurorack-panel-alternatives/v1`. |
| `alternatives` | yes | Non-empty list of derived panel definitions. |
| `alternatives[].id` | yes | Stable unique alternative ID. |
| `alternatives[].name` | no | Human-readable display identity; defaults to `id`. |
| `alternatives[].output_dir` | no | Relative output root for this alternative. |
| `alternatives[].overrides` | no | Deep top-level patches plus ID-addressed `elements`/`artwork` patches. |
| `alternatives[].add` | no | New `elements` and/or `artwork` entries. |
| `alternatives[].remove` | no | Lists of existing element/artwork IDs to remove. |

Unknown IDs in `overrides` or `remove` are errors. Added IDs must not collide with existing IDs. This strictness makes base-panel refactors fail visibly instead of silently producing partially applied derived designs.

For the complete derivation model and examples, see [Panel Alternatives](alternatives.md).

## 13. Variant YAML files

`--variants` is optional. If omitted, panelgen uses the built-in KiCad Standard PCB variant. When a directory is supplied, every `*.yaml` file directly inside it is one explicit variant. Files are
read in lexical filename order and IDs must be unique.

### 13.1 PCB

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

Allowed top-level PCB keys are exactly `id`, `kind`, `output_dir`, `artwork`, and `fabrication`.
`artwork.primary` and `artwork.accent` are required; `accent_mask_opening` is optional. Current
`fabrication` metadata keys are `soldermask`, `silkscreen`, and `surface_finish`.

### 13.2 Overlay

```yaml
id: overlay
kind: overlay
output_dir: overlay
outputs:
  - print_svg
  - print_pdf
  - cut_svg
```

Allowed outputs are exactly `print_svg`, `print_pdf`, and `cut_svg`. At least one is required.

### 13.3 Metal

```yaml
id: metal
kind: metal
output_dir: metal
outputs:
  - machining_dxf
  - artwork_svg
```

Allowed outputs are exactly `machining_dxf` and `artwork_svg`. At least one is required. DXF units are
millimeters by renderer contract; there is no separate `units` key.

Variant files intentionally reject unknown keys so a typo cannot silently produce a plausible but
incorrect manufacturing package.

## 14. Complete minimal working set

The true minimum is one file:

```text
frontpanel/
└── panel.yaml
```

With that input, `panelgen build --panel frontpanel/panel.yaml --output-dir build/frontpanel` generates one KiCad Standard PCB project. Add `alternatives.yaml` only when related panel designs should be derived from the base definition, and add a `variants/` directory only for explicit alternate output/manufacturing policies.

`panel.yaml`:

```yaml
schema: eurorack-panel/v1
panel:
  id: demo
  name: Demo
  format: eurorack-3u
  hp: 4
  height_mm: "128.5000"
  thickness_mm: "1.6000"
fonts:
  ubuntu_medium:
    family: Ubuntu
    style: Medium
    weight: 500
    kicad_face: Ubuntu
identity:
  module: {x_mm: "10.0000", y_mm: "10.0000", anchor: baseline}
style:
  font_id: ubuntu_medium
  title_size_mm: "4.6000"
  alternative_size_mm: "3.0000"  # harmless default; used only when algorithms are supplied
  label_size_mm: "2.1000"
  silk_thickness_mm: "0.3000"
elements:
  - id: control
    type: potentiometer
    x_mm: "10.0000"
    y_mm: "40.0000"
    diameter_mm: "7.3000"
    cap_diameter_mm: "14.3000"
    label: {text: Amount, placement: below}
  - id: input
    type: jack
    direction: input
    x_mm: "10.0000"
    y_mm: "90.0000"
    diameter_mm: "6.3000"
    connection:
      control: control
      path: rounded
      style: solid
      width_mm: "0.6000"
      corner_radius_mm: "2.0000"
```

Optional alternative definitions and manufacturing variants can be added later without duplicating the base `panel.yaml`.

Minimal build:

```bash
python panelgen.py build \
  --panel frontpanel/panel.yaml \
  --output-dir build/frontpanels
```

The result uses the built-in `kicad-standard` variant and contains no synthetic bank, algorithm, or alternative identity.

## Artwork primitives and external SVG assets

`artwork` is for visible panel graphics that are not mechanical openings and are not generated from a jack-to-control `connection`. Every artwork entry has a stable `id` and may select `semantic: primary` or `semantic: accent`. The semantic role is mapped by the selected manufacturing variant, for example to `F.SilkS` or to ENIG copper plus a solder-mask opening.

The current schema supports seven artwork types: `line`, `rectangle`, `circle`, `arrow`, `bezier`, `text`, and `svg`.

### `circle`

Use `circle` for rings, filled button backgrounds, calibration marks, or other circular graphics that are not mechanical holes.

```yaml
artwork:
  - id: note-ring-01
    type: circle
    semantic: primary
    x_mm: "44.3000"
    y_mm: "34.8600"
    diameter_mm: "7.6200"
    fill: true
    stroke: true
    stroke_width_mm: "0.4000"
```

Fields:

- `x_mm`, `y_mm`: circle center in panel coordinates.
- `diameter_mm`: visible artwork diameter.
- `fill`: optional, default `false`.
- `stroke`: optional, default `true`.
- `stroke_width_mm`: optional, default `0.3000`; must be positive when `stroke` is enabled.
- At least one of `fill` and `stroke` must be enabled.

A filled circle does not create a mechanical opening. If a physical button or LED is located at the same center, define that separately under `elements`.

### `text`

Use `text` for free-standing labels that are not attached to an `element`, such as channel headings.

```yaml
  - id: channel-a-label
    type: text
    semantic: primary
    text: Channel A
    x_mm: "12.5500"
    y_mm: "77.4050"
    size_mm: "4.0000"
    anchor: baseline-center
```

`anchor` can be `baseline-center` or `center`. `baseline-center` is useful when converting coordinates from SVG or other typography sources whose `y` coordinate is a text baseline.

### `svg`

Use `svg` for reusable filled vector artwork. External assets are deliberately referenced from YAML rather than embedded as long inline path strings.

```yaml
  - id: note-icon-01
    type: svg
    semantic: primary
    file: assets/note-01.svg
    x_mm: "32.6400"
    y_mm: "33.3600"
    width_mm: "3.0000"
    height_mm: "3.0000"
    anchor: top-left
```

Rules:

- `file` must be a relative `.svg` path below the directory containing `panel.yaml`.
- Absolute paths and `..` escapes outside the panel source directory are rejected. This keeps panel projects portable and safe for submodule/CI use.
- `x_mm` and `y_mm` position the target rectangle.
- `width_mm` and `height_mm` define the exact physical size on the panel.
- `anchor` is `top-left` by default and may also be `center`.
- The SVG must contain a `viewBox`, or explicit width/height values in millimeters.
- The current `eurorack-panel/v1` SVG subset renders **filled `<path>` geometry**. Path curves and arcs are flattened deterministically for KiCad polygon output. Stroke-only SVG artwork should be expressed with native panel primitives or converted to filled paths first.
- SVG colors are not manufacturing colors. The YAML `semantic` role controls the actual KiCad/fabrication layer.

For legacy designs that embed path strings directly in source code, the preferred migration is:

1. Extract each logical pictogram into its own `.svg` file.
2. Preserve the source `viewBox`/coordinate system.
3. Store the files beside the panel definition, normally under `assets/`.
4. Reference each asset from YAML using `type: svg` and explicit millimeter placement.
5. Validate the converted geometry against the legacy design before deleting the old inline representation.

The `examples/FreeModular/Quantizer/` fixture demonstrates this migration with twelve extracted note pictograms, their original filled/outlined button-ring backgrounds, and the source logo as separately referenced vector assets.

<p align="center">
  From Munich with 🖤
</p>
