"""Audio-driven timing: real WAV durations define scene lengths."""

import pytest

from sarnakh.errors import SarnakhError
from sarnakh.timing import audio_duration, build_timing
from tests.fakes import write_tone_wav


def test_audio_duration_matches_written_wav(tmp_path):
    path = write_tone_wav(tmp_path / "a.wav", 1.5)
    assert audio_duration(path) == pytest.approx(1.5, abs=1e-3)


def test_audio_duration_missing_file(tmp_path):
    with pytest.raises(SarnakhError):
        audio_duration(tmp_path / "missing.wav")


def test_build_timing_audio_drives_video(tmp_path):
    write_tone_wav(tmp_path / "voice" / "s1.wav", 1.0)
    write_tone_wav(tmp_path / "voice" / "s2.wav", 0.5)
    manifest = {
        "scenes": [
            {
                "index": 1,
                "key": "scene_001",
                "sentences": [
                    {"index": 1, "text": "الف", "file": "voice/s1.wav"},
                    {"index": 2, "text": "ب", "file": "voice/s2.wav"},
                ],
            }
        ]
    }
    pace = {"lead_in": 0.35, "tail": 0.6, "sentence_gap": 0.22}
    timing = build_timing(fps=30, pace=pace, manifest=manifest, run_root=tmp_path)

    scene = timing["scenes"][0]
    # lead_in + 1.0 + gap + 0.5 + tail = 2.67s -> 80 frames at 30fps
    assert scene["frames"] == 80
    assert scene["duration"] == pytest.approx(80 / 30, abs=1e-6)
    assert scene["sentences"][0]["start"] == pytest.approx(0.35, abs=1e-6)
    assert scene["sentences"][1]["start"] == pytest.approx(0.35 + 1.0 + 0.22, abs=1e-3)
    assert timing["total_frames"] == 80
    assert timing["total_duration"] == pytest.approx(80 / 30, abs=1e-6)


def test_build_timing_rejects_empty_scene(tmp_path):
    manifest = {"scenes": [{"index": 1, "key": "scene_001", "sentences": []}]}
    with pytest.raises(SarnakhError):
        build_timing(
            fps=30,
            pace={"lead_in": 0.3, "tail": 0.5, "sentence_gap": 0.2},
            manifest=manifest,
            run_root=tmp_path,
        )
