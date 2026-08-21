"""Cross-platform font resolution shared by all panel renderers."""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont as FontToolsTTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as ReportLabTTFont


@dataclass(frozen=True)
class FontSpec:
    """Normalized font configuration selected by ``style.font_id``."""

    id: str
    family: str
    style: str
    weight: int
    kicad_face: str
    file: Path | None


def font_spec(panel) -> FontSpec:
    """Resolve the panel's configured font registry entry without loading font bytes."""

    font_id = str(panel.style.get("font_id", "default"))
    raw_font = panel.fonts[font_id]
    family = str(raw_font.get("family") or raw_font.get("kicad_face"))
    style = str(raw_font.get("style", "Regular"))
    weight = int(raw_font.get("weight", 400))
    kicad_face = str(raw_font.get("kicad_face", family))
    configured_file = raw_font.get("file")
    font_file: Path | None = None
    if configured_file:
        font_file = Path(configured_file)
        if not font_file.is_absolute():
            font_file = panel.source_dir / font_file
        font_file = font_file.resolve()
    return FontSpec(font_id, family, style, weight, kicad_face, font_file)


def _normalize_name(value: str) -> str:
    """Normalize human-readable font family/style values for exact matching."""

    return " ".join(value.casefold().replace("-", " ").replace("_", " ").split())


def _font_name_values(font: FontToolsTTFont, name_ids: set[int]) -> set[str]:
    """Read Unicode font name records for the requested OpenType name IDs."""

    names: set[str] = set()
    name_table = font.get("name")
    if name_table is None:
        return names
    for record in name_table.names:
        if record.nameID not in name_ids:
            continue
        try:
            value = record.toUnicode().strip()
        except Exception:
            continue
        if value:
            names.add(value)
    return names


def _font_file_matches(path: Path, family: str, style: str, weight: int) -> bool:
    """Return whether one TTF/OTF file is the exact requested family/style/weight."""

    try:
        font = FontToolsTTFont(str(path), lazy=True)
    except Exception:
        return False
    try:
        families = _font_name_values(font, {1, 16})
        styles = _font_name_values(font, {2, 17})
        normalized_family = _normalize_name(family)
        normalized_style = _normalize_name(style)
        normalized_families = {_normalize_name(value) for value in families}
        normalized_styles = {_normalize_name(value) for value in styles}

        family_matches = normalized_family in normalized_families
        style_matches = normalized_style in normalized_styles

        # Some Windows fonts expose faces such as "Ubuntu Medium" as the legacy
        # family while reporting "Regular" as the legacy subfamily. Accept that
        # only when the combined family name is itself an exact requested face.
        combined_face = _normalize_name(f"{family} {style}")
        combined_family_matches = combined_face in normalized_families

        font_weight = None
        os2_table = font.get("OS/2")
        if os2_table is not None:
            font_weight = int(getattr(os2_table, "usWeightClass", 0) or 0)
        weight_matches = font_weight in (None, 0, weight)

        return family_matches and (style_matches or combined_family_matches) and weight_matches
    finally:
        font.close()


def _windows_registry_font_files() -> Iterable[Path]:
    """Yield font files registered for the current Windows user and machine."""

    if os.name != "nt":
        return []

    try:
        import winreg
    except ImportError:
        return []

    windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    local_fonts = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
    registry_locations = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
    )
    discovered: list[Path] = []
    for hive, key_name in registry_locations:
        try:
            with winreg.OpenKey(hive, key_name) as key:
                index = 0
                while True:
                    try:
                        _, value, _ = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    index += 1
                    if not isinstance(value, str) or not value:
                        continue
                    candidate = Path(value)
                    if not candidate.is_absolute():
                        machine_candidate = windows_fonts / candidate
                        user_candidate = local_fonts / candidate
                        candidate = user_candidate if user_candidate.is_file() else machine_candidate
                    discovered.append(candidate)
        except OSError:
            continue
    return discovered


def _platform_font_directories() -> tuple[Path, ...]:
    """Return standard system/user font directories for the current platform."""

    home = Path.home()
    system = platform.system()
    if system == "Windows":
        return (
            Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts",
        )
    if system == "Darwin":
        return (
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            home / "Library" / "Fonts",
        )
    return (
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        home / ".local" / "share" / "fonts",
        home / ".fonts",
    )


def _candidate_system_font_files() -> list[Path]:
    """Collect installed TTF/OTF files without requiring fontconfig."""

    candidates: set[Path] = set()
    for candidate in _windows_registry_font_files():
        if candidate.is_file() and candidate.suffix.casefold() in {".ttf", ".otf"}:
            candidates.add(candidate.resolve())

    for directory in _platform_font_directories():
        if not directory.is_dir():
            continue
        for extension in ("*.ttf", "*.otf"):
            for candidate in directory.rglob(extension):
                if candidate.is_file():
                    candidates.add(candidate.resolve())
    return sorted(candidates)


def _fontconfig_match(family: str, style: str, weight: int) -> Path | None:
    """Use fontconfig when available, while rejecting all family substitutions."""

    if shutil.which("fc-match") is None:
        return None
    try:
        process = subprocess.run(
            ["fc-match", "-f", "%{family}\n%{style}\n%{file}\n", f"{family}:style={style}"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None

    result_lines = process.stdout.splitlines()
    if len(result_lines) < 3:
        return None
    matched_path = Path(result_lines[2]).resolve()
    if not matched_path.is_file():
        return None
    return matched_path if _font_file_matches(matched_path, family, style, weight) else None


@lru_cache(maxsize=64)
def _exact_system_font_match(family: str, style: str, weight: int) -> Path:
    """Resolve an exact installed font face across Windows, macOS, and Linux."""

    fontconfig_path = _fontconfig_match(family, style, weight)
    if fontconfig_path is not None:
        return fontconfig_path

    for candidate in _candidate_system_font_files():
        if _font_file_matches(candidate, family, style, weight):
            return candidate

    searched = ", ".join(str(path) for path in _platform_font_directories())
    raise RuntimeError(
        f"font {family!r} ({style}, weight {weight}) cannot be resolved on {platform.system()}; "
        "install that exact font face or configure fonts.<id>.file with a TTF/OTF path. "
        f"Searched system font locations: {searched}"
    )


@lru_cache(maxsize=64)
def _register_reportlab_font(path_string: str) -> str:
    """Register one physical font file with ReportLab and return its stable local name."""

    font_path = Path(path_string)
    digest = hashlib.sha256(str(font_path).encode("utf-8")).hexdigest()[:12]
    reportlab_name = f"PanelGen-{digest}"
    if reportlab_name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(ReportLabTTFont(reportlab_name, str(font_path)))
    return reportlab_name


def resolve_font_file(panel) -> Path:
    """Resolve the exact configured font file and refuse silent substitution."""

    spec = font_spec(panel)
    if spec.file is not None:
        if not spec.file.is_file():
            raise RuntimeError(f"configured font file does not exist: {spec.file}")
        if not _font_file_matches(spec.file, spec.family, spec.style, spec.weight):
            raise RuntimeError(
                f"configured font file {spec.file} does not match "
                f"{spec.family!r} ({spec.style}, weight {spec.weight})"
            )
        return spec.file
    return _exact_system_font_match(spec.family, spec.style, spec.weight)


def reportlab_font(panel) -> str:
    """Return the registered ReportLab font name for the panel's configured font."""

    return _register_reportlab_font(str(resolve_font_file(panel)))
