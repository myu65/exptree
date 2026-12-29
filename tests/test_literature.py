"""Acceptance checks for the Phase 0 literature pipeline (stdlib only, no pytest needed).

Run:
    python tests/test_literature.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "literature"
sys.path.insert(0, str(ROOT / "scripts"))

import litlib as L  # noqa: E402


def load_catalog() -> list[dict]:
    return [json.loads(l) for l in (LIT / "catalog.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def test_title_key() -> None:
    assert L.title_key("A Tutorial on Bayesian Optimization!") == "a tutorial on bayesian optimization"
    assert L.title_key("強化学習 入門") == "強化学習 入門"
    assert L.title_key("  Foo   Bar  ") == "foo bar"


def test_norm_doi() -> None:
    assert L.norm_doi("https://doi.org/10.1000/ABC") == "10.1000/abc"
    assert L.norm_doi(None) is None


def test_dedupe() -> None:
    a = {"title": "Same Paper", "doi": "10.1/x", "arxiv_id": None, "source": ["openalex"], "citations": 1}
    b = {"title": "Same paper.", "doi": None, "arxiv_id": None, "source": ["crossref"], "citations": 5, "abstract": "abs"}
    out = L.dedupe([a, b])
    assert len(out) == 1
    assert out[0]["citations"] == 5
    assert out[0]["abstract"] == "abs"
    assert out[0]["source"] == ["crossref", "openalex"]


def test_catalog_acceptance() -> None:
    taxonomy = json.loads((LIT / "taxonomy.json").read_text(encoding="utf-8"))["categories"]
    order = [c["id"] for c in taxonomy]
    catalog = load_catalog()
    assert len(catalog) >= 100, f"catalog too small: {len(catalog)}"
    per_cat = {c: 0 for c in order}
    for item in catalog:
        for cat in item["categories"]:
            per_cat[cat] = per_cat.get(cat, 0) + 1
        assert item["primary_category"] in order
        assert item["title"]
        assert item["paper_id"].startswith("P")
    for cat, n in per_cat.items():
        assert n >= 8, f"{cat} has only {n} papers"
    curated = [c for c in catalog if c["summary_status"] == "curated"]
    assert len(curated) >= 20, f"curated summaries too few: {len(curated)}"
    ids = [c["paper_id"] for c in catalog]
    assert len(ids) == len(set(ids))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed")
