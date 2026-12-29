"""Tests for the content-addressed blob store."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import blob as B  # noqa: E402


def test_put_path_roundtrip_and_dedupe() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "blobs"
        f = Path(td) / "run1.csv"
        f.write_text("a,b\n1,2\n", encoding="utf-8")
        d1 = B.put(f, root)
        d2 = B.put(f, root)
        assert d1["uri"].startswith("blob://")
        assert d1["sha256"] == d2["sha256"]
        assert d1["path"] == d2["path"]
        assert B.path_for(d1["uri"], root).read_text(encoding="utf-8") == "a,b\n1,2\n"
        assert B.exists(d1["uri"], root)
        assert d1["bytes"] == f.stat().st_size


def test_remote_uri_is_rejected_locally() -> None:
    for uri in ("s3://bucket/key.pdf", "gs://bucket/key", "abfs://x/y"):
        try:
            B.path_for(uri)
            raise AssertionError("should reject " + uri)
        except ValueError:
            pass
        assert B.exists(uri) is False


def test_unknown_scheme() -> None:
    try:
        B.path_for("file:///tmp/x")
        raise AssertionError("should reject")
    except ValueError:
        pass


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
