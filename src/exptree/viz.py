"""Static visualisation: logic tree -> SVG / self-contained HTML (stdlib only).

Usage (CLI):
    PYTHONPATH=src python -m exptree.cli viz projects/<case>/tree.yaml --out projects/<case>/reports/tree.html
"""
from __future__ import annotations

import html
from pathlib import Path

from . import priority as P
from .tree import Tree

__all__ = ["tree_to_svg", "render_html"]

BOX_W = 200
BOX_H = 70
H_GAP = 34
V_GAP = 34
MARGIN = 30

STATUS_STYLE = {
    "open": ("#ffffff", "#9aa4b2", "#1f2937"),
    "supported": ("#dcfce7", "#16a34a", "#14532d"),
    "refuted": ("#fee2e2", "#dc2626", "#7f1d1d"),
    "inconclusive": ("#fef3c7", "#d97706", "#78350f"),
    "pruned": ("#f1f5f9", "#cbd5e1", "#94a3b8"),
}
GLYPH = {"supported": "✓", "refuted": "✗", "inconclusive": "?", "pruned": "–", "open": ""}


def _wrap(text: str, width: int = 15, max_lines: int = 2) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= width:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:-1] + "…"
    return lines


def _layout(tree: Tree, direction: str = "tb") -> tuple[dict[str, tuple[float, float, int]], float, float]:
    """Layout: direction='tb' (root on top, leaves stacked in columns) or 'lr' (root left)."""
    pos: dict[str, tuple[float, float, int]] = {}
    max_depth = [0]
    if direction == "lr":
        next_y = [0.0]

        def dfs_lr(nid: str, depth: int) -> float:
            node = tree.nodes[nid]
            max_depth[0] = max(max_depth[0], depth)
            if not node.children:
                y = next_y[0]
                next_y[0] += BOX_H + V_GAP
            else:
                ys = [dfs_lr(c, depth + 1) for c in node.children]
                y = (min(ys) + max(ys)) / 2.0
            pos[nid] = (depth * (BOX_W + H_GAP) + MARGIN, y, depth)
            return y

        dfs_lr(tree.root_id, 0)
        return pos, (max_depth[0] + 1) * (BOX_W + H_GAP) + MARGIN, next_y[0] + MARGIN * 2

    next_x = [0.0]

    def dfs(nid: str, depth: int) -> float:
        node = tree.nodes[nid]
        max_depth[0] = max(max_depth[0], depth)
        if not node.children:
            x = next_x[0]
            next_x[0] += BOX_W + H_GAP
        else:
            xs = [dfs(c, depth + 1) for c in node.children]
            x = (min(xs) + max(xs)) / 2.0
        pos[nid] = (x, depth * (BOX_H + V_GAP) + MARGIN, depth)
        return x

    dfs(tree.root_id, 0)
    return pos, next_x[0] + MARGIN, (max_depth[0] + 1) * (BOX_H + V_GAP) + MARGIN


def _shade(hex_color: str, p: float) -> str:
    """Blend white -> color by p (0..1) for a probability heat tint."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    k = max(0.0, min(1.0, p))
    r = int(255 + (r - 255) * k)
    g = int(255 + (g - 255) * k)
    b = int(255 + (b - 255) * k)
    return f"#{r:02x}{g:02x}{b:02x}"


def tree_to_svg(tree: Tree, *, title: str | None = None, show_rank: bool = True,
                next_id: str | None = None, heat: bool = True, direction: str = "tb") -> str:
    pos, width, height = _layout(tree, direction)
    ranking = {r["node_id"]: r["rank"] for r in tree.ranking()}
    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" style="max-width:100%;height:auto" '
        f'font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">'
    )

    # edges
    for nid in tree._dfs_order():
        node = tree.nodes[nid]
        px, py, _ = pos[nid]
        for ch in node.children:
            chx, chy, _ = pos[ch]
            if direction == "lr":
                cx, cy = px + BOX_W, py + BOX_H / 2
                tx, ty = chx, chy + BOX_H / 2
                mid = (cx + tx) / 2
                d = f"M{cx:.1f},{cy:.1f} C{mid:.1f},{cy:.1f} {mid:.1f},{ty:.1f} {tx:.1f},{ty:.1f}"
            else:
                cx, cy = px + BOX_W / 2, py + BOX_H
                tx, ty = chx + BOX_W / 2, chy
                mid = (cy + ty) / 2
                d = f"M{cx:.1f},{cy:.1f} C{cx:.1f},{mid:.1f} {tx:.1f},{mid:.1f} {tx:.1f},{ty:.1f}"
            parts.append(
                f'<path class="edge to-{html.escape(ch)}" data-child="{html.escape(ch)}" d="{d}" '
                f'fill="none" stroke="#cbd5e1" stroke-width="1.6"/>'
            )

    for nid in tree._dfs_order():
        node = tree.nodes[nid]
        x, y, _ = pos[nid]
        fill, stroke, text = STATUS_STYLE.get(node.status, STATUS_STYLE["open"])
        p = tree.prob(nid)
        dashed = ' stroke-dasharray="5 4"' if node.status == "pruned" else ""
        is_next = (nid == next_id)
        sw = "3.2" if is_next else "1.6"
        if is_next:
            stroke = "#2563eb"
        if heat and node.status == "open":
            fill = _shade("#93c5fd", 0.15 + 0.55 * p)
        tip = (f"{nid}: {node.claim}\nP={p:.2f} ({node.status})"
               + (f"\n文献: {', '.join(node.literature)}" if node.literature else "")
               + (f"\n関係: {node.relation}" if node.relation else "")
               + (f"\n根拠: {node.rationale}" if node.rationale else ""))
        parts.append(f'<g class="node st-{html.escape(node.status)}" data-id="{html.escape(nid)}" '
                     f'data-parent="{html.escape(node.parent or "")}" data-depth="{pos[nid][2]}">'
                     f'<title>{html.escape(tip)}</title>')
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{BOX_W}" height="{BOX_H}" rx="10" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dashed}/>'
        )
        if is_next:
            parts.append(
                f'<rect x="{x + BOX_W - 44:.1f}" y="{y - 9:.1f}" width="44" height="18" rx="9" fill="#2563eb"/>'
            )
            parts.append(
                f'<text x="{x + BOX_W - 22:.1f}" y="{y + 4:.1f}" font-size="10" fill="#ffffff" '
                f'text-anchor="middle" font-weight="700">NEXT</text>'
            )
        # probability bar
        parts.append(
            f'<rect x="{x + 8:.1f}" y="{y + BOX_H - 13:.1f}" width="{BOX_W - 16}" height="6" rx="3" fill="#e5e7eb"/>'
        )
        parts.append(
            f'<rect x="{x + 8:.1f}" y="{y + BOX_H - 13:.1f}" width="{(BOX_W - 16) * p:.1f}" height="6" rx="3" fill="{stroke}"/>'
        )
        # badge (gate or P)
        badge = node.logic if node.logic else ("OUT" if node.outside else f"P={p:.2f}")
        badge_color = "#334155" if node.logic else ("#7c3aed" if node.outside else stroke)
        parts.append(
            f'<rect x="{x + 6:.1f}" y="{y + 6:.1f}" width="46" height="16" rx="5" fill="{badge_color}" opacity="0.92"/>'
        )
        parts.append(
            f'<text x="{x + 29:.1f}" y="{y + 18:.1f}" font-size="10" fill="#ffffff" text-anchor="middle" '
            f'font-weight="600">{html.escape(str(badge))}</text>'
        )
        glyph = GLYPH.get(node.status, "")
        label = (glyph + " " if glyph else "") + node.id
        if show_rank and nid in ranking:
            label += f"  #{ranking[nid]}"
        parts.append(
            f'<text x="{x + 58:.1f}" y="{y + 18:.1f}" font-size="11" fill="{text}" font-weight="700">{html.escape(label)}</text>'
        )
        for i, line in enumerate(_wrap(node.claim, 15, 2)):
            parts.append(
                f'<text x="{x + 8:.1f}" y="{y + 36 + i * 14:.1f}" font-size="11" fill="{text}">{html.escape(line)}</text>'
            )
        parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts)


def render_html(tree: Tree, *, title: str | None = None, out: str | Path | None = None,
                direction: str = "tb") -> str:
    res = P.prioritize(tree)
    cov = tree.coverage()
    nxt = res.get("next")
    svg = tree_to_svg(tree, title=title, next_id=(nxt["node_id"] if nxt else None), direction=direction)
    if res["stop"]:
        verdict = "結論: " + str(res["stop"])
        vcolor = "#dcfce7"
    elif res.get("lean_stop"):
        verdict = "停止: 次の実験の VOI < コスト"
        vcolor = "#fef3c7"
    elif nxt:
        verdict = f"未解決 — 次の一手: {nxt['node_id']}（{nxt['claim']}）"
        vcolor = "#eff6ff"
    else:
        verdict = "実験候補なし"
        vcolor = "#f1f5f9"
    goal = tree.goal or {}
    rows = []
    for r in res["order"]:
        rows.append(
            "<tr>"
            f"<td class='num'>{r['rank']}</td><td><code>{html.escape(r['node_id'])}</code></td>"
            f"<td class='num'>{r['p']:.2f}</td><td class='num'>{r['cost']:.1f}</td>"
            f"<td class='num'>{r['score']:.2f}</td><td>{html.escape(r['claim'])}</td>"
            "</tr>"
        )
    table = "\n".join(rows) or "<tr><td colspan='6'>（実験候補なし）</td></tr>"
    stop = res["stop"] or ("LEAN STOP (VOI < cost)" if res["lean_stop"] else "継続（未解決）")
    _leaves = [n for n in tree.nodes.values() if not n.children]
    _sup = sum(1 for n in _leaves if n.status == "supported")
    _ref = sum(1 for n in _leaves if n.status == "refuted")
    _opn = sum(1 for n in _leaves if n.status == "open")
    _pct = max(0.0, min(1.0, float(res["root_p"]))) * 100
    doc = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title or tree.name or 'ExpTree')}</title>
<style>
  :root {{ --fg:#1f2937; --muted:#6b7280; --line:#e5e7eb; --bg:#ffffff; --card:#f8fafc; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:24px; font-family: "Segoe UI","Hiragino Sans","Yu Gothic",sans-serif;
         color:var(--fg); background:var(--bg); }}
  h1 {{ font-size:20px; margin:0 0 4px; }}
  .sub {{ color:var(--muted); font-size:13px; margin-bottom:12px; }}
  .verdict {{ font-size:14px; font-weight:700; padding:10px 14px; border-radius:10px; margin-bottom:12px; border:1px solid var(--line); }}
  .kpis {{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:14px; }}
  .kpi {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px; min-width:130px; }}
  .kpi b {{ display:block; font-size:18px; }}
  .kpi span {{ color:var(--muted); font-size:12px; }}
  .controls {{ display:flex; flex-wrap:wrap; gap:10px 14px; align-items:center; font-size:13px; margin-bottom:8px; color:var(--muted); }}
  .controls label {{ white-space:nowrap; }}
  .controls button {{ white-space:nowrap; padding:3px 9px; font-size:12px; border:1px solid #cbd5e1; border-radius:6px; background:#f8fafc; cursor:pointer; }}
  .panel {{ border:1px solid var(--line); border-radius:12px; padding:12px; margin-bottom:18px; overflow:auto; }}
  table {{ border-collapse:collapse; width:100%; font-size:13px; }}
  th, td {{ border-bottom:1px solid var(--line); padding:6px 8px; text-align:left; vertical-align:top; }}
  th {{ background:var(--card); position:sticky; top:0; }}
  td.num {{ text-align:right; white-space:nowrap; }}
  .pbar {{ position:relative; height:18px; border-radius:9px; background:#e2e8f0; margin:10px 0 4px; overflow:hidden; }}
  .pbar i {{ display:block; height:100%; background:#16a34a; }}
  .pbar span {{ position:absolute; left:10px; top:1px; font-size:12px; color:#0f172a; font-weight:600; }}
  .counts {{ font-size:12px; color:var(--muted); margin-bottom:4px; }}
  .legend {{ display:flex; gap:14px; flex-wrap:wrap; font-size:12px; color:var(--muted); margin-top:8px; }}
  .sw {{ display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:4px; vertical-align:-2px; border:1px solid #94a3b8; }}
  code {{ background:var(--card); padding:1px 5px; border-radius:4px; }}
  /* hide pruned when the toggle is on */
  body.hide-pruned g.node.st-pruned {{ display:none; }}
  g.c-hidden, path.c-hidden {{ display:none; }}
  body.hide-pruned path.edge {{ stroke:#e2e8f0; }}
</style>
</head>
<body>
  <h1>{html.escape(title or tree.name or 'ExpTree')}</h1>
  <div class="sub">{html.escape(str(goal.get('claim', '')))}</div>
  <div class="verdict" style="background:{vcolor}">{html.escape(verdict)}</div>
  <div class="pbar" title="root P"><i style="width:{_pct:.0f}%"></i><span>root P {res['root_p']:.2f}</span></div>
  <div class="counts">葉: 支持 <b>{_sup}</b> ・ 反証 <b>{_ref}</b> ・ 未検証 <b>{_opn}</b>（計 {len(_leaves)}）</div>
  <div class="kpis">
    <div class="kpi"><span>root P</span><b>{res['root_p']:.3f}</b></div>
    <div class="kpi"><span>期待コスト (units)</span><b>{res['expected_cost']:.2f}</b></div>
    <div class="kpi"><span>停止規則</span><b style="font-size:13px">{html.escape(stop)}</b></div>
    <div class="kpi"><span>次の実験</span><b style="font-size:13px">{html.escape(nxt['node_id']) if nxt else '—'}</b></div>
    <div class="kpi"><span>ツリー外の確率</span><b>{cov['p_outside']:.2f}</b></div>
  </div>
  <div class="controls">
    <label><input type="checkbox" id="hidePruned"> 剪定(pruned)を隠す</label>
    <button id="zoomOut" title="縮小">−</button><button id="zoomIn" title="拡大">＋</button>
    <button id="zoomFit">幅に合わせる</button>
    <button id="collapseAll">折りたたむ（深さ1）</button><button id="expandAll">すべて展開</button>
    <span>ノードをクリックで折りたたみ／展開 ・ 色が濃いほど P が高い ・ 青枠=NEXT</span>
  </div>
  <div class="panel">
    {svg}
    <div class="legend">
      <span><i class="sw" style="background:#ffffff"></i>open</span>
      <span><i class="sw" style="background:#dcfce7;border-color:#16a34a"></i>supported ✓</span>
      <span><i class="sw" style="background:#fee2e2;border-color:#dc2626"></i>refuted ✗</span>
      <span><i class="sw" style="background:#fef3c7;border-color:#d97706"></i>inconclusive ?</span>
      <span><i class="sw" style="background:#f1f5f9;border-color:#cbd5e1"></i>pruned –</span>
      <span>葉の #n は最小順の順位</span>
    </div>
  </div>
  <div class="panel">
    <table>
      <thead><tr><th>#</th><th>ノード</th><th>P</th><th>コスト</th><th>スコア</th><th>主張</th></tr></thead>
      <tbody>{table}</tbody>
    </table>
  </div>
  <script>

    const cb = document.getElementById('hidePruned');
    cb.addEventListener('change', () => document.body.classList.toggle('hide-pruned', cb.checked));
    const BOX_W = 200, BOX_H = 70, LINE = 84, COL = 232, PAD = 20;
    const svg = document.querySelector('svg');
    const nodes = Array.from(svg.querySelectorAll('g.node'));
    const edges = Array.from(svg.querySelectorAll('path.edge'));
    const kids = {{}}, depth = {{}}, parentOf = {{}}, ox = {{}}, oy = {{}};
    nodes.forEach(g => {{
      const id = g.dataset.id; depth[id] = +(g.dataset.depth || 0);
      const p = g.dataset.parent; if (p) {{ (kids[p] = kids[p] || []).push(id); parentOf[id] = p; }}
      const r = g.querySelector('rect');
      ox[id] = +r.getAttribute('x'); oy[id] = +r.getAttribute('y');
    }});
    const rootId = nodes.find(g => !g.dataset.parent).dataset.id;
    const od = {{}}; edges.forEach(e => {{ od[e.dataset.child] = e.getAttribute('d'); }});
    const origW = +svg.getAttribute('width'), origH = +svg.getAttribute('height');
    const collapsed = new Set();
    let scale = 1.0, baseW = origW, baseH = origH;
    function desc(id) {{ let out = []; (kids[id] || []).forEach(c => {{ out.push(c); out = out.concat(desc(c)); }}); return out; }}
    const DIR = '{direction}';
    function layout() {{
      const vis = new Set(nodes.filter(g => !g.classList.contains('c-hidden')).map(g => g.dataset.id));
      const pos = {{}}; let slot = 0;
      function place(id) {{
        const vkids = (kids[id] || []).filter(c => vis.has(c));
        let s;
        if (!vkids.length) {{ s = slot * LINE; slot++; }}
        else {{ const ss = vkids.map(place); s = (ss[0] + ss[ss.length - 1]) / 2; }}
        if (DIR === 'lr') pos[id] = {{ x: 30 + depth[id] * COL, y: s }};
        else pos[id] = {{ x: s, y: 30 + depth[id] * LINE }};
        return s;
      }}
      place(rootId);
      return pos;
    }}
    function setScale(s) {{
      scale = Math.max(0.15, Math.min(2.0, s));
      svg.style.maxWidth = 'none';
      svg.style.width = (baseW * scale) + 'px';
      svg.style.height = 'auto';
    }}
    function refit(pos) {{
      const ids = Object.keys(pos);
      if (!ids.length) return;
      let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
      ids.forEach(id => {{ minX = Math.min(minX, pos[id].x); minY = Math.min(minY, pos[id].y); maxX = Math.max(maxX, pos[id].x + BOX_W); maxY = Math.max(maxY, pos[id].y + BOX_H); }});
      baseW = maxX - minX + 2 * PAD; baseH = maxY - minY + 2 * PAD;
      svg.setAttribute('viewBox', (minX - PAD) + ' ' + (minY - PAD) + ' ' + baseW + ' ' + baseH);
      svg.setAttribute('width', baseW); svg.setAttribute('height', baseH);
      svg.style.maxWidth = 'none'; svg.style.width = (baseW * scale) + 'px'; svg.style.height = 'auto';
    }}
    function apply() {{
      if (!collapsed.size) {{
        nodes.forEach(g => {{ g.classList.remove('c-hidden'); g.setAttribute('transform', 'translate(0,0)');
          const t = g.querySelector('text.cbadge'); if (t) t.textContent = ''; }});
        edges.forEach(e => {{ e.classList.remove('c-hidden'); if (od[e.dataset.child]) e.setAttribute('d', od[e.dataset.child]); }});
        baseW = origW; baseH = origH;
        svg.setAttribute('viewBox', '0 0 ' + origW + ' ' + origH);
        svg.setAttribute('width', origW); svg.setAttribute('height', origH);
        svg.style.maxWidth = 'none'; svg.style.width = (origW * scale) + 'px'; svg.style.height = 'auto';
        return;
      }}
      const hidden = new Set();
      collapsed.forEach(id => desc(id).forEach(d => hidden.add(d)));
      nodes.forEach(g => {{
        const id = g.dataset.id;
        g.classList.toggle('c-hidden', hidden.has(id));
        let t = g.querySelector('text.cbadge');
        if (!t) {{
          t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t.setAttribute('class', 'cbadge'); t.setAttribute('font-size', '11');
          t.setAttribute('font-weight', '700'); t.setAttribute('fill', '#1d4ed8');
          t.setAttribute('text-anchor', 'end');
          g.appendChild(t);
        }}
        t.setAttribute('x', (ox[id] + BOX_W - 8)); t.setAttribute('y', (oy[id] + 18));
        t.textContent = collapsed.has(id) ? ('+' + desc(id).length) : '';
      }});
      const pos = layout();
      nodes.forEach(g => {{
        const id = g.dataset.id;
        if (!pos[id]) return;
        g.setAttribute('transform', 'translate(' + (pos[id].x - ox[id]) + ',' + (pos[id].y - oy[id]) + ')');
      }});
      edges.forEach(e => {{
        const ch = e.dataset.child, pa = parentOf[ch];
        if (!pos[ch] || !pos[pa]) {{ e.classList.add('c-hidden'); return; }}
        e.classList.remove('c-hidden');
        if (DIR === 'lr') {{
          const px = pos[pa].x + BOX_W, py = pos[pa].y + BOX_H / 2;
          const tx = pos[ch].x, ty = pos[ch].y + BOX_H / 2, mid = (px + tx) / 2;
          e.setAttribute('d', 'M' + px + ',' + py + ' C' + mid + ',' + py + ' ' + mid + ',' + ty + ' ' + tx + ',' + ty);
        }} else {{
          const px = pos[pa].x + BOX_W / 2, py = pos[pa].y + BOX_H;
          const tx = pos[ch].x + BOX_W / 2, ty = pos[ch].y, mid = (py + ty) / 2;
          e.setAttribute('d', 'M' + px + ',' + py + ' C' + px + ',' + mid + ' ' + tx + ',' + mid + ' ' + tx + ',' + ty);
        }}
      }});
      refit(pos);
    }}
    nodes.forEach(g => {{
      g.style.cursor = (kids[g.dataset.id] || []).length ? 'pointer' : 'default';
      g.addEventListener('click', ev => {{
        ev.stopPropagation();
        const id = g.dataset.id;
        if (!(kids[id] || []).length) return;
        if (collapsed.has(id)) collapsed.delete(id); else collapsed.add(id);
        apply();
      }});
    }});
    document.getElementById('collapseAll').onclick = () => {{
      collapsed.clear();
      nodes.forEach(g => {{ const id = g.dataset.id; if ((kids[id] || []).length && depth[id] >= 1) collapsed.add(id); }});
      apply();
    }};
    document.getElementById('expandAll').onclick = () => {{ collapsed.clear(); apply(); }};
    document.getElementById('zoomIn').onclick = () => setScale(scale * 1.2);
    document.getElementById('zoomOut').onclick = () => setScale(scale / 1.2);
    document.getElementById('zoomFit').onclick = () => {{ const w = svg.parentElement.clientWidth - 24; setScale(w / baseW); }};
    const leaves = nodes.filter(g => !(kids[g.dataset.id] || []).length).length;
    if (leaves > 30) {{ document.getElementById('collapseAll').click(); }}
    apply();
    if (leaves > 30) document.getElementById('zoomFit').click();
  </script>
</body>
</html>
"""
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(doc, encoding="utf-8")
    return doc
