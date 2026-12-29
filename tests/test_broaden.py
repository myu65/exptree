"""Early broadening signals (docs/28): stall / low_root / missing_category / or_without_outside."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import priority as P  # noqa: E402
from exptree.tree import Cost, Node, Tree  # noqa: E402


def _tree(statuses: dict[str, str], priors: dict[str, float]) -> Tree:
    nodes = {"G": Node(id="G", logic="OR", claim="root", children=[])}
    cats = ["man", "machine", "material", "method", "measurement", "environment"]
    for i, (nid, st) in enumerate(statuses.items()):
        nodes[nid] = Node(id=nid, claim=f"hyp {nid}", prior=priors[nid], status=st, cost=Cost(runs=1),
                          tags=[cats[i % len(cats)]], falsification="差が 10 未満なら反証", parent="G")
        nodes["G"].children.append(nid)
    nodes["OUT"] = Node(id="OUT", claim="outside", prior=0.1, cost=Cost(runs=10), tags=["outside"],
                        parent="G", outside=True)
    nodes["G"].children.append("OUT")
    return Tree(nodes=nodes, root_id="G")


def test_stall_and_low_root_trigger_broaden() -> None:
    t = _tree({"A": "refuted", "B": "refuted", "C": "refuted", "D": "open"},
              {"A": 0.02, "B": 0.02, "C": 0.02, "D": 0.10})
    codes = {x["code"] for x in t.broaden_signals()}
    assert "stall" in codes and "low_root" in codes
    res = P.advise(t)
    assert res["decision"] == "broaden"
    assert res["next"] is not None            # candidate still shown


def test_fresh_tree_is_next_not_broaden() -> None:
    ids = ["A", "B", "C", "D", "E", "F"]          # 6 leaves -> all 6M categories covered
    t = _tree({i: "open" for i in ids}, {i: 0.2 for i in ids})
    res = P.advise(t)
    assert res["decision"] == "next", res["decision"]


def test_missing_category_signal() -> None:
    t = _tree({"A": "open", "B": "open"}, {"A": 0.4, "B": 0.4})
    codes = {x["code"] for x in t.broaden_signals()}
    assert "missing_category" in codes


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
