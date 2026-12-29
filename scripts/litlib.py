#!/usr/bin/env python3
"""Shared helpers for the exp-design literature pipeline (stdlib only)."""
from __future__ import annotations

import html
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "exp-design-lit/0.1 (mailto:herumyu@users.noreply.github.com)"
ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def http_get(url: str, params: dict | None = None, *, tries: int = 4,
             timeout: int = 45, backoff: float = 2.0, method: str | None = None,
             body: bytes | None = None, headers: dict | None = None) -> bytes:
    """GET (or POST) with exponential backoff. Raises RuntimeError after `tries`."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs, method=method or ("POST" if body else "GET"))
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - network layer, retry everything
            last = e
            time.sleep(backoff * (2 ** attempt))
    raise RuntimeError(f"request failed after {tries} tries: {url} :: {last}")


def clean_text(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def title_key(title: str) -> str:
    t = unicodedata.normalize("NFKC", title or "").lower()
    t = re.sub(r"[^0-9a-z\u3040-\u30ff\u4e00-\u9fff]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def seed_title_similarity(title: str, seed: str) -> float:
    """Jaccard between a record title and the seed with 0-3 trailing author tokens stripped.

    Seeds are written as '<Title> <Author1> [Author2 ...]'. Stripping up to three
    trailing tokens lets us compare against the title part without knowing where
    the title ends.
    """
    tt = set(title_key(title).split())
    st = title_key(seed).split()
    if not tt or not st:
        return 0.0
    best = 0.0
    for k in (0, 1, 2, 3):
        s = set(st[: len(st) - k]) if k else set(st)
        if not s:
            continue
        j = len(tt & s) / len(tt | s)
        if j > best:
            best = j
    return best


def norm_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    doi = doi.strip().lower()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
    return doi or None


# ---------------------------------------------------------------- OpenAlex

def _reconstruct_abstract(inv: dict | None) -> str:
    if not inv:
        return ""
    pos: dict[int, str] = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return clean_text(" ".join(pos[i] for i in sorted(pos)))


def _oa_record(w: dict, rank: int | None) -> dict:
    title = clean_text(w.get("display_name") or w.get("title") or "")
    authors = [((a.get("author") or {}).get("display_name") or "") for a in (w.get("authorships") or [])]
    authors = [a for a in authors if a]
    pl = w.get("primary_location") or {}
    venue = ((pl.get("source") or {}).get("display_name")) or ""
    doi = norm_doi(w.get("doi"))
    arxiv_id = None
    pdf_url = None
    for loc in (w.get("locations") or []):
        lp = loc.get("landing_page_url") or ""
        m = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}|[a-z\-]+/[0-9]{7})", lp)
        if m and not arxiv_id:
            arxiv_id = re.sub(r"v\d+$", "", m.group(1))
        if loc.get("pdf_url") and not pdf_url:
            pdf_url = loc["pdf_url"]
    return {
        "title": title,
        "authors": authors,
        "year": w.get("publication_year"),
        "venue": venue,
        "type": w.get("type") or "",
        "doi": doi,
        "arxiv_id": arxiv_id,
        "url": (pl.get("landing_page_url") or (f"https://doi.org/{doi}" if doi else "")),
        "pdf_url": pdf_url,
        "abstract": _reconstruct_abstract(w.get("abstract_inverted_index")),
        "citations": w.get("cited_by_count"),
        "source": ["openalex"],
        "rank": rank,
    }


def openalex_search(query: str, per_page: int = 25) -> list[dict]:
    params = {
        "search": query,
        "per-page": per_page,
        "mailto": "herumyu@users.noreply.github.com",
    }
    raw = http_get("https://api.openalex.org/works", params, tries=4, timeout=45)
    items = json.loads(raw).get("results", [])
    out = []
    for rank, w in enumerate(items):
        rec = _oa_record(w, rank)
        if rec["title"]:
            out.append(rec)
    return out


def openalex_seed(seed: str, per_page: int = 5) -> list[dict]:
    params = {
        "search": seed,
        "per-page": per_page,
        "mailto": "herumyu@users.noreply.github.com",
    }
    raw = http_get("https://api.openalex.org/works", params, tries=4, timeout=45)
    items = json.loads(raw).get("results", [])
    out = []
    for rank, w in enumerate(items):
        rec = _oa_record(w, rank)
        if rec["title"]:
            out.append(rec)
    return out


# ---------------------------------------------------------------- Crossref

def crossref_search(query: str, rows: int = 25) -> list[dict]:
    """Return normalized records from Crossref (relevance sorted)."""
    params = {
        "query.bibliographic": query,
        "rows": rows,
        "select": "DOI,title,author,issued,container-title,abstract,is-referenced-by-count,type,URL,publisher,subject",
        "mailto": "herumyu@users.noreply.github.com",
    }
    raw = http_get("https://api.crossref.org/works", params, tries=4, timeout=60)
    items = json.loads(raw).get("message", {}).get("items", [])
    out = []
    for rank, it in enumerate(items):
        title = clean_text((it.get("title") or [""])[0])
        if not title:
            continue
        authors = []
        for a in it.get("author") or []:
            nm = a.get("family") or a.get("name") or ""
            gv = a.get("given") or ""
            authors.append((f"{gv} {nm}".strip()) if nm else "")
        authors = [a for a in authors if a]
        year = None
        for k in ("issued", "published-print", "published-online", "created"):
            dp = (it.get(k) or {}).get("date-parts") or []
            if dp and dp[0] and dp[0][0]:
                year = int(dp[0][0])
                break
        out.append({
            "title": title,
            "authors": authors,
            "year": year,
            "venue": clean_text((it.get("container-title") or [""])[0]) or it.get("publisher") or "",
            "type": it.get("type") or "",
            "doi": norm_doi(it.get("DOI")),
            "arxiv_id": None,
            "url": it.get("URL") or (f"https://doi.org/{norm_doi(it.get('DOI'))}" if it.get("DOI") else ""),
            "abstract": clean_text(it.get("abstract")),
            "citations": it.get("is-referenced-by-count"),
            "source": ["crossref"],
            "rank": rank,
        })
    return out


# ---------------------------------------------------------------- arXiv

def arxiv_search(query: str, max_results: int = 25) -> list[dict]:
    """arXiv API search (Atom). Caller should space calls >= 3s."""
    params = {"search_query": query, "max_results": max_results, "sortBy": "relevance"}
    raw = http_get("https://export.arxiv.org/api/query", params, tries=5, timeout=60, backoff=4.0)
    root = ET.fromstring(raw)
    out = []
    for rank, e in enumerate(root.findall("a:entry", ATOM)):
        title = clean_text(e.findtext("a:title", "", ATOM))
        if not title:
            continue
        raw_id = (e.findtext("a:id", "", ATOM) or "").split("/abs/")[-1]
        arxiv_id = re.sub(r"v\d+$", "", raw_id)
        authors = [a.findtext("a:name", "", ATOM) for a in e.findall("a:author", ATOM)]
        pub = e.findtext("a:published", "", ATOM)[:4]
        doi_el = e.find("arxiv:doi", ATOM)
        journal = e.findtext("arxiv:journal_ref", "", ATOM)
        out.append({
            "title": title,
            "authors": authors,
            "year": int(pub) if pub.isdigit() else None,
            "venue": journal or "arXiv",
            "type": "preprint",
            "doi": norm_doi(doi_el.text if doi_el is not None else None),
            "arxiv_id": arxiv_id,
            "url": f"https://arxiv.org/abs/{arxiv_id}",
            "abstract": clean_text(e.findtext("a:summary", "", ATOM)),
            "citations": None,
            "source": ["arxiv"],
            "rank": rank,
        })
    return out


def arxiv_by_ids(ids: list[str]) -> list[dict]:
    if not ids:
        return []
    params = {"id_list": ",".join(ids), "max_results": len(ids)}
    raw = http_get("https://export.arxiv.org/api/query", params, tries=5, timeout=60, backoff=4.0)
    root = ET.fromstring(raw)
    out = []
    for e in root.findall("a:entry", ATOM):
        raw_id = (e.findtext("a:id", "", ATOM) or "").split("/abs/")[-1]
        arxiv_id = re.sub(r"v\d+$", "", raw_id)
        pub = e.findtext("a:published", "", ATOM)[:4]
        out.append({
            "title": clean_text(e.findtext("a:title", "", ATOM)),
            "authors": [a.findtext("a:name", "", ATOM) for a in e.findall("a:author", ATOM)],
            "year": int(pub) if pub.isdigit() else None,
            "venue": e.findtext("arxiv:journal_ref", "", ATOM) or "arXiv",
            "type": "preprint",
            "doi": norm_doi(e.findtext("arxiv:doi", "", ATOM)),
            "arxiv_id": arxiv_id,
            "url": f"https://arxiv.org/abs/{arxiv_id}",
            "abstract": clean_text(e.findtext("a:summary", "", ATOM)),
            "citations": None,
            "source": ["arxiv"],
            "rank": None,
        })
    return out


# ---------------------------------------------------------------- merge

def merge_records(a: dict, b: dict) -> dict:
    """Merge b into a, preferring richer fields."""
    out = dict(a)
    for k in ("doi", "arxiv_id", "abstract", "venue", "year", "url"):
        if not out.get(k) and b.get(k):
            out[k] = b[k]
    if len(b.get("authors") or []) > len(out.get("authors") or []):
        out["authors"] = b["authors"]
    if b.get("citations") is not None:
        out["citations"] = max(out.get("citations") or 0, b["citations"])
    if b.get("seed") and not out.get("seed"):
        out["seed"] = b["seed"]
    out["source"] = sorted(set(out.get("source", [])) | set(b.get("source", [])))
    out["rank"] = min(x for x in [out.get("rank"), b.get("rank")] if x is not None) if (out.get("rank") is not None or b.get("rank") is not None) else None
    return out


def dedupe(records: list[dict]) -> list[dict]:
    by_doi, by_arxiv, by_title = {}, {}, {}
    out: list[dict] = []
    for r in records:
        key = None
        if r.get("doi") and r["doi"] in by_doi:
            key = by_doi[r["doi"]]
        elif r.get("arxiv_id") and r["arxiv_id"] in by_arxiv:
            key = by_arxiv[r["arxiv_id"]]
        elif title_key(r.get("title", "")) in by_title:
            key = by_title[title_key(r["title"])]
        if key is None:
            out.append(r)
            idx = len(out) - 1
        else:
            out[key] = merge_records(out[key], r)
            idx = key
        if r.get("doi"):
            by_doi[r["doi"]] = idx
        if r.get("arxiv_id"):
            by_arxiv[r["arxiv_id"]] = idx
        by_title[title_key(r["title"])] = idx
    return out
