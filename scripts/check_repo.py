#!/usr/bin/env python3
"""Repository-level consistency checks used by CI."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def check_unreleased_version() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    init = (ROOT / "src/eurorack_panelgen/__init__.py").read_text(encoding="utf-8")
    if 'version = "0.1.0.dev0"' not in pyproject:
        fail("pyproject version must remain 0.1.0.dev0 until the first release")
    if '__version__ = "0.1.0.dev0"' not in init:
        fail("package __version__ is not the unreleased development version")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if "## [Unreleased]" not in changelog:
        fail("CHANGELOG must contain an [Unreleased] section")
    if re.search(r"^## \d+\.\d+\.\d+", changelog, re.MULTILINE):
        fail("CHANGELOG must not claim a released version before 0.1.0 is published")


def check_schema_example() -> None:
    schema_path = ROOT / "schema/eurorack-panel-v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    data = yaml.safe_load((ROOT / "examples/drift/panel.yaml").read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda error: list(error.path))
    if errors:
        fail("Drift panel does not satisfy JSON Schema: " + "; ".join(error.message for error in errors))


def check_local_markdown_links() -> None:
    markdown_files = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "CODE_OF_CONDUCT.md",
        ROOT / "SECURITY.md",
        ROOT / "SUPPORT.md",
        ROOT / "GOVERNANCE.md",
        ROOT / ".github/PULL_REQUEST_TEMPLATE.md",
    ] + sorted(DOCS.glob("*.md"))
    for source in markdown_files:
        text = source.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            resolved = (source.parent / path_part).resolve()
            try:
                resolved.relative_to(ROOT.resolve())
            except ValueError:
                fail(f"{source.relative_to(ROOT)}: link escapes repository: {target}")
            if not resolved.exists():
                fail(f"{source.relative_to(ROOT)}: broken local link: {target}")


def check_required_repository_files() -> None:
    required = [
        "README.md",
        "CHANGELOG.md",
        "LICENSE.md",
        "NOTICE",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "SUPPORT.md",
        "GOVERNANCE.md",
        ".editorconfig",
        ".github/CODEOWNERS",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/ISSUE_TEMPLATE/documentation.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/dependabot.yml",
        ".github/workflows/ci.yml",
        ".github/workflows/codeql.yml",
        ".github/workflows/wiki.yml",
    ]
    for relative in required:
        if not (ROOT / relative).is_file():
            fail(f"required repository file is missing: {relative}")


def main() -> None:
    check_unreleased_version()
    check_schema_example()
    check_local_markdown_links()
    check_required_repository_files()
    print("Repository contract checks passed.")


if __name__ == "__main__":
    main()
