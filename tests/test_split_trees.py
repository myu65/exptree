"""Split trees: cause tree + fix tree, actions merged across both (prioritize)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import fishbone as F  # noqa: E402
from exptree import priority as P  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def test_split_templates_shape() -> None:
    pair = F.split_templates("テスト効果")
    cause = Tree.from_dict(pair["cause"])
    fix = Tree.from_dict(pair["fix"])
    # cause tree: PRE leaves + 6M, no fix leaves
    assert {"P_meas", "P_record", "P_hear", "P_split"} <= set(cause.nodes)
    assert "F_proc" not in cause.nodes
    assert any(n.startswith("G_") for n in cause.nodes)
    # fix tree: only countermeasures
    assert "F_proc" in fix.nodes and "OUT_FIX" in fix.nodes
    assert "P_hear" not in fix.nodes


def test_merged_ranking_orders_by_score() -> None:
    pair = F.split_templates("テスト効果")
    trees = {"cause": Tree.from_dict(pair["cause"]), "fix": Tree.from_dict(pair["fix"])}
    rows = P.merged_ranking(trees)
    assert rows[0]["tree"] == "cause" and rows[0]["node_id"] == "P_hear"
    scores = [r["key"] for r in rows]
    assert scores == sorted(scores)
    assert any(r["tree"] == "fix" for r in rows)
    assert "（ツリー横断" in P.format_merged(rows)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
