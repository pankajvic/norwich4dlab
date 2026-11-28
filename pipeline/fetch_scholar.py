"""Read citation figures from Pankaj Garg's Google Scholar profile.

The site uses Google Scholar for citations, as the investigator prefers. One request
a day to the public profile page (allowed by scholar.google.com/robots.txt; paging
with cstart is not, so only the profile's first 100 papers carry per-paper counts).

Writes data/scholar.json: total citations, citations since five years ago, citations
received in each year, and per-paper counts for the listed papers. If Google refuses
the request (it sometimes shows a CAPTCHA to automated clients), the previous file is
kept and the run continues: figures are then at most a few days old, never invented.

Run:  python pipeline/fetch_scholar.py
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "scholar.json"
USER = "sLtSJawAAAAJ"
URL = f"https://scholar.google.com/citations?hl=en&user={USER}&pagesize=100"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
      "Accept-Language": "en-GB,en;q=0.9"}


def parse(t: str) -> dict:
    stats = [int(x) for x in re.findall(r'class="gsc_rsb_std">(\d+)', t)]
    if len(stats) < 2:
        raise ValueError("no citation table on the page (blocked or layout changed)")
    years = [int(y) for y in re.findall(r'class="gsc_g_t"[^>]*>(\d{4})<', t)]
    # bars can be missing for a year with no citations; each bar carries its year in the style's z-index order,
    # so read bars with their own href year where present
    bars = re.findall(r'<a href="[^"]*as_ylo=(\d{4})[^"]*" class="gsc_g_a"[^>]*><span class="gsc_g_al">(\d+)</span>', t)
    per_year = {int(y): int(v) for y, v in bars} if bars else dict(zip(years, [int(v) for v in re.findall(r'class="gsc_g_al">(\d+)<', t)]))
    papers = []
    for row in re.findall(r'<tr class="gsc_a_tr">(.*?)</tr>', t, re.S):
        title = re.search(r'class="gsc_a_at">([^<]+)</a>', row)
        cites = re.search(r'class="gsc_a_ac gs_ibl"[^>]*>(\d*)<', row)
        year = re.search(r'class="gsc_a_h gsc_a_hc gs_ibl">(\d{4})<', row)
        if title:
            papers.append({"title": html.unescape(title.group(1)), "citations": int(cites.group(1) or 0) if cites else 0,
                           "year": int(year.group(1)) if year else None})
    return {"source": URL.replace("&pagesize=100", ""), "fetched": dt.date.today().isoformat(),
            "total": stats[0], "since_label": re.search(r'class="gsc_rsb_sth">(Since \d{4})', t).group(1) if re.search(r'class="gsc_rsb_sth">(Since \d{4})', t) else "",
            "since": stats[1], "per_year": {str(k): v for k, v in sorted(per_year.items())}, "papers": papers}


def main() -> int:
    try:
        r = requests.get(URL, headers=UA, timeout=60)
        r.raise_for_status()
        data = parse(r.text)
    except Exception as e:  # keep the last good figures; never fail the whole daily run for this
        print(f"::warning::Google Scholar not read ({e}); keeping figures from {json.loads(OUT.read_text('utf-8'))['fetched'] if OUT.exists() else 'nowhere'}")
        return 0
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    print(f"Scholar: {data['total']:,} citations; {len(data['papers'])} papers listed; years {min(data['per_year'])}-{max(data['per_year'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
