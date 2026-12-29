#!/usr/bin/env python3
"""Collect candidate literature into literature/raw/.

Primary source: OpenAlex (fast, rich metadata: citations, abstracts, arXiv links).
Fallback: Crossref (slow from this network, used only if OpenAlex fails).

Usage:
    python scripts/collect_literature.py            # all categories
    python scripts/collect_literature.py --only 02_bayesian_optimization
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
WORKERS = 6
SOURCE = "openalex"  # "openalex" | "crossref"


def title_coverage(title: str, seed: str) -> float:
    tt = set(L.title_key(title).split())
    st = set(L.title_key(seed).split())
    if not tt:
        return 0.0
    return len(tt & st) / len(tt)


def find_title_match(records: list[dict], seed: str, threshold: float = 0.8) -> dict | None:
    best, best_key = None, (0.0, -1)
    for r in records:
        cov = title_coverage(r["title"], seed)
        if cov < threshold:
            continue
        key = (cov, r.get("citations") or 0)
        if key > best_key:
            best, best_key = r, key
    return best


def _safe(fn, *a, **kw):
    try:
        return fn(*a, **kw), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:200]


def fetch_queries(queries: list[str], cat: str, per_page: int) -> tuple[list[dict], list[str]]:
    recs: list[dict] = []
    errors: list[str] = []

    def one(q):
        if SOURCE == "crossref":
            try:
                return L.crossref_search(q, per_page), None
            except Exception as e:  # noqa: BLE001
                return None, str(e)[:250]
        try:
            return L.openalex_search(q, per_page), None
        except Exception as e:  # noqa: BLE001
            try:
                return L.crossref_search(q, per_page), None
            except Exception as e2:  # noqa: BLE001
                return None, f"{e} / fallback: {e2}"[:250]

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(one, q): q for q in queries}
        for fut, q in futs.items():
            got, err = fut.result()
            if err:
                errors.append(f"query:{q}:{err}")
                continue
            for r in got or []:
                r["category_hint"] = cat
                r["query"] = q
            recs.extend(got or [])
    return recs, errors


def fetch_seeds(seeds: list[str], cat: str) -> tuple[list[dict], list[str], list[str]]:
    recs: list[dict] = []
    found_list: list[str] = []
    missing: list[str] = []

    if SOURCE != "crossref":
        def one(s):
            try:
                return L.openalex_seed(s, 25), None
            except Exception as e:  # noqa: BLE001
                return None, str(e)[:200]

        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {ex.submit(one, s): s for s in seeds}
            results = {}
            for fut, s in futs.items():
                got, err = fut.result()
                results[s] = got
    else:
        results = {}
    for s in seeds:
        got = results.get(s)
        m = find_title_match(got or [], s) if got else None
        if m is None:
            missing.append(s)
            continue
        m = dict(m)
        m["seed"] = s
        m["category_hint"] = cat
        m["query"] = "SEED"
        recs.append(m)
        found_list.append(s)

    # Crossref fallback for seeds OpenAlex could not resolve (books / classics)
    if missing:
        def one_cr(s):
            try:
                return L.crossref_search(s, 5), None
            except Exception as e:  # noqa: BLE001
                return None, str(e)[:200]

        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {ex.submit(one_cr, s): s for s in missing}
            cr_results = {s: fut.result()[0] for fut, s in futs.items()}
        still_missing = []
        for s in missing:
            m = find_title_match(cr_results.get(s) or [], s, 0.75)
            if m is None:
                still_missing.append(s)
                continue
            m = dict(m)
            m["seed"] = s
            m["category_hint"] = cat
            m["query"] = "SEED"
            recs.append(m)
            found_list.append(s)
        missing = still_missing
    return recs, found_list, missing


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--per-page", type=int, default=25)
    ap.add_argument("--source", choices=["openalex", "crossref"], default="openalex")
    args = ap.parse_args()
    global SOURCE
    SOURCE = args.source

    queries = json.loads((LIT / "queries.json").read_text(encoding="utf-8"))["queries"]
    RAW.mkdir(parents=True, exist_ok=True)
    log_path = RAW / "_collection_log.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"categories": {}}
    log["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")

    for cat, q in queries.items():
        if args.only and args.only not in cat:
            continue
        t0 = time.time()
        cat_log = {"source": "openalex", "queries": 0, "seeds_found": [], "seeds_missing": [], "errors": []}

        recs, errs = fetch_queries(q.get("crossref", []), cat, args.per_page)
        cat_log["queries"] = len(q.get("crossref", []))
        cat_log["errors"] += errs

        seed_recs, found, missing = fetch_seeds(q.get("seeds", []), cat)
        recs.extend(seed_recs)
        cat_log["seeds_found"] = found
        cat_log["seeds_missing"] = missing

        recs = L.dedupe(recs)
        (RAW / f"{cat}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
        log["categories"][cat] = cat_log
        print(f"[{cat}] recs={len(recs)} seeds={len(found)}/{len(q.get('seeds', []))} "
              f"missing={len(missing)} errors={len(errs)} ({time.time()-t0:.0f}s)", flush=True)
        if missing:
            print("   missing seeds:", "; ".join(missing), flush=True)
        if errs:
            print("   errors:", errs[:3], flush=True)
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")

    # merge all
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
    log["candidates"] = len(merged)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"candidates: {len(merged)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
