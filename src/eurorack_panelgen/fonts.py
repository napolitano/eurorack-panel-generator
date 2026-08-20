"""Font resolution shared by PDF, SVG, KiCad, and negative-glyph renderers."""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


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


def _exact_fontconfig_match(family: str, style: str) -> Path:
    """Ask fontconfig for an exact family match and reject silent substitution."""

    try:
        process = subprocess.run(
            ["fc-match", "-f", "%{family}\n%{style}\n%{file}\n", f"{family}:style={style}"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(
            f"font {family!r} ({style}) cannot be resolved; install it or configure fonts.<id>.file"
        ) from exc

    result_lines = process.stdout.splitlines()
    if len(result_lines) < 3:
        raise RuntimeError(f"fontconfig returned no usable match for {family!r} ({style})")
    matched_families = {name.strip().casefold() for name in result_lines[0].split(",")}
    if family.casefold() not in matched_families:
        raise RuntimeError(
            f"requested font {family!r} ({style}) is not installed; fontconfig would substitute "
            f"{result_lines[0]!r}. panelgen refuses silent font substitution"
        )
    matched_path = Path(result_lines[2]).resolve()
    if not matched_path.is_file():
        raise RuntimeError(f"resolved font file does not exist: {matched_path}")
    return matched_path


@lru_cache(maxsize=64)
def _register_reportlab_font(path_string: str) -> str:
    """Register one physical font file with ReportLab and return its stable local name."""

    font_path = Path(path_string)
    digest = hashlib.sha256(str(font_path).encode("utf-8")).hexdigest()[:12]
    reportlab_name = f"PanelGen-{digest}"
    if reportlab_name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(reportlab_name, str(font_path)))
    return reportlab_name


def resolve_font_file(panel) -> Path:
    """Resolve the exact configured font file and refuse silent substitution."""

    spec = font_spec(panel)
    if spec.file is not None:
        if not spec.file.is_file():
            raise RuntimeError(f"configured font file does not exist: {spec.file}")
        return spec.file
    return _exact_fontconfig_match(spec.family, spec.style)


def reportlab_font(panel) -> str:
    """Return the registered ReportLab font name for the panel's configured font."""

    return _register_reportlab_font(str(resolve_font_file(panel)))
