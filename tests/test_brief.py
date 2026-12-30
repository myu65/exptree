"""brief: one-screen summary (goal, bar, next 1 action, stop rule)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import brief as B  # noqa: E402
from exptree import fishbone as F  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def test_brief_open_tree() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    txt = B.brief(t)
    assert "目標" in txt and "決着度" in txt
    assert "次の1手" in txt and "止まる条件" in txt
    assert txt.count("候補") == 1
    assert len(txt.splitlines()) <= 9


def test_brief_stopped_tree() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    t.threshold_hi = 0.01
    t.threshold_lo = 0.0
    txt = B.brief(t)
    assert "止まってよい" in txt


def test_bar() -> None:
    assert B.bar(0.0) == "░" * 10
    assert B.bar(1.0) == "█" * 10
    assert B.bar(0.94) == "█" * 9 + "░"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
