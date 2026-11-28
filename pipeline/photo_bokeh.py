"""Team photo: the original, with the white strip at the top trimmed and a subtle bokeh.

Nothing else changes: no lighting, colour or vignette adjustments, and no one is removed.
The four people in front stay exactly as photographed; the background gets a light lens
blur, gathered only from background pixels so no halo forms, and blended through a wide
soft edge so there is no visible boundary.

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
RADIUS = 0.006   # lens blur radius as a fraction of width: subtle


def disc(r: int) -> np.ndarray:
    k = np.zeros((2 * r + 1, 2 * r + 1), np.float32)
    cv2.circle(k, (r, r), r, 1, -1, lineType=cv2.LINE_AA)
    return k / k.sum()


def main() -> None:
    img = np.array(Image.open(SRC).convert("RGB"))
    rows = np.where(img.mean(axis=(1, 2)) < 245)[0]   # trim the white strip at the top
    img = img[rows[0]:]
    h, w = img.shape[:2]

    m = np.array(remove(Image.fromarray(img), session=new_session("isnet-general-use"), only_mask=True)).astype(np.float32) / 255
    n, lab, stats, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8), 8)
    m = (m * np.isin(lab, [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * h * w])).astype(np.float32)

    lin = (img.astype(np.float32) / 255) ** 2.2
    wbg = 1 - cv2.GaussianBlur(m, (0, 0), 1.5)
    k = disc(max(3, int(w * RADIUS)))
    blur = cv2.filter2D(lin * wbg[..., None], -1, k) / np.maximum(cv2.filter2D(wbg, -1, k), 1e-3)[..., None]

    focus = np.clip(cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (0, 0), 4) * 1.1, 0, 1)[..., None]
    out = (lin * focus + blur * (1 - focus)) ** (1 / 2.2)
    Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8)).save(OUT, quality=95, subsampling=0)
    print(f"wrote {OUT.name} {w}x{h}")


if __name__ == "__main__":
    main()
