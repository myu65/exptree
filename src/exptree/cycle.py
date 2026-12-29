"""Cycle report: 目的 → 仮説 → 実験 → 結果 → 結論 → 次のアクション（必ず全節を出す）.

Every report has 目的 (goal/KPI) and 結論 (advice/decision) even when empty,
so a finished experiment always yields a conclusion.

Usage (CLI):
    exptree cycle projects/<case>/tree.yaml --ledger projects/<case>/ledger.jsonl --out reports/cycle.html
"""
from __future__ import annotations

import html
import time
from pathlib import Path
from typing import Any

from . import priority as P
from .tree import Tree

__all__ = ["build_cycle_html", "cycle_summary"]

_CSS = """
:root{--fg:#1f2937;--muted:#6b7280;--line:#e5e7eb;--card:#f8fafc}
*{box-sizing:border-box}
body{margin:0;padding:24px;font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif;color:var(--fg);background:#fff}
h1{font-size:20px;margin:0 0 4px}
.sub{color:var(--muted);font-size:12px;margin-bottom:16px}
section{border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin-bottom:14px}
h2{font-size:14px;margin:0 0 8px;padding-left:8px;border-left:4px solid #2563eb}
.verdict{font-size:14px;font-weight:700;padding:10px 12px;border-radius:8px;margin-bottom:10px;border:1px solid var(--line)}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th,td{border-bottom:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}
th{background:var(--card)}
code{background:var(--card);padding:1px 4px;border-radius:4px}
.kpi{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0}
.kpi div{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:12px}
.kpi b{display:block;font-size:16px}
.empty{color:var(--muted);font-size:12px}
"""


def _esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""))


def build_cycle_html(tree: Tree, ledger: list[dict[str, Any]] | None = None, *,
                     title: str | None = None) -> str:
    ledger = ledger or []
    res = P.prioritize(tree)
    adv = P.advise(tree)
    goal = tree.goal or {}
    effect = goal.get("claim") or "(未記入)"
    kpi = goal.get("kpi") or "(未記入)"

    # 1. 目的（＝実験の目的：ツリーのどの仮説を検証するか）
    nxt_adv = adv.get("next")
    target_id, why = None, ""
    if nxt_adv:
        target_id = nxt_adv["node_id"]
        why = f"次の一手（score={nxt_adv.get('score', 0):.2f}）— {adv.get('reason', '')}"
    else:
        exps_only = [r for r in ledger if r.get("kind", "experiment") == "experiment"]
        if exps_only and (exps_only[-1].get("hypothesis_ids") or []):
            target_id = exps_only[-1]["hypothesis_ids"][0]
            why = f"直近の実験 {exps_only[-1].get('id')} の検証対象"
    if target_id and target_id in tree.nodes:
        tn = tree.nodes[target_id]
        purpose = (
            f'<p><b>検証する仮説</b> <code>{_esc(target_id)}</code>: {_esc(tn.claim)}</p>'
            f'<p><b>反証条件</b>: {_esc(tn.falsification or "(未記入)")}</p>'
            f'<p><b>なぜ今これか</b>: {_esc(why)}</p>'
            f'<p><b>コスト</b>: {tn.cost.weighted(tree.cost_unit):g} units ／ '
            f'<b>現在の P</b>: {tree.prob(target_id):.2f}（{_esc(tn.status)}）</p>'
            f'<p class="empty">ゴール（文脈）: {_esc(effect)} ／ KPI: {_esc(kpi)}</p>')
    else:
        purpose = (f'<p><b>検証する仮説</b>: (未定 — 葉が無いか、結論が出ている)</p>'
                   f'<p class="empty">ゴール（文脈）: {_esc(effect)} ／ KPI: {_esc(kpi)}</p>')

    # 2. 仮説
    rows = []
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if not n.is_leaf or n.outside:
            continue
        rows.append(
            f"<tr><td><code>{_esc(nid)}</code></td><td>{_esc(n.claim)}</td>"
            f"<td>{tree.prob(nid):.2f}</td><td>{_esc(n.status)}</td><td>{_esc(n.falsification)}</td></tr>")
    hyps = ("<table><thead><tr><th>id</th><th>仮説</th><th>P</th><th>状態</th><th>反証条件</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>") if rows else '<p class="empty">（仮説なし）</p>'

    # 3. 実験
    erows = []
    for r in ledger:
        if r.get("kind", "experiment") != "experiment":
            continue
        meas = "; ".join(
            f"{m.get('property')}={m.get('value')}{(' ' + m.get('unit')) if m.get('unit') else ''}"
            for m in (r.get("measurements") or []))
        oc = r.get("outcome") or {}
        erows.append(
            f"<tr><td><code>{_esc(r.get('id'))}</code></td><td>{_esc(r.get('ts'))}</td>"
            f"<td>{_esc(','.join(r.get('hypothesis_ids') or []))}</td>"
            f"<td>{_esc((r.get('process') or {}).get('name', ''))}</td><td>{_esc(meas)}</td>"
            f"<td>{_esc(oc.get('verdict'))}</td><td>{_esc(oc.get('lr'))}</td><td>{_esc(r.get('note'))}</td></tr>")
    exps = ("<table><thead><tr><th>id</th><th>日時</th><th>仮説</th><th>設計</th><th>測定</th>"
            "<th>判定</th><th>LR</th><th>メモ</th></tr></thead><tbody>" + "".join(erows) + "</tbody></table>") \
        if erows else '<p class="empty">（実験記録なし）</p>'

    # 4. 結果
    n_sup = sum(1 for n in tree.iter_nodes() if n.status == "supported")
    n_ref = sum(1 for n in tree.iter_nodes() if n.status == "refuted")
    n_open = sum(1 for n in tree.iter_nodes() if n.is_leaf and n.status == "open" and not n.outside)
    results = (
        f'<div class="kpi">'
        f'<div>root P<b>{res["root_p"]:.3f}</b></div>'
        f'<div>期待コスト<b>{res["expected_cost"]:.2f}</b></div>'
        f'<div>ツリー外 P<b>{tree.outside_probability():.2f}</b></div>'
        f'<div>支持 / 反証 / 未解決<b>{n_sup} / {n_ref} / {n_open}</b></div>'
        f'</div>')

    # 5. 結論（必ず出す）
    decision = adv.get("decision")
    if decision == "stop":
        verdict = f"結論: 解決 — {adv.get('reason') or tree.stop_reason() or ''}"
        vcolor = "#dcfce7"
    elif decision == "outside_tree":
        verdict = f"結論: ツリー外 — {adv.get('reason')}"
        vcolor = "#ede9fe"
    elif decision == "lean_stop":
        verdict = f"結論: 停止（VOI < コスト）— {adv.get('reason')}"
        vcolor = "#fef3c7"
    else:
        nxt = adv.get("next")
        verdict = (f"結論: 未解決 — 次の一手は {nxt['node_id']}（{nxt['claim']}）" if nxt
                   else "結論: 未解決 — 実験候補なし（仮説を追加せよ）")
        vcolor = "#eff6ff"
    conclusion = f'<div class="verdict" style="background:{vcolor}">{_esc(verdict)}</div>'
    if adv.get("reason") and decision not in ("stop", "outside_tree", "lean_stop"):
        conclusion += f'<p class="empty">根拠: {_esc(adv.get("reason"))}</p>'

    # 6. 次のアクション
    nxt = adv.get("next")
    if nxt:
        action = (f"<p><b>{_esc(nxt['node_id'])}</b>: {_esc(nxt['claim'])}</p>"
                  f"<p>反証条件: {_esc(tree.nodes[nxt['node_id']].falsification or '(未記入)')} ／ "
                  f"コスト: {tree.nodes[nxt['node_id']].cost.weighted(tree.cost_unit):g} ／ "
                  f"スコア: {nxt.get('score', 0):.2f}</p>")
    elif decision == "stop":
        action = "<p>なし（結論が出ている）</p>"
    elif decision == "outside_tree":
        action = "<p>魚骨の別カテゴリで仮説を追加する（<code>exptree add-node</code>）</p>"
    else:
        action = '<p class="empty">（未定）</p>'

    doc = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title or tree.name or 'Cycle report')}</title><style>{_CSS}</style></head>
<body>
<h1>{_esc(title or tree.name or 'Cycle report')}</h1>
<div class="sub">サイクルレポート — 生成 {time.strftime('%Y-%m-%d %H:%M')}</div>
<section><h2>1. 目的</h2>{purpose}</section>
<section><h2>2. 仮説</h2>{hyps}</section>
<section><h2>3. 実験</h2>{exps}</section>
<section><h2>4. 結果</h2>{results}</section>
<section><h2>5. 結論</h2>{conclusion}</section>
<section><h2>6. 次のアクション</h2>{action}</section>
</body></html>"""
    return doc


def cycle_summary(tree: Tree, ledger: list[dict[str, Any]] | None = None) -> str:
    """Short text version (目的 / 結論 を必ず含む)."""
    adv = P.advise(tree)
    goal = tree.goal or {}
    nxt0 = adv.get("next")
    target = nxt0["node_id"] if (nxt0 and nxt0["node_id"] in tree.nodes) else None
    if target is None and ledger:
        exps_only = [r for r in ledger if r.get("kind", "experiment") == "experiment"]
        if exps_only and (exps_only[-1].get("hypothesis_ids") or []):
            cand = exps_only[-1]["hypothesis_ids"][0]
            target = cand if cand in tree.nodes else None
    if target:
        tn = tree.nodes[target]
        lines = [f"目的（実験）: {target} を検証 — {tn.claim}",
                 f"反証条件: {tn.falsification or '(未記入)'}",
                 f"ゴール: {goal.get('claim') or '(未記入)'} ／ KPI: {goal.get('kpi') or '(未記入)'}"]
    else:
        lines = [f"目的（実験）: (未定)",
                 f"ゴール: {goal.get('claim') or '(未記入)'} ／ KPI: {goal.get('kpi') or '(未記入)'}"]
    if ledger:
        exps = [r for r in ledger if r.get("kind", "experiment") == "experiment"]
        lines.append(f"実験: {len(exps)} 件")
        for r in exps[-3:]:
            oc = r.get("outcome") or {}
            lines.append(f"  {r.get('id')} [{','.join(r.get('hypothesis_ids') or [])}] -> {oc.get('verdict')} (LR={oc.get('lr')})")
    nxt = adv.get("next")
    if adv.get("decision") == "stop":
        lines.append(f"結論: 解決 — {adv.get('reason') or tree.stop_reason()}")
    elif adv.get("decision") == "outside_tree":
        lines.append(f"結論: ツリー外 — {adv.get('reason')}")
    else:
        lines.append(f"結論: 未解決 / root P={tree.root_prob():.3f} / ツリー外 P={tree.outside_probability():.2f}"
                     + (f" / 次: {nxt['node_id']}" if nxt else ""))
    return "\n".join(lines)
