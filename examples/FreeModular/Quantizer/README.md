# Quantizer Example — Static Declarative Panel

This example demonstrates the ordinary static-panel workflow: a 10 HP Eurorack panel described declaratively without an algorithm registry or explicit variant directory. Running Panelgen with only `panel.yaml` uses the built-in `kicad-standard` variant.

The geometry was converted from the legacy `make_quantizer_faceplate.py` design. Its twelve inline note pictograms were extracted into individual files under `assets/` and are referenced from YAML with `type: svg`. The note-button backgrounds are represented with native `circle` artwork objects so filled and outlined positions remain explicit in the specification.

The example also demonstrates per-label typography overrides: the eight jack labels use a compact `2.2000 mm` size rather than the panel-wide default.

```bash
python panelgen.py build \
  --panel examples/FreeModular/Quantizer/panel.yaml \
  --output-dir build/quantizer
```

The generated KiCad project remains fully derived from YAML and the referenced SVG assets; no original KiCad project is required.

<p align="center">
  From Munich with 🖤
</p>
