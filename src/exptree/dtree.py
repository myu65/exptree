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
                return _CAT_JA[t]
        return "その他"

    per: dict[str, list[str]] = {"PRE": [], "CAUSE": [], "FIX": []}
    for nid, n in tree.nodes.items():
        if not n.is_leaf or not _decidable(n):
            continue
        s_ = _series_of(tree, nid)
        if s_ in per:
            per[s_].append(nid)
    for s_ in per:
        per[s_].sort(key=lambda k: (0 if (tree.nodes[k].experiment_ids or tree.nodes[k].needs) else 1,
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

    def concept_tree(groups: list[list[str]], series: str, yes_target: str, none_target: str,
                     q_fmt: str, yes_label: str) -> str:
        if len(groups) == 1:
            return group_chain(groups[0], series, yes_target, none_target, yes_label, "No")

        def labels(gs: list[list[str]]) -> str:
            out: list[str] = []
            for g in gs:
                c = _cat(g[0])
                if c not in out:
                    out.append(c)
            return "・".join(out)

        def split(gs: list[list[str]]) -> str:
            if len(gs) == 1:
                return group_chain(gs[0], series, yes_target, none_target, yes_label, "No")
            mid = len(gs) // 2
            left = split(gs[:mid])
            right = split(gs[mid:])
            qid = f"Q_{series}_{len(nodes)}"
            nodes[qid] = {"id": qid, "kind": "action", "series": series, "leaf": "",
                          "text": q_fmt.format(labels(gs[:mid])), "falsification": "",
                          "cost": None, "yes": left, "no": right,
                          "yes_label": "Yes", "no_label": "No"}
            return qid

        return split(groups)

    fix_groups: list[list[str]] = []
    seen_cat: dict[str, list[str]] = {}
    for lid in per["FIX"]:
        seen_cat.setdefault(_cat(lid), []).append(lid)
    fix_groups = list(seen_cat.values())
    fix_root = concept_tree(fix_groups, "対策", yes_target=done, none_target=out_fix,
                            q_fmt="対策は「{}」系が有力か？", yes_label="Yes（対策確定）") if fix_groups else done

    cause_groups: list[list[str]] = []
    seen_cat = {}
    for lid in per["CAUSE"]:
        seen_cat.setdefault(_cat(lid), []).append(lid)
    cause_groups = list(seen_cat.values())
    cause_root = concept_tree(cause_groups, "原因確認", yes_target=fix_root, none_target=out_cause,
                              q_fmt="原因は「{}」系が有力か？", yes_label="Yes（原因確定）") if cause_groups else fix_root

    # --- PRE: chain (AND)
    pre_root: str | None = None
    prev: str | None = None
    for leaf in reversed(per["PRE"]):
        prev = _action(leaf, "事実確認", yes=prev or cause_root, no=broken)
    pre_root = prev

    root = pre_root or cause_root or fix_root
    return {"project": tree.name, "goal": tree.goal.get("claim", ""), "root": root, "nodes": nodes}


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
    """Numbered decision list: each step shows what to do and where Yes / No lead."""
    nodes = d["nodes"]
    order: list[str] = []
    seen: set[str] = set()

    def walk(nid: str | None) -> None:
        if not nid or nid in seen:
            return
        seen.add(nid)
        n = nodes[nid]
        if n["kind"] != "action":
            return
        order.append(nid)
        walk(n.get("yes"))
        walk(n.get("no"))

    walk(d.get("root"))
    num = {nid: i for i, nid in enumerate(order, 1)}

    def target(nid: str | None) -> str:
        if not nid:
            return "—"
        n = nodes.get(nid)
        if not n:
            return "—"
        if n["kind"] == "conclusion":
            return f'<span class="concl">{html.escape(n["text"])}</span>'
        return f'<a href="#s{num.get(nid, 0)}">手順 {num.get(nid, "?")}</a>'

    rows: list[str] = []
    for nid in order:
        n = nodes[nid]
        cls = {"事実確認": "s-fact", "原因確認": "s-cause", "対策": "s-fix"}.get(n["series"], "")
        rows.append(
            f'<div class="step {cls}" id="s{num[nid]}">'
            f'<div class="num">{num[nid]}</div>'
            f'<div class="body"><div class="meta">{html.escape(n["series"])} / {html.escape(n["leaf"])}</div>'
            f'<div class="text">{html.escape(n["text"])}？</div>'
            f'<div class="fals">反証: {html.escape(str(n.get("falsification") or ""))}</div>'
            f'<div class="out"><span class="yes">Yes → {target(n.get("yes"))}</span>'
            f'<span class="no">No → {target(n.get("no"))}</span></div></div></div>'
        )
    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{html.escape(title or d.get('project', 'dtree'))}</title>
<style>
 body {{ font-family: "Segoe UI","Hiragino Sans","Yu Gothic",sans-serif; margin:20px; background:#f8fafc; color:#0f172a; }}
 h1 {{ font-size:18px; margin:0 0 2px; }} .goal {{ color:#475569; font-size:13px; margin-bottom:12px; }}
 .step {{ display:flex; gap:10px; background:#fff; border:1px solid #e2e8f0; border-left:5px solid #2563eb;
          border-radius:8px; padding:8px 10px; margin-bottom:8px; max-width:760px; }}
 .step.s-cause {{ border-left-color:#16a34a; }} .step.s-fix {{ border-left-color:#9333ea; }}
 .num {{ font-weight:700; font-size:16px; color:#64748b; width:22px; text-align:right; }}
 .meta {{ font-size:10px; color:#94a3b8; font-family:ui-monospace,Consolas,monospace; }}
 .text {{ font-size:14px; font-weight:600; margin:2px 0; }}
 .fals {{ font-size:11px; color:#64748b; }}
 .out {{ font-size:12px; margin-top:4px; display:flex; gap:16px; }}
 .yes {{ color:#15803d; }} .no {{ color:#b91c1c; }}
 .concl {{ background:#fef3c7; border-radius:4px; padding:1px 6px; color:#78350f; font-weight:600; }}
 a {{ color:inherit; text-decoration:underline; }}
</style></head><body>
<h1>{html.escape(title or d.get('project', 'dtree'))}</h1>
<div class="goal">{html.escape(str(d.get('goal', '')))}</div>
{''.join(rows)}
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
