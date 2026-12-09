---
id: st1-downstream-l2
evidence: ML-E2 (RC-DEV, DS-DEV prefix) — ML-C11 L2 component (3) and the ST1 selection (DR-AD05)
wp: WP-M2-42 (DR-M01 rest of M2-C14)
kpis: SP-K2, SP-K3, SP-K4 (metrics.md 0.13, versions 3/3/3; stamps in the JSON)
tool: experiments/DR-EX07-st1/downstream_l2.py (spike, ADR-0022) + product/prep (usn_prep worker functions) + usn.metrics, usn.stats
host: dev PC, host execution, CPU only, 2 threads per song, host lock per batch of 4 songs; no timing claim
stamps: split v2 (manifest sha256 2e906d39…); RC-DEV; run id st1-down-l2-dev275, run commit 68d1b5d, judge commit 0c7c557 (judge only, see §7); Spleeter ONNX sha256 5e37dba9…; order seed st1-l2-down:20261204, bootstrap seed 20261204
data: DS-DEV only (M1-R5), 232 of 275 single-voice songs (seeded prefix, §1); no DS-HO song (KPI-G40); corpus read-only through the owner wrapper
---

# ST1 downstream F and selection: SP-K2..K4 with the Spleeter and the centre stem (WP-M2-42)

Aggregates: [st1-downstream-l2.json](st1-downstream-l2.json). Per-song rows: `$USN_WORK_DIR/runs/st1-down-l2-dev275/rows.jsonl` (numbers only, no stems stored). Rules, committed before any song was scored: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-downstream-run-decision-rules-wp-m2-42-written-and-committed-before-any-song-is-scored) (rules 1..10). Components (1) and (2) of SP-K1 F: [st1-l2](st1-l2.md), not re-run.

## 1. Verdict

| Question | Result |
|---|---|
| Population (rule 1, 2) | DS-DEV 279 songs: 4 multi-voice songs excluded by rule, 275 single-voice songs eligible. **232 of 275 scored** (84 %, the first 232 of the pre-registered seeded order); 43 not run (the run was stopped by the harness background limit of the job, not by an error). Rule 2 applies: an unbiased prefix, **nothing here is judged as "full DS-DEV"**. 0 chain errors in either arm; 0 songs without a matched note. |
| Component (3), `spleeter` arm (rule 5) | **Not held.** SP-K2 match 0.702 (F ≥ 0.90): not held. SP-K3 median (i) 60.5 ms (F ≤ 36), (ii) 36.5 ms (F ≤ 25): not held. SP-K4 syllable share English 0.078 (n = 181), German 0.120 (n = 42) (F ≥ 0.80 each): not held. |
| ML-C11 L2 (rule 6) | **Rejected on this run** (component (3) not held). Components (1) and (2) hold ([st1-l2](st1-l2.md)); the weights are admitted (ADR-0033). Not credited. |
| ST1 selection (rule 7) | **`spleeter`** selected ([ADR-0035](../../decisions/0035-st1-selection.md)): components (1), (2) hold and the paired difference to `centre` is non-inferior on all three metrics; it is also superior on all three. |
| ML-C12, ML-C13 L2 | No credit claimed (rule 9). No held-out song used. |

## 2. Per arm (macro over scored songs, n = 232; 95 % song-bootstrap CI)

Same chain in both arms after the stem: `usn.contour` default, product pairing with the reference text (timing removed), assembly and KPI-16 re-import; measured on the exported `song.txt` (rule 3, 4).

| Metric | F | `spleeter` | `centre` |
|---|---|---|---|
| SP-K2 match | ≥ 0.90 | 0.702 [0.686, 0.717] | 0.236 [0.219, 0.253] |
| SP-K2 octave-error share (diagnostic) | — | 0.355 [0.311, 0.395] | 0.193 [0.177, 0.210] |
| SP-K3 (i) median over songs of median \|onset deviation\| | ≤ 36 ms | 60.5 ms | 5226 ms |
| SP-K3 (ii) median over songs of \|GAP error\| | ≤ 25 ms | 36.5 ms | 5226 ms |
| SP-K3 onset F ±50 ms (diagnostic) | — | 0.365 [0.351, 0.380] | 0.211 [0.200, 0.221] |
| SP-K4 syllable share, English (n = 181) | ≥ 0.80 | 0.078 [0.066, 0.091] | 0.018 [0.015, 0.021] |
| SP-K4 syllable share, German (n = 42) | ≥ 0.80 | 0.120 [0.088, 0.158] | 0.024 [0.016, 0.035] |
| SP-K4 syllable share, other languages (n = 9, not judged) | — | 0.107 [0.038, 0.187] | 0.016 [0.009, 0.028] |
| SP-K4 line share (±0.5 s, diagnostic) | — | 0.143 [0.125, 0.162] | 0.030 [0.026, 0.035] |

## 3. Paired difference `spleeter` − `centre` (232 songs scored for both; rule 7)

One-sided 95 % lower bound against the non-inferiority margin −0.02 (`usn.stats.paired`, 2000 resamples, seed 20261204).

| Metric | mean difference | median | one-sided lower bound | `spleeter` better on | non-inferior | superior |
|---|---|---|---|---|---|---|
| SP-K2 match | +0.466 | +0.471 | +0.449 | 231 | yes | yes |
| SP-K3 onset F | +0.155 | +0.151 | +0.144 | 220 | yes | yes |
| SP-K4 syllable share | +0.067 | +0.043 | +0.057 | 192 | yes | yes |

Spread (rule 8, reported, not judged), mean difference (songs where `spleeter` is better / n): SP-K2 English +0.468 (180/181), German +0.450 (42/42), other +0.491 (9/9); SP-K3 onset F English +0.147 (173/181), German +0.188 (40/42), other +0.151 (7/9); SP-K4 share English +0.059 (149/181), German +0.096 (36/42), other +0.090 (7/9).

## 4. Reading

- The stem matters a lot: with the `centre` stem the chain places almost nothing (median onset error 5.2 s), with Spleeter SP-K2 is 0.70 and the median onset error 60 ms. The selection is not close.
- The F gap is not caused by the stem. Spleeter already gives the best stem available here and the chain stays far from F on all three KPIs: SP-K2 0.20 below F, SP-K3 (i)/(ii) 1.7x/1.5x over the limit, SP-K4 about 0.7 below F. SP-K4 is far below the 0.83 / 0.92 of the CTC aligner on the same stem ([st3a-l1](st3a-l1.md), L1 definition): the product pairing (monotone DP on note order, ADR-0032) is the loss, as [MS3](wp-m2-34-ms3-lyrics.md) diagnosed. Contour (pYIN, 35 % octave errors) and pairing are shared by both arms and are not the object of this run.
- Values agree with the earlier small samples: MS2 SP-K2 0.6125 (12 songs), MS3 SP-K4 0.110 en / 0.086 de (10 songs each).

## 5. Not judged, residual risks

- Prefix: 232 of 275 eligible songs (43 songs of the seeded order not run). The lower bounds are far from the margins, but the figures are prefix estimates, not full-DS-DEV values.
- Spleeter 2stems band limit: the 2stems configuration reaches 11 kHz; no listening test (VM-05), no SDR (DS-MT not admitted); artefacts or accompaniment damage are not measured.
- DS-DEV is one owner's structurally screened corpus, English-heavy (181 of 232 songs); other languages n = 9, reported only. No held-out confirmation (KPI-G40).
- Known-lyrics condition (reference text without timing), not plain-text or recognised lyrics (ST3-R, OQ-13); reference notes and timing come from community `.txt` files with their own errors (R-07).
- Nothing here measures preparation time or resources (no SP-K8/K9 claim).

## 6. Reproduce

Commands: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-downstream-run-decision-rules-wp-m2-42-written-and-committed-before-any-song-is-scored) (`run` resumable, `judge` from the stored rows, deterministic: two runs byte-identical). The remaining 43 songs run with the same `run` command on the same run id.

## 7. Provenance

Run commit 68d1b5d (harness and rules). The `judge` of that commit failed on its first call (a stamp key and a missing language field of the arm rows; no value had been written); commit 0c7c557 fixes both and buckets the languages into English, German, other as rule 5 and 8 state. No arm, limit, margin, seed, order or statistic changed. The run was done in three resumptions (a stopped batch was re-run from the unwritten rows).
