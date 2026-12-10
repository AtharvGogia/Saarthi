"""Match profiles against verified scheme records.

Display text is translated offline by translate_records.py into
data/structured/i18n/<Language>.json (English text -> translation, number-checked).
At request time cards are translated by lookup only; anything missing stays English.
"""

from __future__ import annotations

import json
from operator import contains, ge, le
from pathlib import Path


_RECORD_DIR = Path(__file__).resolve().parents[1] / "data" / "structured"
_RECORDS = [
    json.loads(path.read_text(encoding="utf-8"))
    for path in sorted(_RECORD_DIR.glob("*.json"))
]

_ICONS = {
    "pm_kisan": "🌾",
    "pmfby": "🌧️",
    "soil_health": "🪴",
    "kcc": "💳",
    "pm_kusum": "☀️",
    "ayushman": "🏥",
    "esic": "🩺",
    "pm_awas_gramin": "🏡",
    "ujjwala": "🔥",
    "jan_dhan": "🏦",
    "atal_pension": "🧾",
    "nsp": "📚",
    "post_matric": "🎓",
    "pmkvy": "🛠️",
    "nrega": "👷",
    "mudra": "💼",
    "startup_india": "🚀",
    "stand_up_india": "📈",
    "agri_infra": "🏗️",
    "ignoaps": "👴",
    "widow_pension": "🤲",
    "bima_sakhi": "🛡️",
    "pm_vishwakarma": "🪚",
    "pm_svanidhi": "🛒",
    "pmjjby": "☂️",
    "pmsby": "🦺",
    "sukanya_samriddhi": "🐷",
    "pmmvy": "🤱",
    "e_shram": "🪪",
    "lakhpati_didi": "👩‍🌾",
}

_UNKNOWN_RULE_MESSAGES = {
    "occupations": "Check which occupations qualify.",
    "max_income": "Check whether an income limit applies.",
    "min_land_acres": "Check whether any acreage limits apply.",
    "max_land_acres": "Check whether any acreage limits apply.",
    "requires_land": "Check whether you must own land.",
    "min_age": "Check for any additional age limits.",
    "max_age": "Check for any additional age limits.",
    "genders": "Check whether a gender requirement applies.",
    "states": "Check whether the scheme is available in your state or union territory.",
    "bpl_or_secc_required": "Check whether BPL or SECC household status affects eligibility.",
}

_GENDER_MESSAGE = "Confirm your gender is among those eligible ({})."
_BPL_MESSAGE = "Confirm you are from a BPL / SECC-listed household."
_STATES_MESSAGE = _UNKNOWN_RULE_MESSAGES["states"]

_DISPLAY_FIELDS = (
    "summary", "benefit", "how_to_apply", "documents_required", "helpline_or_portal",
)
_TRANSLATABLE_FIELDS = (
    "summary", "benefit", "how_to_apply", "documents_required", "helpline_or_portal", "needs_confirmation",
)


# Rules that say WHO a scheme is for. A scheme is a strong match only when one of
# these is stated and fits the user; limits (income, age, land size, state) can
# only rule a scheme out, since passing a limit says nothing about being targeted.
_TARGETING_RULES = ("occupations", "requires_land", "genders", "bpl_or_secc_required")
_UNSTATED_RULES_NOTE = (
    "The official documents do not state every condition for this scheme. "
    "Confirm at your nearest CSC, bank or the scheme helpline before applying."
)


def _match_eligibility(eligibility: dict, profile: dict) -> tuple[int, dict[str, str]] | None:
    unknown = eligibility["unknown"]
    confirmations = {}
    state = (profile.get("state") or "All India").strip().casefold()
    gender = (profile.get("gender") or "").strip().casefold() or None
    land = profile.get("land_size", 0)
    age = profile.get("age", 25)
    checks = {
        "occupations": (contains, (profile.get("occupation") or "other").strip().casefold()),
        "max_income": (ge, profile.get("income", 0)),
        "min_land_acres": (le, land),
        "max_land_acres": (ge, land),
        "requires_land": (lambda _, acres: acres > 0, land),
        "min_age": (le, age),
        "max_age": (ge, age),
        "genders": (contains, gender),
        "states": (lambda states, state: state in {s.casefold() for s in states}, state),
        "bpl_or_secc_required": (lambda _, bpl: bpl is not False, profile.get("bpl")),
    }

    score = 0
    for key, (passes, value) in checks.items():
        rule = eligibility.get(key)
        if rule is None or rule is False or key in unknown:
            continue

        if key == "genders" and value is None:
            confirmations[key] = _GENDER_MESSAGE.format(", ".join(rule))
        elif key == "bpl_or_secc_required" and value is None:
            confirmations[key] = _BPL_MESSAGE
        elif key == "states" and value == "all india":
            confirmations[key] = _STATES_MESSAGE
        elif not passes(rule, value):
            return None
        elif key in _TARGETING_RULES and not (key == "bpl_or_secc_required" and value is None):
            score += 2 if key == "occupations" else 1

    if unknown:
        confirmations["unstated"] = _UNSTATED_RULES_NOTE
    return score, confirmations


def _add_citations(citations: list[dict], field: str, evidence: dict) -> None:
    for source in (evidence, *evidence.get("extra_quotes", [])):
        if source.get("doc") and source.get("quote"):
            citation = {"field": field, **{key: source[key] for key in ("doc", "page", "quote")}}
            if citation not in citations:
                citations.append(citation)


def _build_card(record: dict, confirmations: dict[str, str], score: int) -> dict:
    card = {key: record[key] for key in ("id", "name", "full_name", "category")}
    card["icon"] = _ICONS.get(record["id"], "📄")
    # Conditions the form cannot check (caste category, listed household groups) come
    # first: they decide eligibility more than the generic "not every rule is stated".
    must_confirm = [item["value"] for item in record["eligibility"].get("must_confirm", [])]
    card["needs_confirmation"] = list(dict.fromkeys(must_confirm + list(confirmations.values())))
    card["match"] = "strong" if score > 0 else "possible"
    citations = []
    for field in _DISPLAY_FIELDS:
        entry = record["fields"][field]
        if field == "documents_required":
            card[field] = [document["value"] for document in entry]
            for document in entry:
                _add_citations(citations, field, document)
        else:
            card[field] = entry["value"]
            if card[field] is not None:
                _add_citations(citations, field, entry)

    for item in record["eligibility"].get("must_confirm", []):
        _add_citations(citations, "eligibility", item)
    evidence = record["eligibility"]["evidence"]
    for key in confirmations:
        if key in evidence:
            _add_citations(citations, key, evidence[key])
    card["citations"] = citations
    return card


_I18N_DIR = _RECORD_DIR / "i18n"
_I18N_CACHE: dict[str, dict[str, str]] = {}


def display_strings(record: dict) -> list[str]:
    """Every English string a card for this record can show (translate_records.py input)."""
    strings = []
    for field in _DISPLAY_FIELDS:
        entry = record["fields"][field]
        if isinstance(entry, list):
            strings += [item["value"] for item in entry if isinstance(item.get("value"), str)]
        elif isinstance(entry.get("value"), str):
            strings.append(entry["value"])
    eligibility = record["eligibility"]
    strings += [item["value"] for item in eligibility.get("must_confirm", [])]
    if eligibility.get("genders"):
        strings.append(_GENDER_MESSAGE.format(", ".join(eligibility["genders"])))
    if eligibility.get("bpl_or_secc_required"):
        strings.append(_BPL_MESSAGE)
    if eligibility.get("states"):
        strings.append(_STATES_MESSAGE)
    if eligibility.get("unknown"):
        strings.append(_UNSTATED_RULES_NOTE)
    return [text for text in dict.fromkeys(strings) if text.strip()]


def _translations(language: str) -> dict[str, str]:
    if language not in _I18N_CACHE:
        try:
            path = _I18N_DIR / f"{language}.json"
            _I18N_CACHE[language] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _I18N_CACHE[language] = {}
    return _I18N_CACHE[language]


def _translate_cards(cards: list[dict], language: str) -> list[dict]:
    table = _translations(language)
    if not table:
        return cards

    def tr(value):
        if isinstance(value, list):
            return [table.get(item, item) for item in value]
        return table.get(value, value) if isinstance(value, str) else value

    return [{**card, **{key: tr(card[key]) for key in _TRANSLATABLE_FIELDS if card.get(key)}} for card in cards]


def recommend_schemes(profile: dict, language: str = "English") -> list[dict]:
    """Schemes that pass every stated rule, strong matches (a targeting rule fits) first.

    Each card has match = "strong" | "possible"; "possible" means the documents do
    not say who the scheme targets, so it is shown as one to check rather than a fit.
    """
    matched = []
    for record in _RECORDS:
        status = record["status"]
        # This record describes the active replacement for MGNREGA.
        if status.startswith("superseded") and status != "superseded_by_vb_g_ram_g":
            continue
        match = _match_eligibility(record["eligibility"], profile)
        if match is not None:
            score, confirmations = match
            matched.append((score, _build_card(record, confirmations, score)))

    matched.sort(key=lambda item: (-item[0], len(item[1]["needs_confirmation"]), item[1]["id"]))
    cards = [card for _, card in matched]
    return _translate_cards(cards, language) if cards and language != "English" else cards
