"""Explanatory-variable discovery for small n (stdlib only).

The point here is *which variables explain y*, not explaining a black-box model:

- mutual information (binned) screening
- LASSO (coordinate descent) and a regularization path
- stability selection (subsample + LASSO selection frequency)
- best-subset selection (exhaustive up to max_k, scored by LOOCV R^2)
- forward selection (cheminfo.forward_select)

Usage (CLI):
    exptree select data.csv --target y --method stability --alpha 0.05
    exptree select data.csv --target y --method best --max-k 3
    exptree select data.csv --target y --method mi
"""
from __future__ import annotations

import itertools
import math
import random
from typing import Any, Sequence

from . import ml as M

__all__ = [
    "lasso_fit", "lasso_path", "stability_selection", "best_subset",
    "mutual_info", "format_report",
]


def _soft(v: float, a: float) -> float:
    return math.copysign(max(abs(v) - a, 0.0), v)


def _alpha_max(X: Sequence[Sequence[float]], y: Sequence[float]) -> float:
    n, p = len(X), len(X[0])
    ym = sum(y) / n
    xm = [sum(X[i][j] for i in range(n)) / n for j in range(p)]
    best = 0.0
    for j in range(p):
        s = sum((X[i][j] - xm[j]) * (y[i] - ym) for i in range(n))
        best = max(best, abs(s) / n)
    return best


def lasso_fit(X: Sequence[Sequence[float]], y: Sequence[float], alpha: float,
              max_iter: int = 2000, tol: float = 1e-7) -> tuple[list[float], float]:
    """LASSO via coordinate descent (X, y centred internally)."""
    n, p = len(X), len(X[0])
    xm = [sum(X[i][j] for i in range(n)) / n for j in range(p)]
    ym = sum(y) / n
    Xc = [[X[i][j] - xm[j] for j in range(p)] for i in range(n)]
    r = [v - ym for v in y]
    w = [0.0] * p
    col_sq = [sum(Xc[i][j] ** 2 for i in range(n)) for j in range(p)]
    for _ in range(max_iter):
        max_dw = 0.0
        for j in range(p):
            if col_sq[j] < 1e-12:
                continue
            rho = sum(Xc[i][j] * r[i] for i in range(n)) + w[j] * col_sq[j]
            new = _soft(rho, alpha) / col_sq[j]
            dw = new - w[j]
            if abs(dw) > 0:
                for i in range(n):
                    r[i] -= Xc[i][j] * dw
                w[j] = new
                max_dw = max(max_dw, abs(dw))
        if max_dw < tol:
            break
    intercept = ym - sum(w[j] * xm[j] for j in range(p))
    return w, intercept


def lasso_path(X: Sequence[Sequence[float]], y: Sequence[float],
               fractions: Sequence[float] = (1.0, 0.5, 0.25, 0.1, 0.05)) -> list[dict[str, Any]]:
    """Coarse LASSO path: alpha = fraction * alpha_max."""
    amax = _alpha_max(X, y)
    out = []
    for f in fractions:
        w, _ = lasso_fit(X, y, amax * f)
        out.append({"alpha": amax * f, "nnz": sum(1 for v in w if abs(v) > 1e-9),
                    "coef": w})
    return out


def stability_selection(X: Sequence[Sequence[float]], y: Sequence[float], names: Sequence[str],
                        *, n_boot: int = 40, frac: float = 0.7, alpha: float | None = None,
                        alpha_frac: float = 0.5, seed: int = 0) -> list[dict[str, Any]]:
    """Subsample + LASSO; selection frequency per feature."""
    n, p = len(X), len(X[0])
    rng = random.Random(seed)
    counts = [0] * p
    for _ in range(n_boot):
        idx = rng.sample(range(n), max(3, int(n * frac)))
        Xb = [X[i] for i in idx]
        yb = [y[i] for i in idx]
        a = alpha if alpha is not None else _alpha_max(Xb, yb) * alpha_frac
        w, _ = lasso_fit(Xb, yb, a)
        for j in range(p):
            if abs(w[j]) > 1e-9:
                counts[j] += 1
    out = [{"feature": names[j], "freq": counts[j] / n_boot} for j in range(p)]
    out.sort(key=lambda d: -d["freq"])
    return out


def best_subset(X: Sequence[Sequence[float]], y: Sequence[float], names: Sequence[str],
                *, max_k: int = 3, max_p: int = 12) -> list[dict[str, Any]]:
    """Exhaustive best subsets up to max_k, scored by LOOCV R^2 (ridge alpha=0.05)."""
    n, p = len(X), len(X[0])
    if p > max_p:
        raise ValueError(f"too many features for exhaustive search ({p} > {max_p}); screen first")
    out = []
    for k in range(1, min(max_k, p) + 1):
        best = None
        for comb in itertools.combinations(range(p), k):
            Xs = [[row[j] for j in comb] for row in X]
            cv = M.loocv(lambda: M.Ridge(0.05), Xs, y)
            if best is None or cv["r2"] > best["r2"]:
                best = {"k": k, "features": [names[j] for j in comb], "r2": cv["r2"],
                        "rmse": cv["rmse"]}
        if best:
            out.append(best)
    return out


def mutual_info(x: Sequence[float], y: Sequence[float], bins: int = 4) -> float:
    """Binned mutual information in nats (quantile bins)."""
    n = len(x)

    def _bin(vals: Sequence[float]) -> list[int]:
        order = sorted(range(n), key=lambda i: vals[i])
        labels = [0] * n
        for rank, i in enumerate(order):
            labels[i] = min(bins - 1, rank * bins // n)
        return labels

    bx, by = _bin(x), _bin(y)
    from collections import Counter
    px = Counter(bx)
    py = Counter(by)
    pxy = Counter(zip(bx, by))
    mi = 0.0
    for (a, b), c in pxy.items():
        pab = c / n
        mi += pab * math.log(pab / ((px[a] / n) * (py[b] / n)))
    return max(0.0, mi)


def mi_screen(X: Sequence[Sequence[float]], y: Sequence[float], names: Sequence[str],
              bins: int = 4) -> list[dict[str, Any]]:
    out = [{"feature": names[j], "mi": mutual_info([row[j] for row in X], y, bins)}
           for j in range(len(names))]
    out.sort(key=lambda d: -d["mi"])
    return out


def format_report(res: dict[str, Any], top: int = 10) -> str:
    lines = [f"method={res['method']}  n={res['n']}  features={res['p']}"]
    for d in res["results"][:top]:
        if "freq" in d:
            lines.append(f"  {d['feature']:<30} freq={d['freq']:.2f}")
        elif "mi" in d:
            lines.append(f"  {d['feature']:<30} MI={d['mi']:.4f}")
        elif "features" in d:
            lines.append(f"  k={d['k']}  LOOCV R2={d['r2']:.3f}  {', '.join(d['features'])}")
        else:
            lines.append(f"  {d}")
    return "\n".join(lines)
