"""Build the document search index and save it to data/index/.

    python backend/build_index.py           # build if documents or model changed
    python backend/build_index.py --force   # rebuild from scratch

Chunk embeddings are cached by content hash, so after a source sync only new or
changed text is sent to the embedding API. The server loads the saved index on
startup instead of embedding everything again.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / "backend" / ".env")

from langchain_community.vectorstores import FAISS  # noqa: E402
from langchain_core.documents import Document  # noqa: E402

from embeddings import EMBED_MODEL, EMBED_PROVIDER, make_embeddings, model_slug  # noqa: E402

SCHEMES_DIR = ROOT / "data" / "schemes"
INDEX_ROOT = ROOT / "data" / "index"
LOCK_FILE = ROOT / "sources" / "manifest.lock.json"
CHUNK_SIZE, CHUNK_OVERLAP = 1000, 200
PAGE_MARKER = re.compile(r"^\[Page (\d+)\][^\n]*$", re.MULTILINE)


def index_dir() -> Path:
    return INDEX_ROOT / model_slug()


def _doc_urls() -> dict[str, dict]:
    """local_path -> {url, official} from the sync lock file."""
    try:
        docs = json.loads(LOCK_FILE.read_text(encoding="utf-8"))["documents"]
    except (OSError, ValueError, KeyError):
        return {}
    return {
        Path(d["local_path"]).as_posix(): {"url": d.get("url"), "official": d.get("official", True)}
        for d in docs.values() if d.get("local_path")
    }


def _pdf_pages(path: Path):
    from pypdf import PdfReader
    for i, page in enumerate(PdfReader(str(path)).pages):
        try:
            text = page.extract_text() or ""
        except Exception:  # one broken page must not drop the document
            continue
        yield i + 1, text


def _header_url(path: Path) -> str | None:
    """URL from the "Source:" header of a text file that is not in the sync lock,
    e.g. a transcription of an image-only official PDF."""
    with path.open(encoding="utf-8") as f:
        first = f.readline().strip()
    url = first.removeprefix("Source:").strip() if first.startswith("Source:") else ""
    return url if url.startswith("https://") else None


def _txt_pages(path: Path):
    text = path.read_text(encoding="utf-8")
    if text.startswith("Source:") and "\n---\n" in text[:1000]:
        text = text.split("\n---\n", 1)[1]  # drop the sync header (its fetch date changes daily)
    parts = PAGE_MARKER.split(text)
    if len(parts) == 1:
        yield None, text
        return
    if parts[0].strip():
        yield None, parts[0]
    for i in range(1, len(parts), 2):
        yield int(parts[i]), parts[i + 1]


def load_chunks() -> list[Document]:
    # Imported here: it pulls in transformers/torch, which is slow and only needed for rebuilds.
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    urls = _doc_urls()
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for path in sorted(SCHEMES_DIR.rglob("*")):
        if path.suffix not in (".pdf", ".txt"):
            continue
        rel = path.relative_to(ROOT).as_posix()
        url = urls.get(rel, {}).get("url") or (_header_url(path) if path.suffix == ".txt" else None)
        meta_base = {
            "scheme": path.parent.name,
            "filename": path.name,
            "url": url,
            "official": urls.get(rel, {}).get("official", True),
        }
        try:
            pages = list(_pdf_pages(path) if path.suffix == ".pdf" else _txt_pages(path))
        except Exception as e:
            print(f"  skipped {rel}: {e}")
            continue
        for page, text in pages:
            for piece in splitter.split_text(text):
                if len(piece.strip()) >= 50:
                    chunks.append(Document(page_content=piece, metadata={**meta_base, "page": page}))
    return chunks


def files_hash() -> str:
    """Fingerprint of the source files plus chunking settings: cheap enough to run at every startup."""
    h = hashlib.sha256(f"{CHUNK_SIZE}/{CHUNK_OVERLAP}/v2".encode())
    for path in sorted(SCHEMES_DIR.rglob("*")):
        if path.suffix in (".pdf", ".txt"):
            h.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
            h.update(hashlib.sha256(path.read_bytes()).digest())
    if LOCK_FILE.exists():  # URLs shown with sources come from here
        h.update(hashlib.sha256(LOCK_FILE.read_bytes()).digest())
    return h.hexdigest()


def _cache_path() -> Path:
    return INDEX_ROOT / f"embed_cache.{model_slug()}.npz"


def _load_cache() -> dict[str, np.ndarray]:
    try:
        data = np.load(_cache_path(), allow_pickle=False)
        return dict(zip(data["keys"].tolist(), data["vectors"]))
    except (OSError, KeyError, ValueError):
        return {}


def _save_cache(cache: dict[str, np.ndarray]) -> None:
    INDEX_ROOT.mkdir(parents=True, exist_ok=True)
    keys = list(cache)
    np.savez_compressed(_cache_path(), keys=np.array(keys), vectors=np.stack([cache[k] for k in keys]))


def load_saved() -> FAISS:
    """Load the saved index without checking the documents (used when serving from a
    published data snapshot, which ships the index but not the source documents)."""
    out = index_dir()
    meta_path = out / "meta.json"
    if not meta_path.exists():
        raise RuntimeError(f"No saved index at {out}. Build it with `python backend/build_index.py`.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    print(f"Loaded saved index ({meta['chunks']} chunks, {meta['model']}, built {meta.get('built_at')}).")
    return FAISS.load_local(str(out), make_embeddings(), allow_dangerous_deserialization=True)


def build(force: bool = False, verbose: bool = True) -> FAISS:
    """Return an up-to-date index, rebuilding (incrementally) only when needed."""
    log = print if verbose else (lambda *a, **k: None)
    embeddings = make_embeddings()
    digest = files_hash()
    out = index_dir()
    meta_path = out / "meta.json"

    if not force and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("files_hash") == digest:
            log(f"Index up to date ({meta['chunks']} chunks, {meta['model']}).")
            return FAISS.load_local(str(out), embeddings, allow_dangerous_deserialization=True)

    t0 = time.time()
    chunks = load_chunks()
    if not chunks:
        raise RuntimeError("No documents in data/schemes. Run `python backend/sync_sources.py` first.")
    cache = {} if force else _load_cache()
    keys = [hashlib.sha256(c.page_content.encode("utf-8")).hexdigest() for c in chunks]
    missing = sorted({k for k in keys if k not in cache})
    log(f"{len(chunks)} chunks; embedding {len(missing)} new with {EMBED_PROVIDER}:{EMBED_MODEL}...")
    if missing:
        text_of = {k: c.page_content for k, c in zip(keys, chunks)}
        vectors = embeddings.embed_documents([text_of[k] for k in missing])
        for k, v in zip(missing, vectors):
            cache[k] = np.asarray(v, dtype=np.float32)
        _save_cache({k: cache[k] for k in set(keys)})  # also drops vectors of removed text

    store = FAISS.from_embeddings(
        [(c.page_content, cache[k].tolist()) for c, k in zip(chunks, keys)],
        embeddings,
        metadatas=[c.metadata for c in chunks],
    )
    out.mkdir(parents=True, exist_ok=True)
    store.save_local(str(out))
    meta_path.write_text(json.dumps({
        "provider": EMBED_PROVIDER, "model": EMBED_MODEL, "chunks": len(chunks),
        "files_hash": digest, "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }, indent=2), encoding="utf-8")
    log(f"Index saved to {out.relative_to(ROOT)} in {time.time() - t0:.0f}s.")
    return store


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="ignore the cache and rebuild everything")
    args = ap.parse_args()
    try:
        build(force=args.force)
    except Exception as e:
        print(f"Index build failed: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
