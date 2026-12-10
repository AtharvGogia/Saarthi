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
import re
import shutil
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup
from pypdf import PdfReader

# Several .gov.in servers send incomplete certificate chains (the intermediate
# certificate is missing). Windows' trust store fetches missing intermediates by
# itself, so truststore is used there. Elsewhere (the Linux refresh job) the
# missing intermediates are fetched from the certificate's AIA address and added
# to the CA bundle; they still have to chain to a trusted root.
if sys.platform == "win32":
    try:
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
VOLATILE_LINE = re.compile(r"^(visitors?( counter| count)?|page views?|hits)\s*[:：]?\s*[\d,]+$", re.IGNORECASE)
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


_ca_lock = threading.Lock()
_ca_bundle: Path | None = None
_aia_tried: set[str] = set()


def _issuer_certs(der: bytes, depth: int = 3) -> list[bytes]:
    """Follow AIA "CA Issuers" links from a certificate up to a self-signed root."""
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding
    from cryptography.x509.oid import AuthorityInformationAccessOID

    from cryptography.hazmat.primitives.serialization import pkcs7

    def parse(body: bytes) -> list:
        for loader in (lambda b: [x509.load_der_x509_certificate(b)],
                       lambda b: [x509.load_pem_x509_certificate(b)],
                       pkcs7.load_der_pkcs7_certificates,
                       pkcs7.load_pem_pkcs7_certificates):
            try:
                return loader(body)
            except ValueError:
                continue
        return []

    out = []
    cert = x509.load_der_x509_certificate(der)
    for _ in range(depth):
        if cert.issuer == cert.subject:
            break
        try:
            aia = cert.extensions.get_extension_for_class(x509.AuthorityInformationAccess).value
            urls = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
            body = requests.get(urls[0], timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}).content
        except (x509.ExtensionNotFound, IndexError, requests.RequestException):
            break
        # The issuer, but never a self-signed root: only roots already in the bundle are trusted.
        issuers = [c for c in parse(body) if c.subject == cert.issuer and c.issuer != c.subject]
        if not issuers:
            break
        cert = issuers[0]
        out.append(cert.public_bytes(Encoding.PEM))
    return out


def _add_missing_intermediates(url: str) -> bool:
    """Fetch the intermediates a server failed to send and add them to the CA bundle."""
    import socket
    import ssl
    import tempfile
    from urllib.parse import urlparse

    import certifi

    global _ca_bundle
    host = urlparse(url).hostname or ""
    with _ca_lock:
        if host in _aia_tried:
            return _ca_bundle is not None
        _aia_tried.add(host)
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE  # only to read the leaf certificate
            with socket.create_connection((host, urlparse(url).port or 443), timeout=TIMEOUT) as sock:
                with ctx.wrap_socket(sock, server_hostname=host) as tls:
                    leaf = tls.getpeercert(binary_form=True)
            pems = _issuer_certs(leaf)
        except Exception as exc:  # noqa: BLE001
            logging.warning("Could not fetch intermediates for %s: %s", host, exc)
            return _ca_bundle is not None
        if not pems:
            return _ca_bundle is not None
        if _ca_bundle is None:
            _ca_bundle = Path(tempfile.gettempdir()) / "saarthi-ca-bundle.pem"
            _ca_bundle.write_bytes(Path(certifi.where()).read_bytes())
        with _ca_bundle.open("ab") as f:
            for pem in pems:
                f.write(b"\n" + pem)
        return True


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
            resp = requests.get(url, headers=headers, timeout=TIMEOUT, verify=str(_ca_bundle) if _ca_bundle else True)
            if resp.status_code in (200, 304):
                return resp
            raise SyncError(f"HTTP {resp.status_code}")
        except requests.exceptions.SSLError as exc:
            last_exc = exc
            if sys.platform != "win32" and "CERTIFICATE_VERIFY_FAILED" in str(exc)                     and _add_missing_intermediates(url):
                continue  # retry straight away with the completed chain
            if attempt < RETRIES:
                time.sleep(2 * (attempt + 1))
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
    # Drop counters that change on every visit, so an unchanged page stays unchanged.
    text = "\n".join(ln for ln in lines if ln and not VOLATILE_LINE.match(ln))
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
