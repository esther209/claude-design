#!/usr/bin/env bash
# Re-render every Melody pattern from committed measurements into 1080p seamless loops.
# No network and no reference GIFs needed for the grid patterns: the motion is in measurements/*.npz.
# Usage: ./render_all.sh OUT_DIR
set -euo pipefail
OUT="${1:-out}"; mkdir -p "$OUT"
cd "$(dirname "$0")"
python3 - "$OUT" <<'PY'
import json, subprocess, sys, os
out=sys.argv[1]; m=json.load(open("manifest.json"))
for p in m["patterns"]:
    meas=p["measurement"]
    if not meas: 
        print("skip (needs ref gif, use blob_trace.py):", p["id"], p["name"]); continue
    dst=os.path.join(out, f'{p["id"]}-{p["pair"]}.mp4')
    subprocess.run(["python3","-I","trace_render.py",meas,dst,"--ground",p["ground"],"--ink",p["ink"]],check=True)
PY
echo "Done -> $OUT"
