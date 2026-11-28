"""Portrait-mode treatment for the team photo: keep the four people in front, remove the
guests behind them, and replace the room with a soft bokeh background, with edges that
hold up at pixel level.

Steps
 1. Segment the four with rembg (isnet-general-use; u2net_human_seg fills the few places
    isnet misses) and cut away the guests who touch them, using hand-placed zones.
 2. Alpha matting: a trimap (sure person / sure background / unknown band) is refined
    with closed-form matting, so hair and soft edges get fractional alpha instead of a
    hard cut-out line.
 3. Colour decontamination: the foreground colour at each edge pixel is re-estimated so
    the old room does not show as a fringe.
 4. Clean plate: everyone (and the crowd area) is inpainted at low resolution, blurred
    with a round lens kernel in linear light, with warm discs at the ceiling lights.
 5. Realism: the camera's own grain is measured and added to the new background, a
    little background light wraps onto the edges, and a gentle vignette ties it together.

Needs a venv with rembg (which brings pymatting). Writes source-photos/team-evening-bokeh.jpg,
a mask preview and an edge-zoom sheet for checking.
Run:  <venv>/python pipeline/photo_bokeh.py
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from pymatting import estimate_alpha_cf, estimate_foreground_ml
from rembg import new_session, remove

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source-photos" / "team-evening.jpg"
OUT = ROOT / "source-photos" / "team-evening-bokeh.jpg"
PREVIEW = ROOT / "source-photos" / "team-evening-mask.jpg"
REF_W = 1197  # zone coordinates below are pixels on the 1197-wide photo

# Guests that touch the four (always background). Traced on 4x zooms along the real
# shoulder and jacket lines of the person in front, so the cut is the true outline.
EXCLUDE = [
    # bald guest behind Pankaj's right shoulder: head, collar and dark jacket
    [(560, 95), (663, 95), (665, 160), (667, 203), (684, 213), (660, 232), (620, 240), (601, 246), (600, 262), (600, 322), (578, 322), (578, 215), (560, 215)],
    # blonde guest above Pankaj's left shoulder, and the dark figure behind it
    [(758, 160), (912, 160), (912, 300), (858, 300), (855, 268), (851, 250), (840, 238), (820, 228), (800, 219), (776, 211), (758, 208)],
    # guest's hair visible in the gap between Ciaran's shoulder and Gareth's arm
    [(333, 185), (352, 185), (348, 256), (336, 256)],
    # dark guest standing between Gareth's arm and Pankaj's jacket
    [(601, 436), (632, 440), (631, 600), (650, 606), (652, 672), (600, 672), (600, 520)],
]
# Guest's fingers resting on Pankaj's shoulder: repainted with his suit, not cut out.
REPAINT = [
    [(834, 222), (868, 266)],   # guest's fingers on Pankaj's shoulder
    [(294, 192), (316, 210)],   # strand of a guest's hair on Ciaran's shoulder
]
# Parts of the four that isnet misses; taken from u2net_human_seg there.
INCLUDE = [
    [(866, 318), (918, 318), (918, 408), (866, 408)],  # Alex's fingers round his glass
]
# Area behind the four where other guests stand; rebuilt from walls and ceiling.
CROWD = [
    [(250, 105), (900, 105), (900, 470), (860, 470), (860, 300), (250, 300)],
]


def poly_mask(polys, h, w):
    m = np.zeros((h, w), np.uint8)
    sc = w / REF_W
    for poly in polys:
        cv2.fillPoly(m, [np.array([[int(round(x * sc)), int(round(y * sc))] for x, y in poly], np.int32)], 255)
    return m > 0


def disc(r: int) -> np.ndarray:
    k = np.zeros((2 * r + 1, 2 * r + 1), np.float32)
    cv2.circle(k, (r, r), r, 1, -1, lineType=cv2.LINE_AA)
    return k / k.sum()


def main() -> None:
    img = np.array(Image.open(SRC).convert("RGB"))
    rows = np.where(img.mean(axis=(1, 2)) < 245)[0]   # trim a white export strip at the top
    img = img[rows[0]:]
    h, w = img.shape[:2]
    sc = w / REF_W
    fmask = np.zeros((h, w), np.uint8)
    for corner in REPAINT:  # warm-coloured pixels (skin, hair) inside each box are repainted from the suit around them
        (fx0, fy0), (fx1, fy1) = [(int(x * sc), int(y * sc)) for x, y in corner]
        box = img[fy0:fy1, fx0:fx1].astype(np.int32)
        warm = (box[..., 0] > 90) & (box[..., 0] > box[..., 1] + 12) & (box[..., 1] > box[..., 2])
        fmask[fy0:fy1, fx0:fx1] = np.maximum(fmask[fy0:fy1, fx0:fx1], cv2.dilate(warm.astype(np.uint8) * 255, np.ones((5, 5), np.uint8)))
    img = cv2.inpaint(img, fmask, 4, cv2.INPAINT_TELEA)
    pil = Image.fromarray(img)

    # 1. segmentation
    isnet = np.array(remove(pil, session=new_session("isnet-general-use"), only_mask=True)).astype(np.float32) / 255
    human = np.array(remove(pil, session=new_session("u2net_human_seg"), only_mask=True)).astype(np.float32) / 255
    seg = np.where(poly_mask(INCLUDE, h, w), np.maximum(isnet, human), isnet)
    excl = poly_mask(EXCLUDE, h, w)
    seg[excl] = 0
    hard = (seg > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(hard, 8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * h * w]
    hard = np.isin(lab, big).astype(np.uint8)
    hard = cv2.morphologyEx(hard, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))

    # 2. trimap and closed-form matting
    sure_fg = cv2.erode(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    maybe = cv2.dilate(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    trimap = np.full((h, w), 0.5, np.float64)
    trimap[sure_fg > 0] = 1.0
    trimap[maybe == 0] = 0.0
    trimap[excl] = 0.0
    rgb = img.astype(np.float64) / 255
    alpha = estimate_alpha_cf(rgb, trimap)
    alpha = np.clip(alpha, 0, 1)
    alpha[excl] = 0
    alpha[maybe == 0] = 0
    near = cv2.dilate(excl.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    crisp = cv2.GaussianBlur((hard > 0).astype(np.float32), (0, 0), 0.7)
    alpha = np.where(near, crisp, alpha)

    # 3. colour decontamination at the edges
    fg_col = estimate_foreground_ml(rgb, alpha)

    # 4. clean plate without anyone in it
    crowd = poly_mask(CROWD, h, w)
    people_any = (isnet > 0.15) | (human > 0.15) | (alpha > 0.02) | crowd | excl
    allp = cv2.dilate(people_any.astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
    small = 320
    sh = int(h * small / w)
    plate = cv2.inpaint(cv2.resize(img, (small, sh), interpolation=cv2.INTER_AREA),
                        cv2.resize(allp, (small, sh), interpolation=cv2.INTER_NEAREST), 9, cv2.INPAINT_TELEA)
    plate = cv2.resize(plate, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    lin = (plate / 255.0) ** 2.2
    bg = cv2.filter2D(lin, -1, disc(max(8, int(w * 0.022))))
    bg = cv2.GaussianBlur(bg, (0, 0), w * 0.006)
    lum = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lights = ((lum > 235) & (allp == 0)).astype(np.uint8)
    lights[int(h * 0.30):] = 0
    n, lab, stats, cents = cv2.connectedComponentsWithStats(lights, 8)
    glow = np.zeros_like(bg)
    rng = np.random.default_rng(7)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 3:
            continue
        cx, cy = cents[i]
        rad = int(w * rng.uniform(0.012, 0.022))
        col = np.array([1.0, 0.86, 0.66]) * rng.uniform(0.25, 0.45)
        cv2.circle(glow, (int(cx), int(cy)), rad, col.tolist(), -1, lineType=cv2.LINE_AA)
    bg = np.clip(bg + cv2.GaussianBlur(glow, (0, 0), 2.2), 0, 1)
    bg = (bg ** (1 / 2.2)) * np.array([0.92, 0.86, 0.84])   # 0..1, slightly darker and warmer

    # 5a. grain: measure the photo's own noise in flat areas and add the same to the background
    gray = lum / 255
    hp = gray - cv2.GaussianBlur(gray, (0, 0), 1.2)
    flat = (cv2.GaussianBlur(np.abs(hp), (0, 0), 3) < 0.02) & (alpha > 0.98)
    sigma = float(np.std(hp[flat])) if flat.sum() > 500 else 0.012
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    grain = cv2.GaussianBlur(grain, (0, 0), 0.6)
    grain = grain / grain.std() * sigma * 0.6   # measured on textured clothing too, so scale down
    bg = np.clip(bg + grain[..., None] * np.array([1.0, 1.0, 1.05]), 0, 1)

    # 5b. composite with light wrap: a little blurred background light on the outer edge
    a = alpha[..., None]
    comp = fg_col * a + bg * (1 - a)
    wrap = cv2.GaussianBlur(bg.astype(np.float32), (0, 0), 6)
    edge = np.clip((1 - cv2.GaussianBlur(alpha.astype(np.float32), (0, 0), 3)) * alpha * 2.2, 0, 1)[..., None]
    comp = comp * (1 - 0.35 * edge) + (1 - (1 - comp) * (1 - wrap)) * 0.35 * edge   # screen blend

    # 5c. gentle vignette
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - 0.28 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.45) / (h * 0.75)) ** 2)
    out = np.clip(comp * np.clip(v, 0.6, 1)[..., None] * 255, 0, 255).astype(np.uint8)
    Image.fromarray(out).save(OUT, quality=94, subsampling=0)

    prev = (np.dstack([alpha * 255] * 3) * 0.6 + img * 0.4).astype(np.uint8)
    Image.fromarray(prev).save(PREVIEW, quality=85)
    print(f"wrote {OUT.name} {w}x{h}; grain sigma {sigma:.4f}")


if __name__ == "__main__":
    main()
