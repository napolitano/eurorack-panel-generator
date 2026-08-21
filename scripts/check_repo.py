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
MANDATORY_FOOTER = '<p align="center">\n  From Munich with 🖤\n</p>'


def fail(message: str) -> None:
    """Print one repository-contract error and terminate."""

    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def check_unreleased_version() -> None:
    """Prevent the pre-alpha repository from accidentally claiming a release."""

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


def validate_yaml_against_schema(yaml_path: Path, schema_path: Path) -> None:
    """Validate one YAML document against one checked-in JSON Schema."""

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda error: list(error.path))
    if errors:
        fail(
            f"{yaml_path.relative_to(ROOT)} does not satisfy {schema_path.name}: "
            + "; ".join(error.message for error in errors)
        )


def check_yaml_examples() -> None:
    """Validate representative static, alternative, and manufacturing YAML fixtures."""

    panel_schema = ROOT / "schema/eurorack-panel-v1.schema.json"
    validate_yaml_against_schema(ROOT / "examples/FreeModular/Quantizer/panel.yaml", panel_schema)
    validate_yaml_against_schema(ROOT / "examples/FreeModular/Drift/panel.yaml", panel_schema)
    validate_yaml_against_schema(ROOT / "examples/Westlicht/Performer/panel.yaml", panel_schema)
    validate_yaml_against_schema(
        ROOT / "examples/FreeModular/Drift/alternatives.yaml",
        ROOT / "schema/eurorack-panel-alternatives-v1.schema.json",
    )
    variant_schema = ROOT / "schema/eurorack-panel-variant-v1.schema.json"
    for variant_path in sorted((ROOT / "examples/FreeModular/Drift/variants").glob("*.yaml")):
        validate_yaml_against_schema(variant_path, variant_schema)


def documentation_files() -> list[Path]:
    """Return checked-in Markdown artifacts that must carry repository branding."""

    files = [
        ROOT / "README.md",
        ROOT / "CHANGELOG.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "CODE_OF_CONDUCT.md",
        ROOT / "SECURITY.md",
        ROOT / "SUPPORT.md",
        ROOT / "GOVERNANCE.md",
        ROOT / "integration/README.md",
    ]
    files.extend(sorted(DOCS.rglob("*.md")))
    files.extend(sorted(ROOT.glob("examples/**/README.md")))
    return list(dict.fromkeys(files))


def check_documentation_footers() -> None:
    """Require the centered black-heart Munich footer on every documentation artifact."""

    for source in documentation_files():
        text = source.read_text(encoding="utf-8").rstrip()
        if not text.endswith(MANDATORY_FOOTER):
            fail(f"{source.relative_to(ROOT)}: missing mandatory centered black-heart footer")


def check_local_markdown_links() -> None:
    """Reject broken or repository-escaping local Markdown links."""

    markdown_files = documentation_files() + [ROOT / ".github/PULL_REQUEST_TEMPLATE.md"]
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
    """Require the files that define the repository's quality/documentation contract."""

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
        "Doxyfile",
        "integration/README.md",
        "schema/eurorack-panel-v1.schema.json",
        "schema/eurorack-panel-alternatives-v1.schema.json",
        "schema/eurorack-panel-variant-v1.schema.json",
        "scripts/check_source_docs.py",
        "scripts/postprocess_doxygen.py",
        "docs/source-reference.md",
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
    """Run all repository contract checks."""

    check_unreleased_version()
    check_yaml_examples()
    check_required_repository_files()
    check_documentation_footers()
    check_local_markdown_links()
    print("Repository contract checks passed.")


if __name__ == "__main__":
    main()
