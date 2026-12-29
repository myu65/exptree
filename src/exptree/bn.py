"""Exact Bayesian inference on the hypothesis tree (sum-product on a tree).

The tree is a Bayesian network: leaves carry priors, internal nodes are
noisy-AND / noisy-OR gates whose parents are their tree-children:

    P(gate=1 | children) = gate_prob(children, leak)

Because every node has exactly one tree-parent, the factor graph is a tree and
sum-product (belief propagation) is exact. Unlike the forward-only `Tree.prob()`
this supports evidence at *any* node and therefore explains away:

    observe root=true, then observe A=true  ->  P(B | root=true, A=true) < P(B | root=true)

Usage (CLI):
    exptree infer <tree> --evidence "H_pH=false,H_salt=true"
    exptree infer <tree> --evidence "G0=true" --json
"""
from __future__ import annotations

import itertools
from typing import Any

from .tree import Tree

__all__ = ["infer", "explain"]


def _gate_prob(tree: Tree, nid: str, child_vals: list[int]) -> float:
    node = tree.nodes[nid]
    leak = float(tree.leak or 0.0)
    if node.logic == "AND":
        prod = 1.0
        for v in child_vals:
            prod *= v
        return prod + leak * (1.0 - prod)
    # OR
    prod = 1.0
    for v in child_vals:
        prod *= (1.0 - v)
    return 1.0 - (1.0 - leak) * prod


class _BP:
    """Sum-product on the factor graph (factors = one CPT per node)."""

    def __init__(self, tree: Tree, evidence: dict[str, bool]):
        self.tree = tree
        self.evidence = evidence
        self.children = {nid: list(n.children) for nid, n in tree.nodes.items()}
        self.parent = {c: nid for nid, n in tree.nodes.items() for c in n.children}
        self._vf: dict[tuple[str, str], list[float]] = {}
        self._fv: dict[tuple[str, str], list[float]] = {}

    # ---- unary (prior × evidence)
    def _unary(self, v: str) -> list[float]:
        # priors live in the node's own factor (CPT); unary only carries evidence
        u = [1.0, 1.0]
        if v in self.evidence:
            obs = 1 if self.evidence[v] else 0
            u = [u[0] if obs == 0 else 0.0, u[1] if obs == 1 else 0.0]
        return u

    def _cpt(self, f: str, vals: dict[str, int]) -> float:
        """P(f = vals[f] | children values)."""
        node = self.tree.nodes[f]
        if node.is_leaf:
            p1 = 0.5 if node.prior is None else float(node.prior)
        else:
            p1 = _gate_prob(self.tree, f, [vals[c] for c in self.children[f]])
        return p1 if vals[f] == 1 else (1.0 - p1)

    def _incident(self, v: str) -> list[str]:
        out = [v]                       # factor of v itself
        if v in self.parent:
            out.append(self.parent[v])  # factor of the parent (v is a child there)
        return out

    def msg_vf(self, v: str, f: str) -> list[float]:
        key = (v, f)
        if key in self._vf:
            return self._vf[key]
        out = self._unary(v)
        for g in self._incident(v):
            if g == f:
                continue
            mg = self.msg_fv(g, v)
            out = [out[0] * mg[0], out[1] * mg[1]]
        self._vf[key] = out
        return out

    def msg_fv(self, f: str, v: str) -> list[float]:
        key = (f, v)
        if key in self._fv:
            return self._fv[key]
        scope = [f] + self.children[f]
        others = [x for x in scope if x != v]
        out = [0.0, 0.0]
        for xv in (0, 1):
            total = 0.0
            for combo in itertools.product((0, 1), repeat=len(others)):
                vals = dict(zip(others, combo))
                vals[v] = xv
                term = self._cpt(f, vals)
                for o in others:
                    term *= self.msg_vf(o, f)[vals[o]]
                total += term
            out[xv] = total
        self._fv[key] = out
        return out

    def belief(self, v: str) -> float:
        b = self._unary(v)
        for f in self._incident(v):
            m = self.msg_fv(f, v)
            b = [b[0] * m[0], b[1] * m[1]]
        s = b[0] + b[1]
        return 0.5 if s <= 0 else b[1] / s


def infer(tree: Tree, evidence: dict[str, bool] | None = None) -> dict[str, float]:
    """Posterior P(node=true | evidence) for every node (exact)."""
    ev = {k: bool(v) for k, v in (evidence or {}).items()}
    bp = _BP(tree, ev)
    return {nid: bp.belief(nid) for nid in tree._dfs_order()}


def explain(tree: Tree, evidence: dict[str, bool] | None = None) -> str:
    """Human-readable posterior table (before/after evidence)."""
    ev = evidence or {}
    before = {nid: tree.prob(nid) for nid in tree._dfs_order()}
    after = infer(tree, ev)
    lines = [f"evidence: {ev or '(none)'}", f"{'node':<8} {'before':>7} {'after':>7}  claim"]
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        lines.append(f"{nid:<8} {before[nid]:7.3f} {after[nid]:7.3f}  {n.claim}")
    return "\n".join(lines)
