# Architecture

## Data flow

```text
panel.yaml + algorithms.yaml + variants/*.yaml
                    │
                    ▼
              validated model
                    │
          ┌─────────┼──────────┐
          ▼         ▼          ▼
       KiCad      vector      metadata
       source     outputs      manifests
          │
          ▼
      kicad-cli
          │
          ▼
    DRC / Gerber / drill
```

## Package responsibilities

- `model.py` loads YAML, resolves Eurorack dimensions, and enforces semantic mechanical rules.
- `fonts.py` resolves the exact font source used by PDF and outline operations.
- `negative.py` creates true negative glyph/backing geometry.
- `vector.py` renders SVG, PDF, and DXF outputs.
- `kicad.py` writes fresh KiCad board/project source files.
- `cli.py` coordinates matrix builds, variant discovery, and managed output ownership.

## Why KiCad files are generated

The source model is intentionally independent of a manually edited KiCad front-panel file. This gives
one reviewable geometry definition and avoids copying changes across PCB, overlay, and metal masters.

KiCad still remains authoritative for PCB manufacturing checks. The custom code does not attempt to
replace KiCad's DRC or Gerber writer.

## Managed-output contract

A build records only top-level roots it generated. Before the next build those roots are removed and
recreated. The caller's selected output directory itself is never recursively deleted.

This matters for submodule use: a mistaken output root should not become an unrestricted deletion
target.

## Determinism

The generator avoids random IDs and uses explicit ordering for discovered variants and algorithm
iteration. Mechanical source values are represented with `Decimal`. Generated files should be stable
for identical source, dependency, and font inputs.

Fonts are an external reproducibility input unless the host project references a specific local font
file. CI therefore installs the expected font explicitly.

## Scope boundary

The tool is intentionally Eurorack-specific. It is not intended to become a generic enclosure CAD
system. New features should be justified by recurring Eurorack panel-development needs.

The current implementation is 3U-first. 1U support is expected to be added as explicit Eurorack
profiles rather than generalized arbitrary-panel logic.
