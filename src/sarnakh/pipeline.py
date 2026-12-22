"""Pipeline orchestration: stages, fingerprints, skipping and resume."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from .assemble import assemble_final, write_voice_track
from .errors import SarnakhError
from .ffmpeg_util import find_ffmpeg
from .models import RunMeta, Script, load_meta, load_script
from .normalize import normalize_persian, split_sentences
from .render import render_scenes
from .styles import Style, load_style
from .timing import build_timing
from .tts import create_provider
from .tts.base import TTSProvider
from .visuals import build_scene_html

STAGES = ("voice", "timing", "visuals", "render", "assemble")
STAGE_LABELS = {
    "voice": "ساخت صدا",
    "timing": "زمان‌بندی",
    "visuals": "آماده‌سازی قالب‌ها",
    "render": "رندر ویدیو",
    "assemble": "مونتاژ نهایی",
}
STAGE_VERSION = 1


def _canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path, label: str) -> object:
    if not path.is_file():
        raise SarnakhError(
            f"فایل {label} پیدا نشد: {path.name}",
            "مرحله‌های قبلی خط تولید را دوباره اجرا کنید.",
        )
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise SarnakhError(
            f"خواندن فایل {label} ممکن نشد.",
            "مرحله‌های قبلی خط تولید را دوباره اجرا کنید.",
        ) from exc


class Pipeline:
    def __init__(
        self,
        run_dir: Path,
        *,
        provider: TTSProvider | None = None,
        concurrency: int | None = None,
        force: bool = False,
        only: str | None = None,
        from_stage: str | None = None,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self.run_dir = Path(run_dir)
        if not self.run_dir.is_dir():
            raise SarnakhError(
                f"پوشهٔ اجرا پیدا نشد: {self.run_dir}",
                "مسیر پوشه‌ای را که شامل script.json و meta.json است بدهید.",
            )
        if only and from_stage:
            raise SarnakhError("گزینه‌های only و from را نمی‌توان هم‌زمان استفاده کرد.")
        if only and only not in STAGES:
            raise SarnakhError(f"مرحلهٔ ناشناخته: {only}")
        if from_stage and from_stage not in STAGES:
            raise SarnakhError(f"مرحلهٔ ناشناخته: {from_stage}")
        self.meta: RunMeta = load_meta(self.run_dir / "meta.json")
        self.script: Script = load_script(self.run_dir / "script.json")
        self.style: Style = load_style(self.meta.style)
        self.provider = provider or create_provider(self.meta.voice.provider)
        self.concurrency = concurrency if concurrency is not None else self.meta.concurrency
        if self.concurrency < 1 or self.concurrency > 8:
            raise SarnakhError("تعداد رندر هم‌زمان باید بین ۱ تا ۸ باشد.")
        self.force = force
        self.only = only
        self.from_stage = from_stage
        self.log = log or print
        self.stamps_path = self.run_dir / "stages.json"
        self.stamps: dict = self._load_stamps()

    def _load_stamps(self) -> dict:
        if not self.stamps_path.is_file():
            return {}
        try:
            data = json.loads(self.stamps_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}

    def _save_stamps(self) -> None:
        write_json(self.stamps_path, self.stamps)

    def _stage_scene_stamps(self, stage: str) -> dict:
        node = self.stamps.get(stage)
        if not isinstance(node, dict):
            return {}
        scenes = node.get("scenes")
        return scenes if isinstance(scenes, dict) else {}

    def _set_stage_scenes(self, stage: str, scenes: dict) -> None:
        self.stamps[stage] = {"version": STAGE_VERSION, "scenes": scenes}
        self._save_stamps()

    def _should_run(self, stage: str) -> tuple[bool, bool]:
        """Return (run_stage, force_stage)."""
        if self.only and stage != self.only:
            return False, False
        if self.from_stage:
            start = STAGES.index(self.from_stage)
            current = STAGES.index(stage)
            if current < start:
                return False, False
            return True, True
        return True, self.force or (self.only == stage)

    def run(self) -> Path:
        for stage in STAGES:
            should_run, force = self._should_run(stage)
            if not should_run:
                continue
            getattr(self, f"_stage_{stage}")(force)
        final_path = self.run_dir / "final.mp4"
        if not final_path.is_file():
            raise SarnakhError(
                "فایل خروجی نهایی ساخته نشد.",
                "مرحلهٔ مونتاژ نهایی را اجرا کنید.",
            )
        return final_path

    # ----- voice -----
    def _stage_voice(self, force: bool) -> None:
        old = self._stage_scene_stamps("voice")
        new_stamps: dict[str, str] = {}
        manifest_scenes: list[dict] = []
        changed = 0
        voice_dir = self.run_dir / "voice"
        voice_dir.mkdir(parents=True, exist_ok=True)

        for index, scene in enumerate(self.script.scenes, start=1):
            key = scene.key(index)
            normalized = normalize_persian(scene.narration)
            sentences = split_sentences(normalized)
            if not sentences:
                raise SarnakhError(
                    f"روایت صحنهٔ {index} پس از نرمال‌سازی خالی شد.",
                    "متن روایت را در script.json بررسی کنید.",
                )
            fingerprint = sha256_text(
                _canonical_json(
                    {
                        "v": STAGE_VERSION,
                        "provider": self.meta.voice.provider,
                        "voice": self.meta.voice.name,
                        "rate": self.meta.voice.rate,
                        "sentences": sentences,
                    }
                )
            )
            files = [f"voice/{key}_s{i:03d}.wav" for i in range(1, len(sentences) + 1)]
            up_to_date = (
                not force
                and old.get(key) == fingerprint
                and all((self.run_dir / rel).is_file() for rel in files)
            )
            if not up_to_date:
                for stale in voice_dir.glob(f"{key}_s*.wav"):
                    if f"voice/{stale.name}" not in files:
                        stale.unlink()
                for i, sentence in enumerate(sentences, start=1):
                    out_path = self.run_dir / files[i - 1]
                    self.provider.synthesize(
                        sentence, out_path, self.meta.voice.name, self.meta.voice.rate
                    )
                    if not out_path.is_file() or out_path.stat().st_size == 0:
                        raise SarnakhError(
                            f"ساخت صدا برای صحنهٔ {index} نتیجه‌ای نداد.",
                            "ارائه‌دهندهٔ صوتی و اتصال اینترنت را بررسی کنید.",
                        )
                changed += 1
            new_stamps[key] = fingerprint
            manifest_scenes.append(
                {
                    "index": index,
                    "key": key,
                    "sentences": [
                        {"index": i, "text": sentence, "file": files[i - 1]}
                        for i, sentence in enumerate(sentences, start=1)
                    ],
                }
            )

        manifest = {
            "provider": self.meta.voice.provider,
            "voice": self.meta.voice.name,
            "rate": self.meta.voice.rate,
            "scenes": manifest_scenes,
        }
        write_json(self.run_dir / "voice" / "manifest.json", manifest)
        self._set_stage_scenes("voice", new_stamps)
        if changed:
            self.log(f"  صدا: {changed} صحنه ساخته شد.")
        else:
            self.log("  صدا از قبل آماده است؛ رد شد.")

    # ----- timing -----
    def _stage_timing(self, force: bool) -> None:
        manifest = read_json(self.run_dir / "voice" / "manifest.json", "voice/manifest.json")
        if not isinstance(manifest, dict):
            raise SarnakhError("فایل voice/manifest.json نامعتبر است.")
        timing = build_timing(
            fps=self.meta.fps,
            pace=self.style.pacing,
            manifest=manifest,
            run_root=self.run_dir,
        )
        write_json(self.run_dir / "timing.json", timing)
        self.log(
            f"  زمان‌بندی: {len(timing['scenes'])} صحنه، "
            f"{timing['total_duration']:.2f} ثانیه ({timing['total_frames']} فریم)."
        )

    def _load_timing(self) -> dict:
        timing = read_json(self.run_dir / "timing.json", "timing.json")
        if not isinstance(timing, dict) or not isinstance(timing.get("scenes"), list):
            raise SarnakhError("فایل timing.json نامعتبر است.", "مرحلهٔ زمان‌بندی را دوباره اجرا کنید.")
        return timing

    # ----- visuals -----
    def _stage_visuals(self, force: bool) -> None:
        timing = self._load_timing()
        if len(timing["scenes"]) != len(self.script.scenes):
            raise SarnakhError(
                "تعداد صحنه‌های زمان‌بندی با script.json هم‌خوانی ندارد.",
                "مرحلهٔ زمان‌بندی را دوباره اجرا کنید.",
            )
        old = self._stage_scene_stamps("visuals")
        new_stamps: dict[str, str] = {}
        changed = 0
        style_hash = sha256_file(self.style.root / "style.yaml")
        total = len(self.script.scenes)
        visuals_dir = self.run_dir / "visuals"
        visuals_dir.mkdir(parents=True, exist_ok=True)

        for index, scene in enumerate(self.script.scenes, start=1):
            key = scene.key(index)
            scene_timing = timing["scenes"][index - 1]
            template_path = self.style.template_path(scene.template)
            template_hash = sha256_file(template_path)
            fingerprint = sha256_text(
                _canonical_json(
                    {
                        "v": STAGE_VERSION,
                        "template": scene.template,
                        "template_hash": template_hash,
                        "style_hash": style_hash,
                        "style": self.style.name,
                        "slots": scene.slots,
                        "duration": scene_timing["duration"],
                        "aspect": self.meta.aspect,
                        "scene_index": index,
                        "scene_total": total,
                    }
                )
            )
            html_path = visuals_dir / f"{key}.html"
            up_to_date = (
                not force and old.get(key) == fingerprint and html_path.is_file()
            )
            if not up_to_date:
                html = build_scene_html(
                    style=self.style,
                    template_name=scene.template,
                    slots=scene.slots,
                    duration=float(scene_timing["duration"]),
                    scene_index=index,
                    scene_total=total,
                    aspect=self.meta.aspect,
                )
                write_text(html_path, html)
                changed += 1
            new_stamps[key] = fingerprint
        self._set_stage_scenes("visuals", new_stamps)
        if changed:
            self.log(f"  قالب‌ها: {changed} صحنه آماده شد.")
        else:
            self.log("  قالب‌ها از قبل آماده‌اند؛ رد شد.")

    # ----- render -----
    def _stage_render(self, force: bool) -> None:
        timing = self._load_timing()
        old = self._stage_scene_stamps("render")
        new_stamps: dict[str, str] = {}
        jobs: list[dict] = []
        ffmpeg = find_ffmpeg()
        scenes_dir = self.run_dir / "scenes"
        scenes_dir.mkdir(parents=True, exist_ok=True)

        for scene_timing in timing["scenes"]:
            key = scene_timing["key"]
            html_path = self.run_dir / "visuals" / f"{key}.html"
            if not html_path.is_file():
                raise SarnakhError(
                    f"فایل قالب صحنه پیدا نشد: visuals/{key}.html",
                    "مرحلهٔ آماده‌سازی قالب‌ها را دوباره اجرا کنید.",
                )
            html_hash = sha256_file(html_path)
            out_path = scenes_dir / f"{key}.mp4"
            fingerprint = sha256_text(
                _canonical_json(
                    {
                        "v": STAGE_VERSION,
                        "html_hash": html_hash,
                        "frames": scene_timing["frames"],
                        "fps": self.meta.fps,
                        "width": self.meta.width,
                        "height": self.meta.height,
                        "crf": 18,
                        "preset": "medium",
                    }
                )
            )
            up_to_date = (
                not force
                and old.get(key) == fingerprint
                and out_path.is_file()
                and out_path.stat().st_size > 0
            )
            if not up_to_date:
                jobs.append(
                    {
                        "key": key,
                        "html": str(html_path),
                        "out": str(out_path),
                        "frames": int(scene_timing["frames"]),
                        "fps": int(self.meta.fps),
                        "width": int(self.meta.width),
                        "height": int(self.meta.height),
                        "ffmpeg": ffmpeg,
                    }
                )
            new_stamps[key] = fingerprint

        if jobs:
            self.log(
                f"  رندر: {len(jobs)} صحنه با {min(self.concurrency, len(jobs))} پردازندهٔ هم‌زمان…"
            )
            render_scenes(jobs, workers=self.concurrency)
        else:
            self.log("  ویدیوی صحنه‌ها از قبل آماده است؛ رد شد.")
        self._set_stage_scenes("render", new_stamps)

    # ----- assemble -----
    def _stage_assemble(self, force: bool) -> None:
        timing = self._load_timing()
        final_path = self.run_dir / "final.mp4"
        voice_wav = self.run_dir / "audio" / "voice_full.wav"
        all_video = self.run_dir / "scenes" / "all_video.mp4"
        sentence_files: list[dict] = []
        for scene in timing["scenes"]:
            for sentence in scene["sentences"]:
                path = self.run_dir / sentence["file"]
                if not path.is_file():
                    raise SarnakhError(
                        f"فایل صوتی پیدا نشد: {sentence['file']}",
                        "مرحلهٔ صدا را دوباره اجرا کنید.",
                    )
                sentence_files.append(
                    {
                        "file": sentence["file"],
                        "start": round(float(scene["start"]) + float(sentence["start"]), 6),
                        "sha": sha256_file(path),
                    }
                )
        scene_hashes: list[dict] = []
        for scene in timing["scenes"]:
            path = self.run_dir / "scenes" / f"{scene['key']}.mp4"
            if not path.is_file():
                raise SarnakhError(
                    f"ویدیوی صحنه پیدا نشد: scenes/{scene['key']}.mp4",
                    "مرحلهٔ رندر را دوباره اجرا کنید.",
                )
            scene_hashes.append({"key": scene["key"], "sha": sha256_file(path)})

        fingerprint = sha256_text(
            _canonical_json(
                {
                    "v": STAGE_VERSION,
                    "fps": timing["fps"],
                    "total_frames": timing["total_frames"],
                    "scenes": scene_hashes,
                    "sentences": sentence_files,
                    "loudnorm": "I=-16:TP=-1.5:LRA=11",
                }
            )
        )
        old = self.stamps.get("assemble")
        old_fp = old.get("fp") if isinstance(old, dict) else None
        up_to_date = (
            not force
            and old_fp == fingerprint
            and final_path.is_file()
            and final_path.stat().st_size > 0
            and voice_wav.is_file()
            and all_video.is_file()
        )
        if up_to_date:
            self.log("  مونتاژ نهایی از قبل آماده است؛ رد شد.")
            return
        write_voice_track(timing, self.run_dir, voice_wav)
        assemble_final(timing, self.run_dir, final_path)
        self.stamps["assemble"] = {"version": STAGE_VERSION, "fp": fingerprint}
        self._save_stamps()
        self.log(f"  مونتاژ نهایی: {final_path.name} ساخته شد.")
