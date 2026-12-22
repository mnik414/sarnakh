"""Audio-driven timing: scene length and sentence offsets come from real audio."""

from __future__ import annotations

import wave
from pathlib import Path

from .errors import SarnakhError
from .ffmpeg_util import probe_duration


def audio_duration(path: Path) -> float:
    """Measure a WAV quickly with the wave module, falling back to ffprobe."""
    if not path.is_file():
        raise SarnakhError(
            f"فایل صوتی پیدا نشد: {path.name}",
            "مرحلهٔ صدا را دوباره اجرا کنید.",
        )
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wav_file:
                rate = wav_file.getframerate()
                frames = wav_file.getnframes()
                if rate > 0 and frames > 0:
                    return frames / rate
        except (wave.Error, OSError):
            pass
    return probe_duration(path)


def build_timing(
    *,
    fps: int,
    pace: dict[str, float],
    manifest: dict,
    run_root: Path,
) -> dict:
    lead_in = float(pace["lead_in"])
    tail = float(pace["tail"])
    gap = float(pace["sentence_gap"])

    scenes_out: list[dict] = []
    cursor_frames = 0
    for scene in manifest.get("scenes", []):
        cursor = lead_in
        sentences_out: list[dict] = []
        voice_end = 0.0
        for sentence in scene.get("sentences", []):
            path = run_root / sentence["file"]
            duration = audio_duration(path)
            start = cursor
            end = start + duration
            sentences_out.append(
                {
                    "index": sentence["index"],
                    "text": sentence["text"],
                    "file": sentence["file"],
                    "start": round(start, 6),
                    "end": round(end, 6),
                    "duration": round(duration, 6),
                }
            )
            voice_end = end
            cursor = end + gap
        if not sentences_out:
            raise SarnakhError("صحنه‌ای بدون جملهٔ صوتی پیدا شد.")
        scene_duration = voice_end + tail
        frames = max(1, round(scene_duration * fps))
        duration = frames / fps
        scenes_out.append(
            {
                "index": scene["index"],
                "key": scene["key"],
                "start": round(cursor_frames / fps, 6),
                "duration": round(duration, 6),
                "frames": frames,
                "audio_duration": round(voice_end, 6),
                "sentences": sentences_out,
            }
        )
        cursor_frames += frames

    total_duration = cursor_frames / fps
    return {
        "fps": fps,
        "total_frames": cursor_frames,
        "total_duration": round(total_duration, 6),
        "scenes": scenes_out,
    }
