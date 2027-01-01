"""Print, as a JSON list, the clean URLs of pages whose content changed between a git commit and HEAD.

Used by the daily workflow to tell IndexNow only about pages that changed in this run, not the whole sitemap.

Run:  python pipeline/indexnow_urls.py <base-commit>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOMAIN = yaml.safe_load((ROOT / "data" / "site.yaml").read_text("utf-8"))["domain"].rstrip("/")
# Pages built from the daily data rather than from one content file.
DATA_PAGES = {"data/publications.json": ["/", "/publications", "/impact"],
              "data/scholar.json": ["/", "/publications", "/impact"],
              "data/metrics_history.csv": ["/impact"],
              "data/site.yaml": ["/", "/team"]}


def clean(path: str) -> str:
    p = "/" + path.lstrip("/")
    if p.endswith("/index.html"):
        return p[:-10]
    return p[:-5] if p.endswith(".html") else p


def changed(base: str) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", "--no-renames", "--diff-filter=AM", base, "HEAD"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    return [x for x in out.splitlines() if x]


def urls(files: list[str]) -> list[str]:
    found: list[str] = []
    for f in files:
        if f in DATA_PAGES:
            found += DATA_PAGES[f]
        elif f.startswith("content/pages/") and f.endswith(".html"):
            m = re.match(r"\s*<!--(.*?)-->", (ROOT / f).read_text("utf-8"), re.S)
            found.append(clean(json.loads(m.group(1)).get("path", Path(f).name)))
        elif f.startswith("content/blog/posts/") and f.endswith(".html"):
            found += [f"/blog/{Path(f).stem[11:]}", "/blog/", "/"]  # the home page lists the latest posts
    return [DOMAIN + u for u in dict.fromkeys(found)]


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else ""
    if not base or set(base) == {"0"}:
        print("[]")
    else:
        print(json.dumps(urls(changed(base))))
