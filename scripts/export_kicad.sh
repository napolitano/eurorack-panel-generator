#!/usr/bin/env bash
set -Eeuo pipefail
if ! command -v kicad-cli >/dev/null 2>&1; then
  echo "kicad-cli not found" >&2; exit 127
fi
root="${1:-generated}"
while IFS= read -r -d '' pcb; do
  out="$(dirname "$pcb")/gerbers"
  rm -rf "$out"; mkdir -p "$out"
  kicad-cli pcb drc --severity-error --exit-code-violations --output "$out/drc.rpt" "$pcb"
  kicad-cli pcb export gerbers --output "$out" --layers F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts "$pcb"
  kicad-cli pcb export drill --output "$out/" --format excellon --generate-map --map-format pdf "$pcb"
done < <(find "$root" -name '*.kicad_pcb' -print0)
