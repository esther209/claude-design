"""Measure a grid-based pixel animation (GIF) so it can be redrawn exactly.

For each frame and grid cell it records the square edge length (from the area of
non-background pixels in the cell) and which colour cluster fills it.
Outputs NAME.npz with sizes (T,R,C), color (T,R,C), palette, bg, pitch, ox, oy, w, h, durs.

Usage: python3 trace_measure.py IN.gif OUT.npz [--k 3]
"""
import argparse
import numpy as np
from PIL import Image, ImageSequence

ap = argparse.ArgumentParser(); ap.add_argument("gif"); ap.add_argument("out"); ap.add_argument("--k", type=int, default=3)
a = ap.parse_args()

im = Image.open(a.gif)
frames, durs = [], []
for f in ImageSequence.Iterator(im):
    durs.append(f.info.get("duration", 17)); frames.append(np.asarray(f.convert("RGB")))
F = np.stack(frames)  # T,H,W,3 uint8
T, H, W, _ = F.shape

# --- palette: k-means on a pixel sample
rng = np.random.default_rng(0)
samp = F[rng.integers(0, T, 20000), rng.integers(0, H, 20000), rng.integers(0, W, 20000)].astype(float)
cent = samp[rng.choice(len(samp), a.k, replace=False)]
for _ in range(30):
    lab = np.argmin(((samp[:, None] - cent[None]) ** 2).sum(-1), 1)
    cent = np.array([samp[lab == c].mean(0) if (lab == c).any() else cent[c] for c in range(a.k)])
# merge near-duplicate clusters
keep = []
for c in cent:
    if all(np.abs(c - k).sum() > 60 for k in keep): keep.append(c)
pal = np.array(keep)

def label(img):
    d = ((img[..., None, :].astype(np.int32) - pal[None, None].astype(np.int32)) ** 2).sum(-1)
    return np.argmin(d, -1).astype(np.uint8)

L = np.stack([label(F[t]) for t in range(T)])  # T,H,W

# --- grid pitch/origin from the time-averaged "non-dominant" mask
counts = np.bincount(L.ravel(), minlength=len(pal))
def comb(prof, lo, hi):
    best = (-1, 0, 0)
    for p in np.arange(lo, hi, 0.02):
        for ph in np.arange(0, p, 0.25):
            idx = np.arange(ph, len(prof) - 1, p).round().astype(int)
            s = prof[idx].mean() - prof.mean()
            if s > best[0]: best = (s, p, ph)
    return best

# background = colour most present on the grid gaps; first guess = most common
bg = int(np.argmax(counts))
m = (L != bg).mean(0)
best = None
for lo, hi in ((5, 12), (12, 24), (24, 48)):
    sx = comb(m.mean(0), lo, hi); sy = comb(m.mean(1), lo, hi)
    cand = (sx[0] + sy[0], (sx[1] + sy[1]) / 2, sx[2], sy[2])
    if best is None or cand[0] > best[0] * 1.15: best = cand
_, p, ox, oy = best
# refine bg: colour sitting at the cell corners (gaps between squares)
gx = np.arange(ox + p / 2, W - 1, p).round().astype(int); gy = np.arange(oy + p / 2, H - 1, p).round().astype(int)
gap = L[:, gy][:, :, gx]
bg = int(np.bincount(gap.ravel(), minlength=len(pal)).argmax())

C = int((W - ox) // p) + 1; R = int((H - oy) // p) + 1
maxd = max(np.sqrt(((pal[c] - pal[bg]) ** 2).sum()) for c in range(len(pal)))
tone = np.zeros((T, R, C), np.float32)
sizes = np.zeros((T, R, C), np.float32); color = np.zeros((T, R, C), np.uint8)
for j in range(R):
    y0, y1 = max(int(round(oy + j * p - p / 2)), 0), int(round(oy + j * p + p / 2))
    for i in range(C):
        x0, x1 = max(int(round(ox + i * p - p / 2)), 0), int(round(ox + i * p + p / 2))
        cell = L[:, y0:y1, x0:x1].reshape(T, -1)
        cnt = np.stack([(cell == c).sum(1) for c in range(len(pal))], 1)  # T,K
        cnt[:, bg] = 0
        sizes[:, j, i] = np.sqrt(cnt.sum(1)); color[:, j, i] = cnt.argmax(1)
        px = F[:, y0:y1, x0:x1].reshape(T, -1, 3).astype(np.float32)
        dist = np.sqrt(((px - pal[bg]) ** 2).sum(-1)) / maxd   # 0 = background, 1 = strongest ink
        fgm = cell != bg
        tone[:, j, i] = (dist * fgm).sum(1) / np.maximum(fgm.sum(1), 1)

np.savez_compressed(a.out, sizes=sizes, tone=tone, color=color, palette=pal, bg=bg, pitch=p, ox=ox, oy=oy, w=W, h=H, durs=np.array(durs))
print(f"{a.gif}: {W}x{H} T={T} pitch={p:.2f} origin=({ox:.2f},{oy:.2f}) grid={C}x{R} bg={pal[bg].round()} palette={pal.round().tolist()} loop_err={np.abs(sizes[0]-sizes[-1]).mean():.2f}")
