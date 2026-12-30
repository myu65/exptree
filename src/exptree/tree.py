"""Hypothesis logic tree: model, probability propagation, pruning, serialization.

A tree node is a claim. Internal nodes combine children with AND (all children
must hold) or OR (any child holds). Leaves are directly testable hypotheses with
a prior probability and an experiment cost. See docs/04_methodology.md §4.1-4.2.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Iterable

from . import yamlite

__all__ = ["Cost", "Node", "Tree", "Resolved", "DEFAULT_COST_UNIT"]

DEFAULT_COST_UNIT = {"money_jpy": 200000.0, "days": 7.0, "runs": 1.0}


@dataclass
class Cost:
    money_jpy: float = 0.0
    days: float = 0.0
    runs: float = 0.0

    def weighted(self, unit: dict[str, float] | None = None) -> float:
        u = unit or DEFAULT_COST_UNIT
        total = 0.0
        for k, v in (("money_jpy", self.money_jpy), ("days", self.days), ("runs", self.runs)):
            denom = float(u.get(k) or 1.0)
            total += float(v) / denom
        return total

    @classmethod
    def from_dict(cls, d: dict[str, Any] | None) -> "Cost":
        d = d or {}
        return cls(
            money_jpy=float(d.get("money_jpy", 0) or 0),
            days=float(d.get("days", 0) or 0),
            runs=float(d.get("runs", 0) or 0),
        )

    def to_dict(self) -> dict[str, Any]:
        return {"money_jpy": self.money_jpy, "days": self.days, "runs": self.runs}


@dataclass
class Node:
    id: str
    claim: str
    kind: str = "claim"            # claim | assumption | question | experiment
    logic: str | None = None       # "AND" | "OR" for internal nodes
    prior: float | None = None     # leaf prior in (0, 1)
    cost: Cost = field(default_factory=Cost)
    falsification: str = ""
    rationale: str = ""
    status: str = "open"           # open | supported | refuted | inconclusive | pruned
    children: list[str] = field(default_factory=list)
    experiment_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    literature: list[str] = field(default_factory=list)
    parent: str | None = None
    last_lr: float | None = None
    outside: bool = False          # catch-all leaf: "the cause is outside this tree"
    relation: str = ""             # "" | necessary | sufficient | amplifier | surrogate (Q27)
    lr_range: list[float] | None = None   # posterior interval [lo, hi] when LR was given as a range (Q25)
    requires: list[str] = field(default_factory=list)   # precondition nodes (must be supported before running)
    scope: str = ""                # "" | within_lot | between_lot | ... (applicability scope, Q30)
    resource: dict[str, float] = field(default_factory=dict)   # resource consumption e.g. {"wet_slot": 2}
    same_object: bool = False      # AND gate: all children must be evidenced on the same object/formulation
    feasible: float | None = None  # 0..1: probability that the experiment can be run now (None = 1.0)
    blocker: str = ""              # why it cannot be run now (e.g. "AFM-IR 装置なし / 外注3週間")
    needs: list[str] = field(default_factory=list)   # equipment / measurements this test requires

    @property
    def is_leaf(self) -> bool:
        return not self.children

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"id": self.id, "claim": self.claim, "kind": self.kind}
        if self.logic:
            d["logic"] = self.logic
        if self.prior is not None:
            d["prior"] = self.prior
        if self.cost.weighted() > 0 or (self.cost.money_jpy or self.cost.days or self.cost.runs):
            d["cost"] = self.cost.to_dict()
        if self.falsification:
            d["falsification"] = self.falsification
        if self.rationale:
            d["rationale"] = self.rationale
        d["status"] = self.status
        if self.experiment_ids:
            d["experiment_ids"] = self.experiment_ids
        if self.tags:
            d["tags"] = self.tags
        if self.literature:
            d["literature"] = self.literature
        if self.relation:
            d["relation"] = self.relation
        if self.lr_range:
            d["lr_range"] = list(self.lr_range)
        if self.requires:
            d["requires"] = list(self.requires)
        if self.scope:
            d["scope"] = self.scope
        if self.resource:
            d["resource"] = dict(self.resource)
        if self.same_object:
            d["same_object"] = True
        if self.feasible is not None:
            d["feasible"] = self.feasible
        if self.blocker:
            d["blocker"] = self.blocker
        if self.needs:
            d["needs"] = list(self.needs)
        if self.outside:
            d["outside"] = True
        if self.parent:
            d["parent"] = self.parent
        return d


@dataclass
class Resolved:
    """Result of the minimal-order DP (docs/04 §4.2.1)."""
    node_id: str
    cost: float
    p: float
    order: list[str]
    children: list["Resolved"] = field(default_factory=list)


def entropy(p: float) -> float:
    p = min(max(float(p), 1e-12), 1 - 1e-12)
    return -(p * math.log(p) + (1 - p) * math.log(1 - p))


class Tree:
    def __init__(self, nodes: dict[str, Node], root_id: str, *, cost_unit: dict[str, float] | None = None,
                 leak: float = 0.0, threshold_hi: float = 0.95, threshold_lo: float = 0.05,
                 goal: dict[str, Any] | None = None, name: str = "",
                 experiments: dict[str, Any] | None = None, layers: dict[str, str] | None = None,
                 resources: dict[str, float] | None = None, deadline_days: float | None = None,
                 equipment: list[str] | None = None):
        self.nodes = nodes
        self.root_id = root_id
        self.cost_unit = dict(DEFAULT_COST_UNIT if cost_unit is None else cost_unit)
        self.leak = float(leak)
        self.threshold_hi = float(threshold_hi)
        self.threshold_lo = float(threshold_lo)
        self.goal = goal or {}
        self.name = name
        self.experiments: dict[str, Any] = dict(experiments or {})
        self.layers: dict[str, str] = dict(layers or {})   # e.g. {"tech": "R", "practical": "P", "assurance": "A"}
        self.resources: dict[str, float] = dict(resources or {})   # capacity per resource, e.g. {"wet_slot": 6}
        self.deadline_days: float | None = (float(deadline_days) if deadline_days is not None else None)
        self.equipment: list[str] = list(equipment or [])   # available equipment / measurements

    # ------------------------------------------------------------ load/save

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Tree":
        nodes: dict[str, Node] = {}
        for raw in data.get("nodes", []):
            nid = str(raw["id"])
            if nid in nodes:
                raise ValueError(f"duplicate node id: {nid}")
            node = Node(
                id=nid,
                claim=str(raw.get("claim", "")),
                kind=str(raw.get("kind", "claim")),
                logic=(str(raw["logic"]).upper() if raw.get("logic") else None),
                prior=(float(raw["prior"]) if raw.get("prior") is not None else None),
                cost=Cost.from_dict(raw.get("cost")),
                falsification=str(raw.get("falsification", "") or ""),
                rationale=str(raw.get("rationale", "") or ""),
                status=str(raw.get("status", "open") or "open"),
                experiment_ids=list(raw.get("experiment_ids") or []),
                tags=list(raw.get("tags") or []),
                literature=list(raw.get("literature") or []),
                parent=(str(raw["parent"]) if raw.get("parent") else None),
                outside=bool(raw.get("outside", False)),
                relation=str(raw.get("relation", "") or ""),
                lr_range=(list(raw["lr_range"]) if raw.get("lr_range") else None),
                requires=list(raw.get("requires") or []),
                scope=str(raw.get("scope", "") or ""),
                resource={str(k): float(v) for k, v in (raw.get("resource") or {}).items()},
                same_object=bool(raw.get("same_object", False)),
                feasible=(float(raw["feasible"]) if raw.get("feasible") is not None else None),
                blocker=str(raw.get("blocker", "") or ""),
                needs=list(raw.get("needs") or []),
            )
            nodes[nid] = node
        for node in nodes.values():
            if node.parent:
                if node.parent not in nodes:
                    raise ValueError(f"node {node.id} has unknown parent {node.parent}")
                nodes[node.parent].children.append(node.id)
        goal = data.get("goal") or {}
        root_id = str(goal.get("id") or data.get("root") or "")
        if not root_id:
            roots = [n.id for n in nodes.values() if not n.parent]
            if len(roots) != 1:
                raise ValueError(f"cannot determine root (roots={roots})")
            root_id = roots[0]
        return cls(
            nodes=nodes,
            root_id=root_id,
            cost_unit=data.get("cost_unit"),
            leak=float(data.get("leak", 0.0) or 0.0),
            threshold_hi=float(data.get("threshold_hi", 0.95)),
            threshold_lo=float(data.get("threshold_lo", 0.05)),
            goal=goal,
            name=str(data.get("project", "") or ""),
            layers=({str(k): str(v) for k, v in (data.get("layers") or {}).items()} or None),
            resources=({str(k): float(v) for k, v in (data.get("resources") or {}).items()} or None),
            deadline_days=(float(data["deadline_days"]) if data.get("deadline_days") is not None else None),
            equipment=list(data.get("equipment") or []),
        )

    @classmethod
    def load(cls, path) -> "Tree":
        t = cls.from_dict(yamlite.load(path))
        exp_path = Path(path).with_name("experiments.jsonl")
        if exp_path.exists():
            from . import experiments as _ex
            t.experiments = _ex.load(exp_path)
        return t

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.name,
            "goal": self.goal or {"id": self.root_id},
            "cost_unit": self.cost_unit,
            "leak": self.leak,
            "threshold_hi": self.threshold_hi,
            "threshold_lo": self.threshold_lo,
            "resources": self.resources,
            "deadline_days": self.deadline_days,
            "equipment": self.equipment,
            "nodes": [self.nodes[nid].to_dict() for nid in self._dfs_order()],
        }

    def save(self, path) -> None:
        yamlite.dump(self.to_dict(), path)

    # ------------------------------------------------------------ validation

    def validate(self) -> list[str]:
        """Return a list of warnings (empty means structurally sound)."""
        warnings: list[str] = []
        if self.root_id not in self.nodes:
            raise ValueError(f"root {self.root_id} not found")
        seen: set[str] = set()
        stack: list[tuple[str, list[str]]] = [(self.root_id, [])]

        def walk(nid: str, path: list[str]) -> None:
            if nid in path:
                raise ValueError(f"cycle detected: {' -> '.join(path + [nid])}")
            node = self.nodes[nid]
            seen.add(nid)
            # children first: a cycle must raise ValueError before prob() recurses
            for ch in node.children:
                walk(ch, path + [nid])
            if node.is_leaf:
                if node.prior is None:
                    warnings.append(f"{nid}: leaf has no prior (defaulting to 0.5)")
                elif not (0.0 < node.prior < 1.0):
                    warnings.append(f"{nid}: prior {node.prior} is outside (0,1)")
                if node.cost.weighted(self.cost_unit) <= 0:
                    warnings.append(f"{nid}: leaf cost is zero (cannot be ranked)")
                if not node.falsification:
                    warnings.append(f"{nid}: falsification criterion missing")
            else:
                if node.logic not in ("AND", "OR"):
                    warnings.append(f"{nid}: internal node needs logic=AND|OR")
                if node.prior is not None:
                    p_from_children = self.prob(nid)
                    if abs(p_from_children - node.prior) > 0.15:
                        warnings.append(
                            f"{nid}: stated prior {node.prior:.2f} differs from children ({p_from_children:.2f})")

        walk(self.root_id, [])
        unreachable = set(self.nodes) - seen
        if unreachable:
            warnings.append(f"unreachable nodes: {sorted(unreachable)}")
        return warnings

    # ------------------------------------------------------------ coverage

    SIX_M = ("man", "machine", "material", "method", "measurement", "environment")

    def outside_probability(self) -> float:
        """Probability that none of the in-tree cause hypotheses is true.

        Computed as Π(1 − p_i) over cause leaves (kind != assumption, not outside).
        This is the "the answer is not in this tree" posterior: it rises as the
        in-tree hypotheses get refuted.
        """
        prod = 1.0
        for n in self.iter_nodes():
            if n.is_leaf and not n.outside and n.kind != "assumption":
                if n.status in ("refuted", "pruned"):
                    continue
                prod *= (1.0 - self.prob(n.id))
        return prod

    def coverage(self) -> dict[str, Any]:
        """Check whether the hypothesis space has an explicit 'outside' catch-all and MECE tags."""
        leaves = [n for n in self.iter_nodes() if n.is_leaf]
        outside = [n for n in leaves if n.outside]
        or_missing: list[str] = []
        for n in self.iter_nodes():
            if n.logic == "OR" and n.children:
                parent = self.nodes.get(n.parent) if n.parent else None
                if parent is not None and parent.logic == "OR":
                    continue  # nested alternatives are covered by the parent OR
                covered = False
                for c in n.children:
                    sub = [self.nodes[c]] + [self.nodes[d] for d in self._descendants(c)]
                    if any(x.outside for x in sub):
                        covered = True
                        break
                if not covered:
                    or_missing.append(n.id)
        used: set[str] = set()
        for n in leaves:
            used |= {t for t in n.tags if t in self.SIX_M}
        missing = [c for c in self.SIX_M if c not in used] if used else []
        return {
            "has_outside": bool(outside),
            "outside_node": outside[0].id if outside else None,
            "p_outside": self.outside_probability(),
            "or_gates_without_outside": or_missing,
            "fishbone_used": sorted(used),
            "missing_categories": missing,
            "n_leaves": len(leaves),
        }

    # ------------------------------------------------------------ probability

    def _prob(self, nid: str, overrides: dict[str, float] | None = None, memo: dict[str, float] | None = None) -> float:
        memo = {} if memo is None else memo
        if overrides and nid in overrides:
            return overrides[nid]
        if nid in memo:
            return memo[nid]
        node = self.nodes[nid]
        if node.is_leaf:
            p = 0.5 if node.prior is None else float(node.prior)
        else:
            child_p = [self._prob(c, overrides, memo) for c in node.children]
            if not child_p:
                p = 0.5
            elif node.logic == "AND":
                prod = 1.0
                for cp in child_p:
                    prod *= cp
                p = prod + self.leak * (1 - prod)
            else:  # OR
                prod = 1.0
                for cp in child_p:
                    prod *= (1 - cp)
                p = 1 - (1 - self.leak) * prod
        memo[nid] = p
        return p

    def prob(self, nid: str | None = None) -> float:
        return self._prob(self.root_id if nid is None else nid)

    def root_prob(self) -> float:
        return self.prob(self.root_id)

    # ------------------------------------------------------------ minimal order

    def _resolve(self, nid: str, memo: dict[str, Resolved]) -> Resolved:
        if nid in memo:
            return memo[nid]
        node = self.nodes[nid]
        p_here = self.prob(nid)
        # A node settled by evidence (or pruned) needs no further experiments.
        if node.status in ("supported", "refuted", "pruned"):
            r = Resolved(nid, 0.0, p_here, [], [])
            memo[nid] = r
            return r
        if node.is_leaf:
            if node.outside:
                r = Resolved(nid, 0.0, p_here, [], [])   # catch-all: never an experiment
            else:
                r = Resolved(nid, self.leaf_cost(node), p_here, [nid], [])
        else:
            kids = [self._resolve(c, memo) for c in node.children]
            if node.logic == "AND":
                kids.sort(key=lambda k: k.cost / max(1e-9, 1.0 - k.p))
                c, surv = 0.0, 1.0
                for k in kids:
                    c += surv * k.cost
                    surv *= k.p
                p = surv + self.leak * (1.0 - surv)
            else:
                testable = [k for k in kids if not self.nodes[k.node_id].outside]
                outside_p = [k.p for k in kids if self.nodes[k.node_id].outside]
                testable.sort(key=lambda k: k.cost / max(1e-9, k.p))
                c, surv = 0.0, 1.0
                for k in testable:
                    c += surv * k.cost
                    surv *= (1.0 - k.p)
                prod_out = 1.0
                for po in outside_p:
                    prod_out *= (1.0 - po)
                p = 1.0 - (1.0 - self.leak) * surv * prod_out
                kids = testable
            r = Resolved(nid, c, p, [x for k in kids for x in k.order], kids)
        memo[nid] = r
        return r

    def resolve(self) -> Resolved:
        return self._resolve(self.root_id, {})

    def minimal_order(self) -> list[str]:
        return list(self.resolve().order)

    def expected_cost(self) -> float:
        return self.resolve().cost

    def ranking(self) -> list[dict[str, Any]]:
        """Ordered leaf experiments with the rule that put them there."""
        root = self.resolve()
        by_id = {nid: self.nodes[nid] for nid in self.nodes}
        # map node -> parent and position among siblings
        out: list[dict[str, Any]] = []

        def walk(res: Resolved, path: list[str]) -> None:
            node = by_id[res.node_id]
            if node.status in ("supported", "refuted", "pruned") or node.outside:
                return
            if node.is_leaf:
                if node.requires and not self.ready(node.id):
                    return          # precondition not met: not a candidate yet (Q29)
                parent = by_id.get(node.parent or "")
                gate = parent.logic if parent else None
                if gate == "AND":
                    score = res.cost / max(1e-9, 1.0 - res.p)
                    rule = "AND: C/(1-p) 昇順（安く反証できる子から）"
                elif gate == "OR":
                    score = res.cost / max(1e-9, res.p)
                    rule = "OR: C/p 昇順（安く確認できる子から）"
                else:
                    score = res.cost
                    rule = "root leaf"
                out.append({
                    "node_id": node.id,
                    "claim": node.claim,
                    "p": res.p,
                    "cost": res.cost,
                    "score": score,
                    "gate": gate,
                    "parent": node.parent,
                    "rule": rule,
                    "voi": self.voi(node.id),
                    "path": path + [node.id],
                })
                return
            for k in res.children:
                walk(k, path + [res.node_id])

        walk(root, [])
        for i, row in enumerate(out, 1):
            row["rank"] = i
        return out

    def voi(self, nid: str) -> float:
        """Expected entropy reduction of the root from a perfect test of `nid`."""
        h0 = entropy(self.root_prob())
        p = self.prob(nid)
        h_true = entropy(self._prob(self.root_id, overrides={nid: 1.0}))
        h_false = entropy(self._prob(self.root_id, overrides={nid: 0.0}))
        return max(0.0, h0 - (p * h_true + (1 - p) * h_false))

    # ------------------------------------------------------------ update / prune

    def is_resolved(self, nid: str | None = None) -> bool:
        node = self.nodes[self.root_id if nid is None else nid]
        return node.status in ("supported", "refuted", "pruned")

    def settle(self) -> None:
        """Propagate statuses bottom-up: AND refuted if any child refuted; OR supported if any child supported."""
        for nid in reversed(self._dfs_order()):
            node = self.nodes[nid]
            if node.is_leaf or node.status in ("supported", "refuted", "pruned"):
                continue
            st = [self.nodes[c].status for c in node.children]
            if node.logic == "AND":
                if any(s == "refuted" for s in st):
                    node.status = "refuted"
                elif all(s == "supported" for s in st):
                    node.status = "supported"
            else:
                if any(s == "supported" for s in st):
                    node.status = "supported"
                elif all(s == "refuted" for s in st):
                    node.status = "refuted"

    def feasibility(self, node: "Node") -> float:
        """Probability that this experiment can actually be run now (0..1)."""
        if node.feasible is None:
            return 1.0
        return max(0.0, min(1.0, float(node.feasible)))

    def leaf_cost(self, node: "Node") -> float:
        """Cost of a leaf in cost units. If the leaf references experiments (Q21),
        the experiment cost is split equally across the hypotheses it tests, so a
        shared experiment is charged once (not once per hypothesis)."""
        if node.experiment_ids and self.experiments:
            tot = 0.0
            for eid in node.experiment_ids:
                e = self.experiments.get(eid)
                if e is None:
                    continue
                share = max(1, len(getattr(e, "tests", []) or []))
                tot += float(getattr(e, "cost", 0.0)) / share
            if tot > 0:
                return tot / max(0.05, self.feasibility(node))
        return node.cost.weighted(self.cost_unit) / max(0.05, self.feasibility(node))

    def broaden_signals(self) -> list[dict[str, Any]]:
        """Early signals that the hypothesis space should be widened (docs/28).

        The outside probability only reaches threshold when every in-tree leaf is
        refuted, which is late. These signals fire earlier:
        - 6M categories not covered / OR gates without an OUT leaf (structural)
        - several refutations with no support and low remaining priors (stall)
        - root P low while no remaining leaf is plausible (low_root)
        """
        out: list[dict[str, Any]] = []
        cov = self.coverage()
        if cov.get("missing_categories"):
            out.append({"code": "missing_category", "level": "warn",
                        "message": "魚骨カテゴリが未カバー: " + ", ".join(cov["missing_categories"]),
                        "action": "そのカテゴリの仮説を追加（--tags " + cov["missing_categories"][0] + "）"})
        if cov.get("or_gates_without_outside"):
            out.append({"code": "or_without_outside", "level": "info",
                        "message": "OUT の無い OR ゲート: " + ", ".join(cov["or_gates_without_outside"]),
                        "action": "各 OR に outside: true の葉を置く"})
        leaves = [n for n in self.iter_nodes() if n.is_leaf and not n.outside]
        open_leaves = [n for n in leaves if n.status not in ("supported", "refuted", "pruned")]
        refuted = [n for n in leaves if n.status == "refuted"]
        supported = [n for n in leaves if n.status == "supported"]
        max_open_p = max((float(n.prior or 0.0) for n in open_leaves), default=0.0)
        if not supported and len(refuted) >= 3 and max_open_p < 0.25:
            out.append({"code": "stall", "level": "warn",
                        "message": f"反証 {len(refuted)} 件・残りの葉の最大 P={max_open_p:.2f} と低い",
                        "action": "探索範囲を広げる（別カテゴリの仮説を追加）"})
        if not supported and not open_leaves and self.root_prob() < 0.5:
            out.append({"code": "no_open_leaves", "level": "warn",
                        "message": "未検証の葉が無いのに root が未解決",
                        "action": "仮説を追加（ツリー外の疑い）"})
        elif not supported and self.root_prob() < 0.30 and max_open_p < 0.20:
            out.append({"code": "low_root", "level": "warn",
                        "message": f"root P={self.root_prob():.2f} と低く、残りの葉の最大 P も {max_open_p:.2f}",
                        "action": "探索範囲を広げる（別カテゴリの仮説を追加）"})
        return out

    def ready(self, nid: str) -> bool:
        """Preconditions (Q29): a leaf can run only if all `requires` nodes are supported."""
        n = self.nodes.get(nid)
        if n is None:
            return False
        return all(self.nodes.get(r) is not None and self.nodes[r].status == "supported" for r in n.requires)

    def blocked_leaves(self) -> list[dict[str, Any]]:
        out = []
        for n in self.iter_nodes():
            if n.is_leaf and not n.outside and n.requires and not self.ready(n.id) and n.status not in ("supported", "refuted", "pruned"):
                out.append({"node": n.id, "requires": list(n.requires),
                            "waiting": [r for r in n.requires if self.nodes.get(r) is None or self.nodes[r].status != "supported"]})
        return out

    def plan(self, deadline_days: float | None = None) -> dict[str, Any]:
        """Deadline-aware + resource-aware plan along the minimal order (Q30/Q31).

        Lead time per leaf: experiment lead_time_days if linked, else cost.days, else 0.
        Start-by day = deadline - remaining lead time from the end of the plan.
        """
        dl = deadline_days if deadline_days is not None else self.deadline_days
        order = [r["node_id"] for r in self.ranking() if self.ready(r["node_id"])]
        rows: list[dict[str, Any]] = []
        cum = 0.0
        for nid in order:
            n = self.nodes[nid]
            lead = 0.0
            if n.experiment_ids and self.experiments:
                leads = [float(getattr(self.experiments.get(e), "lead_time_days", 0.0) or 0.0) for e in n.experiment_ids if self.experiments.get(e)]
                lead = max(leads) if leads else 0.0
            if lead <= 0:
                lead = float(n.cost.days or 0.0)
            cum += lead
            rows.append({"node": nid, "lead_days": lead, "cum_lead": round(cum, 2), "resource": dict(n.resource)})
        if dl is not None:
            rem = 0.0
            for r in reversed(rows):
                rem += r["lead_days"]
                r["start_by_day"] = round(dl - rem, 2)
        # resource check
        usage: dict[str, float] = {}
        for r in rows:
            for k, v in (r.get("resource") or {}).items():
                usage[k] = usage.get(k, 0.0) + float(v)
        over = {k: {"used": v, "capacity": self.resources.get(k)} for k, v in usage.items()
                if self.resources.get(k) is not None and v > self.resources[k]}
        return {"deadline_days": dl, "rows": rows, "resources_used": usage, "resources_over": over,
                "blocked": self.blocked_leaves()}

    def layer_status(self) -> list[dict[str, Any]]:
        """Stop layers (Q26): tech / practical / assurance as separate flags."""
        out: list[dict[str, Any]] = []
        for name, nid in self.layers.items():
            n = self.nodes.get(nid)
            out.append({
                "layer": name, "node": nid,
                "status": (n.status if n else "missing"),
                "p": (self.prob(nid) if n else 0.0),
            })
        return out

    def layers_done(self) -> bool:
        st = self.layer_status()
        return bool(st) and all(x["status"] in ("supported", "refuted") for x in st)

    def stop_reason(self) -> str | None:
        root = self.nodes[self.root_id]
        if self.layers:
            if not self.layers_done():
                return None
            return "all layers resolved (" + ", ".join(f"{x['layer']}={x['status']}" for x in self.layer_status()) + ")"
        if root.status == "supported":
            return f"root supported (P={self.root_prob():.3f})"
        if root.status == "refuted":
            return f"root refuted (P={self.root_prob():.3f})"
        p = self.root_prob()
        if p >= self.threshold_hi:
            return f"root likely supported (P={p:.3f} >= {self.threshold_hi})"
        if p <= self.threshold_lo:
            return f"root likely refuted (P={p:.3f} <= {self.threshold_lo})"
        return None

    def apply_lr(self, nid: str, lr: float, *, note: str = "", lr_hi: float | None = None) -> dict[str, Any]:
        """Odds update of a leaf: odds_post = odds_prior * LR.

        Q25: if lr_hi is given, lr..lr_hi is treated as a range; the point value is
        the geometric mean of the range and the posterior interval is stored in
        node.lr_range = [p_lo, p_hi].
        """
        node = self.nodes[nid]
        if not node.is_leaf:
            raise ValueError(f"{nid} is not a leaf; update its children instead")
        p0 = 0.5 if node.prior is None else float(node.prior)
        rng = None
        if lr_hi is not None:
            lo, hi = sorted((float(lr), float(lr_hi)))
            lr = math.sqrt(max(lo, 1e-9) * max(hi, 1e-9))
            def _post(x: float) -> float:
                o = (p0 / (1 - p0)) * x
                return o / (1 + o)
            rng = [_post(lo), _post(hi)]
        odds = (p0 / (1 - p0)) * float(lr)
        p1 = odds / (1 + odds)
        node.prior = p1
        if rng is not None:
            node.lr_range = rng
        node.last_lr = float(lr)
        if p1 >= self.threshold_hi:
            node.status = "supported"
        elif p1 <= self.threshold_lo:
            node.status = "refuted"
        else:
            node.status = "inconclusive"
        self.settle()
        return {"node": nid, "prior": p0, "lr": lr, "posterior": p1, "status": node.status,
                "root": self.root_prob(), "note": note}

    def apply_outcome(self, nid: str, outcome: str, *, se: float = 1.0, sp: float = 1.0) -> dict[str, Any]:
        """Apply a binary test outcome ('true'/'false') with sensitivity/specificity."""
        node = self.nodes[nid]
        p = 0.5 if node.prior is None else float(node.prior)
        positive = outcome in ("true", "positive", "pass", "supported")
        if positive:
            lr = (se / max(1e-9, 1.0 - sp)) if sp < 1.0 else None
        else:
            lr = ((1.0 - se) / max(1e-9, sp)) if se < 1.0 else None
        if lr is None:  # perfect test: collapse to 0/1
            node.prior = (1.0 - 1e-6) if positive else 1e-6
            node.status = "supported" if positive else "refuted"
            self.settle()
            return {"node": nid, "prior": p, "lr": float("inf"), "posterior": node.prior,
                    "status": node.status, "root": self.root_prob()}
        return self.apply_lr(nid, lr, note=f"outcome={outcome}")

    def prune(self) -> list[str]:
        """Mark descendants of resolved nodes as pruned (do not delete)."""
        pruned: list[str] = []
        for nid in self._dfs_order():
            node = self.nodes[nid]
            if node.is_leaf:
                continue
            if self.is_resolved(nid):
                for ch in self._descendants(nid):
                    chn = self.nodes[ch]
                    if chn.status not in ("supported", "refuted", "pruned"):
                        chn.status = "pruned"
                        pruned.append(ch)
        return pruned

    def _descendants(self, nid: str) -> list[str]:
        out: list[str] = []
        stack = list(self.nodes[nid].children)
        while stack:
            c = stack.pop()
            out.append(c)
            stack.extend(self.nodes[c].children)
        return out

    # ------------------------------------------------------------ helpers

    def _dfs_order(self) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()

        def walk(nid: str) -> None:
            if nid in seen or nid not in self.nodes:
                return
            seen.add(nid)
            out.append(nid)
            for c in self.nodes[nid].children:
                walk(c)

        walk(self.root_id)
        return out

    def iter_nodes(self) -> Iterable[Node]:
        for nid in self._dfs_order():
            yield self.nodes[nid]

    def mermaid(self) -> str:
        lines = ["graph TD"]
        for nid in self._dfs_order():
            node = self.nodes[nid]
            label = node.claim.replace('"', "'")
            if len(label) > 28:
                label = label[:27] + "…"
            tag = f"{nid}<br/>{label}"
            if not node.is_leaf:
                tag += f"<br/>[{node.logic}]"
            tag += f"<br/>P={self.prob(nid):.2f}"
            if node.status in ("supported", "refuted", "pruned"):
                tag += f" · {node.status}"
            lines.append(f'  {nid}["{tag}"]')
            for c in node.children:
                lines.append(f"  {nid} --> {c}")
        return "\n".join(lines)

    def copy(self) -> "Tree":
        return copy.deepcopy(self)
