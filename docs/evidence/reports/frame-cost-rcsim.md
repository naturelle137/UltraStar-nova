---
id: frame-cost-rcsim
evidence: ML-E4 input (frame time of the play screen in RC-SIM); no credit proposed
wp: WP-M3-01
traces: ADR-0029, UID-F2, UID-F5, TL-K7, TL-K5, TL-K8, LC-1, ML-C1, ML-C19, DR-HW01, R-19
date: 2026-12-11
---

# Frame cost of the play screen on the iGPU in RC-SIM LC-1

Numbers and song ids only; no title, artist, lyric or path. Song id = first 12 hex digits of the SHA-256 of the song's `.txt`. Per-run logs stay under `$USN_WORK_DIR`. Machine-readable summary: [frame-cost-rcsim.json](frame-cost-rcsim.json).

## 1. Result

| ID | Finding |
|---|---|
| FC-1 | GPU time is not the limit: p99 ≤ 10.5 ms of a 16.7 ms frame in every setting (full glow, native: p99 6.8 ms, max 7.1 ms). |
| FC-2 | Late frames (interval > 25 ms) are 0.18–0.28 % of the frames in every setting, pooled over 3 songs. Tolerance FC-T: at most 0.30 % (the profile floor FC-7, 0.02–0.27 %, rounded up; fixed before the last 11 of the 12 results were known). **Every setting is within FC-T.** |
| FC-3 | Default stays full glow at render scale 100 %: it is the best-looking setting and it meets the WP-M3-01 criterion "no late frames in play" within FC-T (0.19 %). No default changes. |
| FC-4 | Render scale 77 % (FSR 1.0 ultra quality, the best step) costs more GPU time than native here (p50 7.9 vs 6.2 ms at full glow) and is not needed. Steps below 77 % are not measured. |
| FC-5 | Reduced glow saves about 0.6 ms GPU time (p50); the late share does not tell the glow levels apart (pooled 0.28 % reduced vs 0.19 % full at 100 %; per song the order flips, §2). |
| FC-6 | Notes and lyrics are drawn in every setting (glow only changes decoration, UID-F2). |
| FC-7 | Profile floor: an almost empty Godot scene (one moving 200x200 rect, same wrapper and gamescope flags, 150 s) had 0.27 % late frames (0.02 % with 2 ms busy CPU per frame; interval p95 20.1 ms, p99 21.9 ms): the pacing of nested gamescope under the CPU ballast (R-19). Runs `rcsim-20261210T222948Z-1523542`, `rcsim-20261210T223221Z-1527690`, 1 run each. |
| FC-8 | Cause of the late frames found and fixed: the live score (#565) rescored the whole take on the frame thread every 500 ms, 8 ms early in a song and over 30 ms late in a long one (§3). It now runs in a thread of its own. |

## 2. Figures

1920x1080 / 60 Hz. Interval = time between consecutive drawn frames while the song plays; late = interval > 25 ms (at least one refresh missed). 3 runs (songs) per row, about 30,500 frames, 510 s.

| Glow, scale | Interval p50 / p95 / p99 / max (ms) | GPU p50 / p95 / p99 / max (ms) | Tick p50 / p95 / p99 (ms) | Late frames | Late share |
|---|---|---|---|---|---|
| full, 100 % | 16.71 / 19.99 / 20.88 / 96.72 | 6.23 / 6.67 / 6.80 / 7.13 | 0.03 / 5.73 / 6.78 | 57 | 0.19 % |
| reduced, 100 % | 17.86 / 20.32 / 22.61 / 267.58 | 5.61 / 5.96 / 6.10 / 6.39 | 0.03 / 1.80 / 2.34 | 86 | 0.28 % |
| full, 77 % | 16.71 / 20.05 / 21.73 / 98.16 | 7.95 / 9.16 / 10.22 / 16.49 | 0.03 / 2.30 / 6.58 | 85 | 0.28 % |
| reduced, 77 % | 16.85 / 20.02 / 20.89 / 88.47 | 7.86 / 9.33 / 10.44 / 19.54 | 0.03 / 2.48 / 6.68 | 55 | 0.18 % |

Tick = time of the core's per-frame call (`UsnApp.tick`) on the frame thread. Late share per song (length of the play; non-scope host CPU of the run in brackets):

| DS-GATE-C song | Length | full, 100 % | reduced, 100 % | full, 77 % | reduced, 77 % |
|---|---|---|---|---|---|
| `033a94157c06` | 124 s | 0.22 % (1.6 %) | 0.60 % (5.6 %) | 0.85 % (9.5 %) | 0.52 % (5.3 %) |
| `a74a83e071cb` | 148 s | 0.04 % (0.3 %) | 0.06 % (0.4 %) | 0.08 % (0.3 %) | 0.09 % (0.4 %) |
| `c85a2eb10eeb` | 238 s | 0.26 % (5.5 %) | 0.26 % (4.6 %) | 0.11 % (1.7 %) | 0.06 % (0.4 %) |

The lengths are the logged play time. A single run can exceed FC-T (`033a…` at 77 %: 0.85 %, run with 9.5 % foreign CPU, near the 10 % hygiene limit); R-19 says differences between runs with unequal foreign CPU are no evidence of an effect. The `max` values are single stalls (host preemption of the frame thread; the largest, 268 ms, is one stall in 30,466 frames).

## 3. Where the late frames came from (FC-8)

Measured on the song with the most late frames (`c85a…`, full glow, native; 1 run per row, build before the fix, temporary instrumentation that is not part of the product; runs under `$USN_WORK_DIR/framecost-597b`).

| ID | Observation |
|---|---|
| FC-9 | In late frames about 30 ms pass between the start of the frame's processing and the start of its draw (median 30.4 ms; all frames 2.4 ms) and the present takes 0.6 ms: the frame thread is late, not the GPU or the compositor. In those frames the thread is on a CPU for 15.9 ms and waits runnable for 14.3 ms (scheduler counters of the thread; the ballast takes half of every period, ADR-0018). |
| FC-10 | The time is in `UsnApp.tick`: median 0.02 ms, but 23.7 ms in the late frames. In the run without the backdrop animation 182 of its 219 late frames have a tick over 8 ms, and the spikes recur every 30 frames (170 of 412 intervals 30, 195 of 29 or 31): the 500 ms live score. Their median height grows with the song, 8.6 ms in its first seventh to 31.3 ms in its last: the score is computed over the whole take so far. |
| FC-11 | Not the cause: the script cost of `highway.gd` `_draw` (0.13 ms with 1 note, 0.31 ms with 12 notes on the dev PC, headless; with `_draw` returning at once the late share stays 2.5 %, a run with 15 % foreign CPU), the lyrics (2.2 % without lyrics vs 1.7 % with), the backdrop (1.6 % without its animation). Without the microphone sine, which drives the pitch trace and the live score, the late share is 1.0 %. |

Fix (this change): `usn_core::score::LiveScore` scores in a thread of its own, one run at a time, collected in the next ticks; the live points trail the singer by one run. Result: §2, tick p99 2.3–6.8 ms (was 23 ms), late share 0.18–0.28 % against 0.85–1.53 % on the same songs, settings and profile before. The result screen's score is unchanged (the final score is computed once at the end).

Left: the tick still takes 5.7 ms at p95 in the full-glow native runs (1.8 ms at reduced); the pitch analysis of the microphone input also runs in `tick` (`pump_capture`). It does not make frames late within FC-T; the share per setting differs by song and run, not systematically by glow. Not examined further.

## 4. Limits

- RC-SIM only, no reference-platform claim: the iGPU is a UHD 630, not the NUC's (R-19, DR-HW01); the profile is uncalibrated.
- The interval is taken in the product (`frame_post_draw`), not at gamescope's presentation; the nested compositor is headless.
- FC-T is an agent choice (decision class: agent), not a threshold of the KPI sheet; it rests on one floor run per variant (FC-7).
- Foreign CPU differs between runs (0.3–9.5 %, hygiene limit 10 %), which moves single runs by a few tenths of a percent.
- The microphone input is a sine at each note's pitch (AT-02), not a voice.
- 12 runs were invalid by host hygiene (non-scope CPU of the host or of the product's CPU group above the 10 % limit, up to 67.7 %) and were repeated; no valid run was discarded. Other jobs' load on the shared host decides the wall time of the campaign.

## 5. ADR-0029 revisit trigger

Not fired: the GPU budget holds with full glow (FC-1) and the late share is within FC-T at the default (FC-3).

## 6. Stamps and method

| Stamp | Value |
|---|---|
| metrics.md | RC-SIM `rc-sim/0.2-uncalibrated`, LC-1 |
| Product | release build at `d5ce0a2`; Godot 4.7.2, Compatibility renderer |
| GPU | `Mesa Intel(R) UHD Graphics 630 (CML GT2)`; Vulkan enumeration in scope: exactly the Intel integrated GPU, dGPU absent (KPI-11 (a)) |
| Tool | `usn-framecost` ([tools/README.md](../../../tools/README.md)): one RC-SIM run per song and setting, song chosen on the song list (cover backdrop), `--usn-frame-log` |
| Songs | 3 of gate-c/v1: lowest, middle and highest note density |
| Run ids | `per_run[].run_id` in the JSON |
| Corpus access | read-only through the owner wrapper (M1-R1); song folder copies under `$USN_WORK_DIR`, removed after each run |

```
uv run --project tools --locked usn-framecost run --out $USN_WORK_DIR/framecost-597 --song A.txt --song B.txt --song C.txt
uv run --project tools --locked usn-framecost report --out $USN_WORK_DIR/framecost-597
```
