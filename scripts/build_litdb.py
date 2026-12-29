#!/usr/bin/env python3
"""Generate per-paper notes (Markdown) and build literature/literature.duckdb.

Uses the DuckDB CLI (duckdb.exe) so no Python package is required.

Usage:
    python scripts/build_litdb.py [--no-fts]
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
    raise SystemExit("duckdb.exe not found. Set DUCKDB_EXE or copy duckdb.exe into literature/.")


def posix(p: Path) -> str:
    return str(p).replace("\\", "/")


def write_notes(catalog: list[dict]) -> int:
    n = 0
    for c in catalog:
        if not c.get("note_path"):
            c["note_path"] = f"literature/notes/{c['paper_id']}.md"
        note_path = ROOT / c["note_path"]
        note_path.parent.mkdir(parents=True, exist_ok=True)
        authors = ", ".join(c.get("authors") or []) or "(不明)"
        cats = ", ".join(c.get("categories") or [])
        tags = ", ".join(c.get("tags") or [])
        pdf = c.get("pdf_path") or "なし（オープンアクセス原本は未取得）"
        lines = [
            f"# {c['paper_id']} — {c['title']}",
            "",
            f"- 著者: {authors}",
            f"- 年: {c.get('year') or '不明'} / 会議・誌: {c.get('venue') or '不明'} / 種別: {c.get('type') or '不明'}",
            f"- DOI: {c.get('doi') or 'なし'} / arXiv: {c.get('arxiv_id') or 'なし'}",
            f"- 被引用数: {c.get('citations') if c.get('citations') is not None else '不明'}",
            f"- カテゴリ: {cats}",
            f"- タグ: {tags}",
            f"- 要約状態: {c.get('summary_status')} / スコア: {c.get('score')}",
            f"- PDF: {pdf}",
            f"- URL: {c.get('url') or ''}",
            "",
        ]
        if c.get("summary_ja"):
            lines += ["## 要約（日本語キュレーション）", "", c["summary_ja"].strip(), ""]
        lines += ["## Abstract（原文）", "", (c.get("abstract") or "（abstract なし）").strip(), ""]
        note_path.write_text("\n".join(lines), encoding="utf-8")
        n += 1
    return n


def sql_str(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def build_sql(taxonomy: list[dict], fts: bool) -> str:
    cat_json = posix(LIT / "catalog.jsonl")
    cols = ("{paper_id:'VARCHAR', title:'VARCHAR', authors:'VARCHAR[]', year:'INTEGER', venue:'VARCHAR', "
            "type:'VARCHAR', doi:'VARCHAR', arxiv_id:'VARCHAR', url:'VARCHAR', citations:'INTEGER', "
            "abstract:'VARCHAR', summary_ja:'VARCHAR', summary_status:'VARCHAR', tags:'VARCHAR[]', "
            "pdf_path:'VARCHAR', note_path:'VARCHAR', score:'DOUBLE'}")
    cat_cols = "{paper_id:'VARCHAR', categories:'VARCHAR[]'}"
    stmts = [
        "PRAGMA threads=4;",
        f"""
CREATE OR REPLACE TABLE papers AS
SELECT paper_id, title, array_to_string(authors, '; ') AS authors, year, venue, type, doi, arxiv_id, url,
       citations, abstract, summary_ja, summary_status, array_to_string(tags, ', ') AS tags,
       pdf_path, note_path, score, now() AS added_at
FROM read_json({sql_str(cat_json)}, format='newline_delimited', columns={cols});
""",
        f"""
CREATE OR REPLACE TABLE paper_categories AS
SELECT paper_id, unnest(categories) AS category
FROM read_json({sql_str(cat_json)}, format='newline_delimited', columns={cat_cols});
""",
        "CREATE OR REPLACE TABLE categories (category VARCHAR, name VARCHAR, name_ja VARCHAR, scope VARCHAR, n_papers INTEGER);",
    ]
    for t in taxonomy:
        stmts.append(
            f"INSERT INTO categories VALUES ({sql_str(t['id'])}, {sql_str(t['name'])}, {sql_str(t['name_ja'])}, "
            f"{sql_str(t.get('scope',''))}, 0);"
        )
    stmts += [
        "UPDATE categories SET n_papers = (SELECT count(*) FROM paper_categories pc WHERE pc.category = categories.category);",
        "CREATE OR REPLACE TABLE meta (key VARCHAR, value VARCHAR);",
        "INSERT INTO meta VALUES ('built_at', strftime(now(), '%Y-%m-%d %H:%M:%S'));",
    ]
    if fts:
        stmts.append(
            "PRAGMA create_fts_index('papers', 'paper_id', 'title', 'abstract', 'summary_ja', "
            "stemmer='english', ignore='', lower=1, overwrite=1);"
        )
    stmts.append("SELECT 'papers', count(*) FROM papers;")
    return "\n".join(stmts) + "\n"


def run_sql(duckdb: str, sql: str) -> tuple[int, str]:
    proc = subprocess.run(
        [duckdb, "-no-agent", posix(DB)],
        input=sql, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fts", action="store_true")
    args = ap.parse_args()

    duckdb = find_duckdb()
    taxonomy = json.loads((LIT / "taxonomy.json").read_text(encoding="utf-8"))["categories"]
    catalog = [json.loads(l) for l in (LIT / "catalog.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    n_notes = write_notes(catalog)
    print(f"notes written: {n_notes}")

    if DB.exists():
        DB.unlink()
    use_fts = not args.no_fts
    sql = build_sql(taxonomy, fts=use_fts)
    (LIT / "raw" / "_build.sql").write_text(sql, encoding="utf-8")
    rc, out = run_sql(duckdb, sql)
    if rc != 0 and use_fts:
        print("FTS build failed, retrying without FTS:", out.strip()[:300])
        use_fts = False
        if DB.exists():
            DB.unlink()
        sql = build_sql(taxonomy, fts=False)
        rc, out = run_sql(duckdb, sql)
    print(out.strip()[-1500:])
    if rc != 0:
        print("build failed", rc, file=sys.stderr)
        return 1
    (LIT / "litdb_meta.json").write_text(
        json.dumps({"fts": use_fts, "duckdb": duckdb, "papers": len(catalog)}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"built {DB} (fts={use_fts})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
