"""TTS provider registry."""

from __future__ import annotations

from ..errors import SarnakhError
from .base import TTSProvider


def create_provider(name: str) -> TTSProvider:
    if name == "piper":
        from .piper import PiperProvider

        return PiperProvider()
    if name == "edge":
        raise SarnakhError(
            "ارائه‌دهندهٔ صوتی edge در این نسخه هنوز فعال نشده است.",
            "فعلاً از صدای piper استفاده کنید (voice.provider را piper بگذارید).",
        )
    raise SarnakhError(f"ارائه‌دهندهٔ صوتی ناشناخته: {name}")
