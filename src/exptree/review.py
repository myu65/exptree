"""3-pass tree review (docs/30): critique the tree itself before running experiments.

Pass 1  分解の妥当性  — MECE / 6M / OUT / 重複 / ゲートの形
Pass 2  検証可能性    — 反証条件に数値があるか、1命題1文か、曖昧語がないか
Pass 3  重みと順序    — prior の根拠（rationale）、コスト、依存(requires)、リソース

Each finding is a question the researcher must answer, not an automatic fix.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from . import lint as L
from .tree import Tree

__all__ = ["review_tree", "format_review", "record_review"]

_PASS1 = {"missing_category", "or_without_outside", "duplicate_claim", "no_6m_tag", "and_single_child", "or_many_children"}
_PASS2 = {"falsification_missing", "falsification_no_number", "claim_long", "claim_hedged", "no_cost"}
_PASS3 = {"prior_too_low", "prior_too_high", "high_prior_high_cost", "requires_unknown", "requires_unmet",
          "same_object_scope_mismatch", "surrogate_supported", "prior_without_rationale"}

_QUESTIONS = {
    "missing_category": "この6Mカテゴリを検討したか？ 候補が無いなら OUT でよいが、検討した記録はあるか",
    "or_without_outside": "この OR の候補は網羅的か？ 漏れ（ツリー外）を OUT 葉として置いたか",
    "duplicate_claim": "同じ主張の葉が2つある — 統合できるか、別の命題に分けるべきか",
    "no_6m_tag": "どの6Mカテゴリの仮説か（タグを付けるとカバレッジ検査が効く）",
    "and_single_child": "AND の子が1つ — 分解できていない",
    "or_many_children": "OR の子が多い（独立仮定で確率が膨らむ）— AND で分けるか子を絞る",
    "falsification_missing": "この仮説は、どんな観測が出たら棄却できるか？ 反証条件を書く",
    "falsification_no_number": "反証条件に数値を入れる（「〜なら反証」を測れる形に）",
    "claim_long": "1命題1文に分ける（長い主張は検証できない）",
    "claim_hedged": "「かも」「おそらく」を消して断定の命題にする",
    "no_cost": "この仮説を検証する実験のコスト（日数・回数）は見積もったか",
    "prior_too_low": "prior が低すぎる — 本当に最初からほぼ棄却なのか？ 根拠を rationale に書く",
    "prior_too_high": "prior が高すぎる — 未検証でこの確信は根拠があるか",
    "high_prior_high_cost": "確信が高いのに高コスト — 先に安い枝で確かめられないか",
    "requires_unknown": "requires の参照先が存在しない",
    "requires_unmet": "前提が未解決のまま supported になっている",
    "same_object_scope_mismatch": "同一対象 AND なのに子の適用範囲（scope）が混在している",
    "surrogate_supported": "代理指標（surrogate）で supported にしている — KPI で確認したか",
    "prior_without_rationale": "この prior の根拠は何か（rationale に書く）",
}


def review_tree(tree: Tree, round_no: int | None = None) -> dict[str, Any]:
    findings = L.lint_tree(tree)
    cov = tree.coverage()
    extra: list[dict[str, Any]] = []
    if cov.get("missing_categories"):
        extra.append({"level": "warn", "node": "-", "code": "missing_category",
                      "message": "魚骨カテゴリが未カバー: " + ", ".join(cov["missing_categories"])})
    if cov.get("or_gates_without_outside"):
        for gid in cov["or_gates_without_outside"]:
            extra.append({"level": "warn", "node": gid, "code": "or_without_outside",
                          "message": f"{gid}: OUT 葉が無い OR ゲート"})
    passes: dict[int, list[dict[str, Any]]] = {1: [], 2: [], 3: []}
    for f in findings + extra:
        code = f.get("code", "")
        p = 1 if code in _PASS1 else 2 if code in _PASS2 else 3 if code in _PASS3 else 1
        passes[p].append({"node": f.get("node", "-"), "code": code, "level": f.get("level", "warn"),
                          "message": f.get("message", ""), "question": _QUESTIONS.get(code, "")})
    if round_no in (1, 2, 3):
        keep = {round_no: passes[round_no]}
        return {"passes": keep, "counts": {k: len(v) for k, v in keep.items()},
                "total": sum(len(v) for v in keep.values())}
    return {"passes": passes, "counts": {k: len(v) for k, v in passes.items()},
            "total": sum(len(v) for v in passes.values())}


def format_review(res: dict[str, Any], round_no: int | None = None) -> str:
    titles = {1: "Pass 1 分解の妥当性（MECE・6M・OUT・重複・ゲートの形）",
              2: "Pass 2 検証可能性（反証条件・1命題1文・コスト）",
              3: "Pass 3 重みと順序（prior の根拠・依存・適用範囲）"}
    lines = []
    if round_no:
        lines.append(f"ツリーレビュー 第{round_no}回: 指摘 {res['total']} 件 "
                     f"(P1={res['counts'][1]} P2={res['counts'][2]} P3={res['counts'][3]})")
    for p in (1, 2, 3):
        if p not in res["passes"]:
            continue
        items = res["passes"][p]
        lines.append("")
        lines.append(f"## {titles[p]} — {len(items)} 件")
        if not items:
            lines.append("  （指摘なし）")
        for it in items[:40]:
            lines.append(f"  - [{it['level']}] {it['node']} {it['code']}: {it['message']}")
            if it["question"]:
                lines.append(f"      ? {it['question']}")
    lines.append("")
    lines.append("→ 各指摘に答えて tree.yaml を直し、次の round の観点で review を回す（1回のループで3回）。"
                 " round 1=分解 / round 2=検証可能性 / round 3=重み の順に --round 1,2,3 で呼ぶ。")
    return "\n".join(lines)


def record_review(ledger_path: str | Path, res: dict[str, Any], round_no: int) -> dict[str, Any]:
    rec = {"kind": "tree_review", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "round": int(round_no),
           "counts": res["counts"], "total": res["total"]}
    p = Path(ledger_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec
