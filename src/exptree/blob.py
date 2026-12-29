"""Content-addressed blob store for files (PDFs, instrument data, images, reports).

The database keeps *metadata + a pointer*; the bytes live in an object store
(S3 / GCS / ADLS / MinIO) or, for local work, under `data/blobs/`.

URI schemes understood here:
    blob://<sha256>[.ext]   local content-addressed store (root = data/blobs)
    s3://bucket/key         object storage (not copied locally; recorded as-is)
    gs://bucket/key         same (GCS)
    abfs://... / abfss://   same (ADLS)

Usage (CLI):
    exptree blob put <file> [--root data/blobs]
    exptree blob path <uri> [--root data/blobs]
"""
from __future__ import annotations

import hashlib
import mimetypes
import shutil
from pathlib import Path
from typing import Any

__all__ = ["sha256_file", "put", "path_for", "exists", "REMOTE_SCHEMES"]

REMOTE_SCHEMES = ("s3://", "gs://", "abfs://", "abfss://", "https://", "http://")
DEFAULT_ROOT = "data/blobs"


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def put(path: str | Path, root: str | Path = DEFAULT_ROOT) -> dict[str, Any]:
    """Copy a file into the content-addressed store and return its descriptor."""
    src = Path(path)
    digest = sha256_file(src)
    ext = src.suffix.lower()
    root = Path(root)
    dest = root / digest[:2] / f"{digest}{ext}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copy2(src, dest)
    mime = mimetypes.guess_type(src.name)[0] or "application/octet-stream"
    return {
        "uri": f"blob://{digest}{ext}",
        "sha256": digest,
        "bytes": src.stat().st_size,
        "mime": mime,
        "name": src.name,
        "path": str(dest),
    }


def path_for(uri: str, root: str | Path = DEFAULT_ROOT) -> Path:
    """Resolve a blob:// URI to its local path. Remote URIs are rejected."""
    if uri.startswith(REMOTE_SCHEMES):
        raise ValueError(f"remote URI is not a local blob: {uri}")
    if not uri.startswith("blob://"):
        raise ValueError(f"unknown blob URI: {uri}")
    name = uri[len("blob://"):]
    digest, _, ext = name.partition(".")
    return Path(root) / digest[:2] / f"{digest}{'.' + ext if ext else ''}"


def exists(uri: str, root: str | Path = DEFAULT_ROOT) -> bool:
    try:
        return path_for(uri, root).exists()
    except ValueError:
        return False
