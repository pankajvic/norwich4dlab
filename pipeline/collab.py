"""Collaboration and funding analysis from PubMed affiliations and grant lists.

Used by build.py. Every number comes from data/publications.json:
  countries   papers with at least one author affiliated to that country
  institutions papers with at least one author at that institution (top 40)
  network     co-authors on at least MIN_SHARED papers, linked when they share papers
  funders     papers acknowledging each funder (grouped into canonical names)
Affiliations are free text, so the matching is approximate; papers whose authors
list no affiliation (14 of them) are not counted.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from itertools import combinations

# country: (lat, lon, aliases)
COUNTRIES = {
    "United Kingdom": (54.0, -2.5, ["UK", "U.K.", "United Kingdom", "England", "Scotland", "Wales", "Northern Ireland", "Great Britain"]),
    "United States": (39.5, -98.4, ["USA", "U.S.A.", "United States", "US"]),
    "Netherlands": (52.2, 5.3, ["Netherlands", "The Netherlands"]),
    "Germany": (51.2, 10.4, ["Germany"]),
    "Italy": (42.8, 12.6, ["Italy"]),
    "Spain": (40.3, -3.7, ["Spain"]),
    "France": (46.6, 2.4, ["France"]),
    "Switzerland": (46.8, 8.2, ["Switzerland"]),
    "Belgium": (50.6, 4.6, ["Belgium"]),
    "Denmark": (56.0, 10.0, ["Denmark"]),
    "Sweden": (62.0, 15.0, ["Sweden"]),
    "Norway": (61.0, 9.0, ["Norway"]),
    "Finland": (64.0, 26.0, ["Finland"]),
    "Ireland": (53.2, -8.0, ["Ireland"]),
    "Austria": (47.6, 14.1, ["Austria"]),
    "Poland": (52.0, 19.4, ["Poland"]),
    "Portugal": (39.6, -8.0, ["Portugal"]),
    "Greece": (39.1, 22.0, ["Greece"]),
    "Cyprus": (35.0, 33.2, ["Cyprus"]),
    "Czechia": (49.8, 15.5, ["Czech Republic", "Czechia"]),
    "Hungary": (47.2, 19.4, ["Hungary"]),
    "Turkey": (39.0, 35.2, ["Turkey", "Türkiye"]),
    "Russia": (56.0, 38.0, ["Russia", "Russian Federation"]),
    "Canada": (56.1, -106.3, ["Canada"]),
    "Brazil": (-14.2, -51.9, ["Brazil"]),
    "Argentina": (-38.4, -63.6, ["Argentina"]),
    "Mexico": (23.6, -102.5, ["Mexico"]),
    "Chile": (-35.7, -71.5, ["Chile"]),
    "India": (21.0, 78.0, ["India"]),
    "Pakistan": (30.4, 69.3, ["Pakistan"]),
    "China": (35.9, 104.2, ["China", "P.R. China", "PR China"]),
    "Hong Kong": (22.3, 114.2, ["Hong Kong"]),
    "Taiwan": (23.7, 121.0, ["Taiwan"]),
    "Japan": (36.2, 138.3, ["Japan"]),
    "South Korea": (36.5, 127.8, ["Korea", "South Korea", "Republic of Korea"]),
    "Singapore": (1.35, 103.8, ["Singapore"]),
    "Malaysia": (4.2, 101.9, ["Malaysia"]),
    "Thailand": (15.9, 100.9, ["Thailand"]),
    "Australia": (-25.3, 133.8, ["Australia"]),
    "New Zealand": (-41.0, 174.0, ["New Zealand"]),
    "Saudi Arabia": (23.9, 45.1, ["Saudi Arabia"]),
    "United Arab Emirates": (24.0, 54.0, ["United Arab Emirates", "UAE"]),
    "Qatar": (25.3, 51.2, ["Qatar"]),
    "Israel": (31.0, 34.9, ["Israel"]),
    "Egypt": (26.8, 30.8, ["Egypt"]),
    "Iran": (32.4, 53.7, ["Iran"]),
    "Nigeria": (9.1, 8.7, ["Nigeria"]),
    "South Africa": (-30.6, 22.9, ["South Africa"]),
    "Kenya": (0.0, 37.9, ["Kenya"]),
}
US_STATES = r"\b(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)\s+\d{5}"
UK_HINT = r"\b(London|Norwich|Norfolk|Leeds|Sheffield|Oxford|Cambridge|Manchester|Liverpool|Birmingham|Leicester|Glasgow|Edinburgh|Bristol|Newcastle|Nottingham|Southampton|Cardiff|Belfast|NHS)\b"
ALIAS = sorted(((a, c) for c, (_, _, al) in COUNTRIES.items() for a in al), key=lambda x: -len(x[0]))
INST_RX = re.compile(r"(Universit\w*|Hospital|Institute|Institut|College|School of|Centre|Center|Clinic|Klinik|Foundation Trust|Medical Center|Heart Centre)", re.I)
NORWICH = (52.62, 1.24)
MIN_SHARED = 4

FUNDER_GROUPS = [
    ("Wellcome Trust", r"wellcome"),
    ("British Heart Foundation", r"british heart|\bbhf\b"),
    ("NIHR", r"nihr|national institute for health (and care )?research|national institute of health rese|department of health|dhsc"),
    ("Medical Research Council", r"medical research council|\bmrc\b"),
    ("Norfolk Heart Trust", r"norfolk heart"),
    ("Edwards Lifesciences", r"edwards"),
    ("US National Institutes of Health", r"\bnih\b|nhlbi|nci |ninds|national institutes of health"),
    ("China Scholarship Council", r"china scholarship"),
    ("Sheffield Hospitals Charity", r"sheffield hospitals charity"),
    ("Heart Research UK", r"heart research uk"),
]


def country_of(aff: str) -> str | None:
    tail = aff.split(";")[0]
    tail = re.sub(r"\S+@\S+", "", tail).strip(" .")
    for alias, c in ALIAS:
        if re.search(r"(^|[\s,(])" + re.escape(alias) + r"([\s.,)]|$)", tail[-60:]):
            return c
    if re.search(US_STATES, tail):
        return "United States"
    if re.search(UK_HINT, tail):
        return "United Kingdom"
    return None


def institution_of(aff: str) -> str | None:
    parts = [p.strip() for p in re.sub(r"\S+@\S+", "", aff).split(",")]
    for p in parts:
        if re.search(r"Universit|Institut|College", p, re.I) and len(p) < 90:
            return p.strip(" .")
    for p in parts:
        if INST_RX.search(p) and not re.match(r"(Department|Division|Faculty|Unit|Section)\b", p, re.I) and len(p) < 90:
            return p.strip(" .")
    return None


def _norm_inst(name: str) -> str:
    n = re.sub(r"^The\s+", "", name)
    n = re.sub(r"\s+", " ", n)
    rules = [
        (r"east anglia|\bUEA\b", "University of East Anglia"),
        (r"norfolk and norwich", "Norfolk and Norwich University Hospitals"),
        (r"leeds institute (of|for) cardiovascular|LICAMM|university of leeds", "University of Leeds"),
        (r"leeds teaching", "Leeds Teaching Hospitals"),
        (r"leiden university medical cent", "Leiden University Medical Center"),
        (r"sheffield teaching|royal hallamshire|northern general", "Sheffield Teaching Hospitals"),
        (r"university of sheffield", "University of Sheffield"),
        (r"national heart research institute singapore|national heart cent(re|er) singapore", "National Heart Centre Singapore"),
        (r"national university of singapore", "National University of Singapore"),
        (r"barts|william harvey|queen mary", "Barts / Queen Mary University of London"),
        (r"minneapolis heart", "Minneapolis Heart Institute"),
        (r"national institute for health", ""),
    ]
    for rx, canon in rules:
        if re.search(rx, n, re.I):
            return canon
    return n


def analyse(papers: list[dict]) -> dict:
    by_country = Counter()
    by_inst = Counter()
    inst_country = {}
    author_papers = defaultdict(set)
    author_country = defaultdict(Counter)
    for p in papers:
        cs, ins = set(), set()
        for name, affs in zip(p["authors"], p.get("affiliations", [])):
            author_papers[name].add(p["pmid"])
            for a in affs:
                c = country_of(a)
                if c:
                    cs.add(c)
                    author_country[name][c] += 1
                i = institution_of(a)
                i = _norm_inst(i) if i else None
                if i:
                    ins.add(i)
                    if c:
                        inst_country.setdefault(i, c)
        by_country.update(cs)
        by_inst.update(ins)

    countries = [{"name": c, "papers": n, "lat": COUNTRIES[c][0], "lng": COUNTRIES[c][1]}
                 for c, n in by_country.most_common()]
    institutions = [{"name": i, "papers": n, "country": inst_country.get(i, "")} for i, n in by_inst.most_common(200)]

    # co-author network: people on >= MIN_SHARED of the papers, links weighted by shared papers
    core = {a: s for a, s in author_papers.items() if len(s) >= MIN_SHARED}
    nodes = [{"id": a, "papers": len(s), "country": (author_country[a].most_common(1) or [("", 0)])[0][0]} for a, s in core.items()]
    links = []
    for a, b in combinations(sorted(core), 2):
        shared = len(core[a] & core[b])
        if shared >= 2:
            links.append({"source": a, "target": b, "value": shared})

    funders = Counter()
    for p in papers:
        got = set()
        for g in p.get("grants", []):
            for name, rx in FUNDER_GROUPS:
                if re.search(rx, g, re.I):
                    got.add(name)
                    break
            else:
                got.add(g)
        funders.update(got)

    return {"countries": countries, "institutions": institutions, "nodes": nodes, "links": links,
            "home": {"lat": NORWICH[0], "lng": NORWICH[1]},
            "funders_papers": funders.most_common(),
            "with_affiliations": sum(1 for p in papers if any(p.get("affiliations", []))),
            "international": sum(1 for p in papers if any(country_of(a) not in (None, "United Kingdom")
                                                            for affs in p.get("affiliations", []) for a in affs))}


if __name__ == "__main__":
    import json
    from pathlib import Path
    P = json.loads((Path(__file__).resolve().parent.parent / "data" / "publications.json").read_text("utf-8"))["papers"]
    r = analyse(P)
    print("countries", len(r["countries"]), r["countries"][:15])
    print("international papers", r["international"], "of", r["with_affiliations"])
    print("institutions", [(i["name"], i["papers"]) for i in r["institutions"][:20]])
    print("nodes", len(r["nodes"]), "links", len(r["links"]))
    print("funders", r["funders_papers"][:12])
