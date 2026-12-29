"""Tests for the review fixes (OR/AND leak consistency, cycle detection, 6M lint exception)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import lint as L  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _or_tree(leak: float) -> Tree:
    g = Node(id="G", logic="OR", claim="root", children=["A", "B"])
    a = Node(id="A", claim="a", prior=0.5, cost=Cost(runs=1), tags=["method"], parent="G")
    b = Node(id="B", claim="b", prior=0.5, cost=Cost(runs=1), tags=["method"], parent="G")
    return Tree(nodes={"G": g, "A": a, "B": b}, root_id="G", leak=leak)


def test_or_leak_matches_resolve() -> None:
    t = _or_tree(0.1)
    assert abs(t.prob("G") - 0.775) < 1e-9
    assert abs(t.resolve().p - t.prob("G")) < 1e-9, (t.resolve().p, t.prob("G"))


def test_and_leak_matches_resolve() -> None:
    g = Node(id="G", logic="AND", claim="root", children=["A", "B"])
    a = Node(id="A", claim="a", prior=0.5, cost=Cost(runs=1), tags=["method"], parent="G")
    b = Node(id="B", claim="b", prior=0.5, cost=Cost(runs=1), tags=["method"], parent="G")
    t = Tree(nodes={"G": g, "A": a, "B": b}, root_id="G", leak=0.1)
    assert abs(t.prob("G") - 0.325) < 1e-9
    assert abs(t.resolve().p - t.prob("G")) < 1e-9


def test_validate_raises_valueerror_on_cycle() -> None:
    g = Node(id="G", logic="OR", claim="root", children=["A"], prior=0.5)
    a = Node(id="A", logic="OR", claim="a", children=["G"], parent="G")
    t = Tree(nodes={"G": g, "A": a}, root_id="G")
    try:
        t.validate()
        raise AssertionError("expected ValueError")
    except ValueError as e:
        assert "cycle" in str(e)


def test_lint_does_not_recurse_forever_on_cycle() -> None:
    g = Node(id="G", logic="OR", claim="root", children=["A"], prior=0.5)
    a = Node(id="A", logic="OR", claim="a", children=["G"], parent="G")
    t = Tree(nodes={"G": g, "A": a}, root_id="G")
    findings = L.lint_tree(t)          # must not raise RecursionError
    assert isinstance(findings, list)


def _sixm_tree(cats: list[str]) -> Tree:
    kids = []
    nodes = {"G0": Node(id="G0", logic="OR", claim="root", children=[])}
    for i, cat in enumerate(cats):
        gid = f"G_{cat}_{i}"
        nodes[gid] = Node(id=gid, logic="OR", claim=cat, tags=[cat], parent="G0", children=[f"H{i}"])
        nodes[f"H{i}"] = Node(id=f"H{i}", claim=f"{cat} の仮説", falsification="差が 10 未満なら反証",
                              prior=0.2, cost=Cost(runs=1), tags=[cat], parent=gid)
        nodes["G0"].children.append(gid)
        kids.append(gid)
    nodes["OUT"] = Node(id="OUT", claim="outside", prior=0.1, cost=Cost(runs=10),
                        tags=["outside"], parent="G0", outside=True)
    nodes["G0"].children.append("OUT")
    return Tree(nodes=nodes, root_id="G0")


def test_lint_6m_root_shape_exempt() -> None:
    t = _sixm_tree(["man", "machine", "material", "method", "measurement", "environment"])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "or_many_children" not in codes


def test_lint_6m_duplicate_categories_still_warn() -> None:
    t = _sixm_tree(["method", "method", "method", "method", "method"])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "or_many_children" in codes


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
