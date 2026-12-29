"""Tests for cheminfo-lite (SMILES descriptors + small-N feature discovery). Stdlib only."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import cheminfo as C  # noqa: E402

CSV = ROOT / "projects" / "euv-resist" / "data" / "pag_naphthalimide.csv"


def approx(a: float, b: float, tol: float = 0.05) -> bool:
    return abs(a - b) <= tol


def test_smiles_basic_descriptors() -> None:
    assert approx(C.descriptors("CCO")["mw"], 46.07)
    assert approx(C.descriptors("c1ccccc1")["mw"], 78.11)
    assert C.descriptors("c1ccccc1")["n_rings"] == 1
    assert C.descriptors("c1ccccc1")["n_aromatic_atoms"] == 6
    assert approx(C.descriptors("CC(=O)O")["mw"], 60.05)
    assert C.descriptors("CCO")["n_hbd"] == 1
    assert C.descriptors("c1ccc2ccccc2c1")["n_rings"] == 2


def test_smiles_naphthalimide_and_pag() -> None:
    core = C.descriptors("O=C1NC(=O)c2cccc3cccc1c23")
    assert approx(core["mw"], 197.19, 0.1)
    assert core["n_rings"] == 3 and core["n_aromatic_atoms"] == 10
    rows = C.load_table(CSV)
    d1a = C.descriptors(rows[0]["smiles"])
    assert approx(d1a["mw"], 505.56, 0.2)
    assert d1a["n_S"] == 2 and d1a["n_rings"] == 5
    d1d = C.descriptors(rows[3]["smiles"])
    assert d1d["n_F"] == 3
    assert d1d["mw"] > d1a["mw"]


def test_smiles_rejects_bad_input() -> None:
    for bad in ["C1CC", "C(", "C)", "x", ""]:
        try:
            C.descriptors(bad)
            raise AssertionError(f"should fail: {bad!r}")
        except ValueError:
            pass


def test_correlation_and_perm() -> None:
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]
    assert approx(C.pearson(x, y), 1.0, 1e-9)
    assert approx(C.spearman(x, y), 1.0, 1e-9)
    assert C.perm_p(x, y, n_perm=500) < 0.05
    z = [5, 4, 3, 2, 1]
    assert approx(C.spearman(x, z), -1.0, 1e-9)


def test_loocv_ridge_linear() -> None:
    X = [[i, i * 0.5] for i in range(1, 11)]
    y = [3 * row[0] - 2 * row[1] + 1 for row in X]
    res = C.loocv_ridge(X, y)
    assert res["r2"] > 0.99, res


def test_analyze_small_n_warnings() -> None:
    rows = C.load_table(CSV)
    res = C.analyze(rows, "phi_a_pct", exclude=["phi_p_pct", "ebl_dose_uC_cm2", "dose_254_min"])
    assert res["n"] == 5
    assert res["n_features"] >= 8
    assert any("n=5" in w for w in res["warnings"])
    top = res["univariate"][0]
    assert top["feature"] == "desc_n_rotatable", top
    assert approx(top["spearman"], 0.95, 0.05)


def test_missing_values_are_imputed() -> None:
    rows = [
        {"name": "a", "x": "1", "cat": "A", "smiles": "CCO", "y": "1"},
        {"name": "b", "x": "", "cat": "B", "smiles": "CCN", "y": "2"},
        {"name": "c", "x": "3", "cat": "A", "smiles": "CCC", "y": "3"},
    ]
    X, names = C.build_features(rows, smiles_col="smiles", exclude={"y", "name"})
    assert len(X) == 3 and len(names) == len(X[0])
    assert "x" in names and "desc_mw" in names


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
