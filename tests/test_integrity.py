"""Tests for deterministic evidence integrity checks (GRIM / duplicate / constant multiple / midpoint / retraction)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import integrity as I  # noqa: E402


def test_grim() -> None:
    assert I.grim_ok(10, 3.5, 1)          # 35.0 -> integer
    assert not I.grim_ok(3, 2.25, 1)      # 6.75 -> not a multiple of 0.1


def test_flags_grim_duplicate_retraction() -> None:
    recs = [
        {"id": "P1", "retracted": True, "measurements": [{"property": "y", "value": 1.2345, "n": 3, "decimals": 2}]},
        {"id": "P2", "public_data": False, "measurements": [{"property": "y", "value": 9.8765}]},
        {"id": "P3", "measurements": [{"property": "y", "value": 1.2345}]},
    ]
    res = I.check_records(recs)
    codes = {(f["record"], f["code"]) for f in res["findings"]}
    assert ("P1", "retracted") in codes
    assert ("P1", "grim") in codes
    assert ("P2", "no_public_data") in codes
    assert ("P3", "duplicate") in codes
    assert res["status"]["P1"] == "anomaly" and res["status"]["P2"] == "no_public_data"


def test_constant_multiple_and_midpoint() -> None:
    recs = [
        {"id": "A", "measurements": [{"property": "x", "value": 1.23456}]},
        {"id": "B", "measurements": [{"property": "x", "value": 2.46912}]},   # 2x of A
        {"id": "C", "measurements": [{"property": "p", "value": 10.0},
                                     {"property": "q", "value": 15.0},
                                     {"property": "r", "value": 20.0}]},      # midpoint
    ]
    res = I.check_records(recs)
    codes = {f["code"] for f in res["findings"]}
    assert "const_multiple" in codes
    assert "midpoint" in codes
    assert res["status"]["B"] == "anomaly" and res["status"]["C"] == "anomaly"


def test_apply_status_and_report() -> None:
    recs = [{"id": "P1", "measurements": []}, {"id": "P2", "retracted": True}]
    res = I.check_records(recs)
    I.apply_status(recs, res)
    assert recs[0]["integrity"] == "ok" and recs[1]["integrity"] == "anomaly"
    assert "データ整合性" in I.format_report(res)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
