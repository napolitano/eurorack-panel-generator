"""Build metadata and licensing helpers for generated panel artifacts."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__

DEFAULT_GENERATED_LICENSE_ID = "CC-BY-NC-4.0"
DEFAULT_GENERATED_LICENSE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
DEFAULT_GENERATED_LICENSE_NAME = "Creative Commons Attribution-NonCommercial 4.0 International"


@dataclass(frozen=True)
class GenerationMetadata:
    """Immutable metadata shared by every artifact in one generator invocation."""

    generated_at: datetime
    panel_source: str
    generator_name: str = "eurorack-panelgen"
    generator_version: str = __version__

    @property
    def iso_timestamp(self) -> str:
        """Return an unambiguous UTC timestamp suitable for human-readable notices."""

        return self.generated_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    @property
    def filename_timestamp(self) -> str:
        """Return a compact UTC timestamp safe for filenames."""

        return self.generated_at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def generation_time_from_environment() -> datetime:
    """Resolve build time, honoring SOURCE_DATE_EPOCH for reproducible builds."""

    source_date_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if source_date_epoch is not None:
        try:
            return datetime.fromtimestamp(int(source_date_epoch), tz=timezone.utc)
        except ValueError as exc:
            raise ValueError("SOURCE_DATE_EPOCH must be an integer Unix timestamp") from exc
    return datetime.now(timezone.utc)


def make_generation_metadata(panel_source: str | Path) -> GenerationMetadata:
    """Create metadata for one build from the supplied panel template path."""

    return GenerationMetadata(
        generated_at=generation_time_from_environment(),
        panel_source=str(panel_source),
    )


def generated_license_settings(panel_raw: dict[str, Any]) -> dict[str, Any]:
    """Return normalized licensing settings for generated hardware design files.

    The generator software itself remains under PolyForm Noncommercial 1.0.0. Generated
    KiCad/design artifacts use a separate, hardware-design-oriented license declaration.
    """

    configured = panel_raw.get("generated_files_license", {})
    moq_exception = configured.get("minimum_order_exception", {})
    return {
        "license_id": str(configured.get("license_id", DEFAULT_GENERATED_LICENSE_ID)),
        "license_name": str(configured.get("license_name", DEFAULT_GENERATED_LICENSE_NAME)),
        "license_url": str(configured.get("license_url", DEFAULT_GENERATED_LICENSE_URL)),
        "copyright_holder": str(configured.get("copyright_holder", "Unspecified copyright holder")),
        "minimum_order_exception": {
            "enabled": bool(moq_exception.get("enabled", False)),
            "batches_per_calendar_year": int(moq_exception.get("batches_per_calendar_year", 1)),
        },
    }


def minimum_order_permission_text(settings: dict[str, Any]) -> str:
    """Return the narrow commercial permission for minimum-order surplus units."""

    exception = settings["minimum_order_exception"]
    if not exception["enabled"]:
        return ""
    batches = exception["batches_per_calendar_year"]
    batch_word = "batch" if batches == 1 else "batches"
    return (
        "Additional Permission — Minimum Order Quantity (MOQ): The licensor grants permission "
        f"for up to {batches} manufacturing {batch_word} per calendar year solely to satisfy a "
        "manufacturer's minimum order quantity for this licensed panel. Each permitted batch must "
        "not exceed that manufacturer's then-current minimum order quantity. Surplus physical units "
        "from such a permitted batch may be sold or otherwise transferred. This additional permission "
        "does not authorize recurring production, production above the applicable minimum order "
        "quantity, contract manufacturing for others, or any other commercial exploitation."
    )


def generated_license_document(panel_raw: dict[str, Any], metadata: GenerationMetadata) -> str:
    """Create the license notice distributed beside generated KiCad project files."""

    settings = generated_license_settings(panel_raw)
    permission = minimum_order_permission_text(settings)
    year = metadata.generated_at.astimezone(timezone.utc).year
    lines = [
        "# License for Generated Panel Design Files",
        "",
        f"Copyright © {year} {settings['copyright_holder']}",
        "",
        "The generated KiCad project and associated panel design files are licensed under:",
        "",
        f"**{settings['license_name']} ({settings['license_id']})**",
        "",
        settings["license_url"],
        "",
        "This notice applies to the generated panel design files, not to eurorack-panelgen itself.",
    ]
    if permission:
        lines.extend(
            [
                "",
                "## Additional Permission",
                "",
                permission,
                "",
                "This is an additional permission granted by the licensor; it does not modify the "
                "standard Creative Commons license text.",
            ]
        )
    lines.extend(
        [
            "",
            "## Generation provenance",
            "",
            f"- Generator: `{metadata.generator_name} {metadata.generator_version}`",
            f"- Generated at: `{metadata.iso_timestamp}`",
            f"- Source template: `{metadata.panel_source}`",
            "",
        ]
    )
    return "\n".join(lines)


def kicad_comment_lines(panel_raw: dict[str, Any], metadata: GenerationMetadata) -> list[str]:
    """Create concise provenance/license lines for the KiCad User.Comments layer."""

    settings = generated_license_settings(panel_raw)
    lines = [
        f"Generated by: {metadata.generator_name} {metadata.generator_version}",
        f"Generated at: {metadata.iso_timestamp}",
        f"Source template: {metadata.panel_source}",
        f"License: {settings['license_id']} — {settings['license_url']}",
    ]
    if settings["minimum_order_exception"]["enabled"]:
        batch_count = settings["minimum_order_exception"]["batches_per_calendar_year"]
        lines.append(
            "MOQ exception: "
            f"up to {batch_count} minimum-quantity manufacturing batch(es)/calendar year; "
            "surplus physical units may be sold. See LICENSE-GENERATED.md."
        )
    return lines
