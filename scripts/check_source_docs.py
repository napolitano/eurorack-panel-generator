#!/usr/bin/env python3
"""Enforce the minimum source-documentation contract for public Python symbols."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "src" / "eurorack_panelgen"


def documented_public_symbols() -> list[str]:
    """Return human-readable errors for undocumented public classes/functions/methods."""

    errors: list[str] = []
    for source_path in sorted(SOURCE_ROOT.glob("*.py")):
        module = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        if ast.get_docstring(module) is None:
            errors.append(f"{source_path.relative_to(ROOT)}: missing module docstring")
        for node in ast.walk(module):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.name.startswith("_"):
                continue
            if ast.get_docstring(node) is None:
                errors.append(
                    f"{source_path.relative_to(ROOT)}:{node.lineno}: public symbol {node.name!r} "
                    "requires a docstring"
                )
    return errors


def main() -> None:
    """Run source-documentation checks and return a CI-friendly exit status."""

    errors = documented_public_symbols()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
    print("Source documentation contract passed.")


if __name__ == "__main__":
    main()
