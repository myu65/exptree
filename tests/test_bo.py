"""Tests for Bayesian optimization (stdlib GP + EI)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import bo as B  # noqa: E402


def test_gp_interpolates_observed_points() -> None:
    X = [[0.0], [0.25], [0.5], [0.75], [1.0]]
    y = [math.sin(3 * x[0]) for x in X]
    gp = B.GP(lengthscale=0.25, noise=0.001).fit(X, y)
    for x, v in zip(X, y):
        mu, sd = gp.predict(x)
        assert abs(mu - v) < 0.05, (x, mu, v)
        assert sd < 0.1


def test_gp_predicts_smooth_function() -> None:
    X = [[i / 8] for i in range(9)]
    y = [math.sin(3 * x[0]) for x in X]
    gp = B.GP(lengthscale=0.3, noise=0.001).fit(X, y)
    mu, sd = gp.predict([0.125])
    assert abs(mu - math.sin(3 * 0.125)) < 0.15
    assert sd >= 0


def test_suggest_finds_quadratic_peak() -> None:
    # f(x) = -(x-0.7)^2 + 1, observed at 5 spread points
    X = [[0.0], [0.25], [0.5], [0.75], [1.0]]
    y = [-(x[0] - 0.7) ** 2 + 1.0 for x in X]
    res = B.suggest(X, y, [(0.0, 1.0)], n_candidates=800, seed=1)
    assert 0.45 <= res["x"][0] <= 0.95, res
    assert res["acq"] == "ei"
    assert res["acq_value"] > 0


def test_suggest_2d_and_ucb() -> None:
    X = [[0.1, 0.1], [0.2, 0.8], [0.8, 0.2], [0.9, 0.9], [0.5, 0.5]]
    y = [x[0] * x[1] for x in X]
    res = B.suggest(X, y, [(0.0, 1.0), (0.0, 1.0)], n_candidates=500, acq="ucb", seed=2)
    assert len(res["x"]) == 2
    assert all(0.0 <= v <= 1.0 for v in res["x"])


def test_initial_design_lhs() -> None:
    rows = B.initial_design([(0.0, 1.0), (10.0, 20.0)], 6, seed=0)
    assert len(rows) == 6
    assert all(0.0 <= r[0] <= 1.0 and 10.0 <= r[1] <= 20.0 for r in rows)
    # each stratum appears once per dimension
    strata = sorted(int(r[0] * 6) for r in rows)
    assert strata == [0, 1, 2, 3, 4, 5]


def test_parse_bounds() -> None:
    names, bounds = B.parse_bounds("NaCl_pct=0.5,1.5; temp_C=20,60")
    assert names == ["NaCl_pct", "temp_C"]
    assert bounds == [(0.5, 1.5), (20.0, 60.0)]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
