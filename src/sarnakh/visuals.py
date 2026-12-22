"""Fill HTML templates with style variables and slot data."""

from __future__ import annotations

import base64
import json
from functools import lru_cache

from .errors import SarnakhError
from .paths import ASSETS_DIR
from .styles import Style

HEAD_MARKER = "<!-- SARNAKH_HEAD -->"
DATA_MARKER = "<!-- SARNAKH_DATA -->"

_FONT_FILES = [
    (400, "Vazirmatn-Regular.woff2"),
    (500, "Vazirmatn-Medium.woff2"),
    (700, "Vazirmatn-Bold.woff2"),
]

_CSP = (
    "<meta http-equiv=\"Content-Security-Policy\" content=\""
    "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
    "font-src data:; img-src data:\">"
)


@lru_cache(maxsize=1)
def _font_css() -> str:
    faces: list[str] = []
    for weight, filename in _FONT_FILES:
        path = ASSETS_DIR / "fonts" / filename
        if not path.is_file():
            raise SarnakhError(
                f"فونت وزیرمتن همراه برنامه پیدا نشد: {filename}",
                "نصب برنامه را دوباره انجام دهید.",
            )
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        faces.append(
            "@font-face{font-family:'Vazirmatn';font-style:normal;"
            f"font-weight:{weight};font-display:block;"
            f"src:url(data:font/woff2;base64,{encoded}) format('woff2');}}"
        )
    return "\n".join(faces)


def build_head(style: Style) -> str:
    return (
        f"{_CSP}\n<style>\n{_font_css()}\n:root {{\n{style.css_variables()}\n}}\n</style>"
    )


def build_data_script(payload: dict) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Prevent any slot text from breaking out of the script element.
    for old, new in (
        ("<", "\\u003c"),
        (">", "\\u003e"),
        ("&", "\\u0026"),
        ("\u2028", "\\u2028"),
        ("\u2029", "\\u2029"),
    ):
        text = text.replace(old, new)
    return f'<script id="sarnakh-data" type="application/json">{text}</script>'


def build_scene_html(
    *,
    style: Style,
    template_name: str,
    slots: dict[str, str | int | float],
    duration: float,
    scene_index: int,
    scene_total: int,
    aspect: str,
) -> str:
    """Return a self-contained, offline-safe HTML document for one scene."""
    template_path = style.template_path(template_name)
    try:
        template = template_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SarnakhError(f"خواندن قالب «{template_name}» ممکن نشد: {exc}") from exc

    for marker in (HEAD_MARKER, DATA_MARKER):
        if template.count(marker) != 1:
            raise SarnakhError(
                f"قالب «{template_name}» باید نشانگر {marker} را دقیقاً یک بار داشته باشد."
            )

    payload = {
        "duration": float(duration),
        "slots": {key: str(value) for key, value in slots.items()},
        "sceneIndex": scene_index - 1,
        "sceneTotal": scene_total,
        "aspect": aspect,
        "style": style.name,
    }
    html = template.replace(HEAD_MARKER, build_head(style))
    html = html.replace(DATA_MARKER, build_data_script(payload))
    return html
