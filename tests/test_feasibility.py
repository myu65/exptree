"""Tests for feasibility (feasible 0..1 + blocker): cost inflation, ranking, lint."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import lint as L  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _tree(feasible_a: float | None) -> Tree:
    nodes = {
        "G": Node(id="G", logic="OR", claim="root", children=["A", "B"]),
        "A": Node(id="A", claim="a", prior=0.6, cost=Cost(runs=2), parent="G", tags=["method"],
                  falsification="差が 10 未満なら反証", feasible=feasible_a, blocker="装置なし" if feasible_a is not None else ""),
        "B": Node(id="B", claim="b", prior=0.5, cost=Cost(runs=2), parent="G", tags=["method"],
                  falsification="差が 10 未満なら反証"),
    }
    return Tree(nodes=nodes, root_id="G")


def test_infeasible_leaf_cost_is_inflated() -> None:
    t = _tree(0.1)
    assert abs(t.leaf_cost(t.nodes["A"]) - 20.0) < 1e-9      # 2 / 0.1
    assert abs(t.leaf_cost(t.nodes["B"]) - 2.0) < 1e-9


def test_infeasible_leaf_deprioritised() -> None:
    t = _tree(0.1)
    order = [r["node_id"] for r in t.ranking()]
    assert order.index("B") < order.index("A")
    t2 = _tree(None)
    order2 = [r["node_id"] for r in t2.ranking()]
    assert order2.index("A") < order2.index("B")


def test_lint_feasible_without_reason() -> None:
    t = _tree(0.0)
    t.nodes["A"].blocker = ""
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "feasible_without_reason" in codes


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
