"""Tests for the cycle report (目的/結論 always present)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import cycle as CY  # noqa: E402
from exptree import ledger as L  # noqa: E402
from exptree.tree import Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity"


def test_cycle_html_has_all_sections() -> None:
    t = Tree.load(CASE / "tree.yaml")
    recs = L.load(CASE / "ledger.jsonl")
    doc = CY.build_cycle_html(t, recs, title="demo")
    for sec in ("1. 目的", "2. 仮説", "3. 実験", "4. 結果", "5. 結論", "6. 次のアクション"):
        assert sec in doc
    assert "E-001" in doc and "supported" in doc
    assert "結論:" in doc
    assert "<html" in doc


def test_cycle_works_without_ledger_and_with_stop() -> None:
    t = Tree.load(CASE / "tree.yaml")
    doc = CY.build_cycle_html(t, None)
    assert "1. 目的" in doc and "5. 結論" in doc and "（実験記録なし）" in doc
    # resolve the root -> conclusion must say 解決
    for nid in ["H_pH", "H_salt", "H_polymer", "H_blend", "H_store", "H_lot", "H_mix"]:
        t.apply_lr(nid, 0.05)
    t.prune()
    doc2 = CY.build_cycle_html(t, None)
    assert "ツリー外" in doc2 or "解決" in doc2
    txt = CY.cycle_summary(t)
    assert txt.startswith("目的") and "ゴール:" in txt


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
