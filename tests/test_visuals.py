"""Template filling: escaping, fonts, offline-safe HTML."""

import pytest

from sarnakh.errors import SarnakhError
from sarnakh.styles import load_style
from sarnakh.visuals import build_scene_html


def _html(slots=None, template="title"):
    return build_scene_html(
        style=load_style("explainer"),
        template_name=template,
        slots=slots if slots is not None else {"title": "عنوان", "kicker": "شروع", "subtitle": "زیرنویس"},
        duration=4.0,
        scene_index=1,
        scene_total=3,
        aspect="9:16",
    )


def test_markers_replaced_and_font_embedded():
    html = _html()
    assert "<!-- SARNAKH_HEAD -->" not in html
    assert "<!-- SARNAKH_DATA -->" not in html
    assert "data:font/woff2;base64," in html
    assert "Content-Security-Policy" in html
    assert "default-src 'none'" in html


def test_slot_text_is_escaped():
    evil = '</script><script>alert("x")</script>&<b>'
    html = _html({"title": evil})
    # The raw payload must not contain a closing script tag or raw angle brackets.
    data_start = html.index('id="sarnakh-data"')
    data_end = html.index("</script>", data_start)
    payload = html[data_start:data_end]
    assert "</script>" not in payload
    assert "<b>" not in payload
    assert "\\u003c" in payload
    assert "\\u0026" in payload


def test_duration_and_scene_info_in_payload():
    html = _html()
    assert '"duration":4.0' in html
    assert '"sceneTotal":3' in html
    assert '"sceneIndex":0' in html


def test_unknown_template_raises():
    with pytest.raises(SarnakhError):
        _html(template="does_not_exist")
