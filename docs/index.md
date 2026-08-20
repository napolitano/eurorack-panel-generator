# Eurorack Panel Generator Documentation

Eurorack Panel Generator is a YAML-driven front-panel generation tool for reproducible Eurorack
hardware development. It converts one declarative panel model into KiCad PCB projects, standard and
ENIG PCB variants, 1:1 print overlays, and metal-fabrication files.

The project is currently **unreleased / pre-alpha**. The documentation describes the development
contract as it exists on the default branch; it does not imply a stable `0.1.0` API yet.

## Documentation map

- [Getting Started](getting-started.md) — install dependencies and generate the Drift example.
- [CLI Reference](cli-reference.md) — commands, options, output ownership, and Windows source execution.
- [Core Concepts](concepts.md) — coordinate system, source-of-truth rules, elements, artwork, and variants.
- [YAML Reference](yaml-reference.md) — panel schema fields and element semantics.
- [Variants](variants.md) — PCB standard, ENIG, overlay, and metal variant definitions.
- [Manufacturing](manufacturing.md) — what is generated, what KiCad exports, and what must still be reviewed.
- [Submodule Integration](submodule-integration.md) — embed the generator in an existing module repository.
- [CI Integration](ci-integration.md) — automate generation and KiCad manufacturing checks.
- [Architecture](architecture.md) — internal model, renderers, output ownership, and design boundaries.
- [Development](development.md) — test, lint, package, document, and contribute.
- [Troubleshooting](troubleshooting.md) — common Python, font, KiCad, and wiki problems.
- [FAQ](faq.md) — concise answers to recurring design and workflow questions.
- [Engineering References](references.md) — provenance for mechanical dimensions, KiCad export, and licensing.

## Source-of-truth policy

`docs/` is canonical. The GitHub Wiki is generated from these Markdown files by
`.github/workflows/wiki.yml`. Direct edits in the wiki are not retained; the next sync overwrites
managed wiki pages.

The generator itself follows the same principle: project YAML is canonical and generated CAD files
are outputs, not hand-maintained masters.

