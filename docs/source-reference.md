# Source Code Reference

The implementation is structured for code review: descriptive identifiers, unit-bearing geometry
names, type annotations, focused modules and Python docstrings are part of the quality contract.
Doxygen turns those docstrings into a browsable reference; it does not replace readable source.

## Generate the reference

Install Doxygen, then from the repository root:

```bash
doxygen Doxyfile
python scripts/postprocess_doxygen.py build/doxygen/html
```

Open:

```text
build/doxygen/html/index.html
```

Doxygen XML is generated under `build/doxygen/xml/` for tooling that needs a machine-readable source
index.

The post-processing step adds the repository's mandatory centered `From Munich with 🖤` footer to every
generated HTML page without maintaining a version-sensitive fork of Doxygen's default HTML footer.

## Documentation enforcement

CI runs:

```bash
python scripts/check_source_docs.py
```

The checker requires:

- a module docstring for every Python module in `src/eurorack_panelgen`;
- a docstring for every public class;
- a docstring for every public function/method.

Doxygen warnings are configured as errors as a second documentation gate.

## Naming policy

Names should explain role and, where useful, units. Examples from the codebase:

```text
panel.width_mm
jack.diameter_mm
corner_radius_mm
generation_metadata
planned_archives
copper_edge_clearance
```

Avoid opaque abbreviations and generic `data`, `obj`, `tmp`-style names when a domain-specific name is
available. Short mathematical coordinate names are acceptable only inside tightly scoped formulas
where their meaning is conventional and unmistakable.

## Module map

| Module | Responsibility |
| --- | --- |
| `cli.py` | CLI, panel-alternative expansion, collision policy and managed output ownership. |
| `model.py` | Typed panel model, millimeter semantics and validation. |
| `connections.py` | Semantic control-to-jack routing and line-style policy. |
| `fonts.py` | Exact font selection. |
| `negative.py` | True inverse glyph geometry. |
| `svg_assets.py` | Portable external SVG path loading, viewBox scaling and filled-geometry conversion. |
| `generation.py` | Provenance, timestamps and generated-design license text. |
| `kicad.py` | Fresh KiCad project/board generation. |
| `vector.py` | SVG/PDF/DXF rendering. |
| `manufacturing.py` | DRC, Gerber/drill export and ZIP packaging. |

## Public-interface stability

The project is unreleased. Internal Python helpers are not yet a compatibility promise. The supported
user-facing contract is the documented CLI plus YAML schemas. Internal refactoring is expected when it
improves clarity without changing tested geometry/behavior unintentionally.

<p align="center">
  From Munich with 🖤
</p>
