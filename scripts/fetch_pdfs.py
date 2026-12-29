#!/usr/bin/env python3
"""Download open-access PDFs (arXiv) for catalog entries.

Usage:
    python scripts/fetch_pdfs.py [--max 80] [--sleep 3.0]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "literature"
PDFS = LIT / "pdfs"
UA = "exp-design-lit/0.1 (mailto:herumyu@users.noreply.github.com)"


def download(url: str, dest: Path, timeout: int = 90) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
        if len(data) < 20_000 or not data[:4] == b"%PDF":
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return True
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=80)
    ap.add_argument("--sleep", type=float, default=3.0)
    args = ap.parse_args()

    catalog = [json.loads(l) for l in (LIT / "catalog.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    PDFS.mkdir(parents=True, exist_ok=True)
    n_dl = n_skip = n_fail = 0
    manifest = []

    for c in catalog:
        if not c.get("arxiv_id"):
            continue
        dest = PDFS / c["primary_category"] / f"{c['paper_id']}_{c['arxiv_id'].replace('/', '_')}.pdf"
        if dest.exists() and dest.stat().st_size > 20_000:
            c["pdf_path"] = str(dest.relative_to(ROOT)).replace("\\", "/")
            n_skip += 1
            manifest.append({"paper_id": c["paper_id"], "status": "exists", "path": c["pdf_path"]})
            continue
        if n_dl + n_fail >= args.max:
            break
        ok = download(f"https://arxiv.org/pdf/{c['arxiv_id']}", dest)
        if ok:
            c["pdf_path"] = str(dest.relative_to(ROOT)).replace("\\", "/")
            n_dl += 1
            manifest.append({"paper_id": c["paper_id"], "status": "downloaded", "path": c["pdf_path"],
                             "bytes": dest.stat().st_size})
            print(f"ok  {c['paper_id']} {c['arxiv_id']} {dest.stat().st_size//1024}KB", flush=True)
        else:
            n_fail += 1
            manifest.append({"paper_id": c["paper_id"], "status": "failed", "arxiv_id": c["arxiv_id"]})
            print(f"err {c['paper_id']} {c['arxiv_id']}", flush=True)
        time.sleep(args.sleep)

    with (LIT / "catalog.jsonl").open("w", encoding="utf-8") as fh:
        for c in catalog:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    (LIT / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    (LIT / "pdf_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"downloaded={n_dl} exists={n_skip} failed={n_fail} total_pdfs={sum(1 for c in catalog if c.get('pdf_path'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
