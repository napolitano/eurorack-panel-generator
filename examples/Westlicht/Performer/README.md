# Performer Example

This is the deliberately complex static-panel example. It demonstrates that panelgen can reconstruct a production-style panel from declarative mechanics and artwork rather than treating a flattened silkscreen image as the panel definition.

The example is derived from the public `westlicht/performer-hardware` front-panel design. The source front panel is 34 HP and 172.5 × 128.27 mm. Its hardware design is published under Creative Commons Attribution-NonCommercial-ShareAlike 4.0, and this derived example retains that license. The original Westlicht logo/wordmark is intentionally not reproduced.

The YAML contains all **104 mechanical openings** reconstructed from the source KiCad board:

- 95 real NPTH mechanical holes/slots,
- the encoder opening,
- the 82 × 22 mm display cutout,
- five rectangular function-button cutouts,
- USB and microSD cutouts.

It also models the visible front-panel semantics directly:

- jack and button labels are YAML labels,
- `F1`–`F5`, `T1`–`T8`, `S1`–`S16`, and their secondary captions are native text,
- the encoder scale, separators, state dots, and frame lines are primitive artwork,
- only the small input/output direction triangles are external SVG assets; they contain no text.

There is deliberately **no monolithic Performer silkscreen SVG**. This makes the example useful as a panelgen reference: changing a label, moving a jack, changing a cutout, or replacing a primitive remains a declarative edit instead of an SVG-editing exercise.

Source: https://github.com/westlicht/performer-hardware

<p align="center">
  From Munich with 🖤
</p>
