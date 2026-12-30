"""binarize: every gate has 2 children, only decidable leaves, top priority first."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import binarize as B  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def _tree() -> Tree:
    nodes = [
        {"id": "R", "kind": "question", "logic": "OR", "claim": "原因"},
        {"id": "A", "parent": "R", "kind": "claim", "claim": "候補A", "prior": 0.4, "cost": {"runs": 2},
         "falsification": "差が 5% 未満なら反証"},
        {"id": "B", "parent": "R", "kind": "claim", "claim": "候補B", "prior": 0.2, "cost": {"runs": 2},
         "falsification": "差が 5% 未満なら反証"},
        {"id": "C", "parent": "R", "kind": "claim", "claim": "候補C", "prior": 0.1, "cost": {"runs": 1},
         "falsification": "差が 5% 未満なら反証"},
        {"id": "D", "parent": "R", "kind": "claim", "claim": "候補D", "prior": 0.2, "cost": {"runs": 2},
         "falsification": "差が 5% 未満なら反証"},
        # undecidable: no numeric falsification
        {"id": "U", "parent": "R", "kind": "claim", "claim": "反証条件なし", "prior": 0.1, "cost": {"runs": 2},
         "falsification": ""},
        # undecidable: infeasible
        {"id": "V", "parent": "R", "kind": "claim", "claim": "実施不可", "prior": 0.1, "cost": {"runs": 2},
         "falsification": "差が 5% 未満なら反証", "feasible": 0.05},
    ]
    return Tree.from_dict({"project": "t", "goal": {"id": "R", "claim": "原因"}, "nodes": nodes})


def test_binary_and_decidable() -> None:
    t = _tree()
    bt = B.binarize(t)
    gates = [n for n in bt.nodes.values() if not n.is_leaf]
    assert gates and all(len(g.children) == 2 for g in gates)
    leaves = {n.id for n in bt.nodes.values() if n.is_leaf}
    # undecidable leaves stay in the tree (pushed to the bottom), not dropped
    assert leaves == {"A", "B", "C", "D", "U", "V"}
    assert not B.is_decidable(bt.nodes["U"]) and not B.is_decidable(bt.nodes["V"])
    # ... unless asked to drop them
    bt2 = B.binarize(t, drop_undecidable=True)
    assert {n.id for n in bt2.nodes.values() if n.is_leaf} == {"A", "B", "C", "D"}


def test_undecidable_at_bottom() -> None:
    t = _tree()
    bt = B.binarize(t)
    order = [r["node_id"] for r in bt.ranking()]
    # the last two entries in ranking order are the undecidable ones
    assert set(order[-2:]) == {"U", "V"}
    # leftmost leaf path must hit a decidable leaf
    cur = bt.root_id
    while not bt.nodes[cur].is_leaf:
        cur = bt.nodes[cur].children[0]
    assert cur in {"A", "B", "C", "D"}


def test_priority_order() -> None:
    t = _tree()
    bt = B.binarize(t)
    assert bt.ranking()[0]["node_id"] == t.ranking()[0]["node_id"] == "A"
    # the leftmost leaf of the binarized tree must be the top-priority one
    cur = bt.root_id
    while not bt.nodes[cur].is_leaf:
        cur = bt.nodes[cur].children[0]
    assert cur == "A"


def test_synthetic_labels_list_remaining() -> None:
    bt = B.binarize(_tree())
    labels = [n.claim for n in bt.nodes.values() if not n.is_leaf and n.id.startswith("R_b")]
    assert labels and all(lb.startswith("残り:") for lb in labels)


def test_describe() -> None:
    assert "2分岐: OK" in B.describe(B.binarize(_tree()))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
