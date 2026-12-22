"""Piper TTS provider (offline)."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

from ..errors import SarnakhError
from ..voices import ensure_piper_voice
from .base import TTSProvider


class PiperProvider(TTSProvider):
    name = "piper"

    def __init__(self) -> None:
        self._voices: dict[str, Any] = {}

    def _load_voice(self, voice: str) -> Any:
        if voice in self._voices:
            return self._voices[voice]
        model_path = ensure_piper_voice(voice)
        try:
            from piper_tts import PiperVoice
        except ImportError as exc:  # pragma: no cover - packaging error
            raise SarnakhError(
                "کتابخانهٔ piper-tts نصب نیست.",
                "نصب برنامه را دوباره انجام دهید.",
            ) from exc
        try:
            loaded = PiperVoice.load(str(model_path))
        except Exception as exc:
            raise SarnakhError(
                f"بارگذاری مدل صوتی «{voice}» ممکن نشد: {exc}",
                "مدل صوتی را حذف کنید تا دوباره دانلود شود.",
            ) from exc
        self._voices[voice] = loaded
        return loaded

    def synthesize(self, text: str, out_path: Path, voice: str, rate: float = 1.0) -> None:
        loaded = self._load_voice(voice)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = out_path.with_name(out_path.stem + ".tmp.wav")
        try:
            from piper_tts import SynthesisConfig

            config = SynthesisConfig(length_scale=1.0 / rate)
            with wave.open(str(tmp_path), "wb") as wav_file:
                loaded.synthesize_wav(text, wav_file, syn_config=config)
        except SarnakhError:
            tmp_path.unlink(missing_ok=True)
            raise
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            raise SarnakhError(f"تولید صدا برای متن ممکن نشد: {exc}") from exc
        tmp_path.replace(out_path)
