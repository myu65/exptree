"""Agent-friendly tree editing: add / update / remove nodes (used by CLI and MCP).

A human gives the instruction ("add a leaf for xanthan lot variation under B"),
the harness performs the edit on tree.yaml through these helpers.
"""
from __future__ import annotations

from typing import Any, Iterable

from .tree import Cost, Node, Tree

__all__ = ["add_node", "update_node", "remove_node", "apply_edits"]

_UPDATABLE = ("claim", "kind", "logic", "prior", "rationale", "falsification", "status",
              "tags", "literature", "outside", "parent")


def add_node(tree: Tree, *, parent: str, id: str, claim: str, logic: str | None = None,
             prior: float | None = None, cost: float = 1.0, rationale: str = "",
             falsification: str = "", tags: Iterable[str] | None = None,
             outside: bool = False, kind: str = "claim") -> Node:
    if id in tree.nodes:
        raise ValueError(f"node already exists: {id}")
    if parent not in tree.nodes:
        raise ValueError(f"parent not found: {parent}")
    node = Node(
        id=id, claim=claim, kind=kind,
        logic=(logic.upper() if logic else None),
        prior=prior, cost=Cost(runs=float(cost)),
        falsification=falsification, rationale=rationale,
        tags=list(tags or []), parent=parent, outside=outside,
    )
    tree.nodes[id] = node
    tree.nodes[parent].children.append(id)
    return node


def update_node(tree: Tree, id: str, **fields: Any) -> Node:
    if id not in tree.nodes:
        raise ValueError(f"node not found: {id}")
    node = tree.nodes[id]
    for k, v in fields.items():
        if v is None:
            continue
        if k not in _UPDATABLE:
            raise ValueError(f"cannot update field: {k}")
        if k == "cost":
            node.cost = Cost(runs=float(v))
        elif k == "tags":
            node.tags = [t.strip() for t in (v if isinstance(v, list) else str(v).split(",")) if t.strip()]
        elif k == "logic":
            node.logic = str(v).upper() or None
        elif k == "prior":
            node.prior = float(v)
        elif k == "parent":
            old = node.parent
            if old and old in tree.nodes and id in tree.nodes[old].children:
                tree.nodes[old].children.remove(id)
            if v not in tree.nodes:
                raise ValueError(f"parent not found: {v}")
            if id not in tree.nodes[v].children:
                tree.nodes[v].children.append(id)
            node.parent = v
        else:
            setattr(node, k, v)
    return node


def remove_node(tree: Tree, id: str) -> list[str]:
    """Remove a node and its subtree (root cannot be removed)."""
    if id not in tree.nodes:
        raise ValueError(f"node not found: {id}")
    if id == tree.root_id:
        raise ValueError("cannot remove the root")
    removed: list[str] = []

    def _rm(nid: str) -> None:
        for c in list(tree.nodes[nid].children):
            _rm(c)
        removed.append(nid)
        del tree.nodes[nid]

    parent = tree.nodes[id].parent
    _rm(id)
    if parent and parent in tree.nodes:
        tree.nodes[parent].children = [c for c in tree.nodes[parent].children if c not in removed]
    return removed


def apply_edits(tree: Tree, edits: Iterable[dict[str, Any]]) -> list[str]:
    """Apply a list of edit dicts: {'op': 'add'|'update'|'remove', ...}."""
    log = []
    for e in edits:
        op = e.get("op")
        if op == "add":
            n = add_node(tree, **{k: v for k, v in e.items() if k != "op"})
            log.append(f"add {n.id}")
        elif op == "update":
            nid = e["id"]
            update_node(tree, nid, **{k: v for k, v in e.items() if k not in ("op", "id")})
            log.append(f"update {nid}")
        elif op == "remove":
            removed = remove_node(tree, e["id"])
            log.append(f"remove {e['id']} ({len(removed)} nodes)")
        else:
            raise ValueError(f"unknown op: {op}")
    return log
