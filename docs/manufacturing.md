# Manufacturing Outputs

Eurorack Panel Generator separates source generation from PCB manufacturing export. YAML describes the
panel; panelgen creates complete KiCad projects; KiCad itself performs DRC and writes Gerber/Excellon
manufacturing data.


## Mechanical holes in generated KiCad projects

Circular holes and slots are emitted as KiCad `NPTH, Mechanical` pads. KiCad pads belong to footprints,
so Panelgen wraps each opening in a `board_only` footprint with no reference designator. Seeing both an
NPTH pad and a footprint in the PCB Editor selection popup is therefore expected: they are the pad and its
required container, not two separate holes. The pad size equals the drill size, so no copper annulus is
created. Rectangular and other routed cutouts remain closed `Edge.Cuts` geometry.

## Generated KiCad project

Each PCB target produces matching files with the same basename. The basename is compact for static panels and expands only when optional matrix/variant identities require it:

```text
<generated-target>.kicad_pro
<generated-target>.kicad_pcb
fabrication.json
LICENSE-GENERATED.md
```

Open the `.kicad_pro` directly in KiCad. No original board, copied template, or schematic is required
to open and inspect the generated front-panel PCB project.

The board contains the panel outline/openings, selected artwork layers, typography and a provenance
block on `Cmts.User` (`User.Comments`). The provenance begins 5 mm to the right of the physical panel
and is top-aligned, so it cannot become front-panel artwork accidentally.

## Provenance comment

The generated User.Comments text records:

- generator and version,
- UTC generation time,
- source `panel.yaml`,
- generated-design license,
- MOQ additional permission when enabled.

KiCad's built-in stroke font is intentionally used for this comment so provenance remains readable
without the panel's custom artwork font.

## Generated-design license

The **generator software** is PolyForm Noncommercial 1.0.0. Generated KiCad panel-design files use a
separate policy because they are hardware/design artifacts rather than the generator software itself.

The current supported declaration is CC BY-NC 4.0. A project may additionally enable a narrow MOQ
permission in `panel.yaml`. The generated `LICENSE-GENERATED.md` then permits a limited number of
calendar-year manufacturing batches solely to satisfy the manufacturer's then-current minimum order
quantity and permits surplus physical units from those batches to be sold/transferred.

The additional permission is stated separately; it does not rewrite the Creative Commons license.
This is a project licensing mechanism, not legal advice. Only a rights holder can grant the permission.

## PCB DRC and Gerber export

With KiCad 10.x available:

```bash
panelgen export-gerbers --root build/frontpanels
```

For every `.kicad_pcb`, the exporter runs:

1. `kicad-cli pcb drc` with error-severity violations causing failure;
2. `kicad-cli pcb export gerbers`;
3. `kicad-cli pcb export drill --format excellon --generate-map --map-format pdf`;
4. ZIP creation.

The current layer set is:

```text
F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts
```

Unused layers may result in empty/omitted vendor-relevant content depending on KiCad output, but the
export command is explicit and reviewable.

## Timestamped ready-to-upload ZIPs

One UTC timestamp is resolved for an entire export invocation. Example:

```text
example-module-pcb-enig-gerbers-20260821T011700Z.zip
```

The source board is copied to a temporary board with the same timestamp before KiCad export. Therefore
Gerber, drill, job and DRC member names also include that exact timestamp, preserving coherent internal
references.

No loose Gerber directory is retained after packaging.

For reproducible builds, define `SOURCE_DATE_EPOCH` before both generation and export.

## Collision policy

Without `--force`, an existing same-name ZIP is a hard error. For a tree export, **all** planned ZIP
paths are preflighted before KiCad is invoked, preventing a half-refreshed manufacturing matrix.

```bash
panelgen export-gerbers --root build/frontpanels --force
```

`--force` replaces only the exact timestamped manufacturing ZIPs being generated.

## Standard PCB versus ENIG

A standard variant can map both `primary` and `accent` to `F.SilkS`.

An ENIG design normally maps:

```yaml
artwork:
  primary: F.SilkS
  accent: F.Cu
  accent_mask_opening: F.Mask
```

This makes semantic accent artwork actual exposed copper. Selecting ENIG at the manufacturer is still a
separate ordering decision; `fabrication.json` is descriptive metadata, not an order API.

## Pre-order review checklist

Before ordering any generated front panel, verify at minimum:

- exact panel width/height and mounting geometry,
- every pot/jack/LED/switch opening against the actual hardware drawing and assembled PCB,
- copper-to-edge/slot clearance,
- mask openings and intended ENIG exposure,
- inverse output-jack artwork,
- custom-font appearance,
- front/back orientation,
- board thickness,
- solder-mask, silkscreen and surface-finish selections in the vendor UI,
- a Gerber viewer rendering of the final ZIP,
- 1:1 print dimensions for overlay workflows.

Passing software tests and KiCad DRC is necessary but does not substitute for fabrication review.

<p align="center">
  From Munich with 🖤
</p>
