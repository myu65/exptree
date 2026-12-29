"""Tests for the experiment layer (Q21/Q22), stop layers (Q26), LR ranges (Q25), relation (Q27)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import experiments as X  # noqa: E402
from exptree import lint as L  # noqa: E402
from exptree import summary as S  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _shared_tree(exp_dir: Path) -> Tree:
    xp = exp_dir / "experiments.jsonl"
    X.add(xp, title="shared measurement", cost=10.0, lead_time_days=7.0, work_hours=4.0,
          tests=["A", "B"], exp_id="X-001")
    g = Node(id="G", logic="OR", claim="root", children=["A", "B"])
    a = Node(id="A", claim="a", prior=0.5, cost=Cost(runs=1), experiment_ids=["X-001"], parent="G")
    b = Node(id="B", claim="b", prior=0.5, cost=Cost(runs=1), experiment_ids=["X-001"], parent="G")
    t = Tree(nodes={"G": g, "A": a, "B": b}, root_id="G", experiments=X.load(xp))
    return t


def test_shared_experiment_cost_counted_once() -> None:
    with tempfile.TemporaryDirectory() as d:
        t = _shared_tree(Path(d))
        assert abs(t.leaf_cost(t.nodes["A"]) - 5.0) < 1e-9      # 10 / 2 leaves
        assert abs(t.leaf_cost(t.nodes["B"]) - 5.0) < 1e-9
        # OR with p=0.5 each: 5 + 0.5*5 = 7.5  (not 15 as with 10 per leaf)
        assert abs(t.expected_cost() - 7.5) < 1e-9


def test_lead_time_parallel_vs_serial() -> None:
    with tempfile.TemporaryDirectory() as d:
        xp = Path(d) / "experiments.jsonl"
        X.add(xp, title="a", cost=1, lead_time_days=7, tests=["A"], exp_id="X-001")
        X.add(xp, title="b", cost=1, lead_time_days=3, tests=["B"], exp_id="X-002")
        sm = X.summary(X.load(xp))
        assert sm["total_lead_days"] == 7.0 and sm["serial_lead_days"] == 10.0
        assert sm["total_cost"] == 2.0 and sm["shared"] == []


def test_stop_layers_require_all_layers() -> None:
    nodes = {
        "R": Node(id="R", logic="AND", claim="root", children=["P"], parent=None),
        "P": Node(id="P", claim="p", prior=0.9, status="supported", parent="R"),
    }
    t = Tree(nodes=nodes, root_id="R", layers={"tech": "R", "practical": "P"})
    # R (AND of supported) settles to supported, but the "practical" layer node P is supported too -> done
    t.settle()
    assert t.layers_done() is True
    assert t.stop_reason() is not None
    t2 = Tree(nodes={k: Node(**{**v.__dict__}) for k, v in nodes.items()}, root_id="R",
              layers={"tech": "R", "practical": "P"})
    t2.nodes["P"].status = "open"
    t2.nodes["R"].status = "supported"
    assert t2.layers_done() is False and t2.stop_reason() is None


def test_lr_range_sets_interval_and_geometric_mean() -> None:
    t = Tree(nodes={"R": Node(id="R", claim="r", prior=0.2, cost=Cost(runs=1))}, root_id="R")
    out = t.apply_lr("R", 20.0, lr_hi=100.0)
    n = t.nodes["R"]
    assert n.lr_range and n.lr_range[0] < n.lr_range[1]
    lo, hi = n.lr_range
    assert abs(n.prior - (lo * hi) ** 0.5) < 0.05     # geometric mean of the interval (odds-space midpoint approx)
    assert abs(out["lr"] - (20.0 * 100.0) ** 0.5) < 1e-9


def test_surrogate_supported_lint() -> None:
    t = Tree(nodes={"R": Node(id="R", logic="OR", claim="root", children=["A", "B"])}, root_id="R")
    t.nodes["A"] = Node(id="A", claim="a", prior=0.9, status="supported", relation="surrogate", parent="R",
                        falsification="差が 5 未満なら反証", cost=Cost(runs=1), tags=["method"])
    t.nodes["B"] = Node(id="B", claim="b", prior=0.3, parent="R", falsification="差が 5 未満なら反証",
                        cost=Cost(runs=1), tags=["method"])
    codes = {f["code"] for f in L.lint_tree(t)}
    assert "surrogate_supported" in codes


def test_summary_renders() -> None:
    t = Tree(nodes={"R": Node(id="R", claim="r", prior=0.2, cost=Cost(runs=1))}, root_id="R",
             goal={"claim": "goal", "kpi": "kpi"}, name="demo")
    doc = S.render_summary(t)
    assert "<html" in doc and "root P" in doc


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
