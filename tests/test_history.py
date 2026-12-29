"""Tests for tree snapshots + diff."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from exptree import history as H  # noqa: E402
from exptree import ledger as L  # noqa: E402
from exptree.tree import Tree  # noqa: E402

CASE = ROOT / "projects" / "surfactant-viscosity" / "tree.yaml"


def test_snapshot_diff_and_timeline() -> None:
    with tempfile.TemporaryDirectory() as td:
        led = Path(td) / "ledger.jsonl"
        t = Tree.load(CASE)
        H.append_snapshot(t, led)              # snapshot 1 (open)
        t.apply_lr("H_pH", 0.05)               # update a leaf
        t.prune()
        H.append_snapshot(t, led)              # snapshot 2 (after update)
        recs = L.load(led)
        snaps = H.snapshots(recs)
        assert len(snaps) == 2
        changes = H.diff_trees(snaps[0]["tree"], snaps[1]["tree"])
        fields = {(c["node"], c["field"]) for c in changes if c["change"] == "changed"}
        assert ("H_pH", "status") in fields
        tl = H.timeline(recs)
        assert len(tl) == 1 and tl[0]["changes"]
        txt = H.format_diff(changes)
        assert "H_pH" in txt and "status" in txt


def test_added_and_removed_nodes() -> None:
    a = {"nodes": [{"id": "G", "claim": "root"}, {"id": "X", "claim": "x"}]}
    b = {"nodes": [{"id": "G", "claim": "root"}, {"id": "Y", "claim": "y"}]}
    ch = H.diff_trees(a, b)
    kinds = {(c["node"], c["change"]) for c in ch}
    assert ("X", "removed") in kinds and ("Y", "added") in kinds


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print(f"{len(tests)} tests passed")
