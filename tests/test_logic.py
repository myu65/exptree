"""logic: MECE logic tree view (HTML with SVG)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import fishbone as F  # noqa: E402
from exptree import logic as LG  # noqa: E402
from exptree.tree import Tree  # noqa: E402


def test_render_logic_html() -> None:
    t = Tree.from_dict(F.fastest_template("テスト効果"))
    doc = LG.render_html(t)
    assert "<svg" in doc and "OR" in doc and "AND" in doc


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
