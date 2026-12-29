"""Tests for explanatory-variable discovery."""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import select as S  # noqa: E402


def _toy(n: int = 40, p: int = 8, seed: int = 0):
    rng = random.Random(seed)
    names = [f"x{j}" for j in range(1, p + 1)]
    X, y = [], []
    for _ in range(n):
        row = [rng.uniform(0, 1) for _ in range(p)]
        X.append(row)
        y.append(2.0 * row[0] - 3.0 * row[1] + rng.gauss(0, 0.05))
    return X, y, names


def test_lasso_picks_true_features() -> None:
    X, y, names = _toy()
    amax = S._alpha_max(X, y)
    w, _ = S.lasso_fit(X, y, amax * 0.2)
    nz = [names[j] for j in range(len(names)) if abs(w[j]) > 1e-6]
    assert "x1" in nz and "x2" in nz
    assert len(nz) <= 4


def test_stability_selection() -> None:
    X, y, names = _toy()
    res = S.stability_selection(X, y, names, n_boot=15, seed=1)
    top = {res[0]["feature"], res[1]["feature"]}
    assert top == {"x1", "x2"}
    assert res[0]["freq"] >= 0.6


def test_best_subset() -> None:
    X, y, names = _toy(p=6)
    res = S.best_subset(X, y, names, max_k=2)
    assert set(res[-1]["features"]) == {"x1", "x2"}
    assert res[-1]["r2"] > 0.9


def test_mutual_information() -> None:
    X, y, names = _toy(p=6)
    res = S.mi_screen(X, y, names)
    top2 = {res[0]["feature"], res[1]["feature"]}
    assert top2 == {"x1", "x2"}
    assert res[0]["mi"] > 0.1


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
