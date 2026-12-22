"""Fake providers so tests run without keys, models or internet."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from sarnakh.tts.base import TTSProvider


class FakeTTS(TTSProvider):
    """Deterministic offline TTS: a soft tone whose length depends on the text."""

    name = "fake"

    def __init__(self, sample_rate: int = 22050, base: float = 0.2, per_char: float = 0.01):
        self.sample_rate = sample_rate
        self.base = base
        self.per_char = per_char
        self.calls: list[dict] = []

    def synthesize(self, text: str, out_path: Path, voice: str, rate: float = 1.0) -> None:
        duration = (self.base + self.per_char * len(text)) / rate
        count = max(1, int(duration * self.sample_rate))
        t = np.arange(count, dtype=np.float64) / self.sample_rate
        samples = (0.25 * np.sin(2 * np.pi * 220.0 * t) * 32767).astype("<i2")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(samples.tobytes())
        self.calls.append({"text": text, "voice": voice, "rate": rate, "path": str(out_path)})


def write_tone_wav(path: Path, seconds: float, sample_rate: int = 22050, freq: float = 220.0):
    """Write a mono 16-bit WAV of exact length (for timing/assemble tests)."""
    count = max(1, round(seconds * sample_rate))
    t = np.arange(count, dtype=np.float64) / sample_rate
    samples = (0.25 * np.sin(2 * np.pi * freq * t) * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(samples.tobytes())
    return path
