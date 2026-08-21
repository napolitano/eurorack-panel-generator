# FAQ

## Is KiCad required to generate a panel?

No. Python generates fresh KiCad project/board source plus vector/metal outputs. KiCad is required for
the production DRC/Gerber/drill stage.

## Does panelgen modify an existing KiCad PCB?

No. The normal workflow is YAML → new `.kicad_pro` + `.kicad_pcb`. Existing-board import is not part of
the current implementation.

## Can I open the generated project directly in KiCad?

Yes. PCB variants generate a matching project and board basename. Open the `.kicad_pro` file normally.
No original/template board is required.

## Why does a second build fail?

By design. Existing deterministic output filenames are treated as a collision. This prevents accidental
replacement of reviewed artifacts. Use `--force` only for an intentional regeneration; even then,
panelgen removes only paths recorded as panelgen-managed.

## Why is `--output-dir` required?

A reusable submodule should not guess where a host repository wants artifacts. The explicit directory
also lets panelgen enforce contained path ownership.

## Do I need an `alternatives.yaml` file?

No. Most static panels do not. Supply `--alternatives` only when one mechanical panel definition intentionally expands into multiple labeled build targets. Without it, panelgen produces a normal static panel.

## Do I need a `variants/` directory?

No. Without `--variants`, panelgen uses the built-in **KiCad Standard** PCB policy. Define explicit variants only when you need additional or different outputs such as ENIG artwork, overlays, or metal-fabrication files.


## Why does the tool fail when a font is unavailable?

Typography affects text dimensions and negative glyph geometry. Silent substitution can alter
manufacturing output, so failure is safer than a visually plausible fallback.

## Can an input or output jack be linked visually to a control?

Yes. Add `connection.control` to the jack. Path types are `bezier`, `rounded`, and `wurly`; line styles
are `solid`, `dashed`, and `dotted`. Both input and output jacks can reference controls.

## Does ENIG automatically make all artwork gold?

No. Only artwork mapped to exposed copper and accompanied by the intended solder-mask opening receives
the selected board surface finish. Silkscreen and ENIG accents can coexist.

## Are Gerbers left as loose files?

No. `panelgen export-gerbers` runs KiCad and packages each board's Gerber/drill output into a
timestamped ZIP. Member filenames carry the same timestamp.

## Is the generator open source?

Its source is public, but it is licensed under PolyForm Noncommercial 1.0.0. That is a source-available
noncommercial license, not an OSI-approved open-source license.

## Can I use the generator commercially?

Not under the public PolyForm Noncommercial license. Any separate permission would have to come from
the generator's rights holder.

## Do generated KiCad files have the same PolyForm license?

No. The current generated-file policy is separate: CC BY-NC 4.0, optionally with a narrow additional
permission for manufacturing only at a vendor's minimum order quantity a configured number of times per
calendar year, including transfer/sale of surplus physical units from those permitted batches. See
`LICENSE-GENERATED.md` in each generated PCB variant.

## Is there a stable release?

No. The repository remains unreleased. `0.1.0.dev0` is a development version and its CLI/schema may
change before the first release.

<p align="center">
  From Munich with 🖤
</p>
