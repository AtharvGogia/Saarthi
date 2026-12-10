"""Weekly Cloud Run refresh job: sync sources, rebuild index, publish, and stage re-extractions.

    python refresh.py
    python refresh.py --force
    python refresh.py --reextract soil_health --dry-run
    python refresh.py --no-reextract
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(ROOT / "backend" / ".env")

import build_index  # noqa: E402
import cloud_data  # noqa: E402
import extract_records  # noqa: E402
from verify_structured import SOURCE_FOLDERS  # noqa: E402

FOLDER_TO_RECORDS: dict[str, list[str]] = {}
for _record_id, _folder in sorted(SOURCE_FOLDERS.items()):
    FOLDER_TO_RECORDS.setdefault(_folder, []).append(_record_id)


def strip_txt_header(text: str) -> str:
    """Drop the 'Source: ...\\n---\\n' header whose fetch date changes on every sync."""
    normalized = text.replace("\r\n", "\n")
    if normalized.startswith("Source:") and "\n---\n" in normalized[:1000]:
        return normalized.split("\n---\n", 1)[1]
    return normalized


def file_content_hash(path: Path) -> str:
    if path.suffix.lower() == ".txt":
        body = strip_txt_header(path.read_text(encoding="utf-8", errors="replace"))
        return hashlib.sha256(body.encode("utf-8")).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hash_schemes(schemes_dir: Path) -> dict[str, str]:
    """Return {relative_posix_path: sha256} for every document in data/schemes."""
    if not schemes_dir.is_dir():
        return {}
    hashes: dict[str, str] = {}
    for path in sorted(schemes_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.name.endswith(".part"):
            continue
        rel = path.relative_to(schemes_dir).as_posix()
        hashes[rel] = file_content_hash(path)
    return hashes


def diff_hashes(before: dict[str, str], after: dict[str, str]) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (added, modified, removed, changed_folders)."""
    added = sorted(k for k in after if k not in before)
    removed = sorted(k for k in before if k not in after)
    modified = sorted(k for k in after if k in before and after[k] != before[k])
    changed_files = added + modified + removed
    changed_folders = sorted({Path(k).parts[0] for k in changed_files if len(Path(k).parts) > 1})
    return added, modified, removed, changed_folders


def folders_to_records(folders: Iterable[str]) -> list[str]:
    """Map scheme document folders to structured record IDs (including nsap -> ignoaps, widow_pension)."""
    records: list[str] = []
    seen: set[str] = set()
    for folder in folders:
        for record_id in FOLDER_TO_RECORDS.get(folder, [folder]):
            if record_id not in seen:
                seen.add(record_id)
                records.append(record_id)
    return records


def compute_changed_fields(current: dict, candidate: dict) -> list[str]:
    changed: list[str] = []
    all_top = sorted(set(current) | set(candidate))
    for key in all_top:
        if key in ("fields", "eligibility"):
            cur_sub = current.get(key) if isinstance(current.get(key), dict) else {}
            cand_sub = candidate.get(key) if isinstance(candidate.get(key), dict) else {}
            for sub_key in sorted(set(cur_sub) | set(cand_sub)):
                if cur_sub.get(sub_key) != cand_sub.get(sub_key):
                    changed.append(f"{key}.{sub_key}")
        elif current.get(key) != candidate.get(key):
            changed.append(key)
    return changed


def _download_structured(current_version: str, root: Path, bucket) -> int:
    """Download versions/<current>/data/structured into root/data/structured, replacing it."""
    prefix = f"versions/{current_version}/data/structured"
    blobs = list(bucket.list_blobs(prefix=prefix + "/"))
    if not blobs:
        return 0
    structured_dir = root / "data" / "structured"
    if structured_dir.exists():
        shutil.rmtree(structured_dir)
    return cloud_data.download(prefix, root=structured_dir, bucket=bucket)


def _max_reextract() -> int:
    raw = os.getenv("MAX_REEXTRACT", "3")
    try:
        return max(0, int(raw))
    except ValueError:
        return 3


def run_sync() -> int:
    proc = subprocess.run([sys.executable, "sync_sources.py"], cwd=str(BACKEND_DIR))
    return proc.returncode


def run_refresh(
    args: argparse.Namespace,
    *,
    root: Path = ROOT,
    bucket=None,
) -> int:
    # a. Require DATA_BUCKET.
    if bucket is None:
        bucket_name = os.getenv("DATA_BUCKET") or cloud_data.BUCKET
        if not bucket_name:
            print("Error: DATA_BUCKET environment variable is required.", file=sys.stderr)
            return 1
        bucket = cloud_data._bucket(bucket_name)

    # b. Download state/ into repo root, replacing state_paths().
    state_count = cloud_data.download("state", root=root, bucket=bucket, replace=cloud_data.state_paths())
    if state_count == 0:
        print("Error: state/ in DATA_BUCKET is empty; seed state/ before running refresh.", file=sys.stderr)
        return 1
    print(f"Downloaded {state_count} file(s) from state/.")

    # c. Download versions/<read_current()>/data/structured, replacing data/structured.
    current_version = cloud_data.read_current(bucket=bucket)
    if current_version:
        rec_count = _download_structured(current_version, root, bucket)
        print(f"Downloaded {rec_count} structured file(s) from versions/{current_version}/data/structured.")
    else:
        print("Warning: CURRENT is not set in bucket; keeping local data/structured.")

    # d. Record content hashes of every file in data/schemes.
    schemes_dir = root / "data" / "schemes"
    before_hashes = hash_schemes(schemes_dir)

    # e. Run sync_sources.py.
    sync_rc = run_sync()
    if sync_rc == 1:
        print("Warning: sync_sources.py exited with code 1 (some documents failed); continuing.")
    elif sync_rc != 0:
        print(f"Error: sync_sources.py failed with exit code {sync_rc}; aborting.", file=sys.stderr)
        return sync_rc

    # f. Compute changed, added, removed files and changed folders.
    after_hashes = hash_schemes(schemes_dir)
    added, modified, removed, changed_folders = diff_hashes(before_hashes, after_hashes)
    has_changes = bool(added or modified or removed)
    print(
        f"Sync diff: {len(added)} added, {len(modified)} modified, {len(removed)} removed; "
        f"changed folders: {changed_folders or '(none)'}"
    )

    extra_reextract = list(args.reextract or [])

    # g. No document changes and no --force (and no explicit --reextract).
    if not has_changes and not args.force and not extra_reextract:
        if not args.dry_run:
            cloud_data.upload("state", ["sources/manifest.lock.json"], root=root, bucket=bucket)
        print("No document changes")
        return 0

    # h. Rebuild index, upload state, and publish if documents changed or --force was given.
    published_version: str | None = None
    if has_changes or args.force:
        build_index.build()
        if not args.dry_run:
            n_state = cloud_data.upload("state", cloud_data.state_paths(), root=root, bucket=bucket)
            print(f"Uploaded {n_state} file(s) to state/.")
            published_version = cloud_data.publish(root=root, switch=True, bucket=bucket)
        else:
            published_version = cloud_data.new_version()
            print(f"[dry-run] Skipping state upload and publish (would use version {published_version}).")
    else:
        if not args.dry_run:
            cloud_data.upload("state", ["sources/manifest.lock.json"], root=root, bucket=bucket)
        published_version = current_version or cloud_data.new_version()

    # Re-extract changed folders + explicit --reextract IDs (never auto-published).
    report_records: dict[str, dict] = {}
    skipped: list[str] = []
    if not args.no_reextract:
        candidates = folders_to_records(changed_folders)
        for rid in extra_reextract:
            if rid not in candidates:
                candidates.append(rid)

        cap = _max_reextract()
        to_run = candidates[:cap]
        skipped = candidates[cap:]
        if skipped:
            print(f"MAX_REEXTRACT={cap}: skipping {len(skipped)} record(s): {', '.join(skipped)}")

        for record_id in to_run:
            current_path = root / "data" / "structured" / f"{record_id}.json"
            if not current_path.is_file():
                msg = f"No existing structured record at {current_path}; skipping re-extraction."
                print(msg)
                report_records[record_id] = {"status": "failed", "errors": [msg], "changed_fields": []}
                continue
            current_data = json.loads(current_path.read_text(encoding="utf-8"))
            try:
                candidate, errors = extract_records.extract(record_id)
            except Exception as exc:
                print(f"Re-extraction failed for {record_id}: {exc}")
                report_records[record_id] = {
                    "status": "failed",
                    "errors": [f"extraction error: {exc}"],
                    "changed_fields": [],
                }
                continue

            current_pretty = json.dumps(current_data, indent=2, ensure_ascii=False) + "\n"
            candidate_pretty = json.dumps(candidate, indent=2, ensure_ascii=False) + "\n"
            diff_text = "".join(
                difflib.unified_diff(
                    current_pretty.splitlines(keepends=True),
                    candidate_pretty.splitlines(keepends=True),
                    fromfile=f"current/{record_id}.json",
                    tofile=f"candidate/{record_id}.json",
                )
            )
            changed_fields = compute_changed_fields(current_data, candidate)
            status = "verified" if not errors else "failed"
            report_records[record_id] = {
                "status": status,
                "errors": errors,
                "changed_fields": changed_fields,
            }
            print(f"Re-extracted {record_id}: {status} ({len(errors)} error(s), {len(changed_fields)} changed field(s))")

            if not args.dry_run:
                bucket.blob(f"review/{published_version}/{record_id}.json").upload_from_string(candidate_pretty)
                bucket.blob(f"review/{published_version}/{record_id}.diff").upload_from_string(diff_text)

        if (to_run or skipped) and not args.dry_run:
            report_payload = json.dumps(
                {"version": published_version, "records": report_records, "skipped": skipped},
                indent=2,
                ensure_ascii=False,
            ) + "\n"
            bucket.blob(f"review/{published_version}/report.json").upload_from_string(report_payload)

    verified_n = sum(1 for r in report_records.values() if r["status"] == "verified")
    failed_n = sum(1 for r in report_records.values() if r["status"] != "verified")
    print(
        f"Refresh complete: version={published_version}, "
        f"reextracted={len(report_records)} ({verified_n} verified, {failed_n} failed), "
        f"skipped={len(skipped)}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="rebuild and publish even without changes")
    ap.add_argument("--reextract", action="append", default=[], metavar="ID", help="re-extract this record id (repeatable)")
    ap.add_argument("--no-reextract", action="store_true", help="skip LLM record re-extraction")
    ap.add_argument("--dry-run", action="store_true", help="do not upload or publish")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run_refresh(args)


if __name__ == "__main__":
    raise SystemExit(main())
