"""Case test: paper helicopter 16-run screening (Box 1991)."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree.tree import Tree  # noqa: E402

CASE = ROOT / "projects" / "paper-helicopter"
FACTORS = ["P", "W", "L", "B", "C", "F", "T", "M"]
PUBLISHED = {"P": 0.13, "W": 0.77, "L": -0.40, "B": 0.02, "C": 0.05, "F": -0.10, "T": -0.15, "M": 0.17}


def load():
    with open(CASE / "data" / "helicopter_16runs.csv", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def effects(rows):
    out = {}
    for f in FACTORS:
        plus = [float(r["flight_time"]) for r in rows if r[f] == "+"]
        minus = [float(r["flight_time"]) for r in rows if r[f] == "-"]
        out[f] = sum(plus) / len(plus) - sum(minus) / len(minus)
    return out


def test_design_is_balanced() -> None:
    rows = load()
    assert len(rows) == 16
    for f in FACTORS:
        assert sum(1 for r in rows if r[f] == "+") == 8, f


def test_effects_match_box_1991() -> None:
    eff = effects(load())
    for f, target in PUBLISHED.items():
        assert abs(eff[f] - target) < 0.01, (f, eff[f], target)


def test_tree_resolves_to_wing_and_body() -> None:
    rows = load()
    eff = effects(rows)
    y = [float(r["flight_time"]) for r in rows]
    grand = sum(y) / len(y)
    b = {f: eff[f] / 2 for f in FACTORS}
    resid = [yi - (grand + sum(b[f] * (1 if r[f] == "+" else -1) for f in FACTORS)) for yi, r in zip(y, rows)]
    sigma = math.sqrt(sum(e * e for e in resid) / (16 - 1 - 8))
    se = sigma * 0.5
    tree = Tree.load(CASE / "tree.yaml")
    for f in FACTORS:
        t = eff[f] / se
        tree.apply_lr(f"H_{f}", min(math.exp(0.5 * t * t), 1e6))
    tree.prune()
    assert tree.nodes["H_W"].status == "supported"
    assert tree.nodes["H_L"].status == "supported"
    assert tree.nodes["G0"].status == "supported"
    for f in ["P", "B", "C", "F", "T", "M"]:
        assert tree.nodes[f"H_{f}"].status == "pruned", f


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
