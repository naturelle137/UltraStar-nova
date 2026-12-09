---
id: st1-downstream-l2
evidence: ML-E2 (RC-DEV, DS-DEV) — ML-C11 L2 component (3) and the ST1 selection (DR-AD05)
wp: WP-M2-42 (DR-M01 rest of M2-C14)
kpis: SP-K2, SP-K3, SP-K4 (metrics.md 0.13, versions 3/3/3; stamps in the JSON)
tool: experiments/DR-EX07-st1/downstream_l2.py (spike, ADR-0022) + product/prep (usn_prep worker functions) + usn.metrics, usn.stats
host: dev PC, host execution, CPU only, 2 threads per song, host lock per batch of 4 songs; no timing claim
stamps: split v2 (manifest sha256 2e906d39…); RC-DEV; run id st1-down-l2-dev275, run commit 68d1b5d, judge commit bfe0a94 (judge only, see §7); Spleeter ONNX sha256 5e37dba9…; order seed st1-l2-down:20261204, bootstrap seed 20261204
data: DS-DEV only (M1-R5), all 275 single-voice songs (complete, §1); no DS-HO song (KPI-G40); corpus read-only through the owner wrapper
---

# ST1 downstream F and selection: SP-K2..K4 with the Spleeter and the centre stem (WP-M2-42)

Aggregates: [st1-downstream-l2.json](st1-downstream-l2.json). Per-song rows: `$USN_WORK_DIR/runs/st1-down-l2-dev275/rows.jsonl` (numbers only, no stems stored). Rules, committed before any song was scored: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-downstream-run-decision-rules-wp-m2-42-written-and-committed-before-any-song-is-scored) (rules 1..10). Components (1) and (2) of SP-K1 F: [st1-l2](st1-l2.md), not re-run.

## 1. Verdict

| Question | Result |
|---|---|
| Population (rule 1, 2) | DS-DEV 279 songs: 4 multi-voice songs excluded by rule, 275 single-voice songs eligible. **All 275 scored** (complete run, `population.complete` true); 0 chain errors in either arm; 0 songs without a matched note. |
| Component (3), `spleeter` arm (rule 5) | **Not held.** SP-K2 match 0.702 (F ≥ 0.90): not held. SP-K3 median (i) 61.1 ms (F ≤ 36), (ii) 37.3 ms (F ≤ 25): not held. SP-K4 syllable share English 0.082 (n = 216), German 0.117 (n = 50) (F ≥ 0.80 each): not held. |
| ML-C11 L2 (rule 6) | **Rejected on this run** (component (3) not held, full DS-DEV). Components (1) and (2) hold ([st1-l2](st1-l2.md)); the weights are admitted (ADR-0033). Not credited. |
| ST1 selection (rule 7) | **`spleeter`** selected ([ADR-0035](../../decisions/0035-st1-selection.md)): components (1), (2) hold and the paired difference to `centre` is non-inferior on all three metrics; it is also superior on all three. |
| ML-C12, ML-C13 L2 | No credit claimed (rule 9). No held-out song used. |

## 2. Per arm (macro over scored songs, n = 275; 95 % song-bootstrap CI)

Same chain in both arms after the stem: `usn.contour` default, product pairing with the reference text (timing removed), assembly and KPI-16 re-import; measured on the exported `song.txt` (rule 3, 4).

| Metric | F | `spleeter` | `centre` |
|---|---|---|---|
| SP-K2 match | ≥ 0.90 | 0.702 [0.687, 0.716] | 0.236 [0.221, 0.251] |
| SP-K2 octave-error share (diagnostic) | — | 0.348 | 0.191 |
| SP-K3 (i) median over songs of median \|onset deviation\| | ≤ 36 ms | 61.1 ms | 4666 ms |
| SP-K3 (ii) median over songs of \|GAP error\| | ≤ 25 ms | 37.3 ms | 4666 ms |
| SP-K3 onset F ±50 ms (diagnostic) | — | 0.361 [0.349, 0.374] | 0.211 [0.201, 0.220] |
| SP-K4 syllable share, English (n = 216) | ≥ 0.80 | 0.082 [0.070, 0.094] | 0.018 [0.015, 0.021] |
| SP-K4 syllable share, German (n = 50) | ≥ 0.80 | 0.117 [0.086, 0.149] | 0.026 [0.018, 0.036] |
| SP-K4 syllable share, other languages (n = 9, not judged) | — | 0.107 [0.038, 0.187] | 0.016 [0.009, 0.028] |
| SP-K4 line share (±0.5 s, diagnostic) | — | 0.147 [0.129, 0.164] | 0.031 [0.027, 0.036] |

## 3. Paired difference `spleeter` − `centre` (275 songs scored for both; rule 7)

One-sided 95 % lower bound against the non-inferiority margin −0.02 (`usn.stats.paired`, 2000 resamples, seed 20261204).

| Metric | mean difference | median | one-sided lower bound | `spleeter` better on | non-inferior | superior |
|---|---|---|---|---|---|---|
| SP-K2 match | +0.466 | +0.471 | +0.452 | 274 | yes | yes |
| SP-K3 onset F | +0.150 | +0.143 | +0.141 | 263 | yes | yes |
| SP-K4 syllable share | +0.069 | +0.041 | +0.060 | 230 | yes | yes |

Spread (rule 8, reported, not judged), mean difference (songs where `spleeter` is better / n): SP-K2 English +0.468 (215/216), German +0.452 (50/50), other +0.491 (9/9); SP-K3 onset F English +0.143 (208/216), German +0.181 (48/50), other +0.151 (7/9); SP-K4 share English +0.064 (182/216), German +0.091 (41/50), other +0.090 (7/9).

## 4. Reading

- The stem matters a lot: with the `centre` stem the chain places almost nothing (median onset error 4.7 s), with Spleeter SP-K2 is 0.70 and the median onset error 61 ms. The selection is not close.
- The F gap is not caused by the stem. Spleeter already gives the best stem available here and the chain stays far from F on all three KPIs: SP-K2 0.20 below F, SP-K3 (i)/(ii) 1.7x/1.5x over the limit, SP-K4 about 0.7 below F. SP-K4 is far below the 0.83 / 0.92 of the CTC aligner on the same stem ([st3a-l1](st3a-l1.md), L1 definition): the product pairing (monotone DP on note order, ADR-0032) is the loss, as [MS3](wp-m2-34-ms3-lyrics.md) diagnosed. Contour (pYIN, 35 % octave errors) and pairing are shared by both arms and are not the object of this run.
- Values agree with the earlier small samples: MS2 SP-K2 0.6125 (12 songs), MS3 SP-K4 0.110 en / 0.086 de (10 songs each).

## 5. Not judged, residual risks

- Full DS-DEV (275 of 275 eligible songs); the lower bounds are far from the margins.
- Spleeter 2stems band limit: the 2stems configuration reaches 11 kHz; no listening test (VM-05), no SDR (DS-MT not admitted); artefacts or accompaniment damage are not measured.
- DS-DEV is one owner's structurally screened corpus, English-heavy (216 of 275 songs); other languages n = 9, reported only. No held-out confirmation (KPI-G40).
- Known-lyrics condition (reference text without timing), not plain-text or recognised lyrics (ST3-R, OQ-13); reference notes and timing come from community `.txt` files with their own errors (R-07).
- Nothing here measures preparation time or resources (no SP-K8/K9 claim).

## 6. Reproduce

Commands: [experiment README](../../../experiments/DR-EX07-st1/README.md#l2-downstream-run-decision-rules-wp-m2-42-written-and-committed-before-any-song-is-scored) (`run` resumable, `judge` from the stored rows, deterministic: two runs byte-identical).

## 7. Provenance

Run commit 68d1b5d (harness and rules). The `judge` of that commit failed on its first call (a stamp key and a missing language field of the arm rows; no value had been written); commit 0c7c557 fixes both and buckets the languages into English, German, other as rule 5 and 8 state. No arm, limit, margin, seed, order or statistic changed. 
Final `judge` at commit bfe0a94 (harness code of `downstream_l2.py` and `product/prep` unchanged since 0c7c557). The run was done in resumptions (a stopped batch was re-run from the unwritten rows).
