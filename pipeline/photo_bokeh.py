"""Portrait-lens look for the team photo, without altering anyone in it.

Nothing is removed or repainted. Every person and every guest stays exactly as
photographed; only the depth of field and the light change:

 1. A soft depth map: the four people in front (rembg) are in focus, with a feathered
    edge; everything else falls off gradually, more towards the top of the frame.
 2. Lens blur in linear light, gathered only from background pixels so no halo forms
    around the people. Bright ceiling lights bloom into round bokeh discs.
 3. Lighting: a warm key light across the group, gentle highlight glow, a touch more
    contrast and a soft vignette.

Run with a venv that has rembg:  <venv>/python pipeline/photo_bokeh.py
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from rembg import new_session, remove

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source-photos" / "team-evening.jpg"
OUT = ROOT / "source-photos" / "team-evening-bokeh.jpg"


def disc(r: int) -> np.ndarray:
    k = np.zeros((2 * r + 1, 2 * r + 1), np.float32)
    cv2.circle(k, (r, r), r, 1, -1, lineType=cv2.LINE_AA)
    return k / k.sum()


def gathered_blur(lin: np.ndarray, wbg: np.ndarray, r: int) -> np.ndarray:
    """Blur that only gathers background pixels (weights wbg), so people do not smear outward."""
    k = disc(r)
    num = cv2.filter2D(lin * wbg[..., None], -1, k)
    den = cv2.filter2D(wbg, -1, k)[..., None]
    return num / np.maximum(den, 1e-3)


def main() -> None:
    img = np.array(Image.open(SRC).convert("RGB"))
    rows = np.where(img.mean(axis=(1, 2)) < 245)[0]   # trim a white export strip at the top
    img = img[rows[0]:]
    h, w = img.shape[:2]

    # 1. depth map
    m = np.array(remove(Image.fromarray(img), session=new_session("isnet-general-use"), only_mask=True)).astype(np.float32) / 255
    n, lab, stats, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8), 8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * h * w]
    m = (m * np.isin(lab, big)).astype(np.float32)
    focus = np.clip(cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (0, 0), 3.0) * 1.15, 0, 1)

    # 2. lens blur in linear light, gathered from background only
    lin = (img.astype(np.float32) / 255) ** 2.2
    wbg = 1 - cv2.GaussianBlur(m, (0, 0), 1.5)
    strong = gathered_blur(lin, wbg, max(6, int(w * 0.014)))
    mild = gathered_blur(lin, wbg, max(3, int(w * 0.006)))
    yy = np.linspace(0, 1, h)[:, None]
    depth = np.clip(1.15 - yy * 0.6, 0.55, 1)[..., None]   # further away towards the top
    bg = mild * (1 - depth) + strong * depth
    hi = np.clip(lin - 0.55, 0, None) * wbg[..., None]       # ceiling lights bloom into discs
    bg = bg + cv2.filter2D(hi, -1, disc(max(8, int(w * 0.02)))) * 2.2

    f = focus[..., None]
    out = lin * f + bg * (1 - f)

    # 3. lighting
    xx = np.linspace(-1, 1, w)[None, :]
    key = np.exp(-((xx + 0.05) ** 2) / 0.9 - ((yy - 0.35) ** 2) / 0.5)[..., None]
    out = out * (0.92 + 0.16 * key) * np.array([1.04, 1.0, 0.95], np.float32)
    out = out + cv2.GaussianBlur(np.clip(out - 0.6, 0, None), (0, 0), 12) * 0.35
    srgb = np.clip(out, 0, 1) ** (1 / 2.2)
    srgb = np.clip((srgb - 0.5) * 1.06 + 0.5, 0, 1)
    v = 1 - 0.22 * (xx ** 2 + ((yy - 0.45) / 0.8) ** 2)
    srgb = srgb * np.clip(v, 0.68, 1)[..., None]
    Image.fromarray((srgb * 255).astype(np.uint8)).save(OUT, quality=94, subsampling=0)
    print(f"wrote {OUT.name} {w}x{h}")


if __name__ == "__main__":
    main()
