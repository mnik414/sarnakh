"""Style folders: loading, validation, and adding a style without code changes."""

import pytest

from sarnakh.errors import SarnakhError
from sarnakh.styles import load_style


def test_explainer_loads():
    style = load_style("explainer")
    assert style.label == "توضیحی"
    assert "title" in style.available_templates()
    assert style.pacing["lead_in"] == pytest.approx(0.35)
    assert "--color-accent" in style.css_variables()
    assert style.script_tone


def test_unknown_style_lists_available():
    with pytest.raises(SarnakhError) as excinfo:
        load_style("nope")
    assert "explainer" in (excinfo.value.hint or "")


def test_invalid_style_name():
    with pytest.raises(SarnakhError):
        load_style("../evil")


def test_custom_style_folder_needs_no_code(tmp_path, monkeypatch):
    import sarnakh.styles as styles_mod

    root = tmp_path / "mystyle"
    (root / "templates").mkdir(parents=True)
    (root / "style.yaml").write_text(
        "label: سبک من\n"
        "colors:\n"
        "  background: '#101010'\n"
        "  text: '#ffffff'\n"
        "motion:\n"
        "  energy: 0.5\n"
        "pacing:\n"
        "  lead_in: 0.2\n"
        "script:\n"
        "  tone: 'آرام'\n",
        encoding="utf-8",
    )
    (root / "templates" / "title.html").write_text(
        "<html><head><!-- SARNAKH_HEAD --></head>"
        "<body><!-- SARNAKH_DATA --></body></html>",
        encoding="utf-8",
    )
    monkeypatch.setattr(styles_mod, "STYLES_DIR", tmp_path)
    style = load_style("mystyle")
    assert style.label == "سبک من"
    assert style.pacing["lead_in"] == pytest.approx(0.2)
    assert style.pacing["tail"] == pytest.approx(0.6)  # default kept
    assert style.template_path("title").is_file()


def test_bad_color_rejected(tmp_path, monkeypatch):
    import sarnakh.styles as styles_mod

    root = tmp_path / "badstyle"
    root.mkdir()
    (root / "style.yaml").write_text(
        "colors:\n  background: 'red; url(evil)'\n", encoding="utf-8"
    )
    monkeypatch.setattr(styles_mod, "STYLES_DIR", tmp_path)
    with pytest.raises(SarnakhError):
        load_style("badstyle")
