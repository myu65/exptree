"""Small-data ML with explainability (stdlib only; no numpy/sklearn/torch).

What is here
------------
- featurize(): the "all the feature engineering" toolbox for small tables
    numeric transforms (log / sqrt / 1/x / square), one-hot categoricals,
    pairwise products and ratios, SMILES descriptors (via cheminfo)
- models: Ridge (closed form), kNN, and any object with fit/predict
- explainability (model-agnostic unless noted)
    * permutation importance
    * Shapley values (exact for p <= 8 by subset enumeration, else Monte-Carlo
      permutation sampling with a random background row) - additivity holds:
          phi_0 + sum_i phi_i(x) == f(x)
    * partial dependence (1-D PDP)
- LOOCV R^2 / RMSE

Usage (CLI):
    exptree ml data.csv --target y --smiles smiles
    exptree ml data.csv --target y --model knn --k 3 --top 8
"""
from __future__ import annotations

import itertools
import math
import random
from typing import Any, Callable, Iterable, Sequence

from . import cheminfo as C

__all__ = [
    "featurize", "featurize", "Ridge", "KNN", "loocv", "permutation_importance",
    "shapley_values", "partial_dependence", "r2", "rmse", "format_report",
]


# --------------------------------------------------------------------- feature engineering

def _try_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


_ID_LIKE = {"run_id", "id", "index", "sample_id", "sample_no", "no", "row_id"}


def featurize(rows: list[dict[str, Any]], target: str, *, smiles_col: str | None = None,
              include_transforms: bool = True, include_interactions: bool = True,
              include_ratios: bool = True, max_cat: int = 8, max_numeric_for_pairs: int = 6,
              standardize: bool = True, exclude: Iterable[str] = ()) -> tuple[list[list[float]], list[str]]:
    """Build a numeric design matrix with a broad feature-engineering sweep."""
    n = len(rows)
    names: list[str] = []
    cols: list[list[float]] = []
    numeric: list[tuple[str, list[float]]] = []

    skip = set(exclude or ()) | {target}
    for c in rows[0].keys():
        if c in skip or c == smiles_col or str(c).strip().lower() in _ID_LIKE:
            continue
        vals = [_try_float(r.get(c)) for r in rows]
        ok = [v for v in vals if v is not None]
        if len(ok) >= max(2, n // 2):
            mean = sum(ok) / len(ok)
            numeric.append((c, [v if v is not None else mean for v in vals]))
        else:
            levels = sorted({str(r.get(c)) for r in rows})
            for lv in levels[:max_cat]:
                cols.append([1.0 if str(r.get(c)) == lv else 0.0 for r in rows])
                names.append(f"{c}={lv}")

    # SMILES descriptors
    if smiles_col:
        desc_rows = []
        for r in rows:
            s = str(r.get(smiles_col) or "")
            try:
                desc_rows.append(C.descriptors(s) if hasattr(C, "descriptors") else C.descriptors(s))
            except Exception:  # noqa: BLE001 - bad SMILES -> zeros
                desc_rows.append({})
        keys = sorted({k for d in desc_rows for k in d})
        for k in keys:
            col = [float(d.get(k, 0.0)) for d in desc_rows]
            if len(set(col)) > 1:
                cols.append(col)
                names.append(f"sm:{k}")

    for c, vals in numeric:
        names.append(c)
        cols.append(vals)
        if include_transforms:
            if all(v > 0 for v in vals):
                names.append(f"log({c})")
                cols.append([math.log(v) for v in vals])
            if all(v >= 0 for v in vals) and any(v > 0 for v in vals):
                names.append(f"sqrt({c})")
                cols.append([math.sqrt(v) for v in vals])
            if all(abs(v) > 1e-12 for v in vals):
                names.append(f"1/{c}")
                cols.append([1.0 / v for v in vals])
            if len(set(vals)) > 1:
                names.append(f"{c}^2")
                cols.append([v * v for v in vals])

    top = numeric[:max_numeric_for_pairs]
    if include_interactions:
        for (a, va), (b, vb) in itertools.combinations(top, 2):
            names.append(f"{a}*{b}")
            cols.append([x * y for x, y in zip(va, vb)])
    if include_ratios:
        for (a, va), (b, vb) in itertools.permutations(top, 2):
            if all(abs(y) > 1e-12 for y in vb):
                names.append(f"{a}/{b}")
                cols.append([x / y for x, y in zip(va, vb)])

    X = [[cols[j][i] for j in range(len(cols))] for i in range(n)]
    if standardize and X:
        p = len(cols)
        mu = [sum(X[i][j] for i in range(n)) / n for j in range(p)]
        sd = []
        for j in range(p):
            v = sum((X[i][j] - mu[j]) ** 2 for i in range(n)) / max(1, n - 1)
            sd.append(math.sqrt(v) if v > 1e-12 else 1.0)
        X = [[(X[i][j] - mu[j]) / sd[j] for j in range(p)] for i in range(n)]
    return X, names


# alias with a typo-proof name
featurize = featurize


# --------------------------------------------------------------------- models

def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            continue
        m[col], m[piv] = m[piv], m[col]
        pv = m[col][col]
        for j in range(col, n + 1):
            m[col][j] /= pv
        for r in range(n):
            if r != col and abs(m[r][col]) > 1e-15:
                f = m[r][col]
                for j in range(col, n + 1):
                    m[r][j] -= f * m[col][j]
    return [m[i][n] for i in range(n)]


class Ridge:
    """Ridge regression with an intercept (closed form)."""

    def __init__(self, alpha: float = 1.0):
        self.alpha = float(alpha)
        self.coef: list[float] = []
        self.intercept = 0.0

    def fit(self, X: Sequence[Sequence[float]], y: Sequence[float]) -> "Ridge":
        n, p = len(X), len(X[0])
        self.x_mean = [sum(X[i][j] for i in range(n)) / n for j in range(p)]
        self.y_mean = sum(y) / n
        Xc = [[X[i][j] - self.x_mean[j] for j in range(p)] for i in range(n)]
        yc = [v - self.y_mean for v in y]
        A = [[sum(Xc[i][a] * Xc[i][b] for i in range(n)) + (self.alpha if a == b else 0.0)
              for b in range(p)] for a in range(p)]
        b = [sum(Xc[i][a] * yc[i] for i in range(n)) for a in range(p)]
        self.coef = _solve(A, b)
        self.intercept = self.y_mean - sum(self.coef[j] * self.x_mean[j] for j in range(p))
        return self

    def predict(self, X: Sequence[Sequence[float]]) -> list[float]:
        return [self.intercept + sum(c * x for c, x in zip(self.coef, row)) for row in X]


class KNN:
    """k-nearest-neighbour regression (inverse-distance weighted)."""

    def __init__(self, k: int = 3):
        self.k = max(1, int(k))

    def fit(self, X: Sequence[Sequence[float]], y: Sequence[float]) -> "KNN":
        self.X = [list(map(float, x)) for x in X]
        self.y = [float(v) for v in y]
        return self

    def predict(self, X: Sequence[Sequence[float]]) -> list[float]:
        out = []
        for x in X:
            d = sorted(
                (sum((a - b) ** 2 for a, b in zip(x, xi)), yi) for xi, yi in zip(self.X, self.y)
            )[: self.k]
            w = [1.0 / (math.sqrt(dd) + 1e-9) for dd, _ in d]
            out.append(sum(wi * yi for wi, (_, yi) in zip(w, d)) / sum(w))
        return out


# --------------------------------------------------------------------- metrics

def r2(y: Sequence[float], yhat: Sequence[float]) -> float:
    m = sum(y) / len(y)
    ss_tot = sum((v - m) ** 2 for v in y)
    ss_res = sum((v - p) ** 2 for v, p in zip(y, yhat))
    return 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else 0.0


def rmse(y: Sequence[float], yhat: Sequence[float]) -> float:
    return math.sqrt(sum((v - p) ** 2 for v, p in zip(y, yhat)) / len(y))


def loocv(make_model: Callable[[], Any], X: Sequence[Sequence[float]], y: Sequence[float]) -> dict[str, Any]:
    """Leave-one-out CV (refit on n-1)."""
    preds = []
    for i in range(len(y)):
        Xtr = [row for j, row in enumerate(X) if j != i]
        ytr = [v for j, v in enumerate(y) if j != i]
        m = make_model().fit(Xtr, ytr)
        preds.append(m.predict([X[i]])[0])
    return {"r2": r2(y, preds), "rmse": rmse(y, preds), "preds": preds}


# --------------------------------------------------------------------- explainability

def permutation_importance(model: Any, X: Sequence[Sequence[float]], y: Sequence[float],
                           names: Sequence[str], n_repeats: int = 5, seed: int = 0) -> list[dict[str, Any]]:
    """Drop in R^2 when a feature is shuffled (model-agnostic)."""
    X = [list(map(float, x)) for x in X]
    base = r2(y, model.predict(X))
    rng = random.Random(seed)
    n, p = len(X), len(X[0])
    out = []
    for j in range(p):
        drops = []
        for _ in range(n_repeats):
            idx = list(range(n))
            rng.shuffle(idx)
            Xp = [row[:] for row in X]
            for i in range(n):
                Xp[i][j] = X[idx[i]][j]
            drops.append(base - r2(y, model.predict(Xp)))
        out.append({"feature": names[j], "importance": sum(drops) / len(drops)})
    out.sort(key=lambda d: -d["importance"])
    return out


def shapley_values(model: Any, X: Sequence[Sequence[float]], names: Sequence[str], *,
                   background: Sequence[Sequence[float]] | None = None,
                   n_samples: int = 60, seed: int = 0, max_exact: int = 8) -> dict[str, Any]:
    """Shapley values for each row (phi_0 + sum phi_i == f(x)).

    Exact when p <= max_exact (subset enumeration over a background set),
    otherwise Monte-Carlo permutation sampling with a random background row.
    """
    X = [list(map(float, x)) for x in X]
    bg = [list(map(float, b)) for b in (background or X)]
    p = len(names)
    n = len(X)
    base = sum(model.predict(bg)) / len(bg)
    rng = random.Random(seed)

    def v(x: list[float], z: list[float], S: set[int]) -> float:
        xz = [x[j] if j in S else z[j] for j in range(p)]
        return model.predict([xz])[0]

    phi: list[list[float]] = []
    if p <= max_exact:
        subsets = []
        for k in range(p + 1):
            for comb in itertools.combinations(range(p), k):
                subsets.append(frozenset(comb))
        fact = math.factorial
        w = {S: fact(len(S)) * fact(p - len(S) - 1) / fact(p) for S in subsets if len(S) < p}
        for i in range(n):
            x = X[i]
            vals: dict[frozenset[int], float] = {}
            for S in subsets:
                vals[S] = sum(v(x, z, set(S)) for z in bg) / len(bg)
            row = []
            for j in range(p):
                s = 0.0
                for S in subsets:
                    if j in S:
                        continue
                    s += w[S] * (vals[S | {j}] - vals[S])
                row.append(s)
            phi.append(row)
    else:
        for i in range(n):
            x = X[i]
            acc = [0.0] * p
            for _ in range(n_samples):
                z = bg[rng.randrange(len(bg))]
                perm = list(range(p))
                rng.shuffle(perm)
                S: set[int] = set()
                prev = v(x, z, S)
                for j in perm:
                    S.add(j)
                    cur = v(x, z, S)
                    acc[j] += cur - prev
                    prev = cur
            phi.append([a / n_samples for a in acc])

    mean_abs = [sum(abs(phi[i][j]) for i in range(n)) / n for j in range(p)]
    order = sorted(range(p), key=lambda j: -mean_abs[j])
    return {"base": base, "phi": phi, "mean_abs": mean_abs,
            "ranking": [{"feature": names[j], "mean_abs_shap": mean_abs[j]} for j in order]}


def partial_dependence(model: Any, X: Sequence[Sequence[float]], j: int, n_grid: int = 5) -> list[tuple[float, float]]:
    """1-D PDP: average prediction when feature j is set to grid values."""
    X = [list(map(float, x)) for x in X]
    vals = sorted(x[j] for x in X)
    grid = []
    for k in range(n_grid):
        q = k / max(1, n_grid - 1)
        pos = q * (len(vals) - 1)
        lo, hi = int(math.floor(pos)), int(math.ceil(pos))
        grid.append(vals[lo] + (vals[hi] - vals[lo]) * (pos - lo))
    out = []
    for g in grid:
        Xp = [row[:] for row in X]
        for row in Xp:
            row[j] = g
        out.append((g, sum(model.predict(Xp)) / len(Xp)))
    return out


# --------------------------------------------------------------------- report

def format_report(res: dict[str, Any], top: int = 8) -> str:
    lines = [f"n={res['n']}  features={res['p']}  model={res['model']}",
             f"LOOCV: R2={res['loocv']['r2']:.3f}  RMSE={res['loocv']['rmse']:.4g}"]
    lines.append("")
    lines.append("permutation importance (delta R2):")
    for d in res["importance"][:top]:
        lines.append(f"  {d['feature']:<28} {d['importance']:+.4f}")
    lines.append("")
    lines.append("SHAP mean |phi|:")
    for d in res["shap"]["ranking"][:top]:
        lines.append(f"  {d['feature']:<28} {d['mean_abs_shap']:.4f}")
    if res.get("pdp"):
        f, pts = res["pdp"]["feature"], res["pdp"]["points"]
        lines.append("")
        lines.append(f"PDP ({f}): " + ", ".join(f"{v:.3g}->{m:.4g}" for v, m in pts))
    if res.get("coefficients"):
        lines.append("")
        lines.append("top |standardized coef| (ridge):")
        for d in res["coefficients"][:top]:
            lines.append(f"  {d['feature']:<28} {d['coef']:+.4f}")
    return "\n".join(lines)
