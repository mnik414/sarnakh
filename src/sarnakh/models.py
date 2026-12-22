"""Data models and JSON loaders for runs and scripts."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .errors import SarnakhError

NAME_PATTERN = r"^[a-z][a-z0-9_]*$"
STYLE_PATTERN = r"^[a-z][a-z0-9_-]*$"

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
}


class VoiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["piper", "edge"] = "piper"
    name: str = Field(default="fa_IR-amir-medium", min_length=1)
    rate: float = Field(default=1.0, ge=0.5, le=2.0)


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]+$")
    template: str = Field(pattern=NAME_PATTERN)
    narration: str = Field(min_length=1)
    slots: dict[str, str | int | float] = Field(default_factory=dict)

    @field_validator("narration")
    @classmethod
    def _clean_narration(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("روایت صحنه خالی است")
        return value

    @field_validator("slots", mode="before")
    @classmethod
    def _check_slots(cls, value: object) -> object:
        if value is None:
            return {}
        if not isinstance(value, dict):
            # Pydantic validators must raise ValueError (TypeError would escape validation).
            raise ValueError("اسلات‌ها باید یک شیء کلید-مقدار باشند")  # noqa: TRY004
        cleaned: dict[str, str | int | float] = {}
        for key, item in value.items():
            if not isinstance(key, str) or not re.fullmatch(NAME_PATTERN, key):
                raise ValueError(f"نام اسلات نامعتبر است: {key!r}")
            if isinstance(item, bool) or not isinstance(item, (str, int, float)):
                raise ValueError(f"مقدار اسلات «{key}» باید متن یا عدد باشد")  # noqa: TRY004
            if isinstance(item, float) and not math.isfinite(item):
                raise ValueError(f"مقدار اسلات «{key}» باید عدد متناهی باشد")
            cleaned[key] = item
        return cleaned

    def key(self, index: int) -> str:
        """Stable per-scene key (1-based)."""
        return f"scene_{index:03d}"


class Script(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    scenes: list[Scene] = Field(min_length=1)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("عنوان خالی است")
        return value


class RunMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str | None = None
    style: str = Field(default="explainer", pattern=STYLE_PATTERN)
    aspect: Literal["9:16", "16:9"] = "9:16"
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    fps: int = Field(default=30, ge=10, le=60)
    concurrency: int = Field(default=2, ge=1, le=8)

    @property
    def width(self) -> int:
        return ASPECT_DIMENSIONS[self.aspect][0]

    @property
    def height(self) -> int:
        return ASPECT_DIMENSIONS[self.aspect][1]


def _describe_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors()[:3]:
        loc = ".".join(str(x) for x in err.get("loc", ()))
        msg = str(err.get("msg", ""))
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "؛ ".join(parts)


def _load_json(path: Path, label: str) -> object:
    if not path.is_file():
        raise SarnakhError(
            f"فایل {label} پیدا نشد: {path}",
            "پوشهٔ اجرا باید شامل script.json و meta.json باشد.",
        )
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SarnakhError(
            f"فایل {label} معتبر نیست (خط {exc.lineno}، ستون {exc.colno}).",
            "ساختار JSON را بررسی کنید.",
        ) from exc
    except OSError as exc:
        raise SarnakhError(f"خواندن فایل {label} ممکن نشد: {exc}") from exc


def load_script(path: Path) -> Script:
    raw = _load_json(path, "script.json")
    try:
        return Script.model_validate(raw)
    except ValidationError as exc:
        raise SarnakhError(
            f"محتوای script.json نامعتبر است: {_describe_validation_error(exc)}",
            "فایل script.json را مطابق راهنما اصلاح کنید.",
        ) from exc


def load_meta(path: Path) -> RunMeta:
    raw = _load_json(path, "meta.json")
    try:
        return RunMeta.model_validate(raw)
    except ValidationError as exc:
        raise SarnakhError(
            f"محتوای meta.json نامعتبر است: {_describe_validation_error(exc)}",
            "فایل meta.json را مطابق راهنما اصلاح کنید.",
        ) from exc
