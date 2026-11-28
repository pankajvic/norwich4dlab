"""Check every page and blog post before anything is published.

Fails (exit 1) if any file:
  - lacks a valid JSON meta comment with the required keys,
  - cites a PMID that is not in the My NCBI bibliography,
  - uses a clip that has no video in static/media,
  - contains an em dash, or banned hype words (the lab's house style).

Run:  python pipeline/check_content.py [files...]   (default: all content)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PMIDS = {p["pmid"] for p in json.loads((ROOT / "data" / "publications.json").read_text("utf-8"))["papers"]}
CLIPS = {f.stem for f in (ROOT / "static" / "media").glob("*.mp4")}
BANNED = re.compile(r"\b(revolutionary|revolutionise|cutting-edge|game-changing|groundbreaking|ground-breaking|unprecedented|paradigm)\b", re.I)
THEMES = {"Structural interventions", "4D flow", "Heart failure", "Heart ageing", "Valve disease", "Artificial intelligence", "Atrial fibrillation",
          "Coronary disease", "Tissue mapping", "Right heart", "Women's hearts"}


def check(f: Path) -> list[str]:
    errs = []
    src = f.read_text("utf-8")
    m = re.match(r"\s*<!--(.*?)-->", src, re.S)
    if not m:
        return [f"{f.name}: no JSON meta comment"]
    try:
        meta = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        return [f"{f.name}: meta is not valid JSON ({e})"]
    body = src[m.end():]
    is_post = "blog" in f.parts
    need = ("title", "description", "theme", "pmids") if is_post else ("title", "description")
    errs += [f"{f.name}: meta lacks '{k}'" for k in need if not meta.get(k)]
    if is_post:
        if meta.get("theme") not in THEMES:
            errs.append(f"{f.name}: theme '{meta.get('theme')}' not allowed")
        if meta.get("clip") and meta["clip"] not in CLIPS:
            errs.append(f"{f.name}: meta clip '{meta['clip']}' has no video")
        errs += [f"{f.name}: meta pmid {p} not in bibliography" for p in meta.get("pmids", []) if p not in PMIDS]
    errs += [f"{f.name}: [[pmid:{p}]] not in bibliography" for p in re.findall(r"\[\[pmid:(\d+)\]\]", body) if p not in PMIDS]
    errs += [f"{f.name}: [[clip:{c}]] has no video" for c in re.findall(r"\[\[clip:([a-z0-9-]+)\]\]", body) if c not in CLIPS]
    prose = re.sub(r"<[^>]+>", " ", body)
    if "—" in prose:
        errs.append(f"{f.name}: em dash in text")
    errs += [f"{f.name}: hype word '{w}'" for w in sorted({x.lower() for x in BANNED.findall(prose)})]
    return errs


def main() -> int:
    files = [Path(a) for a in sys.argv[1:]] or sorted(
        list((ROOT / "content" / "pages").glob("*.html")) + list((ROOT / "content" / "blog").rglob("*.html")))
    errs = [e for f in files for e in check(f)]
    for e in errs:
        print("FAIL", e)
    print(f"checked {len(files)} files: {'OK' if not errs else str(len(errs)) + ' problems'}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
