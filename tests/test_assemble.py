"""Voice-track mixing and final assembly."""

import shutil
import wave

import numpy as np
import pytest

from sarnakh.assemble import assemble_final, write_voice_track
from tests.fakes import write_tone_wav

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _timing_one_scene():
    return {
        "fps": 30,
        "total_frames": 60,  # 2.0s
        "total_duration": 2.0,
        "scenes": [
            {
                "index": 1,
                "key": "scene_001",
                "start": 0.0,
                "duration": 2.0,
                "frames": 60,
                "sentences": [
                    {"index": 1, "text": "الف", "file": "voice/a.wav", "start": 0.35},
                    {"index": 2, "text": "ب", "file": "voice/b.wav", "start": 1.0},
                ],
            }
        ],
    }


def test_voice_track_places_sentences_and_pads(tmp_path):
    write_tone_wav(tmp_path / "voice" / "a.wav", 0.4)
    write_tone_wav(tmp_path / "voice" / "b.wav", 0.3)
    out = tmp_path / "audio" / "voice_full.wav"
    write_voice_track(_timing_one_scene(), tmp_path, out)

    with wave.open(str(out), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        rate = wav_file.getframerate()
        frames = wav_file.readframes(wav_file.getnframes())
    data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    assert len(data) == 2 * rate  # padded to full video length

    def energy(start, end):
        return float(np.sqrt(np.mean(data[int(start * rate) : int(end * rate)] ** 2)))

    assert energy(0.36, 0.70) > 0.05  # sentence A audible at its offset
    assert energy(1.01, 1.25) > 0.05  # sentence B audible at its offset
    assert energy(0.0, 0.30) < 1e-4  # lead-in silence
    assert energy(1.4, 1.9) < 1e-4  # tail silence


@pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg not installed")
def test_assemble_final_muxes_audio_and_video(tmp_path):
    import json
    import subprocess

    from sarnakh.ffmpeg_util import run_ffmpeg

    scenes = tmp_path / "scenes"
    scenes.mkdir()
    # Two tiny scene videos, 30 frames each at 30fps.
    for key in ("scene_001", "scene_002"):
        run_ffmpeg(
            [
                "-f", "lavfi", "-i", "color=c=blue:size=64x64:rate=30:duration=1",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-t", "1", f"{key}.mp4",
            ],
            cwd=scenes,
        )
    write_tone_wav(tmp_path / "voice" / "a.wav", 0.4)
    write_tone_wav(tmp_path / "voice" / "b.wav", 0.3)
    timing = {
        "fps": 30,
        "total_frames": 60,  # 2.0s
        "total_duration": 2.0,
        "scenes": [
            {
                "index": 1, "key": "scene_001", "start": 0.0,
                "duration": 1.0, "frames": 30,
                "sentences": [{"index": 1, "text": "الف", "file": "voice/a.wav", "start": 0.35}],
            },
            {
                "index": 2, "key": "scene_002", "start": 1.0,
                "duration": 1.0, "frames": 30,
                "sentences": [{"index": 1, "text": "ب", "file": "voice/b.wav", "start": 0.35}],
            },
        ],
    }

    write_voice_track(timing, tmp_path, tmp_path / "audio" / "voice_full.wav")
    final = tmp_path / "final.mp4"
    assemble_final(timing, tmp_path, final)
    assert final.is_file() and final.stat().st_size > 0

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,codec_name:format=duration",
            "-of", "json", str(final),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout)
    kinds = {s["codec_type"] for s in info["streams"]}
    assert kinds == {"video", "audio"}
    assert float(info["format"]["duration"]) == pytest.approx(2.0, abs=0.15)
