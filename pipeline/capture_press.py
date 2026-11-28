"""Capture a headline snapshot of each news story in data/press.yaml.

For every item with a URL and no snapshot yet, open the article in a headless browser,
dismiss cookie banners where possible, and save the top of the page (headline and lead
image) as static/press/<slug>.jpg. The site shows each snapshot as a small clipping that
links to the original article. Items whose page cannot be opened keep a text-only card.

Run by hand when press.yaml changes:  python pipeline/capture_press.py [--force]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "press"
CONSENT = ["Reject additional cookies", "Accept additional cookies", "Accept all", "Accept All", "Accept", "I agree", "Agree", "Allow all", "Allow All", "Got it",
           "OK", "Yes, I agree", "Accept cookies", "Accept all cookies", "Reject all", "Reject All"]


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:70]


def main() -> None:
    force = "--force" in sys.argv
    items = yaml.safe_load((ROOT / "data" / "press.yaml").read_text("utf-8"))["stories"]
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="en-GB",
                            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36")
        pg = ctx.new_page()
        for it in items:
            if not it.get("url") or it.get("type") == "video" or it.get("no_snapshot"):
                continue
            f = OUT / f"{slug(it['outlet'] + '-' + it['title'])}.jpg"
            if f.exists() and not force:
                continue
            try:
                pg.goto(it["url"], wait_until="domcontentloaded", timeout=40000)
                pg.wait_for_timeout(2500)
                for label in CONSENT:  # cookie banners, including those inside iframes
                    for fr in [pg] + list(pg.frames):
                        try:
                            btn = fr.get_by_role("button", name=label, exact=True)
                            if btn.count():
                                btn.first.click(timeout=1500)
                                pg.wait_for_timeout(600)
                                raise StopIteration
                        except StopIteration:
                            break
                        except Exception:
                            pass
                h = pg.locator("h1").first
                if h.count():
                    h.scroll_into_view_if_needed(timeout=3000)
                    box = h.bounding_box()
                    top = max(0, (box["y"] if box else 0) - 120)
                    pg.evaluate(f"window.scrollBy(0,{top})")
                    pg.wait_for_timeout(800)
                tmp = f.with_suffix(".png")
                pg.screenshot(path=str(tmp))
                im = Image.open(tmp).convert("RGB")
                im = im.resize((800, int(800 * im.height / im.width)), Image.LANCZOS)
                im.save(f, "JPEG", quality=78)
                tmp.unlink()
                print("captured", f.name)
            except Exception as e:
                print("could not capture", it["outlet"], "-", str(e)[:120])
        b.close()


if __name__ == "__main__":
    main()
