"""Data-driven hypothesis drafting: turn feature-selection results into tree leaves.

The tree decides *what to test*; the data analysis (select / ML) suggests *what
could matter*. This module bridges the two:

    select (stability / MI)  ->  candidate leaves  ->  attach under an OR gate

Each candidate gets a prior from its selection frequency (clamped to 0.1..0.9),
a rationale citing the data evidence, and a generic falsification criterion that
a human is expected to sharpen.

Usage (CLI):
    exptree draft data.csv --target y --tree projects/<case>/tree.yaml --parent A --write
"""
from __future__ import annotations

import re
from typing import Any, Sequence

from . import ml as M
from . import select as S
from .tree import Cost, Node, Tree

__all__ = ["candidate_leaves", "make_nodes", "attach"]


def _safe_id(name: str) -> str:
    s = re.sub(r"[^0-9A-Za-z_]+", "_", name)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "feature"


def candidate_leaves(X: Sequence[Sequence[float]], names: Sequence[str], y: Sequence[float], *,
                     method: str = "stability", top: int = 5, n_boot: int = 40,
                     seed: int = 0) -> list[dict[str, Any]]:
    """Rank features by stability frequency (or MI) and return candidate leaf dicts."""
    if method == "mi":
        ranked = S.mi_screen(X, y, names)
        out = []
        for d in ranked[:top]:
            score = d["mi"]
            out.append({"name": d["feature"], "score": score, "prior": min(0.9, max(0.1, 0.3 + score))})
        return out

    st = S.stability_selection(X, y, names, n_boot=n_boot, seed=seed)
    out = []
    for d in st[:top]:
        if d["freq"] <= 0:
            continue
        out.append({"name": d["feature"], "freq": d["freq"],
                    "prior": round(min(0.9, max(0.1, 0.1 + 0.8 * d["freq"])), 2)})
    return out


def make_nodes(cands: Sequence[dict[str, Any]], parent: str, target: str,
               prefix: str = "H_") -> list[Node]:
    nodes = []
    used: set[str] = set()
    for c in cands:
        nid = prefix + _safe_id(c["name"])
        if nid in used:
            continue
        used.add(nid)
        ev = (f"stability freq={c['freq']:.2f}" if "freq" in c else f"MI={c.get('score', 0):.3f}")
        nodes.append(Node(
            id=nid,
            claim=f"{c['name']} が {target} に効く（データ示唆）",
            kind="claim",
            rationale=f"select({ev})",
            falsification="",
            prior=float(c["prior"]),
            cost=Cost(runs=2),
            tags=["data"],
            parent=parent,
        ))
    return nodes


def attach(tree: Tree, nodes: Sequence[Node], parent: str) -> list[str]:
    """Add nodes under `parent` (skip duplicates). Returns the added ids."""
    if parent not in tree.nodes:
        raise ValueError(f"parent not found: {parent}")
    added = []
    for n in nodes:
        if n.id in tree.nodes:
            continue
        n.parent = parent
        tree.nodes[n.id] = n
        tree.nodes[parent].children.append(n.id)
        added.append(n.id)
    return added
