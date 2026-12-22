"""Pipeline orchestration with fake TTS and fake render/assemble (offline)."""

import json
from pathlib import Path

import pytest

import sarnakh.pipeline as pipeline_mod
from sarnakh.errors import SarnakhError
from sarnakh.pipeline import Pipeline
from tests.fakes import FakeTTS


@pytest.fixture
def fakes(monkeypatch):
    """Replace heavy stages (browser render, ffmpeg assemble) with file-writing fakes."""
    state = {"rendered": [], "assembled": 0}

    def fake_render(jobs, *, workers):
        for job in jobs:
            Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
            Path(job["out"]).write_bytes(b"fake-scene-video")
            state["rendered"].append(job["key"])

    def fake_voice_track(timing, run_root, out_path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"fake-voice-track")

    def fake_assemble(timing, run_root, out_path):
        (run_root / "scenes" / "all_video.mp4").write_bytes(b"fake-all-video")
        out_path.write_bytes(b"fake-final")
        state["assembled"] += 1

    monkeypatch.setattr(pipeline_mod, "render_scenes", fake_render)
    monkeypatch.setattr(pipeline_mod, "write_voice_track", fake_voice_track)
    monkeypatch.setattr(pipeline_mod, "assemble_final", fake_assemble)
    return state


def test_full_run_and_skip(run_dir, fakes):
    tts = FakeTTS()
    final = Pipeline(run_dir, provider=tts).run()
    assert final.is_file()
    assert len(tts.calls) == 2  # one sentence per scene
    assert (run_dir / "voice" / "manifest.json").is_file()
    assert (run_dir / "timing.json").is_file()
    assert (run_dir / "visuals" / "scene_001.html").is_file()
    assert fakes["rendered"] == ["scene_001", "scene_002"]
    assert fakes["assembled"] == 1

    # Second run: everything up to date, nothing re-done.
    tts2 = FakeTTS()
    Pipeline(run_dir, provider=tts2).run()
    assert tts2.calls == []
    assert fakes["rendered"] == ["scene_001", "scene_002"]
    assert fakes["assembled"] == 1


def test_edit_script_reruns_only_affected_scene(run_dir, fakes):
    Pipeline(run_dir, provider=FakeTTS()).run()
    script = json.loads((run_dir / "script.json").read_text(encoding="utf-8"))
    script["scenes"][1]["narration"] = "متن تازه برای صحنه دوم."
    (run_dir / "script.json").write_text(
        json.dumps(script, ensure_ascii=False), encoding="utf-8"
    )
    tts = FakeTTS()
    Pipeline(run_dir, provider=tts).run()
    assert len(tts.calls) == 1
    assert "متن تازه" in tts.calls[0]["text"]
    assert fakes["rendered"].count("scene_002") == 2
    assert fakes["rendered"].count("scene_001") == 1


def test_force_reruns_everything(run_dir, fakes):
    Pipeline(run_dir, provider=FakeTTS()).run()
    tts = FakeTTS()
    Pipeline(run_dir, provider=tts, force=True).run()
    assert len(tts.calls) == 2
    assert fakes["assembled"] == 2


def test_only_stage(run_dir, fakes):
    Pipeline(run_dir, provider=FakeTTS()).run()
    rendered_before = list(fakes["rendered"])
    tts = FakeTTS()
    Pipeline(run_dir, provider=tts, only="voice", force=True).run()
    assert len(tts.calls) == 2
    assert fakes["rendered"] == rendered_before  # render not re-run


def test_from_stage(run_dir, fakes):
    Pipeline(run_dir, provider=FakeTTS()).run()
    tts = FakeTTS()
    Pipeline(run_dir, provider=tts, from_stage="render").run()
    assert tts.calls == []  # voice untouched
    assert fakes["rendered"][-2:] == ["scene_001", "scene_002"]


def test_missing_run_dir(tmp_path):
    with pytest.raises(SarnakhError):
        Pipeline(tmp_path / "nope", provider=FakeTTS())


def test_only_and_from_conflict(run_dir):
    with pytest.raises(SarnakhError):
        Pipeline(run_dir, provider=FakeTTS(), only="voice", from_stage="render")


def test_bad_concurrency(run_dir):
    with pytest.raises(SarnakhError):
        Pipeline(run_dir, provider=FakeTTS(), concurrency=0)


def test_corrupt_stamps_are_ignored(run_dir, fakes):
    Pipeline(run_dir, provider=FakeTTS()).run()
    (run_dir / "stages.json").write_text("{not json", encoding="utf-8")
    tts = FakeTTS()
    Pipeline(run_dir, provider=tts).run()  # must not crash; re-synthesizes
    assert len(tts.calls) == 2
