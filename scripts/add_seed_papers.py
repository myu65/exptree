#!/usr/bin/env python3
"""Add seed papers for the methods ExpTree implements (verification set).

Searches Crossref by title for each seed, keeps the best title match, skips
duplicates (by DOI or title key), assigns a category and appends to
literature/catalog.jsonl. Manual entries (books / standards) are added as-is.

Usage:
    python scripts/add_seed_papers.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import litlib  # noqa: E402

CAT = ROOT / "literature" / "catalog.jsonl"

# (search title, category, must-contain token in the matched title)
SEEDS = [
    ("Stability selection", "12_ml_explainability", "stability selection"),
    ("A Unified Approach to Interpreting Model Predictions", "12_ml_explainability", "unified approach"),
    ("Why Should I Trust You? Explaining the Predictions of Any Classifier", "12_ml_explainability", "trust you"),
    ("Greedy function approximation: a gradient boosting machine", "12_ml_explainability", "greedy function"),
    ("Random Forests", "12_ml_explainability", "random forests"),
    ("Efficient Global Optimization of Expensive Black-Box Functions", "02_bayesian_optimization", "efficient global"),
    ("Taking the Human Out of the Loop: A Review of Bayesian Optimization", "02_bayesian_optimization", "human out of the loop"),
    ("Bayesian Experimental Design: A Review", "04_bayesian_experimental_design", "bayesian experimental design"),
    ("Information Value Theory", "04_bayesian_experimental_design", "information value"),
    ("Strong Inference", "06_hypothesis_logic_tree", "strong inference"),
    ("Fault Tree Analysis: A Review", "06_hypothesis_logic_tree", "fault tree"),
    ("Quality Function Deployment: A Literature Review", "06_hypothesis_logic_tree", "quality function deployment"),
    ("Probabilistic Reasoning in Intelligent Systems", "04_bayesian_experimental_design", "probabilistic reasoning"),
    ("On the mathematical foundations of learning", "05_causal_inference", "mathematical foundations"),
]

MANUAL = [
    {"title": "Fault Tree Handbook (NUREG-0492)", "authors": ["W. E. Vesely", "F. F. Goldberg", "N. H. Roberts", "D. F. Haasl"],
     "year": 1981, "venue": "US Nuclear Regulatory Commission", "type": "report", "doi": None,
     "categories": ["06_hypothesis_logic_tree"], "note": "FTA: AND/OR gates, basic events, minimal cut sets"},
    {"title": "IEC 61025: Fault Tree Analysis (FTA)", "authors": ["IEC"], "year": 2006, "venue": "International Electrotechnical Commission",
     "type": "standard", "doi": None, "categories": ["06_hypothesis_logic_tree"], "note": "FTA standard"},
    {"title": "Guide to Quality Control (特性要因図)", "authors": ["Kaoru Ishikawa"], "year": 1968, "venue": "Asian Productivity Organization",
     "type": "book", "doi": None, "categories": ["06_hypothesis_logic_tree"], "note": "fishbone / cause-and-effect diagram"},
    {"title": "Quality Function Deployment: Integrating Customer Requirements into Product Design", "authors": ["Yoji Akao"],
     "year": 1990, "venue": "Productivity Press", "type": "book", "doi": None,
     "categories": ["06_hypothesis_logic_tree"], "note": "QFD / house of quality (matrix, not a tree)"},
    {"title": "Graphical Expression of Materials Data (GEMD)", "authors": ["Citrine Informatics"], "year": 2019,
     "venue": "Citrine Informatics documentation", "type": "software-docs", "doi": None,
     "categories": ["10_tools_software"], "note": "GEMD object graph for materials data"},
    {"title": "IEC 60812: Failure Modes and Effects Analysis (FMEA)", "authors": ["IEC"], "year": 2006,
     "venue": "International Electrotechnical Commission", "type": "standard", "doi": None,
     "categories": ["06_hypothesis_logic_tree"], "note": "FMEA"},
]


def main() -> int:
    rows = [json.loads(l) for l in CAT.read_text(encoding="utf-8").splitlines() if l.strip()]
    seen_doi = {litlib.norm_doi(r.get("doi")) for r in rows if r.get("doi")}
    seen_title = {litlib.title_key(r.get("title", "")) for r in rows}
    n = max(int(r["paper_id"][1:]) for r in rows)

    added = []
    for query, cat, token in SEEDS:
        try:
            cands = litlib.crossref_search(query, rows=5)
        except Exception as e:  # noqa: BLE001
            print(f"  ! crossref failed for {query}: {e}")
            continue
        best = None
        for c in cands:
            t = (c.get("title") or "").lower()
            if token in t and (best is None or len(t) < len(best.get("title") or "")):
                best = c
        if best is None:
            print(f"  - no match: {query}")
            continue
        doi = litlib.norm_doi(best.get("doi"))
        tk = litlib.title_key(best.get("title", ""))
        if (doi and doi in seen_doi) or tk in seen_title:
            print(f"  = exists: {best.get('title')}")
            continue
        n += 1
        rec = {
            "paper_id": f"P{n:04d}", "title": best.get("title"), "authors": best.get("authors") or [],
            "year": best.get("year"), "venue": best.get("venue"), "type": best.get("type"),
            "doi": best.get("doi"), "arxiv_id": best.get("arxiv_id"), "url": best.get("url"),
            "citations": best.get("citations"), "abstract": best.get("abstract") or "",
            "categories": [cat], "primary_category": cat, "source": "crossref-seed",
            "summary_status": "abstract_only", "summary_ja": "", "tags": ["verification"],
            "score": None, "seed": query, "manual": False, "pdf_path": None, "note_path": None,
        }
        rows.append(rec)
        added.append(rec)
        if doi:
            seen_doi.add(doi)
        seen_title.add(tk)
        print(f"  + {rec['paper_id']} {rec['title']} ({rec['year']})")

    for m in MANUAL:
        tk = litlib.title_key(m["title"])
        if tk in seen_title:
            print(f"  = exists: {m['title']}")
            continue
        n += 1
        rec = {
            "paper_id": f"P{n:04d}", "title": m["title"], "authors": m["authors"], "year": m["year"],
            "venue": m["venue"], "type": m["type"], "doi": m["doi"], "arxiv_id": None, "url": None,
            "citations": None, "abstract": m.get("note", ""), "categories": m["categories"],
            "primary_category": m["categories"][0], "source": "manual-seed",
            "summary_status": "curated", "summary_ja": m.get("note", ""), "tags": ["verification"],
            "score": None, "seed": None, "manual": True, "pdf_path": None, "note_path": None,
        }
        rows.append(rec)
        added.append(rec)
        seen_title.add(tk)
        print(f"  + {rec['paper_id']} {rec['title']} (manual)")

    with CAT.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"added {len(added)} papers, catalog now {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
