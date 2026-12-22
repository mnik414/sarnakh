"""Assemble scenes: voice track, concatenated video, loudness-normalized MP4."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .errors import SarnakhError
from .ffmpeg_util import run_ffmpeg


def _read_wav_mono(path: Path) -> tuple[np.ndarray, int]:
    if not path.is_file():
        raise SarnakhError(
            f"فایل صوتی پیدا نشد: {path.name}",
            "مرحلهٔ صدا را دوباره اجرا کنید.",
        )
    try:
        with wave.open(str(path), "rb") as wav_file:
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            sample_rate = wav_file.getframerate()
            frame_count = wav_file.getnframes()
            raw = wav_file.readframes(frame_count)
    except (wave.Error, OSError) as exc:
        raise SarnakhError(
            f"خواندن فایل صوتی ممکن نشد: {path.name}",
            "مرحلهٔ صدا را دوباره اجرا کنید.",
        ) from exc
    if sample_width != 2:
        raise SarnakhError(
            f"قالب فایل صوتی پشتیبانی نمی‌شود: {path.name}",
            "فایل‌های صوتی باید WAV شانزده‌بیتی باشند.",
        )
    data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, sample_rate


def write_voice_track(timing: dict, run_root: Path, out_path: Path) -> None:
    """Place every sentence at its measured offset and pad to video length."""
    entries: list[tuple[float, Path]] = []
    for scene in timing["scenes"]:
        scene_start = float(scene["start"])
        for sentence in scene["sentences"]:
            entries.append((scene_start + float(sentence["start"]), run_root / sentence["file"]))
    if not entries:
        raise SarnakhError("هیچ فایل صوتی برای مونتاژ پیدا نشد.", "مرحلهٔ صدا را دوباره اجرا کنید.")

    sample_rate: int | None = None
    total_samples = 0
    buffers: list[tuple[int, np.ndarray]] = []
    for offset_seconds, path in entries:
        data, rate = _read_wav_mono(path)
        if sample_rate is None:
            sample_rate = rate
            total_seconds = int(timing["total_frames"]) / int(timing["fps"])
            total_samples = round(total_seconds * sample_rate)
        elif rate != sample_rate:
            raise SarnakhError(
                "نرخ نمونه‌برداری فایل‌های صوتی یکسان نیست.",
                "همهٔ جمله‌ها باید با یک ارائه‌دهندهٔ صوتی ساخته شوند؛ مرحلهٔ صدا را دوباره اجرا کنید.",
            )
        start_sample = round(offset_seconds * sample_rate)
        buffers.append((start_sample, data))

    assert sample_rate is not None
    mix = np.zeros(total_samples, dtype=np.float32)
    for start_sample, data in buffers:
        if start_sample >= total_samples:
            continue
        end_sample = min(total_samples, start_sample + len(data))
        mix[start_sample:end_sample] += data[: end_sample - start_sample]

    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 0.98:
        mix *= 0.98 / peak

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.stem + ".tmp.wav")
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(tmp_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())
    tmp_path.replace(out_path)


def assemble_final(timing: dict, run_root: Path, out_path: Path) -> None:
    """Concatenate scene videos and mux the voice track into ``out_path``."""
    scenes_dir = run_root / "scenes"
    concat_lines: list[str] = []
    for scene in timing["scenes"]:
        filename = f"{scene['key']}.mp4"
        if not (scenes_dir / filename).is_file():
            raise SarnakhError(
                f"ویدیوی صحنه پیدا نشد: {filename}",
                "مرحلهٔ رندر را دوباره اجرا کنید.",
            )
        concat_lines.append(f"file '{filename}'")
    concat_file = scenes_dir / "concat.txt"
    concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    all_video = scenes_dir / "all_video.mp4"
    tmp_all = scenes_dir / "all_video.tmp.mp4"
    run_ffmpeg(
        [
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "concat.txt",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            tmp_all.name,
        ],
        cwd=scenes_dir,
    )
    tmp_all.replace(all_video)

    voice_wav = run_root / "audio" / "voice_full.wav"
    tmp_final = out_path.with_name(out_path.stem + ".tmp.mp4")
    tmp_final.unlink(missing_ok=True)
    try:
        run_ffmpeg(
            [
                "-i",
                str(all_video.relative_to(run_root)),
                "-i",
                str(voice_wav.relative_to(run_root)),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-af",
                "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                tmp_final.name,
            ],
            cwd=run_root,
        )
    except Exception:
        tmp_final.unlink(missing_ok=True)
        raise
    tmp_final.replace(out_path)
