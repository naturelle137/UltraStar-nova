---
id: scoring-baseline-classic
evidence: ML-E2 (RC-DEV: TL-K6.D, KPI-10, sigma_take, rho_take); ML-E4 not obtained (both RC-SIM repeats invalid, §5); aligned replay diagnostic §3.3
wp: WP-M2-28 (VM-09 (a), DR-AD04 input, M2-C05, M2-C15)
kpis: TL-K6.D (F fail), KPI-10 F (pass); sigma_take and rho_take (DS-REC-R values, no threshold); TL-K6 Q parts that need DS-REC-I or OA-09 not evaluated
tool: usn-scorebase (tools/src/usn/scorebase.py), usn.repro, usn-dsrecr (generate --take-seed/--run), usn-scoring (product scoring binary), usn-rcsim (ADR-0018)
rules: usn.scoring-rules/0 (rule version 0, DR-IF08)
host: dev PC (i9-10900K, 20 CPUs), host PipeWire, product built from `476c1cb` (release); not RC-NUC
stamps: live pitch = MPM, own implementation (ADR-0031, `usn_pitch::mpm`); product commit `476c1cb` (release build); tool commit stamped per replay in the replay log (`-dirty` = uncommitted tool files only, product unchanged); DS-REC-R v1 stamps in [ds-rec-r-v1](ds-rec-r-v1.md)
data: DS-REC-R v1 (15 takes, 5 gate-c/v1 songs) and take 2 (15 takes, same songs and families, second seed); DS-SYN families (10 songs, DS-FIX generator seed 1); no corpus text, audio or path in this report
---

# Classic scoring baseline (VM-09 (a), WP-M2-28)

Per-recording and per-pair numbers, exclusions, RC-SIM records and diagnostic: [scoring-baseline-classic.json](scoring-baseline-classic.json). Ids are the first 12 hex digits of the song id. Replay logs, audio, take 2 and product logs: `$USN_WORK_DIR/runs/wp-m2-28-*` and `runs/ds-rec-r-v1-take2`.

## 1. Result

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

| Item | Result |
|---|---|
| TL-K6.D (RC-DEV LC-1) | 15 recordings, 5 songs, 10 clean replays each, 0 failed replays, 0 detected discontinuities: **F fail**: max range 47.16 % of max score (limit 2 %), median SD 6.10 % (§3) |
| TL-K6 Q | **fail** (range term, 1 %); refined term (0.25 × sigma_take of DS-REC-I) **not evaluated** |
| TL-K6 RC-SIM LC-1 repeat | **no valid run**: two runs, both invalid host hygiene (10.45 % and 10.97 %, limit 10 %); values are diagnostic, no ML-E4 evidence (§5) |
| KPI-10 F | **pass**: 10 of 10 songs monotone in detune and shift, silence 0 points; product scoring binary and reference give identical totals (§2). Q part (DS-REC-I pairs, OA-09) **not evaluated** |
| sigma_take (DS-REC-R) | 8.33 % of max score, 95 % CI 3.13..10.78 (15 pairs, 5 songs, song-level bootstrap) (§4) |
| rho_take (DS-REC-R) | 0.925, 95 % CI 0.852..1.000 (§4) |
| Cause of the TL-K6.D spread | the start of the injected take on the song clock moves by 30..70 ms between replays; equal start gives equal score (§3.2). Not a scoring non-determinism |
| Aligned replay (diagnostic, one recording) | start jitter on the song clock falls from 40 ms (30..70) to 10 ms; with the constant queue depth compensated the four replays score 9461..9721 (range 2.60 %) against 6130..8116 unaligned (§3.3). The full 150-replay re-measure is **not obtained** (host saturated by other jobs, xruns) |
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

### 3.3 Aligned replay (diagnostic, not a verdict)

`usn-scorebase replay --aligned` (class `PacedInjector`, test in `tools/tests/test_scorebase.py`) keeps one `pw-cat` raw stream into the product microphone running from before the song (small pipe, 2.5 ms chunks, so the queue depth is constant) and starts the take on the product song clock: it reads `clock_ms` until the song runs and skips the first `clock_ms + lead_ms` of the take. Single recording `361afc076bbc.perfect`, sequential, one product, quiet host at start; the injection offset is the §3.2 diagnostic.

| Run | Replays | Injection offset (ms) | Scores (points) | Range % |
|---|---|---|---|---|
| unaligned (§3.2) | 5 | 30, 70, 30, 50, 70 | 8116, 6130, 8116, 6572, 6136 | 19.86 |
| aligned, lead 0 | 5 | 80, 90, 80, 80, 80 | 5722, 5052, 5513, 5513, 5624 | 6.70 |
| aligned, lead 85 ms | 4 | 0, 0, −10, −10 | 9573, 9461, 9616, 9721 | 2.60 |

The remaining spread is about the 10 ms resolution of the offset diagnostic, so the F limit (2 %) is not shown to be met on this recording with 4 replays; the value is far below the 47.16 % of §3.1. The lead of 85 ms is the measured constant queue depth of this host and build (prototype choice, not a product setting). **Not obtained**: the aligned run on all 15 recordings (150 replays). Two attempts (15, then 5 parallel product processes; ids `wp-m2-28-dev-aligned`, `wp-m2-28-dev-aligned2`) ran while other jobs held the host at load average 33..58: 13 of 30 and 10 of 10 replays failed on product xruns, no recording reached 10 clean replays, so no verdict and no value is stated. TL-K6.D F stays **fail** with the §3.1 numbers until a run on a quiet host (M1-R4) exists.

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
- **ML-C3 L2:classic**: the evidence is this report plus `tools/tests/test_scorebase.py`, but the level is not shown to be met: TL-K6.D F fails (47.16 % against 2 %) and the ML-E4 repeat is invalid. The report is proposed as the VM-09 (a) baseline record, with the level cell unchanged.
- **Values DR-AD04 (scoring rules v1) consumes**: (1) TL-K6.D spread of rules v0 on AT-02: max range 47.16 %, median SD 6.10 %, caused by 30..70 ms replay start jitter (§3.2); (2) sensitivity of rules v0 to a start shift: about 5 % of max per 10 ms on one song, so a timing tolerance or alignment rule is the lever, not pitch noise; (3) DS-REC-R sigma_take 8.33 % (CI 3.13..10.78) and rho_take 0.925 (CI 0.852..1.000), upper-bound reading of §4; (4) KPI-10 F pass for rules v0 (product and reference).
- **Open**: the full aligned TL-K6.D run (150 replays, §3.3; the harness exists) and the valid RC-SIM repeat (§5) both need a host with at most 10 % non-scope CPU and no competing jobs (M1-R4); until then the aligned diagnostic (§3.3) shows the spread is replay start jitter, not scoring. DR-AD04 stays a cto decision.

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
