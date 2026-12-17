"""Redraw a measured grid animation exactly, in a Vivid tone-on-tone pair with square corners.

Input: sizes.npy (frames x rows x cols, square edge in source px), measured from a
reference loop on a regular grid (pitch, origin). Each cell is redrawn as a hard-cornered
square of the same size, at the same position and on the same frame.

Usage: python3 trace_render.py sizes.npy OUT.mp4 --pitch 29.18 --ox 13.75 --oy 14 \
         --srcw 1400 --bg "#283750" --fg "#B4C8E1" [--fps 60 --loops 5]
"""
import argparse, os, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw

def hx(h):
    h = h.lstrip("#"); return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

ap = argparse.ArgumentParser()
ap.add_argument("sizes"); ap.add_argument("out")
ap.add_argument("--pitch", type=float, required=True); ap.add_argument("--ox", type=float, required=True)
ap.add_argument("--oy", type=float, required=True); ap.add_argument("--srcw", type=float, required=True)
ap.add_argument("--bg", required=True); ap.add_argument("--fg", required=True)
ap.add_argument("--w", type=int, default=1920); ap.add_argument("--h", type=int, default=1080)
ap.add_argument("--fps", type=int, default=60); ap.add_argument("--loops", type=int, default=5)
a = ap.parse_args()

S = np.load(a.sizes); T, R, C = S.shape
SS = 2; k = a.w / a.srcw * SS
bg, fg = hx(a.bg), hx(a.fg)
tmp = tempfile.mkdtemp()
for t in range(T):
    im = Image.new("RGB", (a.w * SS, a.h * SS), bg); d = ImageDraw.Draw(im)
    for j in range(R):
        cy = (a.oy + j * a.pitch) * k
        for i in range(C):
            s = S[t, j, i] * k / 2
            if s < 0.5: continue
            cx = (a.ox + i * a.pitch) * k
            d.rectangle([cx - s, cy - s, cx + s, cy + s], fill=fg)
    im.resize((a.w, a.h), Image.BOX).save(os.path.join(tmp, f"f{t:04d}.png"))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(a.loops - 1), "-framerate", str(a.fps),
                "-i", os.path.join(tmp, "f%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14",
                "-preset", "slow", "-movflags", "+faststart", a.out], check=True)
print("wrote", a.out, T, "frames x", a.loops)
