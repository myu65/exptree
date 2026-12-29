"""One-page summary HTML for a case (goal, stop layers, ranking, timeline, P history).

Usage (CLI):
    exptree summary projects/<case>/tree.yaml [--ledger ...] [--out reports/summary.html]
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .tree import Tree

__all__ = ["render_summary", "p_history"]

_CSS = """
body{font-family:'Segoe UI','Hiragino Sans','Yu Gothic',sans-serif;margin:0;background:#f8fafc;color:#0f172a}
.wrap{max-width:1000px;margin:0 auto;padding:20px}
h1{font-size:20px;margin:0 0 4px}
h2{font-size:14px;margin:22px 0 8px;color:#334155;border-left:4px solid #2563eb;padding-left:8px}
.kpis{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
.kpi{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;min-width:110px}
.kpi span{display:block;font-size:11px;color:#64748b}
.kpi b{font-size:18px}
.layers{display:flex;gap:10px;flex-wrap:wrap}
.layer{flex:1;min-width:160px;background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:10px 12px}
.layer .st{font-weight:700}
.ok{color:#16a34a}.ng{color:#dc2626}.op{color:#475569}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;font-size:13px}
th,td{padding:6px 8px;border-bottom:1px solid #eef2f7;text-align:left;vertical-align:top}
th{background:#f1f5f9;font-size:12px;color:#334155}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.mono{font-family:ui-monospace,Consolas,monospace;font-size:12px}
.note{color:#64748b;font-size:12px}
"""


def p_history(ledger_path: str | Path | None) -> list[dict[str, Any]]:
    """Root P after each snapshot in the ledger."""
    if not ledger_path or not Path(ledger_path).exists():
        return []
    out: list[dict[str, Any]] = []
    for line in Path(ledger_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("kind") != "tree_snapshot":
            continue
        try:
            t = Tree.from_dict(rec["tree"])
            out.append({"ts": rec.get("ts", ""), "p": t.root_prob()})
        except Exception:  # noqa: BLE001
            continue
    return out


def _sparkline(hist: list[dict[str, Any]], w: int = 320, h: int = 70) -> str:
    if len(hist) < 2:
        return '<div class="note">履歴がまだありません</div>'
    ps = [x["p"] for x in hist]
    n = len(ps)
    pts = []
    for i, p in enumerate(ps):
        x = 10 + (w - 20) * i / (n - 1)
        y = h - 8 - (h - 16) * p
        pts.append(f"{x:.1f},{y:.1f}")
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#2563eb" stroke-width="2"/>'
            f'<line x1="10" y1="{h - 8 - (h - 16) * 0.95:.1f}" x2="{w - 10}" y2="{h - 8 - (h - 16) * 0.95:.1f}" '
            f'stroke="#94a3b8" stroke-dasharray="3 3"/>'
            f'<text x="10" y="12" font-size="10" fill="#64748b">root P（最後 {ps[-1]:.2f}）</text></svg>')


def render_summary(tree: Tree, *, ledger_path: str | Path | None = None) -> str:
    goal = tree.goal or {}
    kpi = goal.get("kpi", "")
    root_p = tree.root_prob()
    stop = tree.stop_reason()
    layers = tree.layer_status()
    rows = tree.ranking()[:10]
    hist = p_history(ledger_path)

    exps: list[dict[str, Any]] = []
    if ledger_path and Path(ledger_path).exists():
        for line in Path(ledger_path).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("kind") == "experiment" or rec.get("hypothesis_ids"):
                exps.append(rec)

    parts: list[str] = []
    parts.append('<!doctype html><html lang="ja"><head><meta charset="utf-8">'
                 f'<title>summary: {html.escape(tree.name or "case")}</title><style>{_CSS}</style></head><body><div class="wrap">')
    parts.append(f'<h1>{html.escape(tree.name or "case")} — サマリ</h1>')
    parts.append(f'<div class="note">{html.escape(str(goal.get("claim", "")))}</div>')
    parts.append('<div class="kpis">')
    parts.append(f'<div class="kpi"><span>root P</span><b>{root_p:.2f}</b></div>')
    parts.append(f'<div class="kpi"><span>状態</span><b>{"stop" if stop else "進行中"}</b></div>')
    parts.append(f'<div class="kpi"><span>期待コスト</span><b>{tree.expected_cost():.2f}</b></div>')
    parts.append(f'<div class="kpi"><span>ツリー外 P</span><b>{tree.outside_probability():.2f}</b></div>')
    parts.append(f'<div class="kpi"><span>実験</span><b>{len(exps)}</b></div>')
    parts.append('</div>')
    if kpi:
        parts.append(f'<div class="note">KPI: {html.escape(str(kpi))}</div>')
    if stop:
        parts.append(f'<div class="note">停止理由: {html.escape(stop)}</div>')

    if layers:
        parts.append('<h2>停止レイヤー（技術 / 実用 / 保証）</h2><div class="layers">')
        for x in layers:
            cls = "ok" if x["status"] == "supported" else ("ng" if x["status"] == "refuted" else "op")
            parts.append(f'<div class="layer"><div class="note">{html.escape(x["layer"])} — {html.escape(x["node"])}</div>'
                         f'<div class="st {cls}">{html.escape(x["status"])}</div><div>P={x["p"]:.2f}</div></div>')
        parts.append('</div>')

    parts.append('<h2>root P の推移</h2>')
    parts.append(_sparkline(hist))

    parts.append('<h2>次の実験（最小順）</h2><table><thead><tr><th>#</th><th>ノード</th><th>P</th><th>コスト</th><th>スコア</th><th>主張</th></tr></thead><tbody>')
    for i, r in enumerate(rows, 1):
        parts.append(f'<tr><td class="num">{i}</td><td class="mono">{html.escape(r["node_id"])}</td>'
                     f'<td class="num">{r["p"]:.2f}</td><td class="num">{r["cost"]:.2f}</td>'
                     f'<td class="num">{r["score"]:.2f}</td><td>{html.escape(r["claim"][:120])}</td></tr>')
    parts.append('</tbody></table>')

    parts.append('<h2>実験のタイムライン</h2><table><thead><tr><th>ts</th><th>id</th><th>仮説</th><th>判定</th><th>LR</th><th>メモ</th></tr></thead><tbody>')
    for rec in exps[-40:]:
        ids = ", ".join(rec.get("hypothesis_ids") or [])
        note = str(rec.get("note") or "")[:110]
        parts.append(f'<tr><td class="mono">{html.escape(str(rec.get("ts", ""))[5:16])}</td>'
                     f'<td class="mono">{html.escape(str(rec.get("id", rec.get("experiment_id", ""))))}</td>'
                     f'<td class="mono">{html.escape(ids)}</td><td>{html.escape(str(rec.get("verdict", rec.get("outcome", ""))))}</td>'
                     f'<td class="num">{html.escape(str(rec.get("lr", "") or ""))}</td><td>{html.escape(note)}</td></tr>')
    parts.append('</tbody></table>')
    parts.append('</div></body></html>')
    return "\n".join(parts)
