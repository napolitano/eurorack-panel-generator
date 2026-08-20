# Engineering References

This page records external specifications and documentation that influence geometry, output format or
licensing decisions. References are provenance for design decisions, not a substitute for reviewing the
current upstream specification before manufacturing.

## Eurorack mechanical dimensions

The current 3U profile adopts values from Doepfer's A-100 mechanical documentation:

- <https://doepfer.de/pdf/Info_A100_english.pdf>

The source documents 128.5 mm panel height, nominal 1 HP = 5.08 mm rack pitch, and actual panel widths
slightly below nominal multiples for assembly clearance. Panelgen stores only explicitly adopted actual
widths; other HP counts require `panel.width_mm`.

## KiCad file and CLI behavior

- KiCad 10 CLI: <https://docs.kicad.org/10.0/en/cli/cli.html>
- KiCad S-expression format: <https://dev-docs.kicad.org/en/file-formats/sexpr-intro/>

KiCad documents the canonical `Cmts.User` user-comments layer and text justification capabilities. The
manufacturing pipeline delegates DRC, Gerber and Excellon generation to `kicad-cli` rather than writing
those formats independently.

## Generator software license

The repository carries the unmodified PolyForm Noncommercial License 1.0.0 plus its Required Notice:

- <https://polyformproject.org/licenses/noncommercial/1.0.0>

`LICENSE.md` and `NOTICE` are authoritative for the generator software.

## Generated panel-design license

Generated KiCad design files currently support CC BY-NC 4.0:

- <https://creativecommons.org/licenses/by-nc/4.0/>
- Creative Commons licensing considerations: <https://creativecommons.org/share-your-work/licensing-considerations/version4/>

Creative Commons explicitly describes the possibility of granting permissions above those supplied by
the standard license. Panelgen therefore leaves the CC BY-NC 4.0 text intact and expresses the optional
MOQ policy as a separate additional permission in `LICENSE-GENERATED.md` and the KiCad provenance
comment.

This repository mechanism is not legal advice. A project author must have the rights required to grant
both the base license and additional permission.

## Doxygen

- Source documentation: <https://www.doxygen.nl/manual/docblocks.html>
- Output customization: <https://www.doxygen.nl/manual/customize.html>

Doxygen supports Python documentation extraction. The repository uses Python docstrings as canonical
source documentation and post-processes generated HTML to add repository branding without replacing
Doxygen's version-dependent default HTML footer template.

## Font inputs

Fonts are production inputs because glyph outlines affect negative artwork and typography geometry.
This repository does not redistribute third-party font binaries. A host project is responsible for the
license and reproducibility of any selected font.

<p align="center">
  From Munich with 🖤
</p>
