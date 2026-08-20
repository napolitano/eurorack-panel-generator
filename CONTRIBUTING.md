# Contributing

Thank you for helping improve Eurorack Panel Generator. The project is currently unreleased and
manufacturing semantics are still evolving, so small, well-tested changes are preferred over broad
refactors.

## Before opening an issue

- Search existing issues.
- Reproduce the problem against the current default branch when practical.
- Use the structured issue form that best matches the request.
- Do not use public issues for security-sensitive reports; follow `SECURITY.md`.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run the local quality suite described in `docs/development.md` before submitting a pull request.

## Change expectations

Changes to geometry, layer mapping, typography, schema fields, variant semantics, output ownership, or
manufacturing export behavior must include tests that demonstrate the intended contract.

Documentation changes belong in `docs/`; do not hand-edit generated wiki content.

Generated `build/` output should not be committed unless a maintainer explicitly requests a small
fixture needed for a test.

## Pull requests

A useful pull request:

- explains the problem and chosen design,
- keeps scope narrow,
- adds or updates regression tests,
- updates documentation for user-visible behavior,
- calls out schema or output compatibility changes,
- does not lower quality gates merely to make CI pass.

## Licensing of contributions

By submitting a contribution, you agree to license your contribution under the repository's current
PolyForm Noncommercial License 1.0.0. No contributor license agreement or automatic relicensing grant
is currently in place.

That means future relicensing of third-party contributions may require contributor consent or a clean
reimplementation. This is intentional and should be considered before contributing substantial code.

## Conduct

Participation is governed by `CODE_OF_CONDUCT.md`.

<p align="center">
  From Munich with 🖤
</p>
