"""Alternative-panel overrides for deriving related designs from one base panel."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from .model import Panel, load_panel_mapping, load_yaml

#: Supported schema identifier for declarative alternative-panel definitions.
ALTERNATIVES_SCHEMA = "eurorack-panel-alternatives/v1"


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``patch`` into ``base`` and return a new mapping."""

    merged = deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def _patch_identified_list(
    entries: list[dict[str, Any]],
    overrides: dict[str, Any],
    additions: list[dict[str, Any]],
    removals: list[str],
    *,
    context: str,
) -> list[dict[str, Any]]:
    """Apply ID-addressed overrides/additions/removals to elements or artwork."""

    by_id = {str(entry.get("id", "")): deepcopy(entry) for entry in entries}
    if "" in by_id:
        raise ValueError(f"{context}: every entry requires a non-empty id")

    for entry_id in removals:
        if entry_id not in by_id:
            raise ValueError(f"{context}: cannot remove unknown id {entry_id!r}")
        del by_id[entry_id]

    for entry_id, patch in overrides.items():
        if entry_id not in by_id:
            raise ValueError(f"{context}: cannot override unknown id {entry_id!r}")
        if not isinstance(patch, dict):
            raise ValueError(f"{context}: override for {entry_id!r} must be a mapping")
        by_id[entry_id] = _deep_merge(by_id[entry_id], patch)

    for addition in additions:
        addition_id = str(addition.get("id", ""))
        if not addition_id:
            raise ValueError(f"{context}: added entries require an id")
        if addition_id in by_id:
            raise ValueError(f"{context}: added id already exists: {addition_id!r}")
        by_id[addition_id] = deepcopy(addition)

    # Preserve the original ordering and append genuinely new entries deterministically.
    original_ids = [str(entry["id"]) for entry in entries if str(entry["id"]) in by_id]
    new_ids = sorted(entry_id for entry_id in by_id if entry_id not in original_ids)
    return [by_id[entry_id] for entry_id in [*original_ids, *new_ids]]


def load_alternatives(path: str | Path | None) -> list[dict[str, Any]]:
    """Load an optional alternatives file; absence means one unmodified base panel."""

    if path is None:
        return []
    source = Path(path)
    document = load_yaml(source)
    if document.get("schema") != ALTERNATIVES_SCHEMA:
        raise ValueError(f"{source}: unsupported alternatives schema")
    alternatives = document.get("alternatives")
    if not isinstance(alternatives, list) or not alternatives:
        raise ValueError(f"{source}: alternatives must be a non-empty list")
    seen_ids: set[str] = set()
    for alternative in alternatives:
        if not isinstance(alternative, dict):
            raise ValueError(f"{source}: each alternative must be a mapping")
        alternative_id = str(alternative.get("id", "")).strip()
        if not alternative_id:
            raise ValueError(f"{source}: every alternative requires id")
        if alternative_id in seen_ids:
            raise ValueError(f"{source}: duplicate alternative id {alternative_id!r}")
        seen_ids.add(alternative_id)
    return alternatives


def resolve_alternative(
    base_panel: Panel,
    alternative: dict[str, Any],
) -> Panel:
    """Resolve one alternative into a fully validated independent ``Panel`` model."""

    raw = deepcopy(base_panel.raw)
    overrides = alternative.get("overrides", {}) or {}
    additions = alternative.get("add", {}) or {}
    removals = alternative.get("remove", {}) or {}
    if not isinstance(overrides, dict) or not isinstance(additions, dict) or not isinstance(removals, dict):
        raise ValueError("alternative overrides/add/remove must be mappings")

    # Top-level non-list sections may be patched deeply.
    for section_name, section_patch in overrides.items():
        if section_name in {"elements", "artwork"}:
            continue
        if not isinstance(section_patch, dict):
            raise ValueError(f"alternative overrides.{section_name} must be a mapping")
        existing = raw.get(section_name, {})
        if not isinstance(existing, dict):
            raise ValueError(f"base panel section {section_name!r} is not patchable")
        raw[section_name] = _deep_merge(existing, section_patch)

    raw["elements"] = _patch_identified_list(
        list(raw.get("elements", [])),
        dict(overrides.get("elements", {})),
        list(additions.get("elements", [])),
        [str(value) for value in removals.get("elements", [])],
        context="alternative elements",
    )
    raw["artwork"] = _patch_identified_list(
        list(raw.get("artwork", [])),
        dict(overrides.get("artwork", {})),
        list(additions.get("artwork", [])),
        [str(value) for value in removals.get("artwork", [])],
        context="alternative artwork",
    )

    # Alternative display identity is generic and optional. It is not tied to firmware algorithms.
    alternative_name = str(alternative.get("name", alternative["id"]))
    identity = raw.setdefault("identity", {})
    if isinstance(identity, dict):
        identity.setdefault("alternative", {})
    raw.setdefault("metadata", {}).setdefault("comments", []).append(
        f"Panel alternative: {alternative_name}"
    )
    return load_panel_mapping(raw, base_panel.source_dir)
