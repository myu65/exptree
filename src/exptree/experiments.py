"""Experiment layer (docs/27): experiments are first-class, shared across hypotheses.

An experiment is one physical action (a batch, a measurement campaign) that can
test several hypotheses at once. The tree's leaves reference experiments by id
(`experiment_ids`), and the cost of a shared experiment is charged once (split
equally across the leaves that reference it).

File format: one JSON object per line in `experiments.jsonl` next to tree.yaml.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

__all__ = ["Experiment", "load", "save", "add", "link", "summary", "next_id"]


@dataclass
class Experiment:
    id: str
    title: str
    cost: float = 0.0              # in the tree's cost units (same as leaf cost)
    lead_time_days: float = 0.0    # calendar time if run alone (queue + wait)
    work_hours: float = 0.0        # hands-on work
    tests: list[str] = field(default_factory=list)   # hypothesis (node) ids
    evidence_id: str = ""          # ledger experiment id, e.g. E-001
    outcome: str = ""              # "" (planned) | supported | refuted | inconclusive
    note: str = ""
    ts: str = ""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def load(path: str | Path) -> dict[str, Experiment]:
    p = Path(path)
    if not p.exists():
        return {}
    out: dict[str, Experiment] = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        out[d["id"]] = Experiment(**{k: d.get(k) for k in Experiment.__dataclass_fields__})
    return out


def save(path: str | Path, exps: dict[str, Experiment]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for e in exps.values():
            fh.write(json.dumps(asdict(e), ensure_ascii=False) + "\n")


def next_id(exps: dict[str, Experiment]) -> str:
    n = 0
    for k in exps:
        if k.startswith("X-") and k[2:].isdigit():
            n = max(n, int(k[2:]))
    return f"X-{n + 1:03d}"


def add(path: str | Path, *, title: str, cost: float = 0.0, lead_time_days: float = 0.0,
        work_hours: float = 0.0, tests: list[str] | None = None, evidence_id: str = "",
        outcome: str = "", note: str = "", exp_id: str | None = None) -> Experiment:
    exps = load(path)
    eid = exp_id or next_id(exps)
    exp = Experiment(id=eid, title=title, cost=float(cost), lead_time_days=float(lead_time_days),
                     work_hours=float(work_hours), tests=list(tests or []), evidence_id=evidence_id,
                     outcome=outcome, note=note, ts=_now())
    exps[eid] = exp
    save(path, exps)
    return exp


def link(path: str | Path, exp_id: str, node_ids: list[str]) -> Experiment:
    exps = load(path)
    e = exps[exp_id]
    for n in node_ids:
        if n not in e.tests:
            e.tests.append(n)
    save(path, exps)
    return e


def summary(exps: dict[str, Experiment], cost_unit: dict[str, float] | None = None) -> dict[str, Any]:
    """Cost / lead-time view of the experiment set.

    - total_cost: sum of experiment costs (each once)
    - total_lead_days: max lead time (assumes experiments can run in parallel)
    - serial_lead_days: sum of lead times (no parallelism)
    - shared: experiments that test more than one hypothesis
    """
    total_cost = sum(e.cost for e in exps.values())
    leads = [e.lead_time_days for e in exps.values()]
    return {
        "count": len(exps),
        "total_cost": total_cost,
        "total_work_hours": sum(e.work_hours for e in exps.values()),
        "total_lead_days": max(leads) if leads else 0.0,
        "serial_lead_days": sum(leads),
        "shared": [e.id for e in exps.values() if len(e.tests) > 1],
    }
