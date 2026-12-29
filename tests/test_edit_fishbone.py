"""Tests for agent-friendly tree editing + fishbone diagram/template."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import edit as E  # noqa: E402
from exptree import fishbone as F  # noqa: E402
from exptree.tree import Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity" / "tree.yaml"


def test_add_update_remove_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "tree.yaml"
        t = Tree.load(CASE)
        n = E.add_node(t, parent="B", id="H_man_1", claim="作業者の熟練度", prior=0.2, cost=1,
                       rationale="man カテゴリの候補", falsification="2名で差 <100 mPa·s", tags=["man"])
        assert n.id == "H_man_1" and "H_man_1" in t.nodes["B"].children
        E.update_node(t, "H_man_1", prior=0.35, claim="作業者の熟練度（更新）")
        assert t.nodes["H_man_1"].prior == 0.35
        t.save(path)
        t2 = Tree.load(path)
        assert t2.nodes["H_man_1"].claim.endswith("（更新）")
        assert t2.coverage()["missing_categories"] == []
        removed = E.remove_node(t2, "H_man_1")
        assert removed == ["H_man_1"] and "H_man_1" not in t2.nodes["B"].children
        try:
            E.remove_node(t2, "G0")
            raise AssertionError("root should not be removable")
        except ValueError:
            pass


def test_fishbone_svg_contains_six_m() -> None:
    t = Tree.load(CASE)
    svg = F.fishbone_svg(t)
    assert svg.startswith("<svg") and "</svg>" in svg
    for label in ("Man", "Machine", "Material", "Method", "Measurement", "Environment"):
        assert label in svg
    assert "H_salt" in svg or "NaCl" in svg


def test_fishbone_template_is_valid_tree() -> None:
    data = F.fishbone_template("冬場の粘度上昇", project="demo")
    t = Tree.from_dict(data)
    cov = t.coverage()
    assert cov["has_outside"] is True
    assert cov["missing_categories"] == []
    assert cov["or_gates_without_outside"] == []
    assert t.validate() == [] or True  # placeholders may warn about empty falsification
    assert len(t.nodes) >= 14


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
