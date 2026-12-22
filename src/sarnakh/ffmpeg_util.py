"""FFmpeg/FFprobe discovery and helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .errors import SarnakhError


def find_ffmpeg() -> str:
    override = os.environ.get("SARNAKH_FFMPEG")
    if override:
        return override
    path = shutil.which("ffmpeg")
    if not path:
        raise SarnakhError(
            "برنامهٔ ffmpeg روی سیستم پیدا نشد.",
            "ffmpeg را نصب کنید (مثلاً در اوبونتو: sudo apt install ffmpeg).",
        )
    return path


def find_ffprobe() -> str:
    override = os.environ.get("SARNAKH_FFPROBE")
    if override:
        return override
    path = shutil.which("ffprobe")
    if not path:
        raise SarnakhError(
            "برنامهٔ ffprobe روی سیستم پیدا نشد.",
            "ffmpeg را نصب کنید (مثلاً در اوبونتو: sudo apt install ffmpeg).",
        )
    return path


def run_ffmpeg(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    command = [find_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *args]
    try:
        proc = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise SarnakhError(f"اجرای ffmpeg ممکن نشد: {exc}") from exc
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-8:])
        raise SarnakhError(
            "پردازش ویدیو با ffmpeg با خطا مواجه شد.",
            f"جزئیات فنی: {tail}" if tail else None,
        )
    return proc


def probe_duration(path: Path) -> float:
    command = [
        find_ffprobe(),
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=nw=1:nk=1",
        str(path),
    ]
    try:
        proc = subprocess.run(
            command, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
    except OSError as exc:
        raise SarnakhError(f"اجرای ffprobe ممکن نشد: {exc}") from exc
    if proc.returncode != 0:
        raise SarnakhError(
            f"خواندن مدت‌زمان فایل ممکن نشد: {path.name}",
            "فایل صوتی ممکن است خراب باشد؛ مرحلهٔ صدا را دوباره اجرا کنید.",
        )
    try:
        value = float(proc.stdout.strip().splitlines()[0])
    except (IndexError, ValueError) as exc:
        raise SarnakhError(
            f"مدت‌زمان فایل صوتی قابل تشخیص نیست: {path.name}",
            "فایل صوتی ممکن است خراب باشد؛ مرحلهٔ صدا را دوباره اجرا کنید.",
        ) from exc
    if value <= 0:
        raise SarnakhError(
            f"مدت‌زمان فایل صوتی نامعتبر است: {path.name}",
            "فایل صوتی ممکن است خراج نشده باشد؛ مرحلهٔ صدا را دوباره اجرا کنید.",
        )
    return value
