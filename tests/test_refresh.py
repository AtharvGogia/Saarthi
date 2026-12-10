"""Offline tests for refresh.py, extract_records.py, apply_review.py, and verify_record."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import apply_review
import cloud_data
import extract_records
import refresh
import verify_structured


class FakeBlob:
    def __init__(self, store: dict[str, bytes], name: str):
        self._store = store
        self.name = name

    def exists(self) -> bool:
        return self.name in self._store

    def upload_from_filename(self, filename: str) -> None:
        self._store[self.name] = Path(filename).read_bytes()

    def upload_from_string(self, data: str | bytes) -> None:
        self._store[self.name] = data.encode("utf-8") if isinstance(data, str) else bytes(data)

    def download_to_filename(self, filename: str) -> None:
        Path(filename).write_bytes(self._store[self.name])

    def download_as_text(self) -> str:
        return self._store[self.name].decode("utf-8")


class FakeBucket:
    def __init__(self, initial: dict[str, bytes | str] | None = None):
        self.store: dict[str, bytes] = {}
        for k, v in (initial or {}).items():
            self.store[k] = v.encode("utf-8") if isinstance(v, str) else bytes(v)

    def blob(self, name: str) -> FakeBlob:
        return FakeBlob(self.store, name)

    def list_blobs(self, prefix: str = "") -> list[FakeBlob]:
        return [FakeBlob(self.store, k) for k in sorted(self.store) if k.startswith(prefix)]


def _sample_record(record_id: str, doc: str = "guide.txt", quote: str = "Eligible for all farmers.") -> dict:
    return {
        "id": record_id,
        "name": record_id.upper(),
        "full_name": f"{record_id} Scheme",
        "category": "Agriculture",
        "status": "active",
        "fields": {
            "summary": {"value": "Summary text.", "quote": quote, "doc": doc, "page": None},
            "benefit": {"value": None, "quote": None, "doc": None, "page": None},
            "benefit_amount_inr": {"value": None, "quote": None, "doc": None, "page": None},
            "payment_schedule": {"value": None, "quote": None, "doc": None, "page": None},
            "who_is_eligible": {"value": "All farmers.", "quote": quote, "doc": doc, "page": None},
            "how_to_apply": {"value": None, "quote": None, "doc": None, "page": None},
            "documents_required": [],
            "exclusions": [],
            "helpline_or_portal": {"value": None, "quote": None, "doc": None, "page": None},
        },
        "eligibility": {
            "occupations": ["farmer"],
            "max_income": None,
            "min_land_acres": None,
            "max_land_acres": None,
            "requires_land": None,
            "min_age": None,
            "max_age": None,
            "genders": None,
            "states": None,
            "bpl_or_secc_required": None,
            "no_restriction": ["states"],
            "unknown": [
                "max_income",
                "min_land_acres",
                "max_land_acres",
                "requires_land",
                "min_age",
                "max_age",
                "genders",
                "bpl_or_secc_required",
            ],
            "evidence": {
                "occupations": {"quote": quote, "doc": doc, "page": None},
                "states": {"quote": quote, "doc": doc, "page": None},
            },
        },
        "not_found": ["benefit", "benefit_amount_inr", "payment_schedule", "how_to_apply"],
        "notes": "",
    }


def _seed_bucket(folders: list[str], version: str = "20260101-000000") -> FakeBucket:
    slug = cloud_data._slug()
    initial: dict[str, bytes | str] = {
        "CURRENT": version,
        "state/sources/manifest.lock.json": json.dumps({"documents": {}}),
        f"state/data/index/embed_cache.{slug}.npz": b"fake-cache",
        f"versions/{version}/sources/manifest.lock.json": json.dumps({"documents": {}}),
        f"versions/{version}/data/index/{slug}/meta.json": json.dumps({"chunks": 1}),
    }
    for folder in folders:
        initial[f"state/data/schemes/{folder}/doc.txt"] = (
            "Source: https://example.gov.in\n"
            "Fetched: 2026-01-01\n"
            "---\n"
            "Eligible for all farmers.\n"
        )
        for rid in refresh.folders_to_records([folder]):
            initial[f"versions/{version}/data/structured/{rid}.json"] = json.dumps(_sample_record(rid, doc="doc.txt"))
    return FakeBucket(initial)


# --- 1. Change detection ignores .txt header-only changes ---

def test_txt_header_only_change_is_ignored(tmp_path: Path):
    schemes = tmp_path / "schemes"
    doc = schemes / "pm_kisan" / "faq.txt"
    doc.parent.mkdir(parents=True)
    doc.write_text(
        "Source: https://pmkisan.gov.in/faq\n"
        "Title: FAQ\n"
        "Scheme: PM-KISAN\n"
        "Fetched: 2026-01-01\n"
        "---\n"
        "Body text that did not change.\n",
        encoding="utf-8",
    )
    before = refresh.hash_schemes(schemes)

    # Change only the Fetched date in the header.
    doc.write_text(
        "Source: https://pmkisan.gov.in/faq\n"
        "Title: FAQ\n"
        "Scheme: PM-KISAN\n"
        "Fetched: 2026-12-10\n"
        "---\n"
        "Body text that did not change.\n",
        encoding="utf-8",
    )
    after_header_only = refresh.hash_schemes(schemes)
    assert refresh.diff_hashes(before, after_header_only) == ([], [], [], [])

    # Now change the body after ---.
    doc.write_text(
        "Source: https://pmkisan.gov.in/faq\n"
        "Title: FAQ\n"
        "Scheme: PM-KISAN\n"
        "Fetched: 2026-12-10\n"
        "---\n"
        "Updated body text with new benefit amount.\n",
        encoding="utf-8",
    )
    after_body_change = refresh.hash_schemes(schemes)
    added, modified, removed, folders = refresh.diff_hashes(before, after_body_change)
    assert added == []
    assert removed == []
    assert modified == ["pm_kisan/faq.txt"]
    assert folders == ["pm_kisan"]


# --- 2. No-change path makes no model or embedding call ---

def test_no_change_path_makes_no_model_or_embedding_call(tmp_path: Path, monkeypatch, capsys):
    bucket = _seed_bucket(["soil_health"])

    def fake_sync():
        # Update only the .txt fetch date and the lock file.
        txt = tmp_path / "data" / "schemes" / "soil_health" / "doc.txt"
        txt.write_text(
            "Source: https://example.gov.in\n"
            "Fetched: 2026-12-10\n"
            "---\n"
            "Eligible for all farmers.\n",
            encoding="utf-8",
        )
        lock = tmp_path / "sources" / "manifest.lock.json"
        lock.write_text(json.dumps({"synced_at": "2026-12-10T00:00:00+00:00", "documents": {}}), encoding="utf-8")
        return 0

    mock_build = MagicMock()
    mock_extract = MagicMock()
    mock_publish = MagicMock()
    monkeypatch.setattr(refresh, "run_sync", fake_sync)
    monkeypatch.setattr(refresh.build_index, "build", mock_build)
    monkeypatch.setattr(refresh.extract_records, "extract", mock_extract)
    monkeypatch.setattr(refresh.cloud_data, "publish", mock_publish)

    args = refresh.build_parser().parse_args([])
    rc = refresh.run_refresh(args, root=tmp_path, bucket=bucket)

    assert rc == 0
    assert "No document changes" in capsys.readouterr().out
    mock_build.assert_not_called()
    mock_extract.assert_not_called()
    mock_publish.assert_not_called()

    # Only the lock file should have been updated in state/.
    saved_lock = json.loads(bucket.blob("state/sources/manifest.lock.json").download_as_text())
    assert saved_lock["synced_at"] == "2026-12-10T00:00:00+00:00"
    assert not any(b.name.startswith("review/") for b in bucket.list_blobs())


# --- 3. Folder-to-record mapping, including nsap ---

def test_folder_to_record_mapping_includes_nsap():
    assert refresh.folders_to_records(["nsap"]) == ["ignoaps", "widow_pension"]
    assert refresh.folders_to_records(["soil_health", "nsap", "pm_kisan"]) == [
        "soil_health",
        "ignoaps",
        "widow_pension",
        "pm_kisan",
    ]
    # Deduplicates while preserving order.
    assert refresh.folders_to_records(["nsap", "ignoaps", "soil_health", "soil_health"]) == [
        "ignoaps",
        "widow_pension",
        "soil_health",
    ]


# --- 4. MAX_REEXTRACT cap & review staging without auto-publishing candidates ---

def test_max_reextract_cap_and_review_uploads(tmp_path: Path, monkeypatch, capsys):
    folders = ["alpha", "beta", "gamma", "nsap"]  # maps to 5 records: alpha, beta, gamma, ignoaps, widow_pension
    bucket = _seed_bucket(folders)
    monkeypatch.setenv("MAX_REEXTRACT", "2")

    def fake_sync():
        for folder in folders:
            doc = tmp_path / "data" / "schemes" / folder / "doc.txt"
            doc.write_text(
                "Source: https://example.gov.in\n"
                "Fetched: 2026-12-10\n"
                "---\n"
                f"Updated body for {folder}.\n",
                encoding="utf-8",
            )
        return 1  # partial failure should log and continue

    slug = cloud_data._slug()

    def fake_build():
        idx_dir = tmp_path / "data" / "index" / slug
        idx_dir.mkdir(parents=True, exist_ok=True)
        (idx_dir / "meta.json").write_text(json.dumps({"chunks": 5}), encoding="utf-8")

    extracted_ids: list[str] = []

    def fake_extract(record_id: str):
        extracted_ids.append(record_id)
        cand = _sample_record(record_id, doc="doc.txt")
        cand["notes"] = "Updated by candidate"
        return cand, []

    monkeypatch.setattr(refresh, "run_sync", fake_sync)
    monkeypatch.setattr(refresh.build_index, "build", fake_build)
    monkeypatch.setattr(refresh.extract_records, "extract", fake_extract)
    monkeypatch.setattr(refresh.cloud_data, "new_version", lambda: "20261210-120000")
    monkeypatch.setattr(refresh.cloud_data, "switch_service", lambda ver, b: b.blob("CURRENT").upload_from_string(ver))

    args = refresh.build_parser().parse_args([])
    rc = refresh.run_refresh(args, root=tmp_path, bucket=bucket)

    assert rc == 0
    assert extracted_ids == ["alpha", "beta"]
    out = capsys.readouterr().out
    assert "skipping 3 record(s): gamma, ignoaps, widow_pension" in out

    # Review artifacts uploaded for the 2 extracted records + report.json.
    assert bucket.blob("review/20261210-120000/alpha.json").exists()
    assert bucket.blob("review/20261210-120000/alpha.diff").exists()
    assert bucket.blob("review/20261210-120000/beta.json").exists()
    assert bucket.blob("review/20261210-120000/beta.diff").exists()
    assert not bucket.blob("review/20261210-120000/gamma.json").exists()

    report = json.loads(bucket.blob("review/20261210-120000/report.json").download_as_text())
    assert set(report["records"]) == {"alpha", "beta"}
    assert report["records"]["alpha"]["status"] == "verified"
    assert "notes" in report["records"]["alpha"]["changed_fields"]
    assert report["skipped"] == ["gamma", "ignoaps", "widow_pension"]

    # Published version must still have the ORIGINAL record, NOT the candidate.
    published_alpha = json.loads(
        bucket.blob("versions/20261210-120000/data/structured/alpha.json").download_as_text()
    )
    assert published_alpha["notes"] == ""


def test_refresh_fails_on_empty_state(tmp_path: Path, capsys):
    bucket = FakeBucket({})
    args = refresh.build_parser().parse_args([])
    rc = refresh.run_refresh(args, root=tmp_path, bucket=bucket)
    assert rc == 1
    assert "empty" in capsys.readouterr().err.lower()


# --- 5. extract_records JSON parsing and document text truncation ---

@pytest.mark.parametrize(
    "raw, expected",
    [
        ('{"id": "soil_health", "ok": true}', {"id": "soil_health", "ok": True}),
        ('```json\n{"id": "soil_health"}\n```', {"id": "soil_health"}),
        ('<think>reasoning here</think>\nHere is the JSON:\n{"id": "soil_health", "n": 1}\nDone.', {"id": "soil_health", "n": 1}),
        ('Prefix text ```\n{"nested": {"a": 1}}\n``` suffix', {"nested": {"a": 1}}),
    ],
)
def test_parse_json_object_variants(raw: str, expected: dict):
    assert extract_records.parse_json_object(raw) == expected


def test_parse_json_object_rejects_invalid():
    with pytest.raises(ValueError):
        extract_records.parse_json_object("no json here at all")
    with pytest.raises(ValueError):
        extract_records.parse_json_object("[1, 2, 3]")


def test_load_scheme_documents_prefers_recent_and_truncates(tmp_path: Path, capsys):
    scheme_dir = tmp_path / "data" / "schemes" / "demo"
    scheme_dir.mkdir(parents=True)

    old_doc = scheme_dir / "old.txt"
    old_doc.write_text(
        "Source: https://example.gov.in/old\nFetched: 2025-01-01\n---\n" + ("OLD " * 200),
        encoding="utf-8",
    )
    new_doc = scheme_dir / "new.txt"
    new_doc.write_text(
        "Source: https://example.gov.in/new\nFetched: 2026-12-01\n---\n" + ("NEW " * 100),
        encoding="utf-8",
    )

    lock_path = tmp_path / "sources" / "manifest.lock.json"
    lock_path.parent.mkdir(parents=True)
    lock_path.write_text(
        json.dumps(
            {
                "documents": {
                    "old": {"local_path": "data/schemes/demo/old.txt", "fetched_at": "2025-01-01T00:00:00+00:00"},
                    "new": {"local_path": "data/schemes/demo/new.txt", "fetched_at": "2026-12-01T00:00:00+00:00"},
                }
            }
        ),
        encoding="utf-8",
    )

    text, cuts = extract_records.load_scheme_documents("demo", max_chars=500, root=tmp_path)
    assert len(text) <= 500
    # Header must be dropped.
    assert "Source:" not in text
    assert "Fetched:" not in text
    # Most recently fetched document comes first and is kept in full.
    assert text.startswith("=== doc: new.txt ===")
    assert "NEW NEW" in text
    # Older doc was truncated or omitted, and logged.
    assert cuts
    assert any("old.txt" in note for note in cuts)
    assert "old.txt" in capsys.readouterr().out


def test_verify_record_valid_and_invalid(tmp_path: Path):
    scheme_dir = tmp_path / "demo"
    scheme_dir.mkdir()
    (scheme_dir / "guide.txt").write_text("Eligible for all farmers.\n", encoding="utf-8")

    rec = _sample_record("demo", doc="guide.txt", quote="Eligible for all farmers.")
    assert verify_structured.verify_record(rec, record_id="demo", sources_dir=tmp_path) == []

    bad = _sample_record("demo", doc="guide.txt", quote="This quote does not exist.")
    errs = verify_structured.verify_record(bad, record_id="demo", sources_dir=tmp_path)
    assert errs
    assert any("quote not found" in e for e in errs)


def test_apply_review_publishes_with_current_index(tmp_path: Path, monkeypatch):
    bucket = _seed_bucket(["soil_health"], version="20260101-000000")
    # Prepare local repo data/structured with the old record.
    structured = tmp_path / "data" / "structured"
    structured.mkdir(parents=True)
    old_rec = _sample_record("soil_health", doc="doc.txt")
    (structured / "soil_health.json").write_text(json.dumps(old_rec, indent=2), encoding="utf-8")

    # Stage a candidate in review/20261210-120000/.
    cand_rec = _sample_record("soil_health", doc="doc.txt")
    cand_rec["notes"] = "Approved update"
    bucket.blob("review/20261210-120000/soil_health.json").upload_from_string(json.dumps(cand_rec, indent=2))
    bucket.blob("review/20261210-120000/soil_health.diff").upload_from_string("--- old\n+++ new\n")

    monkeypatch.setattr(apply_review, "_run_verify", lambda: 0)
    monkeypatch.setattr(apply_review, "_run_translate", lambda: 0)
    monkeypatch.setattr(apply_review.cloud_data, "new_version", lambda: "20261210-130000")
    monkeypatch.setattr(
        apply_review.cloud_data,
        "switch_service",
        lambda ver, b: b.blob("CURRENT").upload_from_string(ver),
    )

    args = apply_review.build_parser().parse_args(["20261210-120000", "--only", "soil_health", "--yes"])
    rc = apply_review.apply_review(args, root=tmp_path, bucket=bucket)

    assert rc == 0
    assert json.loads((structured / "soil_health.json").read_text(encoding="utf-8"))["notes"] == "Approved update"
    assert bucket.blob("CURRENT").download_as_text() == "20261210-130000"
    published_rec = json.loads(
        bucket.blob("versions/20261210-130000/data/structured/soil_health.json").download_as_text()
    )
    assert published_rec["notes"] == "Approved update"
    assert bucket.blob("versions/20261210-130000/sources/manifest.lock.json").exists()
