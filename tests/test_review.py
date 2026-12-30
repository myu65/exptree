"""Tests for the 3-pass tree review."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import review as R  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _bad_tree() -> Tree:
    nodes = {
        "R": Node(id="R", logic="OR", claim="root", children=["A", "B"]),
        "A": Node(id="A", claim="a かも", prior=0.05, cost=Cost(runs=1), parent="R", tags=["method"]),
        "B": Node(id="B", claim="b " + "x" * 80, prior=0.5, cost=Cost(runs=1), parent="R", tags=["method"],
                  falsification="差が大きければ反証"),
    }
    return Tree(nodes=nodes, root_id="R")


def test_bad_tree_has_all_three_passes() -> None:
    res = R.review_tree(_bad_tree())
    assert res["counts"][1] > 0 and res["counts"][2] > 0 and res["counts"][3] > 0
    codes = {it["code"] for p in res["passes"].values() for it in p}
    assert "or_without_outside" in codes or "missing_category" in codes
    assert "falsification_missing" in codes
    assert "prior_without_rationale" in codes


def test_good_tree_is_clean() -> None:
    cats = ["man", "machine", "material", "method", "measurement", "environment"]
    nodes = {"R": Node(id="R", logic="OR", claim="root", children=[])}
    for i, c in enumerate(cats):
        nid = f"H{i}"
        nodes[nid] = Node(id=nid, claim=f"仮説{i} が原因である", prior=0.2, cost=Cost(runs=1), parent="R", tags=[c],
                          falsification="効果が 10 未満なら反証", rationale="過去の傾向から")
        nodes["R"].children.append(nid)
    nodes["OUT"] = Node(id="OUT", claim="ツリー外", prior=0.1, cost=Cost(runs=10), parent="R", tags=["outside"],
                        outside=True)
    nodes["R"].children.append("OUT")
    res = R.review_tree(Tree(nodes=nodes, root_id="R"))
    assert res["counts"][2] == 0, res["passes"][2]


def test_record_review_appends_ledger() -> None:
    with tempfile.TemporaryDirectory() as d:
        lp = Path(d) / "ledger.jsonl"
        res = R.review_tree(_bad_tree())
        R.record_review(lp, res, 1)
        assert "tree_review" in lp.read_text(encoding="utf-8")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
