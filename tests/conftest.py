from __future__ import annotations

import json

import pytest

SCRIPT = {
    "title": "چرا آسمان آبی است؟",
    "scenes": [
        {
            "template": "title",
            "narration": "تا حالا به آسمان نگاه کرده‌ای؟",
            "slots": {
                "kicker": "یک پرسش ساده",
                "title": "چرا آسمان آبی است؟",
                "subtitle": "راز رنگ آسمان",
            },
        },
        {
            "template": "title",
            "narration": "نور خورشید در هوا پراکنده می‌شود.",
            "slots": {
                "kicker": "راز اصلی",
                "title": "پراکندگی نور",
                "subtitle": "نور خورشید در هوا پراکنده می‌شود",
            },
        },
    ],
}

META = {
    "topic": "چرا آسمان آبی است؟",
    "style": "explainer",
    "aspect": "9:16",
    "voice": {"provider": "piper", "name": "fa_IR-amir-medium", "rate": 1.0},
    "fps": 30,
    "concurrency": 2,
}


@pytest.fixture
def run_dir(tmp_path):
    (tmp_path / "script.json").write_text(
        json.dumps(SCRIPT, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (tmp_path / "meta.json").write_text(
        json.dumps(META, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return tmp_path
