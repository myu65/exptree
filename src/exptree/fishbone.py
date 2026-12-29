"""Fishbone (Ishikawa / 6M) diagram and starter templates.

- fishbone_svg(tree): draw the 6M fishbone from the tree's tagged leaves
- fishbone_template(effect, project): a tree.yaml skeleton with the 6M gates
  (man / machine / material / method / measurement / environment) + OUT

Usage (CLI):
    exptree fishbone projects/<case>/tree.yaml --out projects/<case>/reports/fishbone.html
    exptree template --type fishbone --effect "冬場の粘度上昇" --out projects/<case>/tree.yaml
"""
from __future__ import annotations

import html
from typing import Any

from .tree import Tree

__all__ = ["SIX_M_JA", "fishbone_svg", "render_fishbone_html", "fishbone_template", "group_leaves"]

SIX_M_JA = {
    "man": "人 (Man)",
    "machine": "設備 (Machine)",
    "material": "原料 (Material)",
    "method": "方法 (Method)",
    "measurement": "測定 (Measurement)",
    "environment": "環境 (Environment)",
}
_ORDER = list(SIX_M_JA)


def group_leaves(tree: Tree) -> dict[str, list[str]]:
    """Group leaf claims by their first 6M tag ('other' if none)."""
    groups: dict[str, list[str]] = {k: [] for k in _ORDER}
    groups["other"] = []
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if not n.is_leaf or n.outside:
            continue
        cat = next((t for t in n.tags if t in SIX_M_JA), "other")
        groups[cat].append(f"{nid}: {n.claim}")
    return groups


def fishbone_svg(tree: Tree, *, title: str | None = None) -> str:
    W, H = 1240, 780
    spine_y = 390
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'style="max-width:100%;height:auto" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
    ]
    effect = (tree.goal or {}).get("claim") or (title or tree.name or "Effect")
    # spine + head
    parts.append(f'<line x1="30" y1="{spine_y}" x2="930" y2="{spine_y}" stroke="#334155" stroke-width="3"/>')
    parts.append('<path d="M930,390 L960,370 L960,410 Z" fill="#334155"/>')
    parts.append('<rect x="960" y="340" width="260" height="100" rx="12" fill="#fee2e2" stroke="#dc2626" stroke-width="2"/>')
    for i, line in enumerate(_wrap(effect, 16, 3)):
        parts.append(f'<text x="1090" y="{372 + i * 18}" font-size="13" fill="#7f1d1d" text-anchor="middle" '
                     f'font-weight="700">{html.escape(line)}</text>')

    groups = group_leaves(tree)
    cats = _ORDER + (["other"] if groups.get("other") else [])
    top = cats[: (len(cats) + 1) // 2]
    bottom = cats[(len(cats) + 1) // 2:]
    for i, cat in enumerate(top):
        bx = 180 + i * 300
        parts += _bone(bx, spine_y, 170, -1, SIX_M_JA.get(cat, "その他"), groups.get(cat, []), parts_len=None)
    for i, cat in enumerate(bottom):
        bx = 300 + i * 300
        parts += _bone(bx, spine_y, 620, +1, SIX_M_JA.get(cat, "その他"), groups.get(cat, []), parts_len=None)
    parts.append("</svg>")
    return "\n".join(parts)


def _wrap(text: str, width: int, max_lines: int) -> list[str]:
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


def _bone(bx: int, spine_y: int, tip_y: int, direction: int, label: str, leaves: list[str],
          parts_len: Any = None) -> list[str]:
    tip_x = bx - 110
    out = [f'<line x1="{bx}" y1="{spine_y}" x2="{tip_x}" y2="{tip_y}" stroke="#64748b" stroke-width="2.2"/>']
    if direction < 0:  # top bone: label above the tip, leaves go upward
        out.append(f'<text x="{tip_x - 6}" y="{tip_y - 10}" font-size="14" font-weight="700" fill="#0f172a" '
                   f'text-anchor="start">{html.escape(label)}</text>')
        y0, step = tip_y - 28, -16
    else:              # bottom bone: label below the tip, leaves go downward
        out.append(f'<text x="{tip_x - 6}" y="{tip_y + 20}" font-size="14" font-weight="700" fill="#0f172a" '
                   f'text-anchor="start">{html.escape(label)}</text>')
        y0, step = tip_y + 38, 16
    if not leaves:
        out.append(f'<text x="{tip_x - 6}" y="{y0}" font-size="11" fill="#94a3b8">（仮説なし）</text>')
        return out
    for i, lf in enumerate(leaves[:4]):
        ty = y0 + i * step
        out.append(f'<text x="{tip_x - 6}" y="{ty}" font-size="11" fill="#334155">{html.escape(lf[:34])}</text>')
    if len(leaves) > 4:
        ty = y0 + 4 * step
        out.append(f'<text x="{tip_x - 6}" y="{ty}" font-size="11" fill="#64748b">… 他 {len(leaves) - 4} 件</text>')
    return out


def render_fishbone_html(tree: Tree, *, title: str | None = None, out: str | None = None) -> str:
    svg = fishbone_svg(tree, title=title)
    doc = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title or tree.name or "Fishbone")}</title>
<style>body{{margin:0;padding:24px;font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif;background:#fff;color:#0f172a}}
h1{{font-size:18px;margin:0 0 12px}}</style></head>
<body><h1>{html.escape(title or tree.name or "Fishbone")}</h1>{svg}</body></html>"""
    if out:
        from pathlib import Path
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(doc, encoding="utf-8")
    return doc


def fishbone_template(effect: str, project: str = "fishbone") -> dict[str, Any]:
    """Tree dict with the 6M gates, one placeholder leaf per category, and OUT."""
    nodes: list[dict[str, Any]] = [
        {"id": "G0", "kind": "question", "logic": "OR", "claim": effect},
    ]
    for cat in _ORDER:
        gid = f"G_{cat}"
        nodes.append({"id": gid, "parent": "G0", "kind": "question", "logic": "OR",
                      "claim": SIX_M_JA[cat], "tags": [cat]})
        nodes.append({"id": f"H_{cat}_1", "parent": gid, "kind": "claim",
                      "claim": f"（{SIX_M_JA[cat]}の仮説を書く）",
                      "rationale": "", "falsification": "",
                      "prior": 0.3, "cost": {"runs": 1}, "tags": [cat]})
    nodes.append({"id": "OUT", "parent": "G0", "kind": "question", "outside": True,
                  "claim": "ツリーに無い原因（別カテゴリで追加）", "prior": 0.1,
                  "cost": {"runs": 10}, "tags": ["outside"]})
    return {
        "project": project,
        "goal": {"id": "G0", "claim": effect, "kpi": "", "voi_value_units_per_nat": 30},
        "cost_unit": {"runs": 1},
        "leak": 0.0,
        "threshold_hi": 0.95,
        "threshold_lo": 0.05,
        "nodes": nodes,
    }
