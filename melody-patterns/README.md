# Melody — Vivid pattern motion

Seamless 1080p loops of square / diamond / triangle grid motion, each recreated **cell-for-cell**
from a Behance reference and recolored into one **AdVenture Vivid 2026** tone-on-tone pair.
Every corner is square (no rounding).

## What's here
- `trace_measure.py` — measures a reference GIF on its grid: per cell, per frame, the square's
  size and brightness. Writes a `.npz`.
- `trace_render.py` — redraws a `.npz` exactly, in a `--ground`/`--ink` Vivid pair, as an MP4.
- `blob_trace.py` — for free-placed / rotated squares (radial bursts): traces squares straight
  from a GIF and redraws them. Needs the reference GIF.
- `render.py` — the original *procedural* (non-traced) pattern generator. Superseded by the traced
  versions for accuracy; kept for reference.
- `measurements/*.npz` — the committed measured motion for the grid patterns. The grid patterns
  regenerate from these with **no network and no reference files**.
- `manifest.json` — every pattern: id, name, Vivid pair, ground/ink hex, which measurement file,
  source GIF URL, and method.

## Re-render everything
    ./render_all.sh out      # writes out/<id>-<pair>.mp4 for every grid pattern

## Palette (Vivid 2026 pairs — deep / bright)
navy-cloud #283750/#B4C8E1 · canopy-lime #0F503C/#BACD2D · plum-orchid #5E1756/#C8AFF0
crimson-pink #9B0032/#F3BDAF · gold-vargas #8B5F13/#EAC857 · ocean-zen #007891/#14C8EB
(Light-ground variants flip the pair, e.g. cloud-navy, pink-crimson.)

## Source & scope
Reference: Behance gallery 256707017 "AIRTABLE | BRAND PATTERN" (Please Call Me Champ, Airtable
Omni launch). We reproduce the **shape language and motion**, recolored to Vivid with square
corners — not Airtable's brand artwork. See manifest.json for per-pattern source URLs.
