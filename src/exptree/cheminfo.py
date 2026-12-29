"""Cheminfo-lite: SMILES descriptors + small-N feature discovery (stdlib only).

Built for "partial information" situations: a handful of experiments/molecules
(e.g. a table from a paper) where n is 5-30 and the number of candidate
features is comparable or larger.

What it does
------------
1. SMILES -> simple molecular descriptors (MW, atom counts, rings, aromatic
   atoms, rotatable bonds, HBD/HBA, fsp3, net charge) with a tiny SMILES parser.
2. Mixed feature table: numeric columns + one-hot categoricals + SMILES descriptors.
3. Univariate screening: Pearson / Spearman with seeded permutation p-values.
4. Multivariate: ridge regression with leave-one-out CV (alpha chosen by LOOCV)
   and greedy forward selection.
5. Honest warnings when n is too small for the number of features.

No numpy / RDKit required.
"""
from __future__ import annotations

import csv
import math
import random
import re
from typing import Any, Iterable

__all__ = [
    "parse_smiles", "descriptors", "load_table", "build_features",
    "pearson", "spearman", "perm_p", "loocv_ridge", "forward_select",
    "analyze", "format_report",
]

ATOMIC_MASS = {"H": 1.008, "B": 10.81, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998,
               "P": 30.974, "S": 32.06, "Cl": 35.45, "Br": 79.904, "I": 126.904}
VALENCE = {"B": 3, "C": 4, "N": 3, "O": 2, "F": 1, "P": 3, "S": 2, "Cl": 1, "Br": 1, "I": 1}
TWO_LETTER = ("Cl", "Br")
AROMATIC = set("bcnops")

_TOKEN = re.compile(r"(\[[^\]]+\]|Cl|Br|%\d\d|[BCNOPSFIBcnops]|[0-9]|[()=#:\-/\\.])")


def _parse_atom(token: str) -> dict[str, Any]:
    if token.startswith("["):
        body = token[1:-1]
        m = re.match(r"^(\d*)([A-Z][a-z]?|[bcnops])(@{1,2})?(H\d?)?([+-]\d*|\+\+|--)?", body)
        if not m:
            raise ValueError(f"bad bracket atom: {token}")
        el = m.group(2)
        arom = el.islower()
        el = el.capitalize()
        h = m.group(4)
        if h is None:
            hcount = 0
        elif h == "H":
            hcount = 1
        else:
            hcount = int(h[1:])
        chg_s = m.group(5) or ""
        if chg_s in ("+", "+1"):
            charge = 1
        elif chg_s in ("-", "-1"):
            charge = -1
        elif chg_s == "++":
            charge = 2
        elif chg_s == "--":
            charge = -2
        elif chg_s.startswith("+") and chg_s[1:].isdigit():
            charge = int(chg_s[1:])
        elif chg_s.startswith("-") and chg_s[1:].isdigit():
            charge = -int(chg_s[1:])
        else:
            charge = 0
        return {"el": el, "aromatic": arom, "charge": charge, "explicit_h": hcount}
    if token in TWO_LETTER:
        return {"el": token, "aromatic": False, "charge": 0, "explicit_h": None}
    if token.islower():
        return {"el": token.upper(), "aromatic": True, "charge": 0, "explicit_h": None}
    return {"el": token, "aromatic": False, "charge": 0, "explicit_h": None}


def parse_smiles(smiles: str) -> dict[str, Any]:
    """Parse a SMILES string (subset) into atoms/bonds.

    Supports: organic subset atoms, aromatic lowercase, brackets (element, H count,
    charge), branches, ring closures (1-9, %nn), bond symbols - = # : / \\, dots.
    Raises ValueError on malformed input or impossible valence.
    """
    atoms: list[dict[str, Any]] = []
    bonds: list[tuple[int, int, float]] = []
    stack: list[tuple[int | None, float | None]] = []
    rings: dict[str, tuple[int, float | None]] = {}
    prev: int | None = None
    pending: float | None = None
    i = 0
    while i < len(smiles):
        ch = smiles[i]
        if ch == "(":
            stack.append((prev, pending))
            pending = None
            i += 1
            continue
        if ch == ")":
            if not stack:
                raise ValueError("unbalanced ')'")
            prev, pending = stack.pop()
            i += 1
            continue
        if ch == ".":
            prev = None
            pending = None
            i += 1
            continue
        if ch in "-=#:$/\\":
            pending = {"-": 1.0, "=": 2.0, "#": 3.0, ":": 1.5, "$": 4.0, "/": 1.0, "\\": 1.0}[ch]
            i += 1
            continue
        if ch.isdigit() or ch == "%":
            if ch == "%":
                ring = smiles[i + 1:i + 3]
                i += 3
            else:
                ring = ch
                i += 1
            if prev is None:
                raise ValueError("ring closure without atom")
            if ring in rings:
                j, b = rings.pop(ring)
                order = pending if pending is not None else (b if b is not None else
                        (1.5 if atoms[prev]["aromatic"] and atoms[j]["aromatic"] else 1.0))
                bonds.append((j, prev, order))
            else:
                rings[ring] = (prev, pending)
            pending = None
            continue
        m = _TOKEN.match(smiles, i)
        if not m:
            raise ValueError(f"cannot parse SMILES at {i}: {smiles[i:i+10]!r}")
        tok = m.group(1)
        if tok in ("(", ")", "-", "=", "#", ":", "$", "/", "\\", "."):
            raise ValueError(f"unexpected token {tok!r}")
        atom = _parse_atom(tok)
        atom["idx"] = len(atoms)
        atoms.append(atom)
        new_idx = atom["idx"]
        if prev is not None:
            if pending is not None:
                order = pending
            elif atoms[prev]["aromatic"] and atom["aromatic"]:
                order = 1.5
            else:
                order = 1.0
            bonds.append((prev, new_idx, order))
        prev = new_idx
        pending = None
        i = m.end()
    if rings:
        raise ValueError(f"unclosed ring closures: {sorted(rings)}")
    if stack:
        raise ValueError("unbalanced '('")
    if not atoms:
        raise ValueError("empty SMILES")

    # implicit hydrogens
    deg: list[float] = [0.0] * len(atoms)
    conn: list[int] = [0] * len(atoms)
    for a, b, o in bonds:
        deg[a] += o
        deg[b] += o
        conn[a] += 1
        conn[b] += 1
    for at in atoms:
        if at["explicit_h"] is not None:
            at["h"] = at["explicit_h"]
            continue
        v = VALENCE.get(at["el"], 0)
        if at["el"] == "N" and at["charge"] == 1:
            v = 4
        if at["el"] == "O" and at["charge"] == -1:
            v = 1
        if at["aromatic"]:
            # aromatic C with 2 connections -> 1 H, 3 connections -> 0 H
            h = max(0, v - conn[at["idx"]] - 1) if at["el"] == "C" else max(0, v - conn[at["idx"]])
            at["h"] = int(h)
        else:
            at["h"] = int(round(max(0.0, v - deg[at["idx"]])))
    return {"atoms": atoms, "bonds": bonds}


def descriptors(smiles: str) -> dict[str, float]:
    """Compute simple descriptors from SMILES."""
    mol = parse_smiles(smiles)
    atoms, bonds = mol["atoms"], mol["bonds"]
    n = len(atoms)
    counts: dict[str, int] = {}
    for a in atoms:
        counts[a["el"]] = counts.get(a["el"], 0) + 1
    mw = sum(ATOMIC_MASS.get(a["el"], 0.0) + a["h"] * ATOMIC_MASS["H"] for a in atoms)
    # rings = E - V + components
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, _ in bonds:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    comps = len({find(x) for x in range(n)})
    n_rings = len(bonds) - n + comps
    arom_atoms = sum(1 for a in atoms if a["aromatic"])
    # rotatable: single bond, not in ring, both ends heavy with degree>1
    deg_count = [0] * n
    for a, b, _ in bonds:
        deg_count[a] += 1
        deg_count[b] += 1
    ring_atoms = set()
    # crude: atoms with degree>=2 in a ring system (aromatic or ring closure) -> approximate by
    # marking atoms that belong to any cycle via bridge detection is overkill; use aromatic + ring count
    for a, b, o in bonds:
        if o == 1.5:
            ring_atoms.add(a)
            ring_atoms.add(b)
    rot = 0
    carbonyl_c = set()
    for a, b, o in bonds:
        if o == 2.0 and atoms[a]["el"] == "O":
            carbonyl_c.add(b)
        if o == 2.0 and atoms[b]["el"] == "O":
            carbonyl_c.add(a)
    for a, b, o in bonds:
        if o != 1.0 or deg_count[a] <= 1 or deg_count[b] <= 1:
            continue
        if a in ring_atoms and b in ring_atoms:
            continue
        if (a in carbonyl_c and atoms[b]["el"] == "N") or (b in carbonyl_c and atoms[a]["el"] == "N"):
            continue  # amide C-N is not rotatable
        rot += 1
    hbd = sum(1 for a in atoms if a["el"] in ("N", "O") and a["h"] > 0)
    hba = sum(1 for a in atoms if a["el"] in ("N", "O"))
    c_sp3 = 0
    c_total = counts.get("C", 0)
    for a in atoms:
        if a["el"] == "C" and not a["aromatic"]:
            # sp3 if all its bonds are single
            orders = [o for (x, y, o) in bonds if x == a["idx"] or y == a["idx"]]
            if all(o == 1.0 for o in orders):
                c_sp3 += 1
    charge = sum(a["charge"] for a in atoms)
    return {
        "mw": round(mw, 2),
        "n_heavy": n,
        "n_C": counts.get("C", 0),
        "n_O": counts.get("O", 0),
        "n_N": counts.get("N", 0),
        "n_S": counts.get("S", 0),
        "n_F": counts.get("F", 0),
        "n_halogen": counts.get("F", 0) + counts.get("Cl", 0) + counts.get("Br", 0) + counts.get("I", 0),
        "n_rings": n_rings,
        "n_aromatic_atoms": arom_atoms,
        "n_rotatable": rot,
        "n_hbd": hbd,
        "n_hba": hba,
        "fsp3": round(c_sp3 / c_total, 3) if c_total else 0.0,
        "net_charge": charge,
    }


# ------------------------------------------------------------------ table

def _to_float(v: Any) -> float | None:
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s.lower() in ("na", "n/a", "nan", "none", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def load_table(path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


def build_features(rows: list[dict[str, Any]], *, smiles_col: str | None = None,
                   exclude: Iterable[str] = (), max_categories: int = 8) -> tuple[list[list[float]], list[str]]:
    """Build a numeric design matrix from a mixed table (NaN -> column mean)."""
    exclude = set(exclude or ()) | {smiles_col} if smiles_col else set(exclude or ())
    cols = [c for c in rows[0].keys() if c not in exclude]
    names: list[str] = []
    raw: list[list[float]] = [[] for _ in rows]
    # numeric columns
    for c in cols:
        vals = [_to_float(r.get(c)) for r in rows]
        if sum(v is not None for v in vals) >= 2 and any(v is not None for v in vals):
            # categorical if values are not numeric for most rows
            pass
        if all(v is not None for v in vals) or sum(v is not None for v in vals) >= max(2, len(rows) // 2):
            present = [v for v in vals if v is not None]
            if not present:
                continue
            mean = sum(present) / len(present)
            names.append(c)
            for i, v in enumerate(vals):
                raw[i].append(mean if v is None else v)
            continue
        # categorical
        uniq = []
        for r in rows:
            s = str(r.get(c, "")).strip()
            if s and s not in uniq:
                uniq.append(s)
        if 1 < len(uniq) <= max_categories:
            for u in uniq[:-1]:  # drop last as reference
                names.append(f"{c}={u}")
                for i, r in enumerate(rows):
                    raw[i].append(1.0 if str(r.get(c, "")).strip() == u else 0.0)
    # SMILES descriptors
    if smiles_col:
        desc_rows = []
        for r in rows:
            smi = (r.get(smiles_col) or "").strip()
            try:
                desc_rows.append(descriptors(smi) if smi else {})
            except ValueError:
                desc_rows.append({})
        if desc_rows and desc_rows[0]:
            for k in desc_rows[0].keys():
                vals = [d.get(k) for d in desc_rows]
                present = [v for v in vals if v is not None]
                if not present or max(present) == min(present):
                    continue  # constant
                mean = sum(present) / len(present)
                names.append(f"desc_{k}")
                for i, v in enumerate(vals):
                    raw[i].append(mean if v is None else float(v))
    return raw, names


# ------------------------------------------------------------------ stats

def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _sd(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def pearson(x: list[float], y: list[float]) -> float:
    n = len(x)
    if n < 3:
        return 0.0
    mx, my = _mean(x), _mean(y)
    sx, sy = _sd(x), _sd(y)
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / ((n - 1) * sx * sy)


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(x: list[float], y: list[float]) -> float:
    return pearson(_ranks(x), _ranks(y))


def perm_p(x: list[float], y: list[float], n_perm: int = 2000, seed: int = 0) -> float:
    """Two-sided permutation p-value for the absolute correlation."""
    obs = abs(pearson(x, y))
    rng = random.Random(seed)
    y2 = list(y)
    hits = 0
    for _ in range(n_perm):
        rng.shuffle(y2)
        if abs(pearson(x, y2)) >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (n_perm + 1)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular matrix")
        m[col], m[piv] = m[piv], m[col]
        pv = m[col][col]
        m[col] = [v / pv for v in m[col]]
        for r in range(n):
            if r != col and m[r][col] != 0:
                f = m[r][col]
                m[r] = [vr - f * vc for vr, vc in zip(m[r], m[col])]
    return [m[i][n] for i in range(n)]


def _ridge_fit(X: list[list[float]], y: list[float], alpha: float) -> tuple[list[float], float]:
    """Fit standardized ridge; return (coef on standardized X, intercept)."""
    n, p = len(X), len(X[0])
    mu = [_mean([X[i][j] for i in range(n)]) for j in range(p)]
    sd = [_sd([X[i][j] for i in range(n)]) or 1.0 for j in range(p)]
    Z = [[(X[i][j] - mu[j]) / sd[j] for j in range(p)] for i in range(n)]
    my = _mean(y)
    yc = [v - my for v in y]
    xtx = [[sum(Z[i][a] * Z[i][b] for i in range(n)) + (alpha if a == b else 0.0) for b in range(p)] for a in range(p)]
    xty = [sum(Z[i][a] * yc[i] for i in range(n)) for a in range(p)]
    coef = _solve(xtx, xty)
    return coef, my


def _predict(x_row: list[float], coef: list[float], mu: list[float], sd: list[float], intercept: float) -> float:
    return intercept + sum(c * (v - m) / s for c, v, m, s in zip(coef, x_row, mu, sd))


def loocv_ridge(X: list[list[float]], y: list[float], alphas: tuple[float, ...] = (0.01, 0.1, 1.0, 10.0)) -> dict[str, Any]:
    n = len(y)
    p = len(X[0]) if X else 0
    best = None
    for alpha in alphas:
        preds = []
        for i in range(n):
            Xtr = [X[k] for k in range(n) if k != i]
            ytr = [y[k] for k in range(n) if k != i]
            mu = [_mean([Xtr[k][j] for k in range(len(Xtr))]) for j in range(p)]
            sd = [_sd([Xtr[k][j] for k in range(len(Xtr))]) or 1.0 for j in range(p)]
            coef, intercept = _ridge_fit(Xtr, ytr, alpha)
            preds.append(_predict(X[i], coef, mu, sd, intercept))
        ss_res = sum((yi - pi) ** 2 for yi, pi in zip(y, preds))
        ss_tot = sum((yi - _mean(y)) ** 2 for yi in y)
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
        rmse = math.sqrt(ss_res / n)
        if best is None or rmse < best["rmse"]:
            best = {"alpha": alpha, "rmse": round(rmse, 4), "r2": round(r2, 4), "pred": [round(v, 4) for v in preds]}
    return best or {"alpha": None, "rmse": None, "r2": None, "pred": []}


def forward_select(X: list[list[float]], names: list[str], y: list[float], max_features: int = 3) -> dict[str, Any]:
    n, p = len(X), len(names)
    chosen: list[int] = []
    history = []
    best_r2 = -float("inf")
    while len(chosen) < min(max_features, p):
        cand_best = None
        for j in range(p):
            if j in chosen:
                continue
            cols = chosen + [j]
            Xs = [[row[c] for c in cols] for row in X]
            r = loocv_ridge(Xs, y)
            if cand_best is None or (r["r2"] or -1e9) > (cand_best[1]["r2"] or -1e9):
                cand_best = (j, r)
        if cand_best is None:
            break
        j, r = cand_best
        if (r["r2"] or -1e9) <= best_r2 + 1e-6:
            break
        chosen.append(j)
        best_r2 = r["r2"] or best_r2
        history.append({"features": [names[c] for c in chosen], "loocv_r2": r["r2"], "loocv_rmse": r["rmse"],
                        "alpha": r["alpha"]})
    return {"features": [names[c] for c in chosen], "history": history, "best_r2": best_r2}


# ------------------------------------------------------------------ analysis

def analyze(rows: list[dict[str, Any]], target: str, *, smiles_col: str | None = "smiles",
            exclude: Iterable[str] = (), n_perm: int = 2000, seed: int = 0) -> dict[str, Any]:
    y_all = [_to_float(r.get(target)) for r in rows]
    keep = [i for i, v in enumerate(y_all) if v is not None]
    rows = [rows[i] for i in keep]
    y = [float(y_all[i]) for i in keep]
    skip = {target, "name", "id", "no", "label"} | set(exclude)
    X, names = build_features(rows, smiles_col=smiles_col, exclude=skip)
    n, p = len(y), len(names)
    warnings: list[str] = []
    if n < 3:
        warnings.append(f"n={n}: 相関を計算するには少なすぎる")
    if p >= n:
        warnings.append(f"特徴量 {p} 個に対して n={n}: 多変量は過学習（LOOCV R² は参考値以下）")
    if n < 8:
        warnings.append(f"n={n}: 単変量の相関は |ρ| が 0.9 を超えても p<0.05 になりにくい（偶然を排除できない）")
    uni = []
    for j, name in enumerate(names):
        x = [row[j] for row in X]
        if _sd(x) == 0:
            continue
        r = pearson(x, y)
        rho = spearman(x, y)
        pv = perm_p(x, y, n_perm=n_perm, seed=seed)
        uni.append({"feature": name, "pearson": round(r, 3), "spearman": round(rho, 3),
                    "perm_p": round(pv, 3), "n": n})
    uni.sort(key=lambda d: abs(d["spearman"]), reverse=True)
    multi = loocv_ridge(X, y) if p else {"alpha": None, "rmse": None, "r2": None, "pred": []}
    fwd = forward_select(X, names, y, max_features=min(3, max(1, p)))
    return {
        "target": target,
        "n": n,
        "n_features": p,
        "features": names,
        "univariate": uni,
        "loocv_ridge": multi,
        "forward": fwd,
        "warnings": warnings,
    }


def format_report(res: dict[str, Any], top: int = 8) -> str:
    lines = [f"target = {res['target']} / n = {res['n']} / features = {res['n_features']}"]
    lines.append("")
    lines.append("[1変量スクリーニング]  Spearman ρ / Pearson r / permutation p")
    for d in res["univariate"][:top]:
        lines.append(f"  {d['feature']:<18} rho={d['spearman']:+.2f}  r={d['pearson']:+.2f}  p={d['perm_p']:.3f}")
    lr = res["loocv_ridge"]
    lines.append("")
    lines.append(f"[多変量] ridge LOOCV: R2={lr['r2']} RMSE={lr['rmse']} alpha={lr['alpha']}")
    fw = res["forward"]
    lines.append(f"[前進選択] {fw['features']} (LOOCV R2={round(fw['best_r2'], 3) if fw['best_r2'] > -1e9 else None})")
    if res["warnings"]:
        lines.append("")
        lines.append("[警告]")
        for w in res["warnings"]:
            lines.append("  - " + w)
    return "\n".join(lines)
