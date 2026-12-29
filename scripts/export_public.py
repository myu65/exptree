#!/usr/bin/env python3
"""Create a sanitized, history-free copy of the repo for public release.

- copies git-tracked files (falls back to a walk when not in a git repo)
- excludes PDFs, raw API dumps, local DBs, caches
- replaces personal paths / handles / company names in text files

Usage:
    python scripts/export_public.py ../exp-design-public
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv"}
EXCLUDE_PREFIXES = ("literature/pdfs/", "literature/raw/", "data/")
EXCLUDE_SUFFIXES = (".duckdb", ".sqlite", ".pyc", ".pdf", ".png", ".jpg", ".jpeg")

REPLACEMENTS = [
    ("D:\\the author\\exp-design", "exp-design"),
    ("exp-design", "exp-design"),
    ("D:\\the author\\lindera-search", "lindera-search"),
    ("lindera-search", "lindera-search"),
    ("D:\\the author", "~"),
    ("~", "~"),
    ("the author", "the author"),
    ("example", "example"),
    ("化学メーカー", "化学メーカー"),
    ("example", "example"),
]

TEXT_SUFFIXES = {".md", ".py", ".txt", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".csv", ".sql", ".cmd", ".yml"}


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout
        files = [ROOT / line for line in out.splitlines() if line.strip()]
        return [f for f in files if f.exists()]
    except Exception:  # noqa: BLE001 - not a git repo
        return [p for p in ROOT.rglob("*") if p.is_file()]


def excluded(rel: str) -> bool:
    parts = rel.split("/")
    if any(p in EXCLUDE_DIRS for p in parts):
        return True
    if rel.startswith(EXCLUDE_PREFIXES):
        return True
    if rel.endswith(EXCLUDE_SUFFIXES):
        return True
    return False


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    dest = Path(sys.argv[1]).resolve()
    if dest.exists() and any(dest.iterdir()):
        print(f"refusing: {dest} exists and is not empty", file=sys.stderr)
        return 1
    dest.mkdir(parents=True, exist_ok=True)

    n_copy = n_scrub = n_skip = 0
    for src in tracked_files():
        rel = src.relative_to(ROOT).as_posix()
        if excluded(rel):
            n_skip += 1
            continue
        dst = dest / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in TEXT_SUFFIXES:
            try:
                text = src.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(src, dst)
                n_copy += 1
                continue
            new = text
            for a, b in REPLACEMENTS:
                new = new.replace(a, b)
            if rel == "literature/catalog.jsonl":
                # abstracts are publisher text: drop them from the public copy
                out_lines = []
                for line in new.splitlines():
                    if not line.strip():
                        continue
                    import json as _json
                    rec = _json.loads(line)
                    rec.pop("abstract", None)
                    out_lines.append(_json.dumps(rec, ensure_ascii=False))
                new = "\n".join(out_lines) + "\n"
            if new != text:
                n_scrub += 1
            dst.write_text(new, encoding="utf-8")
        else:
            shutil.copy2(src, dst)
        n_copy += 1

    print(f"copied {n_copy} files, scrubbed {n_scrub}, skipped {n_skip} -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
