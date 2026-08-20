#!/usr/bin/env python3
"""Validate the expected shape of a complete Drift example build."""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

TIMESTAMP_RE = re.compile(r"\d{8}T\d{6}Z")


def check_generated_tree(root: Path) -> None:
    """Validate the generated pre-manufacturing Drift matrix."""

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
    generated_licenses = list(root.rglob("LICENSE-GENERATED.md"))
    if len(boards) != 56 or len(projects) != 56 or len(generated_licenses) != 56:
        raise SystemExit(
            "expected 56 PCB boards/projects/licenses, got "
            f"{len(boards)} boards, {len(projects)} projects and {len(generated_licenses)} licenses"
        )


def check_gerber_packages(root: Path) -> None:
    """Validate one timestamped Gerber ZIP for every generated PCB board."""

    archives = sorted(root.rglob("*-gerbers-*.zip"))
    if len(archives) != 56:
        raise SystemExit(f"expected 56 Gerber ZIP packages, got {len(archives)}")
    for archive in archives:
        timestamp_match = TIMESTAMP_RE.search(archive.name)
        if timestamp_match is None:
            raise SystemExit(f"Gerber ZIP is missing UTC filename timestamp: {archive}")
        timestamp = timestamp_match.group(0)
        with zipfile.ZipFile(archive) as zip_file:
            members = zip_file.namelist()
        if not members:
            raise SystemExit(f"Gerber ZIP is empty: {archive}")
        if any(timestamp not in Path(member).name for member in members):
            raise SystemExit(f"Gerber ZIP contains a non-timestamped member: {archive}")
        if not any(member.lower().endswith(".drl") for member in members):
            raise SystemExit(f"Gerber ZIP has no Excellon drill file: {archive}")


def main() -> None:
    """Parse options and enforce the requested Drift build contract."""

    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--require-gerbers", action="store_true")
    arguments = parser.parse_args()
    check_generated_tree(arguments.output_dir)
    if arguments.require_gerbers:
        check_gerber_packages(arguments.output_dir)
    print("Generated Drift build contract passed.")


if __name__ == "__main__":
    main()
