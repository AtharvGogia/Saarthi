"""Data snapshots in Google Cloud Storage, for the deployed service and the refresh job.

Bucket layout (DATA_BUCKET):
    versions/<version>/...   what the service serves: verified records, translations,
                             the search index and the sync lock (for source links)
    CURRENT                  the version the service runs
    state/...                the refresh job's working set: synced documents, the
                             embedding cache and the sync lock
    review/<version>/...     re-extracted records waiting for a person to approve them

The service downloads versions/$DATA_VERSION at startup. Publishing writes a new
version and then points the service at it (a new Cloud Run revision), so a refresh
switches over in one step and an older version can be restored by setting
DATA_VERSION back.

    python backend/cloud_data.py publish            # publish local data as a new version
    python backend/cloud_data.py publish --no-switch
    python backend/cloud_data.py switch <version>   # point the service at a version
    python backend/cloud_data.py current
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUCKET = os.getenv("DATA_BUCKET", "")
PROJECT = os.getenv("GCP_PROJECT", "")
REGION = os.getenv("GCP_REGION", "asia-south1")
SERVICE = os.getenv("SERVICE_NAME", "saarthi-api")


def _slug() -> str:
    from embeddings import model_slug
    return model_slug()


def snapshot_paths() -> list[str]:
    """Paths (relative to the repo root) the service needs."""
    return ["data/structured", f"data/index/{_slug()}", "sources/manifest.lock.json"]


def state_paths() -> list[str]:
    """Paths the refresh job keeps between runs."""
    return ["data/schemes", f"data/index/embed_cache.{_slug()}.npz", "sources/manifest.lock.json"]


def _bucket(name: str | None = None):
    from google.cloud import storage
    name = name or BUCKET
    if not name:
        raise RuntimeError("Set DATA_BUCKET.")
    return storage.Client(project=PROJECT or None).bucket(name)


def _files(root: Path, rel: str):
    path = root / rel
    if path.is_file():
        yield rel
    elif path.is_dir():
        for p in sorted(path.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                yield p.relative_to(root).as_posix()


def upload(prefix: str, paths: list[str], root: Path = ROOT, bucket=None) -> int:
    bucket = bucket or _bucket()
    count = 0
    for rel in paths:
        for f in _files(root, rel):
            bucket.blob(f"{prefix}/{f}").upload_from_filename(str(root / f))
            count += 1
    return count


def download(prefix: str, root: Path = ROOT, bucket=None, replace: list[str] | None = None) -> int:
    """Download everything under prefix/ into root. Paths listed in `replace` are
    deleted locally first so files removed upstream do not linger."""
    import shutil
    bucket = bucket or _bucket()
    blobs = list(bucket.list_blobs(prefix=prefix.rstrip("/") + "/"))
    if not blobs:
        return 0
    for rel in replace or []:
        target = root / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.is_file():
            target.unlink()
    for blob in blobs:
        rel = blob.name[len(prefix.rstrip("/")) + 1:]
        if not rel or rel.endswith("/"):
            continue
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        blob.download_to_filename(str(dest))
    return len(blobs)


def read_current(bucket=None) -> str | None:
    blob = (bucket or _bucket()).blob("CURRENT")
    return blob.download_as_text().strip() if blob.exists() else None


def new_version() -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.gmtime())


def publish(root: Path = ROOT, switch: bool = True, bucket=None) -> str:
    """Upload the local snapshot as a new version and (optionally) switch the service to it."""
    bucket = bucket or _bucket()
    version = new_version()
    n = upload(f"versions/{version}", snapshot_paths(), root, bucket)
    print(f"Published {n} files as version {version}.")
    if switch:
        switch_service(version, bucket)
    return version


def _credentials():
    import google.auth
    import google.auth.transport.requests
    creds, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return creds, project


def switch_service(version: str, bucket=None) -> None:
    """Point the Cloud Run service at a published version (creates a new revision),
    then record it in CURRENT."""
    import requests
    bucket = bucket or _bucket()
    if not bucket.blob(f"versions/{version}/sources/manifest.lock.json").exists():
        raise RuntimeError(f"Version {version} is not published.")
    creds, default_project = _credentials()
    project = PROJECT or default_project
    url = f"https://run.googleapis.com/v2/projects/{project}/locations/{REGION}/services/{SERVICE}"
    headers = {"Authorization": f"Bearer {creds.token}"}
    service = requests.get(url, headers=headers, timeout=30)
    service.raise_for_status()
    template = service.json()["template"]
    env = [e for e in template["containers"][0].get("env", []) if e.get("name") != "DATA_VERSION"]
    env.append({"name": "DATA_VERSION", "value": version})
    template["containers"][0]["env"] = env
    template.pop("revision", None)  # let Cloud Run name the new revision
    r = requests.patch(url, params={"updateMask": "template"}, headers=headers,
                       json={"template": template}, timeout=30)
    if not r.ok:
        raise RuntimeError(f"Switching {SERVICE} failed: HTTP {r.status_code}: {r.text[:500]}")
    bucket.blob("CURRENT").upload_from_string(version)
    print(f"Service {SERVICE} switching to data version {version}.")


def fetch_for_service() -> None:
    """Service startup: replace the data baked into the image with the published version."""
    version = os.getenv("DATA_VERSION")
    if not (BUCKET and version):
        print("DATA_BUCKET/DATA_VERSION not set; serving the data in the image.")
        return
    t0 = time.time()
    n = download(f"versions/{version}", ROOT, replace=snapshot_paths())
    if not n:
        raise RuntimeError(f"Data version {version} not found in gs://{BUCKET}.")
    print(f"Fetched data version {version} ({n} files) in {time.time() - t0:.1f}s.")


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--no-switch", action="store_true")
    s = sub.add_parser("switch")
    s.add_argument("version")
    sub.add_parser("current")
    sub.add_parser("fetch")
    args = ap.parse_args()
    if args.cmd == "publish":
        publish(switch=not args.no_switch)
    elif args.cmd == "switch":
        switch_service(args.version)
    elif args.cmd == "current":
        print(read_current() or "(none)")
    elif args.cmd == "fetch":
        fetch_for_service()
    return 0


if __name__ == "__main__":
    sys.exit(main())
