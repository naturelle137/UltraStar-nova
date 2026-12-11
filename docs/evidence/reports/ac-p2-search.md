---
id: ac-p2-search
evidence: ML-E1 + ML-E2 (ML-C7 L1, L2); ML-E3 + ML-E4 recorded for L4/L5, not credited
wp: WP-M3-07
traces: AC-P2 row 7, KPI-04.SRCH, KPI-04.NAV, KPI-04.BG, KPI-06, DS-LIB-SCALE, DS-Q, ML-C7, LC-U, VM-02, VM-03
date: 2026-12-11
---

# AC-P2 row 7: search at scale

Lyric-free: counts, numbers and query ids only. Corpus queries and per-query records stay under `$USN_WORK_DIR/runs/`. Machine-readable summaries: [ac-p2-search.json](ac-p2-search.json).

## 1. Verdict

| Item | Result |
|---|---|
| AC-P2 row 7: KPI-04.SRCH, NAV Q at DS-LIB-SCALE 5,000, RC-SIM LC-U | **pass**: p95 28 ms, 20 ms (Q 0.1 s) |
| AC-P2 row 7: KPI-06 suite, RC-SIM LC-U | **green**: every query of every deterministic class, DS-LIB-SCALE 5,000 and corpus |
| Rendering on the iGPU | every RC-SIM run: `Intel UHD Graphics 630` (OpenGL, Compatibility); the harness fails a run with another device |
| 10,000 entries | not triggered: corpus 525 songs; every p95 at 5,000 is below the Q limit by more than a factor of 2 |
| ML-C7 | L1 and L2 proposed (§6); L4 and L5 evidence recorded, not credited |

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.15 (on `main` before the runs) |
| KPI block versions | KPI-04 v1; KPI-06 = VM-01 suite (not versioned, KPI-G13) |
| Split / gate list | none (generated library; full corpus) |
| Manifest | corpus-v2, full manifest sha256 `2e906d39…4caa`; 525 `.txt` files, 0 changed against it (checked after the runs) |
| RC / LC | RC-SIM `rc-sim/0.2-uncalibrated`, LC-U; RC-DEV, LC-U |
| Commit | product: `d2929b2` (contains `main` `665c638`); harness: `d2929b2`, for the RC-SIM KPI-06 run on the generated library `39d013b` (harness change only) |
| Methods | `product/tests/measure_search.py` through the control interface (DR-IF10); oracles `usn.libscale` (DS-Q), for the corpus over title and artist read by `usn.libindex` / `usn.codec`; evaluation `usn.response`; Rust core release build; Godot 4.7.2 (Compatibility renderer, OpenGL, Mesa 26.3.1); null audio driver |
| GPU | RC-SIM: iGPU UHD 630, dGPU hidden from Vulkan. RC-DEV KPI-04: dev PC default |
| Display | KPI-04 and RC-SIM KPI-06: window 1920×1080 in a nested headless Gamescope at 60 Hz. RC-DEV KPI-06: headless |
| Seeds | library and DS-Q 7; input order and pauses 8, 9, 10 (runs 1–3); bootstrap 7 |
| Corpus access | read-only through the owner wrapper (M1-R1) |
| Run ids | `job8439-p-sim-5000` (KPI-06), `job8439-n-sim-5000` (KPI-04), `job8439-n-sim-corpus`, `job8439-n-dev-5000`, `job8439-n-dev-corpus` |

## 3. KPI-06

Pass rule per query: an oracle result among the first 10 rows. Generated: 100 queries per class. Corpus: every song a class can be built from. RC-SIM and RC-DEV give identical counts.

| Class | 5,000 generated: pass / n (Wilson 95 %) | Corpus: pass / n (Wilson 95 %) |
|---|---|---|
| exact title | 100 / 100 (0.963..1) | 525 / 525 (0.993..1) |
| exact artist | 100 / 100 (0.963..1) | 525 / 525 (0.993..1) |
| prefix | 100 / 100 (0.963..1) | 522 / 522 (0.993..1) |
| case/diacritics | 100 / 100 (0.963..1) | 15 / 15 (0.796..1) |
| multi-word | 100 / 100 (0.963..1) | 420 / 420 (0.991..1) |
| fuzzy (reported, not judged; Q is TH-X, OA-04) | 100 / 100 | 511 / 524 (0.958..0.985) |

## 4. KPI-04 at DS-LIB-SCALE 5,000

Three runs per RC, each with a fresh configuration. Values from the product event log (`ui_presented.t_ms − input_t_ms`). SRCH: one character typed or erased (DS-Q queries, up to 12 characters). NAV: line and page moves. BG: type, erase and two list moves per requested rescan, every `.txt` touched first so that all 5,000 songs are read again. CI: bootstrap over inputs, 2,000 resamples.

| RC | Quantity | n | median ms | p95 ms pooled (95 % CI) | p95 per run | max ms | F (1.0 s) | Q (0.1 s) |
|---|---|---|---|---|---|---|---|---|
| RC-SIM | SRCH | 920 | 22 | 28 (28..28) | 28, 27, 25 | 48 | pass | pass |
| RC-SIM | NAV | 900 | 17 | 20 (20..20) | 20, 20, 20 | 39 | pass | pass |
| RC-SIM | BG.SRCH | 450 | 21 | 28 (27..32) | 28, 33, 22 | 74 | pass | pass |
| RC-SIM | BG.NAV | 450 | 17 | 20 (20..20) | 20, 20, 20 | 24 | pass | pass |
| RC-DEV | SRCH | 920 | 17 | 18 (17..18) | 17, 19, 17 | 33 | pass | pass |
| RC-DEV | NAV | 900 | 17 | 17 (17..17) | 17, 17, 17 | 20 | pass | pass |
| RC-DEV | BG.SRCH | 450 | 17 | 17 (17..17) | 20, 17, 17 | 30 | pass | pass |
| RC-DEV | BG.NAV | 450 | 17 | 17 (17..17) | 17, 17, 17 | 17 | pass | pass |

| Quantity | Result |
|---|---|
| IMP, 5,000 | completes in all 6 runs: RC-SIM 1.27–1.31 s, RC-DEV 0.70–0.72 s (warm file cache); F met, Q is TH-X (OA-16), not judged |
| LIST | **diagnostic**: the timed samples use a rescan requested by the harness: p90 0.73 s (RC-SIM), 0.41 s (RC-DEV), n = 30 each. Without a request the product listed the watched file after 1.5–1.9 s (RC-SIM) and 3.0–4.3 s (RC-DEV), n = 3 each, polled every 0.2 s |
| Rescan during BG | RC-SIM 0.80–1.04 s, RC-DEV 0.45–0.56 s |
| RC-SIM validity | every counted run valid (no violation, ballast share met); non-scope CPU ≤ 6.6 % of the host, ≤ 2.1 % of the group (limit 10 %); no OOM kill |
| Memory peak of the scope | KPI-04 0.65 GB; KPI-06 on the corpus 1.35 GB |
| Rejected RC-SIM runs at this product commit | 1: KPI-06 on the generated library (`job8439-n-sim-5000`, non-scope CPU 18.6 % of the host from other jobs; same pass counts), repeated |

## 5. Limits and residual bias

- Nested headless Gamescope: no monitor, desktop compositor or scan-out in the measured path.
- "Input" is the product taking a control command, not a controller event; "presentation" is the frame after drawing, not light on a screen. Controller operation is KPI-08 (WP-M3-08).
- Song preview: the generated library has 20 ms silent audio stubs, so decoding a real song for the preview is not part of the SRCH, NAV or BG load.
- BG is a rescan beside the shown list. The product shows no list during the first import of a folder, so that case has no input to time.
- IMP and BG read freshly written files from the page cache: no cold-cache value.
- RC-SIM is uncalibrated; UHD 630 is not the NUC's iGPU (R-19).
- Generated libraries use a small vocabulary. One corpus of one owner (R-07). The corpus oracle reads title and artist with the reference tooling the product mirrors.
- Other agent jobs shared the host, one of them driving virtual gamepads. An input from outside inside a command window fails a run; counted runs had none. All runs hid `/dev/input` from the product.

## 6. Credits

| Level | Evidence | State |
|---|---|---|
| ML-C7 L1 | scripted end-to-end run with first values (ML-E1, ML-E2): §7 | proposed |
| ML-C7 L2 | KPI-06 green and KPI-04 SRCH, NAV, BG ≥ F on RC-DEV (§3, §4); technology record and admission [ADR-0036](../../decisions/0036-library-storage.md) (ML-E7) | proposed |
| ML-C7 L4 | RC-SIM LC-U values ≥ F (ML-E3, ML-E4) | recorded; credit after L3 (WP-M3-08, ML-R1; batch M3-C02) |
| ML-C7 L5 | RC-SIM LC-U values ≥ Q | recorded; credit after L4 and owner acceptance (ML-E6) |

## 7. Recompute (GOV-RV2)

```
# host, after scripts/dev/with-cargo.sh product/build.sh --release
# W = owner corpus wrapper; X = bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --die-with-parent --  (Gamescope inside W; add --tmpfs /dev/input if another job drives virtual gamepads)
# M = uv run --project tools --locked python -I product/tests/measure_search.py
W X M --run-id NEW_A --set 5000 --phase kpi06 --rcsim --display gamescope
W X M --run-id NEW_B --set 5000 --phase kpi04 --bg 300 --rcsim --display gamescope
W X M --run-id NEW_C --set corpus --phase kpi06 --per-class 1000 --rcsim --display gamescope
# RC-DEV: the same without --rcsim (KPI-06 then runs headless)
# stored runs: usn.response over $USN_WORK_DIR/runs/ID/kpi04-rN/response.jsonl and response-bg.jsonl
uv run --project tools --locked python -I -m usn.response LOG
```
