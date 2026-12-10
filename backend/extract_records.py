"""Re-extract a structured scheme record from its official documents using the LLM.

    python backend/extract_records.py soil_health
    python backend/extract_records.py soil_health --out candidate.json

Never overwrites data/structured/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pypdf import PdfReader

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(ROOT / "backend" / ".env")

from build_index import _txt_pages  # noqa: E402
from llm import clean_output, make_answer_llm  # noqa: E402
from verify_structured import OCCUPATIONS, RULE_KEYS, SOURCE_FOLDERS, verify_record  # noqa: E402

MAX_CHARS = 350_000
_CODE_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

EXTRACT_PROMPT = """You update a verified JSON record for an Indian government scheme from its official documents.

Return ONLY a single JSON object (no markdown, no explanation) matching the EXACT schema and top-level keys of the current record below.

Rules:
1. Keep the exact same schema and keys: id, name, full_name, category, status, fields, eligibility, not_found, notes.
2. Keep "id" equal to "{record_id}".
3. Every non-null value in "fields", every item in "documents_required" and "exclusions", every entry in "eligibility.evidence", and every item in "eligibility.must_confirm" MUST include:
   - "quote": a verbatim substring copied EXACTLY from the document text below (same words and numbers, from a single page). Never paraphrase or invent quotes.
   - "doc": the exact filename shown in "=== doc: <filename> ===".
   - "page": the integer page number from "[Page N]", or null if the document has no "[Page N]" marker.
4. For "fields", if a detail is not stated in the documents, set {{"value": null, "quote": null, "doc": null, "page": null}} (or [] for list fields) and include the field name in "not_found".
5. For "eligibility":
   - Every rule key in {rule_keys} must be present.
   - Each rule key must EITHER have a non-null value OR appear in exactly one of "no_restriction" or "unknown" (never both, never neither).
   - Every rule key that has a value OR is in "no_restriction" MUST have a citation entry in "eligibility.evidence" with "quote", "doc", and "page".
   - Never guess unstated eligibility rules: put them in "unknown" with value null and no evidence entry.
   - If "occupations" is non-null, it must be a nonempty list chosen only from: {occupations}.
6. Update values, quotes, and notes to match the latest official documents provided below. Keep existing accurate facts when still supported by the documents.

Current record JSON (schema and example):
{current_record}

Official documents:
{documents}
"""

REPAIR_PROMPT = """The extracted JSON record for "{record_id}" failed citation/schema verification with these errors:

{errors}

Fix ONLY the failing quotes, doc filenames, page numbers, or eligibility/schema errors listed above so every quote is copied verbatim from the exact cited doc and page in the documents below.
Return ONLY the full corrected JSON object (no markdown, no explanation).

Current candidate JSON:
{candidate}

Official documents:
{documents}
"""


def parse_json_object(text: str) -> dict:
    """Parse a JSON object from model output, stripping think blocks, code fences and prose."""
    cleaned = clean_output(text or "").strip()
    if not cleaned:
        raise ValueError("Model returned empty output.")

    candidates: list[str] = []
    fenced = _CODE_FENCE.findall(cleaned)
    if fenced:
        candidates.extend(block.strip() for block in fenced if block.strip())
    candidates.append(cleaned)

    decoder = json.JSONDecoder()
    for block in candidates:
        try:
            parsed = json.loads(block)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            pass

        start = block.find("{")
        if start != -1:
            try:
                parsed, _ = decoder.raw_decode(block, start)
                if isinstance(parsed, dict):
                    return parsed
            except ValueError:
                pass
            end = block.rfind("}")
            if end > start:
                try:
                    parsed = json.loads(block[start : end + 1])
                    if isinstance(parsed, dict):
                        return parsed
                except ValueError:
                    pass

    raise ValueError("Could not parse a JSON object from model output.")


def _load_lock_times(root: Path) -> dict[str, str]:
    """Map posix local_path -> ISO fetched_at (or checked_at) timestamp from manifest.lock.json."""
    lock_path = root / "sources" / "manifest.lock.json"
    try:
        docs = json.loads(lock_path.read_text(encoding="utf-8")).get("documents", {})
    except (OSError, ValueError, AttributeError):
        return {}
    times: dict[str, str] = {}
    for entry in docs.values():
        if not isinstance(entry, dict):
            continue
        local_path = entry.get("local_path")
        stamp = entry.get("fetched_at") or entry.get("checked_at") or ""
        if local_path:
            times[Path(local_path).as_posix()] = stamp
    return times


def _doc_sort_key(path: Path, root: Path, lock_times: dict[str, str]) -> tuple[str, float, str]:
    """Sort key so the most recently changed documents come first."""
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        rel = path.as_posix()
    stamp = lock_times.get(rel, "")
    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = 0.0
    if not stamp and mtime:
        stamp = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
    return (stamp, mtime, path.name)


def _extract_pdf_pages(path: Path) -> list[tuple[int, str]]:
    pages: list[tuple[int, str]] = []
    reader = PdfReader(str(path))
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages.append((i, text))
    return pages


def _format_document(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        pages = _extract_pdf_pages(path)
    elif path.suffix.lower() == ".txt":
        pages = list(_txt_pages(path))
    else:
        return ""

    parts = [f"=== doc: {path.name} ==="]
    for page_num, text in pages:
        body = (text or "").strip()
        if not body:
            continue
        if page_num is not None:
            parts.append(f"[Page {page_num}]\n{body}")
        else:
            parts.append(body)
    return "\n\n".join(parts) + "\n"


def load_scheme_documents(
    record_id: str,
    max_chars: int = MAX_CHARS,
    root: Path = ROOT,
) -> tuple[str, list[str]]:
    """Load and format a scheme's documents, preferring most recently fetched ones.

    Returns (combined_text, cut_notes).
    """
    folder = SOURCE_FOLDERS.get(record_id, record_id)
    scheme_dir = root / "data" / "schemes" / folder
    if not scheme_dir.is_dir():
        raise FileNotFoundError(f"Scheme document folder not found: {scheme_dir}")

    files = [p for p in scheme_dir.iterdir() if p.is_file() and p.suffix.lower() in (".pdf", ".txt")]
    if not files:
        raise FileNotFoundError(f"No .pdf or .txt documents found in {scheme_dir}")

    lock_times = _load_lock_times(root)
    files.sort(key=lambda p: _doc_sort_key(p, root, lock_times), reverse=True)

    chunks: list[str] = []
    cut_notes: list[str] = []
    used = 0

    for path in files:
        try:
            doc_text = _format_document(path)
        except Exception as exc:
            note = f"skipped {path.name}: failed to read ({exc})"
            cut_notes.append(note)
            print(f"[extract_records] {note}")
            continue

        remaining = max_chars - used
        if remaining <= 0:
            note = f"omitted {path.name} ({len(doc_text)} chars; budget {max_chars} exhausted)"
            cut_notes.append(note)
            print(f"[extract_records] {note}")
            continue

        sep_len = 1 if chunks else 0
        if len(doc_text) + sep_len <= remaining:
            chunks.append(doc_text)
            used += len(doc_text) + sep_len
        else:
            avail = remaining - sep_len
            if avail > 0:
                chunks.append(doc_text[:avail])
                used += avail + sep_len
                dropped = len(doc_text) - avail
                note = f"truncated {path.name}: kept {avail}/{len(doc_text)} chars (cut {dropped} chars)"
            else:
                note = f"omitted {path.name} ({len(doc_text)} chars; budget {max_chars} exhausted)"
            cut_notes.append(note)
            print(f"[extract_records] {note}")

    return "\n".join(chunks), cut_notes


def extract(
    record_id: str,
    *,
    root: Path = ROOT,
    llm=None,
    max_chars: int = MAX_CHARS,
) -> tuple[dict, list[str]]:
    """Re-extract one structured record from its documents and verify citations.

    Returns (candidate_dict, errors_list).
    """
    record_path = root / "data" / "structured" / f"{record_id}.json"
    if not record_path.is_file():
        raise FileNotFoundError(f"Structured record not found: {record_path}")
    current_record = json.loads(record_path.read_text(encoding="utf-8"))
    documents_text, _ = load_scheme_documents(record_id, max_chars=max_chars, root=root)

    model = llm if llm is not None else make_answer_llm(max_tokens=32000)
    prompt = EXTRACT_PROMPT.format(
        record_id=record_id,
        rule_keys=", ".join(RULE_KEYS),
        occupations=", ".join(sorted(OCCUPATIONS)),
        current_record=json.dumps(current_record, indent=2, ensure_ascii=False),
        documents=documents_text,
    )
    reply = model.invoke(prompt).content
    candidate = parse_json_object(reply)

    sources_dir = root / "data" / "schemes"
    errors = verify_record(candidate, record_id=record_id, sources_dir=sources_dir)

    if errors:
        repair_prompt = REPAIR_PROMPT.format(
            record_id=record_id,
            errors="\n".join(f"- {e}" for e in errors),
            candidate=json.dumps(candidate, indent=2, ensure_ascii=False),
            documents=documents_text,
        )
        repair_reply = model.invoke(repair_prompt).content
        try:
            repaired = parse_json_object(repair_reply)
        except ValueError as exc:
            errors = [*errors, f"repair parse error: {exc}"]
        else:
            candidate = repaired
            errors = verify_record(candidate, record_id=record_id, sources_dir=sources_dir)

    return candidate, errors


def _is_inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("record_id", help="scheme record id (e.g. soil_health)")
    ap.add_argument("--out", help="optional path to write candidate JSON (must not be inside data/structured)")
    args = ap.parse_args()

    if args.out:
        out_path = Path(args.out)
        if _is_inside(out_path, ROOT / "data" / "structured"):
            print("Refusing to write inside data/structured/.", file=sys.stderr)
            return 2

    candidate, errors = extract(args.record_id)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(candidate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    status = "VERIFIED" if not errors else f"FAILED ({len(errors)} error(s))"
    print(f"{args.record_id}: {status}")
    for err in errors:
        print(f"  - {err}")
    if args.out:
        print(f"Wrote candidate to {args.out}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
