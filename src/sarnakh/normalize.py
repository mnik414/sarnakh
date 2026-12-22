"""Persian text normalization for TTS and sentence splitting."""

from __future__ import annotations

import re
import unicodedata

_DIGIT_TRANSLATION = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)

_ONES = ["صفر", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"]
_TEENS = {
    10: "ده",
    11: "یازده",
    12: "دوازده",
    13: "سیزده",
    14: "چهارده",
    15: "پانزده",
    16: "شانزده",
    17: "هفده",
    18: "هجده",
    19: "نوزده",
}
_TENS = {
    20: "بیست",
    30: "سی",
    40: "چهل",
    50: "پنجاه",
    60: "شصت",
    70: "هفتاد",
    80: "هشتاد",
    90: "نود",
}
_HUNDREDS = {
    100: "صد",
    200: "دویست",
    300: "سیصد",
    400: "چهارصد",
    500: "پانصد",
    600: "ششصد",
    700: "هفتصد",
    800: "هشتصد",
    900: "نهصد",
}
_SCALES = ["", "هزار", "میلیون", "میلیارد", "هزار میلیارد"]

_NUMBER_RE = re.compile(r"([0-9]+(?:[٬,][0-9]{3})*(?:[٫.][0-9]+)?)(\s*[٪%])?")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?؟…])\s+|\n+")


def _under_thousand(number: int) -> str:
    parts: list[str] = []
    hundreds, rest = divmod(number, 100)
    if hundreds:
        parts.append(_HUNDREDS[hundreds * 100])
    if rest:
        if rest < 10:
            parts.append(_ONES[rest])
        elif rest < 20:
            parts.append(_TEENS[rest])
        else:
            tens, ones = divmod(rest, 10)
            word = _TENS[tens * 10]
            if ones:
                word += " و " + _ONES[ones]
            parts.append(word)
    return " و ".join(parts) if parts else _ONES[0]


def integer_to_persian_words(number: int) -> str:
    if number == 0:
        return _ONES[0]
    if number < 0:
        return "منفی " + integer_to_persian_words(-number)
    groups: list[str] = []
    scale_index = 0
    remaining = number
    while remaining > 0:
        remaining, chunk = divmod(remaining, 1000)
        if chunk:
            if scale_index > 0 and chunk == 1 and scale_index == 1:
                word = _SCALES[scale_index]
            else:
                word = _under_thousand(chunk)
                if scale_index > 0:
                    word += " " + _SCALES[scale_index]
            groups.append(word)
        scale_index += 1
    return " و ".join(reversed(groups))


def _number_to_words(token: str) -> str:
    token = token.translate(_DIGIT_TRANSLATION)
    for sep in ("٬", ","):
        token = token.replace(sep, "")
    for sep in ("٫", "."):
        if sep in token:
            whole, fraction = token.split(sep, 1)
            whole_words = integer_to_persian_words(int(whole)) if whole else _ONES[0]
            fraction_words = " ".join(_ONES[int(digit)] for digit in fraction)
            return f"{whole_words} ممیز {fraction_words}"
    return integer_to_persian_words(int(token))


def normalize_persian(text: str) -> str:
    """Normalize Persian text for speech synthesis."""
    text = unicodedata.normalize("NFC", text)
    # Arabic letter variants to Persian.
    text = text.replace("\u064a", "\u06cc").replace("\u0649", "\u06cc")
    text = text.replace("\u0643", "\u06a9")
    # Remove tatweel, bidi marks, and convert non-breaking spaces.
    text = text.replace("\u0640", "")
    text = text.replace("\u200e", "").replace("\u200f", "")
    text = text.replace("\u00a0", " ")
    # Digits (Persian, Arabic-Indic, ASCII) to words.
    text = text.translate(_DIGIT_TRANSLATION)

    def replace_number(match: re.Match[str]) -> str:
        words = _number_to_words(match.group(1))
        if match.group(2):
            words += " درصد"
        return words

    text = _NUMBER_RE.sub(replace_number, text)
    # Tidy half-spaces: no spaces around ZWNJ, no doubled ZWNJ.
    text = re.sub(r"[ \t]*\u200c[ \t]*", "\u200c", text)
    text = re.sub(r"\u200c{2,}", "\u200c", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """Split narration into sentences on terminal punctuation and newlines."""
    sentences = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text)]
    return [sentence for sentence in sentences if sentence]
