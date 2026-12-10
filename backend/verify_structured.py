"""Verify structured scheme citations against the checked-in source text."""

import json
from functools import lru_cache
from pathlib import Path
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError


ROOT = Path(__file__).resolve().parents[1]
STRUCTURED = ROOT / "data" / "structured"
SOURCES = ROOT / "data" / "schemes"
SOURCE_FOLDERS = {"ignoaps": "nsap", "widow_pension": "nsap"}
PAGE_MARKER = re.compile(r"(?mi)^[^\S\n]*\[Page[ \t]+(\d+)\][^\S\n]*$")
PAGE_LABEL = re.compile(r"\[Page[ \t]+\d+\]", re.IGNORECASE)
BARE_PAGE_NUMBER = re.compile(r"(?m)^[^\S\n]*\d+[^\S\n]*$")
RULE_KEYS = (
    "occupations",
    "max_income",
    "min_land_acres",
    "max_land_acres",
    "requires_land",
    "min_age",
    "max_age",
    "genders",
    "states",
    "bpl_or_secc_required",
)
OCCUPATIONS = {"farmer", "fisher", "allied", "labour", "student", "msme", "other"}


def normalize(text):
    text = PAGE_LABEL.sub(" ", text)
    text = BARE_PAGE_NUMBER.sub("\n", text)
    return " ".join(
        "".join(char if char.isalnum() else " " for char in text.lower()).split()
    )


@lru_cache(maxsize=None)
def read_pdf(path):
    return PdfReader(path)


@lru_cache(maxsize=None)
def read_text_document(path):
    document = path.read_text(encoding="utf-8-sig")
    markers = list(PAGE_MARKER.finditer(document))
    if not markers:
        return {None: document}

    pages = {}
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(document)
        pages[int(marker.group(1))] = document[marker.end() : end]
    return pages


@lru_cache(maxsize=None)
def normalized_page(path, page):
    if path.suffix.lower() == ".pdf":
        pages = read_pdf(path).pages
        if page is None or page > len(pages):
            return None
        return normalize(pages[page - 1].extract_text())
    if path.suffix.lower() == ".txt":
        pages = read_text_document(path)
        return normalize(pages[page]) if page in pages else None
    raise ValueError("expected a .pdf or .txt source")


def eligibility_errors(eligibility):
    known_rules = set(RULE_KEYS)
    classifications = {}
    for name in ("no_restriction", "unknown"):
        entries = eligibility.get(name)
        if not isinstance(entries, list) or any(
            not isinstance(key, str) or key not in known_rules for key in entries
        ):
            raise ValueError(f"eligibility.{name} must be a list of rule keys")
        classifications[name] = set(entries)
        if len(entries) != len(classifications[name]):
            yield name, "contains duplicate rule keys"

    evidence = eligibility["evidence"]
    if not isinstance(evidence, dict):
        raise ValueError("eligibility.evidence must be an object")

    for rule in RULE_KEYS:
        if rule not in eligibility:
            yield rule, "missing rule key"
        is_set = eligibility.get(rule) is not None
        is_open = rule in classifications["no_restriction"]
        is_unknown = rule in classifications["unknown"]
        if sum((is_set, is_open, is_unknown)) != 1:
            yield rule, "must have a value or appear in exactly one of no_restriction and unknown"
        if (is_set or is_open) and rule not in evidence:
            yield rule, "missing evidence"

    occupations = eligibility.get("occupations")
    if occupations is not None and (
        not isinstance(occupations, list)
        or not occupations
        or any(not isinstance(value, str) or value not in OCCUPATIONS for value in occupations)
    ):
        yield "occupations", "expected a nonempty list of allowed occupations"


def extra_citations(label, entry):
    if not isinstance(entry, dict):
        return
    quotes = entry.get("extra_quotes", [])
    if not isinstance(quotes, list):
        raise ValueError(f"{label}.extra_quotes must be a list")
    for index, quote in enumerate(quotes):
        yield f"{label}.extra_quotes[{index}]", quote


def cited_entries(record):
    for field, entry in record["fields"].items():
        if isinstance(entry, list):
            for index, item in enumerate(entry):
                label = f"fields.{field}[{index}]"
                yield label, item
                yield from extra_citations(label, item)
        else:
            label = f"fields.{field}"
            if entry.get("value") is not None or entry.get("quote") is not None:
                yield label, entry
            yield from extra_citations(label, entry)

    for rule, entry in record["eligibility"]["evidence"].items():
        yield f"eligibility.evidence.{rule}", entry

    # Conditions the recommender cannot check (caste category, listed household
    # groups); shown to the user as "please confirm", so they need a source too.
    for index, item in enumerate(record["eligibility"].get("must_confirm", [])):
        yield f"eligibility.must_confirm[{index}]", item


def citation_error(source_dir, entry):
    if not isinstance(entry, dict):
        return "expected a citation object"
    quote = entry.get("quote")
    if not isinstance(quote, str) or not (normalized_quote := normalize(quote)):
        return "missing or empty quote"

    filename = entry.get("doc")
    if not isinstance(filename, str) or not filename or any(c in filename for c in "/\\:"):
        return "expected a source filename"

    page = entry.get("page")
    if "page" not in entry or (page is not None and (type(page) is not int or page < 1)):
        return "expected a positive page number or null"

    path = source_dir / filename
    needle = f" {normalized_quote} "
    try:
        page_text = normalized_page(path, page)
        if page_text is None:
            return "cited page does not exist"
        if needle in f" {page_text} ":
            return None
        # PDF text extractors differ in where they put spaces ("schem e", "Aadh aar").
        # For quotes of a few words, also accept a match that ignores spacing; every
        # character must still appear in order.
        if len(normalized_quote.split()) >= 4 and \
                normalized_quote.replace(" ", "") in page_text.replace(" ", ""):
            return None
    except (OSError, ValueError, PdfReadError) as error:
        return f"cannot read source: {error}"
    return "quote not found on the cited page"


def verify_record(record, record_id=None, sources_dir=None):
    """Verify one structured record dict and return a list of error strings."""
    errors = []
    if not isinstance(record, dict):
        return ["record must be a JSON object"]
    expected_id = record_id or record.get("id")
    if not isinstance(expected_id, str) or not expected_id:
        return ["missing or invalid record id"]
    if record_id is not None and record.get("id") != record_id:
        errors.append(f"record ID {record.get('id')!r} must match {record_id!r}")
    source_dir = Path(sources_dir or SOURCES) / SOURCE_FOLDERS.get(expected_id, expected_id)
    try:
        for rule, error in eligibility_errors(record["eligibility"]):
            errors.append(f"{expected_id}.eligibility.{rule}: {error}")
        for field, entry in cited_entries(record):
            if error := citation_error(source_dir, entry):
                details = entry if isinstance(entry, dict) else {}
                errors.append(
                    f"{expected_id}.{field} "
                    f"({details.get('doc')!r}, page {details.get('page')!r}): {error} "
                    f"[quote={details.get('quote')!r}]"
                )
    except (OSError, KeyError, AttributeError, TypeError, ValueError) as error:
        errors.append(f"{expected_id}: {error}")
    return errors


def main():
    records = sorted(STRUCTURED.glob("*.json"))
    if not records:
        print(f"No structured records found in {STRUCTURED}")
        return 1

    total_quotes = 0
    total_failures = 0
    for path in records:
        checked = 0
        failures = 0
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["id"] != path.stem:
                raise ValueError("record ID must match its filename")
            source_dir = SOURCES / SOURCE_FOLDERS.get(path.stem, path.stem)
            for rule, error in eligibility_errors(record["eligibility"]):
                failures += 1
                print(f"  FAIL {path.stem}.eligibility.{rule}: {error}")
            for field, entry in cited_entries(record):
                checked += 1
                if error := citation_error(source_dir, entry):
                    failures += 1
                    details = entry if isinstance(entry, dict) else {}
                    print(
                        f"  FAIL {path.stem}.{field} "
                        f"({details.get('doc')!r}, page {details.get('page')!r}): {error}\n"
                        f"       {details.get('quote')!r}"
                    )
        except (OSError, KeyError, AttributeError, TypeError, ValueError) as error:
            failures += 1
            print(f"  FAIL {path.name}: {error}")
        print(f"{path.stem}: {checked} citations checked, {failures} failures")
        total_quotes += checked
        total_failures += failures

    print(
        f"Verified {len(records)} records: "
        f"{total_quotes} citations checked, {total_failures} failures."
    )
    return int(total_failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
