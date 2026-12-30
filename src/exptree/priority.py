"""Prioritisation helpers built on the minimal-order DP (docs/04 §4.2)."""
from __future__ import annotations

from typing import Any

from .tree import Tree

__all__ = ["prioritize", "what_if", "format_ranking", "report_markdown"]


def prioritize(tree: Tree) -> dict[str, Any]:
    res = tree.resolve()
    rows = tree.ranking()
    scale = tree.goal.get("voi_value_units_per_nat")
    scale = float(scale) if scale is not None else None
    for r in rows:
        r["voi_value"] = (r["voi"] * scale) if scale is not None else None
        r["continue_worth_it"] = (r["voi_value"] >= r["cost"]) if scale is not None else None
    nxt = rows[0] if rows else None
    stop = tree.stop_reason()
    # Lean stop at the programme level: value of resolving the root now vs expected
    # remaining cost. (A single experiment's VOI can be small while enabling later ones,
    # so the myopic per-step comparison is only informational.)
    from .tree import entropy as _H
    total_voi_value = (_H(tree.root_prob()) * scale) if scale is not None else None
    rp = tree.root_prob()
    nearly_decided = rp >= tree.threshold_hi or rp <= tree.threshold_lo or rp >= 0.8 or rp <= 0.2
    lean_stop = bool(scale is not None and total_voi_value is not None
                     and total_voi_value < res.cost and stop is None and nearly_decided)
    return {
        "order": rows,
        "expected_cost": res.cost,
        "root_p": tree.root_prob(),
        "stop": stop,
        "lean_stop": lean_stop,
        "total_voi_value": total_voi_value,
        "next": nxt,
        "scale": scale,
    }


def what_if(tree: Tree, node_id: str, outcome: str, *, se: float = 1.0, sp: float = 1.0) -> dict[str, Any]:
    t = tree.copy()
    applied = t.apply_outcome(node_id, outcome, se=se, sp=sp)
    pr = prioritize(t)
    return {"applied": applied, "result": pr, "tree": t}


def _diagnose(node) -> str:
    """Classify an inconclusive leaf from its posterior and last likelihood ratio."""
    p = float(node.prior if node.prior is not None else 0.5)
    lr = node.last_lr
    if lr is not None and 0.8 <= lr <= 1.25:
        return "no_information"
    if p >= 0.80:
        return "near_supported"
    if p <= 0.20:
        return "near_refuted"
    return "weak_evidence"


def advise(tree: Tree, node_id: str | None = None, *, repeat_cost_factor: float = 2.5) -> dict[str, Any]:
    """Recommend the next action after an (inconclusive) result.

    Rules (docs/04 §4.2.4 + lean):
    1. root resolved or VOI < cost -> stop.
    2. the updated leaf's LR is ~1 (0.8..1.25) -> the test has no discriminating power:
       redesign the test instead of repeating it.
    3. otherwise follow the minimal-order ranking; say whether it is a repeat of the
       inconclusive leaf (its p is still the cheapest to resolve) or a move to another branch.
    """
    res = prioritize(tree)
    base: dict[str, Any] = {
        "root_p": res["root_p"],
        "expected_cost": res["expected_cost"],
        "stop": res["stop"],
        "total_voi_value": res.get("total_voi_value"),
    }
    rows = res["order"]
    inconclusive = [n for n in tree.iter_nodes() if n.is_leaf and n.status == "inconclusive"]
    diagnoses = [{"node": n.id, "p": n.prior, "lr": n.last_lr, "label": _diagnose(n)} for n in inconclusive]

    cov = tree.coverage()
    outside_nodes = [n for n in tree.iter_nodes() if n.is_leaf and n.outside]
    p_out = tree.outside_probability()
    base["coverage"] = {
        "has_outside": cov["has_outside"],
        "p_outside": p_out,
        "or_gates_without_outside": cov["or_gates_without_outside"],
        "missing_categories": cov["missing_categories"],
    }
    base["outside_warning"] = bool(p_out >= 0.5)
    signals = tree.broaden_signals()
    base["broaden"] = signals

    # 0. "The answer is not in this tree": the catch-all OUT leaf got supported,
    #    or every in-tree leaf is refuted/pruned while the root is still unresolved.
    if p_out >= tree.threshold_hi:
        return {**base, "decision": "outside_tree",
                "reason": (f"ツリー内の原因仮説がすべて反証され、ツリー外の確率が P={p_out:.2f} になった。"
                           "答えはこのツリーの仮説に無い。魚骨の別カテゴリで仮説を追加せよ。"),
                "next": None, "diagnoses": diagnoses, "alternatives": rows[:3]}
    open_leaves = [n for n in tree.iter_nodes()
                   if n.is_leaf and n.status not in ("supported", "refuted", "pruned")]
    if not res["stop"] and not open_leaves:
        return {**base, "decision": "outside_tree",
                "reason": "ツリー内の葉がすべて反証されたがルートは未解決。仮説空間の外（漏れ）を疑う。",
                "next": None, "diagnoses": diagnoses, "alternatives": rows[:3]}

    if res["stop"]:
        return {**base, "decision": "stop", "reason": res["stop"], "next": None,
                "diagnoses": diagnoses, "alternatives": []}
    warn_signals = [x for x in signals if x.get("level") == "warn"]
    if warn_signals:
        return {**base, "decision": "broaden",
                "reason": "探索範囲を広げる合図: " + " / ".join(x["message"] for x in warn_signals),
                "next": (rows[0] if rows else None), "diagnoses": diagnoses, "alternatives": rows[:3]}
    if res["lean_stop"]:
        return {**base, "decision": "stop_lean",
                "reason": "次の実験の VOI < コスト（リーン停止）", "next": None,
                "diagnoses": diagnoses, "alternatives": rows[:3]}
    if not rows:
        return {**base, "decision": "stop", "reason": "実験候補なし", "next": None,
                "diagnoses": diagnoses, "alternatives": []}

    nxt = rows[0]
    focus = tree.nodes[node_id] if node_id else (inconclusive[-1] if inconclusive else None)
    inconclusive_ids = {n.id for n in inconclusive}

    # Rule 2: a test that did not move the posterior should be redesigned, not repeated.
    if focus is not None and focus.status == "inconclusive" and _diagnose(focus) == "no_information" \
            and (node_id is not None or nxt["node_id"] == focus.id):
        alt = next((r for r in rows if r["node_id"] != focus.id), None)
        return {
            **base,
            "decision": "redesign_test",
            "target": focus.id,
            "reason": (f"{focus.id}: LR={focus.last_lr:.2f} で仮説をほとんど更新していない"
                       f"（p={focus.prior:.2f}）。同じテストの反復では情報が増えない。"),
            "next": alt,
            "diagnoses": diagnoses,
            "alternatives": rows[:3],
        }

    # Rule 3: follow the minimal order.
    is_repeat = nxt["node_id"] in inconclusive_ids
    if is_repeat:
        decision = "repeat"
        reason = (f"{nxt['node_id']} は保留のまま最上位（p={nxt['p']:.2f}, C/p={nxt['score']:.2f}）。"
                  f"反復・精度向上（コスト×{repeat_cost_factor:g} 想定）で決着を狙うのが最安。")
    else:
        decision = "next"
        reason = (f"{nxt['node_id']} が最上位（{nxt['rule']}, score={nxt['score']:.2f}）。"
                  f"保留ノードは後回しにして、より安く枝を確定できる側へ移る。")
    return {**base, "decision": decision, "target": nxt["node_id"], "reason": reason,
            "next": nxt, "diagnoses": diagnoses, "alternatives": rows[:3]}


def format_advice(res: dict[str, Any]) -> str:
    lines = [f"root P = {res['root_p']:.3f} / expected cost = {res['expected_cost']:.2f} units"]
    if res.get("total_voi_value") is not None and res.get("decision") != "stop":
        lines.append(f"残りプログラムのVOI価値 = {res['total_voi_value']:.1f} units"
                     f"（{'継続' if res['total_voi_value'] >= res['expected_cost'] else '停止'}判定）")
    cov = res.get("coverage") or {}
    if cov.get("has_outside") or (cov.get("p_outside") or 0) > 0.0:
        lines.append(f"ツリー外の確率 P = {cov['p_outside']:.2f}" + ("  ← ツリー外の疑いが強い" if res.get("outside_warning") else ""))
    if cov.get("or_gates_without_outside"):
        lines.append("注意: OUTノードのないORゲート: " + ", ".join(cov["or_gates_without_outside"]))
    if cov.get("missing_categories"):
        lines.append("注意: 魚骨カテゴリの未カバー: " + ", ".join(cov["missing_categories"]))
    if res.get("diagnoses"):
        lines.append("")
        lines.append("保留ノードの診断:")
        for d in res["diagnoses"]:
            lr = "?" if d["lr"] is None else f"{d['lr']:.2f}"
            lines.append(f"  - {d['node']}: p={d['p']:.2f}, LR={lr} -> {d['label']}")
    lines.append("")
    if res.get("broaden"):
        lines.append("")
        lines.append("探索範囲を広げる合図（早期）:")
        for x in res["broaden"]:
            lines.append(f"  - [{x['level']}] {x['code']}: {x['message']} → {x['action']}")
    lines.append("")
    lines.append(f"判定: {res['decision']}")
    lines.append(f"理由: {res['reason']}")
    nxt = res.get("next")
    if nxt:
        lines.append("")
        lines.append(f"推薦する次の実験: {nxt['node_id']} — {nxt['claim']}")
        lines.append(f"  ゲート: {nxt['gate'] or '-'} / p={nxt['p']:.2f} / cost={nxt['cost']:.2f} / "
                     f"score={nxt['score']:.2f} / VOI={nxt['voi']:.3f} nat")
    if res.get("alternatives"):
        lines.append("")
        lines.append("代替（上位3件）: " + ", ".join(f"{r['node_id']}(score={r['score']:.2f})" for r in res["alternatives"]))
    return "\n".join(lines)


def format_ranking(result: dict[str, Any], top: int | None = None) -> str:
    rows = result["order"]
    if top:
        rows = rows[:top]
    lines = []
    lines.append(f"root P = {result['root_p']:.3f} / expected cost = {result['expected_cost']:.2f} units")
    lines.append("")
    lines.append("(順序は DP の最小順。score 列は参考値で、score 昇順のソートではない)")
    if rows and rows[0]["p"] < 0.10:
        lines.append(f"注意: 先頭の葉 {rows[0]['node_id']} は prior={rows[0]['p']:.2f} と低い（安いだけで選ばれていないか、prior の根拠を見直す）")
    lines.append(f"{'#':>2}  {'node':<5} {'P':>5} {'cost':>6} {'C/p or C/(1-p)':>15} {'VOI(nat)':>9}  claim")
    for r in rows:
        lines.append(
            f"{r['rank']:>2}  {r['node_id']:<5} {r['p']:>5.2f} {r['cost']:>6.2f} {r['score']:>15.2f} {r['voi']:>9.3f}  {r['claim'][:44]}"
        )
    if result.get("stop"):
        lines.append("")
        lines.append(f"STOP: {result['stop']}")
    elif result.get("lean_stop"):
        lines.append("")
        lines.append("LEAN STOP: VOI < cost for the next experiment")
    return "\n".join(lines)


def report_markdown(tree: Tree, result: dict[str, Any], title: str = "") -> str:
    g = tree.goal or {}
    lines = [f"# {title or tree.name or 'prioritize'} — 最小順レポート", ""]
    if g.get("claim"):
        lines += [f"**ゴール**: {g.get('claim')}", ""]
    kpi = g.get("kpi")
    if kpi:
        lines += [f"**KPI**: {kpi}", ""]
    lines += [
        f"- ルート確率: **{result['root_p']:.3f}**",
        f"- 期待コスト（解決まで）: **{result['expected_cost']:.2f} units**",
        f"- 停止規則: {result['stop'] or ('LEAN STOP (VOI < cost)' if result['lean_stop'] else '継続（未解決）')}",
        "",
        "## 最小順（docs/04 §4.2.1）",
        "",
        "| # | ノード | P | コスト | 判定スコア | VOI (nat) | ゲート | 主張 |",
        "|---:|---|---:|---:|---:|---:|---|---|",
    ]
    for r in result["order"]:
        lines.append(
            f"| {r['rank']} | `{r['node_id']}` | {r['p']:.2f} | {r['cost']:.2f} | {r['score']:.2f} | {r['voi']:.3f} | "
            f"{r['gate'] or '-'} | {r['claim']} |"
        )
    lines += ["", "## ルール", ""]
    for r in result["order"][:3]:
        lines.append(f"- `{r['node_id']}`: {r['rule']}（score {r['score']:.2f}）→ {r['claim']}")
    lines += ["", "## ツリー", "", "```mermaid", tree.mermaid(), "```", ""]
    warnings = tree.validate()
    if warnings:
        lines += ["## 警告", ""] + [f"- {w}" for w in warnings] + [""]
    return "\n".join(lines)


def merged_ranking(trees: dict[str, "Tree"]) -> list[dict[str, Any]]:
    """Rank open leaves across several trees by VOI per cost (cause tree + fix tree)."""
    rows: list[dict[str, Any]] = []
    for label, t in trees.items():
        for r in t.ranking():
            r = dict(r)
            r["tree"] = label
            r["key"] = float(r.get("score") or 0.0)
            rows.append(r)
    rows.sort(key=lambda r: r["key"])
    return rows


def format_merged(rows: list[dict[str, Any]], top: int | None = None) -> str:
    out = ["（ツリー横断の並び: score = C/p 昇順。ツリー内の順序は DP の最小順）",
           " #  tree   node            p   cost    score   VOI   claim"]
    for i, r in enumerate(rows[: (top or len(rows))], 1):
        out.append(f"{i:>2}  {r['tree']:<6} {r['node_id']:<14} {r['p']:.2f} {float(r['cost']):>6.1f} "
                   f"{r['key']:>8.2f} {float(r.get('voi') or 0):>5.3f}  {str(r.get('claim'))[:40]}")
    return "\n".join(out)
