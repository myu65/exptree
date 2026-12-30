"""board: human-ordered board (事実確認 -> 原因確認 -> 対策), short labels."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import board as BD  # noqa: E402
from exptree import fishbone as F  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def test_short_claim() -> None:
    assert BD.short_claim("記録突合（全単位操作 × 設定/実測）で差分を洗い出せた") == "記録突合"
    assert len(BD.short_claim("あ" * 40)) == 18
    assert BD.short_claim("あ" * 40).endswith("…")


def test_series_order() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    rows = BD.rows_by_series(t)
    idx = [r["series_idx"] for r in rows]
    assert idx == sorted(idx)
    names = [r["series"] for r in rows]
    assert names[0] == "事実確認" and names[-1] == "対策"


def test_render_html() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    doc = BD.render_board_html(t)
    assert "<section>" in doc and "事実確認" in doc and "原因確認" in doc and "対策" in doc
    assert "判断不能" in doc


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
