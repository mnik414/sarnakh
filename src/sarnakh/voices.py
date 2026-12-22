"""Offline Persian voices for Piper, downloaded on demand."""

from __future__ import annotations

import hashlib
import urllib.error
import urllib.request
from pathlib import Path

from .errors import SarnakhError
from .paths import voices_dir

HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

# Checksums and sizes from the official piper-voices voices.json.
PIPER_FA_VOICES: dict[str, dict[str, object]] = {
    "fa_IR-amir-medium": {
        "base": "fa/fa_IR/amir/medium/fa_IR-amir-medium",
        "onnx_size": 63221984,
        "onnx_md5": "0cfeb811a08d52261882ee03f3f1d6e8",
        "json_size": 6067,
        "json_md5": "de12ba86fefd33427a4780dd25d9a653",
    },
    "fa_IR-ganji-medium": {
        "base": "fa/fa_IR/ganji/medium/fa_IR-ganji-medium",
        "onnx_size": 63516050,
        "onnx_md5": "b50577af60b986135b37edaeaabb01b9",
        "json_size": 4958,
        "json_md5": "717462455e6abf8a4b8ea2365faaa41c",
    },
    "fa_IR-ganji_adabi-medium": {
        "base": "fa/fa_IR/ganji_adabi/medium/fa_IR-ganji_adabi-medium",
        "onnx_size": 63516050,
        "onnx_md5": "596844694672ac3d007c544301874553",
        "json_size": 4964,
        "json_md5": "4ddbb3131d8bbf33cdc4d441062db6f4",
    },
    "fa_IR-gyro-medium": {
        "base": "fa/fa_IR/gyro/medium/fa_IR-gyro-medium",
        "onnx_size": 63122309,
        "onnx_md5": "e8ce094894c8ec2a77bfd0397b45d112",
        "json_size": 7210,
        "json_md5": "15bcedc4117870524b30b0e07bdee27f",
    },
    "fa_IR-magnoliasis-medium": {
        "base": "fa/fa_IR/magnoliasis/medium/fa_IR-magnoliasis-medium",
        "onnx_size": 63221984,
        "onnx_md5": "f3bd8affea021a1d6874524b1eb215b3",
        "json_size": 6070,
        "json_md5": "95399f95271b4436377b1a9842a75398",
    },
    "fa_IR-reza_ibrahim-medium": {
        "base": "fa/fa_IR/reza_ibrahim/medium/fa_IR-reza_ibrahim-medium",
        "onnx_size": 63221984,
        "onnx_md5": "bb9dacf42149c71e52d3ca840c8bacb8",
        "json_size": 6481,
        "json_md5": "41e0b8901c6dc80444eb0b850e0d637b",
    },
}


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_matches(path: Path, size: int, md5: str) -> bool:
    return path.is_file() and path.stat().st_size == size and _md5(path) == md5


def _download(url: str, dest: Path, *, size: int, md5: str, label: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "sarnakh/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, part.open("wb") as handle:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        part.unlink(missing_ok=True)
        raise SarnakhError(
            f"دانلود {label} ممکن نشد.",
            "اتصال اینترنت را بررسی کنید و دوباره تلاش کنید.",
        ) from exc
    if not _file_matches(part, size, md5):
        part.unlink(missing_ok=True)
        raise SarnakhError(
            f"فایل دانلودشدهٔ {label} معتبر نیست.",
            "دوباره تلاش کنید؛ اگر تکرار شد، نسخهٔ برنامه را به‌روز کنید.",
        )
    part.replace(dest)


def ensure_piper_voice(voice: str, *, auto_download: bool = True) -> Path:
    """Return the local .onnx path for a Persian Piper voice, downloading if needed."""
    if voice not in PIPER_FA_VOICES:
        supported = "، ".join(sorted(PIPER_FA_VOICES))
        raise SarnakhError(
            f"صدای piper «{voice}» پشتیبانی نمی‌شود.",
            f"صداهای فارسی پشتیبانی‌شده: {supported}",
        )
    spec = PIPER_FA_VOICES[voice]
    base = str(spec["base"])
    voice_dir = voices_dir() / "piper" / voice
    model_path = voice_dir / f"{voice}.onnx"
    config_path = voice_dir / f"{voice}.onnx.json"
    model_ok = _file_matches(model_path, int(spec["onnx_size"]), str(spec["onnx_md5"]))
    config_ok = _file_matches(config_path, int(spec["json_size"]), str(spec["json_md5"]))
    if model_ok and config_ok:
        return model_path
    if not auto_download:
        raise SarnakhError(
            f"مدل صوتی «{voice}» نصب نیست.",
            "برنامه را با دستور setup آماده کنید یا اتصال اینترنت را بررسی کنید.",
        )
    if not config_ok:
        print(f"در حال دانلود فایل تنظیمات صدای {voice}…")
        _download(
            f"{HF_BASE}/{base}.onnx.json",
            config_path,
            size=int(spec["json_size"]),
            md5=str(spec["json_md5"]),
            label=f"تنظیمات صدای {voice}",
        )
    if not model_ok:
        print(f"در حال دانلود مدل صوتی {voice} (حدود ۶۰ مگابایت)…")
        _download(
            f"{HF_BASE}/{base}.onnx",
            model_path,
            size=int(spec["onnx_size"]),
            md5=str(spec["onnx_md5"]),
            label=f"مدل صوتی {voice}",
        )
    return model_path
