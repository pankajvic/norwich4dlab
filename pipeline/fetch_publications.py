"""Fetch the lab's publication record and its metrics.

Source of truth: Pankaj Garg's public My NCBI bibliography. Every run:
  1. reads every page of the My NCBI list and collects the PMIDs;
  2. pulls metadata and abstracts from PubMed (E-utilities);
  3. pulls citation counts, and citations by year, from OpenAlex;
  4. pulls Altmetric attention scores when ALTMETRIC_API_KEY is set
     (Altmetric has required a key for every request since 10 November 2025);
  5. writes data/publications.json and appends today's totals to
     data/metrics_history.csv, so that growth over time is recorded.

Run:  python pipeline/fetch_publications.py
Fails loudly if the bibliography returns fewer PMIDs than it reports, so a
half-read list never overwrites a good one.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MYNCBI = "https://www.ncbi.nlm.nih.gov/myncbi/1NQJa8wIuyFQa/bibliography/public/"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
OPENALEX = "https://api.openalex.org/works"
ALTMETRIC = "https://api.altmetric.com/v1/pmid/{}"
UA = {"User-Agent": "Norwich4DLab-site/1.0 (publication sync)"}
MAILTO = os.environ.get("OPENALEX_MAILTO", "")  # optional: polite pool


def get(url: str, **kw) -> requests.Response:
    for attempt in range(5):
        r = requests.get(url, headers=UA, timeout=60, **kw)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 + attempt * 3)
            continue
        return r
    r.raise_for_status()
    return r


def myncbi_pmids() -> list[str]:
    first = get(MYNCBI).text
    total = int(re.search(r'total-count">\s*(\d+)', first).group(1))
    pages = int(re.search(r'totalPages">\s*(\d+)', first).group(1))
    seen: list[str] = []
    for page in range(1, pages + 1):
        html = first if page == 1 else get(MYNCBI, params={"page": page}).text
        for pmid in re.findall(r"pubmed/(\d+)", html):
            if pmid not in seen:
                seen.append(pmid)
        time.sleep(0.4)
    # Some citations (books, preprints) have no PMID; allow a small shortfall only.
    if len(seen) < total * 0.9:
        sys.exit(f"My NCBI reported {total} citations but only {len(seen)} PMIDs were read; not overwriting.")
    print(f"My NCBI: {total} citations, {len(seen)} with PMIDs")
    return seen


def pubmed_records(pmids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(pmids), 100):
        chunk = pmids[i:i + 100]
        xml = requests.post(f"{EUTILS}/efetch.fcgi", data={"db": "pubmed", "id": ",".join(chunk), "retmode": "xml"},
                            headers=UA, timeout=120).text
        root = ET.fromstring(xml)
        for art in root.iter("PubmedArticle"):
            mc = art.find("MedlineCitation")
            pmid = mc.findtext("PMID")
            a = mc.find("Article")
            title = "".join(a.find("ArticleTitle").itertext()).strip()
            abstract = " ".join(
                ((t.get("Label") + ": ") if t.get("Label") else "") + "".join(t.itertext()).strip()
                for t in a.findall("Abstract/AbstractText"))
            authors, affils = [], []
            for au in a.findall("AuthorList/Author"):
                if au.findtext("CollectiveName"):
                    authors.append(au.findtext("CollectiveName"))
                    affils.append([])
                elif au.findtext("LastName"):
                    authors.append(f"{au.findtext('LastName')} {au.findtext('Initials') or ''}".strip())
                    affils.append([" ".join("".join(x.itertext()).split()) for x in au.findall("AffiliationInfo/Affiliation")])
            grants = sorted({(g.findtext("Agency") or "").strip() for g in a.findall("GrantList/Grant")} - {""})
            journal = a.findtext("Journal/ISOAbbreviation") or a.findtext("Journal/Title") or ""
            jfull = a.findtext("Journal/Title") or journal
            year = (a.findtext("Journal/JournalIssue/PubDate/Year")
                    or (a.findtext("Journal/JournalIssue/PubDate/MedlineDate") or "")[:4])
            month = a.findtext("Journal/JournalIssue/PubDate/Month") or ""
            ad = a.find("ArticleDate")
            if ad is not None:
                date = f"{ad.findtext('Year')}-{ad.findtext('Month')}-{ad.findtext('Day')}"
            else:
                date = f"{year}-01-01" if year else ""
            if not year and date:
                year = date[:4]
            doi = ""
            for aid in art.findall("PubmedData/ArticleIdList/ArticleId"):
                if aid.get("IdType") == "doi":
                    doi = (aid.text or "").strip()
            pmcid = next((aid.text for aid in art.findall("PubmedData/ArticleIdList/ArticleId")
                          if aid.get("IdType") == "pmc"), "")
            ptypes = [p.text for p in a.findall("PublicationTypeList/PublicationType") if p.text]
            mesh = [m.findtext("DescriptorName") for m in mc.findall("MeshHeadingList/MeshHeading")]
            kws = [k.text for k in mc.findall("KeywordList/Keyword") if k.text]
            out[pmid] = {
                "pmid": pmid, "title": title, "abstract": abstract, "authors": authors,
                "journal": journal, "journal_full": jfull, "year": int(year) if year.isdigit() else None,
                "month": month, "date": date, "doi": doi, "pmcid": pmcid or "",
                "types": ptypes, "mesh": [m for m in mesh if m], "keywords": kws,
                "affiliations": affils, "grants": grants,
            }
        time.sleep(0.4)
    return out


def openalex(pmids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(pmids), 50):
        chunk = pmids[i:i + 50]
        params = {"filter": "pmid:" + "|".join(chunk), "per-page": 50,
                  "select": "ids,cited_by_count,counts_by_year,fwci,citation_normalized_percentile,open_access"}
        if MAILTO:
            params["mailto"] = MAILTO
        r = get(OPENALEX, params=params)
        r.raise_for_status()
        for w in r.json().get("results", []):
            pm = (w.get("ids") or {}).get("pmid", "").rsplit("/", 1)[-1]
            if pm:
                pct = w.get("citation_normalized_percentile") or {}
                out[pm] = {
                    "cited_by": w.get("cited_by_count", 0),
                    "by_year": {str(c["year"]): c["cited_by_count"] for c in w.get("counts_by_year", [])},
                    "fwci": w.get("fwci"),
                    "top10": bool(pct.get("is_in_top_10_percent")),
                    "oa": (w.get("open_access") or {}).get("is_oa", False),
                }
        time.sleep(0.3)
    return out


def altmetric(pmids: list[str]) -> dict[str, dict]:
    key = os.environ.get("ALTMETRIC_API_KEY", "").strip()
    if not key:
        print("Altmetric: no ALTMETRIC_API_KEY set; scores kept from the last run (badges stay live on the site).")
        return {}
    out: dict[str, dict] = {}
    for pm in pmids:
        r = get(ALTMETRIC.format(pm), params={"key": key})
        if r.status_code == 200:
            j = r.json()
            out[pm] = {"score": round(j.get("score", 0), 1), "news": j.get("cited_by_msm_count", 0),
                       "posts": j.get("cited_by_posts_count", 0), "policy": j.get("cited_by_policies_count", 0),
                       "readers": int((j.get("readers") or {}).get("mendeley", 0) or 0),
                       "url": j.get("details_url", "")}
        time.sleep(1.05)
    print(f"Altmetric: {len(out)} papers with attention data")
    return out


def main() -> None:
    DATA.mkdir(exist_ok=True)
    prev_path = DATA / "publications.json"
    prev = {p["pmid"]: p for p in json.loads(prev_path.read_text("utf-8"))["papers"]} if prev_path.exists() else {}

    pmids = myncbi_pmids()
    recs = pubmed_records(pmids)
    oa = openalex(pmids)
    am = altmetric(pmids)

    papers = []
    for pm in pmids:
        if pm not in recs:
            continue
        p = recs[pm]
        p["citations"] = oa.get(pm, {}).get("cited_by", prev.get(pm, {}).get("citations", 0))
        p["citations_by_year"] = oa.get(pm, {}).get("by_year", prev.get(pm, {}).get("citations_by_year", {}))
        p["fwci"] = oa.get(pm, {}).get("fwci")
        p["top10"] = oa.get(pm, {}).get("top10", False)
        p["open_access"] = oa.get(pm, {}).get("oa", False)
        p["altmetric"] = am.get(pm) or prev.get(pm, {}).get("altmetric")
        p["first_seen"] = prev.get(pm, {}).get("first_seen", dt.date.today().isoformat())
        papers.append(p)
    papers.sort(key=lambda p: (p.get("date") or ""), reverse=True)

    out = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
           "source": MYNCBI, "count": len(papers), "papers": papers}
    prev_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")

    # Daily totals: the only way to show true cumulative growth of attention over time.
    hist = DATA / "metrics_history.csv"
    new = not hist.exists()
    with hist.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "papers", "citations", "altmetric_total", "news_mentions", "policy_mentions"])
        today = dt.date.today().isoformat()
        rows = list(csv.reader(hist.open(encoding="utf-8"))) if not new else []
        if not any(r and r[0] == today for r in rows):
            alt = [p["altmetric"] for p in papers if p.get("altmetric")]
            sch = DATA / "scholar.json"
            total = json.loads(sch.read_text("utf-8"))["total"] if sch.exists() else sum(p["citations"] for p in papers)
            w.writerow([today, len(papers), total,
                        round(sum(a["score"] for a in alt), 1) if alt else "",
                        sum(a["news"] for a in alt) if alt else "", sum(a["policy"] for a in alt) if alt else ""])
    print(f"Wrote {len(papers)} papers; {sum(p['citations'] for p in papers)} citations (OpenAlex)")


if __name__ == "__main__":
    main()
