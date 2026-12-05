---
id: st1-l1
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV) + indicative ML-E4 (RC-SIM LC-0)
wp: WP-M1-47 (DR-N13, DR-EX07 L1 part)
kpis: SP-K1 (a) VLI v1; downstream first values SP-K2 v1, SP-K3 v1, SP-K4 v1; indicative SP-K8 v1, SP-K9 v1; metrics.md 0.7 at run time (0.9 on main changes KPI-11 only); no threshold judged
tool: experiments/DR-EX07-st1 (spike, ADR-0022) + usn.metrics, usn.corpus, usn.gt, usn.contour, usn.align, usn-rcsim
host: dev PC (i9-10900K, 20 CPUs, kernel 7.3.5), host execution (M1-R2), CPU only (no GPU), FFmpeg 9.0.2; tools CPython 3.13, Spleeter env CPython 3.10, Demucs and Open-Unmix envs CPython 3.11
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV and RC-SIM rc-sim/0.1.1-uncalibrated LC-0; run commit 1af9aa62 (RC-SIM, VLI), downstream a1baa11 plus the 20-song limit of b73d48a8; models and versions experiments/DR-EX07-st1/models.yaml and requirements-*.txt; seed 20261204 (sample, bootstrap)
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX07 L1: ST1 separation baseline and pretrained candidates (WP-M1-47)

Aggregates: [st1-l1.json](st1-l1.json). Per-song rows and FLAC stems: `$USN_WORK_DIR/runs/st1-l1-dev60/`; RC-SIM records: `$USN_WORK_DIR/runs/st1-rcsim-*` and `st1-rcsim-attempts.jsonl`. Runs 2026-12-04/05. Rules written after a one-song smoke test (its five VLI values had been seen) and committed before the sample was scored: [experiment README](../../../experiments/DR-EX07-st1/README.md#decision-rules).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C11 L1 | **Proposed: met.** Five methods (two SP-A1.3 variants, three pretrained) ran end to end on 60 of 60 DS-DEV songs with 0 failures; SP-K1 (a) has a procedure and first values; downstream SP-K2..K4 have first values on 20 songs (§5). No threshold applies at L1. Credit applies with the merge (GOV-V2). |
| SP-K1 (a) baseline method (rule 1, input to WP-M1-41) | **`mask`** (SP-A1.3 spectral masking, `usn.vocalcut`): mean VLI −18.16 dB vs −16.83 dB for `centre`, paired −1.33 dB [−2.00, −0.81]. |
| Does a candidate beat the baseline on VLI (rule 2)? | **No.** All three pretrained candidates have a worse mean VLI than `mask` (Spleeter +7.72 dB [1.27, 15.20]). The DR-EX07 hypothesis is **not supported** on the pre-registered metric. |
| Why | VLI as defined is not independent of level. A method that attenuates the whole mix scores well; on 5 near-centred songs the classical outputs are almost silent (VLI down to about −118 dB) and dominate the mean. The pretrained methods keep the level outside notes within 0.75 dB (mean); the classical ones lose 12–14 dB (mean; median 8–10 dB). With the level change subtracted (diagnostic, not SP-K1) every candidate beats `mask` on 55 of 60 songs (§3.3). |
| Stem source for WP-M1-49/50 | Rule 3 yields `mask`. **Deviation `[PROPOSAL]`, decided after seeing the results: use the Spleeter 2stems vocal stem as the primary ST2/ST3-A source and the `mask` stem as control.** Reason: with the same downstream chain `mask` stems give SP-K2 match 0.013, Spleeter stems 0.204 (paired +0.19 [0.15, 0.24], n = 20); the rule assumed that VLI ranks stem fitness. Spleeter is the only admissible (conditional) pretrained candidate (ADR-0023); its register row needs the GOV-RV1 legal decision. |
| Resource profile (indicative, RC-SIM uncalibrated) | All methods p90 RTF ≤ 0.99 (SP-K8 F value 15), no OOM, memory.peak ≤ 5.15 GiB of 12 GiB (§4). No ADR-0013 resource stop. |
| ADR-0013 record | Negative result on the SP-K1 (a) proxy recorded here. Stop criteria not met (first iteration; resources inside budget). ADR-0011 is not triggered: no F judgement and no KPI-G30 check at L1. |

## 2. Method

- **Sample.** n = 60 of the 279 DS-DEV songs of split v2, balanced over all KPI-G16 strata (`usn.corpus.balanced_draw`, seed `st1:20261204`). English 47, German 11, other 2.
- **Reference.** Normal and golden notes of the curated .txt, all voices merged, times and MIDI pitch from `usn.gt`.
- **Methods.** `centre`, `mask` (SP-A1.3, `usn.vocalcut`); `spleeter` 2stems (v1.4.0 weights, 11 kHz band limit of that configuration); `htdemucs` (955717e8, `shifts=0`, overlap 0.25, accompaniment = sum of non-vocal sources; eval-only); `umxhq` (vocals model, accompaniment = residual, one Wiener iteration; eval-only). Input: song audio decoded to 44.1 kHz 16-bit stereo; output FLAC 16 bit (clipped accompaniment samples over 60 songs: `centre` 6, `mask` 662, pretrained 128 000–196 000 each).
- **SP-K1 (a).** `usn.metrics.sp_k1_vli` on mono downmixes: median over reference-note frames (40 ms every 50 ms, 4 harmonics) of salience(accompaniment) − salience(mix); parameters `[PROPOSAL]` as stamped by the tool. Macro mean over songs, song-level bootstrap 95 % CI (2000 resamples, KPI-G08); candidate vs baseline paired by song, margin 0 (KPI-G07).
- **Diagnostic (own, not a KPI).** Off-note level change: energy of accompaniment relative to mix outside all notes ± 0.1 s, in dB.
- **Run condition.** VLI run (RC-DEV) with 8 worker threads on a shared, loaded host, holding the RC-SIM host lock per song; its times are not reported as performance.

## 3. SP-K1 (a) results (dB, more negative = less leakage; n = 60, no song undefined)

### 3.1 Per method

| Method | VLI mean [95 % CI] | median | min / max | off-note level, mean / median | VLI − off-note level, mean [95 % CI] / median |
|---|---|---|---|---|---|
| centre | −16.83 [−23.92, −10.93] | −9.52 | −118.9 / 0.4 | −11.77 / −8.18 | −5.05 [−9.12, −1.79] / −1.37 |
| mask | −18.16 [−25.50, −11.90] | −10.06 | −118.1 / −2.0 | −13.58 / −9.61 | −4.58 [−8.62, −1.40] / −0.83 |
| spleeter | −10.43 [−11.49, −9.43] | −10.23 | −22.9 / −2.2 | −0.46 / −0.33 | −9.98 [−11.01, −9.02] / −9.32 |
| htdemucs | −11.47 [−12.43, −10.53] | −11.21 | −23.4 / −2.8 | −0.58 / −0.38 | −10.90 [−11.81, −10.00] / −10.98 |
| umxhq | −13.76 [−15.03, −12.52] | −13.71 | −25.4 / −3.0 | −0.75 / −0.52 | −13.01 [−14.25, −11.81] / −12.83 |

### 3.2 Paired VLI differences (negative = first method better)

| Candidate − reference | mean difference [95 % CI] | one-sided 95 % upper bound | songs better (of 60) | rule 2 form passes |
|---|---|---|---|---|
| centre − mask | 1.33 [0.81, 2.00] | 1.86 | 6 | **no** |
| spleeter − mask | 7.72 [1.27, 15.20] | 13.88 | 27 | **no** |
| spleeter − centre | 6.39 [0.29, 13.66] | 12.37 | 33 | **no** |
| htdemucs − mask | 6.68 [0.21, 14.04] | 12.89 | 37 | **no** |
| htdemucs − centre | 5.35 [−0.72, 12.53] | 11.30 | 39 | **no** |
| umxhq − mask | 4.39 [−2.15, 11.93] | 10.63 | 45 | **no** |
| umxhq − centre | 3.06 [−3.20, 10.28] | 9.12 | 46 | **no** |

### 3.3 Level-adjusted diagnostic (VLI − off-note level change; not SP-K1, not used by rules 1–3)

| Candidate − reference | mean difference [95 % CI] | one-sided 95 % upper bound | songs better (of 60) | rule 2 form passes |
|---|---|---|---|---|
| centre − mask | −0.47 [−1.37, 0.22] | 0.14 | 41 | **no** |
| spleeter − mask | −5.40 [−8.82, −1.27] | −1.84 | 55 | yes |
| spleeter − centre | −4.92 [−8.44, −0.52] | −1.36 | 55 | yes |
| htdemucs − mask | −6.31 [−9.68, −2.24] | −2.92 | 55 | yes |
| htdemucs − centre | −5.84 [−9.27, −1.50] | −2.39 | 55 | yes |
| umxhq − mask | −8.43 [−11.99, −4.13] | −4.94 | 55 | yes |
| umxhq − centre | −7.96 [−11.60, −3.41] | −4.37 | 55 | yes |

### 3.4 Sensitivity checks (post hoc, same data)

| Check, candidate − `mask` | spleeter | htdemucs | umxhq |
|---|---|---|---|
| median paired VLI difference [95 % CI], n = 60 | 0.51 [−1.45, 1.72] | −1.16 [−2.21, −0.01] | −3.34 [−4.89, −1.15] |
| mean paired difference without the 5 songs where `mask` loses > 30 dB off-note, n = 55 [95 % CI] | −0.49 [−1.62, 0.62]; one-sided upper 0.41: no pass | −1.45 [−2.55, −0.32]: pass | −3.77 [−5.14, −2.44]: pass |

Removing the near-silent songs or using the median does not make Spleeter beat `mask` on raw VLI; only level adjustment does. On raw VLI `mask` beats `centre`; with level adjustment their difference is not resolved (CI includes 0).

### 3.5 Mean VLI per stratum (small classes merged as in split/2; no per-stratum judgement)

| Stratum | n | centre | mask | spleeter | htdemucs | umxhq |
|---|---|---|---|---|---|---|
| decade=1970 | 6 | −23.5 | −27.3 | −10.2 | −9.7 | −13.5 |
| decade=1980 | 12 | −14.2 | −15.5 | −9.6 | −10.5 | −12.7 |
| decade=1990 | 11 | −26.0 | −27.5 | −8.2 | −9.4 | −12.3 |
| decade=2000 | 11 | −9.3 | −9.8 | −10.7 | −12.3 | −13.3 |
| decade=2010 | 15 | −10.4 | −11.5 | −13.0 | −14.1 | −16.5 |
| decade=2020 | 3 | −11.0 | −12.0 | −10.0 | −12.0 | −13.0 |
| decade=other | 2 | −60.2 | −60.9 | −8.3 | −9.1 | −12.1 |
| genre=other | 7 | −35.3 | −36.9 | −12.1 | −13.1 | −16.4 |
| genre=pop | 20 | −15.9 | −16.8 | −10.7 | −12.2 | −14.1 |
| genre=rock | 8 | −10.0 | −11.1 | −8.5 | −9.2 | −10.8 |
| genre=schlager | 2 | −51.1 | −56.4 | −5.5 | −8.4 | −10.6 |
| genre=unknown | 23 | −11.4 | −12.8 | −10.8 | −11.4 | −13.9 |
| language=english | 47 | −15.3 | −16.5 | −10.9 | −12.0 | −14.5 |
| language=german | 11 | −24.5 | −26.7 | −8.6 | −9.6 | −10.8 |
| language=other | 2 | −9.8 | −10.8 | −9.2 | −10.2 | −13.3 |
| rap=rap | 5 | −6.8 | −7.4 | −9.7 | −11.2 | −12.2 |
| rap=sung | 55 | −17.7 | −19.1 | −10.5 | −11.5 | −13.9 |
| register=high | 31 | −19.8 | −21.4 | −9.7 | −10.5 | −13.3 |
| register=low | 29 | −13.7 | −14.7 | −11.2 | −12.5 | −14.3 |
| tempo=t1 | 22 | −17.5 | −18.7 | −10.7 | −11.6 | −13.5 |
| tempo=t2 | 23 | −16.5 | −18.3 | −9.5 | −11.1 | −13.1 |
| tempo=t3 | 15 | −16.4 | −17.1 | −11.4 | −11.9 | −15.1 |
| vocal=other | 1 | −7.4 | −8.0 | −5.7 | −5.5 | −5.9 |
| vocal=solo | 59 | −17.0 | −18.3 | −10.5 | −11.6 | −13.9 |

## 4. Indicative SP-K8 / SP-K9 (RC-SIM LC-0, rc-sim/0.1.1-uncalibrated)

3 songs of the sample (duration Q1, median, Q3), one run per song and method, one process per song. Wall time = RC-SIM run: scope start, decode, model load, separation, FLAC encoding; no readiness verdict (no product). 15 of 15 counted runs valid (no measured process outside the scope, host non-scope use ≤ 10 %); 1 of 16 attempts invalid and repeated (`umxhq` song 2, host 40 %).

| Method | RTF per song (202 / 233 / 263 s audio) | p90 RTF (= max, n = 3, KPI-G09) | memory.peak, max (GiB) | OOM | stems FLAC per song, mean of 60 (MB) |
|---|---|---|---|---|---|
| centre | 0.020 / 0.015 / 0.013 | 0.020 | 0.89 | 0 | 22.4 |
| mask | 0.034 / 0.029 / 0.029 | 0.034 | 3.15 | 0 | 31.9 |
| spleeter | 0.135 / 0.110 / 0.108 | 0.135 | 5.15 | 0 | 30.7 |
| htdemucs | 0.787 / 0.931 / 0.984 | 0.984 | 2.05 | 0 | 40.0 |
| umxhq | 0.201 / 0.178 / 0.157 | 0.201 | 3.80 | 0 | 37.8 |

Limits: n = 3 (SP-K8 L2 needs ≥ 20 songs); one repetition; RC-SIM uncalibrated (R-19, R-20; KPI-G33: no strategic redirect). SP-K9 CPU share is not separable: the scope quota (200 %) is shared with the RC-SIM ballast. iGPU unused (CPU-only result, DR-TC02). LC-2/MD2 not measured.

## 5. Downstream first values (ML-C11 L1), n = 20 single-voice DS-DEV songs

Chain: vocal source → `usn.contour` (pYIN + rule segmentation) → SP-K2, SP-K3; its notes + the timing-stripped .txt syllables → `usn.align` (training-free) → SP-K4. The first 20 single-voice songs of the sample in id (content-hash) order; the limit was set for run time after 28 VLI songs; the only downstream values seen before it were a one-song smoke test of the Spleeter stem. SP-K3 tempo ratio omitted (not stem-dependent). Means over songs [95 % CI]; SP-K3 onset deviation only for songs with at least one overlapping note pair.

The SP-K3 columns "median abs onset" and "songs ≤ 100 ms" are SP-K3 block version 1 (notes matched by overlap on raw times, which can read a large offset as small, #425). They are not comparable with the current block version ([metrics.md](../../strategy/metrics.md) §6.2) and must be re-measured before they are used. SP-K2 match, exact and octave error, SP-K3 onset F and SP-K4 do not use that matching.

| Source | SP-K2 match | exact | octave error | SP-K3 median abs onset (ms) (n) | songs ≤ 100 ms | onset F | SP-K4 syllable share | line share |
|---|---|---|---|---|---|---|---|---|
| mix | 0.004 [0.001, 0.007] | 0.002 | 0.002 | 162 [97, 251] (10) | 0.20 | 0.005 [0.002, 0.008] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| centre | 0.004 [0.001, 0.007] | 0.002 | 0.002 | 162 [97, 251] (10) | 0.20 | 0.005 [0.002, 0.008] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| mask | 0.013 [0.005, 0.023] | 0.004 | 0.008 | 157 [101, 214] (14) | 0.30 | 0.013 [0.005, 0.024] | 0.000 [0.000, 0.000] | 0.001 [0.000, 0.002] |
| spleeter | 0.204 [0.153, 0.262] | 0.093 | 0.104 | 87 [76, 99] (20) | 0.75 | 0.134 [0.105, 0.170] | 0.015 [0.007, 0.024] | 0.040 [0.025, 0.057] |
| htdemucs | 0.198 [0.142, 0.261] | 0.091 | 0.101 | 89 [78, 101] (20) | 0.70 | 0.129 [0.099, 0.169] | 0.015 [0.007, 0.026] | 0.036 [0.021, 0.052] |
| umxhq | 0.198 [0.148, 0.253] | 0.093 | 0.099 | 89 [75, 103] (20) | 0.60 | 0.127 [0.096, 0.164] | 0.016 [0.007, 0.025] | 0.044 [0.024, 0.067] |

| Source − mask (paired, n = 20) | SP-K2 match | SP-K3 onset F | SP-K4 syllable share |
|---|---|---|---|
| spleeter | 0.192 [0.147, 0.240] | 0.120 [0.095, 0.149] | 0.015 [0.007, 0.024] |
| htdemucs | 0.186 [0.136, 0.239] | 0.116 [0.091, 0.147] | 0.015 [0.007, 0.026] |
| umxhq | 0.186 [0.142, 0.231] | 0.113 [0.087, 0.147] | 0.016 [0.007, 0.025] |

SP-K4 by language (German n = 4: below the 10 songs of SP-K4):

| Language | n | source | SP-K4 syllable share | line share |
|---|---|---|---|---|
| English | 16 | mask | 0.000 [0.000, 0.000] | 0.001 [0.000, 0.003] |
| English | 16 | spleeter | 0.017 [0.009, 0.029] | 0.048 [0.031, 0.067] |
| English | 16 | htdemucs | 0.014 [0.007, 0.024] | 0.036 [0.021, 0.054] |
| English | 16 | umxhq | 0.018 [0.008, 0.030] | 0.049 [0.026, 0.078] |
| German | 4 | mask | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| German | 4 | spleeter | 0.003 [0.000, 0.007] | 0.010 [0.000, 0.030] |
| German | 4 | htdemucs | 0.020 [0.000, 0.055] | 0.035 [0.000, 0.071] |
| German | 4 | umxhq | 0.006 [0.001, 0.010] | 0.022 [0.007, 0.030] |

Reading: the chain is far from usable on any stem (best SP-K2 match about 0.2, SP-K4 syllable share below 0.02). It separates the sources (pretrained stems ≫ classical stems ≈ mix) but says nothing about reachable SP-K2..K4. The ST2 baseline is in [st2-l1](st2-l1.md) (it shows that the default voicing gate of `usn.contour` limits these values); the ST3-A baseline and the ML-C13 L1 proposal remain WP-M1-50.

## 6. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus; English-heavy; `.txt` timing and pitch errors put VLI frames on accompaniment and compress differences; `.txt` octave conventions vary and VLI reads the notated pitch.
- VLI sees only leakage at the reference pitch's first 4 harmonics; it does not measure accompaniment damage, artefacts or unpitched vocals (rap, consonants). No listening (SP-K1 (b), VM-05) and no SDR (SP-K1 (c): DS-MT not admitted).
- Level adjustment is an ad-hoc diagnostic: off-note regions can contain backing vocals, and songs without long gaps give a weak level estimate. It was defined in the harness before the run but chosen as the explanation after it.
- Overlap between corpus songs and the training data of the pretrained models is unknown (training lists not itemised or not checked per song).
- Five methods compared on DS-DEV: selection bias; only a held-out run confirms (KPI-G40).
- Training-data and weights terms: Spleeter states neither separately; htdemucs weights are "provided only for scientific purposes" ([demucs issue #327](https://github.com/facebookresearch/demucs/issues/327)); umxhq is MIT-labelled but trained on non-commercial [MUSDB18-HQ](https://zenodo.org/records/3338373). Read 2026-12-04; register rows in [third-party.md](../../legal/third-party.md).

## 7. Recommendations `[PROPOSAL]`

1. Before any SP-K1 F judgement (ML-C11 L2) the cto decides OQ-28: make SP-K1 (a) level-independent (e.g. subtract the off-note level change, or require a maximum level loss) as a new KPI version (KPI-G43, ML-R5). Without it the F anchor rewards muting.
2. WP-M1-41 names `mask` as the SP-K1 (a) baseline method (rule 1); re-check the choice if OQ-28 changes the metric, because level-adjusted `centre` and `mask` are not distinguishable.
3. WP-M1-49/50: Spleeter vocal stem primary, `mask` stem control (§1). htdemucs and umxhq stay diagnostic upper references only (eval-only).
4. ML-C11 L2 (DR-M01): add SP-K8 on ≥ 20 songs and LC-2/MD2; Spleeter's 11 kHz limit and its 2stems-16kHz configuration deserve a variant check by listening.

## 8. Reproduce

Commands: [experiment README](../../../experiments/DR-EX07-st1/README.md#reproduce-host-not-usn-dev-adr-0021). `usn-work` headroom was checked before the runs (VLI run: 1056 GB free, 15 GB requested, 20 GB reserve; R-24). No weights, audio, lyrics or per-song rows are committed.
