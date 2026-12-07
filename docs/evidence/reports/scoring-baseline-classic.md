---
id: scoring-baseline-classic
evidence: ML-E2 (RC-DEV: TL-K6.D unaligned §3.1 and aligned §3.3, tool check of the loopback replay §3.4, tail attribution §8, KPI-10, sigma_take, rho_take); ML-E4 not obtained (both RC-SIM repeats invalid, §5)
wp: WP-M2-28 (VM-09 (a), DR-AD04 input, M2-C05, M2-C15); §8: WP-M2-32
kpis: TL-K6.D (F fail), KPI-10 F (pass); sigma_take and rho_take (DS-REC-R values, no threshold); TL-K6 Q parts that need DS-REC-I or OA-09 not evaluated
tool: usn-scorebase (tools/src/usn/scorebase.py), usn.repro, usn-dsrecr (generate --take-seed/--run), usn-scoring (product scoring binary), usn-rcsim (ADR-0018)
rules: usn.scoring-rules/0 (rule version 0, DR-IF08)
host: dev PC (i9-10900K, 20 CPUs), host PipeWire, product built from `476c1cb` (release); not RC-NUC
stamps: live pitch = MPM, own implementation (ADR-0031, `usn_pitch::mpm`); product commit `476c1cb` (release build); tool commit stamped per replay in the replay log (`-dirty` = uncommitted tool files only, product unchanged); DS-REC-R v1 stamps in [ds-rec-r-v1](ds-rec-r-v1.md)
data: DS-REC-R v1 (15 takes, 5 gate-c/v1 songs) and take 2 (15 takes, same songs and families, second seed); DS-SYN families (10 songs, DS-FIX generator seed 1); no corpus text, audio or path in this report
---

# Classic scoring baseline (VM-09 (a), WP-M2-28)

Tail attribution (§8, WP-M2-32): [scoring-baseline-classic-tail.json](scoring-baseline-classic-tail.json) (per replay and per note), replay logs `$USN_WORK_DIR/runs/wp-m2-32-*`.

Per-recording and per-pair numbers, exclusions, RC-SIM records and diagnostic: [scoring-baseline-classic.json](scoring-baseline-classic.json). Ids are the first 12 hex digits of the song id. Replay logs, audio, take 2 and product logs: `$USN_WORK_DIR/runs/wp-m2-28-*` and `runs/ds-rec-r-v1-take2`.

## 1. Result

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

| Item | Result |
|---|---|
| TL-K6.D (RC-DEV LC-1), unaligned start | 15 recordings, 5 songs, 10 clean replays each, 0 failed replays, 0 detected discontinuities: **F fail**: max range 47.16 % of max score (limit 2 %), median SD 6.10 % (§3.1) |
| TL-K6.D (RC-DEV LC-1), aligned start (lead 85 ms) | same 15 recordings, 10 clean replays each (15 further replays excluded as tool restart artifacts): **F fail**: max range 24.16 % (limit 2 %), median SD 0.84 %; 9 of 15 recordings at most 2.56 %, the 5 perfect takes 3.88..24.16 % (§3.3) |
| TL-K6 Q | **fail** (range term, 1 %); refined term (0.25 × sigma_take of DS-REC-I) **not evaluated** |
| TL-K6 RC-SIM LC-1 repeat | **no valid run**: two runs, both invalid host hygiene (10.45 % and 10.97 %, limit 10 %); values are diagnostic, no ML-E4 evidence (§5) |
| KPI-10 F | **pass**: 10 of 10 songs monotone in detune and shift, silence 0 points; product scoring binary and reference give identical totals (§2). Q part (DS-REC-I pairs, OA-09) **not evaluated** |
| sigma_take (DS-REC-R) | 8.33 % of max score, 95 % CI 3.13..10.78 (15 pairs, 5 songs, song-level bootstrap) (§4) |
| rho_take (DS-REC-R) | 0.925, 95 % CI 0.852..1.000 (§4) |
| Cause of the TL-K6.D spread | the start of the injected take on the song clock moves by 30..70 ms between replays; equal start gives equal score (§3.2). Not a scoring non-determinism |
| Cause of the remaining spread (perfect takes) | the time at which the injected take of §3.3 reached the product differs between replays (28..76 ms), and some replays step later in mid-song; live pitch and non-determinism of the scoring are ruled out. Replay injection and product timing alignment are not separated, and the pre-registered rules decide only part of this (§8.4). The injector did not hold the take on the song clock (#504); with the loopback replay the 5 perfect takes spread 0.16..0.57 % (§3.4). The 15-recording TL-K6.D has not been measured with it, so the verdict above stands |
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

### 3.1 Procedure and values

Each replay starts a fresh product (live pitch MPM, rules v0, calibration offset 0, same song and settings) on the song of the take, with the take WAV played into a private null sink that is the product's microphone (AT-02 digital injection) and the product's output on a second private sink; the score is read from the product state after the song ends. Evaluation: `python -m usn.repro` (`usn.repro-scores/0`, sub D). 150 replays, 150 clean.

| Recording | Replays | Range % | SD % |
|---|---|---|---|
| 0800ebc96e7b.perfect | 10 | 43.88 | 17.60 |
| 0800ebc96e7b.deviating | 10 | 24.14 | 7.80 |
| 0800ebc96e7b.poor | 10 | 1.36 | 0.41 |
| 1d30cb6e0311.perfect | 10 | 16.20 | 7.82 |
| 1d30cb6e0311.deviating | 10 | 23.17 | 8.29 |
| 1d30cb6e0311.poor | 10 | 3.31 | 1.05 |
| 2408c96face5.perfect | 10 | 35.98 | 13.91 |
| 2408c96face5.deviating | 10 | 19.55 | 6.10 |
| 2408c96face5.poor | 10 | 1.01 | 0.32 |
| 361afc076bbc.perfect | 10 | 47.16 | 19.17 |
| 361afc076bbc.deviating | 10 | 18.34 | 6.68 |
| 361afc076bbc.poor | 10 | 0.72 | 0.28 |
| d5720ad9b7ba.perfect | 10 | 6.34 | 2.67 |
| d5720ad9b7ba.deviating | 10 | 19.36 | 6.04 |
| d5720ad9b7ba.poor | 10 | 2.32 | 0.80 |

Headline: max range 47.16 % (F 2 %: fail; Q 1 %: fail), median SD 6.10 %. No recording has identical scores. Excluded: none (no AT-02 record of WP-M2-19 shows a discontinuity; no replay failed).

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

Headline: max range 24.16 % (F 2 %: **fail**; Q 1 %: fail), median SD 0.84 % (unaligned: 47.16 % and 6.10 %). The alignment removes most of the spread of the deviating and poor takes (0.41..4.32 %) but not of the perfect takes (3.88..24.16 %, 4 of 5 above 12 %): their scores cluster at 9000..9800 with a low tail (for example 7282 and 7356 against 9014..9698), which points to an occasional shifted or disturbed injection rather than a continuous jitter; the injection offset was not logged in this run (`--pitch-log` was off); the cause is attributed in §8. The earlier 2.60 % of four replays (361afc076bbc.perfect) does not hold at 10 replays (22.52 %). TL-K6.D F stays **fail**; the value is the aligned figure of rules v0 on AT-02 and it is a property of the replay timing as much as of the rules (§8). The lead of 85 ms is the measured constant queue depth of this host and build (prototype choice, not a product setting).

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

Limits: a tool check, no TL-K6.D verdict and no credit: 5 of 15 recordings, one host, debug build, quiet host not shown.

## 4. sigma_take and rho_take (VM-09 (a)): DS-REC-R value, ML-C3 L2:classic anchor (ML-D07)

Take 2 = the WP-M2-19 generator with second seed 20261206 on the same 5 songs and 3 families (15 takes, `usn-dsrecr generate --take-seed 20261206 --run runs/ds-rec-r-v1-take2`), one replay each (15 clean). Per song and family: take-1 score (median of the 10 replays of §3) minus take-2 score, same rules and settings. Take ids, seeds and WAV hashes of every pair: JSON `take_pairs`.

| Song | Family | Take 1 % | Take 2 % | Difference |
|---|---|---|---|---|
| 1d30cb6e0311 | perfect | 75.39 | 74.71 | +0.68 |
| 1d30cb6e0311 | deviating | 42.31 | 23.86 | +18.45 |
| 1d30cb6e0311 | poor | 9.57 | 7.15 | +2.42 |
| d5720ad9b7ba | perfect | 88.37 | 63.91 | +24.46 |
| d5720ad9b7ba | deviating | 63.84 | 62.32 | +1.52 |
| d5720ad9b7ba | poor | 12.67 | 13.59 | −0.92 |
| 2408c96face5 | perfect | 77.61 | 81.98 | −4.37 |
| 2408c96face5 | deviating | 52.19 | 55.85 | −3.66 |
| 2408c96face5 | poor | 13.69 | 12.36 | +1.33 |
| 0800ebc96e7b | perfect | 79.42 | 81.30 | −1.88 |
| 0800ebc96e7b | deviating | 47.40 | 52.57 | −5.17 |
| 0800ebc96e7b | poor | 10.63 | 11.56 | −0.93 |
| 361afc076bbc | perfect | 81.16 | 81.26 | −0.10 |
| 361afc076bbc | deviating | 54.02 | 47.41 | +6.61 |
| 361afc076bbc | poor | 12.21 | 14.15 | −1.95 |

| Value | Estimate | 95 % CI (song-level bootstrap, 2000 resamples, seed 482) |
|---|---|---|
| sigma_take = SD of the difference (n − 1), 15 pairs | 8.33 % of max score | 3.13..10.78 |
| mean difference | +2.43 % | not computed |
| rho_take = Spearman rho of take-1 and take-2 scores (average ranks) | 0.925 | 0.852..1.000 |

Reading and limits:
- DS-REC-R value, named the **ML-C3 L2:classic anchor** (ML-D07). Synthetic takes carry **no human take-to-take variability**; the value is **not the DS-REC-I sigma_take of metrics.md** and supports no DS-REC-I claim (R-35, OQ-16).
- The difference contains the replay start jitter of §3.2 (take 2 has a single replay), so sigma_take here is an upper bound of the generator-side variation and mainly measures the replay path; the large differences (+18.45, +24.46) sit on recordings with a 16..44 % replay range in §3.
- rho_take is high because the three families are far apart (perfect > deviating > poor on every song); it does not show agreement inside a family.
- Five songs: the interval is wide (bootstrap over 5 song groups).

## 5. RC-SIM LC-1 repeat (ML-E4): not obtained

Planned: one LC-1 repeat inside `usn-rcsim run --lc LC-1 --no-ballast` (profile `rc-sim/0.2-uncalibrated`, quota 200 %, as WP-M2-08), 10 recordings (perfect and deviating of the 5 songs), 10 replays each, five replay processes in parallel (two batches). Both runs are tool-invalid:

| Run | Wall s | Host non-scope CPU % (limit 10) | Throttled periods | Failed replays (xruns, excluded) | Max range % / median SD % (diagnostic) |
|---|---|---|---|---|---|
| `wp-m2-28-sim-rcsim` | 5066 | 10.45 | 8107 | 5 | 44.58 / 3.97 |
| `wp-m2-28-sim2-rcsim` | 5206 | 10.97 | 10909 | 9 | 38.56 / 5.13 |

No violation was reported; the figures are not verdicts (ADR-0018: an invalid run counts no value). Failed replays (the product reported xruns, which RC-SIM LC-1 with five product instances in a 200 % quota produces) are excluded and counted; each recording still has 10 clean replays. The F and Q verdicts of these runs are not stated here. A valid repeat needs a host with at most 10 % non-scope CPU for the run duration (M1-R4 quiet host) and fewer product instances in the scope (a product instance used about 28 % of one core in these runs).

## 6. Host hygiene, invalid runs, limits

- **RC-DEV runs** (not RC-SIM, not CPU-limited): 15 replay processes in parallel (own null sinks each), 150 clean replays in about 40 min; other agent jobs ran on the host (load average 7..12 on 20 CPUs), so the M1-R4 quiet-host condition is not shown; the sequential check of §3.2 gives the same spread.
- **Invalid or excluded**: RC-SIM runs of §5 (2 invalid, 14 failed replays excluded); the smoke replay (`smoke-482`, one replay) is not counted. TL-K6.D replays failed: 0. Discontinuities: 0 of 15 recordings.
- **Calibration**: the product ran with its default calibration offset (0 ms); with no latency compensation the perfect takes score 63..88 % in RC-DEV. TL-K6 judges the spread, not the level.
- **No human variability** (R-35): one synthetic voice, dry, no room; scores on real singing differ.
- **Single host, single build**: one dev PC, product `476c1cb`; take 1 is one seed, take 2 one more.
- **AT-02 only**: TL-K6.L (loopback AT-03, OQ-18) is not measured; TL-K6.D is the headline marked as such.
- Not evaluated: TL-K6 Q refined term (needs DS-REC-I sigma_take), KPI-10 Q (DS-REC-I pairs, OA-09), TL-K6.L.

## 7. DR-AD04 inputs and credit proposal

No credit is claimed here (GOV-V2: the cto records levels).
- **ML-C3 L2:classic**: the evidence is this report plus `tools/tests/test_scorebase.py`, but the level is not shown to be met: TL-K6.D F fails (47.16 % unaligned, 24.16 % aligned, against 2 %) and the ML-E4 repeat is invalid. The report is proposed as the VM-09 (a) baseline record, with the level cell unchanged.
- **Values DR-AD04 (scoring rules v1) consumes**: (1) TL-K6.D spread of rules v0 on AT-02: unaligned max range 47.16 %, median SD 6.10 % (30..70 ms replay start jitter, §3.2); song-clock aligned max range 24.16 %, median SD 0.84 % (§3.3), F fail in both; (2) sensitivity of rules v0 to a start shift: about 5 % of max per 10 ms on one song, so a timing tolerance or alignment rule is a lever; the spread of the perfect takes in the §3.3 run comes from replay placement (§3.4, §8), not from live pitch or the rules alone; (3) DS-REC-R sigma_take 8.33 % (CI 3.13..10.78) and rho_take 0.925 (CI 0.852..1.000), upper-bound reading of §4; (4) KPI-10 F pass for rules v0 (product and reference).
- **Open**: the valid RC-SIM LC-1 repeat (§5; needs a host with at most 10 % non-scope CPU for about 85 min, M1-R4, and fewer product instances), and TL-K6.D on all 15 recordings with the loopback replay (§3.4). DR-AD04 stays a cto decision.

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

1. **Replay tool**: the aligned 24.16 % is not a property of rules v0 alone; re-measure TL-K6.D on all 15 recordings with the loopback replay (§3.4).
2. **For DR-AD04**: rules v0 have no timing tolerance, and 10 ms cost about 3 % of max on these takes. Players have device latency that calibration removes only in part, so whether rules v1 tolerate a start shift is a product question independent of the replay defect.
3. **No product defect filed**: none is shown. For the shifts that remain with the loopback replay (§3.4), record the capture log (`--usn-capture-log`) to test the product capture clock.
