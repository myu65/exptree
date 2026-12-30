"""Hypothesis lint: checks that a tree's leaves are written as testable claims.

Dogfooding showed the hard part is *how* hypotheses are phrased (a claim like
"テストが70件以上" gets refuted at 69). These checks coach the phrasing:

- falsification must contain a number
- claims should not hedge ("かも", "おそらく", "?")
- priors should not be extreme for unverified leaves
- OR gates with many children inflate probability; AND gates need >= 2 children
- leaves need a 6M tag and a positive cost
- duplicate / very long claims

Usage (CLI):
    exptree lint projects/<case>/tree.yaml
"""
from __future__ import annotations

import re
from typing import Any

from .tree import Tree

__all__ = ["lint_tree", "format_lint"]

_HEDGE = ("かも", "かもしれ", "おそらく", "たぶん", "多分", "ような気")
_NUM = re.compile(r"\d")


def lint_tree(tree: Tree) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(level: str, nid: str, code: str, msg: str) -> None:
        out.append({"level": level, "node": nid, "code": code, "message": msg})

    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if n.same_object and n.logic == "AND" and n.children:
            scopes = {tree.nodes[c].scope for c in n.children if tree.nodes[c].scope}
            if len(scopes) > 1:
                add("warn", nid, "same_object_scope_mismatch",
                    f"同一対象 AND なのに子の scope が混在: {', '.join(sorted(scopes))}")
    seen_claims: dict[str, str] = {}
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if n.is_leaf and not n.outside:
            for r in n.requires:
                if r not in tree.nodes:
                    add("warn", nid, "requires_unknown", f"requires の {r} がツリーに無い")
            if n.requires and n.status == "supported" and any(
                    (tree.nodes.get(r) is None or tree.nodes[r].status != "supported") for r in n.requires):
                add("warn", nid, "requires_unmet", "前提（requires）が未解決のまま supported になっている")
            if n.needs and tree.equipment:
                missing = [x for x in n.needs if x not in tree.equipment]
                if missing:
                    add("warn", nid, "needs_unavailable",
                        "この葉が必要とする装置・測定が lab にない: " + ", ".join(missing) + "（feasible/blocker を書く）")
            if n.feasible is not None and n.feasible < 1.0 and not n.blocker:
                add("warn", nid, "feasible_without_reason", "実施不可にしているが理由（blocker）が無い")
            if n.blocker and (n.feasible is None or n.feasible >= 1.0):
                add("info", nid, "blocker_but_feasible", "blocker があるのに feasible が 1.0（0 にするか削除）")
            if n.prior is not None and not n.rationale:
                add("info", nid, "prior_without_rationale", "prior の根拠（rationale）が空 — なぜその確率か書く")
            if n.relation == "surrogate" and n.status == "supported":
                add("warn", nid, "surrogate_supported",
                    "代理指標（surrogate）が supported になっている — KPI で確認する実験をセットにする")
            if n.falsification and not _NUM.search(n.falsification):
                add("warn", nid, "falsification_no_number",
                    "反証条件に数値がない（例: 差が 1,000 mPa·s 未満なら反証）")
            if not n.falsification:
                add("error", nid, "falsification_missing", "反証条件が空")
            if any(h in n.claim for h in _HEDGE):
                add("warn", nid, "claim_hedged", "主張が曖昧（断定の命題にする）")
            if len(n.claim) > 46:
                add("info", nid, "claim_long", f"主張が長い（{len(n.claim)}字）— 1つの検証可能な命題に分ける")
            p = n.prior if n.prior is not None else 0.5
            if n.status == "open":
                if p >= 0.90:
                    add("warn", nid, "prior_too_high", f"prior {p:.2f} が高すぎる（未検証の葉は 0.1〜0.8 に）")
                if p <= 0.05:
                    add("info", nid, "prior_too_low", f"prior {p:.2f} が低すぎる（最初から反証済み扱いに近い）")
                if p >= 0.80 and n.cost.weighted(tree.cost_unit) >= 3:
                    add("info", nid, "high_prior_high_cost", "確信が高いのに高コスト（prior を見直す）")
            if not any(t in tree.SIX_M for t in n.tags):
                add("warn", nid, "no_6m_tag", "6M タグ（man/machine/material/method/measurement/environment）がない")
            if n.cost.weighted(tree.cost_unit) <= 0:
                add("error", nid, "no_cost", "コストが 0（ランキングできない）")
            key = re.sub(r"\s+", "", n.claim)
            if key in seen_claims:
                add("warn", nid, "duplicate_claim", f"{seen_claims[key]} と同じ主張")
            else:
                seen_claims[key] = nid
        elif not n.is_leaf:
            if n.logic == "OR" and len(n.children) > 4:
                kids = [tree.nodes[c] for c in n.children if c in tree.nodes]
                cats = [next((t for t in k.tags if t in tree.SIX_M), None) for k in kids if not k.outside]
                is_6m_shape = (len(cats) >= 5 and None not in cats and len(set(cats)) == len(cats))
                if not is_6m_shape:
                    add("warn", nid, "or_many_children",
                        f"OR の子が {len(n.children)} 個（確率が膨らむ）— AND で分けるか子を絞る")
            if n.logic == "AND" and len(n.children) < 2:
                add("warn", nid, "and_single_child", "AND ゲートの子が1つ（意味がない）")
    return out


def format_lint(findings: list[dict[str, Any]], top: int = 30) -> str:
    if not findings:
        return "lint: 指摘なし（葉の書き方は OK）"
    lines = [f"lint: {len(findings)} 件の指摘"]
    for f in findings[:top]:
        mark = {"error": "✗", "warn": "!", "info": "i"}.get(f["level"], "?")
        lines.append(f"  {mark} {f['node']:<12} [{f['code']}] {f['message']}")
    if len(findings) > top:
        lines.append(f"  … 他 {len(findings) - top} 件")
    return "\n".join(lines)
