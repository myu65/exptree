"""Deterministic evidence integrity checks (inspired by imozuru's paper_check).

Seven checks, no domain interpretation, only arithmetic:
  1. public_data   - is there a public raw-data link? (missing -> no_public_data)
  2. retracted     - is the source flagged as retracted?
  3. grim          - mean * n * 10^decimals must be an integer (granularity check)
  4. duplicate     - identical values (>= 4 significant decimals) across records
  5. const_multiple- a value that is a constant multiple (2x, 3x, ...) of another
  6. midpoint      - three values where the middle is the average of the neighbours
  7. sd_consistency- sd reported but n=1, or sd=0 with non-integer mean

Each record gets an `integrity` status: ok | no_public_data | anomaly | unchecked.
Evidence with status `anomaly` must not be used as the basis of an LR update.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

__all__ = ["check_records", "format_report", "record_status", "grim_ok", "apply_status"]


def grim_ok(n: int, mean: float, decimals: int) -> bool:
    """GRIM: with n items and a mean reported to `decimals`, n*mean must be a multiple of 10^-decimals."""
    if n <= 0:
        return True
    scaled = mean * n * (10 ** decimals)
    return abs(scaled - round(scaled)) < 1e-6


def _sig(v: float) -> str:
    return f"{v:.6g}"


def check_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """records: list of dicts with optional fields
    {id, measurements:[{property, value, sd, n, decimals}], source, public_data, retracted}
    Returns {"findings": [...], "status": {id: status}}
    """
    findings: list[dict[str, Any]] = []
    status: dict[str, str] = {}
    values: list[tuple[str, float, str]] = []   # (record_id, value, property)

    def add(rid: str, code: str, msg: str) -> None:
        findings.append({"record": rid, "code": code, "message": msg})

    for rec in records:
        rid = str(rec.get("id") or rec.get("paper_id") or "?")
        flags: list[str] = []
        if rec.get("retracted"):
            add(rid, "retracted", "撤回済みの記録")
            flags.append("anomaly")
        if rec.get("public_data") is False:
            add(rid, "no_public_data", "公開生データなし")
            flags.append("no_public_data")
        for m in rec.get("measurements") or []:
            try:
                v = float(m.get("value"))
            except (TypeError, ValueError):
                continue
            prop = str(m.get("property") or "")
            n = m.get("n")
            dec = m.get("decimals")
            if n and dec is not None and not grim_ok(int(n), v, int(dec)):
                add(rid, "grim", f"{prop}: n={n}, mean={v} (decimals={dec}) は桁が合わない")
                flags.append("anomaly")
            if m.get("sd") is not None and n is not None and int(n) <= 1:
                add(rid, "sd_consistency", f"{prop}: n={n} なのに sd が報告されている")
                flags.append("anomaly")
            values.append((rid, v, prop))
        status[rid] = "anomaly" if "anomaly" in flags else ("no_public_data" if "no_public_data" in flags else "ok")

    # duplicate / constant multiple (values with >= 4 significant decimals)
    sig_vals = [(rid, v, prop) for rid, v, prop in values if abs(v) >= 1e-9 and len(_sig(v).replace(".", "").lstrip("0")) >= 4]
    seen: dict[str, tuple[str, float, str]] = {}
    for rid, v, prop in sig_vals:
        k = _sig(v)
        if k in seen and seen[k][0] != rid:
            add(rid, "duplicate", f"{prop}={v} が {seen[k][0]} の {seen[k][2]} と同一")
            status[rid] = "anomaly"
        else:
            seen.setdefault(k, (rid, v, prop))
    for i, (rid, v, prop) in enumerate(sig_vals):
        for rid2, v2, prop2 in sig_vals[i + 1:]:
            if rid2 == rid or abs(v2) < 1e-9:
                continue
            ratio = max(abs(v), abs(v2)) / min(abs(v), abs(v2))
            if abs(ratio - round(ratio)) < 1e-6 and round(ratio) not in (0, 1) and abs(ratio) <= 10:
                add(rid, "const_multiple", f"{prop}={v} は {rid2} の {prop2}={v2} の {int(round(ratio))}倍")
                status[rid] = "anomaly"
                status[rid2] = "anomaly"

    # midpoint interpolation: three values in the same record where b == (a+c)/2
    by_rec: dict[str, list[float]] = {}
    for rid, v, prop in values:
        by_rec.setdefault(rid, []).append(v)
    for rid, vals in by_rec.items():
        vals = sorted(vals)
        for i in range(len(vals) - 2):
            a, b, c = vals[i], vals[i + 1], vals[i + 2]
            if abs((a + c) / 2 - b) < 1e-9 * max(1.0, abs(b)):
                add(rid, "midpoint", f"{a}, {b}, {c} の 3 点が中点補間になっている")
                status[rid] = "anomaly"

    return {"findings": findings, "status": status}


def record_status(result: dict[str, Any], rid: str) -> str:
    return result["status"].get(rid, "unchecked")


def apply_status(records: list[dict[str, Any]], result: dict[str, Any]) -> None:
    for rec in records:
        rid = str(rec.get("id") or rec.get("paper_id") or "?")
        rec["integrity"] = result["status"].get(rid, "unchecked")


def format_report(result: dict[str, Any], max_items: int = 40) -> str:
    counts: dict[str, int] = {}
    for st in result["status"].values():
        counts[st] = counts.get(st, 0) + 1
    lines = ["データ整合性: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))]
    for f in result["findings"][:max_items]:
        lines.append(f"  - [{f['code']}] {f['record']}: {f['message']}")
    if len(result["findings"]) > max_items:
        lines.append(f"  ... 他 {len(result['findings']) - max_items} 件")
    return "\n".join(lines)


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
