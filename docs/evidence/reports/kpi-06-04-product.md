---
id: kpi-06-04-product
evidence: ML-E2 (KPI-06 and first KPI-04 values measured with the product); no credit proposed
wp: WP-M2-18
traces: DR-M15, KPI-06, KPI-04, DS-Q, DS-LIB-SCALE, ML-C7, VM-02
date: 2026-12-05
---

# Search correctness (KPI-06) and library responsiveness (KPI-04), measured with the product

Counts and query ids only; no title, artist, lyric or path. Corpus queries and per-query records stay under `$USN_WORK_DIR/runs/`. Machine-readable summaries: [kpi-06-04-product.json](kpi-06-04-product.json).

## 1. Result

| Quantity | Data | Result |
|---|---|---|
| KPI-06 deterministic classes | DS-LIB-SCALE 5,000 | **fail**: class `prefix` 87 / 100; the other four classes complete. Defect [#446](https://github.com/naturelle137/UltraStar-nova/issues/446) |
| KPI-06 deterministic classes | corpus (525) | pass: every query of every class |
| KPI-04.SRCH, NAV p95 | DS-LIB-SCALE 5,000 | 17 ms, 17 ms: within F (1.0 s) and Q (0.1 s) of KPI-04 v1, with the limits of §5 |
| KPI-04.SRCH, NAV p95 | DS-LIB-SCALE 500, corpus | 17 ms (no threshold at these sizes) |
| KPI-04.IMP | 500 / 5,000 / corpus | completes in every run: 0.016–0.017 s / 0.137–0.154 s / 0.133–0.134 s (warm file cache) |
| KPI-04.LIST | 500 / 5,000 | **diagnostic**: the product lists an added song only after a rescan. Gap [#447](https://github.com/naturelle137/UltraStar-nova/issues/447) |
| KPI-04.BG | – | not measured (§4) |

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.12 |
| KPI block versions | KPI-04 v1; KPI-06 = VM-01 suite (not versioned, KPI-G13) |
| Split / gate list | none (full corpus) |
| Manifest | corpus-v2, full manifest sha256 `2e906d39…4caa`; 525 `.txt` files, 0 changed against it (checked after the runs; audio not read by these runs) |
| RC / LC | RC-DEV (dev PC, host, no RC-SIM; calibration not applicable); LC-U |
| Product commit | `product/core` and `product/godot` as at `fefde8b`; harness `cae3ccc` |
| Methods | `product/tests/measure_search.py` through the control interface (DR-IF10); oracles `usn.libscale` (DS-Q), for the corpus over title and artist read by `usn.libindex` / `usn.codec`; evaluation `usn.response`; Rust core release build; Godot 4.7.2 (Compatibility renderer, OpenGL, Mesa 26.3.1, RX 6900 XT); null audio driver |
| Display | KPI-06: headless. KPI-04: window 1920×1080 in a nested headless Gamescope 3.17.0 at 60 Hz (§5) |
| Seeds | library and DS-Q 7; input order and pauses 8, 9, 10 (runs 1–3) |
| Corpus access | read-only through the owner wrapper (M1-R1) |
| Run ids | `job7568-l5000`, `job7568-l5000-c20`, `job7568-corpus`, `job7568-k04-500`, `job7568-k04-5000`, `job7568-k04-corpus` |

## 3. KPI-06

Pass rule per query: an oracle result among the first 10 rows after the query is entered. Synthetic: 100 queries per class. Corpus: every song a class can be built from (a one-word title has no multi-word query; `fold` needs a title that folding changes beyond case).

| Class | 5,000 generated: pass / n (Wilson 95 %) | Corpus: pass / n (Wilson 95 %) |
|---|---|---|
| exact title | 100 / 100 (0.963..1) | 525 / 525 (0.993..1) |
| exact artist | 100 / 100 (0.963..1) | 525 / 525 (0.993..1) |
| prefix | **87 / 100** (0.790..0.922) | 522 / 522 (0.993..1) |
| case/diacritics | 100 / 100 (0.963..1) | 15 / 15 (0.796..1) |
| multi-word | 100 / 100 (0.963..1) | 420 / 420 (0.991..1) |
| fuzzy (reported, not judged; Q is TH-X, OA-04) | 100 / 100 | 511 / 524 (0.958..0.985) |

| Finding | Detail |
|---|---|
| `prefix` misses (13) | All are title-prefix queries. In 8 the typed text is also the full name of one artist with 51–66 songs, which fill the first rows: the product ranks every exact match before any prefix match. The other 5 end in a space, which the product trims, leading to the same case (one artist name with 49–67 songs). With 20 queries per class (generator default) 17 / 20 pass. `usn.libsearch` passes 100 / 100 on the same queries |
| Corpus fuzzy misses (13) | 11 queries are longer than the 40 characters the search accepts (`QUERY_MAX`), so the cut query is more than one edit from the title; 2 target the two songs listed invalid, which the typo match skips |
| Corpus queries over 40 characters | 12 exact-title, 2 exact-artist, 1 case/diacritics: all pass, the cut query still matches as a prefix |

## 4. KPI-04

Three runs per data set, each with a fresh configuration (initial import), then keystrokes and list moves; values from the product event log (`ui_presented.t_ms − input_t_ms`; import from `screen.songs` to `songs.ready`). SRCH: one character typed or erased, queries taken from DS-Q (typed up to 12 characters). NAV: line and page moves on the full list. Inputs arrive 30–80 ms apart after the previous reply. All 9 runs presented 60.0 frames/s and met the quiet-host rule of the harness (host busy ≤ 10 % in a 10 s window before and after, ≤ 20 % during the run including the product): before 0.4–0.9 %, during 1.4–1.9 %, after 0.4–0.6 %; dGPU idle before and after.

| Data | Quantity | n (pooled) | median ms | p95 ms (each run and pooled) | max ms |
|---|---|---|---|---|---|
| 500 | SRCH / NAV | 940 / 900 | 17 / 16 | 17 / 17 | 17 / 17 |
| 5,000 | SRCH / NAV | 920 / 900 | 17 / 16 | 17 / 17 | 46 / 17 |
| corpus 525 | SRCH / NAV | 946 / 900 | 16 / 16 | 17 / 17 | 21 / 17 |

The values are one frame period: the list is updated in the frame that handles the input. Diagnostic, from sending the command to the presentation (includes the wait for the next frame): p95 32–33 ms, median 24–26 ms, in every run.

| Data | IMP total s (runs 1–3) | songs/min | LIST diagnostic p90 s (n) |
|---|---|---|---|
| 500 | 0.016, 0.017, 0.017 | 1.8–1.9 million (one frame: lower bound of the resolution) | 0.034 (30) |
| 5,000 | 0.154, 0.137, 0.137 | 1.9–2.2 million | 0.123 (30) |
| corpus 525 | 0.134, 0.133, 0.134 | 235–237 thousand | not measured: the corpus is read-only (M1-R1) |

| Quantity | Status against the metrics.md procedure |
|---|---|
| SRCH, NAV | follows procedure and conditions (scripted automation, product log, RC-DEV LC-U); limits in §5 |
| IMP | completes without failure (F); Q is TH-X (OA-16), not judged |
| LIST | diagnostic. Reason: no automatic detection exists (6 of 6 watches of 60 s: not listed). The values are file in place → `songs.ready` of a rescan requested at once |
| BG | not measured. Reason: not a deliverable of WP-M2-18; the initial import shows no list to search or move in, and an import lasts under 0.2 s at 5,000 generated songs |
| 10,000 entries | not triggered: the owner collection has 525 songs, and p95 at 5,000 is below the Q limit by more than a factor of 2 |

## 5. Limits and residual bias

- **No visible window.** WP-M2-18 asks for one; the desktop session had no active output (the compositor offered no `wl_output`, Xwayland screen 0×0) and a window on it presented 1 frame/s. KPI-04 therefore ran in a nested headless Gamescope. No monitor, desktop compositor or scan-out is in the measured path.
- "Input" is the product taking a control command, not a hardware key or controller event; "presentation" is the frame after drawing (`frame_post_draw`), not light on a screen. Device, input queue (at most one frame, in the send-to-presentation figure) and display delay are not in the product-log values.
- IMP ran on freshly written (generated) or previously read (corpus) files: no cold-cache value. The product polls the scan once per frame, so IMP has a resolution of one frame.
- RC-DEV only: no statement for the reference platform (L4 needs RC-SIM LC-U).
- Generated libraries use a small vocabulary, so many artists equal one word; this makes the `prefix` case of #446 far more frequent than on the owner corpus, where it did not occur. One corpus of one owner (R-07).
- The corpus oracle reads title and artist with the reference tooling the product mirrors; a shared misreading would not show.

## 6. Credits

None proposed. ML-C7 L2 needs KPI-06 green: open until #446 is fixed and §3 is re-measured.

## 7. Recompute (GOV-RV2)

```
# host, after product/build.sh --release; M = uv run --project tools --locked python -I product/tests/measure_search.py
# W = owner corpus wrapper (read-only mount, sets USN_WORK_DIR)
W $M --run-id NEW_A --set 5000 --phase kpi06 --per-class 100
W $M --run-id NEW_B --set corpus --phase kpi06 --per-class 1000
# Gamescope needs its own X socket directory inside the wrapper's user namespace
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --die-with-parent -- $M --run-id NEW_C --set 5000 --phase kpi04 --display gamescope
#   likewise --set 500 and --set corpus
# result: $USN_WORK_DIR/runs/ID/summary-<phase>.json; usn.response input: runs/ID/kpi04-rN/response.jsonl
```
