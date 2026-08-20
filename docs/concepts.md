# Core Concepts

## YAML is the source of truth

A module repository maintains panel intent in YAML and regenerates CAD/manufacturing artifacts. No
pre-existing `.kicad_pcb` or `.kicad_pro` is required.

This prevents independent PCB, ENIG, overlay and metal masters from drifting apart.

## Coordinates are mechanical

The physical upper-left panel corner is `(0, 0)`; X increases right, Y increases down. Dimensions are
millimeters. Circular openings use center X/Y plus diameter. Mechanical source values are loaded as
`Decimal`.

## Eurorack dimensions are explicit

The current implementation is 3U-first with 128.5000 mm panel height. Known HP sizes use explicit
published actual-width entries. If a width is not known, panelgen requires `panel.width_mm` instead of
turning nominal rack pitch into an assumed manufacturing dimension.

## Elements describe hardware intent

Current element types are mounting hole, potentiometer, encoder, jack, LED, button, switch and generic
hole. An element's opening is mechanical; additional semantics describe visible knob/cap diameter,
labels, jack direction, inverse output backing and jack-to-control relationships.

## A jack can belong to a control

`connection.control` turns a visual line into a semantic relationship. Both input and output jacks can
reference a potentiometer, encoder, button or switch.

Routing is presentation policy:

- `bezier` for organic cubic curves,
- `rounded` for orthogonal routes with rounded corners,
- `wurly` for a sinusoidal thread-like route.

Stroke policy is independent: `solid`, `dashed`, or `dotted`, with configurable thickness. The same
connection is reused by PCB and vector renderers rather than redrawn separately.

## Inputs and outputs are different semantics

Jacks declare `direction: input` or `direction: output`. Outputs may request a true negative backing.
On a white-silk/black-mask board, label glyphs are subtracted from the white backing so black solder
mask is physically visible through the text.

## Semantic artwork is mapped by variants

`primary` and `accent` are design roles, not fixed PCB layers. A variant may map accent to white
silkscreen, exposed ENIG-finished copper or a vector artwork layer. This is what allows one panel model
to drive different manufacturing processes.

## Typography is production data

Fonts are registered centrally. PDF and glyph-outline operations reject silent fallback. KiCad output
records the intended TrueType face. For reproducibility, a host project may point to an exact legally
redistributable local font file.

## Generated KiCad projects are reviewable artifacts

Each PCB output is a fresh `.kicad_pro` + `.kicad_pcb` pair that can be opened directly. A provenance
block outside the board on `Cmts.User` records generator, timestamp, source and generated-design license.

## Manufacturing is a second explicit phase

Panelgen first generates reviewable KiCad source. `kicad-cli` then performs DRC and writes Gerber/drill
data. Manufacturing output is packaged as timestamped ZIPs rather than left as loose files.

## Generated output is disposable; reviewed packages are traceable

Normal development should regenerate `build/`. A hardware release can retain reviewed timestamped ZIPs
and checksums as immutable release artifacts tied to the host commit, submodule commit and YAML source.

<p align="center">
  From Munich with 🖤
</p>
