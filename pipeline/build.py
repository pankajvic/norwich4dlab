"""Build the Norwich 4D Lab website into site/.

Inputs
  data/publications.json   written daily by fetch_publications.py
  data/metrics_history.csv one row a day of running totals
  data/site.yaml           team, awards, media, socials (edit by hand)
  content/pages/*.html     page bodies; first line is a JSON comment with title, description, path
  content/blog/posts/*.html published blog posts (YYYY-MM-DD-slug.html)

Shortcodes inside page bodies
  [[pmid:12345678]]   citation chip (the build fails if the PMID is not in the bibliography)
  [[clip:name]]       looping MRI animation from static/media
  [[stat:key]]        live number (papers, citations, hindex, i10, top10, years, firstyear, citations_this_year)
  [[papers:theme:6]]  latest papers in a theme ("all" for every theme)
  [[team]] [[alumni]] [[collaborators]] [[awards]] [[awards:highlight]] [[funding]] [[videos]] [[press]]
  [[blog:3]]          latest blog posts

Run:  python pipeline/build.py
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import math
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import collab as COLLAB_MOD

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
DATA = ROOT / "data"
CONTENT = ROOT / "content"
SITE = yaml.safe_load((DATA / "site.yaml").read_text("utf-8"))
DOMAIN = SITE["domain"].rstrip("/")


def clean(path: str) -> str:
    """Clean address for an output file: foo.html -> /foo, patients/index.html -> /patients/ (Cloudflare Pages maps them)."""
    p = "/" + path.lstrip("/")
    if p.endswith("/index.html"):
        return p[:-10]
    return p[:-5] if p.endswith(".html") else p


def clean_links(text: str) -> str:
    """Rewrite links to the site's own .html pages (written in content or data) to clean addresses."""
    rx = r'href="(?:' + re.escape(DOMAIN) + r')?(/(?!static/)[^"#?]*\.html)([#?][^"]*)?"'
    return re.sub(rx, lambda m: f'href="{clean(m.group(1))}{m.group(2) or ""}"', text)

PUBS = json.loads((DATA / "publications.json").read_text("utf-8"))
PAPERS = PUBS["papers"]
BY_PMID = {p["pmid"]: p for p in PAPERS}
SCHOLAR = json.loads((DATA / "scholar.json").read_text("utf-8")) if (DATA / "scholar.json").exists() else None


def _key(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", t.lower())[:80]


# Per-paper citations: Google Scholar where the paper is on the profile page (its top 100), otherwise OpenAlex.
if SCHOLAR:
    _gs = {_key(x["title"]): x["citations"] for x in SCHOLAR["papers"]}
    for _p in PAPERS:
        _c = _gs.get(_key(_p["title"]))
        if _c is not None and _c >= _p["citations"]:
            _p["citations"], _p["cite_src"] = _c, "Google Scholar"
COLLAB = COLLAB_MOD.analyse(PAPERS)
PRESS = yaml.safe_load((DATA / "press.yaml").read_text("utf-8")) if (DATA / "press.yaml").exists() else {"stories": [], "videos": []}


def _pslug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:70]


def press_card(it: dict, i: int, big: bool = False) -> str:
    d = dt.date.fromisoformat(str(it["date"]))
    snap = ROOT / "static" / "press" / f"{_pslug(it['outlet'] + '-' + it['title'])}.jpg"
    img = (f'<img src="/static/press/{snap.name}" alt="{esc(it["title"])}" loading="lazy">' if snap.exists() and not it.get("no_snapshot")
           else f'<div class="clip-text"><b>{esc(it["outlet"])}</b><span>{esc(it["title"])}</span></div>')
    tilt = [-2.6, 1.8, -1.2, 2.4, -0.6, 1.1][i % 6]
    return (f'<a class="clipping{" big" if big else ""}" style="--tilt:{tilt}deg" href="{esc(it["url"])}" target="_blank" rel="noopener" data-story="{esc(it["story"])}">'
            f'<div class="paper">{img}</div><div class="cap"><span class="outlet">{esc(it["outlet"])}</span>'
            f'<span class="when">{d.strftime("%B %Y")}</span><b>{esc(it["title"])}</b></div></a>')

TODAY = dt.date.today()
esc = html.escape

# ---------------------------------------------------------------- themes
# Eight categorical slots, validated for the dark surface (dataviz validator, all checks pass).
THEMES = [
    ("4D flow", "#3987e5", r"4d flow|four-dimensional|4-dimensional|flow cmr|flow mri|kinetic energy|vorte|haemodynamic force|hemodynamic force|streamline|phase.contrast|flow imaging"),
    ("Heart failure", "#d95926", r"heart failure|hfpef|hfref|filling pressure|wedge|pcwp|diastolic|pulmonary hypertension|congestion"),
    ("Structural interventions", "#199e70", r"valv|stenosis|regurgitation|tavi|tavr|savr|mitral|tricuspid|transcatheter|edge-to-edge|teer|valve-in-valve|left atrial appendage|structural"),
    ("Artificial intelligence", "#c98500", r"artificial intelligence|deep learning|machine learning|neural network|automated|automatic|segmentation|\bai\b|convolutional"),
    ("Heart ageing", "#d55181", r"uk biobank|ageing|aging|age-related|age- and sex|older adults|elderly|sex differen|sex-specific|sex-related|women|healthy volunteers|normal values|reference values|reference ranges"),
    ("Atrial fibrillation", "#0ca30c", r"atrial fibrillation|arrhythm|ablation|electrophysiolog|left atri|atrial function|atrial strain"),
    ("Coronary disease", "#9085e9", r"coronary|myocardial infarction|ischaemi|ischemi|perfusion|angiograph|stemi|infarct"),
    ("Tissue mapping", "#e66767", r"t1 mapping|t2 mapping|\bt1\b|\bt2\b|extracellular volume|\becv\b|late gadolinium|\blge\b|fibrosis|amyloid|cardiomyopath|myocarditis|scar"),
]
THEME_COLOUR = {t: c for t, c, _ in THEMES}
THEME_BLURB = {
    "4D flow": "Following blood through every chamber and valve across the heartbeat.",
    "Heart failure": "Measuring pressure inside the heart without a catheter.",
    "Structural interventions": "Valve disease and transcatheter treatment: who needs it, when, and how well it works.",
    "Artificial intelligence": "Automated analysis that turns hours of measurement into seconds.",
    "Heart ageing": "How the heart changes with age and sex, and what healthy looks like.",
    "Atrial fibrillation": "How the upper chambers, pressures and rhythm interact.",
    "Coronary disease": "Blood supply to the heart muscle, and what happens after a heart attack.",
    "Tissue mapping": "T1, ECV and scar imaging to characterise the heart muscle itself.",
}
OTHER = ("Other", "#8a7f80")


def classify(p: dict) -> list[str]:
    text = " ".join([p["title"], p["title"], p.get("abstract", ""), " ".join(p.get("mesh", [])), " ".join(p.get("keywords", []))]).lower()
    scores = []
    for name, _, rx in THEMES:
        n = len(re.findall(rx, text))
        n += 3 * len(re.findall(rx, p["title"].lower()))
        if n:
            scores.append((n, name))
    scores.sort(reverse=True)
    if not scores:
        return ["Other"]
    top = scores[0][0]
    # a second or third theme only when it is a substantial part of the paper, not a passing mention
    return [scores[0][1]] + [n for s, n in scores[1:3] if s >= max(4, 0.45 * top)]


for p in PAPERS:
    p["themes"] = classify(p)
    p["theme"] = p["themes"][0]

# ---------------------------------------------------------------- stats
cites = sorted((p["citations"] for p in PAPERS), reverse=True)
H = sum(1 for i, c in enumerate(cites, 1) if c >= i)
years = sorted({p["year"] for p in PAPERS if p["year"]})
STATS = {
    "papers": len(PAPERS),
    "citations": SCHOLAR["total"] if SCHOLAR else sum(cites),
    "hindex": H,
    "i10": sum(1 for c in cites if c >= 10),
    "top10": sum(1 for p in PAPERS if p.get("top10")),
    "firstyear": years[0],
    "years": TODAY.year - years[0],
    "citations_this_year": int(SCHOLAR["per_year"].get(str(TODAY.year), 0)) if SCHOLAR else 0,
    "citations_since": SCHOLAR["since"] if SCHOLAR else 0,
    "papers_this_year": sum(1 for p in PAPERS if p["year"] == TODAY.year),
    "awards": len(SITE["awards"]),
    "student_awards": sum(1 for a in SITE["awards"] if a.get("student")),
    "media": SITE["media"]["reach"]["mentions"],
    "countries": SITE["media"]["reach"]["countries"],
}

# ---------------------------------------------------------------- icons
ICON = {
    "x": '<svg viewBox="0 0 24 24"><path d="M18.2 2.3h3.4l-7.4 8.4 8.7 11.5h-6.8l-5.3-7-6.1 7H1.3l7.9-9L.9 2.3h7l4.8 6.4zm-1.2 17.9h1.9L7 4.2H5z"/></svg>',
    "pubmed": '<svg viewBox="0 0 24 24"><path d="M4 3h11l5 5v13H4zm10 1.5V9h4.5M7 13h10v1.6H7zm0 3.4h10V18H7zm0-6.8h6v1.6H7z"/></svg>',
    "orcid": '<svg viewBox="0 0 24 24"><path d="M12 1a11 11 0 1 0 0 22 11 11 0 0 0 0-22zM8.2 17.4H6.6V8.3h1.6zM7.4 7.1a1 1 0 1 1 0-2 1 1 0 0 1 0 2zm10 5.7c0 2.7-1.8 4.6-4.6 4.6h-3.3V8.3h3.3c2.8 0 4.6 1.9 4.6 4.5zm-1.7 0c0-1.9-1.1-3.1-3-3.1h-1.6v6.2h1.6c1.9 0 3-1.3 3-3.1z"/></svg>',
    "uea": '<svg viewBox="0 0 24 24"><path d="M12 2 1 8l11 6 9-4.9V16h2V8zM5 12.5V16c0 2 3.1 4 7 4s7-2 7-4v-3.5l-7 3.8z"/></svg>',
    "linkedin": '<svg viewBox="0 0 24 24"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05C20.6 8.65 21 11.2 21 14.5V21h-4v-5.8c0-1.4 0-3.2-1.95-3.2S12.8 13.5 12.8 15.1V21H9z"/></svg>',
    "youtube": '<svg viewBox="0 0 24 24"><path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12a31 31 0 0 0 .5 4.8 3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .5-4.8 31 31 0 0 0-.5-4.8zM9.7 15.1V8.9L15.8 12z"/></svg>',
    "scholar": '<svg viewBox="0 0 24 24"><path d="M12 2 1 9.5l4.5 3.1A7 7 0 0 1 12 9a7 7 0 0 1 6.5 3.6L23 9.5zM12 11a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z"/></svg>',
    "award": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="9" r="6"/><path d="M8.5 14 7 22l5-3 5 3-1.5-8"/></svg>',
}
LOGO = '<img class="logo-mark" src="/static/img/logo-mark.png" alt="" width="44" height="44">'  # original 4D Lab heart-in-circle

NAV = [("/", "Home"), (None, "Research", [("/research", "Research themes"), ("/structural-interventions", "Structural interventions"), ("/4d-flow-mri", "4D flow MRI")]), ("/team", "Team"),
       ("/publications", "Publications"), ("/impact", "Impact"),
       (None, "Partners", [("/collaborators", "Collaborators worldwide"), ("/funders", "Funders")]),
       ("/patients/", "Patients"),
       (None, "Study with us", [("/mres", "Masters of Research"), ("/phd", "PhD and fellowships")]),
       ("/blog/", "Blog"), ("/media", "Media"), ("/contact", "Contact")]

# ---------------------------------------------------------------- schema.org
ORG = {
    "@type": ["ResearchOrganization", "MedicalOrganization"],
    "@id": DOMAIN + "/#lab",
    "name": "Norwich 4D Lab",
    "alternateName": ["4D Lab Norwich", "Norwich 4DLab", "4DLAB"],
    "url": DOMAIN + "/",
    "logo": DOMAIN + "/static/img/logo.png",
    "description": SITE["summary"],
    "foundingDate": "2020-11",
    "founder": {"@id": DOMAIN + "/#pankaj-garg"},
    "parentOrganization": [{"@type": "CollegeOrUniversity", "name": "University of East Anglia", "url": "https://www.uea.ac.uk/"},
                           {"@type": "Hospital", "name": "Norfolk and Norwich University Hospitals NHS Foundation Trust", "url": "https://www.nnuh.nhs.uk/"}],
    "address": {"@type": "PostalAddress", "streetAddress": "Bob Champion Research and Education Building, Rosalind Franklin Road", "addressLocality": "Norwich", "addressRegion": "Norfolk", "postalCode": "NR4 7UQ", "addressCountry": "GB"},
    "areaServed": ["Norwich", "Norfolk", "East of England", "United Kingdom"],
    "knowsAbout": ["4D flow MRI", "Cardiac MRI", "Cardiovascular magnetic resonance", "Heart failure", "HFpEF", "Valvular heart disease", "Aortic stenosis", "Atrial fibrillation", "Artificial intelligence in cardiac imaging", "Cardiac physiology", "Haemodynamics", "Cardiology research in Norwich"],
    "award": [f'{a["title"]}, {a["body"]} ({a["year"]})' for a in SITE["awards"] if a.get("lab") or a.get("student")],
    "sameAs": [s["url"] for s in SITE["socials"] if "Lab" in s["label"] or "4D" in s["label"]],
}
PERSON = {
    "@type": "Person",
    "@id": DOMAIN + "/#pankaj-garg",
    "name": "Pankaj Garg",
    "honorificPrefix": "Dr",
    "honorificSuffix": SITE["pi"]["honorifics"],
    "jobTitle": "Associate Professor in Cardiovascular Medicine and Consultant Cardiologist",
    "description": "Cardiologist and cardiac MRI and 4D flow MRI specialist in Norwich, UK. Founder of the Norwich 4D Lab at the University of East Anglia.",
    "image": DOMAIN + "/static/media/lab-3.jpg",
    "url": DOMAIN + "/pankaj-garg",
    "worksFor": [{"@type": "CollegeOrUniversity", "name": "University of East Anglia"}, {"@type": "Hospital", "name": "Norfolk and Norwich University Hospitals"}],
    "affiliation": {"@id": DOMAIN + "/#lab"},
    "alumniOf": ["University of Leeds", "University of Sheffield", "Moscow Medical Academy", "University of Dundee"],
    "knowsAbout": ORG["knowsAbout"],
    "identifier": [{"@type": "PropertyValue", "propertyID": "ORCID", "value": SITE["pi"]["orcid"]}],
    "award": [f'{a["title"]}, {a["body"]} ({a["year"]})' for a in SITE["awards"]],
    "sameAs": ["https://orcid.org/" + SITE["pi"]["orcid"], "https://x.com/HeartinMagnet",
               "https://research-portal.uea.ac.uk/en/persons/pankaj-garg/",
               "https://www.ncbi.nlm.nih.gov/myncbi/1NQJa8wIuyFQa/bibliography/public/",
               "https://www.researchgate.net/profile/Pankaj_Garg2",
               "https://scholar.google.com/citations?user=sLtSJawAAAAJ"],
}
WEBSITE = {"@type": "WebSite", "@id": DOMAIN + "/#website", "url": DOMAIN + "/", "name": "Norwich 4D Lab",
           "publisher": {"@id": DOMAIN + "/#lab"}, "inLanguage": "en-GB"}


# ---------------------------------------------------------------- helpers
def authors_short(p: dict, n: int = 6) -> str:
    a = p["authors"]
    out = [f"<b>{esc(x)}</b>" if x.startswith("Garg P") else esc(x) for x in a[:n]]
    if len(a) > n:
        out.append("et al.")
        if not any(x.startswith("Garg P") for x in a[:n]) and any(x.startswith("Garg P") for x in a):
            out[-1] = "… <b>Garg P</b>"
    return ", ".join(out)


def paper_url(p: dict) -> str:
    return f"https://doi.org/{p['doi']}" if p["doi"] else f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/"


def chip(pmid: str) -> str:
    p = BY_PMID.get(pmid)
    if not p:
        raise SystemExit(f"[[pmid:{pmid}]] is not in the My NCBI bibliography")
    first = p["authors"][0].split()[0] if p["authors"] else ""
    label = f'{first}{" et al." if len(p["authors"]) > 1 else ""}, {esc(p["journal"])} {p["year"]}'
    return (f'<a class="cite" href="https://pubmed.ncbi.nlm.nih.gov/{pmid}/" target="_blank" rel="noopener" '
            f'title="{esc(p["title"])}">{label}<span class="visually-hidden"> (opens in new tab)</span></a>')


def paper_li(p: dict, badge: bool = False) -> str:
    th = "".join(f'<span class="pill" style="--c:{THEME_COLOUR.get(t, OTHER[1])}">{esc(t)}</span>' for t in p["themes"][:2])
    links = [f'<a href="https://pubmed.ncbi.nlm.nih.gov/{p["pmid"]}/" target="_blank" rel="noopener">PubMed</a>']
    if p["doi"]:
        links.append(f'<a href="https://doi.org/{esc(p["doi"])}" target="_blank" rel="noopener">Journal</a>')
    if p.get("pmcid"):
        links.append(f'<a href="https://pmc.ncbi.nlm.nih.gov/articles/{p["pmcid"]}/" target="_blank" rel="noopener">Free full text</a>')
    cite = f'<span class="cites" title="Citations ({p.get('cite_src', 'OpenAlex')})">{p["citations"]} citations</span>' if p["citations"] else ""
    top = '<span class="top10" title="Among the top 10% most-cited papers of its field and year (OpenAlex)">Top 10%</span>' if p.get("top10") else ""
    alt = (f'<div class="altmetric-embed" data-badge-type="donut" data-badge-popover="left" data-hide-no-mentions="true" data-pmid="{p["pmid"]}"></div>'
           if badge else "")
    return (f'<li class="paper" data-theme="{esc("|".join(p["themes"]))}" data-year="{p["year"]}" data-cites="{p["citations"]}" data-date="{p["date"]}">'
            f'<div class="paper-main"><a class="paper-title" href="{paper_url(p)}" target="_blank" rel="noopener">{esc(p["title"])}</a>'
            f'<div class="paper-authors">{authors_short(p)}</div>'
            f'<div class="paper-meta"><i>{esc(p["journal"])}</i> {p["year"]} {th} {top} {cite} <span class="links">{" · ".join(links)}</span></div></div>{alt}</li>')


def clip(name: str, caption: str | None = None, cls: str = "figure") -> str:
    src = ROOT / "static" / "media" / f"{name}.mp4"
    if not src.exists():
        raise SystemExit(f"[[clip:{name}]] has no static/media/{name}.mp4")
    import importlib.util
    spec = importlib.util.spec_from_file_location("im", ROOT / "pipeline" / "import_media.py")
    caps = {}
    try:
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); caps = {k: v[1] for k, v in m.CLIPS.items()}
    except Exception:
        pass
    cap = caption or caps.get(name, "")
    return (f'<figure class="{cls}"><video class="clip" muted loop playsinline preload="none" '
            f'poster="/static/media/{name}.webp" aria-label="{esc(cap)}"><source src="/static/media/{name}.mp4" type="video/mp4"></video>'
            f'<figcaption>{esc(cap)}</figcaption></figure>')


def person_card(m: dict) -> str:
    img = f'<img src="/static/media/{m["photo"]}" alt="{esc(m["name"])}" loading="lazy" width="160" height="160">' if m.get("photo") else f'<span class="avatar">{esc("".join(w[0] for w in m["name"].replace("Dr ", "").split()[:2]))}</span>'
    name = f'<a href="{m["link"]}">{esc(m["name"])}</a>' if m.get("link") else esc(m["name"])
    return f'<div class="person reveal">{img}<h3>{name}</h3><p class="role">{esc(m["role"])}</p><p>{esc(m.get("detail", ""))}</p></div>'


def awards_html(only_highlight: bool = False) -> str:
    items = [a for a in SITE["awards"] if a.get("highlight") or not only_highlight]
    rows = []
    for a in items:
        tag = '<span class="tag student">Student award</span>' if a.get("student") else ('<span class="tag lab">Lab award</span>' if a.get("lab") else "")
        rows.append(f'<li class="award reveal"><span class="yr">{a["year"]}</span><span class="medal">{ICON["award"]}</span>'
                    f'<div><b>{esc(a["title"])}</b><span>{esc(a["body"])} · {esc(a["who"])}</span>{tag}</div></li>')
    return f'<ul class="awards{" compact" if only_highlight else ""}">{"".join(rows)}</ul>'


def blog_posts() -> list[dict]:
    posts = []
    for f in sorted((CONTENT / "blog" / "posts").glob("*.html"), reverse=True):
        meta, body = split_meta(f)
        meta["date"] = f.name[:10]
        meta["slug"] = f.stem[11:]
        meta["file"] = f"blog/{meta['slug']}.html"
        meta["url"] = clean(meta["file"])
        meta["body"] = body
        posts.append(meta)
    return posts


def post_card(m: dict) -> str:
    poster = f'<img src="/static/media/{m["clip"]}.webp" alt="{esc(m["title"])}" loading="lazy">' if m.get("clip") else ""
    dd = dt.date.fromisoformat(m["date"]); d = f"{dd.day} {dd.strftime('%B %Y')}"
    return (f'<a class="post-card reveal" href="{m["url"]}"><div class="thumb">{poster}</div><div class="body">'
            f'<span class="pill" style="--c:{THEME_COLOUR.get(m.get("theme_key", ""), "#e0283e")}">{esc(m.get("theme", ""))}</span>'
            f'<h3>{esc(m["title"])}</h3><p>{esc(m["description"])}</p><span class="date">{d}</span></div></a>')


def videos_html(which: str = "") -> str:
    vs = PRESS.get("videos") or SITE["media"]["videos"]
    vs = vs[:1] if which == "first" else vs[1:] if which == "rest" else vs
    return "".join(
        f'<div class="video reveal"><lite-youtube videoid="{v["id"]}" title="{esc(v["title"])}">'
        f'<a href="https://www.youtube.com/watch?v={v["id"]}" class="yt" style="background-image:url(https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg)" target="_blank" rel="noopener"><span class="play"></span></a></lite-youtube>'
        f'<p><b>{esc(v["title"])}</b><br><small>{esc(v["source"])}</small></p></div>' for v in vs)


def shortcode(m: re.Match) -> str:
    kind, _, arg = m.group(1).partition(":")
    if kind == "pmid":
        return chip(arg)
    if kind == "clip":
        return clip(arg)
    if kind == "countries":
        rows = "".join(f'<tr><td>{esc(c["name"])}</td><td class="num">{c["papers"]}</td></tr>' for c in COLLAB["countries"])
        return f'<table class="data-table"><thead><tr><th>Country</th><th class="num">Papers</th></tr></thead><tbody>{rows}</tbody></table>'
    if kind == "institutions":
        n = int(arg or 20)
        rows = "".join(f'<tr><td>{esc(i["name"])}</td><td>{esc(i["country"])}</td><td class="num">{i["papers"]}</td></tr>' for i in COLLAB["institutions"][:n])
        return f'<table class="data-table"><thead><tr><th>Institution</th><th>Country</th><th class="num">Papers</th></tr></thead><tbody>{rows}</tbody></table>'
    if kind == "collab":
        return str({"countries": len(COLLAB["countries"]), "international": COLLAB["international"],
                    "institutions": len(COLLAB["institutions"]), "people": len(COLLAB["nodes"])}[arg])
    if kind == "themecount":
        return str(sum(1 for p in PAPERS if arg in p["themes"]))
    if kind == "themecites":
        return f'{sum(p["citations"] for p in PAPERS if arg in p["themes"]):,}'
    if kind == "authorcount":
        return str(sum(1 for p in PAPERS if arg in p["authors"]))
    if kind == "authorpapers":
        who, _, n = arg.partition(":")
        ps = [p for p in PAPERS if who in p["authors"]][: int(n or 8)]
        return '<ul class="papers">' + "".join(paper_li(p) for p in ps) + "</ul>"
    if kind == "funders":
        fp = dict(COLLAB["funders_papers"])
        cards = []
        # most prominent first (how often a funder is acknowledged in our papers), host institutions last
        for f in sorted(SITE["funder_profiles"], key=lambda f: -fp.get(f["match"], 0) if f["match"] else 1):
            cards.append(f'<div class="funder reveal"><div class="mark" style="background:linear-gradient(135deg,{f["colour"]},#0d0607 160%)">{esc(f["short"])}</div>'
                         f'<h3>{esc(f["name"])}</h3><p>{esc(f["note"])}</p></div>')
        return '<div class="funder-grid">' + "".join(cards) + "</div>"
    if kind == "countrymax":
        return str(max((c["papers"] for c in COLLAB["countries"] if c["name"] != "United Kingdom"), default=1))
    if kind == "inst":
        return str(next((i["papers"] for i in COLLAB["institutions"] if i["name"] == arg), 0))
    if kind == "country":
        return str(next((c["papers"] for c in COLLAB["countries"] if c["name"] == arg), 0))
    if kind == "funderpapers":
        return str(dict(COLLAB["funders_papers"]).get(arg, 0))
    if kind == "topcited":
        ps = sorted(PAPERS, key=lambda p: -p["citations"])[: int(arg or 8)]
        return "".join(f'<li><a href="{paper_url(p)}" target="_blank" rel="noopener">{esc(p["title"])}</a> <i>{esc(p["journal"])}</i> {p["year"]}. <b>{p["citations"]:,}</b> citations.</li>' for p in ps)
    if kind == "num":
        return str(STATS[arg])
    if kind == "stat":
        v = STATS[arg]
        return f'{v:,}' if isinstance(v, int) else str(v)
    if kind == "papers":
        theme, _, n = arg.partition(":")
        ps = [p for p in PAPERS if theme == "all" or theme in p["themes"]][: int(n or 6)]
        return '<ul class="papers">' + "".join(paper_li(p) for p in ps) + "</ul>"
    if kind == "team":
        return '<div class="people">' + "".join(person_card(x) for x in SITE["team"]) + "</div>"
    if kind == "fellows":
        people = SITE["mres_students"] if arg == "mres" else SITE["previous_fellows"]
        def face(x):
            if x.get("photo"):
                return f'<img src="/static/media/{x["photo"]}" alt="{esc(x["name"])}" loading="lazy" width="140" height="140">'
            ini = "".join(wd[0] for wd in x["name"].replace("Dr ", "").split()[:2])
            return f'<span class="fellow-ini" aria-hidden="true">{esc(ini)}</span>'
        return '<div class="fellows">' + "".join(
            f'<figure class="fellow reveal">{face(x)}<figcaption><b>{esc(x["name"])}</b><span>{esc(x["note"])}</span></figcaption></figure>'
            for x in people) + "</div>"
    if kind == "awards":
        return awards_html(arg == "highlight")
    if kind == "funding":
        return '<ul class="funding">' + "".join(
            f'<li class="reveal"><span class="yr">{f["year"]}</span><div><b>{esc(f["funder"])}</b><span>{esc(f["title"])}</span></div><span class="amt">{esc(f["amount"])}</span></li>'
            for f in SITE["funding"]) + "</ul>"
    if kind == "videos":
        return f'<div class="videos{" one" if arg == "first" else ""}">{videos_html(arg)}</div>'
    if kind == "presswall":
        items = sorted(PRESS["stories"], key=lambda x: str(x["date"]), reverse=True)
        stories = []
        for it in items:
            if it["story"] not in stories:
                stories.append(it["story"])
        chips = '<button class="chip on" data-f="">All stories</button>' + "".join(f'<button class="chip" data-f="{esc(x)}">{esc(x)}</button>' for x in stories)
        return f'<div class="chips" id="press-filter">{chips}</div><div class="presswall" id="presswall">' + "".join(press_card(it, i) for i, it in enumerate(items)) + "</div>"
    if kind == "broadcast":
        icons = {"TV": "📺", "radio": "📻", "print": "📰", "news": "📰", "news agency": "📰"}
        rows = sorted(PRESS.get("broadcast", []), key=lambda x: str(x["date"]), reverse=True)
        return '<div class="onair">' + "".join(
            f'<div class="onair-item reveal"><span class="medium">{esc(x["medium"])}</span>'
            f'<b>{esc(x["outlet"])}</b><span class="when">{dt.date.fromisoformat(str(x["date"])).strftime("%B %Y")}</span>'
            f'<p>{esc(x["title"])}</p></div>' for x in rows) + "</div>"
    if kind == "pressfeature":
        it = next(x for x in PRESS["stories"] if x["outlet"] == arg)
        return press_card(it, 0, big=True)
    if kind == "pressstat":
        if arg == "stories":
            return str(len(PRESS["stories"]))
        if arg == "outlets":
            return str(len({x["outlet"] for x in PRESS["stories"]}))
    if kind == "press":
        return '<ul class="press">' + "".join(
            f'<li class="reveal"><a href="{esc(x["url"])}" target="_blank" rel="noopener"><span>{esc(x["outlet"])}</span>{esc(x["title"])}</a></li>'
            for x in SITE["media"]["press"]) + "</ul>"
    if kind == "themes":
        counts = Counter(t for p in PAPERS for t in p["themes"])
        cites = Counter()
        for p in PAPERS:
            cites[p["theme"]] += p["citations"]
        cards = []
        for i, (t, c, _) in enumerate(THEMES):
            cards.append(f'<a class="card theme-card reveal d{i % 4}" style="--c:{c}" href="/publications?theme={esc(t)}">'
                         f'<span class="pill" style="--c:{c}">{esc(t)}</span><div class="n" style="margin-top:14px">{counts[t]}<small>papers</small></div>'
                         f'<p>{esc(THEME_BLURB[t])}</p><span class="more">See the papers →</span></a>')
        return '<div class="grid-4">' + "".join(cards) + "</div>"
    if kind == "partners":
        items = "".join(f"<span>{esc(x)}</span>" for x in SITE["partners"])
        return f'<div class="track">{items}{items}</div>'
    if kind == "blog":
        return '<div class="post-grid">' + "".join(post_card(x) for x in POSTS[: int(arg or 3)]) + "</div>"
    raise SystemExit(f"unknown shortcode [[{m.group(1)}]]")


def render(body: str) -> str:
    return re.sub(r"\[\[([a-z]+(?::[^\]]*)?)\]\]", shortcode, body)


def split_meta(f: Path) -> tuple[dict, str]:
    src = f.read_text("utf-8")
    m = re.match(r"\s*<!--(.*?)-->", src, re.S)
    if not m:
        raise SystemExit(f"{f} has no JSON meta comment")
    return json.loads(m.group(1)), src[m.end():]


# ---------------------------------------------------------------- layout
SUFFIX = " | Norwich 4D Lab"


def fit_title(meta: dict) -> str:
    """Keep <title> to about 60 characters: full suffix if it fits, then the short one, then none."""
    t = meta.get("seo_title") or meta["title"]
    if len(t) <= 60 or not t.endswith(SUFFIX):
        return t
    base = t[: -len(SUFFIX)]
    return base + " | 4D Lab" if len(base) + 9 <= 60 else base


def _text(s: str) -> str:
    """Visible text of an HTML fragment, as a reader sees it."""
    s = re.sub(r"</?(?:p|li|ul|ol|div|br|h[1-6]|figure|figcaption|table|tr|td|th)\b[^>]*>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def faq_items(body: str) -> list[dict]:
    """Questions shown on the page (question-style h2s and <details>), each with its visible answer verbatim."""
    qa = [(m.group(1), m.group(2)) for m in re.finditer(r"<details[^>]*>\s*<summary>(.*?)</summary>(.*?)</details>", body, re.S)]
    qa += [(m.group(1), m.group(2)) for m in
           re.finditer(r"<h2[^>]*>([^<]*\?)</h2>(.*?)(?=<h2|<div class=\"callout\"|</section>)", body, re.S)]
    out = []
    for q, a in qa:
        q, a = _text(q), _text(a)
        if q and a:
            out.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    return out


def page_schema(meta: dict, body: str, canon: str) -> list[dict]:
    """Per-page structured data: breadcrumbs everywhere; MedicalWebPage and FAQPage on patient pages."""
    path = meta["path"]
    name = meta.get("h1") or meta["title"].split(" | ")[0]
    crumbs = [("Home", DOMAIN + "/")]
    if path.startswith("patients/"):
        crumbs.append(("Patients", DOMAIN + "/patients/"))
    elif path.startswith("blog/"):
        crumbs.append(("Blog", DOMAIN + "/blog/"))
    if canon not in (u for _, u in crumbs):
        crumbs.append((name, canon))
    out = [{"@type": "BreadcrumbList", "@id": canon + "#breadcrumb",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(crumbs, 1)]}]
    if path.startswith("patients/"):
        mp = {"@type": "MedicalWebPage", "@id": canon + "#webpage", "url": canon, "name": fit_title(meta),
              "description": render(meta["description"]), "inLanguage": "en-GB", "audience": {"@type": "Patient"},
              "isPartOf": {"@id": DOMAIN + "/#website"}, "publisher": {"@id": DOMAIN + "/#lab"},
              "breadcrumb": {"@id": canon + "#breadcrumb"}}
        reviewed = meta.get("reviewed") or meta.get("date")
        if reviewed:
            mp["lastReviewed"] = reviewed
        out.append(mp)
        faq = faq_items(body)
        if faq:
            out.append({"@type": "FAQPage", "@id": canon + "#faq", "url": canon, "mainEntity": faq})
    return out


def head(meta: dict, body: str = "") -> str:
    path = meta["path"]
    canon = DOMAIN + clean(path)
    noindex = meta.get("noindex")
    graph = [ORG, PERSON, WEBSITE] + (meta.get("schema") or []) + ([] if noindex else page_schema(meta, body, canon))
    schema = {"@context": "https://schema.org", "@graph": graph}
    img = DOMAIN + "/static/media/" + meta.get("og", "whole-heart-flow.webp")
    extra = meta.get("head", "")
    title = fit_title(meta)
    links = ('<meta name="robots" content="noindex">' if noindex else
             f'<link rel="canonical" href="{canon}">\n<meta property="og:url" content="{canon}">')
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<script>document.documentElement.classList.add('js')</script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(render(meta['description']))}">
{links}
<meta name="theme-color" content="#0d0607">
<meta name="author" content="Norwich 4D Lab">
<meta property="og:type" content="{meta.get('ogtype', 'website')}">
<meta property="og:site_name" content="Norwich 4D Lab">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(render(meta['description']))}">
<meta property="og:image" content="{img}">
<meta property="og:locale" content="en_GB">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@Norwich4DLab">
<meta name="twitter:creator" content="@HeartinMagnet">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/static/img/favicon.png" type="image/png"><link rel="apple-touch-icon" href="/static/img/logo.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="Norwich 4D Lab blog" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&family=Fraunces:ital,opsz,wght@0,9..144,500;1,9..144,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/static/css/style.css?v={BUILD_ID}">
<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
{extra}
</head>
<body class="{meta.get('body_class', '')}">
<div class="progress" aria-hidden="true"></div>
<a href="#main" class="skip-link">Skip to content</a>
"""


def header(active: str) -> str:
    def a(h, t):
        cur = ' aria-current="page"' if h == active else ""
        return f'<a href="{h}"{cur}>{t}</a>'
    links = []
    for item in NAV:
        if item[0] is None:
            sub = "".join(a(h, t) for h, t in item[2])
            cur = " current" if any(h == active for h, _ in item[2]) else ""
            links.append(f'<div class="drop{cur}"><button aria-expanded="false">{item[1]}<svg viewBox="0 0 24 24" width="14"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2"/></svg></button><div class="drop-menu">{sub}</div></div>')
        elif item[0] != "/":
            links.append(a(*item))
    return f"""<header class="site-header"><div class="wrap">
<a class="brand" href="/" aria-label="Norwich 4D Lab, home">{LOGO}<span><b>Norwich 4D Lab</b><small>Cardiovascular imaging research</small></span></a>
<button class="menu-toggle" aria-label="Menu" aria-expanded="false" aria-controls="site-nav"><span></span><span></span><span></span></button>
<nav class="nav" id="site-nav" aria-label="Main">{"".join(links)}</nav>
</div></header>
<main id="main">
"""


def footer() -> str:
    soc = "".join(f'<a href="{s["url"]}" target="_blank" rel="noopener me" aria-label="{esc(s["label"])}" title="{esc(s["label"])}">{ICON[s["icon"]]}</a>' for s in SITE["socials"])
    upd = PUBS["updated"][:10]
    return f"""</main>
<footer class="site-footer"><div class="wrap">
<div class="cols">
<div class="about"><a href="/" aria-label="Norwich 4D Lab, home"><img class="logo-full" src="/static/img/logo-full.png" alt="4DLAB, Advanced Quantitative Cardiac Solutions" width="200" height="183" loading="lazy"></a>
<p>An award-winning cardiovascular imaging research lab at the University of East Anglia and the Norfolk and Norwich University Hospitals, founded in 2020 by Dr Pankaj Garg.</p>
<div class="socials">{soc}</div></div>
<div><p class="foot-title">Research</p><ul><li><a href="/research">Research themes</a></li><li><a href="/4d-flow-mri">4D flow MRI</a></li><li><a href="/publications">Publications</a></li><li><a href="/impact">Research impact</a></li><li><a href="/awards">Awards</a></li></ul></div>
<div><p class="foot-title">People</p><ul><li><a href="/team">Team</a></li><li><a href="/pankaj-garg">Dr Pankaj Garg</a></li><li><a href="/mres">Masters of Research</a></li><li><a href="/phd">PhD and fellowships</a></li></ul></div>
<div><p class="foot-title">Public</p><ul><li><a href="/patients/">For patients</a></li><li><a href="/blog/">Blog</a></li><li><a href="/media">Media</a></li><li><a href="/cardiology-research-norwich">Cardiology research in Norwich</a></li><li><a href="/contact">Contact</a></li></ul></div>
</div>
<p class="disclaimer">The Norwich 4D Lab is a research group. Information on this website is general and educational and is not a substitute for advice from your own doctor. If you have chest pain at rest, sudden severe breathlessness or collapse, call 999.</p>
<div class="legal"><span>© <span data-thisyear></span> Norwich 4D Lab · University of East Anglia · Norfolk and Norwich University Hospitals</span><span>Publications updated {upd} from <a href="https://www.ncbi.nlm.nih.gov/myncbi/1NQJa8wIuyFQa/bibliography/public/" target="_blank" rel="noopener">My NCBI</a> · <a href="/privacy">Privacy</a> · <a href="/sitemap.xml">Sitemap</a></span></div>
</div></footer>
<script src="/static/js/main.js?v={BUILD_ID}" defer></script>
</body></html>
"""


def page(meta: dict, body: str) -> str:
    return clean_links(head(meta, body) + header(clean(meta.get("nav", meta["path"]))) + body + footer())


def write(path: str, text: str) -> None:
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, "utf-8")


# ---------------------------------------------------------------- generated pages
def publications_page() -> tuple[dict, str]:
    yrs = sorted({p["year"] for p in PAPERS if p["year"]}, reverse=True)
    counts = Counter(t for p in PAPERS for t in p["themes"])
    opts = "".join(f'<option value="{esc(t)}">{esc(t)} ({counts[t]})</option>' for t, _, _ in THEMES if counts[t])
    yopts = "".join(f'<option value="{y}">{y}</option>' for y in yrs)
    items = "".join(paper_li(p, badge=True) for p in PAPERS)
    meta = {"title": f"Publications: {STATS['papers']} papers in cardiac MRI and 4D flow | 4D Lab",
            "description": f"All {STATS['papers']} peer-reviewed papers from Dr Pankaj Garg and the Norwich 4D Lab: 4D flow MRI, heart failure, valve disease and AI, updated from PubMed.",
            "path": "publications.html",
            "head": '<script async src="https://d1bxh8uas1mnw7.cloudfront.net/assets/embed.js"></script><script src="/static/js/altmetric.js?v=' + BUILD_ID + '" defer></script>'}
    body = f"""<section class="page-hero"><canvas aria-hidden="true"></canvas><div class="wrap">
<span class="eyebrow">Publications</span><h1>{STATS['papers']} papers, and counting</h1>
<p class="lead">Every paper in Dr Pankaj Garg's PubMed bibliography, refreshed automatically each day. Citations are from Google Scholar; the coloured rings are live Altmetric attention badges.</p>
<div class="stat-row"><div><b data-count="{STATS['papers']}">{STATS['papers']}</b><span>papers</span></div><div><b data-count="{STATS['citations']}">{STATS['citations']:,}</b><span>citations</span></div><div><b data-count="{STATS['top10']}">{STATS['top10']}</b><span>in the top 10% of their field</span></div><div hidden><b id="alt-total" style="color:var(--gold2)">…</b><span>Altmetric attention (live)</span></div></div>
</div></section>
<section class="section"><div class="wrap">
<div class="filters" role="search">
<input type="search" id="q" placeholder="Search titles, authors, journals" aria-label="Search publications">
<select id="theme" aria-label="Theme"><option value="">All themes</option>{opts}</select>
<select id="year" aria-label="Year"><option value="">All years</option>{yopts}</select>
<select id="sort" aria-label="Sort"><option value="date">Newest first</option><option value="cites">Most cited</option></select>
<span id="count" aria-live="polite"></span>
</div>
<ol class="papers" id="papers">{items}</ol>
<p class="note">Source: <a href="{PUBS['source']}" target="_blank" rel="noopener">My NCBI public bibliography</a>, read on {PUBS['updated'][:10]}. Citations: Google Scholar for papers listed on the Scholar profile, OpenAlex for the rest. Themes are assigned automatically from titles and abstracts and may be imperfect.</p>
</div></section>"""
    return meta, body


def impact_data() -> dict:
    """Series for the impact page: simple 2D charts, recalculated on every build."""
    y0, y1 = STATS["firstyear"], TODAY.year
    yr = list(range(y0, y1 + 1))
    per_paper_year = [sum(1 for p in PAPERS if p["year"] == y) for y in yr]
    papers_cum, run = [], 0
    for v in per_paper_year:
        run += v
        papers_cum.append(run)
    # Citations received per calendar year: Google Scholar's profile histogram. Citations from years
    # before the histogram starts seed the running total (not the yearly bars), so it ends at Scholar's total.
    if SCHOLAR:
        py = {int(k): v for k, v in SCHOLAR["per_year"].items()}
        before = max(0, SCHOLAR["total"] - sum(py.values()))  # citations from years before the histogram
        cy = sorted(py)
        cites_year = [py[y] for y in cy]
    else:
        cy, cites_year, before = yr, [0] * len(yr), 0
    cites_cum, run = [], before
    for v in cites_year:
        run += v
        cites_cum.append(run)
    themes = [t for t, _, _ in THEMES]
    pts = [{"t": p["title"], "j": p["journal"], "y": p["year"], "c": p["citations"], "th": p["theme"],
            "u": paper_url(p), "pm": p["pmid"]} for p in PAPERS if p["year"]]
    hist = []
    hf = DATA / "metrics_history.csv"
    if hf.exists():
        for r in csv.DictReader(hf.open(encoding="utf-8")):
            hist.append({"d": r["date"], "c": int(r["citations"]), "p": int(r["papers"])})
    return {"years": yr, "papers_year": per_paper_year, "papers_cum": papers_cum,
            "cite_years": cy, "cites_year": cites_year, "cites_cum": cites_cum,
            "scholar_total": SCHOLAR["total"] if SCHOLAR else None, "scholar_date": SCHOLAR["fetched"] if SCHOLAR else None,
            "themes": themes, "colours": [THEME_COLOUR[t] for t in themes],
            "theme_papers": [sum(1 for p in PAPERS if p["theme"] == t) for t in themes],
            "theme_cites": [sum(p["citations"] for p in PAPERS if p["theme"] == t) for t in themes],
            "points": pts, "history": hist}


def blog_index() -> tuple[dict, str]:
    meta = {"title": "Heart research explained: the 4D Lab blog | Norwich 4D Lab",
            "description": "Plain-language stories from our cardiac MRI and 4D flow research in Norwich: how the heart ages, pumps and fills, and what our studies have found.",
            "path": "blog/index.html", "nav": "/blog/"}
    cards = "".join(post_card(p) for p in POSTS)
    body = f"""<section class="page-hero"><canvas aria-hidden="true"></canvas><div class="wrap">
<span class="eyebrow">Blog</span><h1>Heart research, explained</h1>
<p class="lead">A new story every day from the 4D Lab's own studies: what we asked, what we found, and what it may mean for patients.</p></div></section>
<section class="section"><div class="wrap"><div class="post-grid">{cards}</div></div></section>"""
    return meta, body


def blog_post_page(m: dict) -> tuple[dict, str]:
    ps = [BY_PMID[x] for x in m.get("pmids", []) if x in BY_PMID]
    d = dt.date.fromisoformat(m["date"])
    art = {"@type": "BlogPosting", "headline": m["title"], "description": m["description"], "datePublished": m["date"],
           "dateModified": m["date"], "inLanguage": "en-GB", "author": {"@id": DOMAIN + "/#pankaj-garg"},
           "publisher": {"@id": DOMAIN + "/#lab"}, "mainEntityOfPage": DOMAIN + m["url"],
           "image": DOMAIN + f"/static/media/{m.get('clip', 'whole-heart-flow')}.webp",
           "citation": [{"@type": "ScholarlyArticle", "name": p["title"], "url": paper_url(p),
                         "datePublished": p["date"], "isPartOf": p["journal_full"]} for p in ps]}
    meta = {"title": f'{m["title"]} | Norwich 4D Lab', "description": m["description"], "path": m["file"], "seo_title": m.get("seo_title"),
            "nav": "/blog/", "ogtype": "article", "og": f'{m.get("clip", "whole-heart-flow")}.webp', "schema": [art]}
    refs = "".join(f'<li>{authors_short(p, 3)}. {esc(p["title"])} <i>{esc(p["journal"])}</i> {p["year"]}. '
                   f'<a href="{paper_url(p)}" target="_blank" rel="noopener">Read the paper</a></li>' for p in ps)
    hero_clip = clip(m["clip"], cls="figure hero-clip") if m.get("clip") else ""
    i = next(k for k, x in enumerate(POSTS) if x["url"] == m["url"])
    nxt = POSTS[i + 1] if i + 1 < len(POSTS) else None
    prv = POSTS[i - 1] if i > 0 else None
    pager = '<nav class="pager">' + (f'<a href="{nxt["url"]}">← {esc(nxt["title"])}</a>' if nxt else "<span></span>") + (f'<a href="{prv["url"]}">{esc(prv["title"])} →</a>' if prv else "") + "</nav>"
    body = f"""<article class="post">
<section class="page-hero post-hero"><canvas aria-hidden="true"></canvas><div class="wrap narrow">
<a class="eyebrow" href="/blog/">Blog · {esc(m.get("theme", ""))}</a><h1>{esc(m["title"])}</h1>
<p class="post-meta"><time datetime="{m["date"]}">{d.day} {d.strftime('%B %Y')}</time> · {m.get("reading_minutes", 4)} minute read · Norwich 4D Lab</p></div></section>
<section class="section"><div class="wrap narrow prose">{hero_clip}{render(m["body"])}
<h2>The research behind this story</h2><ol class="refs">{refs}</ol>
<p class="note">This article explains published research in plain language. It is not medical advice; please speak to your own doctor about your care.</p>
{pager}</div></section></article>"""
    return meta, body


def feed() -> str:
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{DOMAIN}{p['url']}</link><guid>{DOMAIN}{p['url']}</guid>"
        f"<pubDate>{dt.datetime.fromisoformat(p['date']).strftime('%a, %d %b %Y 07:00:00 +0000')}</pubDate>"
        f"<description>{esc(p['description'])}</description></item>" for p in POSTS[:30])
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Norwich 4D Lab blog</title>'
            f"<link>{DOMAIN}/blog/</link><description>Plain-language heart research from the Norwich 4D Lab</description>"
            f"<language>en-gb</language>{items}</channel></rss>")


def llms_txt() -> str:
    top = sorted(PAPERS, key=lambda p: -p["citations"])[:15]
    lines = [f"# Norwich 4D Lab", "", f"> {SITE['summary'].strip()}", "",
             f"Led by Dr Pankaj Garg ({SITE['pi']['honorifics']}), {SITE['pi']['role']}; {SITE['pi']['role2']}.",
             f"Publications: {STATS['papers']} peer-reviewed papers, {STATS['citations']:,} citations (Google Scholar, {SCHOLAR['fetched'] if SCHOLAR else PUBS['updated'][:10]}).",
             "Awards: NNUH Staff Awards winners twice (Research Team Award, November 2022; Research and Innovation Award, November 2026); student Young Investigator awards from BSCMR, BSE and the British Heart Valve Society.",
             "", "## Key pages", ""]
    for path, label in [("/", "Home"), ("/pankaj-garg", "Dr Pankaj Garg, cardiologist and 4D flow MRI researcher"),
                        ("/4d-flow-mri", "4D flow MRI in Norwich"), ("/research", "Research themes"),
                        ("/publications", "All publications"), ("/impact", "Research impact"),
                        ("/patients/", "Patient information on cardiac MRI"), ("/mres", "Masters of Research"),
                        ("/phd", "PhD opportunities"), ("/awards", "Awards"), ("/blog/", "Blog")]:
        lines.append(f"- [{label}]({DOMAIN}{path})")
    lines += ["", "## Most-cited papers", ""]
    lines += [f"- {p['title']} {p['journal']} {p['year']}. {paper_url(p)}" for p in top]
    return "\n".join(lines) + "\n"


def lastmod(f: Path) -> str:
    """Date of the source file's last git commit; the build date if git has no record of it."""
    try:
        d = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(f)], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        d = ""
    return d or TODAY.isoformat()


def not_found_page() -> tuple[dict, str]:
    meta = {"title": "Page not found | Norwich 4D Lab", "description": "This page could not be found on the Norwich 4D Lab website.",
            "path": "404.html", "nav": "", "noindex": True}
    body = """<section class="page-hero"><canvas aria-hidden="true"></canvas><div class="wrap">
<span class="eyebrow">Error 404</span><h1>Page not found</h1>
<p class="lead">This page may have moved or no longer exists.</p>
<div class="btn-row"><a class="btn btn-primary" href="/">Home</a><a class="btn btn-ghost" href="/patients/">For patients</a><a class="btn btn-ghost" href="/research">Our research</a></div>
</div></section>"""
    return meta, body


def webmanifest() -> str:
    return json.dumps({"name": "Norwich 4D Lab", "short_name": "4D Lab", "start_url": "/", "display": "browser",
                       "background_color": "#0d0607", "theme_color": "#0d0607",
                       "icons": [{"src": "/static/img/favicon.png", "sizes": "64x64", "type": "image/png"},
                                 {"src": "/static/img/logo.png", "sizes": "512x512", "type": "image/png"}]}, indent=1)


# ---------------------------------------------------------------- main
BUILD_ID = TODAY.strftime("%Y%m%d")
POSTS: list[dict] = []


def main() -> None:
    global POSTS
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    POSTS = blog_posts()
    for p in POSTS:
        p["theme_key"] = {"4D flow": "4D flow", "Heart failure": "Heart failure", "Heart ageing": "Heart ageing",
                          "Valve disease": "Structural interventions", "Artificial intelligence": "Artificial intelligence",
                          "Atrial fibrillation": "Atrial fibrillation", "Coronary disease": "Coronary disease",
                          "Tissue mapping": "Tissue mapping", "Right heart": "Heart failure",
                          "Women's hearts": "Heart ageing"}.get(p.get("theme", ""), "")
    urls: list[tuple[str, str]] = []

    for f in sorted((CONTENT / "pages").glob("*.html")):
        meta, body = split_meta(f)
        meta.setdefault("path", f.name)
        write(meta["path"], page(meta, render(body)))
        urls.append((meta["path"], meta.get("lastmod") or lastmod(f)))

    m, b = publications_page(); write(m["path"], page(m, b)); urls.append((m["path"], PUBS["updated"][:10]))
    m, b = blog_index(); write(m["path"], page(m, b)); urls.append((m["path"], POSTS[0]["date"] if POSTS else TODAY.isoformat()))
    for p in POSTS:
        m, b = blog_post_page(p); write(m["path"], page(m, b)); urls.append((m["path"], p["date"]))

    (OUT / "static" / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "static" / "data" / "collab.json").write_text(json.dumps(COLLAB, ensure_ascii=False), "utf-8")
    (OUT / "static" / "data" / "impact.json").write_text(json.dumps(impact_data(), ensure_ascii=False), "utf-8")
    m, b = not_found_page(); write(m["path"], page(m, b))
    # IndexNow key file at the site root, where search engines look for it by default
    for k in (ROOT / "static").glob("*.txt"):
        if re.fullmatch(r"[0-9a-f]{32}", k.stem):
            shutil.copy(k, OUT / k.name)
    shutil.copy(ROOT / "static" / "img" / "favicon.ico", OUT / "favicon.ico")
    write("site.webmanifest", webmanifest())
    write("feed.xml", feed())
    write("llms.txt", llms_txt())
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n")
    sm = "".join(f"<url><loc>{DOMAIN}{clean(u)}</loc><lastmod>{d}</lastmod></url>" for u, d in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    # Cloudflare Pages: long cache for media, short for pages.
    write("_headers", "/static/media/*\n  Cache-Control: public, max-age=31536000, immutable\n/static/*\n  Cache-Control: public, max-age=86400\n")
    # Old Weebly addresses keep their search ranking by redirecting permanently.
    write("_redirects", "/mres-programme.html /mres 301\n/news.html /blog/ 301\n")
    print(f"built {len(urls)} pages · {STATS['papers']} papers · {STATS['citations']:,} citations · {len(POSTS)} posts")


if __name__ == "__main__":
    main()
