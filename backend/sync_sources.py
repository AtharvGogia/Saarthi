"""
Sync official scheme documents listed in sources/manifest.yaml into data/schemes/.

    python backend/sync_sources.py              # sync everything
    python backend/sync_sources.py --only pmfby # one scheme (repeatable)
    python backend/sync_sources.py --force      # ignore ETag/Last-Modified, re-download
    python backend/sync_sources.py --dry-run    # fetch and validate, write nothing

For each document:
  * conditional GET using the ETag / Last-Modified recorded in the lock file
  * PDFs must start with %PDF- and parse; pages with almost no extractable text
    are flagged as probably scanned (the RAG index cannot use them)
  * HTML pages are reduced to their main text and saved as .txt with a
    Source/Fetched header, because the RAG loader only reads .pdf and .txt
  * a changed document replaces the file in data/schemes/<scheme>/ and the old
    version is moved to sources/archive/<scheme>/ (outside data/, so it is
    never indexed)
  * failures keep the previous copy and are reported; exit code is 1 if any
    document failed

Results are written to sources/manifest.lock.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import logging
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup
from pypdf import PdfReader

try:
    # Several .gov.in servers send incomplete certificate chains. The OS trust
    # store (which fetches missing intermediates) accepts them where certifi
    # does not.
    import truststore

    truststore.inject_into_ssl()
except ImportError:  # pragma: no cover
    pass

logging.getLogger("pypdf").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources" / "manifest.yaml"
LOCK = ROOT / "sources" / "manifest.lock.json"
ARCHIVE = ROOT / "sources" / "archive"
OUT = ROOT / "data" / "schemes"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SaarthiSourceSync/0.1"
TIMEOUT = 60
RETRIES = 2
SCANNED_CHARS_PER_PAGE = 100  # below this average, a PDF is probably image-only
MIN_HTML_CHARS = 500  # less than this means a JavaScript shell or an error page


class SyncError(Exception):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_lock() -> dict:
    if LOCK.exists():
        return json.loads(LOCK.read_text(encoding="utf-8"))
    return {"documents": {}}


def iter_docs(manifest: dict, only: set[str] | None):
    for scheme in manifest["schemes"]:
        if only and scheme["id"] not in only:
            continue
        for doc in scheme.get("docs", []):
            yield scheme, doc


def fetch(url: str, prev: dict | None, force: bool) -> requests.Response:
    headers = {"User-Agent": USER_AGENT}
    if prev and not force:
        if prev.get("etag"):
            headers["If-None-Match"] = prev["etag"]
        if prev.get("last_modified"):
            headers["If-Modified-Since"] = prev["last_modified"]
    last_exc: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=TIMEOUT)
            if resp.status_code in (200, 304):
                return resp
            raise SyncError(f"HTTP {resp.status_code}")
        except (requests.RequestException, SyncError) as exc:
            last_exc = exc
            if attempt < RETRIES:
                time.sleep(2 * (attempt + 1))
    raise SyncError(f"{type(last_exc).__name__}: {str(last_exc)[:160]}")


def validate_pdf(body: bytes) -> dict:
    if body[:5] != b"%PDF-":
        snippet = body[:80].decode("utf-8", "replace").replace("\n", " ")
        raise SyncError(f"not a PDF (starts with {snippet!r})")
    try:
        reader = PdfReader(io.BytesIO(body))
        pages = len(reader.pages)
    except Exception as exc:
        raise SyncError(f"PDF does not parse: {exc}") from exc
    if pages == 0:
        raise SyncError("PDF has no pages")
    page_texts: list[str] = []
    bad_pages = 0
    for page in reader.pages:
        try:
            page_texts.append((page.extract_text() or "").strip())
        except Exception:
            # e.g. an exotic font encoding. PyPDFLoader in rag_engine raises on
            # the same page and aborts the whole index build, so the caller
            # stores this document as extracted text instead of as a PDF.
            page_texts.append("")
            bad_pages += 1
    chars = sum(len(t) for t in page_texts)
    return {
        "pages": pages,
        "text_chars": chars,
        "scanned": chars / pages < SCANNED_CHARS_PER_PAGE,
        "unextractable_pages": bad_pages,
        "_page_texts": page_texts,
    }


def text_header(doc: dict, scheme: dict, title: str, fetched: str) -> str:
    return (
        f"Source: {doc['url']}\n"
        f"Title: {title}\n"
        f"Scheme: {scheme['name']}\n"
        f"Fetched: {fetched[:10]}\n"
        "---\n"
    )


def html_to_text(body: bytes, selector: str | None) -> tuple[str, str]:
    soup = BeautifulSoup(body, "html.parser")
    title = (soup.title.get_text(" ", strip=True) if soup.title else "") or ""
    # Not <form>: ASP.NET sites (RBI, PIB, PMJDY) wrap the whole page in one.
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "iframe"]):
        tag.decompose()
    if selector:
        node = soup.select_one(selector)
        if node is None:
            raise SyncError(f"selector {selector!r} matched nothing")
    else:
        # Pick the block with the most text that is not link text, which skips
        # menus and footers on typical government CMS pages.
        candidates = soup.find_all(["main", "article", "section", "div", "td"]) or [soup]
        node = max(
            candidates,
            key=lambda n: len(n.get_text(" ", strip=True))
            - 3 * sum(len(a.get_text(" ", strip=True)) for a in n.find_all("a")),
        )
    lines = [ln.strip() for ln in node.get_text("\n").splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    if len(text) < MIN_HTML_CHARS:
        raise SyncError(f"only {len(text)} chars of text (JavaScript-rendered page?)")
    return title, text


def process(scheme: dict, doc: dict, prev: dict | None, force: bool) -> dict:
    """Fetch and validate one document. Returns a result dict; writes nothing."""
    result = {
        "scheme": scheme["id"],
        "url": doc["url"],
        "format": doc["format"],
        "official": doc.get("official", True),
        "checked_at": now_iso(),
    }
    # A lock entry without the file on disk means we must re-download.
    usable_prev = prev if prev and prev.get("local_path") and (ROOT / prev["local_path"]).exists() else None
    try:
        resp = fetch(doc["url"], usable_prev, force)
    except SyncError as exc:
        return {**(prev or {}), **result, "status": "error", "error": str(exc)}

    if resp.status_code == 304:
        return {**prev, **result, "status": "unchanged", "error": None}

    body = resp.content
    ext = ".txt"
    try:
        if doc["format"] == "pdf":
            info = validate_pdf(body)
            page_texts = info.pop("_page_texts")
            digest = hashlib.sha256(body).hexdigest()
            if info["unextractable_pages"]:
                # Store the text that could be extracted, one block per page.
                pages = "\n\n".join(f"[Page {i}]\n{t}" for i, t in enumerate(page_texts, 1) if t)
                content = (text_header(doc, scheme, doc["id"], result["checked_at"]) + pages + "\n").encode("utf-8")
            else:
                ext = ".pdf"
                content = body
        else:
            title, text = html_to_text(body, doc.get("selector"))
            # Hash the extracted text, not the raw HTML: pages carry session
            # tokens and timestamps that change on every request.
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            content = (text_header(doc, scheme, title, result["checked_at"]) + text + "\n").encode("utf-8")
            info = {"pages": None, "text_chars": len(text), "scanned": False, "unextractable_pages": 0}
    except SyncError as exc:
        return {**(prev or {}), **result, "status": "error", "error": str(exc)}

    result["local_path"] = (OUT / scheme["id"] / f"{doc['id']}{ext}").relative_to(ROOT).as_posix()
    changed = (
        not usable_prev
        or usable_prev.get("sha256") != digest
        or usable_prev.get("local_path") != result["local_path"]
    )
    return {
        **result,
        **info,
        "status": ("updated" if usable_prev else "new") if changed else "unchanged",
        "error": None,
        "sha256": digest,
        "bytes": len(content),
        "etag": resp.headers.get("ETag"),
        "last_modified": resp.headers.get("Last-Modified"),
        "fetched_at": result["checked_at"] if changed else usable_prev.get("fetched_at"),
        "_content": content if changed else None,
    }


def write_result(res: dict, prev: dict | None) -> None:
    content = res.pop("_content", None)
    if content is None:
        return
    path = ROOT / res["local_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    # Archive the previous version from where it was stored (its extension may
    # differ, e.g. a PDF that is now kept as extracted text).
    old = ROOT / prev["local_path"] if prev and prev.get("local_path") else None
    if old and old.exists():
        stamp = (prev.get("fetched_at") or "unknown")[:10]
        dest = ARCHIVE / res["scheme"] / f"{old.stem}.{stamp}{old.suffix}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), dest)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(content)
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append", help="scheme id to sync (repeatable)")
    parser.add_argument("--force", action="store_true", help="skip conditional requests")
    parser.add_argument("--dry-run", action="store_true", help="validate only, write nothing")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    lock = load_lock()
    docs_lock: dict = lock.setdefault("documents", {})

    jobs = list(iter_docs(manifest, set(args.only) if args.only else None))
    seen_ids = [d["id"] for _, d in iter_docs(manifest, None)]
    dupes = {i for i in seen_ids if seen_ids.count(i) > 1}
    if dupes:
        print(f"Duplicate document ids in manifest: {sorted(dupes)}", file=sys.stderr)
        return 2

    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(process, scheme, doc, docs_lock.get(doc["id"]), args.force): doc["id"]
            for scheme, doc in jobs
        }
        results = {futures[f]: f.result() for f in cf.as_completed(futures)}

    failures = 0
    print(f"{'status':10} {'scheme':15} {'pages':>5} {'chars':>8}  document")
    for scheme, doc in jobs:
        res = results[doc["id"]]
        prev = docs_lock.get(doc["id"])
        flag = ""
        if res.get("scanned"):
            flag = "  [scanned? little extractable text]"
        if res.get("unextractable_pages"):
            flag += f"  [{res['unextractable_pages']} page(s) unreadable; stored as text]"
        if not res.get("official", True):
            flag += "  [mirror]"
        if res["status"] == "error":
            failures += 1
            flag = f"  ERROR: {res['error']}" + (" (kept previous copy)" if prev and prev.get("sha256") else "")
        print(
            f"{res['status']:10} {scheme['id']:15} {str(res.get('pages') or '-'):>5} "
            f"{str(res.get('text_chars') or '-'):>8}  {doc['id']}{flag}"
        )
        if not args.dry_run:
            write_result(res, prev)
            docs_lock[doc["id"]] = {k: v for k, v in res.items() if not k.startswith("_")}
        else:
            res.pop("_content", None)

    # Report files on disk that the manifest no longer lists (never deleted automatically).
    listed = {(ROOT / r["local_path"]).resolve() for r in docs_lock.values() if r.get("local_path")}
    orphans = [p for p in OUT.rglob("*") if p.is_file() and p.resolve() not in listed and not p.name.endswith(".part")]
    for p in orphans:
        print(f"orphan     {p.relative_to(ROOT).as_posix()}  (not in manifest; delete or archive by hand)")

    if not args.dry_run:
        manifest_ids = set(seen_ids)
        for stale in [k for k in docs_lock if k not in manifest_ids]:
            del docs_lock[stale]
        lock["synced_at"] = now_iso()
        LOCK.write_text(json.dumps(lock, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    counts: dict[str, int] = {}
    for r in results.values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("\n" + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
