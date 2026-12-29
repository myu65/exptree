"""Tests for exact Bayesian inference on the hypothesis tree."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import bn  # noqa: E402
from exptree.tree import Node, Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity" / "tree.yaml"


def _or_tree() -> Tree:
    g = Node(id="G", logic="OR", claim="G", children=["A", "B"])
    a = Node(id="A", claim="A", prior=0.5, parent="G")
    b = Node(id="B", claim="B", prior=0.5, parent="G")
    return Tree(nodes={"G": g, "A": a, "B": b}, root_id="G")


def test_no_evidence_matches_forward_prob() -> None:
    t = Tree.load(CASE)
    post = bn.infer(t)
    assert max(abs(post[k] - t.prob(k)) for k in post) < 1e-9


def test_explaining_away() -> None:
    tt = _or_tree()
    assert abs(bn.infer(tt)["G"] - 0.75) < 1e-9
    p_a = bn.infer(tt, {"G": True})["A"]
    assert abs(p_a - 2 / 3) < 1e-6
    p_b = bn.infer(tt, {"G": True, "A": True})["B"]
    assert abs(p_b - 0.5) < 1e-9          # explained away
    assert p_b < p_a


def test_evidence_propagates_to_root() -> None:
    t = Tree.load(CASE)
    lo = bn.infer(t, {"H_salt": False})["G0"]
    hi = bn.infer(t, {"H_salt": True})["G0"]
    assert lo < t.root_prob() < hi
    assert abs(bn.infer(t, {"H_salt": True})["SOL"] - 1.0) < 1e-9


def test_and_gate() -> None:
    g = Node(id="G", logic="AND", claim="G", children=["A", "B"])
    a = Node(id="A", claim="A", prior=0.8, parent="G")
    b = Node(id="B", claim="B", prior=0.6, parent="G")
    tt = Tree(nodes={"G": g, "A": a, "B": b}, root_id="G")
    assert abs(bn.infer(tt)["G"] - 0.48) < 1e-9
    assert abs(bn.infer(tt, {"G": True})["B"] - 1.0) < 1e-9


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
