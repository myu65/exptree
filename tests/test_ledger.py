"""Tests for the GEMD-lite experiment ledger."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import ledger as L  # noqa: E402


def test_parse_kv_and_measurements() -> None:
    kv = L.parse_kv("NaCl_pct=0.5; temp_C=5; note=abc")
    assert kv["NaCl_pct"] == 0.5 and kv["temp_C"] == 5.0 and kv["note"] == "abc"
    m = L.parse_measurements("viscosity=7200,4800,8100 mPa·s; pH=8.0")
    assert m[0]["property"] == "viscosity" and m[0]["unit"] == "mPa·s"
    assert m[0]["value"] == [7200.0, 4800.0, 8100.0]
    assert m[1]["value"] == 8.0


def test_record_and_summary() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "ledger.jsonl"
        assert L.load(path) == []
        r1 = L.record_experiment(path, project="p", hypothesis_ids=["H_salt"], design="3点系列",
                                 conditions={"NaCl_pct": [0.5, 1.0, 1.5]},
                                 measurements=[{"property": "viscosity", "value": [7200, 4800, 8100], "unit": "mPa·s"}],
                                 verdict="supported", lr=30.0, operator="myuu")
        r2 = L.record_experiment(path, project="p", hypothesis_ids=["H_pH"], verdict="refuted", lr=0.05)
        assert r1["id"] == "E-001" and r2["id"] == "E-002"
        assert r1["ts"]
        recs = L.load(path)
        assert len(recs) == 2
        assert recs[0]["process"]["name"] == "3点系列"
        assert recs[0]["outcome"]["verdict"] == "supported"
        s = L.summary(path)
        assert "E-001" in s and "H_salt" in s and "supported" in s
        # JSONL is valid json per line
        for line in path.read_text(encoding="utf-8").splitlines():
            json.loads(line)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
