#!/usr/bin/env python3
"""Add the repository's mandatory centered black-heart footer to Doxygen HTML pages."""

from __future__ import annotations

import argparse
from pathlib import Path

FOOTER = '<div style="text-align:center; margin:2rem 0;">From Munich with 🖤</div>'
MARKER = "From Munich with 🖤"


def add_footer(html_root: Path) -> int:
    """Inject the footer immediately before ``</body>`` in every generated HTML page."""

    changed = 0
    for html_path in sorted(html_root.rglob("*.html")):
        text = html_path.read_text(encoding="utf-8")
        if MARKER in text:
            continue
        if "</body>" not in text:
            raise ValueError(f"generated Doxygen page has no </body>: {html_path}")
        html_path.write_text(text.replace("</body>", f"{FOOTER}\n</body>", 1), encoding="utf-8")
        changed += 1
    return changed


def main() -> None:
    """Parse the generated HTML directory and post-process it in place."""

    parser = argparse.ArgumentParser()
    parser.add_argument("html_root", type=Path)
    arguments = parser.parse_args()
    if not arguments.html_root.is_dir():
        raise SystemExit(f"Doxygen HTML directory does not exist: {arguments.html_root}")
    changed = add_footer(arguments.html_root)
    print(f"Added documentation footer to {changed} Doxygen HTML page(s).")


if __name__ == "__main__":
    main()
