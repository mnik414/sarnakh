"""Text-to-speech provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class TTSProvider(ABC):
    """A speech synthesizer that writes one WAV file per sentence."""

    name: str = "base"

    @abstractmethod
    def synthesize(self, text: str, out_path: Path, voice: str, rate: float = 1.0) -> None:
        """Synthesize ``text`` into ``out_path`` (16-bit PCM WAV)."""
