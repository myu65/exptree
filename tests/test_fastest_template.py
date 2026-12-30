"""Tests for the 'fastest' template (methodology leaves in the tree)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import fishbone as F  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def test_fastest_template_structure() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    assert t.nodes["G0"].logic == "AND"
    assert set(t.nodes["G0"].children) == {"PRE", "CAUSE", "FIX"}
    assert t.nodes["PRE"].logic == "AND"
    assert {"P_meas", "P_record", "P_hear", "P_split"} <= set(t.nodes["PRE"].children)
    # every 6M gate has an OUT leaf
    for cat in ("man", "machine", "material", "method", "measurement", "environment"):
        assert f"OUT_{cat}" in t.nodes
    assert t.nodes["OUT_FIX"].outside


def test_fastest_ranking_starts_with_procedure() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    top = [r["node_id"] for r in t.ranking()[:4]]
    assert set(top) <= {"P_meas", "P_record", "P_hear", "P_split"}


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
