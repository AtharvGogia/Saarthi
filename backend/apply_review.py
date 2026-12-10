"""Approve staged re-extracted scheme records, verify, translate, and publish.

    python backend/apply_review.py <version>
    python backend/apply_review.py <version> --only soil_health pm_kisan
    python backend/apply_review.py <version> --no-publish
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(ROOT / "backend" / ".env")

import cloud_data  # noqa: E402


def _show_diff(record_id: str, candidate_path: Path, diff_path: Path, structured_dir: Path) -> None:
    if diff_path.is_file():
        diff_text = diff_path.read_text(encoding="utf-8")
    else:
        current_path = structured_dir / f"{record_id}.json"
        current_text = current_path.read_text(encoding="utf-8") if current_path.is_file() else ""
        candidate_text = candidate_path.read_text(encoding="utf-8")
        diff_text = "".join(
            difflib.unified_diff(
                current_text.splitlines(keepends=True),
                candidate_text.splitlines(keepends=True),
                fromfile=f"current/{record_id}.json",
                tofile=f"candidate/{record_id}.json",
            )
        )
    print(diff_text if diff_text.strip() else "(no changes)")


def _confirm(record_id: str) -> bool:
    try:
        answer = input(f"Approve {record_id}? [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def _run_verify() -> int:
    return subprocess.run([sys.executable, str(BACKEND_DIR / "verify_structured.py")], cwd=str(ROOT)).returncode


def _run_translate() -> int:
    return subprocess.run([sys.executable, str(BACKEND_DIR / "translate_records.py")], cwd=str(ROOT)).returncode


def apply_review(
    args: argparse.Namespace,
    *,
    root: Path = ROOT,
    bucket=None,
) -> int:
    if bucket is None:
        bucket_name = os.getenv("DATA_BUCKET") or cloud_data.BUCKET
        if not bucket_name:
            print("Error: DATA_BUCKET environment variable is required.", file=sys.stderr)
            return 1
        bucket = cloud_data._bucket(bucket_name)

    structured_dir = root / "data" / "structured"

    with tempfile.TemporaryDirectory(prefix="saarthi-review-") as tmp:
        review_dir = Path(tmp)
        n = cloud_data.download(f"review/{args.version}", root=review_dir, bucket=bucket)
        if n == 0:
            print(f"Error: no review files found under review/{args.version}/.", file=sys.stderr)
            return 1

        report: dict = {}
        report_path = review_dir / "report.json"
        if report_path.is_file():
            try:
                report = json.loads(report_path.read_text(encoding="utf-8")).get("records", {})
            except ValueError:
                report = {}

        candidates = {
            p.stem: p for p in sorted(review_dir.glob("*.json")) if p.name != "report.json"
        }
        if not candidates:
            print(f"Error: no candidate JSON files found under review/{args.version}/.", file=sys.stderr)
            return 1

        selected_ids = list(candidates)
        if args.only:
            missing = [rid for rid in args.only if rid not in candidates]
            if missing:
                print(
                    f"Error: requested record(s) not found in review/{args.version}/: {', '.join(missing)}",
                    file=sys.stderr,
                )
                return 1
            selected_ids = list(dict.fromkeys(args.only))

        approved: list[tuple[str, Path]] = []
        for record_id in selected_ids:
            info = report.get(record_id)
            status_line = f" [{info.get('status')}]" if isinstance(info, dict) and info.get("status") else ""
            print(f"\n=== {record_id}{status_line} ===")
            if isinstance(info, dict) and info.get("errors"):
                for err in info["errors"]:
                    print(f"  ! {err}")
            _show_diff(record_id, candidates[record_id], review_dir / f"{record_id}.diff", structured_dir)
            if args.yes or _confirm(record_id):
                approved.append((record_id, candidates[record_id]))
            else:
                print(f"Skipped {record_id}.")

        if not approved:
            print("No candidates approved.")
            return 0

        # Back up existing records before copying so verify failure leaves the repo clean.
        backups: dict[Path, bytes | None] = {}
        structured_dir.mkdir(parents=True, exist_ok=True)
        for record_id, cand_path in approved:
            dest = structured_dir / f"{record_id}.json"
            backups[dest] = dest.read_bytes() if dest.exists() else None
            shutil.copy2(cand_path, dest)
            print(f"Copied {record_id}.json into {dest}")

    # Verify all structured records.
    verify_rc = _run_verify()
    if verify_rc != 0:
        print("Error: verify_structured.py failed; restoring previous files and aborting.", file=sys.stderr)
        for dest, previous in backups.items():
            if previous is None:
                dest.unlink(missing_ok=True)
            else:
                dest.write_bytes(previous)
        return 1

    # Translate new display strings.
    translate_rc = _run_translate()
    if translate_rc == 1:
        print("Warning: translate_records.py left some strings untranslated (cards fall back to English).")
    elif translate_rc != 0:
        print(f"Error: translate_records.py failed with exit code {translate_rc}; aborting.", file=sys.stderr)
        return translate_rc

    if args.no_publish:
        print("Skipping publish (--no-publish). Remember to commit data/structured/ to git.")
        return 0

    current_version = cloud_data.read_current(bucket=bucket)
    if not current_version:
        print("Error: CURRENT is not set in bucket; cannot assemble publish snapshot.", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="saarthi-publish-") as tmp_pub:
        temp_root = Path(tmp_pub)
        shutil.copytree(structured_dir, temp_root / "data" / "structured")

        idx_n = cloud_data.download(
            f"versions/{current_version}/data/index",
            root=temp_root / "data" / "index",
            bucket=bucket,
        )
        if idx_n == 0:
            print(f"Error: no index files found in versions/{current_version}/data/index.", file=sys.stderr)
            return 1

        src_n = cloud_data.download(
            f"versions/{current_version}/sources",
            root=temp_root / "sources",
            bucket=bucket,
        )
        if src_n == 0 or not (temp_root / "sources" / "manifest.lock.json").is_file():
            print(f"Error: manifest.lock.json not found in versions/{current_version}/sources.", file=sys.stderr)
            return 1

        new_version = cloud_data.publish(root=temp_root, switch=True, bucket=bucket)
        print(f"Published approved records as version {new_version}. Remember to commit data/structured/ to git.")

    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", help="review version to apply (under review/<version>/)")
    ap.add_argument("--only", nargs="+", metavar="ID", help="only review/apply these record IDs")
    ap.add_argument("--no-publish", action="store_true", help="update local data/structured and translations without publishing")
    ap.add_argument("-y", "--yes", action="store_true", help="approve all selected candidates without prompting")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return apply_review(args)


if __name__ == "__main__":
    raise SystemExit(main())
