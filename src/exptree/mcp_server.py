"""MCP server exposing the ExpTree engine (stdio).

Run:
    PYTHONPATH=src python -m exptree.mcp_server

Register in Hermes (~/.hermes/config.yaml):

    mcp_servers:
      exptree:
        command: python
        args: ["-m", "exptree.mcp_server"]
        env:
          PYTHONPATH: "exp-design/src"

Tools: exptree_show / exptree_prioritize / exptree_advise / exptree_coverage /
       exptree_viz / exptree_record / exptree_ledger
"""
from __future__ import annotations

import json
from pathlib import Path

from . import ledger as L
from . import priority as P
from . import viz as V
from .tree import Tree

try:  # mcp >= 2.0
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - mcp 1.x fallback
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore

server = MCPServer(
    name="exptree",
    instructions="Hypothesis logic tree, minimal-order experiments, DoE/BO helpers, "
                 "GEMD-lite experiment ledger. Paths may be absolute or relative to the repo root.",
)


def _tree(path: str) -> Tree:
    return Tree.load(path)


@server.tool()
def exptree_show(tree_path: str) -> str:
    """Show the hypothesis tree (text), root probability and mermaid."""
    t = _tree(tree_path)
    lines = [f"project: {t.name or '(unnamed)'}  root P={t.root_prob():.3f}", ""]
    for nid in t._dfs_order():
        n = t.nodes[nid]
        depth = 0
        p = n.parent
        while p:
            depth += 1
            p = t.nodes[p].parent
        tag = f"[{n.logic}]" if n.logic else f"cost={n.cost.weighted(t.cost_unit):.2f}"
        lines.append(f"{'  ' * depth}{nid:<5} P={t.prob(nid):.2f} {tag:<10} {n.claim}")
    lines += ["", t.mermaid()]
    w = t.validate()
    if w:
        lines += ["", "warnings:"] + [f" - {x}" for x in w]
    return "\n".join(lines)


@server.tool()
def exptree_prioritize(tree_path: str, top: int = 0) -> str:
    """Rank experiments by the minimal-order rule (AND: C/(1-p), OR: C/p)."""
    t = _tree(tree_path)
    res = P.prioritize(t)
    return P.format_ranking(res, top=top or None)


@server.tool()
def exptree_advise(tree_path: str, node: str | None = None, lr: float | None = None) -> str:
    """Recommend the next action (next / repeat / redesign_test / outside_tree / stop)."""
    t = _tree(tree_path)
    if lr is not None:
        if not node:
            return "error: --lr needs --node"
        t.apply_lr(node, lr)
    return P.format_advice(P.advise(t, node_id=node))


@server.tool()
def exptree_coverage(tree_path: str) -> str:
    """Check hypothesis-space coverage (outside node, OR gates, 6M fishbone tags)."""
    t = _tree(tree_path)
    cov = t.coverage()
    return json.dumps(cov, ensure_ascii=False, indent=1)


@server.tool()
def exptree_viz(tree_path: str, out: str, title: str | None = None) -> str:
    """Render the tree to a self-contained HTML (SVG) at `out`."""
    t = _tree(tree_path)
    V.render_html(t, title=title or t.name, out=out)
    return f"wrote {out}"


@server.tool()
def exptree_record(ledger_path: str, hyp: str, design: str = "", cond: str = "",
                   measure: str = "", verdict: str | None = None, lr: float | None = None,
                   note: str = "", operator: str = "", instrument: str = "", lot: str = "",
                   project: str | None = None) -> str:
    """Append an experiment record (GEMD-lite) to the ledger JSONL."""
    rec = L.record_experiment(
        ledger_path,
        project=project or Path(ledger_path).resolve().parent.name,
        hypothesis_ids=[h.strip() for h in hyp.split(",") if h.strip()],
        design=design, conditions=L.parse_kv(cond), measurements=L.parse_measurements(measure),
        operator=operator, instrument=instrument, lot=lot,
        verdict=verdict, lr=lr, note=note,
    )
    return json.dumps(rec, ensure_ascii=False)


@server.tool()
def exptree_bo_suggest(csv_path: str, x: str, y: str, bounds: str | None = None,
                       acq: str = "ei", minimize: bool = False, seed: int = 0) -> str:
    """Bayesian optimization: suggest the next point (GP + EI/UCB/PI)."""
    from . import bo as B
    from . import cheminfo as C

    rows = C.load_table(csv_path)
    xs = [c.strip() for c in x.split(",") if c.strip()]
    if bounds:
        _, bnd = B.parse_bounds(bounds)
    else:
        bnd = []
        for c in xs:
            vals = [float(r[c]) for r in rows if r.get(c) not in (None, "")]
            bnd.append((min(vals), max(vals)))
    X = [[float(r[c]) for c in xs] for r in rows]
    yy = [float(r[y]) for r in rows]
    sign = -1.0 if minimize else 1.0
    res = B.suggest(X, [sign * v for v in yy], bnd, seed=seed, acq=acq)
    res["pred_mean"] *= sign
    res["best_so_far"] *= sign
    return json.dumps(res, ensure_ascii=False)


@server.tool()
def exptree_ml(csv_path: str, target: str, smiles: str | None = None, model: str = "ridge",
               alpha: float = 1.0, k: int = 3) -> str:
    """Small-data ML + explainability (permutation importance, SHAP, PDP)."""
    from . import cheminfo as C
    from . import ml as M

    rows = C.load_table(csv_path)
    X, names = M.featurize(rows, target, smiles_col=smiles)
    y = [float(r[target]) for r in rows]
    make = (lambda: M.KNN(k)) if model == "knn" else (lambda: M.Ridge(alpha))
    cv = M.loocv(make, X, y)
    m = make().fit(X, y)
    imp = M.permutation_importance(m, X, y, names, n_repeats=3)
    sh = M.shapley_values(m, X, names, n_samples=40)
    res = {"n": len(y), "p": len(names), "model": model, "loocv": {"r2": cv["r2"], "rmse": cv["rmse"]},
           "importance": imp[:8], "shap": sh["ranking"][:8]}
    return json.dumps(res, ensure_ascii=False, default=str)


@server.tool()
def exptree_select(csv_path: str, target: str, method: str = "stability", smiles: str | None = None,
                   alpha: float | None = None, max_k: int = 3) -> str:
    """Explanatory-variable discovery: MI, LASSO path, stability selection, best subset."""
    from . import cheminfo as C
    from . import ml as M
    from . import select as S

    rows = C.load_table(csv_path)
    X, names = M.featurize(rows, target, smiles_col=smiles)
    y = [float(r[target]) for r in rows]
    if method == "mi":
        res = S.mi_screen(X, y, names)[:10]
    elif method == "best":
        res = S.best_subset(X, y, names, max_k=max_k)
    elif method == "lasso":
        res = [{"alpha": p["alpha"], "nnz": p["nnz"],
                "features": [names[j] for j, c in enumerate(p["coef"]) if abs(c) > 1e-9]}
               for p in S.lasso_path(X, y)]
    else:
        res = S.stability_selection(X, y, names, alpha=alpha)[:10]
    return json.dumps({"method": method, "results": res}, ensure_ascii=False, default=str)


@server.tool()
def exptree_add_node(tree_path: str, parent: str, id: str, claim: str, logic: str | None = None,
                     prior: float | None = None, cost: float = 1.0, rationale: str = "",
                     falsification: str = "", tags: str = "", outside: bool = False) -> str:
    """Add a node under `parent` in the tree (saves the file)."""
    from . import edit as E

    t = Tree.load(tree_path)
    n = E.add_node(t, parent=parent, id=id, claim=claim, logic=logic, prior=prior, cost=cost,
                   rationale=rationale, falsification=falsification,
                   tags=[x.strip() for x in tags.split(",") if x.strip()], outside=outside)
    t.save(tree_path)
    return f"added {n.id} under {parent} (saved {tree_path})"


@server.tool()
def exptree_update_node(tree_path: str, id: str, claim: str | None = None, prior: float | None = None,
                        rationale: str | None = None, falsification: str | None = None,
                        status: str | None = None, tags: str | None = None) -> str:
    """Update fields of a node (saves the file)."""
    from . import edit as E

    t = Tree.load(tree_path)
    fields = {k: v for k, v in {"claim": claim, "prior": prior, "rationale": rationale,
                                "falsification": falsification, "status": status, "tags": tags}.items()
              if v is not None}
    E.update_node(t, id, **fields)
    t.save(tree_path)
    return f"updated {id}: {', '.join(fields) or '(no fields)'}"


@server.tool()
def exptree_remove_node(tree_path: str, id: str) -> str:
    """Remove a node and its subtree (saves the file)."""
    from . import edit as E

    t = Tree.load(tree_path)
    removed = E.remove_node(t, id)
    t.save(tree_path)
    return f"removed {len(removed)} node(s): {', '.join(removed)}"


@server.tool()
def exptree_fishbone(tree_path: str, out: str | None = None, title: str | None = None) -> str:
    """Render the 6M fishbone (SVG/HTML) from the tree."""
    from . import fishbone as F

    t = Tree.load(tree_path)
    F.render_fishbone_html(t, title=title, out=out)
    return f"wrote {out}" if out else "ok"


@server.tool()
def exptree_template(effect: str, out: str, project: str | None = None) -> str:
    """Write a starter tree.yaml with the 6M fishbone gates."""
    from . import fishbone as F
    from . import yamlite

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    yamlite.dump(F.fishbone_template(effect, project=project or "fishbone"), out)
    return f"wrote {out}"


@server.tool()
def exptree_ledger(ledger_path: str) -> str:
    """Summarize the experiment ledger."""
    return L.summary(ledger_path)


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
