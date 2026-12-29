#!/usr/bin/env python3
"""Curate candidates into literature/catalog.jsonl (dedup, score, select, tag).

Usage:
    python scripts/curate_literature.py [--per-category 16]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import litlib as L  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "literature"

TAG_RULES = {
    "bayesian-optimization": r"bayesian optimi[sz]ation|\bbo\b",
    "gaussian-process": r"gaussian process|\bgp\b|kriging",
    "expected-improvement": r"expected improvement|\bei\b",
    "acquisition-function": r"acquisition function|upper confidence bound|\bucb\b|entropy search|knowledge gradient",
    "multi-objective": r"multi-?objective|pareto|hypervolume|parego",
    "constrained": r"constrain|feasib",
    "batch": r"batch|parallel",
    "mixed-variables": r"categorical|mixed[- ]variable|integer-valued|discrete",
    "high-dimensional": r"high[- ]dimensional|trust region|turbo|rembo",
    "multi-fidelity": r"multi-?fidelity|multi-?information",
    "noisy-observations": r"noisy|censor|failure",
    "active-learning": r"active learning",
    "experimental-design": r"experimental design|design of experiments|\bdoe\b",
    "optimal-design": r"d-optimal|a-optimal|i-optimal|optimal design|optimum design",
    "screening": r"screening|plackett|fractional factorial|definitive screening",
    "response-surface": r"response surface|box-behnken|central composite",
    "mixture": r"mixture",
    "robust-design": r"robust (parameter|design)|taguchi|six sigma",
    "causal-inference": r"causal",
    "causal-discovery": r"causal discovery|structure learning|dag\b|notears",
    "hypothesis": r"hypothes|strong inference|abduct",
    "logic-tree": r"logic tree|issue tree|mece|pyramid principle|problem solving",
    "lean": r"lean|minimum viable|\bmvp\b|build[- ]measure[- ]learn|pdca|kaizen|a3",
    "chemistry": r"chem|reaction|synthesis|catalyst|molecul|solvent",
    "materials": r"material|alloy|thin[- ]film|battery|polymer|formulation",
    "self-driving-lab": r"self[- ]driving lab|autonomous (lab|experiment)|materials acceleration",
    "llm": r"large language model|\bllm\b|gpt-|foundation model",
    "agent": r"agent",
    "ai-for-science": r"ai scientist|automated (research|discovery)|scientific discovery",
    "software": r"botorch|optuna|ax\b|olympus|phoenics|gryffin|edbo|baybe|scikit-optimize|dragonfly|nevergrad|library|framework|package|toolbox",
    "review": r"\breview\b|survey|tutorial|overview",
    "book": r"book|textbook|handbook|monograph",
}


def load_all_raw() -> tuple[list[dict], dict[str, set[str]]]:
    """Return (candidates, category index by key)."""
    cat_by_key: dict[str, set[str]] = {}
    recs: list[dict] = []
    for f in sorted((LIT / "raw").glob("*.json")):
        if f.name.startswith("_"):
            continue
        cat = f.stem
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, list):
            continue
        for r in data:
            recs.append(r)
            keys = []
            if r.get("doi"):
                keys.append("doi:" + r["doi"])
            if r.get("arxiv_id"):
                keys.append("arxiv:" + r["arxiv_id"])
            keys.append("title:" + L.title_key(r.get("title", "")))
            for k in keys:
                cat_by_key.setdefault(k, set()).add(cat)
    merged = L.dedupe(recs)
    return merged, cat_by_key


def categories_of(r: dict, cat_by_key: dict[str, set[str]]) -> set[str]:
    out: set[str] = set()
    if r.get("doi"):
        out |= cat_by_key.get("doi:" + r["doi"], set())
    if r.get("arxiv_id"):
        out |= cat_by_key.get("arxiv:" + r["arxiv_id"], set())
    out |= cat_by_key.get("title:" + L.title_key(r.get("title", "")), set())
    if not out and r.get("category_hint"):
        out.add(r["category_hint"])
    return out


def score(r: dict) -> float:
    cites = r.get("citations") or 0
    s = math.log1p(cites) * 0.9
    if r.get("seed"):
        s += 4.0
    if r.get("rank") is not None:
        s += max(0.0, 1.0 - float(r["rank"]) / 25.0) * 1.2
    if r.get("type") in ("journal-article", "proceedings-article"):
        s += 0.4
    if r.get("abstract"):
        s += 0.3
    return round(s, 3)


def tags_for(r: dict) -> list[str]:
    text = f"{r.get('title','')} {r.get('abstract','')}".lower()
    out = [t for t, pat in TAG_RULES.items() if re.search(pat, text)]
    if r.get("type") == "book":
        out.append("book")
    return sorted(set(out))


def load_curated() -> tuple[dict[str, str], list[dict]]:
    p = LIT / "curated_summaries.json"
    if not p.exists():
        return {}, []
    data = json.loads(p.read_text(encoding="utf-8"))
    rules = data.pop("_rules", [])
    data.pop("_note", None)
    return data, rules


def curated_key_candidates(r: dict) -> list[str]:
    keys = []
    if r.get("doi"):
        keys.append("doi:" + r["doi"])
    if r.get("arxiv_id"):
        keys.append("arxiv:" + r["arxiv_id"])
    keys.append("title:" + L.title_key(r.get("title", "")))
    return keys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-category", type=int, default=16)
    args = ap.parse_args()

    taxonomy = json.loads((LIT / "taxonomy.json").read_text(encoding="utf-8"))["categories"]
    order = [c["id"] for c in taxonomy]
    recs, cat_by_key = load_all_raw()
    curated, rules = load_curated()

    for r in recs:
        r["categories"] = sorted(categories_of(r, cat_by_key), key=order.index)
        r["score"] = score(r)

    # manual classics (books/essays the APIs could not resolve)
    manual_path = LIT / "manual_classics.json"
    if manual_path.exists():
        existing = {(L.title_key(r["title"]), r.get("year")) for r in recs}
        for m in json.loads(manual_path.read_text(encoding="utf-8")):
            k = (L.title_key(m["title"]), m.get("year"))
            if k in existing:
                continue
            rec = dict(m)
            rec["source"] = ["manual"]
            rec["categories"] = sorted(m.get("categories", []), key=order.index)
            rec["tags"] = tags_for(rec)
            rec["score"] = 4.0
            rec["rank"] = None
            recs.append(rec)
            existing.add(k)

    selected: dict[str, list[dict]] = {}
    ja_keep = re.compile(r"実験計画|実験デザイン|応答曲面|品質工学|タグチ|ベイズ最適化|因果推論|因果効果|ロジックツリー|リーン|自己駆動|自動化ラボ|仮説を立て|仮説検証|統計的仮説|混合物|適応的実験計画")
    kana = re.compile(r"[\u3040-\u30ff]")
    for cat in order:
        pool = [r for r in recs if cat in r["categories"]]
        if cat == "11_japanese_literature":
            ja_bad = re.compile(r"マーケティング|アルコール|飲酒|成形|食品|依存症|酵素")
            pool = [r for r in pool if r.get("manual") or (
                kana.search(r.get("title", "")) and ja_keep.search(r.get("title", ""))
                and not ja_bad.search(r.get("title", "")))]

        def sort_key(r: dict, cat: str = cat) -> float:
            s = r["score"]
            if cat == "11_japanese_literature" and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", r.get("title", "")):
                s += 1.5
            return s

        pool.sort(key=sort_key, reverse=True)
        top = pool[: args.per_category]
        # seeds always included
        seeds = [r for r in pool if r.get("seed")]
        ids = {id(r) for r in top}
        top.extend(r for r in seeds if id(r) not in ids)
        selected[cat] = top

    # global set + ids
    chosen: dict[int, dict] = {}
    for cat, lst in selected.items():
        for r in lst:
            chosen[id(r)] = r
    final = sorted(chosen.values(), key=lambda r: r["score"], reverse=True)

    catalog = []
    for i, r in enumerate(final, 1):
        pid = f"P{i:04d}"
        primary = r["categories"][0] if r["categories"] else "99_unclassified"
        summ = None
        for k in curated_key_candidates(r):
            if k in curated:
                summ = curated[k]
                break
        if summ is None:
            tl = (r.get("title") or "").lower()
            for rule in rules:
                if rule["contains"].lower() not in tl:
                    continue
                bad = rule.get("not_contains")
                if bad and bad.lower() in tl:
                    continue
                summ = rule["summary"]
                break
        item = {
            "paper_id": pid,
            "title": r.get("title", ""),
            "authors": r.get("authors", []),
            "year": r.get("year"),
            "venue": r.get("venue", ""),
            "type": r.get("type", ""),
            "doi": r.get("doi"),
            "arxiv_id": r.get("arxiv_id"),
            "url": r.get("url", ""),
            "citations": r.get("citations"),
            "abstract": r.get("abstract", ""),
            "categories": r.get("categories", []),
            "primary_category": primary,
            "tags": tags_for(r),
            "summary_ja": summ or "",
            "summary_status": "curated" if summ else "abstract_only",
            "pdf_path": None,
            "note_path": f"literature/notes/{primary}/{pid}.md",
            "score": r.get("score", 0),
            "seed": r.get("seed"),
            "manual": bool(r.get("manual")),
            "source": r.get("source", []),
        }
        catalog.append(item)

    with (LIT / "catalog.jsonl").open("w", encoding="utf-8") as fh:
        for c in catalog:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    (LIT / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")

    counts = {c: 0 for c in order}
    for c in catalog:
        for cat in c["categories"]:
            counts[cat] = counts.get(cat, 0) + 1
    summary = {
        "total": len(catalog),
        "curated": sum(1 for c in catalog if c["summary_status"] == "curated"),
        "with_abstract": sum(1 for c in catalog if c["abstract"]),
        "with_arxiv": sum(1 for c in catalog if c["arxiv_id"]),
        "per_category": counts,
    }
    (LIT / "catalog_stats.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
