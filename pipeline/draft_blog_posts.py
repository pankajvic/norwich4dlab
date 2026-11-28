"""Draft new plain-language blog posts from papers not yet written about.

Used by the daily workflow only when the queue runs low (fewer than 7 posts).
Drafts go to content/blog/queue/ on a separate branch and arrive as a pull
request, so a person reads every post before it can be published.

Each draft is grounded in one paper's abstract and is checked by
check_content.py (real PMIDs, valid clips, house style); a draft that fails
the check is discarded, never queued.

Needs ANTHROPIC_API_KEY.  Run:  python pipeline/draft_blog_posts.py --n 7
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "content" / "blog" / "queue"
MODEL = "claude-opus-5-5"
CLIPS = sorted(f.stem for f in (ROOT / "static" / "media").glob("*.mp4"))

SYSTEM = """You write plain-language blog posts for the Norwich 4D Lab, a cardiac MRI research group at the
University of East Anglia and the Norfolk and Norwich University Hospitals. Each post explains ONE of the lab's
own published papers to patients and the public.

Rules, all of which are checked automatically:
- Every finding and every number comes from the abstract you are given, exactly as stated. Cite it with
  [[pmid:PMID]] right after the claim. Never invent quotes, people, patient stories, numbers or later results.
- British English. Reading age about 12 to 14; explain each technical term the first time.
- Conservative on causation: "is associated with", "suggests", "may". Say honestly what the study cannot show.
- No hype words (revolutionary, cutting-edge, game-changing, groundbreaking, unprecedented, paradigm).
- No em dashes; use commas, colons or full stops. No individual medical advice. Use "we" for the lab.
- 450 to 700 words.

Output exactly one file and nothing else, in this format:
<!--{"title": "...", "description": "150-160 characters", "theme": "<one of: 4D flow, Heart failure, Heart ageing, Valve disease, Artificial intelligence, Atrial fibrillation, Coronary disease, Tissue mapping, Right heart, Women's hearts>", "pmids": ["PMID"], "clip": "<optional, one of: CLIPS>", "reading_minutes": 4}-->
<p class="standfirst">One or two sentence hook.</p>
<h2>The question</h2><p>...</p>
<h2>What we did</h2><p>...</p>
<h2>What we found</h2><p>... [[pmid:PMID]]</p>
<h2>Why it matters</h2><p>...</p>
<h2>What it does not tell us</h2><p>...</p>
<div class="callout"><p>In one sentence: ...</p></div>
Allowed tags: p, h2, h3, ul, ol, li, strong, em, a (root-relative links only), div.callout."""


def used_pmids() -> set[str]:
    used = set()
    for f in (ROOT / "content" / "blog").rglob("*.html"):
        m = re.match(r"\s*<!--(.*?)-->", f.read_text("utf-8"), re.S)
        if m:
            used.update(json.loads(m.group(1)).get("pmids", [])[:1])
    return used


def candidates() -> list[dict]:
    papers = json.loads((ROOT / "data" / "publications.json").read_text("utf-8"))["papers"]
    skip = re.compile(r"letter|comment|erratum|editorial|case report|published erratum", re.I)
    used = used_pmids()
    ok = [p for p in papers if p["pmid"] not in used and len(p.get("abstract", "")) > 600
          and not any(skip.search(t) for t in p.get("types", []))]
    # newest first, then most cited: new papers get told soonest
    return sorted(ok, key=lambda p: (p.get("date", ""), p["citations"]), reverse=True)


def draft(client: anthropic.Anthropic, p: dict) -> str:
    user = (f"PMID: {p['pmid']}\nTitle: {p['title']}\nJournal: {p['journal_full']} ({p['year']})\n"
            f"Authors: {', '.join(p['authors'][:8])}\n\nAbstract:\n{p['abstract']}")
    with client.beta.messages.stream(
        model=MODEL, max_tokens=8000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high"},
        system=SYSTEM.replace("CLIPS", ", ".join(CLIPS)),
        messages=[{"role": "user", "content": user}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"declined for {p['pmid']}")
    return "".join(b.text for b in msg.content if b.type == "text").strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=7)
    args = ap.parse_args()
    QUEUE.mkdir(parents=True, exist_ok=True)
    nums = [int(f.name[:3]) for f in QUEUE.glob("*.html") if f.name[:3].isdigit()]
    done = [int(f.name[11:14]) for f in (ROOT / "content" / "blog" / "posts").glob("*.html") if f.name[11:14].isdigit()]
    nxt = max(nums + done + [100]) + 1
    client = anthropic.Anthropic()
    written = 0
    for p in candidates():
        if written >= args.n:
            break
        try:
            text = draft(client, p)
        except (anthropic.APIError, RuntimeError) as e:
            print(f"skip {p['pmid']}: {e}")
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", p["title"].lower())[:60].strip("-")
        f = QUEUE / f"{nxt:03d}-{slug}.html"
        f.write_text(text + "\n", "utf-8")
        if subprocess.run([sys.executable, str(ROOT / "pipeline" / "check_content.py"), str(f)]).returncode:
            print(f"discarded {f.name}: failed the content check")
            f.unlink()
            continue
        print("drafted", f.name)
        nxt += 1
        written += 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
