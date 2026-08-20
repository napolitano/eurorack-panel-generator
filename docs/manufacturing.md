# Manufacturing Outputs

This project separates **panel modeling** from **manufacturing export**. Python generates deterministic
source artifacts; KiCad performs PCB DRC and Gerber/drill export.

## PCB workflow

For every PCB variant the generator writes:

- a fresh `.kicad_pcb`,
- a fresh `.kicad_pro`,
- `fabrication.json` containing human-readable manufacturing intent.

Run:

```bash
./scripts/export_kicad.sh build/frontpanels
```

The script runs `kicad-cli pcb drc`, then exports front/back copper, solder mask, silkscreen,
`Edge.Cuts`, and Excellon drill data for each generated board.

## Standard versus ENIG

A standard variant normally keeps visual artwork on silkscreen. An ENIG variant may intentionally
place visual elements on exposed front copper so the surface finish becomes part of the panel design.

ENIG is therefore not merely an order checkbox in this workflow; it can be a distinct layer-mapping
variant derived from the same semantic panel model.

## Negative output labels

A backed output jack is rendered as filled geometry minus two things:

1. the jack opening plus configured visual clearance,
2. the actual label glyph outlines.

On a black-mask, white-silkscreen PCB, the letters are black because there is no white silkscreen in
those glyph areas. This is an absence of silk, not a black printed layer.

## PDF/SVG overlays

Overlay output is generated at physical panel dimensions. Before cutting or printing a production
piece:

- use 100% / actual-size printing,
- disable fit-to-page scaling,
- measure a known dimension on a test print,
- verify every cutout against the real hardware stack-up.

## Metal panels

`machining.dxf` is intended to carry only physical panel geometry. `artwork.svg` is separate. This is
safer than mixing machining and decoration in one drawing and lets different fabrication vendors map
artwork to their own finishing process.

## What the generator does not guarantee

Passing CI does not certify a manufactured panel. The generator cannot know:

- your exact jack washer/nut stack,
- knob skirt dimensions unless supplied,
- a PCB manufacturer's registration tolerances,
- metal-fabricator tool compensation,
- printer/plotter calibration,
- whether a selected board finish matches `fabrication.json`.

For a new hardware design, always verify a mechanical prototype or a 1:1 print before ordering a
production batch.

## Release artifacts

The repository is currently unreleased. During development, generated manufacturing files are CI
artifacts rather than versioned release assets. A future release process should attach checksummed,
DRC-verified production ZIPs to a tag rather than committing large generated trees to the source
branch.
