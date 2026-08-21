#!/usr/bin/env python3
"""Build GitHub Wiki pages from canonical repository documentation."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAGES = {
    "index.md": "Home.md",
    "getting-started.md": "Getting-Started.md",
    "examples.md": "Examples-and-Usage-Patterns.md",
    "cli-reference.md": "CLI-Reference.md",
    "concepts.md": "Core-Concepts.md",
    "alternatives.md": "Alternatives.md",
    "yaml-reference.md": "YAML-Reference.md",
    "variants.md": "Variants.md",
    "manufacturing.md": "Manufacturing.md",
    "submodule-integration.md": "Submodule-Integration.md",
    "ci-integration.md": "CI-Integration.md",
    "architecture.md": "Architecture.md",
    "development.md": "Development.md",
    "source-reference.md": "Source-Code-Reference.md",
    "troubleshooting.md": "Troubleshooting.md",
    "faq.md": "FAQ.md",
    "references.md": "Engineering-References.md",
}

LINK_RE = re.compile(r"\]\(([^)#]+\.md)(#[^)]+)?\)")


def rewrite_links(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        source_name = Path(match.group(1)).name
        target = PAGES.get(source_name)
        if target is None:
            return match.group(0)
        wiki_name = Path(target).stem
        anchor = match.group(2) or ""
        return f"]({wiki_name}{anchor})"

    return LINK_RE.sub(repl, text)


def build(output: Path) -> None:
    docs = ROOT / "docs"
    output.mkdir(parents=True, exist_ok=True)

    generated: list[str] = []
    for source_name, target_name in PAGES.items():
        source = docs / source_name
        if not source.is_file():
            raise SystemExit(f"missing canonical documentation page: {source}")
        body = rewrite_links(source.read_text(encoding="utf-8"))
        banner = (
            "<!-- Generated from docs/. Do not edit this wiki page directly. -->\n\n"
            "> This page is generated from the repository documentation. Changes belong in `docs/`.\n\n"
        )
        (output / target_name).write_text(banner + body, encoding="utf-8")
        generated.append(target_name)

    sidebar = ["## Eurorack Panel Generator", ""]
    for source_name, target_name in PAGES.items():
        if target_name == "Home.md":
            label = "Home"
        else:
            first = (docs / source_name).read_text(encoding="utf-8").splitlines()[0]
            label = first.removeprefix("# ").strip()
        sidebar.append(f"- [{label}]({Path(target_name).stem})")
    sidebar.append("")
    sidebar.append("---")
    sidebar.append("[Source repository](https://github.com/napolitano/eurorack-panel-generator)")
    sidebar.extend(["", '<p align="center">', "  From Munich with 🖤", "</p>"])
    (output / "_Sidebar.md").write_text("\n".join(sidebar) + "\n", encoding="utf-8")
    generated.append("_Sidebar.md")

    footer = (
        "Generated from [`docs/`](https://github.com/napolitano/eurorack-panel-generator/tree/main/docs). "
        "Repository documentation is canonical.\n\n"
        '<p align="center">\n  From Munich with 🖤\n</p>\n'
    )
    (output / "_Footer.md").write_text(footer, encoding="utf-8")
    generated.append("_Footer.md")

    (output / ".panelgen-managed-pages").write_text(
        "\n".join(sorted(generated)) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output)


if __name__ == "__main__":
    main()
