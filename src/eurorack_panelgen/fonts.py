from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import hashlib
import subprocess

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


@dataclass(frozen=True)
class FontSpec:
    id: str
    family: str
    style: str
    weight: int
    kicad_face: str
    file: Path | None


def font_spec(panel) -> FontSpec:
    font_id = str(panel.style.get("font_id", "default"))
    raw = panel.fonts[font_id]
    family = str(raw.get("family") or raw.get("kicad_face"))
    style = str(raw.get("style", "Regular"))
    weight = int(raw.get("weight", 400))
    kicad_face = str(raw.get("kicad_face", family))
    file_value = raw.get("file")
    font_file = None
    if file_value:
        font_file = Path(file_value)
        if not font_file.is_absolute():
            font_file = panel.source_dir / font_file
        font_file = font_file.resolve()
    return FontSpec(font_id, family, style, weight, kicad_face, font_file)


def _exact_fontconfig_match(family: str, style: str) -> Path:
    try:
        result = subprocess.run(
            ["fc-match", "-f", "%{family}\n%{style}\n%{file}\n", f"{family}:style={style}"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(
            f"font {family!r} ({style}) cannot be resolved; install it or configure fonts.<id>.file"
        ) from exc
    lines = result.stdout.splitlines()
    if len(lines) < 3:
        raise RuntimeError(f"fontconfig returned no usable match for {family!r} ({style})")
    matched_families = {name.strip().casefold() for name in lines[0].split(",")}
    if family.casefold() not in matched_families:
        raise RuntimeError(
            f"requested font {family!r} ({style}) is not installed; fontconfig would substitute {lines[0]!r}. "
            "panelgen refuses silent font substitution"
        )
    path = Path(lines[2]).resolve()
    if not path.is_file():
        raise RuntimeError(f"resolved font file does not exist: {path}")
    return path


@lru_cache(maxsize=64)
def _register_reportlab_font(path_string: str) -> str:
    path = Path(path_string)
    digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12]
    name = f"PanelGen-{digest}"
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(path)))
    return name


def resolve_font_file(panel) -> Path:
    """Resolve the exact configured font file and refuse silent substitution."""
    spec = font_spec(panel)
    path = spec.file
    if path is not None:
        if not path.is_file():
            raise RuntimeError(f"configured font file does not exist: {path}")
        return path
    return _exact_fontconfig_match(spec.family, spec.style)


def reportlab_font(panel) -> str:
    return _register_reportlab_font(str(resolve_font_file(panel)))
