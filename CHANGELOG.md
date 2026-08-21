# Changelog

All notable changes to this project will be documented in this file.

The project is **unreleased**. There are no stable releases or compatibility guarantees yet. The
first public release is currently targeted at `0.1.0`.

## [Unreleased]
- Rebuild the Westlicht Performer example as a genuinely declarative panel: all 104 mechanical openings are explicit YAML elements, visible labels are native text, simple graphics use primitives, and the former monolithic silkscreen SVG is removed.

- Refine the FreeModular Quantizer example typography: 2.00 mm menu-button labels and 2.75 mm channel headings; document per-label sizing and NPTH hole representation.

- Added reusable `circle`, `text`, and external `svg` artwork primitives to `eurorack-panel/v1`.
- Added a static Quantizer example with extracted SVG pictograms, ring fills/outlines, compact jack labels, and reusable asset references.

### Added

- YAML as the sole source of truth for Eurorack panel geometry.
- Fresh KiCad `.kicad_pcb` and `.kicad_pro` generation without template boards.
- Standard PCB, ENIG PCB, 1:1 overlay, and metal-fabrication output variants.
- Dynamic algorithm × manufacturing-variant build matrices.
- Exact font selection with explicit refusal of silent font substitution.
- True negative output-jack artwork with glyph and jack clearances subtracted from the backing.
- Managed output ownership for safe use inside host repositories.
- Git-submodule integration and caller-selected output directories.
- Multiple representative fixtures: a static Quantizer panel and an advanced Drift matrix stress fixture.
- Repository CI, CodeQL scanning, Dependabot, contribution templates, and generated GitHub Wiki.
- Comprehensive user, schema, manufacturing, integration, and contributor documentation.
- Semantic jack-to-control connections with Bézier, rounded, and wurly routing plus solid/dashed/dotted strokes.
- Generated KiCad provenance on `Cmts.User` with source, timestamp, license, and optional MOQ permission.
- Separate CC BY-NC 4.0 generated-design licensing with configurable MOQ additional permission.
- Timestamped Gerber/drill ZIP packaging with full-tree collision preflight.
- Doxygen source reference and public-docstring CI contract.
- JSON Schemas for panel, algorithm-matrix, and variant YAML inputs.
- Native KiCad drawing-sheet title blocks and per-target project text variables.
- Static-panel builds that require only `panel.yaml`, plus a built-in KiCad Standard default when no variant directory is supplied.

### Changed

- Documentation now consistently presents panelgen as a general declarative Eurorack front-panel generator; Drift is documented only as an advanced matrix regression fixture.
- Package version is now `0.1.0.dev0` to make the unreleased status explicit.
- Documentation under `docs/` is canonical; the GitHub Wiki is generated from it.
- The repository no longer carries or requires original Drift KiCad files.

### Fixed

- Restored the Drift module title to the original upper title zone and moved algorithm names to the
  former lower logo area.
- Drift typography uses Ubuntu Medium consistently.
- ENIG mask artwork no longer adds an unintended design-side halo around copper artwork.
- Output-jack backing matches the original inverse-artwork treatment rather than positive text over
  a filled block.
- Font discovery no longer assumes `fontconfig`; installed Windows/macOS/Linux TTF/OTF fonts can be
  resolved directly, and `validate` now checks the exact render font before a build.
- Inverse glyph construction now unions overlapping TrueType contours instead of XORing them, fixing
  malformed negative lettering; labels can also override the global label size when required.
- CI invokes the KiCad export helper through Bash, avoiding executable-bit failures in containers.
- Wiki synchronization distinguishes Wiki initialization from credentials and can try `GITHUB_TOKEN`
  before requiring the dedicated `WIKI_PUSH_TOKEN`.
- Ruff-reported import, UTC, unused-symbol, and strict-zip issues are corrected.
- Inverse-output polygon decomposition now uses constrained triangulation, eliminating the
  triangular silk gaps that could corrupt negative glyphs such as the lowercase `t` in `Out`.

<p align="center">
  From Munich with 🖤
</p>
