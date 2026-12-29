"""Bayesian optimization, stdlib only (no numpy / scipy / torch).

- GP surrogate: Matérn 5/2 kernel, optional ARD lengthscales, observation noise
- Inputs are normalised to [0, 1] using the given bounds; y is standardised
- Acquisition: EI (default), UCB, PI
- Lengthscale is picked from a small grid by log marginal likelihood
- Candidate search: random uniform + local perturbations around the best points

Usage (CLI):
    exptree bo suggest data.csv --x "NaCl_pct,temp_C" --y viscosity \\
        --bounds "NaCl_pct=0.5,1.5;temp_C=20,60"
    exptree bo init --bounds "NaCl_pct=0.5,1.5;temp_C=20,60" --n 6
"""
from __future__ import annotations

import math
import random
from statistics import NormalDist
from typing import Any, Sequence

__all__ = [
    "GP", "fit_gp", "expected_improvement", "probability_improvement",
    "upper_confidence_bound", "suggest", "initial_design", "parse_bounds",
]

_ND = NormalDist()


# --------------------------------------------------------------------- linear algebra

def _cholesky(A: list[list[float]]) -> list[list[float]]:
    n = len(A)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                v = A[i][i] - s
                L[i][j] = math.sqrt(v if v > 1e-12 else 1e-12)
            else:
                L[i][j] = (A[i][j] - s) / L[j][j]
    return L


def _chol_solve(L: list[list[float]], b: Sequence[float]) -> list[float]:
    n = len(L)
    y = [0.0] * n
    for i in range(n):
        s = sum(L[i][k] * y[k] for k in range(i))
        y[i] = (b[i] - s) / L[i][i]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = sum(L[k][i] * x[k] for k in range(i + 1, n))
        x[i] = (y[i] - s) / L[i][i]
    return x


# --------------------------------------------------------------------- kernel / GP

def _matern52(r: float) -> float:
    s = math.sqrt(5.0) * r
    return (1.0 + s + s * s / 3.0) * math.exp(-s)


class GP:
    """Gaussian process with a Matérn 5/2 kernel (inputs in [0,1]^d)."""

    def __init__(self, lengthscale: float = 0.3, noise: float = 0.01, signal: float = 1.0,
                 ard: Sequence[float] | None = None):
        self.ls = list(ard) if ard else [float(lengthscale)]
        self.noise = float(noise)
        self.signal = float(signal)
        self.X: list[list[float]] = []
        self.y: list[float] = []
        self.L: list[list[float]] = []
        self.alpha: list[float] = []

    def _dist(self, a: Sequence[float], b: Sequence[float]) -> float:
        d = 0.0
        for i, (ai, bi) in enumerate(zip(a, b)):
            l = self.ls[i] if len(self.ls) > 1 else self.ls[0]
            d += ((ai - bi) / l) ** 2
        return math.sqrt(d)

    def _k(self, a: Sequence[float], b: Sequence[float]) -> float:
        return self.signal ** 2 * _matern52(self._dist(a, b))

    def fit(self, X: Sequence[Sequence[float]], y: Sequence[float]) -> "GP":
        self.X = [list(map(float, x)) for x in X]
        n = len(y)
        self.y_mean = sum(y) / n
        var = sum((v - self.y_mean) ** 2 for v in y) / max(1, n - 1)
        self.y_std = math.sqrt(var) if var > 1e-12 else 1.0
        self.y = [(v - self.y_mean) / self.y_std for v in y]
        K = [[self._k(self.X[i], self.X[j]) + (self.noise ** 2 if i == j else 0.0)
              for j in range(n)] for i in range(n)]
        self.L = _cholesky(K)
        self.alpha = _chol_solve(self.L, self.y)
        return self

    def log_marginal_likelihood(self) -> float:
        n = len(self.y)
        data = -0.5 * sum(self.y[i] * self.alpha[i] for i in range(n))
        logdet = sum(math.log(self.L[i][i]) for i in range(n))
        return data - logdet - 0.5 * n * math.log(2 * math.pi)

    def predict(self, x: Sequence[float]) -> tuple[float, float]:
        ks = [self._k(x, xi) for xi in self.X]
        mu = sum(k * a for k, a in zip(ks, self.alpha))
        w = _chol_solve(self.L, ks)
        var = self.signal ** 2 - sum(k * wi for k, wi in zip(ks, w))
        sd = math.sqrt(max(var, 1e-12))
        return mu * self.y_std + self.y_mean, sd * self.y_std


def fit_gp(Xn: Sequence[Sequence[float]], y: Sequence[float], noise: float = 0.01,
           lengthscale: float | None = None,
           grid: Sequence[float] = (0.12, 0.2, 0.3, 0.45, 0.65, 1.0)) -> GP:
    """Fit a GP; if lengthscale is None pick the best from a grid by LML."""
    if lengthscale is not None:
        return GP(lengthscale=lengthscale, noise=noise).fit(Xn, y)
    best: GP | None = None
    best_lml = -float("inf")
    for ls in grid:
        gp = GP(lengthscale=ls, noise=noise).fit(Xn, y)
        lml = gp.log_marginal_likelihood()
        if lml > best_lml:
            best, best_lml = gp, lml
    assert best is not None
    return best


# --------------------------------------------------------------------- acquisition

def expected_improvement(mu: float, sd: float, best: float, xi: float = 0.01) -> float:
    if sd <= 1e-12:
        return 0.0
    z = (mu - best - xi) / sd
    return (mu - best - xi) * _ND.cdf(z) + sd * _ND.pdf(z)


def probability_improvement(mu: float, sd: float, best: float, xi: float = 0.01) -> float:
    if sd <= 1e-12:
        return 0.0
    return _ND.cdf((mu - best - xi) / sd)


def upper_confidence_bound(mu: float, sd: float, beta: float = 2.0) -> float:
    return mu + beta * sd


# --------------------------------------------------------------------- design / suggest

def parse_bounds(s: str) -> tuple[list[str], list[tuple[float, float]]]:
    """'NaCl_pct=0.5,1.5; temp_C=20,60' -> (['NaCl_pct','temp_C'], [(0.5,1.5),(20,60)])."""
    names: list[str] = []
    bounds: list[tuple[float, float]] = []
    for part in s.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        lo, hi = (float(x) for x in v.split(","))
        names.append(k.strip())
        bounds.append((lo, hi))
    return names, bounds


def initial_design(bounds: Sequence[tuple[float, float]], n: int, seed: int = 0) -> list[list[float]]:
    """Latin hypercube design (n points, one per stratum per dimension)."""
    rng = random.Random(seed)
    dim = len(bounds)
    cols: list[list[float]] = []
    for lo, hi in bounds:
        strata = [(i + rng.random()) / n for i in range(n)]
        rng.shuffle(strata)
        cols.append([lo + s * (hi - lo) for s in strata])
    return [[cols[j][i] for j in range(dim)] for i in range(n)]


def suggest(X: Sequence[Sequence[float]], y: Sequence[float], bounds: Sequence[tuple[float, float]],
            *, n_candidates: int = 2000, seed: int = 0, acq: str = "ei",
            xi: float = 0.01, beta: float = 2.0, noise: float = 0.01,
            lengthscale: float | None = None, local_frac: float = 0.3) -> dict[str, Any]:
    """Recommend the next point to evaluate (maximise EI / UCB / PI)."""
    dim = len(bounds)
    lo = [b[0] for b in bounds]
    hi = [b[1] for b in bounds]
    span = [max(1e-12, h - l) for l, h in zip(lo, hi)]
    Xn = [[(x[i] - lo[i]) / span[i] for i in range(dim)] for x in X]
    gp = fit_gp(Xn, y, noise=noise, lengthscale=lengthscale)
    best = max(y)

    rng = random.Random(seed)
    cands: list[list[float]] = [[rng.random() for _ in range(dim)] for _ in range(n_candidates)]
    top = sorted(range(len(y)), key=lambda i: -y[i])[:3]
    n_local = max(1, int(n_candidates * local_frac / max(1, len(top))))
    for idx in top:
        for _ in range(n_local):
            cands.append([min(1.0, max(0.0, Xn[idx][j] + rng.gauss(0.0, 0.05))) for j in range(dim)])

    best_c, best_s, best_mu, best_sd = None, -float("inf"), 0.0, 0.0
    for c in cands:
        mu, sd = gp.predict(c)
        if acq == "ucb":
            s = upper_confidence_bound(mu, sd, beta)
        elif acq == "pi":
            s = probability_improvement(mu, sd, best, xi)
        else:
            s = expected_improvement(mu, sd, best, xi)
        if s > best_s:
            best_c, best_s, best_mu, best_sd = c, s, mu, sd
    assert best_c is not None
    x = [lo[i] + best_c[i] * span[i] for i in range(dim)]
    return {"x": x, "acq": acq, "acq_value": best_s, "pred_mean": best_mu, "pred_sd": best_sd,
            "lengthscale": gp.ls[0], "best_so_far": best}
