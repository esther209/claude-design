"""Melody: Vivid tone-on-tone pattern motion.

Procedural renders of nine square / diamond / triangle grid motions, each in one
AdVenture Vivid 2026 tone-on-tone pair. Every corner is square. Every clip loops
seamlessly over DURATION seconds.

Usage: python3 render.py OUT_DIR [--w 1920 --h 1080 --fps 30 --dur 8 --only name,name --preview]
"""
import argparse, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw

# --- AdVenture Vivid 2026 tone-on-tone pairs (deep, bright) -------------------
PAIRS = {
    "navy-cloud":    ("#283750", "#B4C8E1"),
    "canopy-lime":   ("#0F503C", "#BACD2D"),
    "plum-orchid":   ("#5E1756", "#C8AFF0"),
    "crimson-pink":  ("#9B0032", "#F3BDAF"),
    "gold-vargas":   ("#8B5F13", "#EAC857"),
    "ocean-zen":     ("#007891", "#14C8EB"),
}

def hx(h):
    h = h.lstrip("#"); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float)

def mix(a, b, t):
    t = min(max(t, 0.0), 1.0)
    return tuple(int(round(v)) for v in a + (b - a) * t)

SS = 2  # supersample factor

class Canvas:
    def __init__(self, w, h, pair):
        self.w, self.h = w, h
        self.deep, self.bright = hx(PAIRS[pair][0]), hx(PAIRS[pair][1])
        self.img = Image.new("RGB", (w * SS, h * SS), mix(self.deep, self.bright, 0))
        self.d = ImageDraw.Draw(self.img)

    def c(self, t):  # tone between deep (0) and bright (1)
        return mix(self.deep, self.bright, t)

    def sq(self, cx, cy, size, t, angle=0.0, w=None):
        """Square-cornered square (or rect if w given) centred at cx,cy, rotated by angle."""
        if size <= 0.05: return
        hw = (w if w is not None else size) / 2 * SS; hh = size / 2 * SS
        cx *= SS; cy *= SS; col = self.c(t)
        if angle == 0.0:
            self.d.rectangle([cx - hw, cy - hh, cx + hw, cy + hh], fill=col)
        else:
            ca, sa = math.cos(angle), math.sin(angle)
            pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
            self.d.polygon(pts, fill=col)

    def rect(self, x0, y0, x1, y1, t):
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=self.c(t))

    def tri(self, pts, t):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=self.c(t))

    def out(self):
        return self.img.resize((self.w, self.h), Image.BOX)

def ease(x):  # smoothstep
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

def grid(W, H, pitch):
    cols = int(math.ceil(W / pitch)) + 1; rows = int(math.ceil(H / pitch)) + 1
    ox = (W - (cols - 1) * pitch) / 2; oy = (H - (rows - 1) * pitch) / 2
    return cols, rows, ox, oy

# --- Patterns. u = loop phase in [0,1). All motion is periodic in u. ----------

def p_hourglass(cv, u, W, H):
    """Column bars that grow from top and bottom, forming travelling bow-tie triangles."""
    pitch = H / 24; cols, rows, ox, oy = grid(W, H, pitch)
    period = cols * pitch / 3  # three bow-ties across, scroll exactly one period per loop
    cy = H / 2
    for i in range(cols):
        x = ox + i * pitch
        p = ((x / period) + u) % 1.0
        tri = abs(2 * p - 1)                      # 0..1 triangle wave
        reach = (0.08 + 0.92 * tri) * (H / 2)     # gap half-height around the centre line
        for j in range(rows):
            y = oy + j * pitch
            if abs(y - cy) >= reach:
                cv.sq(x, y, pitch * 0.92, 1.0, w=pitch * 0.62)  # bright bar segment
            else:
                cv.sq(x, y, pitch * 0.30, 0.28)                 # quiet dot

def p_shimmer(cv, u, W, H):
    """Vertical bands of light drifting sideways through a fine square grid."""
    pitch = H / 30; cols, rows, ox, oy = grid(W, H, pitch)
    tau = 2 * math.pi
    for i in range(cols):
        x = ox + i * pitch; xn = x / W
        a = 0.5 + 0.5 * math.sin(tau * (3 * xn - u))
        b = 0.5 + 0.5 * math.sin(tau * (7 * xn + 2 * u) + 1.3)
        k = 0.65 * a + 0.35 * b
        for j in range(rows):
            y = oy + j * pitch
            cv.sq(x, y, pitch * (0.22 + 0.36 * k), 0.15 + 0.85 * k ** 1.6)

def p_twinkle(cv, u, W, H, seed=7):
    """A field of tiny squares where single pixels pop up big and settle back."""
    pitch = H / 30; cols, rows, ox, oy = grid(W, H, pitch)
    rng = np.random.default_rng(seed)
    phase = rng.random((cols, rows)); rate = rng.integers(1, 3, (cols, rows)); live = rng.random((cols, rows)) < 0.10
    for i in range(cols):
        for j in range(rows):
            x = ox + i * pitch; y = oy + j * pitch
            s, t = pitch * 0.16, 0.30
            if live[i, j]:
                q = (u * rate[i, j] + phase[i, j]) % 1.0
                if q < 0.22:
                    e = math.sin(math.pi * q / 0.22)
                    s = pitch * (0.16 + 0.62 * e); t = 0.30 + 0.70 * e
            cv.sq(x, y, s, t)

def p_dashes(cv, u, W, H, seed=11):
    """Runs of bright pixels streaming left to right like data across the grid."""
    pitch = H / 30; cols, rows, ox, oy = grid(W, H, pitch)
    for i in range(cols):
        for j in range(rows):
            cv.sq(ox + i * pitch, oy + j * pitch, pitch * 0.16, 0.30)
    rng = np.random.default_rng(seed)
    span = cols * pitch
    for j in range(rows):
        for _ in range(int(rng.integers(1, 3))):
            if rng.random() < 0.25: continue
            length = int(rng.integers(2, 7)); laps = int(rng.integers(1, 3)); start = rng.random()
            head = ((start + u * laps) % 1.0) * span
            for k in range(length):
                xpos = (head - k * pitch) % span
                ci = round((xpos) / pitch)
                cv.sq(ox + ci * pitch, oy + j * pitch, pitch * 0.62, 1.0 - 0.10 * k / max(length - 1, 1), w=pitch * 0.98)

def p_diagonal(cv, u, W, H):
    """Halftone diagonal bands: square size ramps along the diagonal and sweeps across."""
    pitch = H / 26; cols, rows, ox, oy = grid(W, H, pitch)
    span = (W + H) / 2.2
    for i in range(cols):
        for j in range(rows):
            x = ox + i * pitch; y = oy + j * pitch
            q = ((x + y) / span - u) % 1.0
            ramp = q / 0.62 if q < 0.62 else 1.0 - (q - 0.62) / 0.38
            ramp = ease(ramp)
            cv.sq(x, y, pitch * (0.20 + 0.74 * ramp), 0.22 + 0.78 * ramp)

def p_wave(cv, u, W, H):
    """A soft band of large squares that undulates across a halftone field."""
    pitch = H / 30; cols, rows, ox, oy = grid(W, H, pitch)
    tau = 2 * math.pi
    for i in range(cols):
        x = ox + i * pitch; xn = x / W
        c1 = H * (0.5 + 0.22 * math.sin(tau * (0.9 * xn - u)))
        c2 = H * (0.5 + 0.30 * math.sin(tau * (0.6 * xn + u) + 2.0))
        for j in range(rows):
            y = oy + j * pitch
            d = min(abs(y - c1) / (H * 0.16), abs(y - c2) / (H * 0.10) + 0.25)
            k = max(0.0, 1.0 - d)
            cv.sq(x, y, pitch * (0.14 + 0.80 * ease(k)), 0.18 + 0.82 * ease(k))

def p_burst(cv, u, W, H):
    """Rings of rotated squares radiating out from the bottom centre (diamonds on the diagonals)."""
    cx, cy = W / 2, H * 1.04
    ring = H / 15; maxr = math.hypot(W / 2, H * 1.1)
    nrings = int(maxr / ring) + 2
    for k in range(nrings):
        r = (k + u) * ring
        if r < ring * 0.6: continue
        n = 72  # constant ray count so ring k at the loop end matches ring k+1 at the start
        pulse = 0.5 + 0.5 * math.cos(2 * math.pi * (r / (ring * 5) - u * 1.0))
        size = min(ring * 0.78, r * 2 * math.pi / n * 0.62) * (0.45 + 0.55 * pulse)
        for m in range(n):
            a = math.pi + 2 * math.pi * m / n
            x = cx + r * math.cos(a); y = cy + r * math.sin(a)
            if y > H + ring or y < -ring or x < -ring or x > W + ring: continue
            cv.sq(x, y, size, 0.20 + 0.80 * pulse, angle=a + math.pi / 4)

def p_vortex(cv, u, W, H):
    """Diamonds on spiral arms swirling around an off-frame centre; near ones big and bright."""
    cx, cy = W * 1.05, H * -0.10
    arms = 64; maxr = math.hypot(W, H) * 1.15
    arc = 2 * math.pi / arms
    rot = u * arc  # turn exactly one arm-step per loop -> seamless
    ratio = math.exp(arc)          # log-polar grid: radial step matches arc step
    r = H * 0.05; ring = 0
    while r < maxr:
        depth = r / maxr
        k = ease(depth * 1.25)      # far from the centre = near the viewer: big and bright
        twist = 0.35 * math.log(r)
        for a_i in range(arms):
            a = rot + arc * (a_i + 0.5 * (ring % 2)) + twist
            x = cx + r * math.cos(a); y = cy + r * math.sin(a)
            if not (-120 < x < W + 120 and -120 < y < H + 120): continue
            cv.sq(x, y, r * arc * 0.58, 0.06 + 0.94 * k ** 1.5, angle=a + math.pi / 4)
        r *= ratio; ring += 1

def p_triangles(cv, u, W, H):
    """Each cell split corner-to-corner into two triangles; a chevron wave flips which half lights up."""
    pitch = H / 14; cols, rows, ox, oy = grid(W, H, pitch)
    period = W / 2.0
    for i in range(cols):
        for j in range(rows):
            x0 = ox + (i - 0.5) * pitch; y0 = oy + (j - 0.5) * pitch; x1 = x0 + pitch; y1 = y0 + pitch
            xc = x0 + pitch / 2; yc = y0 + pitch / 2
            q = ((xc + abs(yc - H / 2) * 1.0) / period - u) % 1.0
            k = ease(abs(2 * q - 1))
            g = 0.06 * pitch  # gutter keeps the triangles reading as separate shapes
            upper = [(x0 + g, y0 + g), (x1 - g, y0 + g), (x0 + g, y1 - g)]
            lower = [(x1 - g, y0 + g * 2), (x1 - g, y1 - g), (x0 + g * 2, y1 - g)]
            if (i + j) % 2:
                upper = [(x1 - g, y0 + g), (x1 - g, y1 - g), (x0 + g, y0 + g)]
                lower = [(x0 + g, y0 + g * 2), (x1 - g * 2, y1 - g), (x0 + g, y1 - g)]
            cv.tri(upper, 0.12 + 0.88 * k)
            cv.tri(lower, 0.12 + 0.88 * (1 - k) * 0.55)

PATTERNS = [
    # name,            fn,           pair
    ("01-hourglass",   p_hourglass,  "navy-cloud"),
    ("02-shimmer",     p_shimmer,    "canopy-lime"),
    ("03-twinkle",     p_twinkle,    "plum-orchid"),
    ("04-dashes",      p_dashes,     "crimson-pink"),
    ("05-diagonal",    p_diagonal,   "gold-vargas"),
    ("06-wave",        p_wave,       "ocean-zen"),
    ("07-burst",       p_burst,      "crimson-pink"),
    ("08-vortex",      p_vortex,     "plum-orchid"),
    ("09-triangles",   p_triangles,  "canopy-lime"),
]

def render_frame(args):
    name, idx, n, W, H, out = args
    fn, pair = {p[0]: (p[1], p[2]) for p in PATTERNS}[name]
    cv = Canvas(W, H, pair); fn(cv, idx / n, W, H)
    path = os.path.join(out, name, f"f{idx:04d}.png"); cv.out().save(path)
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--w", type=int, default=1920); ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--dur", type=float, default=8.0)
    ap.add_argument("--only", default=""); ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    names = [p[0] for p in PATTERNS if not a.only or p[0] in a.only.split(",")]
    n = int(a.fps * a.dur)
    for name in names: os.makedirs(os.path.join(a.out, name), exist_ok=True)
    if a.preview:  # one still per pattern at u=0.3
        for name in names:
            fn, pair = {p[0]: (p[1], p[2]) for p in PATTERNS}[name]
            cv = Canvas(a.w, a.h, pair); fn(cv, 0.3, a.w, a.h); cv.out().save(os.path.join(a.out, f"{name}.png"))
        return
    jobs = [(name, i, n, a.w, a.h, a.out) for name in names for i in range(n)]
    with Pool(os.cpu_count()) as pool:
        for k, _ in enumerate(pool.imap_unordered(render_frame, jobs, chunksize=4)):
            if k % 200 == 0: print(f"{k}/{len(jobs)}", flush=True)
    for name in names:
        d = os.path.join(a.out, name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-i", os.path.join(d, "f%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", "-preset", "slow", "-movflags", "+faststart",
                        os.path.join(a.out, f"{name}.mp4")], check=True)
        print("wrote", name)

if __name__ == "__main__":
    main()
