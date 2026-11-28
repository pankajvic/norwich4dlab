"""Publish the next queued blog post with today's date.

The queue (content/blog/queue/NNN-slug.html) is written ahead of time; each daily
run moves the lowest-numbered post into content/blog/posts/YYYY-MM-DD-slug.html.
Nothing happens if a post was already published today, so re-runs are safe.

Run:  python pipeline/publish_next_post.py [--count N]
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "content" / "blog" / "queue"
POSTS = ROOT / "content" / "blog" / "posts"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1)
    args = ap.parse_args()
    POSTS.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    already = len(list(POSTS.glob(f"{today}-*.html")))
    todo = max(0, args.count - already)
    queued = sorted(QUEUE.glob("*.html"))
    for f in queued[:todo]:
        slug = re.sub(r"^\d+-", "", f.stem)
        dest = POSTS / f"{today}-{slug}.html"
        f.rename(dest)
        print("published", dest.name)
    left = len(sorted(QUEUE.glob("*.html")))
    print(f"queue: {left} posts left")
    if left < 7:
        print("::warning::Blog queue has fewer than 7 posts; run pipeline/draft_blog_posts.py or add posts.")


if __name__ == "__main__":
    main()
