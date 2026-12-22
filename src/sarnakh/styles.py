"""Style folder loading (style.yaml + templates)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .errors import SarnakhError
from .models import STYLE_PATTERN
from .paths import STYLES_DIR

_COLOR_RE = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|(rgb|rgba|hsl|hsla)\([0-9.,%\s/]+\))$"
)
_CSS_KEY_RE = re.compile(r"^[a-z][a-z0-9-]*$")

DEFAULT_PACING = {"lead_in": 0.35, "tail": 0.6, "sentence_gap": 0.22}


@dataclass(frozen=True)
class Style:
    name: str
    label: str
    root: Path
    colors: dict[str, str]
    motion: dict[str, float]
    pacing: dict[str, float]
    script_tone: str
    raw: dict

    @property
    def templates_dir(self) -> Path:
        return self.root / "templates"

    def template_path(self, template: str) -> Path:
        path = self.templates_dir / f"{template}.html"
        if not path.is_file():
            available = ", ".join(self.available_templates()) or "هیچ"
            raise SarnakhError(
                f"قالب «{template}» در سبک «{self.name}» پیدا نشد.",
                f"قالب‌های موجود: {available}",
            )
        return path

    def available_templates(self) -> list[str]:
        if not self.templates_dir.is_dir():
            return []
        return sorted(p.stem for p in self.templates_dir.glob("*.html"))

    def css_variables(self) -> str:
        lines: list[str] = []
        for key, value in self.colors.items():
            lines.append(f"  --color-{key}: {value};")
        for key, value in self.motion.items():
            lines.append(f"  --motion-{key}: {value};")
        return "\n".join(lines)

    def pace(self, key: str) -> float:
        return self.pacing.get(key, DEFAULT_PACING[key])


def _available_style_names() -> list[str]:
    if not STYLES_DIR.is_dir():
        return []
    return sorted(
        p.name for p in STYLES_DIR.iterdir() if (p / "style.yaml").is_file()
    )


def load_style(name: str) -> Style:
    if not re.fullmatch(STYLE_PATTERN, name):
        raise SarnakhError(f"نام سبک نامعتبر است: {name}")
    root = STYLES_DIR / name
    style_file = root / "style.yaml"
    if not style_file.is_file():
        available = ", ".join(_available_style_names()) or "هیچ"
        raise SarnakhError(
            f"سبک «{name}» پیدا نشد.",
            f"سبک‌های موجود: {available}",
        )
    try:
        raw = yaml.safe_load(style_file.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError) as exc:
        raise SarnakhError(f"خواندن style.yaml برای سبک «{name}» ممکن نشد: {exc}") from exc
    if not isinstance(raw, dict):
        raise SarnakhError(f"فایل style.yaml سبک «{name}» باید یک نگاشت باشد.")

    colors_raw = raw.get("colors") or {}
    if not isinstance(colors_raw, dict) or not colors_raw:
        raise SarnakhError(f"سبک «{name}» هیچ رنگی در style.yaml تعریف نکرده است.")
    colors: dict[str, str] = {}
    for key, value in colors_raw.items():
        if not isinstance(key, str) or not _CSS_KEY_RE.fullmatch(key):
            raise SarnakhError(f"نام رنگ نامعتبر در سبک «{name}»: {key!r}")
        if not isinstance(value, str) or not _COLOR_RE.fullmatch(value.strip()):
            raise SarnakhError(f"مقدار رنگ نامعتبر در سبک «{name}»: {key}={value!r}")
        colors[key] = value.strip()

    motion_raw = raw.get("motion") or {}
    if not isinstance(motion_raw, dict):
        raise SarnakhError(f"بخش motion در سبک «{name}» باید نگاشت باشد.")
    motion: dict[str, float] = {}
    for key, value in motion_raw.items():
        if not isinstance(key, str) or not _CSS_KEY_RE.fullmatch(key):
            raise SarnakhError(f"نام حرکت نامعتبر در سبک «{name}»: {key!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SarnakhError(f"مقدار حرکت نامعتبر در سبک «{name}»: {key}={value!r}")
        if not math.isfinite(float(value)):
            raise SarnakhError(f"مقدار حرکت نامعتبر در سبک «{name}»: {key}={value!r}")
        motion[key] = float(value)

    pacing_raw = raw.get("pacing") or {}
    if not isinstance(pacing_raw, dict):
        raise SarnakhError(f"بخش pacing در سبک «{name}» باید نگاشت باشد.")
    pacing = dict(DEFAULT_PACING)
    for key, value in pacing_raw.items():
        if key not in DEFAULT_PACING:
            raise SarnakhError(f"کلید pacing ناشناخته در سبک «{name}»: {key!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SarnakhError(f"مقدار pacing نامعتبر در سبک «{name}»: {key}={value!r}")
        value = float(value)
        if not math.isfinite(value) or value < 0 or value > 5:
            raise SarnakhError(f"مقدار pacing نامعتبر در سبک «{name}»: {key}={value!r}")
        pacing[key] = value

    script_raw = raw.get("script") or {}
    tone = ""
    if isinstance(script_raw, dict):
        tone = str(script_raw.get("tone") or "")

    label = str(raw.get("label") or name)
    return Style(
        name=name,
        label=label,
        root=root,
        colors=colors,
        motion=motion,
        pacing=pacing,
        script_tone=tone,
        raw=raw,
    )
