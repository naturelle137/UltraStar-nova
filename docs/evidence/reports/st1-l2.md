---
id: st1-l2
evidence: ML-E1 (scripted run) + ML-E2 (full DS-DEV, RC-DEV)
wp: WP-M2-30 (DR-M01 SP-K1 part, DR-EX07 L2 run)
kpis: SP-K1 (a) version 3 (metrics.md 0.13, KPI-G42 stamp in the JSON); downstream SP-K2..K4 quoted from existing reports, not re-measured
tool: experiments/DR-EX07-st1 (spike, ADR-0022; `st1.py l2`, `judge`, `recompute`) + usn.metrics, usn.corpus, usn.stats
host: dev PC, host execution (M1-R2), CPU only, no timing claim; Spleeter environment CPython 3.10 (requirements-spleeter.txt)
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; run id st1-l2-dev279, harness commit 8ab2f8f (the run and its resumption); weights per experiments/DR-EX07-st1/models.yaml (verified before the run); order seed st1-l2:20261204, bootstrap seed 20261204
data: DS-DEV only (M1-R5), 279 of 279 songs; no DS-HO song (KPI-G40); corpus read-only through the owner wrapper
---

# DR-EX07 L2 run: SP-K1 version 3 on full DS-DEV and the ST1 selection proposal (WP-M2-30)

Aggregates: [st1-l2.json](st1-l2.json). Per-song rows, FLAC stems and headroom record: `$USN_WORK_DIR/runs/st1-l2-dev279/` (upper-reference stems: `runs/st1-l1-dev60/`). Rules, committed before any L2 song was scored: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-run-decision-rules-wp-m2-30-written-and-committed-before-any-l2-song-is-scored). Runs 2026-12-06/07, resumed after interruptions (the rows of a song are appended after both methods ran; order and rules unchanged).

## 1. Verdict

| Question | Result |
|---|---|
| Songs scored | **279 of 279** for `centre` and `spleeter` (0 not scored, no worker error, no undefined VLI or ΔL); 60 of 60 for the upper references `htdemucs` and `umxhq`. |
| SP-K1 F (1): VLI-L of `spleeter` better than the baseline `centre` (paired, margin 0, one-sided 95 % bound < 0 dB; rule 5) | **Holds.** Paired mean difference −6.24 dB [−7.74, −4.55], one-sided upper bound **−4.84 dB**; `spleeter` better on 263 of 279 songs; median difference −8.27 dB. |
| SP-K1 F (2): median ΔL of `spleeter` ≥ −3 dB (rule 6) | **Holds.** Median ΔL −0.38 dB (mean −0.52 dB [−0.58, −0.46]); 1 of 279 songs below −3 dB (min −3.26 dB). `centre` for reference: median −7.85 dB, 270 of 279 songs below −3 dB. |
| SP-K1 F (3): downstream SP-K2..K4 with this stem | **Not judged** (§4). |
| Recomputability | The judged statistic is recomputed from the stored rows with `st1.py judge` and, independently, from the stored stems with `st1.py recompute`: maximum deviation of the recomputed VLI from the stored `vli_db` 0.0 dB for all four methods; VLI-L means and ΔL counts equal. |
| ML-C11 L2 | **No credit claimed.** SP-K1 (a) criterion and F components (1), (2) hold on full DS-DEV; open: downstream F (component (3), ML-C11 L2 joint evidence with ML-C12/C13), admission of the Spleeter weights (GOV-RV1, §6), the selection ADR (DR-AD05), the ML-D12 ordering decision. |
| ST1 selection proposal | `spleeter` 2stems, provisional (§5). Not an ADR. |

## 2. Method

As the pre-registered rules: all 279 DS-DEV songs of split v2 in the seeded order, batches of 3 under the RC-SIM host lock; VLI-L = VLI − ΔL per song from the vectorised equivalent in `st1.py` of `usn.metrics` version 3 (the harness check of WP-M2-29); song-level bootstrap with 2000 resamples. `usn-work` headroom before the first song: 1044 GB free, 25 GB requested, 20 GB reserve (R-24). `htdemucs` and `umxhq` stems come from `st1-l1-dev60` (same weights; `models.yaml` verified) and are rescored on the 60 songs of the L1 sample; they enter no rule.

## 3. SP-K1 (a) version 3 results (dB; n = songs scored)

| Method | n | VLI-L mean [95 % CI] | VLI-L median | ΔL mean [95 % CI] | ΔL median | songs ΔL < −3 dB |
|---|---|---|---|---|---|---|
| centre (baseline) | 279 | −4.40 [−6.13, −3.03] | −1.82 | −10.07 [−11.35, −8.98] | −7.85 | 270 |
| spleeter (candidate) | 279 | −10.64 [−11.14, −10.14] | −10.53 | −0.52 [−0.58, −0.46] | −0.38 | 1 |
| htdemucs (eval-only, upper reference) | 60 | −10.90 [−11.81, −9.98] | −10.98 | −0.58 [−0.75, −0.44] | −0.38 | 1 |
| umxhq (eval-only, upper reference) | 60 | −13.01 [−14.24, −11.78] | −12.83 | −0.75 [−0.96, −0.59] | −0.52 | 1 |

Paired against `centre` (VLI-L, negative = better; songs on which the method is scored for both):

| Method | n | mean difference [95 % CI] | median | one-sided 95 % upper bound | better on |
|---|---|---|---|---|---|
| spleeter | 279 | −6.24 [−7.74, −4.55] | −8.27 | −4.84 | 263 |
| htdemucs (60-song sample) | 60 | −5.84 [−9.27, −1.50] | −9.13 | −2.39 | 55 |
| umxhq (60-song sample) | 60 | −7.96 [−11.60, −3.41] | −10.89 | −4.37 | 55 |

Reading: the full-population mean of `centre` is dominated by a few near-silent outputs (min VLI-L −105.8 dB); the median (−1.82 dB) shows that for a typical song the baseline separates better than its mean suggests, but `spleeter` still wins on 94 % of songs. The upper references do not beat `spleeter` by more than the sample CIs resolve; they are eval-only (ADR-0023) and decide nothing.

### 3.1 Spread per KPI-G16 stratum (reported, not judged)

Mean paired VLI-L difference (`spleeter` − `centre`), median ΔL of `spleeter`, songs where `spleeter` is better. Every cell has a negative mean difference; `spleeter` is better on at least 6 of 7 songs in every cell with n ≥ 7. Smallest effects: decade other (n = 7), genre other, language german.

| Stratum cell | n | mean diff. VLI-L | median ΔL (spleeter) | better on |
|---|---|---|---|---|
| decade = 1970 | 28 | -6.59 | -0.24 | 26 |
| decade = 1980 | 55 | -5.88 | -0.38 | 52 |
| decade = 1990 | 52 | -5.96 | -0.26 | 50 |
| decade = 2000 | 53 | -4.75 | -0.42 | 49 |
| decade = 2010 | 68 | -6.95 | -0.46 | 64 |
| decade = 2020 | 16 | -11.32 | -0.38 | 16 |
| decade = other | 7 | -2.48 | -0.39 | 6 |
| genre = other | 33 | -3.54 | -0.42 | 30 |
| genre = pop | 94 | -6.34 | -0.40 | 89 |
| genre = rock | 36 | -5.70 | -0.27 | 35 |
| genre = schlager | 12 | -4.63 | -0.39 | 11 |
| genre = unknown | 104 | -7.37 | -0.32 | 98 |
| language = english | 217 | -7.11 | -0.37 | 207 |
| language = german | 52 | -2.79 | -0.33 | 47 |
| language = other | 10 | -5.32 | -0.73 | 9 |
| rap = rap | 22 | -8.51 | -0.51 | 21 |
| rap = sung | 257 | -6.04 | -0.35 | 242 |
| register = high | 144 | -5.56 | -0.39 | 133 |
| register = low | 135 | -6.96 | -0.35 | 130 |
| tempo = t1 | 100 | -5.51 | -0.36 | 92 |
| tempo = t2 | 107 | -5.62 | -0.39 | 101 |
| tempo = t3 | 72 | -8.18 | -0.33 | 70 |
| vocal = other | 4 | -9.64 | -0.67 | 4 |
| vocal = solo | 275 | -6.19 | -0.38 | 259 |

## 4. Downstream SP-K2..K4 with the Spleeter stem (quoted, component (3) not judged)

Existing reports; none is a judged L2 value and none is re-measured here. F values from [metrics.md](../../strategy/metrics.md): SP-K2 RPA ≥ 0.90 (sung), SP-K3 p95 |e| ≤ 100 ms, SP-K4 syllable share ≥ 0.80 per prioritised language.

| KPI | value with the Spleeter stem | source | gap to F |
|---|---|---|---|
| SP-K2 match, `usn.contour` default at the time | 0.207 [0.179, 0.238] (base), 0.671 [0.638, 0.703] (voiced gate), n = 59 | [st2-l1](st2-l1.md) §3.1 | 0.69 and 0.23 below 0.90 (match share is not RPA: the F form is VM-08-bound and not computed here) |
| SP-K3 onset F, voiced variant | 0.358 [0.332, 0.383] | [st2-l1](st2-l1.md) §3.2 | F form is p95 |e|; not comparable, open |
| SP-K4 syllable share, CTC aligner on the Spleeter stem | en 0.831 [0.782, 0.868] (n = 47), de 0.923 [0.890, 0.950] (n = 47) | [st3a-l1](st3a-l1.md) | above F (0.80) by 0.031 (en) and 0.123 (de) on the L1-time definition; version 3 values are in [oq28-30-kpi-versions](oq28-30-kpi-versions.md) §4 |

The ST2 gap is large and not caused by the stem alone (iteration reports [st2-iter2](st2-iter2.md)); component (3) stays open and the downstream chain decides it with the later L2 runs of ML-C12/C13.

## 5. ST1 selection proposal `[PROPOSAL]`

Rule 9: F (1) and F (2) hold, so **Spleeter 2stems (v1.4.0, weights per models.yaml) is proposed as the ST1 candidate, provisional.** Baseline fallback: the SP-A1.3 `centre` stem (classical, admissible), as stated in [f3-shortlist](../../development/research/f3-shortlist.md) F3S-03 (stated gap: no quality-oriented model with clean weights and training data). The proposal becomes binding only with the open items:

1. Legal row accepted or rejected at GOV-RV1 (§6). Rejection means ST1 relies on the baseline until a per-checkpoint check (R-02) or ADR-0011.
2. Downstream F (component (3)) judged in the L2 runs of ML-C12/C13 with this stem.
3. The selection ADR (DR-AD05); no ADR is written here.

Not covered: SP-K1 (b) listening (VM-05), SP-K1 (c) SDR (DS-MT not admitted), Spleeter's 11 kHz band limit of the 2stems configuration, SP-K8/K9 (L4; no timing claim in this run), held-out confirmation (KPI-G40).

## 6. Admission checklist result for the Spleeter weights (proposed)

Register row: [third-party.md](../../legal/third-party.md). Proposed result, for the GOV-RV1 reviewer:

| Check | Result |
|---|---|
| Use | ST1 vocal separation, eval-only so far; product use would be inference on user songs, no distribution of the weights (downloaded into $USN_MODEL_DIR). |
| Terms read | Repository and release page of deezer/spleeter v1.4.0 (MIT); no separate weights licence is stated (read 2026-12-04; F3S-10 U2). Not re-read for this run; no new source. |
| Training data statement | None in the README; training data not itemised. Residual risk accepted or rejected by the reviewer; not an agent finding. |
| Proposed class | admissible-conditional (as F3S-03); product admission stays open. |

## 7. Not judged, residual risks

- DS-DEV is one owner's structurally screened corpus, English-heavy; the selection is a DS-DEV comparison of two methods (plus eval-only references): confirmation only on held-out data (KPI-G40), not run here.
- VLI-L sees leakage at the reference pitch's first 4 harmonics and the off-note level; it does not measure artefacts, unpitched vocals or accompaniment damage (no listening, no SDR).
- `.txt` timing errors put frames on accompaniment and compress differences (R-07).
- Per-song rows and stems are not committed (M1-R1); the aggregates in the JSON contain no ids or lyrics.

## 8. Reproduce

Commands: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-run-decision-rules-wp-m2-30-written-and-committed-before-any-l2-song-is-scored) (`l2`, `judge`, `recompute`). `judge` needs no environments; `recompute` needs the stored stems.
