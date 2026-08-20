# Core Concepts

## YAML is the source of truth

A host project should maintain panel intent in YAML and regenerate all CAD/manufacturing artifacts.
The normal build does not require a pre-existing `.kicad_pcb` or `.kicad_pro` file.

This avoids the common failure mode where a PDF, PCB front panel, ENIG panel, and metal drawing are
edited independently and slowly drift apart.

## Coordinate system

The physical upper-left corner of the panel is `(0, 0)`.

- positive X moves right,
- positive Y moves down,
- dimensions are millimeters,
- circular openings use center X/Y plus diameter.

The YAML convention uses decimal millimeter strings such as `"10.0000"`. Internally the model uses
`Decimal`, avoiding binary floating-point as the source representation for mechanical dimensions.

## Panel format

The current development implementation supports 3U Eurorack. Panel height is 128.5000 mm.

For HP widths where the project has an explicit published actual-width profile, `hp` can resolve the
manufacturing width. Otherwise `width_mm` must be provided. The generator intentionally refuses to
invent a production width from nominal `HP × 5.08 mm` alone.

## Elements

An element represents a physical panel interaction or opening. Current schema types include:

- mounting hole,
- potentiometer,
- encoder,
- jack,
- LED,
- button,
- switch,
- generic hole.

The element center is mechanical. Additional visual semantics can describe knob/cap diameter, labels,
jack direction, output backing, and future scales.

## Input and output jacks

`jack` elements must declare `direction: input` or `direction: output`.

Outputs can opt into a negative backing treatment. The backing is real geometry: the jack opening and
text glyphs are subtracted from a filled region. On a white-silkscreen/black-mask PCB this exposes the
black solder mask through the label rather than drawing black ink that does not exist in PCB silk.

## Artwork semantics and manufacturing variants

Panel intent and manufacturing realization are separate concepts. The same visual identity can map to:

- white silkscreen on a standard PCB,
- exposed ENIG-finished copper on an ENIG PCB,
- a vector print layer for vinyl,
- a print/engraving artwork layer for metal.

That mapping belongs in variant definitions rather than duplicating the panel geometry.

## Typography is part of the production contract

A font is registered once and selected by `style.font_id`. The generator refuses silent PDF font
substitution. Negative text geometry also uses the resolved font file, ensuring that printed previews
and subtracted PCB glyphs originate from the same typeface.

For KiCad output, the requested font must be available in the KiCad environment as well.

## Generated output is disposable

Generated files should normally be ignored in normal development branches and recreated in CI.
Published releases may attach verified manufacturing ZIPs as release assets later, once the project
has an actual release process.
