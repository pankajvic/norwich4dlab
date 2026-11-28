"""Portrait-mode treatment for the team photo: keep the four people in front, remove the
guests behind them, and replace the room with a soft bokeh background.

Steps
 1. Segment every person with rembg (u2net_human_seg) and isolate the four in front with
    hand-drawn exclusion zones for the guests who overlap them (head behind a shoulder,
    a hand on a shoulder).
 2. Rebuild the room without anyone in it: inpaint all people at low resolution, so only
    walls, ceiling, lights and floor colours remain.
 3. Blur that clean plate with a round lens kernel in linear light and add soft discs at the
    brightest ceiling lights, so it reads as an out-of-focus venue.
 4. Composite the four people back with a feathered edge, plus a gentle vignette.

Segmentation model: isnet-general-use (crisper edges than u2net_human_seg on this photo).
Needs a venv with rembg (see README). Writes source-photos/team-evening-bokeh.jpg and a
mask preview for checking.
Run:  <venv>/python pipeline/photo_bokeh.py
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
PREVIEW = ROOT / "source-photos" / "team-evening-mask.jpg"

# Pixel zones on the 1197 x 672 photo (scaled if the source size differs).
# EXCLUDE: parts of guests that the segmentation attaches to the four in front.
EXCLUDE = [
    [(560, 95), (666, 95), (662, 240), (560, 240)],    # bald guest's head behind Pankaj's shoulder
    [(840, 218), (878, 218), (878, 250), (840, 250)],  # guest's fingers on Pankaj's shoulder
]
# INCLUDE: parts of the four that the sharper model misses; taken from u2net_human_seg there.
INCLUDE = [
    [(866, 318), (918, 318), (918, 408), (866, 408)],  # Alex's fingers round his glass
]
# CROWD: area behind the four where other guests stand; rebuilt from walls and ceiling.
CROWD = [
    [(250, 105), (900, 105), (900, 470), (860, 470), (860, 300), (250, 300)],
]
REF_W = 1197


def disc(r: int) -> np.ndarray:
    k = np.zeros((2 * r + 1, 2 * r + 1), np.float32)
    cv2.circle(k, (r, r), r, 1, -1, lineType=cv2.LINE_AA)
    return k / k.sum()


def main() -> None:
    img = np.array(Image.open(SRC).convert("RGB"))
    # trim the white strip some exports carry along the top edge
    rows = np.where(img.mean(axis=(1, 2)) < 245)[0]
    img = img[rows[0]:]
    h, w = img.shape[:2]

    sess = new_session("isnet-general-use")
    people = np.array(remove(Image.fromarray(img), session=sess, only_mask=True)).astype(np.float32) / 255.0
    human = np.array(remove(Image.fromarray(img), session=new_session("u2net_human_seg"), only_mask=True)).astype(np.float32) / 255.0
    inc = np.zeros(people.shape, np.uint8)
    for poly in INCLUDE:
        cv2.fillPoly(inc, [np.array([[int(x * w / REF_W), int(y * w / REF_W)] for x, y in poly], np.int32)], 255)
    people = np.where(inc > 0, np.maximum(people, human), people)

    keep = people.copy()
    zone = np.zeros((h, w), np.uint8)
    sc = w / REF_W
    for poly in EXCLUDE:
        cv2.fillPoly(zone, [np.array([[int(x * sc), int(y * sc)] for x, y in poly], np.int32)], 255)
    crowd = np.zeros((h, w), np.uint8)
    for poly in CROWD:
        cv2.fillPoly(crowd, [np.array([[int(x * sc), int(y * sc)] for x, y in poly], np.int32)], 255)
    # inside the zones keep only what is clearly the front people (strong, central mask)
    keep[zone > 0] = 0
    # keep the largest connected components only (the four), drop stray background bits
    bin_ = (keep > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(bin_, 8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * h * w]
    fg = np.isin(lab, big).astype(np.float32) * keep
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))

    # 2. clean plate: inpaint every person (front and back) at low resolution
    allp = cv2.dilate(((people > 0.15) | (fg > 0.1) | (crowd > 0)).astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
    small = 320
    sh = int(h * small / w)
    plate = cv2.inpaint(cv2.resize(img, (small, sh), interpolation=cv2.INTER_AREA),
                        cv2.resize(allp, (small, sh), interpolation=cv2.INTER_NEAREST), 9, cv2.INPAINT_TELEA)
    plate = cv2.resize(plate, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)

    # 3. lens blur in linear light, then bokeh discs at the brightest ceiling lights
    lin = (plate / 255.0) ** 2.2
    r = max(8, int(w * 0.022))
    bg = cv2.filter2D(lin, -1, disc(r))
    bg = cv2.GaussianBlur(bg, (0, 0), w * 0.006)
    lum = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lights = ((lum > 235) & (allp == 0)).astype(np.uint8)
    lights[int(h * 0.30):] = 0  # ceiling only
    n, lab, stats, cents = cv2.connectedComponentsWithStats(lights, 8)
    glow = np.zeros_like(bg)
    rng = np.random.default_rng(7)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 3:
            continue
        cx, cy = cents[i]
        rad = int(w * rng.uniform(0.012, 0.022))
        col = np.array([1.0, 0.86, 0.66]) * rng.uniform(0.25, 0.45)  # warm tungsten
        cv2.circle(glow, (int(cx), int(cy)), rad, col.tolist(), -1, lineType=cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), 2.2)
    bg = np.clip(bg + glow, 0, 1)
    bg = (bg ** (1 / 2.2)) * 255.0
    # slightly darker, warmer room so the people stand out
    bg = bg * np.array([0.92, 0.86, 0.84])

    # 4. composite with a feathered edge and a gentle vignette
    a = cv2.GaussianBlur(fg, (0, 0), 1.4)[..., None]
    out = img.astype(np.float32) * a + bg * (1 - a)
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - 0.28 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.45) / (h * 0.75)) ** 2)
    out = np.clip(out * np.clip(v, 0.6, 1)[..., None], 0, 255).astype(np.uint8)
    Image.fromarray(out).save(OUT, quality=92)
    prev = (np.dstack([fg * 255] * 3) * 0.6 + img * 0.4).astype(np.uint8)
    Image.fromarray(prev).save(PREVIEW, quality=80)
    print("wrote", OUT.name, out.shape)


if __name__ == "__main__":
    main()
