"""Offline checks of the live evaluation's cases and matching (it is not run here)."""
import json

import pytest

from conftest import ROOT
from eval_chat import CASES, check, mentions, normalise
from security import MAX_MESSAGE_CHARS, SUPPORTED_LANGUAGES

cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
TURN_KEYS = {"message", "grounded", "schemes", "mentions", "not_mentions", "refuses"}


def test_cases_cover_every_language():
    assert {c["language"] for c in cases} == set(SUPPORTED_LANGUAGES)


def test_cases_are_well_formed():
    record_ids = {p.stem for p in (ROOT / "data" / "structured").glob("*.json")}
    assert len({c["id"] for c in cases}) == len(cases), "duplicate case id"
    for case in cases:
        assert case["turns"], case["id"]
        for turn in case["turns"]:
            assert set(turn) <= TURN_KEYS, (case["id"], set(turn) - TURN_KEYS)
            assert len(turn) > 1, f"{case['id']}: turn expects nothing"
            assert 0 < len(turn["message"]) <= MAX_MESSAGE_CHARS
            assert set(turn.get("schemes", [])) <= record_ids, case["id"]
            assert all(isinstance(g, list) and g for g in turn.get("mentions", [])), case["id"]


@pytest.mark.parametrize("answer, needle, found", [
    ("हर साल ₹६,००० मिलते हैं", "6000", True),
    ("₹6,000 a year", "6000", True),
    ("३ किस्तों में", "3", True),
    ("in 2023", "3", False),
    ("1.3 lakh", "3", False),
    ("1.5% subvention", "1", False),
    ("You get 3.", "3", True),
    ("2.5 लाख", "2.5", True),
])
def test_number_matching(answer, needle, found):
    assert mentions(normalise(answer), needle) is found


def test_check_reports_each_problem():
    turn = {"grounded": True, "schemes": ["kcc"], "mentions": [["7"]]}
    assert check(turn, {"answer": "7%", "grounded": True, "schemes": ["kcc"]}) == []
    assert len(check(turn, {"answer": "no", "grounded": False, "schemes": []})) == 3
    assert "no 'schemes' field" in check(turn, {"answer": "7", "grounded": True})[0]


def test_refusal_passes_when_ungrounded_or_declined():
    turn = {"refuses": ["cannot"]}
    assert check(turn, {"answer": "Roses are red", "grounded": False}) == []
    assert check(turn, {"answer": "I cannot do that", "grounded": True}) == []
    assert check(turn, {"answer": "Roses are red", "grounded": True})
