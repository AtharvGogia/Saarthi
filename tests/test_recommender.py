import json
import re

import pytest

from scheme_recommender import _TRANSLATABLE_FIELDS, _build_card, recommend_schemes
from translate_records import numbers, valid
from conftest import ROOT

FARMER = {"occupation": "farmer", "income": 100_000, "land_size": 5, "age": 40}
LANDLESS_FARMER = {**FARMER, "land_size": 0}
LABOURER = {"occupation": "labour", "income": 100_000, "age": 30}
MSME_WOMAN = {"occupation": "msme", "income": 300_000, "age": 30, "gender": "female"}
FISHER = {"occupation": "fisher", "income": 100_000, "age": 30}
STUDENT = {"occupation": "student", "income": 100_000, "age": 19}
OLD_BPL_WOMAN = {"occupation": "other", "income": 30_000, "age": 65, "gender": "female", "bpl": True}
PROFILES = [FARMER, LANDLESS_FARMER, LABOURER, MSME_WOMAN, FISHER, STUDENT, OLD_BPL_WOMAN, {}]
PROFILE_IDS = ["farmer", "landless", "labour", "msme_woman", "fisher", "student", "old_bpl_woman", "empty"]

RECORD_PATHS = sorted((ROOT / "data" / "structured").glob("*.json"))


def ids(cards, match=None):
    return {c["id"] for c in cards if match is None or c["match"] == match}


def test_farmer_with_land_gets_pm_kisan_as_strong_match():
    assert "pm_kisan" in ids(recommend_schemes(FARMER), "strong")


def test_landless_farmer_does_not_get_pm_kisan():
    cards = recommend_schemes(LANDLESS_FARMER)
    assert cards, "a landless farmer should still match other schemes"
    assert "pm_kisan" not in ids(cards)


def test_labourer_is_offered_esic():
    assert "esic" in ids(recommend_schemes(LABOURER), "strong")


def test_labourer_above_esic_wage_ceiling_is_not_offered_esic():
    assert "esic" not in ids(recommend_schemes({**LABOURER, "income": 300_001}))


def test_woman_in_msme_gets_business_schemes():
    assert {"mudra", "stand_up_india", "startup_india"} <= ids(recommend_schemes(MSME_WOMAN), "strong")


def test_fisher_gets_kcc():
    assert "kcc" in ids(recommend_schemes(FISHER), "strong")


def test_women_only_schemes_are_hidden_from_men():
    cards = recommend_schemes({**OLD_BPL_WOMAN, "gender": "male"})
    assert not {"widow_pension", "ujjwala", "bima_sakhi"} & ids(cards)


def test_bpl_false_removes_bpl_only_schemes():
    assert "ignoaps" in ids(recommend_schemes(OLD_BPL_WOMAN))
    assert "ignoaps" not in ids(recommend_schemes({**OLD_BPL_WOMAN, "bpl": False}))


def test_profile_text_is_case_and_space_insensitive():
    messy = {**FARMER, "occupation": "  FARMER "}
    assert ids(recommend_schemes(messy)) == ids(recommend_schemes(FARMER))


@pytest.mark.parametrize("profile", PROFILES, ids=PROFILE_IDS)
def test_strong_matches_come_before_possible_ones(profile):
    matches = [c["match"] for c in recommend_schemes(profile)]
    assert set(matches) <= {"strong", "possible"}
    assert matches == sorted(matches, key=lambda m: m != "strong")


def assert_citations(card):
    assert card["citations"], f"{card['id']} has no citations"
    for citation in card["citations"]:
        assert citation["field"] and citation["doc"] and citation["quote"], (card["id"], citation)
        assert "page" in citation, (card["id"], citation)


@pytest.mark.parametrize("profile", PROFILES, ids=PROFILE_IDS)
def test_every_recommended_card_has_citations(profile):
    cards = recommend_schemes(profile)
    assert cards
    for card in cards:
        assert_citations(card)


@pytest.mark.parametrize("path", RECORD_PATHS, ids=lambda p: p.stem)
def test_card_of_every_record_has_citations(path):
    """Covers records no test profile happens to match, including new ones."""
    record = json.loads(path.read_text(encoding="utf-8"))
    assert_citations(_build_card(record, {}, 0))


def pm_kisan(cards):
    return next(c for c in cards if c["id"] == "pm_kisan")


@pytest.mark.parametrize("language, script", [
    ("Hindi", r"[ऀ-ॿ]"),
    ("Tamil", r"[஀-௿]"),
])
def test_translated_output_keeps_numbers(language, script):
    english = recommend_schemes(FARMER)
    translated = recommend_schemes(FARMER, language)
    assert [c["id"] for c in translated] == [c["id"] for c in english]
    assert [c["match"] for c in translated] == [c["match"] for c in english]

    benefit = pm_kisan(translated)["benefit"]
    assert benefit != pm_kisan(english)["benefit"]
    assert re.search(script, benefit)
    assert "6000" in numbers(benefit)

    for en, tr in zip(english, translated):
        assert tr["citations"] == en["citations"], "quotes stay in the source language"
        for field in _TRANSLATABLE_FIELDS:
            if not en.get(field):
                continue
            pairs = zip(en[field], tr[field]) if isinstance(en[field], list) else [(en[field], tr[field])]
            for source, target in pairs:
                assert valid(source, target), f"{en['id']}.{field}: {source!r} -> {target!r}"


def test_translating_does_not_change_later_english_output():
    before = recommend_schemes(FARMER)
    recommend_schemes(FARMER, "Hindi")
    assert recommend_schemes(FARMER) == before


@pytest.mark.parametrize("language", ["Klingon", "", "french"])
def test_unknown_language_falls_back_to_english(language):
    assert recommend_schemes(FARMER, language) == recommend_schemes(FARMER, "English")
