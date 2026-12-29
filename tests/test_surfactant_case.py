"""Case test: surfactant-viscosity (outside-tree detection + coverage + viz)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import priority as P  # noqa: E402
from exptree import viz  # noqa: E402
from exptree.tree import Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity"
CAUSES = ["H_pH", "H_salt", "H_polymer", "H_blend", "H_store", "H_lot", "H_mix"]


def test_coverage() -> None:
    t = Tree.load(CASE / "tree.yaml")
    cov = t.coverage()
    assert cov["has_outside"] is True
    assert cov["or_gates_without_outside"] == []
    assert "man" in cov["missing_categories"]
    assert 0.05 < cov["p_outside"] < 0.2


def test_minimal_order_starts_with_measurement_prereq() -> None:
    t = Tree.load(CASE / "tree.yaml")
    assert t.minimal_order()[0] == "PRE"
    assert "OUT" not in t.minimal_order()


def test_all_causes_refuted_gives_outside_tree() -> None:
    t = Tree.load(CASE / "tree.yaml")
    for nid in CAUSES:
        t.apply_lr(nid, 0.05)
    t.prune()
    assert t.outside_probability() > 0.95
    res = P.advise(t)
    assert res["decision"] == "outside_tree", res["decision"]
    assert "ツリー" in res["reason"]


def test_partial_refutation_warns() -> None:
    t = Tree.load(CASE / "tree.yaml")
    for nid in CAUSES[:4]:
        t.apply_lr(nid, 0.05)
    res = P.advise(t)
    assert res["decision"] != "outside_tree"
    assert res.get("outside_warning") is True


def test_viz_html_contains_svg_and_nodes() -> None:
    t = Tree.load(CASE / "tree.yaml")
    doc = viz.render_html(t, title="test")
    assert "<svg" in doc and "</html>" in doc
    assert "H_salt" in doc and "OUT" in doc
    assert "http://" not in doc.replace("http://www.w3.org/2000/svg", "")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
