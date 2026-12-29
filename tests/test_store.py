"""Tests for the SQL store backends (sqlite always; duckdb if a CLI is available)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import ledger as L  # noqa: E402
from exptree import store as S  # noqa: E402


def _sample_ledger(path: Path) -> None:
    L.record_experiment(path, project="demo", hypothesis_ids=["H1"], design="3点系列",
                        conditions={"x": [1, 2, 3]}, measurements=[{"property": "y", "value": [1, 2, 3], "unit": "u"}],
                        verdict="supported", lr=10.0, note="n1")
    L.record_experiment(path, project="demo", hypothesis_ids=["H2"], verdict="refuted", lr=0.1, note="n2")


def test_ddl_all_backends() -> None:
    for b in ("sqlite", "duckdb", "postgres", "snowflake", "databricks"):
        ddl = S.ddl(b)
        assert any("CREATE TABLE IF NOT EXISTS experiments" in s for s in ddl)
        assert any("CREATE TABLE IF NOT EXISTS literature" in s for s in ddl)


def test_sqlite_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as td:
        led = Path(td) / "ledger.jsonl"
        _sample_ledger(led)
        db = Path(td) / "store.sqlite"
        st = S.open_store("sqlite", str(db))
        st.init()
        for line in led.read_text(encoding="utf-8").splitlines():
            st.upsert_experiment(json.loads(line))
        st.upsert_literature({"paper_id": "P1", "title": "t", "authors": ["a", "b"], "year": 2020,
                              "tags": ["x"], "categories": ["c1"]})
        rows = st.list_experiments("demo")
        assert [r["id"] for r in rows] == ["E-001", "E-002"]
        assert json.loads(rows[0]["outcome"])["verdict"] == "supported"
        lit = st.query("SELECT * FROM literature WHERE paper_id = ?", ["P1"])
        assert lit[0]["authors"] == "a, b"
        st.close()


def test_reports_in_db() -> None:
    with tempfile.TemporaryDirectory() as td:
        st = S.open_store("sqlite", str(Path(td) / "r.sqlite"))
        st.init()
        rid = st.save_report(project="demo", title="t", tree_path="tree.yaml",
                             html="<html>hi</html>", meta={"root_p": 0.5})
        assert rid == "R-001"
        rows = st.list_reports("demo")
        assert rows[0]["title"] == "t" and rows[0]["meta"] == '{"root_p": 0.5}'
        assert st.get_report("R-001")["html"] == "<html>hi</html>"
        assert st.save_report(project="demo", title="t2", tree_path="tree.yaml", html="<html>2</html>") == "R-002"
        st.close()


def test_duckdb_roundtrip_if_available() -> None:
    exe = os.environ.get("DUCKDB_EXE") or str(ROOT.parent / "lindera-search" / "duckdb.exe")
    if not Path(exe).exists():
        print("  (skipped: duckdb.exe not found)")
        return
    os.environ["DUCKDB_EXE"] = exe
    with tempfile.TemporaryDirectory() as td:
        led = Path(td) / "ledger.jsonl"
        _sample_ledger(led)
        db = Path(td) / "store.duckdb"
        st = S.open_store("duckdb", str(db))
        st.init()
        for line in led.read_text(encoding="utf-8").splitlines():
            st.upsert_experiment(json.loads(line))
        rows = st.query("SELECT id FROM experiments ORDER BY id")
        assert [r["id"] for r in rows] == ["E-001", "E-002"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
