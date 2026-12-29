#!/usr/bin/env python3
"""Search the literature DuckDB (BM25 full-text search).

Usage:
    python scripts/search_lit.py "Bayesian optimization reaction"
    python scripts/search_lit.py "constrained" --category 03_bo_advanced --limit 5
    python scripts/search_lit.py --categories
    python scripts/search_lit.py --show P0001
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "literature"
DB = LIT / "literature.duckdb"

CANDIDATE_DUCKDB = [
    os.environ.get("DUCKDB_EXE", ""),
    str(LIT / "duckdb.exe"),
    str(ROOT.parent / "lindera-search" / "duckdb.exe"),
    shutil.which("duckdb") or "",
]


def find_duckdb() -> str:
    for p in CANDIDATE_DUCKDB:
        if p and Path(p).exists():
            return p
    raise SystemExit("duckdb.exe not found. Set DUCKDB_EXE.")


def sql_str(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def query(sql: str) -> list[dict]:
    duckdb = find_duckdb()
    proc = subprocess.run(
        [duckdb, "-no-agent", "-json", str(DB), sql],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.strip() or proc.stdout.strip())
    out = proc.stdout.strip()
    if not out:
        return []
    return json.loads(out)


def has_fts() -> bool:
    meta = LIT / "litdb_meta.json"
    if meta.exists():
        return bool(json.loads(meta.read_text(encoding="utf-8")).get("fts"))
    return True


def cmd_categories() -> int:
    rows = query("SELECT category, name_ja, n_papers FROM categories ORDER BY category")
    for r in rows:
        print(f"{r['category']:<32} {r['n_papers']:>4}  {r['name_ja']}")
    return 0


def cmd_show(pid: str) -> int:
    rows = query(f"SELECT note_path, pdf_path FROM papers WHERE paper_id = {sql_str(pid)}")
    if not rows:
        print("not found", file=sys.stderr)
        return 1
    note = ROOT / rows[0]["note_path"]
    print(note.read_text(encoding="utf-8"))
    return 0


def cmd_search(q: str, category: str | None, year_min: int | None, min_cites: int | None,
               limit: int, as_json: bool) -> int:
    filters = []
    if category:
        filters.append(f"EXISTS (SELECT 1 FROM paper_categories pc WHERE pc.paper_id = papers.paper_id AND pc.category = {sql_str(category)})")
    if year_min:
        filters.append(f"year >= {int(year_min)}")
    if min_cites:
        filters.append(f"citations >= {int(min_cites)}")
    where_extra = (" AND " + " AND ".join(filters)) if filters else ""

    if has_fts():
        sql = f"""
SELECT paper_id, title, year, venue, citations, summary_status, pdf_path,
       fts_main_papers.match_bm25(paper_id, {sql_str(q)}) AS bm
FROM papers
WHERE bm IS NOT NULL{where_extra}
ORDER BY bm DESC
LIMIT {int(limit)};
"""
        try:
            rows = query(sql)
        except SystemExit:
            rows = []
    else:
        rows = []

    if not rows:
        toks = [t for t in q.lower().split() if t]
        like = " AND ".join(
            f"lower(coalesce(title,'') || ' ' || coalesce(abstract,'') || ' ' || coalesce(summary_ja,'')) LIKE {sql_str('%' + t + '%')}"
            for t in toks
        ) or "1=1"
        sql = f"""
SELECT paper_id, title, year, venue, citations, summary_status, pdf_path, score AS bm
FROM papers
WHERE {like}{where_extra}
ORDER BY score DESC
LIMIT {int(limit)};
"""
        rows = query(sql)

    if not rows and has_fts():
        # BM25 in DuckDB is conjunctive; fall back to OR-ed LIKE ranked by matched terms.
        toks = [t for t in q.lower().split() if t]
        if toks:
            hit_expr = " + ".join(
                f"(CASE WHEN lower(coalesce(title,'') || ' ' || coalesce(abstract,'') || ' ' || coalesce(summary_ja,'')) LIKE {sql_str('%' + t + '%')} THEN 1 ELSE 0 END)"
                for t in toks
            )
            any_like = " OR ".join(
                f"lower(coalesce(title,'') || ' ' || coalesce(abstract,'') || ' ' || coalesce(summary_ja,'')) LIKE {sql_str('%' + t + '%')}"
                for t in toks
            )
            sql = f"""
SELECT paper_id, title, year, venue, citations, summary_status, pdf_path, ({hit_expr}) AS bm
FROM papers
WHERE ({any_like}){where_extra}
ORDER BY bm DESC, score DESC
LIMIT {int(limit)};
"""
            rows = query(sql)

    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    if not rows:
        print("no hits")
        return 0
    for i, r in enumerate(rows, 1):
        cites = r.get("citations")
        cites = "?" if cites is None else str(cites)
        pdf = "PDF" if r.get("pdf_path") else "-"
        print(f"{i:>2}. [{r['paper_id']}] ({r.get('year') or '----'}) {r['title']}")
        print(f"    {r.get('venue') or ''} | cites={cites} | {r.get('summary_status')} | {pdf} | bm={(r.get('bm') or 0.0):.2f}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?", default=None)
    ap.add_argument("--category", default=None)
    ap.add_argument("--year-min", type=int, default=None)
    ap.add_argument("--min-citations", type=int, default=None)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--categories", action="store_true")
    ap.add_argument("--show", default=None)
    args = ap.parse_args()

    if args.categories:
        return cmd_categories()
    if args.show:
        return cmd_show(args.show)
    if not args.query:
        ap.print_help()
        return 1
    return cmd_search(args.query, args.category, args.year_min, args.min_citations, args.limit, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
