"""Fishbone (Ishikawa / 6M) diagram and starter templates.

- fishbone_svg(tree): 6M fishbone with per-leaf cards (status dot, id, claim, P)
  and hover tooltips (rationale / falsification / cost / tags)
- fishbone_template(effect, project): a tree.yaml skeleton with the 6M gates
  (man / machine / material / method / measurement / environment) + OUT

Usage (CLI):
    exptree fishbone projects/<case>/tree.yaml --out projects/<case>/reports/fishbone.html
    exptree template --type fishbone --effect "冬場の粘度上昇" --out projects/<case>/tree.yaml
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .tree import Tree

__all__ = ["SIX_M_JA", "fishbone_svg", "render_fishbone_html", "fishbone_template", "group_leaves"]

SIX_M_JA = {
    "man": "人  Man",
    "machine": "設備  Machine",
    "material": "原料  Material",
    "method": "方法  Method",
    "measurement": "測定  Measurement",
    "environment": "環境  Environment",
}
_ORDER = list(SIX_M_JA)
_CAT_COLOR = {
    "man": "#7c3aed", "machine": "#ea580c", "material": "#16a34a",
    "method": "#2563eb", "measurement": "#0891b2", "environment": "#a16207",
    "other": "#64748b",
}
_STATUS_COLOR = {
    "open": "#94a3b8", "supported": "#16a34a", "refuted": "#dc2626",
    "inconclusive": "#d97706", "pruned": "#cbd5e1",
}
_STATUS_GLYPH = {"supported": "✓", "refuted": "✗", "inconclusive": "?", "pruned": "–", "open": ""}
_STATUS_JA = {"open": "未解決", "supported": "支持", "refuted": "反証", "inconclusive": "保留", "pruned": "剪定"}


def group_leaves(tree: Tree) -> dict[str, list[str]]:
    """Group leaf node ids by their first 6M tag ('other' if none)."""
    groups: dict[str, list[str]] = {k: [] for k in _ORDER}
    groups["other"] = []
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if not n.is_leaf or n.outside:
            continue
        cat = next((t for t in n.tags if t in SIX_M_JA), "other")
        groups[cat].append(nid)
    return groups


def group_subtrees(tree: Tree) -> dict[str, list[tuple[str, str, list[str]]]]:
    """{category: [(gate_id, gate_claim, [leaf ids]), ...]} — keeps the tree hierarchy."""
    out: dict[str, list[tuple[str, str, list[str]]]] = {k: [] for k in _ORDER}
    out["other"] = []
    index: dict[tuple[str, str], int] = {}
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        if not n.is_leaf or n.outside:
            continue
        cat = next((t for t in n.tags if t in SIX_M_JA), "other")
        par = tree.nodes.get(n.parent) if n.parent else None
        if par is not None and not par.is_leaf and par.id != tree.root_id:
            gid, gclaim = par.id, par.claim
        else:
            gid, gclaim = "", ""
        key = (cat, gid)
        if key not in index:
            index[key] = len(out[cat])
            out[cat].append((gid, gclaim, []))
        out[cat][index[key]][2].append(nid)
    return out


def _wrap(text: str, width: int, max_lines: int) -> list[str]:
    """Wrap at spaces when the text has them, otherwise hard-wrap by characters."""
    lines: list[str] = []
    if " " in text:
        cur = ""
        for w in text.split(" "):
            if not cur:
                cur = w
            elif len(cur) + 1 + len(w) <= width:
                cur += " " + w
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        out: list[str] = []
        for ln in lines:
            while len(ln) > width:
                out.append(ln[:width])
                ln = ln[width:]
            out.append(ln)
        lines = out
    else:
        cur = ""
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


def _card_svg(tree: Tree, nid: str, x: float, y: float, w: float = 268.0) -> list[str]:
    n = tree.nodes[nid]
    p = tree.prob(nid)
    col = _STATUS_COLOR.get(n.status, "#94a3b8")
    glyph = _STATUS_GLYPH.get(n.status, "")
    tip = (f"{nid}: {n.claim}\nP={p:.2f} ({n.status})\n"
           + (f"根拠: {n.rationale}\n" if n.rationale else "")
           + (f"反証: {n.falsification}\n" if n.falsification else "")
           + (f"文献: {', '.join(n.literature)}\n" if n.literature else "")
           + (f"関係: {n.relation}\n" if n.relation else "")
           + f"コスト: {n.cost.weighted(tree.cost_unit):g}  タグ: {','.join(n.tags) or '-'}")
    claim = _wrap(n.claim, 24, 1)[0]
    label = (glyph + " " if glyph else "") + nid
    return [
        f'<g><title>{html.escape(tip)}</title>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="30" rx="7" fill="#f8fafc" stroke="#e2e8f0"/>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="4" height="30" rx="2" fill="{col}"/>',
        f'<text x="{x + 12:.1f}" y="{y + 13:.1f}" font-size="11" font-weight="700" fill="#0f172a">'
        f'{html.escape(label[:16])}</text>',
        f'<text x="{x + w - 8:.1f}" y="{y + 13:.1f}" font-size="10.5" fill="#64748b" text-anchor="end">'
        f'P={p:.2f}</text>',
        f'<text x="{x + 12:.1f}" y="{y + 25:.1f}" font-size="10" fill="#475569">{html.escape(claim)}</text>',
        "</g>",
    ]


def fishbone_svg(tree: Tree, *, title: str | None = None) -> str:
    W, H = 1620, 1120
    spine_y = 560
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'style="max-width:100%;height:auto" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
    ]
    name = title or tree.name or "Fishbone"
    parts.append(f'<text x="32" y="40" font-size="20" font-weight="700" fill="#0f172a">{html.escape(name)}</text>')
    parts.append('<text x="32" y="62" font-size="12" fill="#64748b">6M フィッシュボーン — 葉の色=状態、P=確率、カードにホバーで根拠・反証・コスト</text>')

    # spine + arrow
    parts.append(f'<line x1="30" y1="{spine_y}" x2="1160" y2="{spine_y}" stroke="#334155" stroke-width="3.2"/>')
    parts.append(f'<path d="M1160,{spine_y} L1194,{spine_y - 14} L1194,{spine_y + 14} Z" fill="#334155"/>')

    # ---- head (goal)
    goal = tree.goal or {}
    effect = goal.get("claim") or name
    kpi = goal.get("kpi") or ""
    hx, hy, hw, hh = 1190, 390, 400, 340
    parts.append(f'<rect x="{hx}" y="{hy}" width="{hw}" height="{hh}" rx="16" fill="#fff1f2" stroke="#e11d48" stroke-width="2.4"/>')
    parts.append(f'<path d="M{hx},{hy + 16} q0,-16 16,-16 h{hw - 32} q16,0 16,16 v22 h-{hw} z" fill="#e11d48"/>')
    parts.append(f'<text x="{hx + 18}" y="{hy + 27}" font-size="13" font-weight="700" fill="#ffffff">問題（ゴール）</text>')
    yy = hy + 62
    for line in _wrap(effect, 28, 4):
        parts.append(f'<text x="{hx + 18}" y="{yy}" font-size="14" font-weight="700" fill="#881337">{html.escape(line)}</text>')
        yy += 21
    yy += 4
    for line in _wrap(f"KPI: {kpi}", 33, 2) if kpi else []:
        parts.append(f'<text x="{hx + 18}" y="{yy}" font-size="11" fill="#9f1239">{html.escape(line)}</text>')
        yy += 17
    yy += 12
    parts.append(f'<text x="{hx + 18}" y="{yy}" font-size="13" fill="#334155">root P = '
                 f'<tspan font-weight="700" font-size="15">{tree.root_prob():.3f}</tspan></text>')
    yy += 24
    parts.append(f'<text x="{hx + 18}" y="{yy}" font-size="12" fill="#334155">ツリー外 P = {tree.outside_probability():.2f}　'
                 f'葉 {sum(1 for n in tree.iter_nodes() if n.is_leaf and not n.outside)} 件</text>')

    # ---- bones
    groups = group_subtrees(tree)
    cats = _ORDER + (["other"] if groups.get("other") else [])
    n_top = (len(cats) + 1) // 2
    top, bottom = cats[:n_top], cats[n_top:]
    xs_top = [360 + i * 300 for i in range(len(top))]
    xs_bot = [360 + i * 300 for i in range(len(bottom))]
    for bx, cat in zip(xs_top, top):
        parts += _bone(tree, bx, spine_y, 170, -1, cat, groups.get(cat, []))
    for bx, cat in zip(xs_bot, bottom):
        parts += _bone(tree, bx, spine_y, 950, +1, cat, groups.get(cat, []))

    # legend
    lx, ly = 32, H - 30
    for st, col in _STATUS_COLOR.items():
        parts.append(f'<circle cx="{lx}" cy="{ly - 4}" r="5" fill="{col}"/>')
        parts.append(f'<text x="{lx + 10}" y="{ly}" font-size="11" fill="#475569">{st} ({_STATUS_JA[st]})</text>')
        lx += 150
    parts.append("</svg>")
    return "\n".join(parts)


def _bone(tree: Tree, bx: int, spine_y: int, tip_y: int, direction: int, cat: str,
          groups: list[tuple[str, str, list[str]]]) -> list[str]:
    tip_x = bx - 200
    col = _CAT_COLOR.get(cat, "#64748b")
    label = SIX_M_JA.get(cat, "その他")
    card_x = tip_x - 10
    card_w = 268.0
    total = sum(len(g[2]) for g in groups)
    out = [f'<line x1="{bx}" y1="{spine_y}" x2="{tip_x + 70}" y2="{tip_y}" stroke="{col}" stroke-width="2.4" opacity="0.6"/>']
    if direction < 0:
        head_y = tip_y - 74
        card_y0, step = tip_y - 38, 44
    else:
        head_y = tip_y + 46
        card_y0, step = tip_y + 12, -44
    out.append(f'<rect x="{card_x}" y="{head_y}" width="{card_w}" height="30" rx="8" fill="{col}"/>')
    out.append(f'<text x="{card_x + card_w / 2}" y="{head_y + 20}" font-size="12.5" font-weight="700" fill="#ffffff" '
               f'text-anchor="middle">{html.escape(label)} ({total})</text>')
    if not groups:
        out.append(f'<text x="{card_x + 4}" y="{card_y0 + 18}" font-size="11" fill="#94a3b8">（仮説なし）</text>')
        return out
    # flatten: sub-gate headers + leaf cards, capped
    rows: list[tuple[str, Any]] = []
    for gid, gclaim, leaves in groups:
        if gid:
            rows.append(("gate", (gid, gclaim)))
        for nid in leaves:
            rows.append(("leaf", nid))
    for i, (kind, payload) in enumerate(rows[:8]):
        y = card_y0 + i * step
        if kind == "gate":
            gid, gclaim = payload
            out.append(f'<text x="{card_x + 4}" y="{y + 16}" font-size="11" font-weight="700" fill="{col}">'
                       f'▸ {html.escape(_wrap(gclaim, 22, 1)[0])}</text>')
        else:
            out += _card_svg(tree, payload, card_x + 10, y, card_w - 10)
    if len(rows) > 8:
        y = card_y0 + 8 * step + (14 if step > 0 else 20)
        out.append(f'<text x="{card_x + 4}" y="{y}" font-size="11" fill="#64748b">… 他 {len(rows) - 8} 行</text>')
    return out


def render_fishbone_html(tree: Tree, *, title: str | None = None, out: str | None = None) -> str:
    svg = fishbone_svg(tree, title=title)
    doc = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title or tree.name or "Fishbone")}</title>
<style>body{{margin:0;padding:20px;font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif;background:#fff;color:#0f172a}}
.panel{{border:1px solid #e2e8f0;border-radius:14px;padding:8px;overflow:auto}}</style></head>
<body><div class="panel">{svg}</div></body></html>"""
    if out:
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
        for k in range(1, 4):
            nodes.append({"id": f"H_{cat}_{k}", "parent": gid, "kind": "claim",
                          "claim": f"（{SIX_M_JA[cat]}の仮説 {k}）",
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


def fastest_template(effect: str, project: str = "fastest") -> dict[str, Any]:
    """Tree that carries the fastest-solving procedure (docs/34, 35).

    G0 = AND( PRE , CAUSE , FIX )
      PRE   = AND( 測定系, 記録突合(全単位操作), ヒアリング(暗黙手順), 二分対照 )
      CAUSE = OR( 6M gates + OUT )
      FIX   = OR( 工程条件の試作, 材料・処方, 環境・保管, OUT )
    """
    nodes: list[dict[str, Any]] = [
        {"id": "G0", "kind": "question", "logic": "AND", "claim": effect},
        {"id": "PRE", "parent": "G0", "kind": "question", "logic": "AND", "claim": "前提: 評価系と事実関係が固まっている"},
        {"id": "P_meas", "parent": "PRE", "kind": "claim", "claim": "評価系（測定法・前処理・再現性）が妥当である",
         "rationale": "誤った評価系の上で実験すると全部無駄になる", "falsification": "同一試料の再測定差が 5% を超えるなら反証",
         "prior": 0.8, "cost": {"runs": 1}, "tags": ["measurement"]},
        {"id": "P_record", "parent": "PRE", "kind": "claim", "claim": "記録突合（全単位操作 × 設定/実測/仕様/暗黙手順）で差分が洗い出せた",
         "rationale": "部分スキャンは見落としを生む（wpu は給水工程だけ見て鎖延長を見落とした）",
         "falsification": "未スキャンの単位操作が1つでも残るなら反証", "prior": 0.7, "cost": {"runs": 2}, "tags": ["man", "method"]},
        {"id": "P_hear", "parent": "PRE", "kind": "claim", "claim": "ヒアリングで記録に載らない暗黙手順の変化を確認した",
         "rationale": "手動25–40分→自動12分のような変化は書類に出ない", "falsification": "旧担当者に聞いていないなら反証",
         "prior": 0.6, "cost": {"runs": 1}, "tags": ["man"]},
        {"id": "P_split", "parent": "PRE", "kind": "claim", "claim": "二分する対照実験（材料か工程か）を1本で決めた",
         "rationale": "旧/新のロット差し替え試作1本で探索範囲が半分になる（film-haze は #21 まで遅れた）",
         "falsification": "両アームの差が 10% 未満なら反証", "prior": 0.7, "cost": {"runs": 3}, "tags": ["material", "method"]},
        {"id": "CAUSE", "parent": "G0", "kind": "question", "logic": "OR", "claim": "原因が特定できた"},
        {"id": "FIX", "parent": "G0", "kind": "question", "logic": "OR", "claim": "効く対策が確立できた"},
        {"id": "F_proc", "parent": "FIX", "kind": "claim", "claim": "工程条件を振る試作（添加時間・温度・速度など）で対策が決まる",
         "rationale": "分析より先に条件を振る試作（分析は機構の確認）", "falsification": "最良条件でも目標の 90% に届かないなら反証",
         "prior": 0.4, "cost": {"runs": 3}, "tags": ["method"]},
        {"id": "F_mat", "parent": "FIX", "kind": "claim", "claim": "材料・処方の変更で対策が決まる",
         "rationale": "", "falsification": "最良処方でも目標の 90% に届かないなら反証", "prior": 0.3, "cost": {"runs": 3}, "tags": ["material"]},
        {"id": "F_env", "parent": "FIX", "kind": "claim", "claim": "環境・保管・包装の変更で対策が決まる",
         "rationale": "", "falsification": "最良条件でも目標の 90% に届かないなら反証", "prior": 0.2, "cost": {"runs": 3}, "tags": ["environment"]},
        {"id": "OUT_FIX", "parent": "FIX", "kind": "question", "outside": True, "claim": "上記以外の対策（別カテゴリで追加）",
         "prior": 0.1, "cost": {"runs": 10}, "tags": ["outside"]},
    ]
    for cat in _ORDER:
        gid = f"G_{cat}"
        nodes.append({"id": gid, "parent": "CAUSE", "kind": "question", "logic": "OR",
                      "claim": SIX_M_JA[cat], "tags": [cat]})
        for k in range(1, 3):
            nodes.append({"id": f"H_{cat}_{k}", "parent": gid, "kind": "claim",
                          "claim": f"（{SIX_M_JA[cat]}の仮説 {k}）",
                          "rationale": "", "falsification": "",
                          "prior": 0.2, "cost": {"runs": 2}, "tags": [cat]})
        nodes.append({"id": f"OUT_{cat}", "parent": gid, "kind": "question", "outside": True,
                      "claim": f"（{SIX_M_JA[cat]}の想定外）", "prior": 0.1,
                      "cost": {"runs": 5}, "tags": ["outside"]})
    return {
        "project": project,
        "goal": {"id": "G0", "claim": effect, "kpi": "", "voi_value_units_per_nat": 30},
        "cost_unit": {"runs": 1},
        "leak": 0.0,
        "threshold_hi": 0.95,
        "threshold_lo": 0.05,
        "nodes": nodes,
    }


def split_templates(effect: str, project: str = "split") -> dict[str, dict[str, Any]]:
    """Two trees: cause (原因追求) and fix (対策). Actions are merged by prioritize across both.

    cause: G0 = AND( PRE , CAUSE )   PRE = AND(4 procedure leaves) , CAUSE = OR(6M + OUT)
    fix  : F0 = OR( F_proc , F_mat , F_env , OUT_FIX )
    """
    full = fastest_template(effect, project=project)
    nodes = full["nodes"]
    by_id = {n["id"]: n for n in nodes}

    cause_nodes = [dict(n) for n in nodes if n["id"] in
                   {"G0", "PRE", "P_meas", "P_record", "P_hear", "P_split", "CAUSE", "FIX", "F_proc", "F_mat", "F_env", "OUT_FIX"}]
    # drop FIX branch from the cause tree
    cause_nodes = [n for n in cause_nodes if n["id"] not in {"FIX", "F_proc", "F_mat", "F_env", "OUT_FIX"}]
    # 6M gates + their children
    for n in nodes:
        if n["id"].startswith("G_") or n["id"].startswith("H_") or n["id"].startswith("OUT_"):
            if n["id"].startswith("OUT_FIX"):
                continue
            cause_nodes.append(dict(n))

    cause = {
        "project": f"{project}-cause",
        "goal": {"id": "G0", "claim": effect, "kpi": "", "voi_value_units_per_nat": 30},
        "cost_unit": full["cost_unit"], "leak": 0.0, "threshold_hi": 0.95, "threshold_lo": 0.05,
        "nodes": cause_nodes,
    }

    fix_nodes = [
        {"id": "F0", "kind": "question", "logic": "OR", "claim": f"対策: {effect}"},
        dict(by_id["F_proc"], parent="F0"),
        dict(by_id["F_mat"], parent="F0"),
        dict(by_id["F_env"], parent="F0"),
        dict(by_id["OUT_FIX"], parent="F0"),
    ]
    fix = {
        "project": f"{project}-fix",
        "goal": {"id": "F0", "claim": f"対策: {effect}", "kpi": "", "voi_value_units_per_nat": 30},
        "cost_unit": full["cost_unit"], "leak": 0.0, "threshold_hi": 0.95, "threshold_lo": 0.05,
        "nodes": fix_nodes,
    }
    return {"cause": cause, "fix": fix}
