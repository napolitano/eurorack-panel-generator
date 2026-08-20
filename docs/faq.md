# FAQ

## Is KiCad required to generate a panel?

No. The Python generator creates fresh KiCad project and board source files. KiCad is required for the
production DRC/Gerber/drill stage.

## Does the generator modify an existing KiCad PCB?

No. The normal workflow is YAML → new KiCad project. Existing board import is a future concept, not a
current dependency.

## Why not keep one KiCad master and replace text variables?

Because the intended scope includes manufacturing-specific layer mapping, generated graphics, future
element semantics, and outputs that are not KiCad files. A semantic YAML model prevents multiple CAD
masters from becoming independent sources of truth.

## Why is `--output-dir` required?

A reusable submodule should never guess where a host project wants generated files. Making the path
explicit also lets the tool enforce safe ownership rather than recursively deleting a default folder.

## Why does the tool fail when a font is unavailable?

Typography affects dimensions and negative artwork geometry. Silent substitution can change both
appearance and manufacturing output, so failure is safer than an invisible fallback.

## Does ENIG automatically make all artwork gold?

No. Only artwork routed to exposed copper with a solder-mask opening receives the board finish. White
silkscreen and exposed-copper artwork can coexist in one ENIG front-panel design.

## Is the project open source?

The source is public, but the project uses the PolyForm Noncommercial License 1.0.0. That license is
source-available and noncommercial; it is not an OSI-approved open-source license.

## Is there a stable release?

No. The repository is still unreleased. `0.1.0.dev0` is a development version and the schema/CLI may
change before the first release.

## Can I use it commercially?

Not under the public PolyForm Noncommercial license. The repository does not grant downstream
commercial use rights.
