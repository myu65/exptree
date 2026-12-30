"""Binarize a tree for humans: every gate has exactly 2 children, only decidable leaves,
and the higher-priority child comes first (left).

- 2分岐: OR/AND の 3 子以上を、同じ論理の入れ子に畳む（確率は独立仮定のもとで不変）
- 判断可能: 葉は status が open/inconclusive、反証条件に数値があり、feasible >= 0.2 のものだけ残す
- 優先度順: 部分木の最小 score（C/p、小さいほど優先）で昇順に並べる
"""
from __future__ import annotations

from typing import Any

from .tree import Tree

__all__ = ["binarize", "is_decidable", "describe"]


def is_decidable(node) -> bool:
    """A leaf is decidable when it is still open, has a numeric falsification, and is feasible."""
    if not node.is_leaf:
        return True
    if node.status not in ("open", "inconclusive", "inconclusive"):
        return False
    f = (node.falsification or "").strip()
    if not f or not any(ch.isdigit() for ch in f):
        return False
    if node.feasible is not None and float(node.feasible) < 0.2:
        return False
    return True


def binarize(tree: Tree, *, drop_undecidable: bool = False) -> Tree:
    rows = {r["node_id"]: r for r in tree.ranking()}
    prio: dict[str, float] = {}

    def _prio(nid: str) -> float:
        if nid in prio:
            return prio[nid]
        n = tree.nodes[nid]
        if n.is_leaf:
            v = float(rows.get(nid, {}).get("score", 1e9) or 1e9)
        else:
            vals = [_prio(c) for c in n.children]
            v = min(vals) if vals else 1e9
        prio[nid] = v
        return v

    def _has_decidable(nid: str) -> bool:
        n = tree.nodes[nid]
        if n.is_leaf:
            return is_decidable(n)
        return any(_has_decidable(c) for c in n.children)

    _CAT_JA = {"man": "人", "machine": "設備", "material": "原料", "method": "方法",
               "measurement": "測定", "environment": "環境", "outside": "想定外"}

    def _concepts(nid: str) -> list[str]:
        n = tree.nodes[nid]
        if n.is_leaf:
            return [_CAT_JA.get(t, t) for t in n.tags if t in _CAT_JA]
        out_c: list[str] = []
        for c in n.children:
            for x in _concepts(c):
                if x not in out_c:
                    out_c.append(x)
        return out_c

    _SERIES = {"PRE": ("事実確認", 0), "CAUSE": ("原因確認", 1), "FIX": ("対策", 2)}

    def _series(nid: str) -> tuple[str, int]:
        cur = nid
        while tree.nodes[cur].parent and tree.nodes[cur].parent != tree.root_id:
            cur = tree.nodes[cur].parent
        key = cur
        if key in _SERIES:
            return _SERIES[key]
        # fallback: id prefixes
        if nid.startswith("P_"):
            return _SERIES["PRE"]
        if nid.startswith("F_") or nid.startswith("OUT_FIX"):
            return _SERIES["FIX"]
        if nid.startswith(("G_", "H_", "OUT_")):
            return _SERIES["CAUSE"]
        return ("", 9)

    def _actionable(nid: str) -> bool:
        n = tree.nodes[nid]
        if n.is_leaf:
            return bool(n.experiment_ids or n.needs)
        return any(_actionable(c) for c in n.children)

    out: dict[str, dict[str, Any]] = {}
    order_map: dict[str, list[str]] = {}
    counter = [0]

    def _new_id(base: str) -> str:
        counter[0] += 1
        return f"{base}_b{counter[0]}"

    def emit(nid: str, parent: str | None) -> str | None:
        n = tree.nodes[nid]
        if n.is_leaf:
            dec = is_decidable(n)
            if drop_undecidable and not dec:
                return None
            d = n.to_dict()
            d.pop("children", None)
            d["parent"] = parent
            if not dec:
                # keep it, but mark as "cannot run now" so it sinks to the bottom of the ranking
                d["feasible"] = min(float(d.get("feasible", 1.0) or 1.0), 0.01)
                if not d.get("blocker"):
                    d["blocker"] = "判断不能（反証条件に数値がない／実施不可）"
            out[nid] = d
            return nid
        kids: list[str] = []
        for c in n.children:
            r = emit(c, nid)
            if r:
                kids.append(r)
        if not kids:
            return None
        # decidable first (by priority), undecidable pushed to the bottom
        kids.sort(key=lambda k: (_series(k)[1],
                                 0 if _has_decidable(k) else 1,
                                 0 if _actionable(k) else 1,
                                 _prio(k)))
        if len(kids) == 1:
            # collapse a gate that lost all but one child: keep the child in its place
            out[kids[0]]["parent"] = parent
            return kids[0]
        d = n.to_dict()
        d.pop("children", None)
        d["parent"] = parent
        out[nid] = d

        if len(kids) == 2:
            order_map[nid] = list(kids)
            for k in kids:
                out[k]["parent"] = nid
        else:
            # sequential: まず候補1を試す -> 反証なら残りへ（どの枝でも「やればどっちか決まる」）
            prev = nid
            for idx in range(len(kids) - 1):
                a = kids[idx]
                out[a]["parent"] = prev
                if idx == len(kids) - 2:
                    order_map[prev] = [a, kids[idx + 1]]
                    out[kids[idx + 1]]["parent"] = prev
                    break
                sid = _new_id(nid)
                rest_ids = kids[idx + 1:]
                sers: list[str] = []
                for k in rest_ids:
                    sn = _series(k)[0]
                    if sn and sn not in sers:
                        sers.append(sn)
                concepts: list[str] = []
                if len(sers) > 1:
                    concepts = sers          # mixed series -> name the series
                else:
                    for k in rest_ids:
                        for c in _concepts(k):
                            if c not in concepts:
                                concepts.append(c)
                head = "・".join(concepts[:3]) if concepts else "他"
                more = f" 他{len(rest_ids)}件"
                out[sid] = {"id": sid, "claim": f"残り（{head}）{more}", "kind": n.kind,
                            "logic": n.logic or "OR", "status": "open", "parent": prev}
                order_map[prev] = [a, sid]
                prev = sid
        return nid


    root = emit(tree.root_id, None)
    if root is None:
        raise ValueError("no decidable leaves left")
    ordered: list[str] = []

    def walk(x: str) -> None:
        ordered.append(x)
        for c in order_map.get(x, []):
            walk(c)

    walk(root)
    for k in out:
        if k not in ordered:
            ordered.append(k)
    data = tree.to_dict()
    data["nodes"] = [out[k] for k in ordered]
    data["goal"] = dict(data.get("goal") or {})
    data["goal"]["id"] = root
    if root != tree.root_id:
        data["goal"].setdefault("claim", tree.nodes[root].claim)
    return Tree.from_dict(data)


def describe(tree: Tree) -> str:
    leaves = [n for n in tree.nodes.values() if n.is_leaf]
    gates = [n for n in tree.nodes.values() if not n.is_leaf]
    bad = [n.id for n in gates if len(n.children) != 2]
    return (f"2分岐: {'OK' if not bad else 'NG ' + ','.join(bad)} / 葉 {len(leaves)} / ゲート {len(gates)}")
