"""Redraw a measured grid animation exactly, in a Vivid tone-on-tone pair with square corners.

Reads the .npz from trace_measure.py. Every cell is redrawn as a hard-cornered square at the
same position, size and brightness on the same frame. Brightness maps from the reference's
background (0) to its strongest ink (1) onto GROUND -> INK, two tones of one Vivid family.

Usage: python3 trace_render.py IN.npz OUT.mp4 --ground "#283750" --ink "#B4C8E1" [--fps 60 --min-seconds 8]
"""
import argparse, math, os, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw

def hx(h):
    h = h.lstrip("#"); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float)

ap = argparse.ArgumentParser()
ap.add_argument("npz"); ap.add_argument("out")
ap.add_argument("--ground", required=True); ap.add_argument("--ink", required=True)
ap.add_argument("--w", type=int, default=1920); ap.add_argument("--h", type=int, default=1080)
ap.add_argument("--fps", type=int, default=60); ap.add_argument("--min-seconds", type=float, default=8)
ap.add_argument("--no-tone", action="store_true", help="draw every square at full ink")
a = ap.parse_args()

z = np.load(a.npz)
S, P = z["sizes"], float(z["pitch"]); ox, oy, srcw = float(z["ox"]), float(z["oy"]), float(z["w"])
tone = z["tone"] if ("tone" in z and not a.no_tone) else np.ones_like(S)
if "tone" in z and not a.no_tone:  # normalise so the strongest ink in the clip hits 1
    tone = np.clip(tone / max(np.percentile(tone[S > 2], 99.5), 1e-3), 0, 1)
T, R, C = S.shape
SS = 2; k = a.w / srcw * SS
g, ink = hx(a.ground), hx(a.ink)
tmp = tempfile.mkdtemp()
for t in range(T):
    im = Image.new("RGB", (a.w * SS, a.h * SS), tuple(int(v) for v in g)); d = ImageDraw.Draw(im)
    for j in range(R):
        cy = (oy + j * P) * k
        for i in range(C):
            s = S[t, j, i] * k / 2
            if s < 0.5: continue
            cx = (ox + i * P) * k
            col = tuple(int(round(v)) for v in g + (ink - g) * float(tone[t, j, i]))
            d.rectangle([cx - s, cy - s, cx + s, cy + s], fill=col)
    im.resize((a.w, a.h), Image.BOX).save(os.path.join(tmp, f"f{t:04d}.png"))
loops = max(1, math.ceil(a.min_seconds * a.fps / T))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(loops - 1), "-framerate", str(a.fps),
                "-i", os.path.join(tmp, "f%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14",
                "-preset", "slow", "-movflags", "+faststart", a.out], check=True)
print("wrote", a.out, f"{T} frames x {loops} loops = {T*loops/a.fps:.1f}s")
