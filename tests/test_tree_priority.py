"""Tests for yamlite / tree / priority (Phase 1). Stdlib only.

Run:
    python tests/test_tree_priority.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import priority as P  # noqa: E402
from exptree import yamlite  # noqa: E402
from exptree.tree import Tree  # noqa: E402

TREE_PATH = ROOT / "projects" / "euv-resist" / "tree.yaml"


def approx(a: float, b: float, tol: float = 1e-3) -> bool:
    return abs(a - b) <= tol


def test_yamlite_roundtrip() -> None:
    data = yamlite.loads(
        """
project: t
nodes:
  - id: A
    logic: OR
    claim: "hello: world"
    prior: 0.5
    cost: {money_jpy: 100, days: 2, runs: 1}
    tags: [x, y]
"""
    )
    assert data["project"] == "t"
    n = data["nodes"][0]
    assert n["id"] == "A" and n["logic"] == "OR"
    assert n["claim"] == "hello: world"
    assert n["cost"] == {"money_jpy": 100, "days": 2, "runs": 1}
    assert n["tags"] == ["x", "y"]
    text = yamlite.dumps(data)
    again = yamlite.loads(text)
    assert again == data


def test_prior_propagation() -> None:
    t = Tree.load(TREE_PATH)
    assert approx(t.prob("S"), 1 - (1 - 0.55) * (1 - 0.45) * (1 - 0.40))
    assert approx(t.prob("L"), 1 - (1 - 0.50) * (1 - 0.40) * (1 - 0.35) * (1 - 0.45))
    assert approx(t.prob("CAR"), t.prob("S") * t.prob("L"))
    assert approx(t.root_prob(), 1 - (1 - t.prob("CAR")) * (1 - 0.35))
    assert approx(t.root_prob(), 0.844, 2e-3)


def test_minimal_order_and_cost() -> None:
    t = Tree.load(TREE_PATH)
    order = t.minimal_order()
    assert order == ["S1", "S2", "S3", "L4", "L1", "L2", "L3", "MOR"], order
    assert approx(t.expected_cost(), 12.42, 0.05), t.expected_cost()


def test_ranking_and_voi() -> None:
    t = Tree.load(TREE_PATH)
    rows = t.ranking()
    assert rows[0]["node_id"] == "S1"
    assert rows[0]["gate"] == "OR"
    assert rows[0]["voi"] > 0
    assert all(r["voi"] >= 0 for r in rows)
    # AND-child rule: CAR's children (S, L) are resolved first in the DP
    res = t.resolve()
    car = [k for k in res.children if k.node_id == "CAR"][0]
    assert [k.node_id for k in car.children] == ["S", "L"]


def test_outcome_true_prunes_siblings() -> None:
    t = Tree.load(TREE_PATH)
    out = t.apply_outcome("S1", "true")
    assert out["status"] == "supported"
    assert t.nodes["S"].status == "supported"
    pruned = t.prune()
    assert "S2" in pruned and "S3" in pruned
    assert t.minimal_order()[0] == "L4"
    assert approx(t.root_prob(), 0.930, 2e-3)


def test_outcome_false_moves_to_next_child() -> None:
    t = Tree.load(TREE_PATH)
    t.apply_outcome("S1", "false")
    assert t.nodes["S1"].status == "refuted"
    assert t.nodes["S"].status == "open"
    assert t.minimal_order()[0] == "S2"
    assert approx(t.root_prob(), 0.739, 2e-3)


def test_lr_update() -> None:
    t = Tree.load(TREE_PATH)
    out = t.apply_lr("S1", 6.0)
    assert approx(out["posterior"], 0.88, 1e-3)
    assert out["status"] == "inconclusive"


def test_validate_warns_on_missing_falsification() -> None:
    data = yamlite.loads(
        """
project: tiny
goal: {id: R}
nodes:
  - id: R
    logic: OR
    claim: root
  - id: A
    parent: R
    claim: leaf without falsification
    prior: 0.5
    cost: {money_jpy: 100000, days: 3, runs: 1}
"""
    )
    t = Tree.from_dict(data)
    w = t.validate()
    assert any("falsification" in x for x in w), w


def test_what_if_does_not_mutate() -> None:
    t = Tree.load(TREE_PATH)
    p0 = t.root_prob()
    P.what_if(t, "S1", "true")
    assert approx(t.root_prob(), p0)


def test_advise_no_information_triggers_redesign() -> None:
    t = Tree.load(TREE_PATH)
    t.apply_lr("S1", 1.2)
    res = P.advise(t, node_id="S1")
    assert res["decision"] == "redesign_test", res
    assert res["diagnoses"][0]["label"] == "no_information"
    assert res["next"]["node_id"] == "S2"


def test_advise_weak_positive_switches_branch() -> None:
    t = Tree.load(TREE_PATH)
    t.apply_lr("S1", 3.0)
    res = P.advise(t, node_id="S1")
    assert res["diagnoses"][0]["label"] == "weak_evidence"
    assert res["decision"] == "next"
    assert res["next"]["node_id"] == "L4", res["next"]


def test_advise_near_threshold_and_stop() -> None:
    t = Tree.load(TREE_PATH)
    t.apply_lr("S1", 6.0)
    res = P.advise(t, node_id="S1")
    assert res["diagnoses"][0]["label"] == "near_supported"
    assert res["next"]["node_id"] == "L4"
    # resolve both branches -> root supported -> stop
    t.apply_outcome("S1", "true")
    t.apply_outcome("L1", "true")
    res2 = P.advise(t)
    assert res2["decision"] == "stop", res2
    assert t.nodes["G0"].status == "supported"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
