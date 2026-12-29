"""Hypothesis update history: tree snapshots in the ledger + diff view.

- snapshot(tree): a ledger record {kind: "tree_snapshot", ts, project, tree: {...}}
- diff_trees(old, new): per-node changes (added / removed / changed fields)
- timeline(ledger): diffs between consecutive snapshots (仮説更新の記録)

Usage (CLI):
    exptree diff projects/<case>/tree.yaml --ledger projects/<case>/ledger.jsonl
    exptree diff projects/<case>/tree.yaml --ledger ... --timeline
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .tree import Tree

__all__ = ["snapshot", "append_snapshot", "snapshots", "diff_trees", "format_diff", "timeline"]

_FIELDS = ("claim", "status", "prior", "rationale", "falsification", "tags", "parent", "logic", "outside")


def snapshot(tree: Tree) -> dict[str, Any]:
    return {"kind": "tree_snapshot", "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "project": tree.name, "tree": tree.to_dict()}


def append_snapshot(tree: Tree, ledger_path: str | Path) -> dict[str, Any]:
    rec = snapshot(tree)
    p = Path(ledger_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def snapshots(ledger: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in ledger if r.get("kind") == "tree_snapshot"]


def _node_map(tree_dict: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {n["id"]: n for n in tree_dict.get("nodes", [])}


def diff_trees(old: Tree | dict[str, Any], new: Tree | dict[str, Any]) -> list[dict[str, Any]]:
    """Return a list of changes: {node, change, field, before, after}."""
    od = old.to_dict() if isinstance(old, Tree) else old
    nd = new.to_dict() if isinstance(new, Tree) else new
    om, nm = _node_map(od), _node_map(nd)
    out: list[dict[str, Any]] = []
    for nid in nm:
        if nid not in om:
            out.append({"node": nid, "change": "added", "field": "", "before": None, "after": nm[nid].get("claim")})
    for nid in om:
        if nid not in nm:
            out.append({"node": nid, "change": "removed", "field": "", "before": om[nid].get("claim"), "after": None})
    for nid in nm:
        if nid not in om:
            continue
        for f in _FIELDS:
            a, b = om[nid].get(f), nm[nid].get(f)
            if a != b:
                out.append({"node": nid, "change": "changed", "field": f, "before": a, "after": b})
    return out


def format_diff(changes: list[dict[str, Any]], top: int = 60) -> str:
    if not changes:
        return "diff: 変更なし"
    lines = [f"diff: {len(changes)} 件の変更"]
    for c in changes[:top]:
        if c["change"] == "added":
            lines.append(f"  + {c['node']:<12} {str(c['after'])[:40]}")
        elif c["change"] == "removed":
            lines.append(f"  - {c['node']:<12} {str(c['before'])[:40]}")
        else:
            lines.append(f"  ~ {c['node']:<12} {c['field']}: {c['before']} → {c['after']}")
    if len(changes) > top:
        lines.append(f"  … 他 {len(changes) - top} 件")
    return "\n".join(lines)


def timeline(ledger: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Diffs between consecutive tree snapshots (oldest first)."""
    snaps = snapshots(ledger)
    out = []
    for i in range(1, len(snaps)):
        out.append({"ts": snaps[i].get("ts"), "changes": diff_trees(snaps[i - 1]["tree"], snaps[i]["tree"])})
    return out
