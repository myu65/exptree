"""One-screen summary for humans (low cognitive load).

`brief(tree)` answers, in this order:
  1. 何を決めたいか (goal)
  2. どこまで決まったか (root P bar + leaf counts)
  3. 次にやる1手 (and why), 候補は最大 top 件
  4. いつ止まるか (thresholds) / 止まっていいか (stop reason)
"""
from __future__ import annotations

from typing import Any

from .tree import Tree

__all__ = ["brief", "bar"]


def bar(p: float, width: int = 10) -> str:
    p = max(0.0, min(1.0, float(p)))
    n = int(round(p * width))
    return "█" * n + "░" * (width - n)


def _leaves(tree: Tree) -> list:
    return [n for n in tree.nodes.values() if not n.children]


def brief(tree: Tree, *, top: int = 3) -> str:
    rp = tree.root_prob()
    stop = tree.stop_reason()
    leaves = _leaves(tree)
    sup = sum(1 for n in leaves if n.status == "supported")
    ref = sum(1 for n in leaves if n.status == "refuted")
    opn = sum(1 for n in leaves if n.status == "open")
    rows = tree.ranking()

    lines: list[str] = []
    lines.append(f"■ {tree.name or 'tree'}")
    goal = str(tree.goal.get("claim", ""))
    if goal:
        lines.append(f"目標  {goal}")
    lines.append(f"決着度 {bar(rp)} {rp:.2f}   葉: 支持 {sup} / 反証 {ref} / 未検証 {opn}（計 {len(leaves)}）")

    if stop:
        lines.append(f"状態  {stop} → 止まってよい")
    elif rows:
        r = rows[0]
        lines.append(f"次の1手  [{r['node_id']}] {r.get('claim', '')}")
        lines.append(f"   理由  P={r['p']:.2f} / コスト={float(r['cost']):.1f} / score={r['score']:.1f}")
        if top > 1 and len(rows) > 1:
            lines.append("   候補")
            for r2 in rows[1:top]:
                lines.append(f"     - {r2['node_id']:<12} P={r2['p']:.2f}  {str(r2.get('claim', ''))[:38]}")
    else:
        lines.append("状態  実験できる葉が残っていない（広げるか止める）")

    lines.append(f"止まる条件  root P ≥ {tree.threshold_hi:.2f} または ≤ {tree.threshold_lo:.2f}")
    return "\n".join(lines)


def brief_dict(tree: Tree, *, top: int = 3) -> dict[str, Any]:
    rp = tree.root_prob()
    stop = tree.stop_reason()
    leaves = _leaves(tree)
    rows = tree.ranking()
    return {
        "name": tree.name,
        "goal": tree.goal.get("claim", ""),
        "root_p": rp,
        "stop": stop,
        "leaves": {
            "supported": sum(1 for n in leaves if n.status == "supported"),
            "refuted": sum(1 for n in leaves if n.status == "refuted"),
            "open": sum(1 for n in leaves if n.status == "open"),
            "total": len(leaves),
        },
        "next": rows[0] if rows else None,
        "candidates": rows[:top],
    }
