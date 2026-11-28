"""Capture review screenshots of the built site (desktop and mobile).

Run the local server first:  python -m http.server 8765 --directory site
Then:  python pipeline/screenshot.py [page ...]   (default: the main pages)
Writes _shots/<page>-<device>.jpg, each a full-page capture with animations settled.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_shots"
BASE = "http://localhost:8765/"
PAGES = sys.argv[1:] or ["", "research.html", "team.html", "publications.html", "impact.html", "patients/",
                         "patients/heart-pressures.html", "mres.html", "awards.html", "media.html", "blog/", "pankaj-garg.html"]
DEVICES = {"desktop": dict(viewport={"width": 1440, "height": 900}),
           "mobile": dict(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dev, opts in DEVICES.items():
            ctx = b.new_context(**opts)
            pg = ctx.new_page()
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            for path in PAGES:
                errors.clear()
                pg.goto(BASE + path, wait_until="networkidle")
                # scroll through so lazy content and reveal animations trigger, then return to top
                h = pg.evaluate("document.documentElement.scrollHeight")
                for y in range(0, h, 700):
                    pg.evaluate(f"window.scrollTo(0,{y})"); pg.wait_for_timeout(60)
                pg.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'));window.scrollTo(0,0)")
                pg.wait_for_timeout(1500)
                name = (path.strip("/").replace("/", "_").replace(".html", "") or "home") + f"-{dev}"
                f = OUT / f"{name}.png"
                pg.screenshot(path=str(f), full_page=True)
                im = Image.open(f).convert("RGB")
                if im.height > 60000: im = im.crop((0, 0, im.width, 60000))
                im.save(f.with_suffix(".jpg"), quality=70); f.unlink()
                print(name, im.size, "errors:" if errors else "", "; ".join(errors[:3]))
            ctx.close()
        b.close()


if __name__ == "__main__":
    main()
