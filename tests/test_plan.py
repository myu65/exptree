"""Tests for AR-thread improvements: requires (Q29), deadline/resource plan (Q30/Q31), same_object, split."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import lint as L  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _tree(**kw) -> Tree:
    nodes = {
        "R": Node(id="R", logic="AND", claim="root", children=["A", "B"]),
        "A": Node(id="A", claim="a", prior=0.6, cost=Cost(days=2), parent="R", falsification="x が 1 未満なら反証",
                  tags=["method"]),
        "B": Node(id="B", claim="b", prior=0.5, cost=Cost(days=7), parent="R", falsification="x が 1 未満なら反証",
                  tags=["method"], requires=["A"]),
    }
    return Tree(nodes=nodes, root_id="R", **kw)


def test_requires_blocks_ranking_until_supported() -> None:
    t = _tree()
    ids = [r["node_id"] for r in t.ranking()]
    assert "B" not in ids and "A" in ids
    assert [b["node"] for b in t.blocked_leaves()] == ["B"]
    t.nodes["A"].status = "supported"
    ids = [r["node_id"] for r in t.ranking()]
    assert "B" in ids and not t.blocked_leaves()


def test_plan_deadline_and_start_by() -> None:
    t = _tree(deadline_days=30)
    t.nodes["A"].status = "supported"
    p = t.plan()
    assert p["rows"] and p["rows"][0]["node"] == "B"
    assert p["rows"][0]["lead_days"] == 7
    assert p["rows"][0]["start_by_day"] == 23.0     # 30 - 7


def test_plan_resource_over_budget() -> None:
    t = _tree(resources={"wet_slot": 1})
    t.nodes["A"].status = "supported"
    t.nodes["B"].resource = {"wet_slot": 2}
    p = t.plan()
    assert "wet_slot" in p["resources_over"]
    assert p["resources_over"]["wet_slot"]["used"] == 2.0


def test_same_object_scope_mismatch_lint() -> None:
    t = _tree()
    t.nodes["R"].same_object = True
    t.nodes["A"].scope = "within_lot"
    t.nodes["B"].scope = "between_lot"
    t.nodes["A"].status = "supported"
    t.nodes["B"].status = "supported"
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "same_object_scope_mismatch" in codes


def test_requires_unknown_lint() -> None:
    t = _tree()
    t.nodes["B"].requires = ["NOPE"]
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "requires_unknown" in codes


def test_split_moves_subtree() -> None:
    from exptree.cli import _cmd_split
    import argparse

    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "dev.yaml"
        dst = Path(d) / "prod.yaml"
        t = _tree()
        t.save(src)
        ns = argparse.Namespace(tree=str(src), node="B", to=str(dst), keep_pointer=False)
        assert _cmd_split(ns) == 0
        t2 = Tree.load(src)
        assert "B" not in t2.nodes
        t3 = Tree.load(dst)
        assert t3.root_id == "B" and "B" in t3.nodes


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
