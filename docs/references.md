# Engineering References

This page records external specifications and tool documentation that influence generated geometry or
the manufacturing pipeline. Keeping provenance explicit makes dimensional constants reviewable rather
than accidental.

## Eurorack mechanical dimensions

The current 3U profile is based on Doepfer's A-100 mechanical documentation:

- A-100 technical information: <https://doepfer.de/pdf/Info_A100_english.pdf>

Doepfer documents a final front-panel height of 128.5 mm, 1 HP as a nominal 5.08 mm pitch, and actual
panel widths slightly below the nominal multiples to provide assembly clearance. The generator stores
only published actual widths it has intentionally adopted; unknown HP widths require an explicit
`panel.width_mm` instead of extrapolation.

These values are profile inputs, not a guarantee that every third-party case, rail, threaded strip, or
sliding-nut system has identical practical tolerance.

## KiCad manufacturing CLI

PCB verification/export uses KiCad's command-line interface rather than a custom Gerber writer:

- KiCad 10 CLI documentation: <https://docs.kicad.org/10.0/en/cli/cli.html>

The repository integration build uses KiCad for DRC and for Gerber/Excellon output after Python has
generated the `.kicad_pcb` and `.kicad_pro` source files.

## License

The repository carries the unmodified PolyForm Noncommercial License 1.0.0 text plus the project's
Required Notice:

- PolyForm Noncommercial 1.0.0: <https://polyformproject.org/licenses/noncommercial/1.0.0>

The public license allows use, modification, and distribution only within its noncommercial-purpose
terms. `LICENSE.md` and `NOTICE` in this repository are authoritative for this project.

## Font inputs

Fonts are production inputs because glyph outlines affect negative artwork and typography geometry.
The project therefore references fonts by configuration and does not redistribute third-party font
files. A host project is responsible for ensuring that its selected font license permits the intended
use and that the same font is available to every relevant renderer/tool environment.
