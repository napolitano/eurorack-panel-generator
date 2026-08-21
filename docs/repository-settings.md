# Repository Settings Checklist

This file is maintainer-facing and is not included in the generated wiki sidebar.

## About

Description (≤350 characters):

> YAML-driven Eurorack front panel generator for KiCad. Create precise 3U panel geometry, standard/ENIG PCB variants, print-ready PDF/SVG overlays, and DXF metal-fabrication files from one source of truth. Deterministic, CI-friendly, and designed for Git-submodule integration.

Suggested topics:

`eurorack`, `kicad`, `front-panel`, `gerber`, `pcb`, `modular-synth`, `synthesizer`, `yaml`, `eda`, `hardware`, `github-actions`, `python`

## Badge policy

The README intentionally shows only badges backed by repository state or explicit compatibility:
CI, CodeQL, unreleased status, supported Python, KiCad generation target, and license. Do not add PyPI,
release-version, download-count, or hosted-coverage badges until those services/releases actually
exist. A missing external service is preferable to a decorative or stale badge.

## Features

Enable:

- Issues
- Wiki
- Discussions only if a real discussion/community use case emerges

Disable unused features rather than leaving empty surfaces.

## Recommended labels

Keep the label set small and operational. Suggested labels:

| Label | Use |
| --- | --- |
| `bug` | Confirmed or suspected incorrect behavior. |
| `enhancement` | New user-visible capability. |
| `documentation` | Documentation-only work. |
| `ci` | Workflow, automation, or repository-quality changes. |
| `schema` | Panel/variant data-contract changes. |
| `manufacturing` | Geometry, layer mapping, DRC, Gerber, overlay, or metal-output impact. |
| `breaking-change` | Deliberate incompatible change during pre-release development. |
| `good first issue` | Narrow contributor-friendly work with a clear acceptance test. |
| `help wanted` | Work where external contribution is actively useful. |

Avoid creating labels for every component or bank unless issue volume makes them useful. The checked-in issue forms reference `bug`, `enhancement`, and `documentation`; create those labels before relying on automatic issue labeling.

## Default branch protection

For `main`:

- require a pull request before merging,
- require the `CI / Gate` status check,
- require branches to be up to date before merging when practical,
- require conversation resolution,
- block force pushes,
- block branch deletion,
- include administrators if you want the policy to be truly invariant.

Code owner review can be required once the repository has enough contributors for that rule to add
value; with a single maintainer it mainly creates self-review friction.

## Security

Enable:

- Dependabot alerts,
- Dependabot security updates,
- secret scanning where available,
- push protection where available,
- private vulnerability reporting if available for the repository.

CodeQL is provided by `.github/workflows/codeql.yml`.

## Actions

Use repository Actions permissions that allow read by default. The normal CI workflow needs only
`contents: read`. CodeQL needs `security-events: write`. The Wiki workflow has `contents: write` because
it can try the short-lived `GITHUB_TOKEN`; a dedicated `WIKI_PUSH_TOKEN` is used when GitHub does not
expose the separate Wiki Git repository to that token.

## Wiki

Enable Wiki and create one initial page manually. Run the Wiki workflow once. If the short-lived
`GITHUB_TOKEN` cannot clone the separate `.wiki.git` remote, add the `WIKI_PUSH_TOKEN` repository
secret as described in `docs/development.md` and rerun it. The sync workflow replaces managed pages
with content generated from `docs/`.

## Releases

Do not create a GitHub Release or stable tag yet. The project remains `0.1.0.dev0` and all changes stay
under `[Unreleased]` until a deliberate release-readiness review is completed.

<p align="center">
  From Munich with 🖤
</p>
