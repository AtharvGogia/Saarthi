"""Translate the recommender's card text into every UI language, offline.

    python backend/translate_records.py                 # all languages, new text only
    python backend/translate_records.py --only Hindi    # one language
    python backend/translate_records.py --force         # retranslate everything

Writes data/structured/i18n/<Language>.json mapping English text -> translation.
Run it after the structured records change. Every translation must contain the
same numbers as the English (amounts, ages, limits); ones that do not are retried
once and otherwise left out, so the card falls back to English for that text.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / "backend" / ".env")

from llm import clean_output, make_answer_llm  # noqa: E402
from scheme_recommender import _I18N_DIR, _RECORDS, display_strings  # noqa: E402

LANGUAGES = ["Hindi", "Bengali", "Telugu", "Marathi", "Tamil", "Gujarati", "Kannada", "Malayalam", "Punjabi"]
BATCH = 15
WORKERS = 6
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

PROMPT = """Translate each string in this JSON array from English into {language}, for rural citizens of India reading about government schemes.

Rules:
- Simple, everyday {language}. Keep scheme names, acronyms (PM-KISAN, KCC, CSC, BPL, SECC, Aadhaar, DPIIT...), URLs and phone numbers as they are.
- Keep EVERY number exactly as written, using Western digits 0-9 (₹2 crore -> ₹2 + the {language} word for crore). Do not drop any number or condition.
- Translate the whole meaning; do not summarise or add anything.

Return ONLY a JSON array of {count} translated strings, in the same order.

{payload}"""


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_WORDS = {w: str(i) for i, w in enumerate(_ONES)} | {w: str(n) for w, n in _TENS.items()}
# "twenty-five" / "twenty five" is one number; a lone tens or ones word is matched as well.
_WORD = re.compile(
    r"\b(?:(" + "|".join(_TENS) + r")(?:[- ](" + "|".join(_ONES[1:10]) + r"))?|(" + "|".join(_ONES) + r"))\b",
    re.IGNORECASE,
)


def _spelled_numbers(text: str) -> list[str]:
    out = []
    for tens, ones, single in _WORD.findall(text):
        if tens:
            out.append(str(_TENS[tens.lower()] + (int(_WORDS[ones.lower()]) if ones else 0)))
        else:
            out.append(_WORDS[single.lower()])
    return out


def numbers(text: str) -> list[str]:
    """Digit numbers in a string, native-script digits mapped to 0-9, separators removed."""
    ascii_text = "".join(str(unicodedata.digit(ch)) if ch.isdigit() else ch for ch in text)
    return sorted(n.replace(",", "") for n in _NUMBER.findall(ascii_text))


def valid(english: str, translated) -> bool:
    """Every number written in digits must survive. Numbers the English spells out
    ("one registration", "three years") may come back as words or as digits."""
    if not isinstance(translated, str) or not translated.strip():
        return False
    required = Counter(numbers(english))
    spelled = Counter(_spelled_numbers(english))
    found = Counter(numbers(translated))
    return not (required - found) and not (found - required - spelled)


def _parse_array(text: str):
    match = re.search(r"\[.*\]", text, re.DOTALL)
    try:
        return json.loads(match.group(0)) if match else None
    except ValueError:
        return None


def translate_batch(llm, language: str, strings: list[str]) -> dict[str, str]:
    prompt = PROMPT.format(language=language, count=len(strings),
                           payload=json.dumps(strings, ensure_ascii=False, indent=0))
    try:
        out = _parse_array(clean_output(llm.invoke(prompt).content))
    except Exception as e:
        print(f"  {language}: batch failed ({e})")
        out = None
    if not isinstance(out, list) or len(out) != len(strings):
        out = [None] * len(strings)
    return {en: tr for en, tr in zip(strings, out) if valid(en, tr)}


def translate_language(llm, language: str, strings: list[str], force: bool) -> tuple[int, list[str]]:
    path = _I18N_DIR / f"{language}.json"
    try:
        existing = {} if force else json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        existing = {}
    table = {en: tr for en, tr in existing.items() if en in strings and valid(en, tr)}
    todo = [s for s in strings if s not in table]

    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    with ThreadPoolExecutor(WORKERS) as pool:
        for result in pool.map(lambda b: translate_batch(llm, language, b), batches):
            table.update(result)

    # One retry, string by string, for anything rejected (usually a dropped number).
    retry = [s for s in todo if s not in table]
    with ThreadPoolExecutor(WORKERS) as pool:
        for result in pool.map(lambda s: translate_batch(llm, language, [s]), retry):
            table.update(result)

    missing = [s for s in strings if s not in table]
    _I18N_DIR.mkdir(parents=True, exist_ok=True)
    ordered = {s: table[s] for s in strings if s in table}
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(todo), missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="languages to translate (default: all)")
    ap.add_argument("--force", action="store_true", help="retranslate everything")
    args = ap.parse_args()

    strings = list(dict.fromkeys(s for record in _RECORDS for s in display_strings(record)))
    llm = make_answer_llm(max_tokens=16000)
    print(f"{len(strings)} strings from {len(_RECORDS)} records.")
    failed = False
    for language in args.only or LANGUAGES:
        sent, missing = translate_language(llm, language, strings, args.force)
        print(f"{language}: translated {sent - len(missing)}/{sent} new, {len(missing)} left in English")
        for text in missing:
            print(f"    untranslated: {text[:90]}")
        failed |= bool(missing)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
