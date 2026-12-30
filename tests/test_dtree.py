"""dtree: decision tree where nodes are actions and edges are Yes/No outcomes."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import dtree as DT  # noqa: E402
from exptree import fishbone as F  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def _tree() -> Tree:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    for n in t.nodes.values():
        if n.is_leaf and not n.falsification and not n.outside:
            n.falsification = "差が 10% 未満なら反証"
    return t


def test_root_gate_has_three_branches() -> None:
    d = DT.build(_tree())
    nodes = d["nodes"]
    root = nodes[d["root"]]
    assert root["kind"] == "gate"
    labels = [lbl for lbl, _ in root["children"]]
    assert labels == ["事実確認", "原因究明", "対策"]
    for _, cid in root["children"]:
        assert nodes[cid]["kind"] in ("action", "conclusion")
    for n in nodes.values():
        if n["kind"] == "action":
            assert n.get("yes") and n.get("no")
            assert n["yes"] in nodes and n["no"] in nodes


def test_all_three_series_in_one_tree() -> None:
    d = DT.build(_tree())
    txt = DT.render_text(d)
    assert "事実確認" in txt and "原因確認" in txt and "対策" in txt


def test_series_order() -> None:
    d = DT.build(_tree())
    txt = DT.render_text(d)
    i_fact = txt.find("事実確認")
    i_cause = txt.find("原因確認")
    i_fix = txt.find("対策")
    assert 0 <= i_fact < i_cause < i_fix


def test_checks_and_hypotheses() -> None:
    d = DT.build(_tree())
    leaves = {n.get("leaf") for n in d["nodes"].values() if n.get("leaf")}
    # 事実確認は聞くだけで Yes/No が決まるので P_hear も行動になる（しかも先頭）
    assert "P_hear" in leaves
    # 反証条件の無い 6M プレースホルダは入らない
    assert not any(l.startswith("OUT_") for l in leaves)


def test_render_html_svg_tree() -> None:
    d = DT.build(_tree())
    doc = DT.render_html(d)
    assert "<svg" in doc and "Yes" in doc and "No" in doc and "【結論】" in doc


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
