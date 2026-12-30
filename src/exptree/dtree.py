"""Decision tree: nodes are actions (checks/experiments), edges are outcomes (Yes/No).

Built from a hypothesis tree: three series in order (事実確認 -> 原因確認 -> 対策).
Inside a series the actions are chained in priority order; only decidable actions are used.
- AND series (事実確認): Yes -> next check, No -> "前提が崩れた"
- OR series (原因確認 / 対策): Yes -> 次系列へ, No -> 次の候補
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .tree import Tree

__all__ = ["build", "render_text", "render_html"]

_SERIES = [("事実確認", "PRE", "AND"), ("原因確認", "CAUSE", "OR"), ("対策", "FIX", "OR")]


def _series_of(tree: Tree, nid: str) -> str | None:
    cur = nid
    while True:
        par = tree.nodes[cur].parent
        if not par or par == tree.root_id:
            break
        cur = par
    if cur == "PRE":
        return "PRE"
    if cur == "CAUSE":
        return "CAUSE"
    if cur == "FIX":
        return "FIX"
    if nid.startswith("P_"):
        return "PRE"
    if nid.startswith(("F_", "OUT_FIX")):
        return "FIX"
    if nid.startswith(("G_", "H_", "OUT_")):
        return "CAUSE"
    return None


def _decidable(node) -> bool:
    if node.status not in ("open", "inconclusive"):
        return False
    f = (node.falsification or "").strip()
    if not f or not any(ch.isdigit() for ch in f):
        return False
    return not (node.feasible is not None and float(node.feasible) < 0.2)


_CAT_JA = {"man": "人", "machine": "設備", "material": "原料", "method": "方法",
           "measurement": "測定", "environment": "環境", "outside": "想定外"}


def build(tree: Tree) -> dict[str, Any]:
    """Concept-binary decision tree (shape A).

    - 事実確認: chain of checks (AND)
    - 原因確認 / 対策: split by concept (6M tag) with balanced binary questions, then a short
      chain inside each concept group. Yes = 確定して次の系列へ, No = 次の候補へ.
    """
    rows = {r["node_id"]: r for r in tree.ranking()}
    nodes: dict[str, dict[str, Any]] = {}

    def concl(cid: str, text: str, series: str = "") -> str:
        nodes[cid] = {"id": cid, "kind": "conclusion", "series": series, "text": text}
        return cid

    def _cat(nid: str) -> str:
        n = tree.nodes[nid]
        for t in n.tags:
            if t in _CAT_JA:
                return t
        # fallback: category from an ancestor gate id (G_method, G_machine, ...)
        cur = nid
        while True:
            par = tree.nodes[cur].parent
            if not par:
                break
            for k in ("method", "machine", "man", "material", "measurement", "environment"):
                if par.startswith("G_" + k):
                    return k
            cur = par
        return "other"

    def _ok(nid: str, n) -> bool:
        s_ = _series_of(tree, nid)
        if s_ == "PRE":
            # 事実確認は「聞く・見る」だけで Yes/No が決まるので数値の反証条件を要求しない
            if n.status not in ("open", "inconclusive"):
                return False
            return not (n.feasible is not None and float(n.feasible) < 0.2)
        return _decidable(n)

    per: dict[str, list[str]] = {"PRE": [], "CAUSE": [], "FIX": []}
    for nid, n in tree.nodes.items():
        if not n.is_leaf or not _ok(nid, n):
            continue
        s_ = _series_of(tree, nid)
        if s_ in per:
            per[s_].append(nid)
    _PRE_RANK = {"P_hear": 0, "P_record": 1, "P_meas": 2, "P_split": 3}
    for s_ in per:
        per[s_].sort(key=lambda k: (_PRE_RANK.get(k, 9) if s_ == "PRE" else 0,
                                    float(rows.get(k, {}).get("score", 1e9) or 1e9)))

    def _action(leaf_id: str, series: str, yes: str, no: str, yes_label: str = "Yes", no_label: str = "No") -> str:
        n = tree.nodes[leaf_id]
        aid = f"A_{leaf_id}"
        nodes[aid] = {"id": aid, "kind": "action", "series": series, "leaf": leaf_id,
                      "text": str(n.claim).rstrip("。"), "falsification": n.falsification,
                      "cost": rows.get(leaf_id, {}).get("cost"), "yes": yes, "no": no,
                      "yes_label": yes_label, "no_label": no_label}
        return aid

    done = concl("T_done", "対策が決まった → 完了", "対策")
    out_cause = concl("T_cause_none", "該当なし → 樹外（範囲を広げる）", "原因確認")
    out_fix = concl("T_fix_none", "該当なし → 樹外（別の対策を検討）", "対策")
    broken = concl("T_pre_no", "事実確認の前提が崩れている → 事実を確認し直す（樹外）", "事実確認")

    # --- FIX: concept groups -> balanced binary tree of concept questions
    def group_chain(ids: list[str], series: str, yes_target: str, none_target: str,
                    yes_label: str, none_label: str) -> str:
        prev: str | None = None
        for leaf in reversed(ids):
            prev = _action(leaf, series, yes=yes_target, no=prev or none_target,
                           yes_label=yes_label, no_label=none_label)
        return prev  # type: ignore[return-value]

    # natural branch questions over the 6M categories (MECE: 工程 / 材料 / 環境・評価)
    _CAUSE_Q = {
        "top": "原因は「工程（やり方・設備・人）」側か？",
        "method": "原因は「工程の手順・条件（時間・温度・撹拌）」か？",
        "machine": "原因は「設備（装置・回転数）」か？",
        "material": "原因は「材料（原料・用水）」か？",
        "environment": "原因は「環境（保管・輸送）」か？",
    }
    _FIX_Q = {
        "top": "対策は「工程条件の変更」でいけるか？",
        "material": "対策は「材料・処方の変更」でいけるか？",
    }

    def _gate_node(qid: str, series: str, text: str, yes: str, no: str) -> str:
        nodes[qid] = {"id": qid, "kind": "action", "series": series, "leaf": "",
                      "text": text, "falsification": "", "cost": None,
                      "yes": yes, "no": no, "yes_label": "Yes", "no_label": "No"}
        return qid

    def _chain(ids: list[str], series: str, yes_target: str, none_target: str,
               yes_label: str) -> str:
        prev: str | None = None
        for leaf in reversed(ids):
            prev = _action(leaf, series, yes=yes_target, no=prev or none_target, yes_label=yes_label)
        return prev or none_target

    def cause_tree(groups: dict[str, list[str]], yes_target: str, none_target: str) -> str | None:
        if not groups:
            return None
        m = groups.get("method", []) + groups.get("machine", []) + groups.get("man", [])
        mat = groups.get("material", [])
        env = groups.get("environment", []) + groups.get("measurement", [])
        if not m and not mat and not env:
            return None
        n = [0]

        def q(text: str, yes: str, no: str) -> str:
            n[0] += 1
            return _gate_node(f"Q_c{n[0]}", "原因確認", text, yes, no)

        # 工程 side
        def machine_man() -> str:
            if groups.get("machine") and groups.get("man"):
                return q(_CAUSE_Q["machine"],
                         _chain(groups["machine"], "原因確認", yes_target, none_target, "Yes（原因確定）"),
                         _chain(groups["man"], "原因確認", yes_target, none_target, "Yes（原因確定）"))
            if groups.get("machine"):
                return _chain(groups["machine"], "原因確認", yes_target, none_target, "Yes（原因確定）")
            return _chain(groups.get("man", []), "原因確認", yes_target, none_target, "Yes（原因確定）")

        if m:
            if groups.get("method"):
                mnode = q(_CAUSE_Q["method"],
                          _chain(groups["method"], "原因確認", yes_target, none_target, "Yes（原因確定）"),
                          machine_man())
            else:
                mnode = machine_man()
        else:
            mnode = ""

        # 材料・環境 side
        if env:
            if groups.get("environment"):
                enode = q(_CAUSE_Q["environment"],
                          _chain(groups["environment"], "原因確認", yes_target, none_target, "Yes（原因確定）"),
                          _chain(groups.get("measurement", []), "原因確認", yes_target, none_target, "Yes（原因確定）")
                          if groups.get("measurement") else none_target)
            else:
                enode = _chain(groups.get("measurement", []), "原因確認", yes_target, none_target, "Yes（原因確定）")
        else:
            enode = _chain(groups.get("measurement", []), "原因確認", yes_target, none_target, "Yes（原因確定）") if groups.get("measurement") else ""

        if mat:
            matnode = q(_CAUSE_Q["material"],
                        _chain(mat, "原因確認", yes_target, none_target, "Yes（原因確定）"),
                        enode or none_target)
        else:
            matnode = enode

        if mnode and matnode:
            return q(_CAUSE_Q["top"], mnode, matnode)
        return mnode or matnode or None

    def fix_tree(groups: dict[str, list[str]], yes_target: str, none_target: str) -> str | None:
        if not groups:
            return None
        n = [0]

        def q(text: str, yes: str, no: str) -> str:
            n[0] += 1
            return _gate_node(f"Q_f{n[0]}", "対策", text, yes, no)

        proc = _chain(groups.get("method", []), "対策", yes_target, none_target, "Yes（対策確定）") if groups.get("method") else ""
        mat = _chain(groups.get("material", []), "対策", yes_target, none_target, "Yes（対策確定）") if groups.get("material") else ""
        env = _chain(groups.get("environment", []), "対策", yes_target, none_target, "Yes（対策確定）") if groups.get("environment") else ""
        if mat and env:
            rest = q(_FIX_Q["material"], mat, env)
        else:
            rest = mat or env
        if proc and rest:
            return q(_FIX_Q["top"], proc, rest)
        return proc or rest or None

    _CAT_ORDER = ["method", "machine", "man", "material", "environment", "measurement", "other"]

    def _ordered(ids: list[str]) -> list[str]:
        return sorted(ids, key=lambda k: (_CAT_ORDER.index(_cat(k)) if _cat(k) in _CAT_ORDER else 9,
                                           float(rows.get(k, {}).get("score", 1e9) or 1e9)))

    fix_root = _chain(_ordered(per["FIX"]), "対策", yes_target=done, none_target=out_fix,
                      yes_label="Yes（対策確定）") if per["FIX"] else done

    cause_yes = concl("T_cause_yes", "原因確定 → 対策の枝へ", "原因確認")
    cause_root = _chain(_ordered(per["CAUSE"]), "原因確認", yes_target=cause_yes, none_target=out_cause,
                        yes_label="Yes（原因確定）") if per["CAUSE"] else fix_root

    # --- PRE: chain (AND)
    pre_root: str | None = None
    prev: str | None = None
    for leaf in reversed(per["PRE"]):
        prev = _action(leaf, "事実確認", yes=prev or cause_root, no=broken)
    pre_root = prev

    branches = []
    if pre_root:
        branches.append(("事実確認", pre_root))
    if cause_root:
        branches.append(("原因究明", cause_root))
    if fix_root:
        branches.append(("対策", fix_root))
    nodes["ROOT"] = {"id": "ROOT", "kind": "gate", "series": "", "text": "解決する（3つの枝をすべて通す）",
                     "children": branches}
    return {"project": tree.name, "goal": tree.goal.get("claim", ""), "root": "ROOT", "nodes": nodes}


def _short(text: str, n: int = 26) -> str:
    t = str(text).strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def _order(d: dict[str, Any]) -> list[str]:
    nodes = d["nodes"]
    order: list[str] = []
    seen: set[str] = set()

    def walk(nid: str | None) -> None:
        if not nid or nid in seen:
            return
        seen.add(nid)
        n = nodes[nid]
        if n["kind"] == "gate":
            for _, cid in n.get("children", []):
                walk(cid)
            return
        if n["kind"] != "action":
            return
        order.append(nid)
        walk(n.get("yes"))
        walk(n.get("no"))

    walk(d.get("root"))
    return order


def render_text(d: dict[str, Any]) -> str:
    nodes = d["nodes"]
    order = _order(d)
    num = {nid: i for i, nid in enumerate(order, 1)}
    printed: set[str] = set()
    lines: list[str] = [f"■ {d.get('project', '')}", f"目標: {d.get('goal', '')}", ""]

    def show(nid: str | None, prefix: str, label: str, depth: int) -> None:
        if not nid or depth > 40:
            return
        n = nodes.get(nid)
        if not n:
            return
        if n["kind"] == "conclusion":
            lines.append(f"{prefix}{label}【{n['text']}】")
            return
        if n["kind"] == "gate":
            lines.append(f"{prefix}{label}【{n['text']}】")
            for blabel, cid in n.get("children", []):
                show(cid, prefix + "  ", f"{blabel} → ", depth + 1)
            return
        if nid in printed:
            lines.append(f"{prefix}{label}手順 {num.get(nid, '?')} へ")
            return
        printed.add(nid)
        text = _short(n["text"], 44).rstrip("？?")
        lines.append(f"{prefix}{label}[{n['series']}] {text}？")
        show(n.get("yes"), prefix + "  ", f"{n.get('yes_label', 'Yes')} → ", depth + 1)
        show(n.get("no"), prefix + "  ", f"{n.get('no_label', 'No')} → ", depth + 1)

    show(d.get("root"), "", "", 0)
    return "\n".join(lines)


def render_html(d: dict[str, Any], out: str | Path | None = None, title: str | None = None) -> str:
    """Draw the decision tree as an SVG (top-down), with Yes/No edges."""
    nodes = d["nodes"]
    root = d.get("root")
    if not root:
        doc = "<html><body>空</body></html>"
        if out:
            Path(out).write_text(doc, encoding="utf-8")
        return doc

    # expand shared targets: first visit -> real subtree, later visits -> small "→" chip
    visited: set[str] = set()
    nodes = dict(nodes)

    def _treeify(nid: str) -> str:
        if nid in visited:
            src = nodes[nid]
            cid = f"ref_{len(nodes)}"
            nodes[cid] = {"id": cid, "kind": "conclusion", "series": src.get("series", ""),
                          "text": "→ " + _short(src.get("text", ""), 18)}
            return cid
        visited.add(nid)
        n = dict(nodes[nid])
        nodes[nid] = n
        if n["kind"] == "action":
            for k in ("yes", "no"):
                if n.get(k):
                    n[k] = _treeify(n[k])
        elif n["kind"] == "gate":
            n["children"] = [(lbl, _treeify(cid)) for lbl, cid in n.get("children", [])]
        return nid

    root = _treeify(root)

    BOX_W, BOX_H, GAP_X, GAP_Y, M = 236, 96, 16, 46, 20
    pos: dict[str, tuple[float, float]] = {}
    next_x = [0.0]
    max_depth = [0]

    def dfs(nid: str, depth: int) -> float:
        if nid in pos:
            return pos[nid][0]
        n = nodes[nid]
        max_depth[0] = max(max_depth[0], depth)
        if n["kind"] == "gate":
            kids = [cid for _, cid in n.get("children", [])]
        elif n["kind"] == "action":
            kids = [k for k in (n.get("yes"), n.get("no")) if k]
        else:
            kids = []
        if not kids:
            x = next_x[0]
            next_x[0] += BOX_W + GAP_X
        else:
            xs = [dfs(k, depth + 1) for k in kids]
            x = (min(xs) + max(xs)) / 2
        pos[nid] = (x, depth * (BOX_H + GAP_Y) + M)
        return x

    dfs(root, 0)
    W = next_x[0] + M
    H = (max_depth[0] + 1) * (BOX_H + GAP_Y) + M
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
             f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">']
    for nid, n in nodes.items():
        if nid not in pos:
            continue
        x, y = pos[nid]
        if n["kind"] == "gate":
            for lbl, cid in n.get("children", []):
                if cid not in pos:
                    continue
                cx, cy = x + BOX_W / 2, y + BOX_H
                tx, ty = pos[cid][0] + BOX_W / 2, pos[cid][1]
                mid = (cy + ty) / 2
                parts.append(f'<path d="M{cx:.0f},{cy:.0f} C{cx:.0f},{mid:.0f} {tx:.0f},{mid:.0f} {tx:.0f},{ty:.0f}" '
                             f'fill="none" stroke="#64748b" stroke-width="1.6" opacity="0.9"/>')
                parts.append(f'<text x="{(cx + tx) / 2:.0f}" y="{mid - 4:.0f}" font-size="10" fill="#334155" '
                             f'font-weight="700" text-anchor="middle">{html.escape(str(lbl))}</text>')
            continue
        if n["kind"] != "action":
            continue
        for key, color, default in (("yes", "#16a34a", "Yes"), ("no", "#dc2626", "No")):
            ch = n.get(key)
            if not ch or ch not in pos:
                continue
            cx, cy = x + BOX_W / 2, y + BOX_H
            tx, ty = pos[ch][0] + BOX_W / 2, pos[ch][1]
            mid = (cy + ty) / 2
            parts.append(f'<path d="M{cx:.0f},{cy:.0f} C{cx:.0f},{mid:.0f} {tx:.0f},{mid:.0f} {tx:.0f},{ty:.0f}" '
                         f'fill="none" stroke="{color}" stroke-width="1.6" opacity="0.85"/>')
            label = str(n.get(key + "_label", default)).split("（")[0]
            parts.append(f'<text x="{(cx + tx) / 2:.0f}" y="{mid - 4:.0f}" font-size="10" fill="{color}" '
                         f'font-weight="700" text-anchor="middle">{html.escape(label)}</text>')
    for nid, n in nodes.items():
        if nid not in pos:
            continue
        x, y = pos[nid]
        if n["kind"] == "conclusion":
            parts.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="8" fill="#fef3c7" stroke="#d97706"/>')
            for i, line in enumerate(_wrap("【結論】" + n["text"], 25, 4)):
                parts.append(f'<text x="{x + 8:.0f}" y="{y + 20 + i * 15:.0f}" font-size="10.5" fill="#78350f">{html.escape(line)}</text>')
            continue
        if n["kind"] == "gate":
            parts.append(f'<rect id="rootbox" x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="8" fill="#e2e8f0" stroke="#334155" stroke-width="1.6"/>')
            for i, line in enumerate(_wrap(n["text"], 25, 3)):
                parts.append(f'<text x="{x + 8:.0f}" y="{y + 24 + i * 15:.0f}" font-size="11.5" font-weight="700" fill="#0f172a">{html.escape(line)}</text>')
            continue
        fill = {"事実確認": "#eff6ff", "原因確認": "#f0fdf4", "対策": "#faf5ff"}.get(n["series"], "#f8fafc")
        stroke = {"事実確認": "#2563eb", "原因確認": "#16a34a", "対策": "#9333ea"}.get(n["series"], "#64748b")
        rid = ' id="rootbox"' if nid == root else ''
        parts.append(f'<rect{rid} x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
        tag = n["series"] + (f" / {n['leaf']}" if n.get("leaf") else " / 系統")
        parts.append(f'<text x="{x + 8:.0f}" y="{y + 14:.0f}" font-size="9" fill="{stroke}" font-weight="700">{html.escape(tag)}</text>')
        for i, line in enumerate(_wrap(str(n["text"]).rstrip("？?") + "？", 25, 4)):
            parts.append(f'<text x="{x + 8:.0f}" y="{y + 30 + i * 14:.0f}" font-size="10.5" fill="#0f172a">{html.escape(line)}</text>')
    parts.append("</svg>")
    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or d.get('project', 'dtree'))}</title>
<style>
 body {{ font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif; margin:18px; background:#f8fafc; color:#0f172a; }}
 h1 {{ font-size:18px; margin:0 0 2px; }} .goal {{ color:#475569; font-size:13px; margin-bottom:8px; }}
 .legend {{ font-size:11px; color:#64748b; margin-bottom:8px; }}
 .wrap {{ overflow:auto; background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:6px; }}
 .wrap svg {{ max-width:none; }}
 .controls {{ margin-bottom:6px; display:flex; gap:6px; }}
 .controls button {{ font-size:12px; padding:2px 8px; border:1px solid #cbd5e1; background:#fff; border-radius:6px; cursor:pointer; }}
</style></head><body>
<h1>{html.escape(title or d.get('project', 'dtree'))}</h1>
<div class="goal">{html.escape(str(d.get('goal', '')))}</div>
<div class="legend">■ 事実確認（青）／原因確認（緑）／対策（紫）／結論（黄） ・ 緑の枝 = Yes、赤の枝 = No</div>
<div class="controls"><button id="zin">＋</button><button id="zout">−</button><button id="zfit">幅に合わせる</button><button id="zroot">先頭へ</button></div>
<div class="wrap">{''.join(parts)}</div>
<script>
 (function() {{
   const wrap = document.querySelector('.wrap');
   const svg = wrap.querySelector('svg');
   const baseW = parseFloat(svg.getAttribute('width')), baseH = parseFloat(svg.getAttribute('height'));
   let scale = 1;
   function apply() {{ svg.style.width = (baseW * scale) + 'px'; svg.style.height = 'auto'; }}
   document.getElementById('zin').onclick = () => {{ scale = Math.min(2, scale * 1.2); apply(); }};
   document.getElementById('zout').onclick = () => {{ scale = Math.max(0.15, scale / 1.2); apply(); }};
   document.getElementById('zfit').onclick = () => {{ scale = (wrap.clientWidth - 20) / baseW; apply(); }};
   document.getElementById('zroot').onclick = () => {{ const r = document.getElementById('rootbox'); wrap.scrollLeft = Math.max(0, r.x.baseVal.value - 120); wrap.scrollTop = 0; }};
   const r = document.getElementById('rootbox');
   if (r) wrap.scrollLeft = Math.max(0, r.x.baseVal.value - 120);
 }})();
</script>
</body></html>"""
    if out:
        Path(out).write_text(doc, encoding="utf-8")
    return doc


def _wrap(text: str, width: int = 20, max_lines: int = 2) -> list[str]:
    t = str(text)
    lines = [t[i:i + width] for i in range(0, len(t), width)]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: width - 1] + "…"
    return lines or [""]


def render_split_html(d: dict[str, Any], *, max_depth: int = 1, out: str | Path | None = None,
                      title: str | None = None) -> str:
    """Split the decision tree into many small panels (each panel = root + max_depth levels)."""
    nodes = d["nodes"]
    root = d.get("root")
    if not root:
        doc = "<html><body>空</body></html>"
        if out:
            Path(out).write_text(doc, encoding="utf-8")
        return doc

    def kids_of(n: dict[str, Any]) -> list[tuple[str | None, str]]:
        if n["kind"] == "gate":
            return [(lbl, cid) for lbl, cid in n.get("children", [])]
        if n["kind"] == "action":
            return [("yes", n["yes"]) if n.get("yes") else None, ("no", n["no"]) if n.get("no") else None]
        return []

    panels: list[dict[str, Any]] = []

    def make_panel(root_nid: str, parent_panel: int | None) -> int:
        idx = len(panels)
        panel: dict[str, Any] = {"root": root_nid, "items": {}, "edges": [], "links": {}, "parent": parent_panel}
        panels.append(panel)

        def walk(nid: str, depth: int) -> None:
            n = nodes[nid]
            panel["items"][nid] = depth
            ks = [k for k in kids_of(n) if k]
            if not ks:
                return
            if depth >= max_depth:
                cidx = make_panel(nid, idx)
                panel["links"][nid] = cidx
                return
            for lbl, cid in ks:
                panel["edges"].append((nid, cid, lbl))
                walk(cid, depth + 1)

        walk(root_nid, 0)
        return idx

    make_panel(root, None)

    BOX_W, BOX_H, GAP_X, GAP_Y, M = 210, 60, 12, 34, 14
    blocks: list[str] = []
    for pi, panel in enumerate(panels):
        items = panel["items"]
        pos: dict[str, tuple[float, float]] = {}
        next_x = [0.0]
        maxd = [0]
        edges_by_parent: dict[str, list[tuple[str, str]]] = {}
        for pa, ch, lbl in panel["edges"]:
            edges_by_parent.setdefault(pa, []).append((ch, lbl))

        def dfs(nid: str, dep: int) -> float:
            maxd[0] = max(maxd[0], dep)
            ks = [ch for ch, _ in edges_by_parent.get(nid, [])]
            if not ks:
                x = next_x[0]
                next_x[0] += BOX_W + GAP_X
            else:
                xs = [dfs(c, dep + 1) for c in ks]
                x = (min(xs) + max(xs)) / 2
            pos[nid] = (x, dep * (BOX_H + GAP_Y) + M)
            return x

        dfs(panel["root"], 0)
        W = next_x[0] + M
        H = (maxd[0] + 1) * (BOX_H + GAP_Y) + M
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
                 f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Segoe UI, Hiragino Sans, Yu Gothic, sans-serif">']
        for pa, ch, lbl in panel["edges"]:
            if pa not in pos or ch not in pos:
                continue
            x, y = pos[pa]
            cx, cy = x + BOX_W / 2, y + BOX_H
            tx, ty = pos[ch][0] + BOX_W / 2, pos[ch][1]
            mid = (cy + ty) / 2
            color = "#16a34a" if lbl == "yes" else ("#dc2626" if lbl == "no" else "#64748b")
            parts.append(f'<path d="M{cx:.0f},{cy:.0f} C{cx:.0f},{mid:.0f} {tx:.0f},{mid:.0f} {tx:.0f},{ty:.0f}" '
                         f'fill="none" stroke="{color}" stroke-width="1.5" opacity="0.85"/>')
            if lbl in ("yes", "no"):
                parts.append(f'<text x="{(cx + tx) / 2:.0f}" y="{mid - 3:.0f}" font-size="9.5" fill="{color}" '
                             f'font-weight="700" text-anchor="middle">{lbl}</text>')
        for nid, dep in items.items():
            n = nodes[nid]
            x, y = pos[nid]
            if n["kind"] == "conclusion":
                fill, stroke = "#fef3c7", "#d97706"
            elif n["kind"] == "gate":
                fill, stroke = "#e2e8f0", "#334155"
            else:
                fill, stroke = {"事実確認": ("#eff6ff", "#2563eb"), "原因確認": ("#f0fdf4", "#16a34a"),
                                "対策": ("#faf5ff", "#9333ea")}.get(n["series"], ("#f8fafc", "#64748b"))
            cls = ' class="proot"' if nid == panel["root"] else ""
            parts.append(f'<rect{cls} x="{x:.0f}" y="{y:.0f}" width="{BOX_W}" height="{BOX_H}" rx="7" fill="{fill}" '
                         f'stroke="{stroke}" stroke-width="1.4"/>')
            if nid in panel["links"]:
                parts.append(f'<a href="#panel{panel["links"][nid]}"><text x="{x + BOX_W - 4:.0f}" y="{y + 13:.0f}" '
                             f'font-size="9" fill="#1d4ed8" text-anchor="end" font-weight="700">→ パネル{panel["links"][nid] + 1}</text></a>')
            if n["kind"] != "conclusion":
                tag = (n.get("series", "") + (" / " + n["leaf"] if n.get("leaf") else " / 分岐")).strip()
                parts.append(f'<text x="{x + 5:.0f}" y="{y + 13:.0f}" font-size="8.5" fill="{stroke}" font-weight="700">{html.escape(tag)}</text>')
                body = str(n["text"]).rstrip("？?") + "？"
            else:
                body = "【結論】" + n["text"]
            for i, line in enumerate(_wrap(body, 23, 3)):
                parts.append(f'<text x="{x + 5:.0f}" y="{y + (26 if n["kind"] != "conclusion" else 20) + i * 13:.0f}" font-size="9.5" fill="#0f172a">{html.escape(line)}</text>')
        parts.append("</svg>")
        label = "根" if pi == 0 else _short(nodes[panel["root"]].get("text", ""), 24)
        blocks.append(
            f'<section id="panel{pi}"><h2>パネル {pi + 1} <small>{html.escape(label)}</small>'
            + (f' <a href="#panel{panel["parent"]}">↑ 親パネル</a>' if panel["parent"] is not None else '')
            + f'</h2><div class="wrap">{"".join(parts)}</div></section>'
        )

    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or d.get('project', 'dtree'))}</title>
<style>
 body {{ font-family:"Segoe UI","Hiragino Sans","Yu Gothic",sans-serif; margin:16px; background:#f8fafc; color:#0f172a; }}
 h1 {{ font-size:17px; margin:0 0 2px; }} .goal {{ color:#475569; font-size:12px; margin-bottom:10px; }}
 section {{ margin-bottom:16px; }}
 h2 {{ font-size:13px; margin:0 0 4px; }} h2 small {{ color:#64748b; font-weight:400; margin-left:6px; }}
 h2 a {{ font-size:11px; margin-left:8px; }}
 .wrap {{ overflow:auto; border:1px solid #e2e8f0; border-radius:8px; padding:4px; background:#fff; }}
</style></head><body>
<h1>{html.escape(title or d.get('project', 'dtree'))}</h1>
<div class="goal">{html.escape(str(d.get('goal', '')))}</div>
{''.join(blocks)}
<script>
 document.querySelectorAll('.wrap').forEach(w => {{
   const r = w.querySelector('.proot, .proot');
   if (r) w.scrollLeft = Math.max(0, r.x.baseVal.value - w.clientWidth / 2 + 105);
 }});
</script>
</body></html>"""
    if out:
        Path(out).write_text(doc, encoding="utf-8")
    return doc
