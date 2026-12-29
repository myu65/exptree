#!/usr/bin/env python3
"""Repair seed matching in literature/raw/*.json.

- Drops the `seed` flag from records whose title does not really match the seed.
- Re-resolves missing seeds via Crossref (title-only variants).

Usage:
    python scripts/repair_seeds.py [--only 02] [--threshold 0.75]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import litlib as L  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "literature"
RAW = LIT / "raw"
WORKERS = 3


def seed_variants(seed: str) -> list[str]:
    toks = seed.split()
    out = [seed]
    for k in (1, 2, 3):
        if len(toks) - k >= 2:
            out.append(" ".join(toks[: len(toks) - k]))
    return out


def resolve(seed: str) -> dict | None:
    for v in seed_variants(seed):
        try:
            got = L.crossref_search(v, 5)
        except Exception:  # noqa: BLE001
            continue
        best, best_s = None, 0.0
        for r in got:
            s = L.seed_title_similarity(r["title"], seed)
            if s > best_s:
                best, best_s = r, s
        if best is not None and best_s >= 0.80:
            return best
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--threshold", type=float, default=0.75)
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args()

    queries = json.loads((LIT / "queries.json").read_text(encoding="utf-8"))["queries"]
    report = {}

    for cat, q in queries.items():
        if args.only and args.only not in cat:
            continue
        f = RAW / f"{cat}.json"
        if not f.exists():
            continue
        recs = json.loads(f.read_text(encoding="utf-8"))
        seeds = q.get("seeds", [])

        # 1) drop bogus seed flags
        dropped = 0
        for r in recs:
            s = r.get("seed")
            if s and L.seed_title_similarity(r["title"], s) < args.threshold:
                r.pop("seed", None)
                r["query"] = "SEED_REJECTED"
                dropped += 1

        have = {r["seed"] for r in recs if r.get("seed")}
        missing = [s for s in seeds if s not in have]

        # 2) fetch missing
        added = []
        if missing and not args.no_fetch:
            with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                futs = {ex.submit(resolve, s): s for s in missing}
                for fut, s in futs.items():
                    m = fut.result()
                    if m is None:
                        continue
                    m = dict(m)
                    m["seed"] = s
                    m["category_hint"] = cat
                    m["query"] = "SEED_REPAIR"
                    added.append(m)
        recs = L.dedupe(recs + added)
        f.write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
        still = [s for s in seeds if s not in {r.get("seed") for r in recs if r.get("seed")}]
        report[cat] = {"dropped_bogus": dropped, "added": len(added), "still_missing": still}
        print(f"[{cat}] dropped={dropped} added={len(added)} missing={len(still)}", flush=True)
        if still:
            print("   ", "; ".join(still), flush=True)

    (RAW / "_seed_repair.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    # rebuild candidates.jsonl
    all_recs: list[dict] = []
    for f in sorted(RAW.glob("*.json")):
        if f.name.startswith("_"):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, list):
            all_recs.extend(data)
    merged = L.dedupe(all_recs)
    with (LIT / "candidates.jsonl").open("w", encoding="utf-8") as fh:
        for r in merged:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("candidates:", len(merged))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
