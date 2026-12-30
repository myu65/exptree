"""Board view: a compact, human-ordered board instead of a synthetic binary tree.

Series order is fixed: 事実確認 -> 原因確認 -> 対策. Inside each series the rows are
sorted by (decidable, actionable, score). Rows use short labels; details are in the
hover/expand area.
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .tree import Tree

__all__ = ["short_claim", "rows_by_series", "render_board_html"]

_SERIES = {"PRE": ("事実確認", 0), "CAUSE": ("原因確認", 1), "FIX": ("対策", 2)}
_GLYPH = {"supported": "✓", "refuted": "✗", "inconclusive": "?", "pruned": "–"}


def short_claim(text: str, n: int = 18) -> str:
    t = str(text or "").strip()
    for sep in ("。", "（", "、", "："):
        i = t.find(sep)
        if 0 < i <= n:
            t = t[:i]
            break
    return t if len(t) <= n else t[: n - 1] + "…"


def _series(tree: Tree, nid: str) -> tuple[str, int]:
    cur = nid
    while True:
        par = tree.nodes[cur].parent
        if not par or par == tree.root_id:
            break
        cur = par
    if cur in _SERIES:
        return _SERIES[cur]
    if nid.startswith("P_"):
        return _SERIES["PRE"]
    if nid.startswith("F_") or nid.startswith("OUT_FIX"):
        return _SERIES["FIX"]
    if nid.startswith(("G_", "H_", "OUT_")):
        return _SERIES["CAUSE"]
    return ("その他", 9)


def _decidable(node) -> bool:
    if not node.is_leaf:
        return True
    if node.status not in ("open", "inconclusive"):
        return False
    f = (node.falsification or "").strip()
    if not f or not any(ch.isdigit() for ch in f):
        return False
    return not (node.feasible is not None and float(node.feasible) < 0.2)


def rows_by_series(tree: Tree) -> list[dict[str, Any]]:
    rows = {r["node_id"]: r for r in tree.ranking()}
    out: list[dict[str, Any]] = []
    for nid, n in tree.nodes.items():
        if not n.is_leaf:
            continue
        name, idx = _series(tree, nid)
        r = rows.get(nid, {})
        out.append({
            "series": name, "series_idx": idx, "node_id": nid, "claim": n.claim,
            "short": short_claim(n.claim), "status": n.status,
            "p": r.get("p"), "cost": r.get("cost"), "score": r.get("score"),
            "decidable": _decidable(n), "actionable": bool(n.experiment_ids or n.needs),
            "falsification": n.falsification, "rationale": n.rationale,
            "needs": n.needs, "blocker": n.blocker,
        })
    out.sort(key=lambda x: (x["series_idx"],
                            0 if x["decidable"] else 1,
                            0 if x["actionable"] else 1,
                            float(x["score"] if x["score"] is not None else 1e9)))
    return out


def render_board_html(tree: Tree, out: str | Path | None = None, title: str | None = None) -> str:
    rp = tree.root_prob()
    stop = tree.stop_reason()
    rows = rows_by_series(tree)
    series_order: list[str] = []
    for r in rows:
        if r["series"] not in series_order:
            series_order.append(r["series"])

    cards: list[str] = []
    for s in series_order:
        items = [r for r in rows if r["series"] == s]
        li: list[str] = []
        for r in items:
            glyph = _GLYPH.get(r["status"], "")
            p = r["p"] if r["p"] is not None else 0.0
            cost = r["cost"] if r["cost"] is not None else 0.0
            cls = "row" + ("" if r["decidable"] else " undec")
            li.append(
                f'<div class="{cls}">'
                f'<span class="g">{glyph}</span>'
                f'<span class="id">{html.escape(r["node_id"])}</span>'
                f'<span class="t">{html.escape(r["short"])}</span>'
                f'<span class="p"><i style="width:{p * 100:.0f}%"></i>{p:.2f}</span>'
                f'<span class="c">{cost:.1f}</span>'
                f'<span class="d">{html.escape(r["falsification"]) if r["decidable"] else "判断不能"}</span>'
                f'</div>'
            )
        cards.append(
            f'<section><h2>{html.escape(s)} <small>{len(items)}件</small></h2>' + "".join(li) + "</section>"
        )

    doc = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or tree.name or 'board')}</title>
<style>
 body {{ font-family: "Segoe UI", "Hiragino Sans", "Yu Gothic", sans-serif; margin: 24px; color: #0f172a; background:#f8fafc; }}
 h1 {{ font-size: 20px; margin: 0 0 4px; }}
 .goal {{ color:#475569; font-size:13px; margin-bottom:8px; }}
 .verdict {{ display:inline-block; padding:4px 10px; border-radius:8px; background:#e2e8f0; font-size:13px; font-weight:600; }}
 .bar {{ height:10px; border-radius:5px; background:#e2e8f0; margin:10px 0 18px; overflow:hidden; }}
 .bar i {{ display:block; height:100%; background:#16a34a; }}
 section {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:10px 14px; margin-bottom:14px; }}
 h2 {{ font-size:14px; margin:2px 0 8px; }}
 h2 small {{ color:#94a3b8; font-weight:400; }}
 .row {{ display:grid; grid-template-columns: 18px 92px 1fr 90px 40px 1.2fr; gap:8px; align-items:center;
         padding:4px 0; border-top:1px solid #f1f5f9; font-size:13px; }}
 .row:first-of-type {{ border-top:none; }}
 .row.undec {{ opacity:.55; }}
 .g {{ text-align:center; font-weight:700; }}
 .id {{ font-family: ui-monospace, Consolas, monospace; font-size:11px; color:#64748b; }}
 .p {{ display:flex; align-items:center; gap:4px; font-size:11px; color:#334155; }}
 .p i {{ display:inline-block; height:6px; background:#2563eb; border-radius:3px; max-width:46px; }}
 .c {{ text-align:right; font-size:11px; color:#64748b; }}
 .d {{ font-size:11px; color:#64748b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
</style></head><body>
<h1>{html.escape(title or tree.name or 'board')}</h1>
<div class="goal">{html.escape(str(tree.goal.get('claim', '')))}</div>
<div class="verdict">{html.escape(stop or '進行中 — 上の行から試す')}</div>
<div class="bar"><i style="width:{max(0.0, min(1.0, rp)) * 100:.0f}%"></i></div>
{''.join(cards)}
</body></html>"""
    if out:
        Path(out).write_text(doc, encoding="utf-8")
    return doc
