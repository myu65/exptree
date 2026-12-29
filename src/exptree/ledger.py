"""Experiment ledger (GEMD-lite): append-only JSONL of experiment records.

A record is a small object graph, inspired by Citrine's GEMD
(Graphical Expression of Materials Data):

    experiment = {
      id, ts, project, hypothesis_ids,
      process: {name, conditions},          # what was done
      measurements: [{property, value, unit}],  # what was observed
      provenance: {operator, instrument, lot},   # who/how
      links: {literature: [paper_id]},
      outcome: {verdict, lr, note},          # how the tree was updated
      note
    }

File-based and tool-agnostic: any LLM / script can read the JSONL.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

__all__ = ["append", "load", "next_id", "record_experiment", "summary", "parse_kv", "parse_measurements"]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def append(path: str | Path, record: dict[str, Any]) -> dict[str, Any]:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    record.setdefault("ts", _now())
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def next_id(records: list[dict[str, Any]], prefix: str = "E-") -> str:
    n = 0
    for r in records:
        rid = str(r.get("id", ""))
        m = re.match(rf"^{re.escape(prefix)}(\d+)$", rid)
        if m:
            n = max(n, int(m.group(1)))
    return f"{prefix}{n + 1:03d}"


def parse_kv(s: str | None) -> dict[str, Any]:
    """Parse 'a=1; b=2' into {'a': '1', 'b': '2'} (numbers become float)."""
    out: dict[str, Any] = {}
    for part in (s or "").split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        v = v.strip()
        try:
            out[k.strip()] = float(v)
        except ValueError:
            out[k.strip()] = v
    return out


def parse_measurements(s: str | None) -> list[dict[str, Any]]:
    """Parse 'viscosity=7200,4800,8100 mPa·s; pH=8.0' into measurement dicts."""
    out: list[dict[str, Any]] = []
    for part in (s or "").split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        v = v.strip()
        unit = ""
        m = re.match(r"^([-\d.,\s]+)\s*(.*)$", v)
        if m:
            nums, unit = m.group(1), m.group(2).strip()
            vals = [float(x) for x in re.split(r"[,\s]+", nums.strip()) if x]
            value: Any = vals[0] if len(vals) == 1 else vals
        else:
            value = v
        out.append({"property": k.strip(), "value": value, "unit": unit})
    return out


def record_experiment(
    path: str | Path,
    *,
    project: str,
    hypothesis_ids: list[str],
    design: str = "",
    conditions: dict[str, Any] | None = None,
    measurements: list[dict[str, Any]] | None = None,
    cost: dict[str, Any] | None = None,
    operator: str = "",
    instrument: str = "",
    lot: str = "",
    literature: list[str] | None = None,
    verdict: str | None = None,
    lr: float | None = None,
    note: str = "",
    files: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    records = load(path)
    eid = next_id(records)
    rec: dict[str, Any] = {
        "kind": "experiment",
        "id": eid,
        "project": project,
        "hypothesis_ids": list(hypothesis_ids),
        "process": {"name": design, "conditions": conditions or {}},
        "measurements": measurements or [],
        "cost": cost or {},
        "provenance": {"operator": operator, "instrument": instrument, "lot": lot},
        "links": {"literature": literature or []},
        "outcome": {"verdict": verdict, "lr": lr},
        "files": files or [],
        "note": note,
    }
    return append(path, rec)


def summary(path: str | Path) -> str:
    recs = load(path)
    if not recs:
        return "(ledger is empty)"
    lines = [f"records: {len(recs)}"]
    exps = [r for r in recs if r.get("kind") == "experiment"]
    lines.append(f"experiments: {len(exps)}")
    for r in exps:
        hyps = ",".join(r.get("hypothesis_ids") or [])
        meas = "; ".join(
            f"{m.get('property')}={m.get('value')}{(' ' + m.get('unit')) if m.get('unit') else ''}"
            for m in (r.get("measurements") or [])
        )
        oc = r.get("outcome") or {}
        lines.append(
            f"  {r.get('id')}  [{hyps}]  {r.get('process', {}).get('name', '')}  "
            f"{meas}  -> {oc.get('verdict')} (LR={oc.get('lr')})"
        )
    return "\n".join(lines)
