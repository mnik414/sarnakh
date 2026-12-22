"""Persian normalization: letter variants, numbers to words, half-spaces."""

from sarnakh.normalize import integer_to_persian_words, normalize_persian, split_sentences


def test_arabic_variants_become_persian():
    assert normalize_persian("كتابي") == "کتابی"
    assert normalize_persian("علي") == "علی"


def test_persian_digits_to_words():
    assert normalize_persian("۱۲۳ نفر") == "صد و بیست و سه نفر"
    assert normalize_persian("۴۵٪ رشد") == "چهل و پنج درصد رشد"


def test_ascii_digits_and_grouping():
    assert normalize_persian("1,000 تومان") == "هزار تومان"
    assert normalize_persian("۱٬۲۰۰") == "هزار و دویست"
    assert normalize_persian("3.5 برابر") == "سه ممیز پنج برابر"


def test_integer_words():
    assert integer_to_persian_words(0) == "صفر"
    assert integer_to_persian_words(15) == "پانزده"
    assert integer_to_persian_words(21) == "بیست و یک"
    assert integer_to_persian_words(105) == "صد و پنج"
    assert integer_to_persian_words(1000) == "هزار"
    assert integer_to_persian_words(1234) == "هزار و دویست و سی و چهار"
    assert integer_to_persian_words(-7) == "منفی هفت"


def test_half_space_cleanup():
    assert normalize_persian("می \u200c روم") == "می\u200cروم"
    assert normalize_persian("خانه\u200c\u200cها") == "خانه\u200cها"
    assert normalize_persian("سلام\u00a0دنیا") == "سلام دنیا"


def test_tatweel_and_bidi_marks_removed():
    assert normalize_persian("سـلام\u200f") == "سلام"


def test_split_sentences():
    text = "سلام. چطوری؟ خوبم! باشد…"
    assert split_sentences(text) == ["سلام.", "چطوری؟", "خوبم!", "باشد…"]
    assert split_sentences("خط یک\nخط دو") == ["خط یک", "خط دو"]
    assert split_sentences("   ") == []
