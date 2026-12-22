"""Pydantic validation of script.json and meta.json."""

import json

import pytest
from pydantic import ValidationError

from sarnakh.errors import SarnakhError
from sarnakh.models import RunMeta, Script, load_meta, load_script


def test_valid_script():
    script = Script.model_validate(
        {
            "title": "عنوان",
            "scenes": [{"template": "title", "narration": "سلام.", "slots": {"title": "تیتر"}}],
        }
    )
    assert script.scenes[0].key(1) == "scene_001"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d.update(scenes=[]),
        lambda d: d.update(title="  "),
        lambda d: d["scenes"][0].update(narration=""),
        lambda d: d["scenes"][0].update(template="Title!"),
        lambda d: d["scenes"][0].update(slots={"bad key": "x"}),
        lambda d: d["scenes"][0].update(slots={"title": True}),
        lambda d: d["scenes"][0].update(slots={"title": ["x"]}),
        lambda d: d["scenes"][0].update(extra_field=1),
        lambda d: d.update(unknown=1),
    ],
)
def test_invalid_script(mutation):
    data = {
        "title": "عنوان",
        "scenes": [{"template": "title", "narration": "سلام.", "slots": {}}],
    }
    mutation(data)
    with pytest.raises(ValidationError):
        Script.model_validate(data)


def test_load_script_persian_error(tmp_path):
    path = tmp_path / "script.json"
    path.write_text(json.dumps({"title": "", "scenes": []}), encoding="utf-8")
    with pytest.raises(SarnakhError) as excinfo:
        load_script(path)
    assert "نامعتبر" in excinfo.value.message


def test_load_script_missing(tmp_path):
    with pytest.raises(SarnakhError):
        load_script(tmp_path / "script.json")


def test_meta_defaults_and_dimensions():
    meta = RunMeta.model_validate({})
    assert meta.width == 1080 and meta.height == 1920
    assert meta.fps == 30
    assert meta.concurrency == 2
    assert meta.voice.provider == "piper"
    wide = RunMeta.model_validate({"aspect": "16:9"})
    assert wide.width == 1920 and wide.height == 1080


def test_load_meta_rejects_bad_aspect(tmp_path):
    path = tmp_path / "meta.json"
    path.write_text(json.dumps({"aspect": "4:3"}), encoding="utf-8")
    with pytest.raises(SarnakhError):
        load_meta(path)
