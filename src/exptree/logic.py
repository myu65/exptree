"""MECE logic tree view: the hypothesis tree drawn as a clean top-down logic tree.

- boxes: short labels (first clause, <= 16 chars, 2 lines)
- gates: small OR/AND tag, claim as the branch question
- no synthetic nodes, no chips; every child of a gate is one branch
"""
from __future__ import annotations

import html
from pathlib import Path

from .tree import Tree

__all__ = ["render_html"]


def _short(text: str, n: int = 16) -> str:
    t = str(text or "").strip()
    for sep in ("。", "（", "、", "：", "→"):
        i = t.find(sep)
        if 0 < i <= n:
            t = t[:i]
            break
    return t if len(t) <= n else t[: n - 1] + "…"


def _wrap(text: str, width: int = 12, max_lines: int = 2) -> list[str]:
    t = str(text)
    lines = [t[i:i + width] for i in range(0, len(t), width)]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: width - 1] + "…"
    return lines or [""]


def render_html(tree: Tree, out: str | Path | None = None, title: str | None = None) -> str:
    BOX_W, BOX_H, GAP_X, GAP_Y, M = 176, 46, 10, 34, 18
    pos: dict[str, tuple[float, float]] = {}
    next_x = [0.0]
    max_depth = [0]

    def dfs(nid: str, depth: int) -> float:
        n = tree.nodes[nid]
        max_depth[0] = max(max_depth[0], depth)
        kids = list(n.children)
        if not kids:
            x = next_x[0]
            next_x[0] += BOX_W + GAP_X
        else:
            xs = [dfs(c, depth + 1) for c in kids]
            x = (min(xs) + max(xs)) / 2
        pos[nid] = (x, depth * (BOX_H + GAP_Y) + M)
        return x

    dfs(tree.root_id, 0)
    W = next_x[0] + M
    H = (max_depth[0] + 1) * (BOX_H + GAP_Y) + M
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
             f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">']
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        x, y = pos[nid]
        for ch in n.children:
            cx, cy = x + BOX_W / 2, y + BOX_H
            tx, ty = pos[ch][0] + BOX_W / 2, pos[ch][1]
            mid = (cy + ty) / 2
            parts.append(f'<path d="M{cx:.0f},{cy:.0f} C{cx:.0f},{mid:.0f} {tx:.0f},{mid:.0f} {tx:.0f},{ty:.0f}" '
                         f'fill="none" stroke="#94a3b8" stroke-width="1.3"/>')
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        x, y = pos[nid]
        p = tree.prob(nid)
        gate = bool(n.children)
        if n.status == "supported":
            fill, stroke = "#dcfce7", "#16a34a"
        elif n.status == "refuted":
            fill, stroke = "#fee2e2", "#dc2626"
        elif n.status == "pruned":
            fill, stroke = "#f1f5f9", "#94a3b8"
        else:
            fill, stroke = ("#ffffff" if gate else "#eff6ff"), ("#334155" if gate else "#2563eb")
        parts.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="6" fill="{fill}" '
                     f'stroke="{stroke}" stroke-width="{1.6 if gate else 1.2}"/>')
        if gate:
            parts.append(f'<rect x="{x + 4:.0f}" y="{y + 4:.0f}" width="30" height="14" rx="3" fill="#334155"/>')
            parts.append(f'<text x="{x + 19:.0f}" y="{y + 14:.0f}" font-size="9" fill="#fff" text-anchor="middle" '
                         f'font-weight="700">{html.escape(n.logic or "OR")}</text>')
        else:
            parts.append(f'<text x="{x + 4:.0f}" y="{y + 14:.0f}" font-size="9" fill="{stroke}" font-weight="700">P={p:.2f}</text>')
        lines = _wrap(_short(n.claim, 16), 12, 2)
        y0 = y + (24 if gate else 26)
        for i, line in enumerate(lines):
            parts.append(f'<text x="{x + 5:.0f}" y="{y0 + i * 12:.0f}" font-size="9.5" fill="#0f172a">{html.escape(line)}</text>')
    parts.append("</svg>")
    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or tree.name or 'logic tree')}</title>
<style>
 body {{ font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif; margin:16px; background:#fff; color:#0f172a; }}
 h1 {{ font-size:17px; margin:0 0 2px; }} .goal {{ color:#475569; font-size:12px; margin-bottom:8px; }}
 .wrap {{ overflow:auto; border:1px solid #e2e8f0; border-radius:8px; padding:4px; }}
 .wrap svg {{ max-width:100%; height:auto; display:block; }}
 .ctrl button {{ font-size:12px; padding:2px 8px; margin-right:4px; border:1px solid #cbd5e1; background:#fff; border-radius:6px; cursor:pointer; }}
</style></head><body>
<h1>{html.escape(title or tree.name or 'logic tree')}</h1>
<div class="goal">{html.escape(str(tree.goal.get('claim', '')))}</div>
<div class="ctrl"><button onclick="fit()">幅に合わせる</button><button onclick="zoom(1.2)">＋</button><button onclick="zoom(1/1.2)">−</button></div>
<div class="wrap">{''.join(parts)}</div>
<script>
 const wrap=document.querySelector('.wrap'), svg=wrap.querySelector('svg');
 const bw=parseFloat(svg.getAttribute('width')), bh=parseFloat(svg.getAttribute('height'));
 let s=1; function apply(){{ svg.style.width=(bw*s)+'px'; svg.style.height='auto'; }}
 function fit(){{ s=(wrap.clientWidth-16)/bw; apply(); }} function zoom(k){{ s=Math.max ? Math.max(0.2,Math.min(2,s*k)) : s*k; apply(); }}
</script></body></html>"""
    if out:
        Path(out).write_text(doc, encoding="utf-8")
    return doc


def render_split_html(tree: Tree, *, max_depth: int = 2, out: str | Path | None = None,
                      title: str | None = None, budget: int = 6) -> str:
    """Split a deep tree into readable panels.

    Each panel shows its root plus the children; a child subtree is expanded inside the
    panel only while the panel stays within `budget` leaves (and `max_depth` levels).
    Otherwise the child becomes its own panel with a "→ パネル N" link.
    """
    panels: list[dict] = []

    def leaves_of(nid: str) -> int:
        n = tree.nodes[nid]
        if not n.children:
            return 1
        return sum(leaves_of(c) for c in n.children)

    def make_panel(root_nid: str, parent_panel: int | None) -> int:
        idx = len(panels)
        panel: dict = {"root": root_nid, "items": {}, "edges": [], "links": {},
                       "parent": parent_panel, "children_panels": []}
        panels.append(panel)
        if parent_panel is not None:
            panels[parent_panel]["children_panels"].append(idx)
        budget_left = [budget]

        def walk(nid: str, d: int, force: bool = False) -> None:
            panel["items"][nid] = d
            n = tree.nodes[nid]
            if not n.children:
                budget_left[0] = max(0, budget_left[0] - 1)
                return
            fits = force or (leaves_of(nid) <= budget_left[0] and d < max_depth)
            if not fits:
                cidx = make_panel(nid, idx)
                panel["links"][nid] = cidx
                return
            for c in n.children:
                panel["edges"].append((nid, c))
                walk(c, d + 1)

        if parent_panel is None:
            # 根パネルは「根＋その子」だけ。子は自分のパネルへ
            panel["items"][root_nid] = 0
            for c in tree.nodes[root_nid].children:
                panel["items"][c] = 1
                panel["edges"].append((root_nid, c))
                if tree.nodes[c].children:
                    panel["links"][c] = make_panel(c, idx)
        else:
            walk(root_nid, 0, force=True)
        return idx

    make_panel(tree.root_id, None)

    BOX_W, BOX_H, GAP_X, GAP_Y, M = 176, 46, 10, 30, 14
    blocks: list[str] = []
    for pi, panel in enumerate(panels):
        items = panel["items"]
        pos: dict[str, tuple[float, float]] = {}
        next_x = [0.0]
        maxd = [0]

        def dfs(nid: str, d: int) -> float:
            maxd[0] = max(maxd[0], d)
            kids = [c for c in tree.nodes[nid].children if c in items and items[c] == d + 1]
            if not kids:
                x = next_x[0]
                next_x[0] += BOX_W + GAP_X
            else:
                xs = [dfs(c, d + 1) for c in kids]
                x = (min(xs) + max(xs)) / 2
            pos[nid] = (x, d * (BOX_H + GAP_Y) + M)
            return x

        dfs(panel["root"], 0)
        W = next_x[0] + M
        H = (maxd[0] + 1) * (BOX_H + GAP_Y) + M
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
                 f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">']
        for nid, d in items.items():
            n = tree.nodes[nid]
            x, y = pos[nid]
            for c in n.children:
                if c in items and items[c] == d + 1:
                    cx, cy = x + BOX_W / 2, y + BOX_H
                    tx, ty = pos[c][0] + BOX_W / 2, pos[c][1]
                    mid = (cy + ty) / 2
                    parts.append(f'<path d="M{cx:.0f},{cy:.0f} C{cx:.0f},{mid:.0f} {tx:.0f},{mid:.0f} {tx:.0f},{ty:.0f}" '
                                 f'fill="none" stroke="#94a3b8" stroke-width="1.3"/>')
        for nid, d in items.items():
            n = tree.nodes[nid]
            x, y = pos[nid]
            p = tree.prob(nid)
            gate = bool(n.children)
            if n.status == "supported":
                fill, stroke = "#dcfce7", "#16a34a"
            elif n.status == "refuted":
                fill, stroke = "#fee2e2", "#dc2626"
            elif n.status == "pruned":
                fill, stroke = "#f1f5f9", "#94a3b8"
            else:
                fill, stroke = ("#ffffff" if gate else "#eff6ff"), ("#334155" if gate else "#2563eb")
            cls = ' class="proot"' if nid == panel["root"] else ""
            parts.append(f'<rect{cls} x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="6" fill="{fill}" '
                         f'stroke="{stroke}" stroke-width="{1.6 if gate else 1.2}"/>')
            if gate:
                parts.append(f'<rect x="{x + 4:.0f}" y="{y + 4:.0f}" width="30" height="14" rx="3" fill="#334155"/>')
                parts.append(f'<text x="{x + 19:.0f}" y="{y + 14:.0f}" font-size="9" fill="#fff" text-anchor="middle" '
                             f'font-weight="700">{html.escape(n.logic or "OR")}</text>')
                parts.append(f'<text x="{x + BOX_W - 5:.0f}" y="{y + 14:.0f}" font-size="9" fill="{stroke}" '
                             f'text-anchor="end" font-weight="700">P={p:.2f}</text>')
            else:
                parts.append(f'<text x="{x + 4:.0f}" y="{y + 14:.0f}" font-size="9" fill="{stroke}" font-weight="700">P={p:.2f}</text>')
            if nid in panel["links"]:
                parts.append(f'<a href="#panel{panel["links"][nid]}"><text x="{x + BOX_W - 4:.0f}" y="{y + 14:.0f}" '
                             f'font-size="9" fill="#1d4ed8" text-anchor="end" font-weight="700">→ パネル{panel["links"][nid] + 1}</text></a>')
            for i, line in enumerate(_wrap(_short(n.claim, 16), 12, 2)):
                parts.append(f'<text x="{x + 5:.0f}" y="{y + (24 if gate else 26) + i * 12:.0f}" font-size="9.5" fill="#0f172a">{html.escape(line)}</text>')
        parts.append("</svg>")
        label = "根" if pi == 0 else f"{_short(tree.nodes[panel['root']].claim, 26)}"
        blocks.append(
            f'<section id="panel{pi}"><h2>パネル {pi + 1} <small>{html.escape(label)}</small>'
            + (f' <a href="#panel{panel["parent"]}">↑ 親パネル</a>' if panel["parent"] is not None else '')
            + f'</h2><div class="wrap">{"".join(parts)}</div></section>'
        )

    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or tree.name or 'logic tree')}</title>
<style>
 body {{ font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif; margin:16px; background:#fff; color:#0f172a; }}
 h1 {{ font-size:17px; margin:0 0 2px; }} .goal {{ color:#475569; font-size:12px; margin-bottom:10px; }}
 section {{ margin-bottom:18px; }}
 h2 {{ font-size:13px; margin:0 0 4px; }} h2 small {{ color:#64748b; font-weight:400; margin-left:6px; }}
 h2 a {{ font-size:11px; margin-left:8px; }}
 .wrap {{ overflow:auto; border:1px solid #e2e8f0; border-radius:8px; padding:4px; }}
 .wrap svg {{ max-width:100%; height:auto; display:block; }}
</style></head><body>
<h1>{html.escape(title or tree.name or 'logic tree')}</h1>
<div class="goal">{html.escape(str(tree.goal.get('claim', '')))}</div>
{''.join(blocks)}
<script>
 document.querySelectorAll('.wrap').forEach(w => {{ w.scrollLeft = 0; }});
</script>
</body></html>"""
    if out:
        Path(out).write_text(doc, encoding="utf-8")
    return doc
