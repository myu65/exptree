"""Tests for data-driven hypothesis drafting."""
from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import draft as D  # noqa: E402
from exptree.tree import Node, Tree  # noqa: E402


def _toy(n: int = 40, p: int = 6, seed: int = 0):
    rng = random.Random(seed)
    names = [f"x{j}" for j in range(1, p + 1)]
    X, y = [], []
    for _ in range(n):
        row = [rng.uniform(0, 1) for _ in range(p)]
        X.append(row)
        y.append(2.0 * row[0] - 3.0 * row[1] + rng.gauss(0, 0.05))
    return X, y, names


def _tree() -> Tree:
    g = Node(id="G", logic="OR", claim="root", children=["A"])
    a = Node(id="A", claim="A", prior=0.5, parent="G")
    return Tree(nodes={"G": g, "A": a}, root_id="G")


def test_candidate_leaves_and_attach() -> None:
    X, y, names = _toy()
    cands = D.candidate_leaves(X, names, y, top=3, n_boot=15, seed=1)
    assert len(cands) == 3
    assert {"x1", "x2"} <= {c["name"] for c in cands}
    assert all(0.1 <= c["prior"] <= 0.9 for c in cands)

    tree = _tree()
    nodes = D.make_nodes(cands, "A", "y")
    added = D.attach(tree, nodes, "A")
    assert len(added) == 3
    assert all(nid in tree.nodes for nid in added)
    assert all(nid in tree.nodes["A"].children for nid in added)
    # duplicate attach is a no-op
    assert D.attach(tree, nodes, "A") == []
    # round-trip save/load
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "tree.yaml"
        tree.save(path)
        t2 = Tree.load(path)
        assert set(added) <= set(t2.nodes)
        assert t2.nodes[added[0]].rationale.startswith("select(")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
