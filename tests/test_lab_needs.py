"""Tests for lab/equipment (needs), update --obs, review round filter, lean_stop gating."""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import lint as L  # noqa: E402
from exptree import review as R  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _tree(equipment=None) -> Tree:
    nodes = {
        "R": Node(id="R", logic="OR", claim="root", children=["A", "B"]),
        "A": Node(id="A", claim="a が原因", prior=0.3, cost=Cost(runs=1), parent="R", tags=["method"],
                  falsification="差が 10 未満なら反証", rationale="x", needs=["TEM"]),
        "B": Node(id="B", claim="b が原因", prior=0.3, cost=Cost(runs=1), parent="R", tags=["method"],
                  falsification="差が 10 未満なら反証", rationale="y", needs=["DSC"]),
    }
    return Tree(nodes=nodes, root_id="R", equipment=equipment)


def test_needs_unavailable_lint() -> None:
    t = _tree(equipment=["DSC"])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "needs_unavailable" in codes


def test_needs_available_ok() -> None:
    t = _tree(equipment=["DSC", "TEM"])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "needs_unavailable" not in codes


def test_review_round_filters_pass() -> None:
    t = _tree(equipment=["DSC"])
    r1 = R.review_tree(t, round_no=1)
    r2 = R.review_tree(t, round_no=2)
    assert set(r1["passes"].keys()) == {1}
    assert set(r2["passes"].keys()) == {2}
    assert r1["counts"][1] >= 1


def test_update_obs_records_measurements() -> None:
    from exptree.cli import _cmd_update
    from exptree import ledger as LG

    with tempfile.TemporaryDirectory() as d:
        tp = Path(d) / "tree.yaml"
        lp = Path(d) / "ledger.jsonl"
        t = _tree(equipment=["DSC", "TEM"])
        t.save(tp)
        ns = argparse.Namespace(tree=str(tp), node="A", lr="10", outcome=None, se=1.0, sp=1.0,
                                save=True, ledger=str(lp), note="", obs="haze=3.97;sd=0.1")
        assert _cmd_update(ns) == 0
        recs = [l for l in lp.read_text(encoding="utf-8").splitlines() if "experiment" in l]
        assert recs and "haze" in recs[0]


def test_lean_stop_not_when_undecided() -> None:
    from exptree import priority as P

    t = _tree(equipment=["DSC", "TEM"])
    t.goal = {"voi_value_units_per_nat": 5.0}
    res = P.prioritize(t)
    assert not res["lean_stop"]        # root P ~0.5: undecided


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
