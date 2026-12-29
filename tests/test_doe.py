"""Tests for DoE-lite helpers."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import doe as D  # noqa: E402


def test_n_per_arm() -> None:
    n = D.n_per_arm(1000, 800)
    assert n >= 2
    assert 0.75 <= D.power_for_n(1000, 800, n) <= 0.95
    assert D.n_per_arm(2000, 800) < D.n_per_arm(1000, 800)


def test_full_factorial() -> None:
    rows = D.full_factorial({"A": [0, 1], "B": ["x", "y"]})
    assert len(rows) == 4
    assert {"A": 1, "B": "y"} in rows
    assert len(D.full_factorial({"A": [0, 1], "B": [0, 1], "C": [0, 1]})) == 8


def test_format_plan() -> None:
    s = D.format_plan(1000, 800)
    assert "n=" in s and "per arm" in s


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
