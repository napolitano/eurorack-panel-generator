# Architecture

Eurorack Panel Generator is deliberately a small pipeline rather than a CAD application. YAML is
parsed into a validated Eurorack model; renderer-specific code derives reviewable artifacts; KiCad
remains authoritative for PCB DRC and manufacturing export.

```text
panel.yaml ─────────────────► validated panel model
   │                                  │
   ├─ [assets]                        │
   ├─ [alternatives.yaml] ─────► optional build expansion
   └─ [variants/*.yaml] ─────► optional output policies
                                      │
                   ┌────────┼─────────┐
                   ▼        ▼         ▼
                 KiCad    vector     metadata
                   │
                   ▼
               kicad-cli
                   │
                   ▼
       DRC + timestamped Gerber ZIP
```

## Module responsibilities

| Module | Responsibility |
| --- | --- |
| `model.py` | Typed Eurorack model, unit-bearing mechanical fields, YAML loading and semantic validation. |
| `connections.py` | Semantic jack-to-control routing: Bézier, rounded orthogonal, wurly; line-style resolution. |
| `fonts.py` | Exact font resolution and rejection of silent substitutions. |
| `negative.py` | True inverse text/background geometry from actual font glyph outlines. |
| `generation.py` | Build timestamps, provenance and generated-design license/additional-permission notices. |
| `kicad.py` | Fresh `.kicad_pcb`/`.kicad_pro` generation and `Cmts.User` provenance. |
| `vector.py` | Physical-size SVG/PDF overlays and DXF machining data. |
| `manufacturing.py` | KiCad DRC, timestamped Gerber/drill export, collision preflight and ZIP packaging. |
| `cli.py` | CLI parsing, input-matrix validation, deterministic output planning and safe overwrite ownership. |

## One panel model, optional expansion

The renderer starts from one validated `panel.yaml`. A static build stops there and produces one target with the built-in KiCad Standard policy. Optional alternative and variant inputs expand the target set; they do not alter the fact that the physical panel model is the core abstraction.

This distinction is deliberate: panelgen remains useful for ordinary fixed front panels as well as product families that need matrix generation.

## Why generated KiCad source

The project intentionally does not keep a manually edited KiCad front-panel master. A PCB master would
be another source that could disagree with overlay or metal geometry. Instead, the generator creates a
complete KiCad project from YAML every time.

The resulting `.kicad_pro`/`.kicad_pcb` pair is still meant to be opened and inspected in KiCad. The
generator replaces repetitive source construction, not professional CAD review.

## Mechanical naming and units

Internal model fields carry units where ambiguity matters: `x_mm`, `y_mm`, `diameter_mm`, `width_mm`,
`height_mm`, and `thickness_mm`. Constants are scoped to the module that owns them. This is deliberate:
CAD code becomes difficult to review when an unqualified `width` could be pixels, points, inches or
millimeters.

## Semantic connection model

A connection is owned by a jack and references a control ID. It is resolved once into
`ConnectionGeometry`; PCB, SVG and PDF renderers consume that same route. Path shape (`bezier`,
`rounded`, `wurly`), line pattern (`solid`, `dashed`, `dotted`), thickness and semantic role are
orthogonal properties.

This keeps a visual relationship from becoming three unrelated drawings in three output formats.

## Manufacturing semantics

Variants map `primary` and `accent` roles to output technology. For an ENIG panel, for example, accent
may be `F.Cu` plus a matching `F.Mask` opening. Copper paths are clipped around mechanical openings
before emission.

KiCad manufacturing data is a second step. `manufacturing.py` never writes Gerber syntax itself; it
calls `kicad-cli`, then packages the resulting files.

## Provenance and generated-file license

`generation.py` resolves one build timestamp and one source-template path. PCB outputs receive both a
human-readable `LICENSE-GENERATED.md` and a concise KiCad `Cmts.User` comment block outside the physical
panel. The generator's own PolyForm license remains independent.

## Output ownership

A normal build precomputes every deterministic target. Without `--force`, any collision aborts before
writes begin. With `--force`, only paths recorded in `.eurorack-panelgen-managed.json` are removed.

Manufacturing tree export similarly preflights every timestamped ZIP before invoking KiCad. These two
rules prevent partially updated source or fabrication matrices.

## Determinism

- source mechanics use `Decimal`;
- discovered variants and algorithms are iterated deterministically;
- generated UUIDs are deterministic;
- font substitution is rejected;
- `SOURCE_DATE_EPOCH` can freeze generation/manufacturing timestamps;
- manufacturing member names share one timestamp per invocation.

## Scope boundary

The tool is intentionally Eurorack-specific. The current contract is 3U-first. New panel formats should
be added as explicit Eurorack profiles, not as pressure to turn the project into a general enclosure CAD
system.

<p align="center">
  From Munich with 🖤
</p>
