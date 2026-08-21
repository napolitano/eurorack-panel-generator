# Panel Alternatives

`alternatives.yaml` is an optional derivation mechanism for projects that need several related front-panel designs without duplicating an entire `panel.yaml`.

It is deliberately **not** an algorithm abstraction. An alternative can change labels, metadata, styling, mechanical elements, controls, cutouts, connections, and artwork. It can also add or remove elements and artwork by stable ID. If a project has only one panel design, do not create an alternatives file.

## Base panel versus alternative versus variant

These concepts are independent:

- `panel.yaml` describes the base physical and visual panel design.
- `alternatives.yaml` derives one or more different panel designs from that base.
- `variants/*.yaml` controls how a resolved design is manufactured or exported, for example KiCad Standard, ENIG, overlay, or metal output.

A useful mental model is:

```text
panel.yaml
    │
    ├──────────────► base panel
    │
    └─ alternatives.yaml
          ├────────► alternative A
          ├────────► alternative B
          └────────► alternative C

Each resolved panel design
    │
    └─ variants/*.yaml (optional)
          ├────────► PCB Standard
          ├────────► PCB ENIG
          ├────────► Overlay
          └────────► Metal
```

## File format

```yaml
schema: eurorack-panel-alternatives/v1

alternatives:
  - id: performance
    name: Performance
    output_dir: performance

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

## Stable IDs are the patch contract

Overrides and removals address `elements` and `artwork` by their `id`. IDs in the base panel therefore form the stable derivation interface. An override of an unknown ID is an error; removing an unknown ID is also an error. Additions must use IDs that do not already exist.

This strict behavior prevents a renamed base element from silently leaving an alternative partially applied.

## `overrides`

Top-level mapping sections are deep-merged. `elements` and `artwork` use ID-addressed patches.

For example:

```yaml
overrides:
  style:
    label_size_mm: "2.0000"

  elements:
    cutoff:
      label:
        text: Frequency
```

The example above leaves all unspecified fields unchanged.

## `add`

New elements and artwork can be appended:

```yaml
add:
  elements:
    - id: mode_led
      type: led
      x_mm: "12.0000"
      y_mm: "70.0000"
      diameter_mm: "3.1000"

  artwork:
    - id: mode-ring
      type: circle
      semantic: primary
      x_mm: "12.0000"
      y_mm: "70.0000"
      diameter_mm: "6.0000"
      fill: false
      stroke: true
```

The resolved panel is validated exactly like a normal `panel.yaml`, including geometry collisions and panel boundaries.

## `remove`

Existing elements or artwork can be removed by ID:

```yaml
remove:
  elements:
    - legacy_button
  artwork:
    - legacy_caption
```

## Output directories

`output_dir` is optional. When present it selects the relative directory below the build root for that alternative. It must remain inside the selected output root.

```yaml
- id: black-edition
  name: Black Edition
  output_dir: editions/black
```

## Building alternatives

```bash
panelgen build \
  --panel frontpanel/panel.yaml \
  --alternatives frontpanel/alternatives.yaml \
  --output-dir build/frontpanel
```

If `--variants` is omitted, each resolved alternative uses the built-in **KiCad Standard** output policy.

## When not to use alternatives

Do not introduce alternatives just because the generator supports them. Separate `panel.yaml` files are clearer when designs do not share a meaningful common base. Alternatives are most useful when the majority of geometry and design intent is shared and the differences are small enough to remain understandable as explicit overrides.

<p align="center">
  From Munich with 🖤
</p>
