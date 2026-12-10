---
id: scoring-rules-v1
evidence: ML-E2 (offline re-scoring §1..§9; product measurement §10, RC-DEV complete, RC-SIM partial)
wp: WP-M2-36 (DR-AD04, M2-C05, M2-C15); WP-M2-41 (§10)
rules: usn.scoring-rules/1 against usn.scoring-rules/0
kpis: KPI-10 F (pass, reference); TL-K6.D range on stored logs (offline re-scoring, not a new TL-K6 measurement)
tool: usn.scorerules (tools/src/usn/scorerules.py), usn.scoring
data: stored DS-REC-R v1 product pitch logs (150 RC-DEV, 100 RC-SIM, 15 take 2; product ae1f0adadce5, MPM); DS-SYN (10 songs, DS-FIX seed 1); no corpus text, audio or path
---

# Scoring rules v1 against v0 (offline)

Decision: [ADR-0034](../../decisions/0034-scoring-rules-v1.md). All numbers: [scoring-rules-v1.json](scoring-rules-v1.json). §1 is unchanged since the first commit of the delivering PR (WP-M2-36), which precedes the first v1 score on DS-REC-R.

Reproduce (stored run directories under `USN_WORK_DIR/runs/`, corpus wrapper `W`): `W uv run --project tools python -m usn.scorerules --dev wp-m2-28-dev-lc1 <one --sim per chunk run of the valid runs of scoring-baseline-classic §5> --take2 wp-m2-28-take2-lc1 --diag wp-m2-32-aligned --diag wp-m2-32-split --out docs/evidence/reports/scoring-rules-v1.json`.

## 1. Decision rules (committed before v1 is scored on DS-REC-R)

Candidate: rules v1 with `timing_tolerance_s` = 0.04 (SPEC.md §Rules v1). The value follows from the calibration bound of ADR-0034 and from KPI-10 on DS-SYN (±50 ms ties the 1-beat shift on 3 of 10 songs; ±40 ms does not). No DS-REC-R data entered the choice.

Data: the stored product pitch logs of [scoring-baseline-classic](scoring-baseline-classic.md): `wp-m2-28-dev-lc1` (RC-DEV, §3.5), `wp-m2-28-sim5` (RC-SIM, §5), `wp-m2-28-take2-lc1` (take 2, §4); placed replays only; reference scoring `usn.scoring`; song data of the take. No new replay or recording.

| Rule | v1 is acceptable only if |
|---|---|
| R0 input | the offline v0 total of every stored log equals the stored product total (else the evaluation is invalid) |
| R1 KPI-10 F | on DS-SYN, 10 songs: detune and shift totals strictly decrease, silence 0 |
| R2 TL-K6.D | v1 range ≤ 2 % of max (F) for every recording, RC-DEV and RC-SIM logs |
| R3 ordering | median v1 score perfect > deviating > poor on each of the 5 songs |
| R4 discrimination | on each song, both gaps (perfect − deviating, deviating − poor) are ≥ 0.75 × the v0 gap |
| R5 timing | perfect takes, every RC-DEV replay's frames shifted late by s, loss(s) = score(0) − score(s), median over replays per recording: v1 loss(20 ms) ≤ 2 % and v1 loss(40 ms) ≤ half of v0 loss(40 ms), on every recording |

If any of R1..R5 fails at ±40 ms, ±30 ms and then ±20 ms are judged by the same rules and the first that passes is adopted; if none passes, the rules stay v0. sigma_take and rho_take are recomputed and reported; they have no threshold.

## 2. Verdict

| Rule | Result |
|---|---|
| R0 input | pass: offline v0 total = stored product total on all 265 logs |
| R1 KPI-10 F | pass (§3) |
| R2 TL-K6.D | pass: max range v1 0.48 % RC-DEV (v0 0.63), 0.18 % RC-SIM (v0 0.53); median SD 0.08 and 0.01 % (v0 0.12, 0.06) |
| R3 ordering | pass on 5 of 5 songs (§4) |
| R4 discrimination | pass; smallest margin: perfect − deviating at 0.77 of the v0 gap (limit 0.75) (§4) |
| R5 timing | pass: v1 loss at 20 ms ≤ 1.19 %; at 40 ms 3.13..6.12 % against v0 12.54..31.28 % (§5) |

## 3. KPI-10 on DS-SYN (reference)

Totals v0 / v1. Silence is 0 points on every song in both.

| Song | detune 0 | 30 | 60 | 100 % | shift 0 | 1 | 2 | 4 beats |
|---|---|---|---|---|---|---|---|---|
| song-0 | 10000 / 10000 | 6330 / 6330 | 3817 / 3817 | 0 / 0 | 10000 / 10000 | 7432 / 7432 | 4865 / 4865 | 1307 / 1307 |
| song-1 | 10000 / 10000 | 7753 / 7753 | 4904 / 4904 | 0 / 0 | 10000 / 10000 | 6852 / 8289 | 3704 / 5141 | 562 / 842 |
| song-2 | 10000 / 10000 | 6851 / 6851 | 3412 / 3657 | 0 / 246 | 10000 / 10000 | 7561 / 7808 | 5603 / 7066 | 2659 / 4119 |
| song-3 | 10000 / 10000 | 5333 / 5333 | 2133 / 2133 | 0 / 0 | 10000 / 10000 | 7794 / 7794 | 5589 / 5589 | 2244 / 2244 |
| song-4 | 10000 / 10000 | 6889 / 6889 | 3419 / 3419 | 0 / 0 | 10000 / 10000 | 7999 / 7999 | 5997 / 5997 | 1995 / 1995 |
| song-5 | 10000 / 10000 | 8009 / 8009 | 4122 / 4122 | 0 / 0 | 10000 / 10000 | 7596 / 7596 | 5193 / 5193 | 2067 / 2067 |
| song-6 | 10000 / 10000 | 5145 / 5145 | 3843 / 3843 | 0 / 0 | 10000 / 10000 | 7582 / 7582 | 5327 / 5327 | 2265 / 2265 |
| song-7 | 10000 / 10000 | 4715 / 4715 | 3201 / 3201 | 0 / 0 | 10000 / 10000 | 7547 / 7547 | 5465 / 5465 | 2445 / 2445 |
| song-8 | 10000 / 10000 | 5661 / 5661 | 3618 / 3618 | 0 / 0 | 10000 / 10000 | 7029 / 7029 | 4624 / 4624 | 2644 / 2644 |
| song-9 | 10000 / 10000 | 6215 / 6215 | 2613 / 2613 | 0 / 0 | 10000 / 10000 | 7382 / 9043 | 4764 / 5000 | 1430 / 1667 |

Both versions are strictly monotone. v1 with all pitched notes detuned scores 246 points on song-2 (v0 0): ticks collected from neighbouring notes within 40 ms (ADR-0034 §KPI-10 monotonicity).

## 4. Family ordering (RC-DEV, median over replays, % of max, v0 → v1)

| Song | perfect | deviating | poor | gap perfect − deviating | gap deviating − poor |
|---|---|---|---|---|---|
| 0800ebc96e7b | 95.98 → 100.00 | 51.31 → 65.62 | 11.21 → 17.33 | 44.67 → 34.38 | 40.10 → 48.30 |
| 1d30cb6e0311 | 93.88 → 100.00 | 48.04 → 62.94 | 9.37 → 14.56 | 45.84 → 37.06 | 38.67 → 48.38 |
| 2408c96face5 | 94.45 → 99.40 | 54.39 → 64.00 | 13.65 → 17.69 | 40.06 → 35.40 | 40.74 → 46.31 |
| 361afc076bbc | 94.48 → 99.88 | 55.81 → 68.60 | 12.52 → 17.41 | 38.67 → 31.28 | 43.29 → 51.19 |
| d5720ad9b7ba | 96.31 → 99.44 | 66.11 → 72.97 | 13.23 → 16.16 | 30.20 → 26.47 | 52.88 → 56.81 |

Per recording TL-K6.D range and SD for both versions: JSON `tl_k6`.

## 5. Sensitivity to input timing (perfect takes)

Median loss in % of max against shift 0 when the logged frames are moved by s (positive = later); range over the 5 recordings. A negative value is a gain.

| s (ms) | -40 | -30 | -20 | -10 | 10 | 20 | 30 | 40 | 50 | 60 |
|---|---|---|---|---|---|---|---|---|---|---|
| v0 | 7.3..15.8 | -1.0..3.5 | -3.5..-0.3 | -3.2..-1.1 | 1.9..4.8 | 5.7..11.3 | 9.9..22.1 | 12.5..31.3 | 14.5..37.2 | 18.1..39.9 |
| v1 | -0.1..0.1 | -0.1..0.0 | -0.1..0.0 | -0.1..0.0 | 0.0..0.4 | 0.5..1.2 | 1.8..3.0 | 3.1..6.1 | 5.0..9.7 | 8.8..17.2 |

- v0 scores **higher** when the input is moved 10..20 ms earlier, so the logged product frames sit late against the notes on these takes. Product time stamping and the synthetic voice's soft note attacks cannot be told apart with these data.
- Consequence: of the ±40 ms, part is used up by that lateness. The cliff of about 3..5 % per 10 ms is moved later by about 30 ms, not removed.

## 6. sigma_take and rho_take (DS-REC-R, 15 pairs, 5 songs)

| Value | v0 (95 % CI) | v1 (95 % CI) |
|---|---|---|
| sigma_take, % of max | 2.21 (1.59..2.36) | 2.55 (2.01..2.82) |
| rho_take | 0.979 (0.909..1.000) | 0.969 (0.917..1.000) |
| mean take difference, % of max | -0.55 | -0.72 |

Same reading and limits as scoring-baseline-classic §4: synthetic takes, no human take-to-take variability, not the DS-REC-I sigma_take of metrics.md. Bootstrap 2000 resamples by song, seed 482.

## 7. Diagnostic: replays with a jittering start (no rule judges this)

The 100 replays of the paced injector (scoring-baseline-classic §8, start and in-song steps varying), perfect takes: score range per take, % of max.

| Take | v0 | v1 |
|---|---|---|
| 0800ebc96e7b.perfect | 14.98 | 1.15 |
| 1d30cb6e0311.perfect | 27.01 | 3.48 |
| 2408c96face5.perfect | 13.23 | 2.36 |
| 361afc076bbc.perfect | 26.62 | 5.93 |
| d5720ad9b7ba.perfect | 11.60 | 2.23 |

v1 damps timing spread but does not make a mis-placed replay pass: 4 of 5 takes stay above 2 %.

## 8. Limits

- §1..§7 are offline re-scoring of product pitch logs with the reference: no product TL-K6 evidence and no maturity credit. §9 covers only the product scoring binary on DS-SYN. TL-K6.D with v1 on the product: §10.
- One synthetic voice, dry (R-35); one host; 5 songs. Leniency on real singing is unknown; perfect takes reach the ceiling.
- Residual calibration error is not measured (ADR-0034 §Context).
- OA-09 (perceived fairness) is open: CEO gate item.

## 9. Product binary (WP-M2-37)

`usn-scoring` (`product/core/crates/scoring`, rules v1 as default) on the same DS-SYN input as §3. Command: `uv run --project tools python -c "from usn import scorebase; print(scorebase.kpi10(['<target>/debug/usn-scoring'], rules='1'))"`; guarded by `tools/tests/test_rust_scoring.py` (`test_product_kpi10_totals_equal_the_reference`).

- Golden vectors: `usn-conformance scoring --rules 1 --impl "usn-scoring --rules 1"` passes all 26 `cases-v1/`; `--rules 0` passes the 20 `cases/`.
- KPI-10 F with the product binary, rules v1: pass on 10 of 10 songs (detune and shift strictly decreasing, silence 0), and every total, per song and family, equals the v1 reference total of §3.
- Differential test (`tools/tests/test_rust_scoring_diff.py`): 520 seeded pairs per rule version, all fields equal.
- The product (`usn-core`) scores with the same crate: results and stored highscores carry rules id `usn.scoring-rules/1` and rule version `1`; stored version `0` entries stay listed under their version label.

## 10. TL-K6.D with rules v1 on the product (WP-M2-41)

Numbers: [scoring-rules-v1-product.json](scoring-rules-v1-product.json). Method as [scoring-baseline-classic](scoring-baseline-classic.md) §3.4 and §3.5: same 15 DS-REC-R v1 takes, loopback replay (`usn-scorebase replay --aligned --latency-ms 48`, AT-02 reading of ADR-0017/ADR-0034), release build of the game (`product/build.sh --release`; the bundled preparation environment was moved out of `product/godot/bin` before the Godot import, which crashes with it: #546), Godot 4.7.2, MPM live pitch, product commit `81cfb260da21` (main, contains WP-M2-37), LC-1 headless gamescope 1920x1080@60 (engine 59.9..60.0 fps on all 150 RC-DEV replays, 58.0..60.0 on the RC-SIM replays (busy chunks of group 2 down to 58.0)). Rule version in the result of every replay: `usn.scoring-rules/1`, version `1` (150 of 150 RC-DEV, 101 of 101 RC-SIM). Runs: `wp-m2-41-dev-lc1` (RC-DEV), `wp-m2-41-sim-g<group>-<chunk>-a<attempt>` with RC-SIM records `…-rcsim` (RC-SIM), under `USN_WORK_DIR/runs/`. Threshold TL-K6.D F 2 % of max score: in metrics.md before the run (last change 2026-12-06, `main` commit older than the run). Placement rule (replays excluded by onset timing, not score): 0 failed and 0 misplaced replays in RC-DEV; in RC-SIM 0 failed and 1 misplaced replay (`0800ebc96e7b.perfect`, onset offset 6.57 ms against a median of 1.17 ms, in busy chunk `…-g2-1-a1`; its total is 10000 like the others), replaced by one further replay.

Range / SD in % of max score over the placed replays of one recording, v1 (this run) against v0 (scoring-baseline-classic §3.5 and §5, rules v0, product `ae1f0adadce5`). RC-SIM replays are 10 per recording.

| Recording | RC-DEV v1 range / SD % | RC-DEV v0 | RC-SIM v1 range / SD % | RC-SIM v0 |
|---|---|---|---|---|
| 0800ebc96e7b.deviating | 0.24 / 0.10 | 0.58 / 0.18 | 0.17 / 0.07 | 0.20 / 0.06 |
| 0800ebc96e7b.perfect | 0.00 / 0.00 | 0.20 / 0.08 | 0.00 / 0.00 | 0.45 / 0.13 |
| 0800ebc96e7b.poor | 0.26 / 0.13 | 0.24 / 0.10 | — | — |
| 1d30cb6e0311.deviating | 0.05 / 0.03 | 0.63 / 0.21 | 0.16 / 0.06 | 0.05 / 0.03 |
| 1d30cb6e0311.perfect | 0.06 / 0.03 | 0.55 / 0.22 | 0.06 / 0.03 | 0.00 / 0.00 |
| 1d30cb6e0311.poor | 0.27 / 0.12 | 0.38 / 0.13 | — | — |
| 2408c96face5.deviating | 0.32 / 0.09 | 0.49 / 0.12 | 0.00 / 0.00 | 0.00 / 0.00 |
| 2408c96face5.perfect | 0.14 / 0.07 | 0.22 / 0.06 | 0.07 / 0.04 | 0.53 / 0.17 |
| 2408c96face5.poor | 0.32 / 0.17 | 0.32 / 0.10 | — | — |
| 361afc076bbc.deviating | 0.36 / 0.09 | 0.07 / 0.03 | 0.17 / 0.07 | 0.26 / 0.11 |
| 361afc076bbc.perfect | 0.00 / 0.00 | 0.43 / 0.12 | 0.06 / 0.02 | 0.19 / 0.06 |
| 361afc076bbc.poor | 0.06 / 0.02 | 0.20 / 0.10 | — | — |
| d5720ad9b7ba.deviating | 0.29 / 0.08 | 0.47 / 0.19 | 0.12 / 0.06 | 0.25 / 0.08 |
| d5720ad9b7ba.perfect | 0.06 / 0.03 | 0.37 / 0.12 | 0.24 / 0.12 | 0.08 / 0.03 |
| d5720ad9b7ba.poor | 0.33 / 0.12 | 0.26 / 0.10 | — | — |

| Host | Recordings | Placed replays | Max range % (F ≤ 2) | Median SD % | Verdict |
|---|---|---|---|---|---|
| RC-DEV | 15 of 15 | 150 (10 each) | 0.36 (v0 0.63) | 0.08 (v0 0.12) | **F pass** |
| RC-SIM | 10 of 10 | 100 (10 each) | 0.24 (v0 0.53) | 0.05 (v0 0.06) | **F pass** |

RC-SIM design as scoring-baseline-classic §5 (`usn-rcsim run --lc LC-1 --no-ballast`, profile `rc-sim/0.2-uncalibrated`, 3 or 4 product instances per chunk, 2 replays per recording per chunk). Host hygiene as metrics.md 0.14 §2.2 (a): a busy chunk (non-scope CPU above 10 %) counts fully for TL-K6. Chunks of groups 0 and 1 (6 recordings): 11 chunks valid (non-scope CPU 0.50..7.83 %), whose replays make the 10 per recording; 3 busy chunks (13.28, 14.81, 14.46 %) of group 0 are not added, because those recordings already hold 10 replays (design). Group 2 (4 recordings, product instances 4): 1 valid chunk (5.06 %), 4 busy chunks counted (33.59, 26.37, 22.71, 18.98 %; other agent jobs on the shared host; the first three were discarded in the earlier delivery under the former rule, their replays are unchanged) and 1 valid chunk with 1 replay per recording (6.12 %), of which only the replay of `0800ebc96e7b.perfect` counts (it replaces the misplaced one; the other 3 replays stay unused in the run directory). A first attempt of the 18.98 % chunk failed at once on the sandbox (gamescope without `--tmpfs /tmp/.X11-unix` under `with-corpus`, 8 failed starts, no score) and was repeated. The additional chunks ran with the product built at the same commit `81cfb260da21` (separate checkout, same build steps). Violations: none. Busy-chunk fps 58.0..59.8; the 4 group-2 recordings depend on busy chunks for 8 of their 10 replays, and range at most 0.17 % with them (no replay of a busy chunk widens a range above F, so §2.2 (a) needs no repeat); the 6 recordings of groups 0 and 1 are valid chunks only (max range 0.24 %).

Credit: RC-DEV and RC-SIM both meet TL-K6.D F with v1 on the product (L4 evidence for TL-K6.D, headline only without TL-K6.L). Proposal for the credit under GOV-RV2: M2-C05 TL-K6.D with v1 on the product complete; reviewers recompute with `usn-scorebase report --dev wp-m2-41-dev-lc1 --out …` (RC-DEV) and `scorebase.tl_k6` over the chunk logs named in `scoring-rules-v1-product.json` (RC-SIM; `valid_chunks`, `busy_chunks_counted`). The exit pack M2-C09 may cite TL-K6.D with v1. TL-K6.L (AT-03) stays open (OQ-18). Not measured: display scan-out (headless gamescope), microphone latency of 48 ms is the loopback latency of this host.
