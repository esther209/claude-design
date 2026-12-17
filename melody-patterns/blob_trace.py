"""Trace free-placed (rotated, possibly blurred) squares in a reference loop and redraw them
exactly as hard-cornered squares in a Vivid tone-on-tone pair.

Per frame: map colour to "ink amount" (distance from the background colour), find each
square with a distance-transform watershed, then measure its centre, side, rotation and
brightness at half its own peak (so blurred squares keep their true edge). Each one is
redrawn as a sharp square at the same place, size, angle and brightness.

Usage: python3 blob_trace.py IN.gif OUT.mp4 --ground "#5E1756" --ink "#C8AFF0" [--fps 60 --min-seconds 8 --check N]
"""
import argparse, math, os, subprocess, tempfile
import numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image, ImageSequence, ImageDraw

def hx(h):
    h = h.lstrip("#"); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float)

ap = argparse.ArgumentParser()
ap.add_argument("gif"); ap.add_argument("out")
ap.add_argument("--ground", required=True); ap.add_argument("--ink", required=True)
ap.add_argument("--w", type=int, default=1920); ap.add_argument("--h", type=int, default=1080)
ap.add_argument("--fps", type=int, default=60); ap.add_argument("--min-seconds", type=float, default=8)
ap.add_argument("--thr", type=float, default=0.10, help="ink level that separates squares from ground")
ap.add_argument("--sigma", type=float, default=1.5); ap.add_argument("--foot", type=int, default=7)
ap.add_argument("--check", type=int, default=-1, help="only render this frame to OUT (png)")
a = ap.parse_args()

im = Image.open(a.gif)
frames = [np.asarray(f.convert("RGB")).astype(np.float32) for f in ImageSequence.Iterator(im)]
T = len(frames); H, W = frames[0].shape[:2]

# ground colour = the darkest/most common corner-ish tone: take the mode of a coarse histogram
allpx = np.concatenate([f[::4, ::4].reshape(-1, 3) for f in frames[:: max(1, T // 20)]])
q = (allpx // 8).astype(int); key = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
mode = np.bincount(key).argmax(); bgc = allpx[key == mode].mean(0)
dist = lambda f: np.sqrt(((f - bgc) ** 2).sum(-1))
maxd = np.percentile(np.concatenate([dist(f[::3, ::3]).ravel() for f in frames[:: max(1, T // 20)]]), 99.7)

def trace(f):
    t = np.clip(dist(f) / maxd, 0, 1)
    t = cv2.medianBlur((t * 255).astype(np.uint8), 3).astype(np.float32) / 255  # kill grain
    ts = cv2.GaussianBlur(t, (0, 0), a.sigma)
    pk = (ts == ndi.maximum_filter(ts, size=a.foot)) & (ts > a.thr)
    markers = np.zeros((H, W), np.int32); markers[ts < a.thr * 0.6] = 1  # background seed
    ys, xs = np.nonzero(pk)
    for n, (y, x) in enumerate(zip(ys, xs), 2): markers[y, x] = n
    lab = cv2.watershed(cv2.cvtColor((255 - ts * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR), markers.copy())
    found = []
    for n, (y, x) in enumerate(zip(ys, xs), 2):
        reg = lab == n
        peak = float(t[reg].max()) if reg.any() else 0
        if peak < a.thr: continue
        sub = (reg & (t >= max(0.5 * peak, a.thr))).astype(np.uint8)
        nl, cc = cv2.connectedComponents(sub)
        if nl < 2: continue
        sizes = np.bincount(cc.ravel())[1:]; sub = cc == (1 + int(np.argmax(sizes)))
        ys2, xs2 = np.nonzero(sub)
        if len(xs2) < 3: continue
        (cx, cy), (rw, rh), ang = cv2.minAreaRect(np.stack([xs2, ys2], 1).astype(np.float32))
        side = math.sqrt(len(xs2)) * 0.5 + (rw + rh) * 0.25
        found.append((cx, cy, side, math.radians(ang), float(np.percentile(t[sub], 90))))
    out = []  # drop duplicates: a centre sitting inside a bigger square already kept
    for sq in sorted(found, key=lambda s: -s[2]):
        if all((sq[0] - o[0]) ** 2 + (sq[1] - o[1]) ** 2 > (0.45 * o[2]) ** 2 for o in out): out.append(sq)
    return out

g, ink = hx(a.ground), hx(a.ink)
SS = 2; k = a.w / W * SS; yoff = (a.h * SS - H * k) / 2
def draw(sq):
    im = Image.new("RGB", (a.w * SS, a.h * SS), tuple(int(v) for v in g)); d = ImageDraw.Draw(im)
    for cx, cy, side, ang, tone in sorted(sq, key=lambda s: s[4]):
        x, y, hs = (cx + 0.5) * k, (cy + 0.5) * k + yoff, side * k / 2
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-hs, -hs), (hs, -hs), (hs, hs), (-hs, hs))]
        d.polygon(pts, fill=tuple(int(round(v)) for v in g + (ink - g) * min(tone, 1.0)))
    return im.resize((a.w, a.h), Image.BOX)

if a.check >= 0:
    draw(trace(frames[a.check])).save(a.out); raise SystemExit
tmp = tempfile.mkdtemp()
for i, f in enumerate(frames):
    draw(trace(f)).save(os.path.join(tmp, f"f{i:04d}.png"))
loops = max(1, math.ceil(a.min_seconds * a.fps / T))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(loops - 1), "-framerate", str(a.fps),
                "-i", os.path.join(tmp, "f%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14",
                "-preset", "slow", "-movflags", "+faststart", a.out], check=True)
print("wrote", a.out, f"{T} frames x {loops} loops = {T*loops/a.fps:.1f}s")
