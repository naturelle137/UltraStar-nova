---
id: scoring-baseline-classic
evidence: ML-E2 (RC-DEV: TL-K6.D §3.5, KPI-10, sigma_take, rho_take; replay-path diagnostics §3.1..§3.4, tail attribution §8); ML-E4 (RC-SIM LC-1 repeat of TL-K6.D, §5)
wp: WP-M2-28 (VM-09 (a), DR-AD04 input, M2-C05, M2-C15); §8: WP-M2-32
kpis: TL-K6.D F (pass), KPI-10 F (pass); sigma_take and rho_take (DS-REC-R values, no threshold); TL-K6 Q parts that need DS-REC-I or OA-09 not evaluated
tool: usn-scorebase (tools/src/usn/scorebase.py), usn.repro, usn-dsrecr (generate --take-seed/--run), usn-scoring (product scoring binary), usn-rcsim (ADR-0018)
rules: usn.scoring-rules/0 (rule version 0, DR-IF08)
host: dev PC (i9-10900K, 20 CPUs), host PipeWire; not RC-NUC
stamps: live pitch = MPM, own implementation (ADR-0031, `usn_pitch::mpm`); TL-K6.D, take 2 and RC-SIM: tool and product `de24b7d786d5` (release build, Godot 4.7.2); stamps of the diagnostics in §3 and §8; DS-REC-R v1 stamps in [ds-rec-r-v1](ds-rec-r-v1.md)
data: DS-REC-R v1 (15 takes, 5 gate-c/v1 songs) and take 2 (15 takes, same songs and families, second seed); DS-SYN families (10 songs, DS-FIX generator seed 1); no corpus text, audio or path in this report
---

# Classic scoring baseline (VM-09 (a), WP-M2-28)

Tail attribution (§8, WP-M2-32): [scoring-baseline-classic-tail.json](scoring-baseline-classic-tail.json) (per replay and per note), replay logs `$USN_WORK_DIR/runs/wp-m2-32-*`.

Per-recording and per-pair numbers, exclusions, RC-SIM records and replay-path diagnostics: [scoring-baseline-classic.json](scoring-baseline-classic.json). Ids are the first 12 hex digits of the song id. Replay logs, audio, take 2 and product logs: `$USN_WORK_DIR/runs/wp-m2-28-*` and `runs/ds-rec-r-v1-take2`.

## 1. Result

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

| Item | Result |
|---|---|
| TL-K6.D (RC-DEV LC-1) | 15 recordings, 5 songs, 10 placed replays each, 0 failed, 1 misplaced and excluded, 0 detected discontinuities: **F pass**: max range 0.80 % of max score (limit 2 %), median SD 0.11 % (§3.5) |
| TL-K6.D (RC-SIM LC-1 repeat, ML-E4) | 10 recordings (perfect and deviating), 5 songs, 10 or 11 placed replays each, 2 failed (xrun), 4 misplaced and excluded: **F pass**: max range 0.77 %, median SD 0.09 % (§5) |
| TL-K6 Q | **not evaluated** as a whole: the refined term (0.25 × sigma_take of DS-REC-I) is missing. The range term (1 %) holds on the placed replays of both hosts |
| Replay path | AT-02 digital injection with the product as player of the take WAV and the monitor of its output sink as microphone (§3.4). This reading of AT-02 is for the cto to confirm; the TL-K6.D verdict rests on it |
| KPI-10 F | **pass**: 10 of 10 songs monotone in detune and shift, silence 0 points; product scoring binary and reference give identical totals (§2). Q part (DS-REC-I pairs, OA-09) **not evaluated** |
| sigma_take (DS-REC-R) | 2.23 % of max score, 95 % CI 1.50..2.47 (15 pairs, 5 songs, song-level bootstrap) (§4) |
| rho_take (DS-REC-R) | 0.971, 95 % CI 0.881..1.000 (§4) |
| Sensitivity to replay timing | rules v0 lose about 3..5 % of max per 10 ms of late input; a replay path that does not hold the take on the song clock spreads up to 47 % (§3.2, §3.3, §8) |
| Credit | **none claimed** (§7) |

## 2. KPI-10 on DS-SYN (rules v0)

Families on 10 synthetic songs (usn.scoring_suite): detune (0 / 30 / 60 / 100 % of pitched notes +300 cents), shift (0 / 1 / 2 / 4 beats late), silence. Scored twice: by the product scoring binary (`usn-scoring batch`, Rust crate of WP-M2-12) and by the reference (`usn.scoring`); the per-song totals are identical. F: totals strictly decrease along each family, silence at most 1 % (100 points). Result: pass on every song.

| Song | detune 0/30/60/100 | shift 0/1/2/4 | silence |
|---|---|---|---|
| song-0 | 10000 / 6330 / 3817 / 0 | 10000 / 7432 / 4865 / 1307 | 0 |
| song-1 | 10000 / 7753 / 4904 / 0 | 10000 / 6852 / 3704 / 562 | 0 |
| song-2 | 10000 / 6851 / 3412 / 0 | 10000 / 7561 / 5603 / 2659 | 0 |
| song-3 | 10000 / 5333 / 2133 / 0 | 10000 / 7794 / 5589 / 2244 | 0 |
| song-4 | 10000 / 6889 / 3419 / 0 | 10000 / 7999 / 5997 / 1995 | 0 |
| song-5 | 10000 / 8009 / 4122 / 0 | 10000 / 7596 / 5193 / 2067 | 0 |
| song-6 | 10000 / 5145 / 3843 / 0 | 10000 / 7582 / 5327 / 2265 | 0 |
| song-7 | 10000 / 4715 / 3201 / 0 | 10000 / 7547 / 5465 / 2445 | 0 |
| song-8 | 10000 / 5661 / 3618 / 0 | 10000 / 7029 / 4624 / 2644 | 0 |
| song-9 | 10000 / 6215 / 2613 / 0 | 10000 / 7382 / 4764 / 1430 | 0 |

Scope: DS-SYN tracks come from truth, not from the live pitch method; the DS-REC-R families of §3 (perfect, deviating, poor) are separate takes and give one more ordering check: on all 5 songs the median take-1 score falls from perfect (75.4..88.4 %) over deviating (42.3..63.8 %) to poor (9.6..13.7 %).

## 3. TL-K6.D on DS-REC-R v1 (RC-DEV LC-1)

Verdict: §3.5 (RC-DEV) and §5 (RC-SIM). §3.1..§3.3 used replay paths that did not hold the take on the song clock; their numbers are diagnostics of the replay path (input of §8), not TL-K6.D values.

### 3.1 Procedure and values

Each replay starts a fresh product (live pitch MPM, rules v0, calibration offset 0, same song and settings) on the song of the take, with the take WAV played into a private null sink that is the product's microphone (AT-02 digital injection) and the product's output on a second private sink; the score is read from the product state after the song ends. Evaluation: `python -m usn.repro` (`usn.repro-scores/0`, sub D).

150 clean replays of the 15 recordings (player started by the tool, run `wp-m2-28-dev`, product `476c1cb`): max range 47.16 %, median SD 6.10 %; per recording: JSON `replay_path_diagnostics`.

### 3.2 Where the spread comes from

Scores repeat exactly in clusters (e.g. 361afc076bbc.perfect: 6776, 6776, 8116, 8116, 8116, 8129, 3413, 3437, 8116, 8116), so the scoring module is deterministic for equal input; the input differs. Diagnostic (not part of the verdict): five sequential replays of 361afc076bbc.perfect with the product's frame log, each compared with the generator's f0 of the take (best shift on a 10 ms grid, 91.6..93.9 % of voiced frames within 50 cents at the best shift):

| Replay | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Start of the injected take on the song clock (ms) | 30 | 70 | 30 | 50 | 70 |
| Score (points) | 8116 | 6130 | 8116 | 6572 | 6136 |

Equal start gives the equal score (8116 twice; 6130 and 6136 at 70 ms). One recording replayed sequentially (5 further replays without the frame log: 8116, 5791, 6142, 6130, 6142; range 23.25 %) spreads like the parallel run, so the 15 parallel replay processes are not the cause. The start jitter (replay player start against the product's song clock, and the capture start of the product) cannot be split further with these data. Sensitivity: about 5 % of max score per 10 ms of start shift on this song with rules v0 (tolerance 1 semitone, frame age limit 50 ms).

### 3.3 Aligned replay (AT-02 on the song clock)

Method of the runs of this section (a paced injector; the current `--aligned` is §3.4): one `pw-cat` raw stream into the product microphone running from before the song (small pipe, 2.5 ms chunks) and the take started on the product song clock: the tool read `clock_ms` until the song ran and skipped the first `clock_ms + lead_ms` of the take. Single recording `361afc076bbc.perfect`, sequential, one product, quiet host at start; the injection offset is the §3.2 diagnostic.

| Run | Replays | Injection offset (ms) | Scores (points) | Range % |
|---|---|---|---|---|
| unaligned (§3.2) | 5 | 30, 70, 30, 50, 70 | 8116, 6130, 8116, 6572, 6136 | 19.86 |
| aligned, lead 0 | 5 | 80, 90, 80, 80, 80 | 5722, 5052, 5513, 5513, 5624 | 6.70 |
| aligned, lead 85 ms | 4 | 0, 0, −10, −10 | 9573, 9461, 9616, 9721 | 2.60 |

Full run (`wp-m2-28-dev-aligned3`, product `7ecf12aa249f`, lead 85 ms, 15 processes in parallel, RC-DEV, host load average 1..8): 15 recordings, 10 clean replays each, no product xrun. A first start was interrupted by a host restart at 8..9 clean replays per recording; the resumed start reused those and its first new replay per recording failed with `FileExistsError` (replay directory of the interrupted start): 15 replays excluded and counted, the 10 clean replays of every recording stand.

| Recording | Replays | Range % | SD % |
|---|---|---|---|
| 0800ebc96e7b.deviating | 10 | 4.32 | 1.45 |
| 0800ebc96e7b.perfect | 10 | 18.84 | 5.52 |
| 0800ebc96e7b.poor | 10 | 0.41 | 0.15 |
| 1d30cb6e0311.deviating | 10 | 2.96 | 0.89 |
| 1d30cb6e0311.perfect | 10 | 24.16 | 9.14 |
| 1d30cb6e0311.poor | 10 | 0.75 | 0.25 |
| 2408c96face5.deviating | 10 | 2.12 | 0.60 |
| 2408c96face5.perfect | 10 | 12.61 | 4.65 |
| 2408c96face5.poor | 10 | 0.80 | 0.25 |
| 361afc076bbc.deviating | 10 | 1.40 | 0.49 |
| 361afc076bbc.perfect | 10 | 22.52 | 6.80 |
| 361afc076bbc.poor | 10 | 0.61 | 0.19 |
| d5720ad9b7ba.deviating | 10 | 2.56 | 0.84 |
| d5720ad9b7ba.perfect | 10 | 3.88 | 1.46 |
| d5720ad9b7ba.poor | 10 | 0.94 | 0.29 |

Max range 24.16 %, median SD 0.84 %. The deviating and poor takes were at 0.41..4.32 %, the perfect takes at 3.88..24.16 % with scores at 9000..9800 and a low tail (for example 7282 and 7356 against 9014..9698); cause: §8. The lead of 85 ms was the measured queue depth of this host and build.

### 3.4 Loopback replay (current `--aligned`, #504)

`usn-scorebase replay --aligned` starts no injector. The product already plays the take as its song audio; its microphone is the monitor of that output sink (AT-02, digital, with the product as the player of the WAV), so the stream graph holds take sample and song time together. `--latency-ms` is passed to the product as `--usn-mic-latency-ms` (48 ms is the loopback latency measured on this host and build, not a product setting). Per replay the tool takes from the pitch log the offset (mean of onset frame time minus nearest generator note start) and the step (spread of that mean over 30 s windows). A replay with a step above 10 ms, or an offset more than 5 ms from the median of its recording, is excluded, listed (`misplaced_replays`) and replayed again. Tests: `tools/tests/test_scorebase.py`.

Run `job-8001-aligned-*` (tool and product `f642185fd0e7`, debug build, RC-DEV, five processes in parallel, `--latency-ms 48`), the five perfect takes only:

| Recording | Placed / run | Offset of placed replays (ms) | Largest step (ms) | Scores (points) | Range % | SD % | Range % in §3.3 |
|---|---|---|---|---|---|---|---|
| 0800ebc96e7b.perfect | 10 / 10 | 1.04..1.17 | 2.65 | 9561..9618 | 0.57 | 0.19 | 18.84 |
| 1d30cb6e0311.perfect | 10 / 11 | 1.39..1.79 | 1.01 | 9381..9410 | 0.29 | 0.10 | 24.16 |
| 2408c96face5.perfect | 10 / 10 | 0.52..1.22 | 3.38 | 9423..9439 | 0.16 | 0.04 | 12.61 |
| 361afc076bbc.perfect | 10 / 10 | −0.29..−0.17 | 2.21 | 9430..9454 | 0.24 | 0.10 | 22.52 |
| d5720ad9b7ba.perfect | 10 / 10 | 0.54..1.28 | 2.92 | 9610..9663 | 0.53 | 0.14 | 3.88 |

The one excluded replay sat at −19.99 ms (about one 1024-frame quantum) and scored 9738; with it the range of that recording is 3.57 %. A preceding prototype run on the same path (25 replays, no latency compensation, `job-8001-loop`) had offsets of 47.3..50.5 ms without its two replays that stepped about 20 ms late in the last minute of the song; the product reported no xrun, so the step check is needed on this path too. Where such shifts arise (stream graph or product capture clock) is **not shown**.

Limits: a tool check on 5 recordings, debug build; the TL-K6.D values are those of §3.5 and §5.

### 3.5 TL-K6.D with the loopback replay (RC-DEV LC-1)

Each replay starts a fresh product (live pitch MPM, rules v0, microphone latency 48 ms, same song and settings) with `usn-scorebase replay --aligned --latency-ms 48` (§3.4); the score is read from the product state after the song ends. Evaluation: `python -m usn.repro` (`usn.repro-scores/0`, sub D). Run `wp-m2-28-dev-loop`.

| Recording | RC-DEV range % | RC-DEV SD % | RC-SIM range % | RC-SIM SD % |
|---|---|---|---|---|
| 0800ebc96e7b.perfect | 0.50 | 0.25 | 0.57 | 0.24 |
| 0800ebc96e7b.deviating | 0.64 | 0.30 | 0.77 | 0.22 |
| 0800ebc96e7b.poor | 0.31 | 0.11 | — | — |
| 1d30cb6e0311.perfect | 0.10 | 0.05 | 0.22 | 0.08 |
| 1d30cb6e0311.deviating | 0.35 | 0.11 | 0.63 | 0.28 |
| 1d30cb6e0311.poor | 0.42 | 0.16 | — | — |
| 2408c96face5.perfect | 0.30 | 0.09 | 0.10 | 0.04 |
| 2408c96face5.deviating | 0.24 | 0.10 | 0.22 | 0.07 |
| 2408c96face5.poor | 0.06 | 0.02 | — | — |
| 361afc076bbc.perfect | 0.25 | 0.08 | 0.19 | 0.09 |
| 361afc076bbc.deviating | 0.80 | 0.39 | 0.02 | 0.01 |
| 361afc076bbc.poor | 0.20 | 0.11 | — | — |
| d5720ad9b7ba.perfect | 0.41 | 0.19 | 0.29 | 0.09 |
| d5720ad9b7ba.deviating | 0.45 | 0.17 | 0.21 | 0.09 |
| d5720ad9b7ba.poor | 0.21 | 0.10 | — | — |

Headline RC-DEV: max range 0.80 % (F 2 %: **pass**), median SD 0.11 %. Excluded: 1 replay of d5720ad9b7ba.perfect at −20.79 ms against a median of 0.65 ms (placement rule, §3.4), then replayed; with it the max range stays 0.80 %. Failed replays: 0. Discontinuities: none.

## 4. sigma_take and rho_take (VM-09 (a)): DS-REC-R value, ML-C3 L2:classic anchor (ML-D07)

Take 2 = the WP-M2-19 generator with second seed 20261206 on the same 5 songs and 3 families (15 takes, `usn-dsrecr generate --take-seed 20261206 --run runs/ds-rec-r-v1-take2`), replayed as in §3.5 (run `wp-m2-28-take2-loop`). Take 2 of d5720ad9b7ba.deviating was first replayed at −19.02 ms (take 1 median 2.94 ms); a single replay gets no offset check from the tool, so 3 more were run, the tool's placement rule excluded the first, and the pair uses the last placed one (placed scores 6374, 6373, 6400). Per song and family: take-1 score (median of the placed replays of §3.5) minus take-2 score, same rules and settings. Take ids, seeds and WAV hashes of every pair: JSON `take_pairs`.

| Song | Family | Take 1 % | Take 2 % | Difference |
|---|---|---|---|---|
| 1d30cb6e0311 | perfect | 94.02 | 93.08 | +0.94 |
| 1d30cb6e0311 | deviating | 48.15 | 49.42 | −1.27 |
| 1d30cb6e0311 | poor | 9.79 | 7.16 | +2.63 |
| d5720ad9b7ba | perfect | 96.63 | 96.14 | +0.49 |
| d5720ad9b7ba | deviating | 66.41 | 64.00 | +2.41 |
| d5720ad9b7ba | poor | 13.37 | 13.66 | −0.29 |
| 2408c96face5 | perfect | 94.26 | 94.82 | −0.56 |
| 2408c96face5 | deviating | 54.37 | 58.64 | −4.27 |
| 2408c96face5 | poor | 13.77 | 16.33 | −2.56 |
| 0800ebc96e7b | perfect | 96.04 | 94.14 | +1.90 |
| 0800ebc96e7b | deviating | 51.25 | 55.58 | −4.33 |
| 0800ebc96e7b | poor | 11.36 | 11.77 | −0.41 |
| 361afc076bbc | perfect | 94.48 | 94.35 | +0.13 |
| 361afc076bbc | deviating | 56.12 | 53.87 | +2.25 |
| 361afc076bbc | poor | 12.42 | 14.11 | −1.69 |

| Value | Estimate | 95 % CI (song-level bootstrap, 2000 resamples, seed 482) |
|---|---|---|
| sigma_take = SD of the difference (n − 1), 15 pairs | 2.23 % of max score | 1.50..2.47 |
| mean difference | −0.31 % | not computed |
| rho_take = Spearman rho of take-1 and take-2 scores (average ranks) | 0.971 | 0.881..1.000 |

Reading and limits:
- DS-REC-R value, named the **ML-C3 L2:classic anchor** (ML-D07). Synthetic takes carry **no human take-to-take variability**; the value is **not the DS-REC-I sigma_take of metrics.md** and supports no DS-REC-I claim (R-35, OQ-16).
- Replay noise is small against it (median replay SD 0.11 %), so the difference mainly reflects the generator seeds; the largest differences are on deviating takes.
- rho_take is high because the three families are far apart (perfect > deviating > poor on every song); it does not show agreement inside a family.
- Five songs: bootstrap over 5 song groups only.

## 5. RC-SIM LC-1 repeat (ML-E4)

`usn-rcsim run --lc LC-1 --no-ballast` (profile `rc-sim/0.2-uncalibrated`, quota 200 %, as WP-M2-08) around the replay commands of §3.5 with `--host RC-SIM`. 10 recordings: perfect and deviating of the 5 songs. Because the host was shared, the repeat is a series of runs (chunks): each run replays one group of recordings in parallel (3 processes; 4 for the group of the remaining four deviating takes) with 1..5 replays per recording. A chunk whose run is invalid is discarded whole and run again. Chunk length was shortened and the last group widened while measuring, on host-hygiene results only. Replays of the valid runs are merged and numbered per recording (`runs/wp-m2-28-sim4`).

| Runs `wp-m2-28-sim4-*` | Count | Host non-scope CPU % (limit 10) | Violations |
|---|---|---|---|
| valid: g0a-t1, g0b-t1, g1a-t2, g1c-t3, g1d-t1, g1e-t1, g2c-t1..g2h-t1 | 12 | 0.47..8.98 | none |
| invalid (host hygiene), discarded: g1a-t1, g1b-t1, g1b-t2, g1c-t1, g1c-t2 | 5 | 10.87..20.83 | none |

Per recording: §3.5 table. Headline: max range 0.77 % (F 2 %: **pass**), median SD 0.09 %.

| Excluded from the valid runs | Reason |
|---|---|
| d5720ad9b7ba.perfect #9, 0800ebc96e7b.deviating #8 | product reported 1 xrun |
| 2408c96face5.deviating #3, #8 | offset 9.54 and −5.36 ms against a median of 3.07 ms |
| 2408c96face5.deviating #5, d5720ad9b7ba.deviating #6 | step of 22.45 and 21.75 ms inside the song |

With the 4 misplaced replays counted, the max range is 1.11 % (2408c96face5.deviating): F still passes, the Q range term of 1 % would not.

## 6. Host hygiene, invalid runs, limits

- **RC-DEV** (not CPU-limited): 15 replay processes in parallel under the RC-SIM host lock, 150 placed replays in about 38 min, load average 0.4 at start and below 4 at the end of take 1.
- **Invalid or excluded**: RC-SIM §5 (5 runs, 2 failed and 4 misplaced replays); RC-DEV 1 misplaced replay in take 1 and 1 in take 2.
- **Placement rule**: replays are excluded by the timing of their onsets, not by score (§3.4, prototype assumption P-5 of `usn-scorebase`). Offsets differ by family (about 0..2 ms perfect, 1..4 ms deviating, 10..13 ms poor); the rule compares inside one recording.
- **Settings**: microphone latency 48 ms is the loopback latency of this host and build, not a product setting. TL-K6 judges the spread, not the level.
- **Later build**: realtime audio threads (#510) are on `main` after the measured commit and are not covered.
- **No human variability** (R-35): one synthetic voice, dry, no room; scores on real singing differ.
- **Single host**: one dev PC; take 1 is one seed, take 2 one more.
- **AT-02 only**: TL-K6.L (loopback AT-03, OQ-18) is not measured; TL-K6.D is the headline marked as such.
- Not evaluated: TL-K6 Q refined term (needs DS-REC-I sigma_take), KPI-10 Q (DS-REC-I pairs, OA-09), TL-K6.L.

## 7. DR-AD04 inputs and credit proposal

No credit is claimed here (GOV-V2: the cto records levels).
- **ML-C3 L2:classic**: proposed evidence is this report plus `tools/tests/test_scorebase.py`: TL-K6.D F pass (RC-DEV and RC-SIM repeat), score ordering perfect > deviating > poor on all 5 songs (medians 94.0..96.6, 48.2..66.4, 9.8..13.8 %), baseline recorded. The cto checks the AT-02 reading (§1) and the dependency ML-D07.
- **Values DR-AD04 (scoring rules v1) consumes**: (1) TL-K6.D spread of rules v0: max range 0.80 % (RC-DEV), 0.77 % (RC-SIM), median SD 0.11 and 0.09 %; (2) sensitivity to late input of about 3..5 % of max per 10 ms (§3.2, §8): rules v0 have no timing tolerance; (3) DS-REC-R sigma_take 2.23 % (CI 1.50..2.47) and rho_take 0.971 (CI 0.881..1.000), reading of §4; (4) KPI-10 F pass for rules v0 (product and reference).
- DR-AD04 stays a cto decision.

## 8. Low score tail of the aligned replays on the perfect takes (WP-M2-32)

### 8.1 Decision rules (committed before the replays of §8.2 are scored)

Question: which source makes aligned replays of the same perfect take (§3.3, `--aligned`, 10 replays per take, RC-DEV) differ by up to 24.16 % of max score (5 takes, range 3.88..24.16 %, run `wp-m2-28-dev-aligned3`, no pitch log)? Candidate sources: replay injection (start of the take on the song clock), live pitch (MPM frames), timing alignment inside the product (frame clock), scoring rules v0.

Data per replay (`--pitch-log`, run `wp-m2-32-aligned`): product score S_p; injection offset o (diagnostic of `usn.scorebase.injection_offset_s`, 10 ms grid, whole take); product frame log; generator f0 of the take (`.synth.json`, truth). Offline scoring uses the reference `usn.scoring` on the song model of the take with these pitch tracks:

| Track | Definition | Holds fixed |
|---|---|---|
| S_log | logged frames as logged | nothing (must equal S_p, rule T) |
| S_off0 | logged frames, all timestamps shifted by −o | injection offset (pitch as logged) |
| S_truth(o) | truth f0 (confidence 1) on a 10 ms grid shifted by o | pitch (offset as logged) |
| S_truth(0) | truth f0 unshifted | pitch and offset; one value per take |

Terms: a **tail take** has range(S_p) ≥ 10 % (five times the F limit of TL-K6.D). **Removed** = range of the held-fixed scores over the replays of the take ≤ 2 % (F limit). Offsets are compared on the 10 ms grid; 10 ms is the resolution, no claim below it.
- **Reproduction**: the tail is reproduced when at least 3 of the 5 takes are tail takes with 10 clean replays. Otherwise 10 more replays per take run once; still fewer than 3: the tail is reported unexplained (experiment fallback).
- **T (timing and scoring path of the product)**: |S_log − S_p| ≤ 1 point on every replay → the product scoring path equals the reference on the logged frames; a deviation on any replay attributes to the product (frame clock or scoring), listed per replay.
- **O (injection offset)**: S_off0 is removed on every tail take and S_truth(o) is not removed on any tail take → cause = injection offset. The offset spread (max − min of o per take) is reported; with spread > 20 ms the source is the replay start (tool defect), with spread ≤ 20 ms the same score range from a small spread is a **rules** effect (cliffs of tolerance 1 semitone and frame age 50 ms amplify a start shift below 20 ms).
- **P (live pitch)**: S_truth(o) is removed on every tail take and S_off0 is not removed on any tail take → cause = live pitch (MPM frames differ for equal input or equal offset).
- **Both**: neither is removed alone but each range is at most half of range(S_p) → both sources, shares reported as range(S_off0) and range(S_truth(o)) over range(S_p). Anything else: unexplained, values stated.
- **D (drift, timing alignment)**: o estimated separately on the first and second half of the take differs by ≥ 20 ms in a replay → clock drift inside the replay; reported per replay, counts as a timing-alignment cause when it occurs in the low replays and not in the high replays of the take.
- **Per-note evidence** (per tail take): the lowest and the highest replay (S_p); only notes with |Δhits_log| ≥ 2 ticks count (one tick is noise); per note Δhits_log = hits(low) − hits(high) (reference scoring of the logged frames). A note difference is **offset-driven** when hits of the truth track at the two offsets differ in the same direction by the same amount (±1 tick). The score difference is attributed to the offset when ≥ 70 % of Σ|Δhits_log| of the counted notes lies in offset-driven notes; to live pitch when ≥ 70 % of it lies in notes where the truth tracks at both offsets give equal hits (|Δ| ≤ 1 tick) but the logged frames differ; otherwise mixed (shares reported).
- **Defect filing**: a tool or product defect found is filed as one issue with the evidence; no scoring rule or threshold is changed here (DR-AD04 stays a cto decision).

### 8.2 First run (`wp-m2-32-aligned`): verdict under §8.1

50 clean replays (1 excluded for an xrun), 4 tail takes (reproduced). |S_log − S_p| = 0 on all replays (rule T), no replay drifts by 20 ms (rule D). S_off0 range 3.39..4.21 % on the tail takes (> 2 %), S_truth(o) range 11.04..29.41 %: **unexplained** under §8.1. The 2 % limit lies below what the 10 ms offset grid can resolve (§3.2: about 5 % of max per 10 ms), so §8.1 cannot decide O. §8.3 states finer rules for a second, independent run.

### 8.3 Second-stage decision rules (committed before the replays of run `wp-m2-32-split` are made)

- **Fine offset** δ_r: mean of (t_s − start_s of the nearest generator note) over the product frames flagged `onset` that lie within 150 ms of a note start. Per take o'_r = δ_r − median(δ). It uses the frame times only, no score.
- **O' (offset, fine)**: S_off0' = logged frames shifted by −o'_r. Offset is the cause when range(S_off0') ≤ 2 % on every tail take. Reproduction rule, T, D and tail definition as in §8.1.
- **S (which side of the offset)**: per replay the injector's own start error e_r = (monotonic time at which the injector wrote the first take chunk − skipped take time) − song start on the monotonic clock (median over the 10 fastest of 30 state readings). Per tail take: **replay injection** (the tool's start) when range(δ_r − e_r) ≤ 10 ms; **timing alignment** (stream path or product capture clock, after the tool's start) when range(e_r) ≤ 10 ms and range(δ_r) > 20 ms; otherwise **both**, ranges stated.

### 8.4 Second run (`wp-m2-32-split`) and attribution

Both runs: RC-DEV, five processes in parallel, the paced injector of §3.3 (`--aligned --lead-ms 85 --pitch-log` of the tool at commit `c62241b`), product built from this branch (debug profile; product sources as on `main` at `ecc4d47`), live pitch MPM. Run 1: 50 clean, 1 xrun excluded, load average up to 9. Run 2: 50 clean, 4 xruns excluded. Run 2 has 5 tail takes. |S_log − S_p| = 0 on all 100 replays.

Ranges in % of max score. δ, e: §8.3. "Fine" = S_off0'. "Step" = replays with |drift| ≥ 20 ms (rule D).

| Take (perfect) | Run 1 S_p | Run 1 fine (post hoc) | Run 2 S_p | Run 2 S_truth(o) | Run 2 fine | Run 2 step replays | Run 2 fine without them (post hoc) | δ / e / δ−e range, run 2 (ms) |
|---|---|---|---|---|---|---|---|---|
| 0800ebc96e7b | 11.57 | 0.36 | 14.98 | 18.76 | 5.44 | 2 | 0.84 | 38 / 32 / 31 |
| 1d30cb6e0311 | 26.51 | 1.41 | 15.74 | 20.54 | 0.46 | 0 | 0.46 | 46 / 41 / 31 |
| 2408c96face5 | 13.11 | 0.42 | 11.89 | 12.48 | 5.99 | 2 | 0.74 | 29 / 44 / 39 |
| 361afc076bbc | 26.61 | 0.99 | 11.39 | 15.30 | 0.62 | 0 | 0.62 | 39 / 45 / 25 |
| d5720ad9b7ba | 3.23 | 0.33 | 11.56 | 11.53 | 0.60 | 1 | 0.60 | 76 / 36 / 50 |

Verdicts under the committed rules:

| Rule | Verdict |
|---|---|
| T | pass: the product scoring equals the reference on the logged frames |
| O' (§8.3) | **not met on all takes**: removed on 3 of 5 tail takes; not on 0800ebc96e7b and 2408c96face5 |
| D | steps of +20..+45 ms in 5 replays of run 2 (none in run 1), at 81..131 s song time; the product reported no xrun. On 0800ebc96e7b and 2408c96face5 the two step replays are among the low ones and not the high ones → timing alignment |
| S | **both** on all 5 takes: e correlates with δ (r 0.85..0.87, step replays left out) but δ − e still spans 25..50 ms |
| §8.1 per-note | mostly undecided: a late take costs one tick per note, below the 2-tick floor. Counted: run 1 361afc076bbc offset (100 % of 28 ticks); run 2 d5720ad9b7ba offset (90 % of 42 ticks); run 2 2408c96face5 "pitch" (18 ticks), where the low replay has a step that a single offset cannot represent |

Per-note data, lowest against highest replay of each take (post hoc: all differing notes; "held" = lowest replay shifted to the highest replay's δ). Σ|Δhits| in ticks:

| Take | Run 1: as logged → held | Run 2: as logged → held |
|---|---|---|
| 0800ebc96e7b | 167 → 4 | 213 → 9 |
| 1d30cb6e0311 | 460 → 50 | 288 → 30 |
| 2408c96face5 | 251 → 22 | 236 → 137 (low replay has a step) |
| 361afc076bbc | 422 → 23 | 192 → 27 |
| d5720ad9b7ba | 86 → 12 | 279 → 46 |

Attribution:
- **Source: timing of the take on the song clock**, in two forms: a constant offset per replay (most of the tail) and a step inside a replay (the rest in run 2). With both excluded the range is 0.33..1.41 % (run 1) and 0.46..0.84 % (run 2), below the F limit of 2 %. This last statement combines the pre-registered fine offset with a post hoc exclusion (run 2) and, for run 1, a post hoc estimator.
- **Not live pitch**: with the offset held, the remaining differences between MPM tracks stay below the F limit.
- **Not scoring non-determinism**; rules v0 amplify the offset: about −3 % of max per 10 ms later (linear fit over run 2 without step replays: −2.8..−3.7 % on four takes; d5720ad9b7ba −0.6 %, its best offset lies inside the observed range).
- **Replay injection against product timing alignment: not separated.** The injector's own start explains part of δ, not all; the rest sits in the `pw-cat` stream path or the product capture clock. The cause of the steps is unknown (hypothesis, not shown: underrun of the injector stream, which positive steps would fit).
- Experiment hypothesis (offset or pitch timing, not the note scoring of rules v0): supported for offset; the decision rule "holding it fixed removes the tail on all five takes" is met in run 2 only with the step replays set aside.
- Consistent with the attribution to injection offset: #509 replaced the injector with the loopback replay, and on the 5 perfect takes × 10 placed replays the per-take range fell from 3.88..24.16 % to 0.16..0.57 % (§3.4).

### 8.5 Proposal (DR-AD04 stays a cto decision; no rule changed)

1. **Replay tool**: the spread of the paced injector is not a property of rules v0; TL-K6.D with the loopback replay: §3.5 and §5.
2. **For DR-AD04**: rules v0 have no timing tolerance, and 10 ms cost about 3 % of max on these takes. Players have device latency that calibration removes only in part, so whether rules v1 tolerate a start shift is a product question independent of the replay defect.
3. **No product defect filed**: none is shown. For the shifts that remain with the loopback replay (§3.4), record the capture log (`--usn-capture-log`) to test the product capture clock.
