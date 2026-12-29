"""Tests for the hypothesis lint."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import lint as L  # noqa: E402
from exptree.tree import Node, Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity" / "tree.yaml"


def _tree(leaf_claim: str, falsification: str = "", prior: float = 0.4, tags=None, cost: float = 1.0) -> Tree:
    g = Node(id="G", logic="OR", claim="root", children=["H"])
    h = Node(id="H", claim=leaf_claim, falsification=falsification, prior=prior,
             cost=__import__("exptree.tree", fromlist=["Cost"]).Cost(runs=cost),
             tags=(["method"] if tags is None else tags), parent="G")
    return Tree(nodes={"G": g, "H": h}, root_id="G")


def test_clean_leaf_passes() -> None:
    t = _tree("NaCl 濃度が最適域（0.5–1.5%）から外れている", "3点で差が 1,000 mPa·s 未満なら反証")
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "falsification_no_number" not in codes
    assert "claim_hedged" not in codes
    assert "no_6m_tag" not in codes


def test_flags_vague_and_missing() -> None:
    t = _tree("たぶん温度が原因かもしれない", "", prior=0.95, tags=[])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert {"falsification_missing", "claim_hedged", "prior_too_high", "no_6m_tag"} <= codes


def test_flags_gate_shapes() -> None:
    g = Node(id="G", logic="OR", claim="root", children=["A", "B", "C", "D", "E"])
    nodes = {"G": g}
    for k in ["A", "B", "C", "D", "E"]:
        nodes[k] = Node(id=k, claim=f"{k} が 10 未満", falsification="10 未満なら反証", prior=0.4,
                        cost=__import__("exptree.tree", fromlist=["Cost"]).Cost(runs=1),
                        tags=["method"], parent="G")
    t = Tree(nodes=nodes, root_id="G")
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "or_many_children" in codes


def test_surfactant_case_lints_ok() -> None:
    t = Tree.load(CASE)
    findings = L.lint_tree(t)
    errors = [f for f in findings if f["level"] == "error"]
    assert errors == [], errors


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
