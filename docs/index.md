# Eurorack Panel Generator Documentation

Eurorack Panel Generator is a YAML-driven tool for reproducible Eurorack front-panel CAD and
manufacturing workflows. One source model can produce editable KiCad PCB projects, standard/ENIG PCB
variants, 1:1 overlays, metal fabrication files and timestamped Gerber/drill ZIP packages.

The project is **unreleased / pre-alpha**. These pages document the current development contract; they
do not imply a stable `0.1.0` API.

## Documentation map

- [Getting Started](getting-started.md) — source execution through KiCad/Gerber output.
- [CLI Reference](cli-reference.md) — commands, overwrite policy and manufacturing export.
- [Core Concepts](concepts.md) — model, connections, typography and manufacturing semantics.
- [Complete YAML Reference](yaml-reference.md) — exact panel, algorithm and variant construction.
- [Variants](variants.md) — PCB standard/ENIG, overlay and metal policies.
- [Manufacturing](manufacturing.md) — KiCad projects, provenance, licenses and Gerber ZIPs.
- [Submodule Integration](submodule-integration.md) — host-repository integration model.
- [CI Integration](ci-integration.md) — automated generation and KiCad qualification.
- [Architecture](architecture.md) — source structure, determinism and ownership contracts.
- [Source Code Reference](source-reference.md) — Doxygen, docstrings and naming policy.
- [Development](development.md) — local quality gates and regression expectations.
- [Troubleshooting](troubleshooting.md) — common setup/build/manufacturing errors.
- [FAQ](faq.md) — recurring workflow and licensing questions.
- [Engineering References](references.md) — upstream mechanical, KiCad, Doxygen and license provenance.

## Source-of-truth policy

`docs/` is canonical. `.github/workflows/wiki.yml` publishes a generated GitHub Wiki mirror. Direct
changes to managed Wiki pages are overwritten by the next sync.

The same principle applies to CAD: YAML is source; generated KiCad/vector/manufacturing files are
derived artifacts.

<p align="center">
  From Munich with 🖤
</p>
