"""Structure and citation checks, parametrized over whatever records exist."""
import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor

import pytest

from verify_structured import (
    RULE_KEYS, SOURCE_FOLDERS, SOURCES, STRUCTURED, citation_error, cited_entries,
    eligibility_errors,
)

RECORD_PATHS = sorted(STRUCTURED.glob("*.json"))
records = pytest.mark.parametrize("path", RECORD_PATHS, ids=lambda p: p.stem)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_records_exist():
    assert RECORD_PATHS, f"no records in {STRUCTURED}"


@records
def test_record_loads_with_expected_shape(path):
    record = load(path)
    # Imported late: it loads every record, so one bad file would stop this module collecting.
    from scheme_recommender import _DISPLAY_FIELDS

    assert record["id"] == path.stem, "record id must match its filename"
    for key in ("name", "full_name", "category", "status"):
        assert isinstance(record.get(key), str) and record[key].strip(), f"missing {key}"
    for field in _DISPLAY_FIELDS:
        assert field in record["fields"], f"missing fields.{field}"
    assert isinstance(record["fields"]["documents_required"], list)


@records
def test_every_eligibility_rule_is_set_open_or_unknown(path):
    eligibility = load(path)["eligibility"]
    for rule in RULE_KEYS:
        places = [
            eligibility.get(rule) is not None,
            rule in eligibility["no_restriction"],
            rule in eligibility["unknown"],
        ]
        assert sum(places) == 1, f"{rule}: must be set, or in exactly one of no_restriction/unknown"
    assert list(eligibility_errors(eligibility)) == []


@records
def test_every_value_has_quote_doc_and_page(path):
    problems = []
    for label, entry in cited_entries(load(path)):
        if not isinstance(entry, dict):
            problems.append(f"{label}: not a citation object")
            continue
        for key in ("quote", "doc"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                problems.append(f"{label}: missing {key}")
        if "page" not in entry:  # may be null for unpaged .txt sources
            problems.append(f"{label}: missing page")
    assert not problems, "\n".join(problems)


def source_folder(path):
    return SOURCES / SOURCE_FOLDERS.get(path.stem, path.stem)


def check_quotes(path):
    """Problems with one record's quotes; None if its source documents are not here."""
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    folder = source_folder(path)
    if not folder.is_dir() or not any(folder.iterdir()):
        return None
    try:
        problems = []
        for label, entry in cited_entries(load(path)):
            if error := citation_error(folder, entry):
                details = entry if isinstance(entry, dict) else {}
                problems.append(
                    f"{label} ({details.get('doc')}, page {details.get('page')}): {error}: "
                    f"{details.get('quote')!r}"
                )
        return problems
    except Exception as error:  # reported on this record's test, not on every record
        return [f"could not check: {error!r}"]


@pytest.fixture(scope="module")
def quote_problems():
    # Reading the PDFs is the slowest part of the suite, so records are checked in parallel.
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return dict(zip(RECORD_PATHS, pool.map(check_quotes, RECORD_PATHS)))


@records
def test_quotes_appear_on_the_cited_page(path, quote_problems):
    problems = quote_problems[path]
    if problems is None:
        pytest.skip(f"source documents not present: {source_folder(path)} (run backend/sync_sources.py)")
    assert not problems, "\n".join(problems)


def test_citation_matching_tolerates_pdf_spacing_but_not_short_fragments(tmp_path):
    import verify_structured as vs

    (tmp_path / "doc.txt").write_text(
        "[Page 1]\nAadhaar is the primary KYC for the bank account. Enrolled in 2018.\n",
        encoding="utf-8",
    )
    vs.normalized_page.cache_clear()
    vs.read_text_document.cache_clear()

    def check(quote):
        return vs.citation_error(tmp_path, {"quote": quote, "doc": "doc.txt", "page": 1})

    assert check("Aadhaar is the primary KYC") is None
    assert check("Aadh aar is the primary KYC for the bank") is None  # extractor split a word
    assert check("Aadhaar is the secondary KYC") is not None           # wording must still match
    assert check("18") is not None                                     # no match inside "2018"
