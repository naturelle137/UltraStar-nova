---
id: frame-cost-rcsim
evidence: ML-E4 input (frame time of the play screen in RC-SIM); no credit proposed
wp: WP-M3-01
traces: ADR-0029, UID-F2, UID-F5, TL-K7, TL-K5, TL-K8, LC-1, ML-C1, ML-C19, DR-HW01
date: 2026-12-10
---

# Frame cost of the play screen on the iGPU in RC-SIM LC-1

Numbers and song ids only; no title, artist, lyric or path. Per-run logs stay under `$USN_WORK_DIR`. Machine-readable summary: [frame-cost-rcsim.json](frame-cost-rcsim.json).

## 1. Result

| ID | Finding |
|---|---|
| FC-1 | GPU time is not the limit: p99 ≤ 10.5 ms of a 16.7 ms frame in every setting (full glow, native: p99 6.8 ms, max 7.3 ms). |
| FC-2 | No setting is free of late frames: 0.85–1.53 % of the frames pooled over 3 songs. The WP-M3-01 criterion "default = best-looking setting without late frames in play" is **not met by any setting**. |
| FC-3 | Default stays full glow at render scale 100 %: no other setting meets the criterion either, so none is chosen over the best-looking one. |
| FC-4 | Render scale 77 % (FSR 1.0 ultra quality, the best step) costs more GPU time than native here (p50 7.9 vs 6.2 ms at full glow). |
| FC-5 | Reduced glow saves about 0.6 ms GPU time (p50) and had fewer late frames in all 6 song/scale pairs; the native-scale difference is confounded (§4), the 77 % difference is small (1.13 vs 0.99 % pooled). |
| FC-6 | Notes and lyrics are drawn in every setting (glow only changes decoration, UID-F2). |

## 2. Figures

1920x1080 / 60 Hz. Interval = time between consecutive drawn frames while the song plays; late = interval > 25 ms (at least one refresh missed). 3 runs (songs) per row, about 30,000 frames.

| Glow, scale | Interval p50 / p95 / p99 / max (ms) | GPU p50 / p95 / p99 / max (ms) | Late frames | Late share |
|---|---|---|---|---|
| full, 100 % | 17.47 / 20.54 / 28.94 / 159.19 | 6.23 / 6.68 / 6.80 / 7.26 | 458 | 1.53 % |
| reduced, 100 % | 17.73 / 20.50 / 23.84 / 173.04 | 5.60 / 5.95 / 6.09 / 6.42 | 256 | 0.85 % |
| full, 77 % | 17.50 / 20.31 / 26.02 / 64.34 | 7.94 / 9.17 / 10.29 / 20.36 | 340 | 1.13 % |
| reduced, 77 % | 16.97 / 20.25 / 24.74 / 59.56 | 7.85 / 9.14 / 10.27 / 20.08 | 299 | 0.99 % |

Late share per song (non-scope host CPU of that run in brackets):

| DS-GATE-C song | Length | full, 100 % | reduced, 100 % | full, 77 % | reduced, 77 % |
|---|---|---|---|---|---|
| `d8dc103780adc43a` | 203 s | 1.21 % (9.6 %) | 0.06 % (1.2 %) | 0.42 % (1.3 %) | 0.26 % (1.0 %) |
| `018d13ad20a4ce4c` | 248 s | 2.01 % (8.2 %) | 1.48 % (1.8 %) | 1.75 % (1.3 %) | 1.62 % (1.2 %) |
| `4ad315626228f458` | 152 s | 1.00 % (7.3 %) | 0.58 % (5.9 %) | 0.79 % (5.6 %) | 0.67 % (1.3 %) |

Frames of the first 2 s of play: 0 late at 100 %, 3 per setting at 77 %. The `max` values are single stalls.

## 3. Where the late frames come from

| ID | Observation | Marker |
|---|---|---|
| FC-7 | Profile floor: an almost empty Godot scene (one moving 200x200 rect, same wrapper and gamescope flags, 150 s) had 0.27 % late frames (0.02 % with 2 ms busy CPU per frame) and the same interval jitter (p95 20.1 ms, p99 21.9 ms). Part of the lateness is the pacing of nested gamescope under the CPU ballast (R-19). | measured, 1 run each (`rcsim-20261210T222948Z-1523542`, `rcsim-20261210T223221Z-1527690`) |
| FC-8 | The play screen is above that floor on 2 of 3 songs. Late share rises with the notes on screen and while a note is sung (`018d…`: 1.1–1.3 % with up to 7 notes within 3 s, 2.3–3.7 % with 8 or more; sung 2.1 % vs not sung 1.4 %); they recur at similar song positions in all settings. | measured, exploratory |
| FC-9 | The cause is not located. GPU time is flat through the late frames; the GDScript frame logic outside `_draw` takes p99 0.3 ms (dev PC, headless); the script cost of `highway.gd` `_draw` (a neon style box per note, redrawn every frame) is not measured. | [HYPOTHESIS] CPU cost of drawing the note track |

## 4. Limits

- RC-SIM only, no reference-platform claim: the iGPU is a UHD 630, not the NUC's (R-19, DR-HW01); the profile is uncalibrated.
- The interval is taken in the product (`frame_post_draw`), not at gamescope's presentation; the nested compositor is headless.
- At native scale the full-glow run of each song was the first of its series and had more foreign CPU use (7–10 %) than the reduced run (1–6 %), within the 10 % hygiene limit; R-19 says such differences are no evidence of an effect.
- The microphone input is a sine at each note's pitch (AT-02), not a voice.
- 5 runs were invalid by host hygiene (non-scope CPU 10.9–30.5 %, limit 10 %) and were repeated; no valid run was discarded.

## 5. ADR-0029 revisit trigger

The trigger ("frame-time evidence shows the look does not fit the budget") has **not** fired on the evidence available: the GPU budget holds with full glow, and reduced glow does not remove the late frames. It stays open until the cause of FC-8 is located.

## 6. Defect found

The FSR 1.0 canvas shaders read `TEXTURE` inside a function, which Godot does not allow: they never compiled, so every render scale below 100 % showed a plain upscale instead of FSR. Fixed in the same change (`ui/fsr1.gd`); all 77 % figures above are with the compiled shaders.

## 7. Stamps and method

| Stamp | Value |
|---|---|
| metrics.md | RC-SIM `rc-sim/0.2-uncalibrated`, LC-1 |
| Product | release build at `33e62aa` (the later merge of #593 changes nothing the play screen draws); Godot 4.7.2, Compatibility renderer |
| GPU | `Mesa Intel(R) UHD Graphics 630 (CML GT2)`; Vulkan enumeration in scope: exactly the Intel integrated GPU, dGPU absent (KPI-11 (a)) |
| Tool | `usn-framecost` ([tools/README.md](../../../tools/README.md)): one RC-SIM run per song and setting, song chosen on the song list (cover backdrop), `--usn-frame-log` |
| Songs | 3 of gate-c/v1: lowest, middle and highest note density |
| Run ids | `per_run[].run_id` in the JSON |
| Corpus access | read-only through the owner wrapper (M1-R1); song folder copies under `$USN_WORK_DIR`, removed after each run |

```
uv run --project tools --locked usn-framecost run --out $USN_WORK_DIR/framecost-597 --song A.txt --song B.txt --song C.txt
uv run --project tools --locked usn-framecost report --out $USN_WORK_DIR/framecost-597
```
