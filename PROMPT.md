# Build "sarnakh": topic in, Persian narrated video out

You are building a portable, distributable tool. A user gives a topic or a short lead, and it produces a finished MP4 with a script, motion-graphic visuals, Persian voiceover, subtitles and optional music, with no manual steps.

```
sarnakh make "چرا آسمان آبی است؟" --style explainer --aspect 9:16 --length 45
```

## Rules

- Work in phases. After each phase, run it, verify the result, commit to git, and report briefly. Do not claim something works unless you ran it.
- Check current official docs before using a library API or choosing a version.
- Ask before anything destructive, before `sudo`, and before publishing anywhere.
- Never write API keys into code, logs or git.
- Dev machine: Ubuntu 24.04, 4 GB VRAM, runs hot, limited disk. Check free space first, keep the project off NTFS partitions, do not download local image/video models, and default render concurrency to 2.
- The finished tool must run on other people's Linux, Windows and macOS machines. No hardcoded paths, no dependency on this laptop, OpenCode or DeepSeek. Report which OSes you actually tested.

## Stack

- Python 3.11+, packaged with `uv` and `pyproject.toml`
- LLM: any OpenAI-compatible endpoint (`base_url`, `model`, `api_key`). Each user brings their own key.
- TTS behind a provider interface: `edge` (edge-tts, voices fa-IR-FaridNeural / fa-IR-DilaraNeural) and `piper` (offline, fa_IR voices)
- Visuals: HTML/CSS/SVG templates rendered with Playwright Chromium
- Encoding: FFmpeg (use the system one, otherwise fetch a static build)

## Pipeline

Each run gets its own folder. Every stage writes its output there, is skipped if up to date, and can be re-run alone. The user can edit `script.json` and re-render.

1. **Script**: LLM returns JSON validated with Pydantic: title, scenes[] with `narration` (spoken Persian), `template`, and that template's slots. On invalid output, retry with the error.
2. **Voice**: normalize Persian text (ی/ک, numbers to words, half-spaces), synthesize sentence by sentence.
3. **Timing**: measure the real audio durations. They define scene length and subtitle timing. Audio always drives video.
4. **Visuals**: fill templates with the slot data. The LLM supplies data only, never HTML or JavaScript.
5. **Render**: deterministic, frame by frame. Each template exposes `window.seek(seconds)`; step through at 30 fps and pipe frames to FFmpeg. No real-time screen recording.
6. **Assemble**: join scenes, add voice and optional music (ducked under speech, from a user-provided folder), normalize loudness. Output `final.mp4`.
7. **QA**: check for text overflow, missing fonts, audio/video length mismatch and silent audio. Shrink text or re-run the failed scene, then write `report.json`.

## Styles

A style is a folder: `style.yaml` (colors, motion, pacing, script tone) plus templates. Ship three: `explainer`, `promo`, `story`. `--style auto` lets the LLM pick. Each needs title, bullet, big-number, comparison, quote and outro scenes, in both 9:16 and 16:9. Adding a style must require no code changes.

All text is RTL, set in Vazirmatn (bundle it with its OFL license; never fall back silently). Subtitles are drawn in the HTML.

## Interface

- CLI: `setup` (wizard: endpoint, key, voice; downloads Chromium and voice models), `doctor` (checks everything and says how to fix it), `make`, `render <run>`, `ui`
- `ui`: a simple Persian RTL web page bound to 127.0.0.1 only: topic box, style, aspect, length, voice, progress, preview, download, script editing
- All error messages the end user sees are clear and in Persian

## Distribution

- `install.sh` and `install.ps1` for one-command install, plus an optional Dockerfile
- Persian `README.md` for non-programmers, `.env.example`, two sample topics with their output
- License the project GPL-3.0 (current Piper is GPL-3.0). Download voice models at setup instead of bundling them.
- `THIRD_PARTY.md`: license of every dependency, font and voice model, read from its official page. Flag anything that limits commercial use.
- Note in the README that edge-tts is an unofficial online service that may break and has no clear commercial-use rights. `piper` is the fallback.
- Headless browser has network access disabled; all LLM text is escaped.
- CI (GitHub Actions) that installs and runs a test render on Linux, Windows and macOS. Prepare it, but do not push without approval.

## Phases

1. One hardcoded `script.json`, one template, piper or edge voice, correct MP4. Stop and show me the video.
2. LLM script generation, validation, resume
3. Three styles, subtitles, music, QA
4. Setup, doctor, web UI
5. Packaging, docs, licenses, clean-machine install test

Tests use a fake LLM and fake TTS so they run without keys or internet.

**Done means:** on a clean machine, a person follows the README, runs one install command and `setup`, types a topic and gets a correct Persian video.
