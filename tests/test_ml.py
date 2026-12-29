"""Tests for small-data ML + explainability."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import ml as M  # noqa: E402


def _toy(n: int = 30, seed: int = 0) -> tuple[list[dict], list[float]]:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        x1 = rng.uniform(1, 10)
        x2 = rng.uniform(0, 5)
        cat = "A" if i % 2 else "B"
        y = 3.0 * x1 - 2.0 * x2 + (1.0 if cat == "A" else 0.0) + rng.gauss(0, 0.05)
        rows.append({"x1": x1, "x2": x2, "cat": cat, "y": y})
    return rows, [r["y"] for r in rows]


def test_featurize_creates_engineering_columns() -> None:
    rows, _ = _toy(8)
    X, names = M.featurize(rows, "y")
    assert len(X) == 8 and len(X[0]) == len(names)
    assert "x1" in names and "x2" in names
    assert "log(x1)" in names and "sqrt(x2)" in names
    assert "x1*x2" in names and "x1/x2" in names
    assert "cat=A" in names and "cat=B" in names
    # standardised columns ~ mean 0
    j = names.index("x1")
    assert abs(sum(r[j] for r in X) / len(X)) < 1e-9


def test_ridge_loocv_and_importance() -> None:
    rows, y = _toy(40)
    X, names = M.featurize(rows, "y")
    cv = M.loocv(lambda: M.Ridge(0.01), X, y)
    assert cv["r2"] > 0.95, cv
    model = M.Ridge(0.01).fit(X, y)
    imp = M.permutation_importance(model, X, y, names, n_repeats=3, seed=1)
    top2 = {imp[0]["feature"], imp[1]["feature"]}
    assert {"x1", "x2"} <= top2 or "x1" in top2 or "x2" in top2
    assert imp[0]["importance"] > 0


def test_shap_additivity_exact() -> None:
    rows, y = _toy(20)
    X, names = M.featurize(rows, "y")
    # keep p small for exact enumeration
    X = [r[:4] for r in X]
    names = names[:4]
    model = M.Ridge(0.1).fit(X, y)
    sh = M.shapley_values(model, X[:3], names)
    assert len(sh["phi"][0]) == 4
    preds = model.predict(X[:3])
    for i in range(3):
        total = sh["base"] + sum(sh["phi"][i])
        assert abs(total - preds[i]) < 1e-6, (total, preds[i])


def test_pdp_monotone_for_linear() -> None:
    rows, y = _toy(25)
    X, names = M.featurize(rows, "y")
    model = M.Ridge(0.01).fit(X, y)
    j = names.index("x1")
    pts = M.partial_dependence(model, X, j, n_grid=5)
    vals = [m for _, m in pts]
    assert vals == sorted(vals)   # y increases with x1


def test_knn_runs() -> None:
    rows, y = _toy(20)
    X, names = M.featurize(rows, "y")
    cv = M.loocv(lambda: M.KNN(3), X, y)
    assert cv["r2"] > 0.5, cv


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
