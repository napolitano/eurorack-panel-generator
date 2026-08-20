#!/usr/bin/env python3
"""Validate the expected shape of a full Drift example build."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_build.py OUTPUT_DIR")
    root = Path(sys.argv[1])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["algorithm_count"] != 28:
        raise SystemExit(f"expected 28 algorithms, got {manifest['algorithm_count']}")
    if manifest["bank_count"] != 7:
        raise SystemExit(f"expected 7 banks, got {manifest['bank_count']}")
    expected_variants = {"metal", "overlay", "pcb-enig", "pcb-standard"}
    if set(manifest["variants"]) != expected_variants:
        raise SystemExit(f"unexpected variants: {manifest['variants']}")

    boards = list(root.rglob("*.kicad_pcb"))
    projects = list(root.rglob("*.kicad_pro"))
    if len(boards) != 56 or len(projects) != 56:
        raise SystemExit(
            f"expected 56 PCB boards/projects, got {len(boards)} boards and {len(projects)} projects"
        )
    print("Generated Drift build contract passed.")


if __name__ == "__main__":
    main()
