"""Every card string must be translated in every language, with its numbers intact."""
import json
from functools import lru_cache

import pytest

from scheme_recommender import display_strings
from security import SUPPORTED_LANGUAGES
from translate_records import LANGUAGES, numbers, valid
from conftest import ROOT

STRUCTURED = ROOT / "data" / "structured"
I18N = STRUCTURED / "i18n"


def _cases():
    for path in sorted(STRUCTURED.glob("*.json")):
        strings = display_strings(json.loads(path.read_text(encoding="utf-8")))
        for language in LANGUAGES:
            for index, text in enumerate(strings):
                yield pytest.param(path.stem, language, text, id=f"{path.stem}-{language}-{index}")


@lru_cache(maxsize=None)
def table(language):
    return json.loads((I18N / f"{language}.json").read_text(encoding="utf-8"))


def test_every_ui_language_except_english_is_translated():
    assert sorted(LANGUAGES) == sorted(set(SUPPORTED_LANGUAGES) - {"English"})
    assert len(LANGUAGES) == 9
    for language in LANGUAGES:
        assert table(language), f"{language}.json is empty"


@pytest.mark.parametrize("record_id, language, english", _cases())
def test_card_string_is_translated(record_id, language, english):
    translated = table(language).get(english)
    assert translated is not None, (
        f"{record_id}: no {language} translation for {english!r}. "
        f"Run `python backend/translate_records.py --only {language}`."
    )
    assert valid(english, translated), (
        f"{record_id}: {language} translation changes the numbers.\n"
        f"  English {numbers(english)}: {english!r}\n"
        f"  {language} {numbers(translated) if isinstance(translated, str) else None}: {translated!r}"
    )


@pytest.mark.parametrize("text, expected", [
    ("₹2,00,000", ["200000"]),
    ("₹200,000", ["200000"]),
    ("२,००,०००", ["200000"]),          # Devanagari
    ("৬০০০ টাকা", ["6000"]),           # Bengali
    ("௬௦௦௦", ["6000"]),                # Tamil
    ("౩ వాయిదాలు", ["3"]),             # Telugu
    ("૨૦૦૦", ["2000"]),                # Gujarati
    ("೧೨೫", ["125"]),                  # Kannada
    ("൫", ["5"]),                      # Malayalam
    ("੬੦", ["60"]),                    # Punjabi (Gurmukhi)
    ("₹1.20 lakh and ₹1.30 lakh", ["1.20", "1.30"]),
    ("ages 40–79", ["40", "79"]),
    ("In 2019, 3 instalments.", ["2019", "3"]),
    ("three years", []),               # spelled-out numbers are not digits
])
def test_numbers(text, expected):
    assert numbers(text) == sorted(expected)


@pytest.mark.parametrize("english, translated, ok", [
    ("₹6,000 a year", "साल में ₹६,०००", True),
    ("₹2,00,000", "₹200000", True),
    ("₹2,00,000", "₹2,00,00", False),
    ("₹2,00,000", "₹2 लाख", False),              # amounts must be kept as written
    ("₹2 crore", "₹2 करोड़", True),
    ("₹6,000 a year", "हर साल पैसे", False),      # number dropped
    ("pay a premium", "5% प्रीमियम", False),       # number invented
    ("2% in Kharif and 2% add-on", "2%", False),  # repeated numbers are counted
    ("1.5% for Rabi", "रबी के लिए 15%", False),
    ("three years", "3 साल", True),
    ("three years", "तीन साल", True),
    ("three years", "5 साल", False),
    ("Three instalments of ₹2,000", "₹2,000 की 3 किस्तें", True),
    ("Three instalments of ₹2,000", "तीन किस्तें", False),
    ("one-time registration", "1 बार पंजीकरण", True),
    ("anyone can apply", "1 आवेदन", False),       # "one" inside a word is not a number
    ("hello", "   ", False),
    ("hello", None, False),
    ("hello", ["नमस्ते"], False),
])
def test_valid(english, translated, ok):
    assert valid(english, translated) is ok


def test_valid_accepts_digits_for_spelled_numbers_above_twelve():
    assert valid("Work is given within fifteen days.", "15 दिन के भीतर काम मिलता है।")
    assert valid("Valid for twenty-five years.", "25 साल तक मान्य।")
    assert not valid("Valid for twenty-five years.", "26 साल तक मान्य।")
