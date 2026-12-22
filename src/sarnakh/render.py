"""Deterministic frame-by-frame rendering with Playwright Chromium + FFmpeg."""

from __future__ import annotations

import multiprocessing
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .errors import SarnakhError

BROWSER_ARGS = [
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-default-apps",
    "--no-first-run",
    "--force-color-profile=srgb",
    "--font-render-hinting=none",
    "--hide-scrollbars",
    "--mute-audio",
    "--disable-dev-shm-usage",
]

NO_ANIMATION_CSS = (
    "*{animation:none!important;transition:none!important;caret-color:transparent!important;}"
)


def _render_scene(job: dict) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover - packaging error
        raise SarnakhError(
            "کتابخانهٔ Playwright نصب نیست.",
            "نصب برنامه را دوباره انجام دهید.",
        ) from exc

    html_path = Path(job["html"])
    out_path = Path(job["out"])
    tmp_path = out_path.with_name(out_path.stem + ".tmp.mp4")
    fps = int(job["fps"])
    frames = int(job["frames"])
    width = int(job["width"])
    height = int(job["height"])
    ffmpeg = str(job["ffmpeg"])

    try:
        html = html_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SarnakhError(f"خواندن قالب صحنه ممکن نشد: {html_path.name}") from exc

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path.unlink(missing_ok=True)
    page_errors: list[str] = []

    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True, args=BROWSER_ARGS)
            except Exception as exc:
                raise SarnakhError(
                    "اجرای مرورگر Chromium ممکن نشد.",
                    "با دستور «uv run playwright install chromium» مرورگر را نصب کنید. "
                    f"(جزئیات فنی: {exc})",
                ) from exc
            try:
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=1,
                    locale="fa-IR",
                    timezone_id="UTC",
                    color_scheme="dark",
                    offline=True,
                )
                context.route(
                    "**/*",
                    lambda route: route.abort()
                    if route.request.url.startswith(("http://", "https://"))
                    else route.continue_(),
                )
                page = context.new_page()
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                page.set_content(html, wait_until="load")
                page.add_style_tag(content=NO_ANIMATION_CSS)
                page.evaluate("document.fonts.ready.then(() => true)")
                font_ready = page.evaluate("document.fonts.check('16px Vazirmatn')")
                if not font_ready:
                    raise SarnakhError(
                        "فونت وزیرمتن در مرورگر بارگذاری نشد.",
                        "نصب برنامه را بررسی کنید؛ فونت باید همراه برنامه باشد.",
                    )
                has_seek = page.evaluate("typeof window.seek === 'function'")
                if not has_seek:
                    raise SarnakhError(
                        "قالب صحنه تابع window.seek را تعریف نکرده است.",
                        "قالب‌ها باید window.seek(seconds) را پیاده‌سازی کنند.",
                    )

                command = [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "image2pipe",
                    "-framerate",
                    str(fps),
                    "-vcodec",
                    "png",
                    "-i",
                    "-",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    "-r",
                    str(fps),
                    "-movflags",
                    "+faststart",
                    str(tmp_path),
                ]
                proc = subprocess.Popen(
                    command,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
                stderr_text = ""
                try:
                    assert proc.stdin is not None
                    for frame_index in range(frames):
                        timestamp = frame_index / fps
                        page.evaluate("(t) => { window.seek(t); }", timestamp)
                        png = page.screenshot(type="png")
                        proc.stdin.write(png)
                    proc.stdin.close()
                    stderr_bytes = proc.stderr.read() if proc.stderr else b""
                    stderr_text = stderr_bytes.decode("utf-8", errors="replace")
                    returncode = proc.wait()
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
                if page_errors:
                    raise SarnakhError(
                        f"خطای جاوااسکریپت در قالب صحنه: {page_errors[0]}"
                    )
                if returncode != 0:
                    tail = "\n".join(stderr_text.strip().splitlines()[-8:])
                    raise SarnakhError(
                        "ساخت ویدیوی صحنه با ffmpeg ممکن نشد.",
                        f"جزئیات فنی: {tail}" if tail else None,
                    )
            finally:
                browser.close()
        tmp_path.replace(out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _render_scene_job(job: dict) -> dict:
    try:
        _render_scene(job)
        return {"ok": True, "out": job["out"]}
    except SarnakhError as exc:
        return {"ok": False, "error": exc.message, "hint": exc.hint}
    except Exception as exc:  # noqa: BLE001 - worker boundary: report any crash as a Persian error
        return {"ok": False, "error": f"رندر صحنه با خطای غیرمنتظره متوقف شد: {exc}"}


def render_scenes(jobs: list[dict], *, workers: int) -> None:
    """Render scene jobs, using at most ``workers`` processes (default config 2)."""
    if not jobs:
        return
    workers = max(1, min(workers, len(jobs)))
    if workers == 1:
        for job in jobs:
            result = _render_scene_job(job)
            if not result["ok"]:
                raise SarnakhError(result["error"], result.get("hint"))
        return
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context) as executor:
        futures = [executor.submit(_render_scene_job, job) for job in jobs]
        for future in futures:
            result = future.result()
            if not result["ok"]:
                raise SarnakhError(result["error"], result.get("hint"))
