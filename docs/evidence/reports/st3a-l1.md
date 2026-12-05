---
id: st3a-l1
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV) + indicative ML-E4 (RC-SIM LC-0, alignment step)
wp: WP-M1-50 (DR-N15, DR-EX09 L1 part)
kpis: SP-K4 v2 (metrics.md 0.11); computed as v1 at run time (metrics.md 0.9), v2 leaves computation and F/Q values unchanged; no threshold judged
tool: experiments/DR-EX09-st3a (spike, ADR-0022) + usn.metrics, usn.corpus, usn.gt, usn.contour, usn.align
host: dev PC (i9-10900K, 20 CPUs, kernel 7.3.5), host execution (M1-R2), CPU only (accuracy run on a shared, heavily loaded host); tools CPython 3.13, aligner environment CPython 3.11, Spleeter environment CPython 3.10
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV and RC-SIM rc-sim/0.1.2-uncalibrated LC-0; run commits 544d65c (rows 1–47) and d08e0d4 (rows 48–95, differs only in the MMS_FA cut of §2), on the merged branch rebased as b16f307 and d63a456; models and versions experiments/DR-EX09-st3a/models.yaml and requirements-ctc.txt, DR-EX07-st1/models.yaml (Spleeter); bootstrap seed 20261204; product commit n/a
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX09 L1: ST3-A known-lyrics alignment on L1 stems (WP-M1-50)

Aggregates: [st3a-l1.json](st3a-l1.json). Per-song rows (onset times, no text) and new stems: `$USN_WORK_DIR/runs/st3a-l1/`; RC-SIM records: `$USN_WORK_DIR/runs/st3a-rcsim-*` and `st3a-rcsim-attempts.jsonl`; WP-M1-47 stems: `$USN_WORK_DIR/runs/st1-l1-dev60/`. Run 2026-12-05. Rules committed before any song was scored: [experiment README](../../../experiments/DR-EX09-st3a/README.md#decision-rules).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C13 L1 | **Proposed: met** `[PROPOSAL]`. Known `.txt` lyrics (timing stripped) were aligned end to end on 95 songs with 0 failures; SP-K4 first values per language below. No threshold applies at L1. Credit applies with the merge (GOV-V2). |
| Hypothesis (rule 2) | **Supported for en and de.** CTC aligner minus training-free baseline, Spleeter stem, syllable share: en +0.816 (one-sided 95 % lower bound 0.777, better on 47 of 47), de +0.912 (0.884, 47 of 47). |
| Candidate for the next level | CTC forced alignment of the whole text with the language's wav2vec2 model on the Spleeter vocal stem `[PROPOSAL]`. Admissible-conditional, **not admitted to the product** (§6). |
| Other languages | No admitted model: line-level fallback SP-F7 (rule 4). Only 1 of the 9 songs was scored (§2). |
| Completeness | 95 of 106 selected songs scored; 11 missing (§2). |

## 2. Method and deviations

- Method, sample definition and diagnostics: [experiment README](../../../experiments/DR-EX09-st3a/README.md#method).
- Scored: en 47 (the English single-voice songs of the WP-M1-47 draw; DS-DEV has 216), de 47 of 50, other 1 of 9.
- **Missing 11** (de 3, Spanish 2, Italian 1, French 1, Swedish 1, mixed-label 3): the last background run reached the 2 h command limit of the job harness and was not restarted. They are the tail of the pre-registered run order (id = content hash inside each group), so the German values are not selected by result. Their stems exist.
- **`MMS_FA` cut** (eval-only diagnostic): not run on German songs outside the WP-M1-47 draw, for compute time; de n = 11.
- `mask` and mix controls: WP-M1-47 draw only (en 47, de 11), as pre-registered.
- GPU: a bulk run on the dev PC's AMD GPU was tried and dropped after `amdgpu` page faults and hangs; no counted value comes from it.
- Shortlist ranks not run: WhisperX code (its ASR segmentation is unnecessary with known text; only its aligner model class is used), aeneas (F3S-05 rank 2), NeMo (unverified, rank 3).
- Note-informed placement SP-A3.4 on ST2 notes: **not measured**. DR-EX09 asks for it once EX08 exists; the [st2-l1](st2-l1.md) notes did not exist at run time (follow-up §8). The training-free baseline places syllables on its own pYIN notes.

## 3. SP-K4 per language (DS-DEV, RC-DEV; mean over songs [95 % CI], song-level bootstrap)

Languages in corpus-share order (DS-DEV: 279 songs, of them 275 single-voice: en 216, de 50, other 9).

| Language | n | source / method | syllable share (±0.3 s) | median | line share (±0.5 s) | text syllables only (diag.) |
|---|---|---|---|---|---|---|
| en | 47 | **Spleeter, CTC en** | **0.831 [0.782, 0.868]** | 0.851 | 0.845 [0.813, 0.876] | 0.851 |
| en | 47 | `mask`, CTC en | 0.578 [0.503, 0.650] | 0.682 | 0.582 [0.507, 0.654] | 0.594 |
| en | 47 | mix, CTC en | 0.486 [0.405, 0.563] | 0.570 | 0.490 [0.409, 0.568] | 0.502 |
| en | 47 | Spleeter, `MMS_FA` (eval-only) | 0.696 [0.643, 0.745] | 0.716 | 0.696 [0.653, 0.738] | 0.714 |
| en | 47 | Spleeter, training-free baseline | 0.015 [0.009, 0.022] | 0.008 | 0.038 [0.026, 0.051] | 0.014 |
| de | 47 | **Spleeter, CTC de** | **0.923 [0.890, 0.950]** | 0.962 | 0.914 [0.878, 0.944] | 0.928 |
| de | 11 | Spleeter, CTC de (WP-M1-47 draw) | 0.964 [0.949, 0.979] | 0.972 | 0.957 [0.933, 0.979] | 0.968 |
| de | 11 | `mask`, CTC de | 0.921 [0.875, 0.960] | 0.943 | 0.904 [0.848, 0.950] | 0.923 |
| de | 11 | mix, CTC de | 0.934 [0.896, 0.966] | 0.953 | 0.926 [0.874, 0.968] | 0.937 |
| de | 11 | Spleeter, `MMS_FA` (eval-only) | 0.841 [0.742, 0.921] | 0.896 | 0.848 [0.750, 0.926] | 0.844 |
| de | 47 | Spleeter, training-free baseline | 0.011 [0.008, 0.016] | 0.007 | 0.028 [0.019, 0.040] | 0.011 |
| other | 1 | Spleeter, `MMS_FA` (eval-only) | 0.801 (n = 1) | — | 0.857 | 0.803 |
| other | 1 | Spleeter, training-free baseline | 0.000 (n = 1) | — | 0.000 | 0.000 |

`mask` and mix with the training-free baseline: syllable share ≤ 0.001 (en, de); full values in the JSON. "other" is below the 10 songs of SP-K4.

### 3.1 Paired differences, syllable share (candidate − reference)

| Pair | en (n = 47): mean [95 % CI] | de: mean [95 % CI] (n) |
|---|---|---|
| CTC Spleeter − baseline Spleeter | +0.816 [0.769, 0.854] | +0.912 [0.878, 0.938] (47) |
| CTC Spleeter − CTC `mask` | +0.253 [0.192, 0.321] | +0.043 [0.011, 0.078] (11) |
| CTC Spleeter − CTC mix | +0.344 [0.272, 0.419] | +0.030 [0.008, 0.056] (11) |
| CTC `mask` − CTC mix | +0.092 [0.054, 0.131] | −0.014 [−0.029, 0.003] (11) |
| `MMS_FA` − CTC (Spleeter) | −0.135 [−0.180, −0.091] | −0.123 [−0.214, −0.054] (11) |

### 3.2 Distribution and errors (CTC on Spleeter; text syllables for the error columns)

| Language | songs ≥ 0.80 | songs < 0.2 | p10 / p25 / p75 / p90 of syllable share | median signed / absolute onset error, median over songs (ms) | with oracle per-song offset (diag.) |
|---|---|---|---|---|---|
| en | 33 of 47 | 1 | 0.730 / 0.786 / 0.910 / 0.970 | −8 / 67 | 0.852 |
| de | 43 of 47 | 0 | 0.807 / 0.901 / 0.986 / 0.997 | −12 / 51 | 0.923 |

- A constant offset per song explains little on average (oracle diagnostic +0.021 en, ±0.000 de). The one en song below 0.2 (0.03) reaches 0.81 with its offset removed (median signed error 0.45 s): a global timing offset, either in the `.txt` or in the alignment.
- Syllables without any vocabulary character (almost all UltraStar continuation notes `~`; 6.5 % of reference entries en, 1.7 % de) are placed by rule: hit share 0.51 (en) / 0.58 (de) against 0.86 / 0.94 for text syllables (pooled). OQ-30.

### 3.3 Strata (CTC on Spleeter, mean syllable share; small cells, no judgement)

| Stratum | en: n, mean | de: n, mean |
|---|---|---|
| sung / rap | 42, 0.833 / 5, 0.811 | 42, 0.931 / 5, 0.853 |
| register high / low | 23, 0.809 / 24, 0.852 | 27, 0.942 / 20, 0.897 |
| tempo t1 / t2 / t3 | 18, 0.818 / 18, 0.841 / 11, 0.835 | 14, 0.909 / 22, 0.920 / 11, 0.947 |
| decade 1970 / 1980 / 1990 | 5, 0.700 / 9, 0.855 / 9, 0.794 | 6, 0.974 / 11, 0.866 / 6, 0.963 |
| decade 2000 / 2010 / 2020 / other | 8, 0.841 / 11, 0.870 / 3, 0.848 / 2, 0.930 | 8, 0.948 / 15, 0.917 / 1, 0.901 / — |

## 4. Reading against SP-K4 (no judgement at L1)

- The F and Q values are in [metrics.md](../../strategy/metrics.md) §SP-K4. Point estimates on the candidate: both prioritised languages are above F; en by a small margin (the one-sided 95 % lower bound 0.793 is below it), and only de exceeds the Q syllable value; neither reaches the Q line share. ML-C13 L2 is judged later, on full DS-DEV.
- The ±0.3 s syllable tolerance matches published lyrics-alignment practice at **word** level: percentage of correct onsets with a 0.3 s window ([Huang, Benetos, Ewert 2022, §4.3](https://arxiv.org/abs/2202.01646), reporting 0.87–0.94 on the Jamendo and Mauch sets for singing-trained models). Different unit, data and training; not comparable with the table above. This is input for the open "verify" mark in the SP-K4 basis.
- VM-08 cannot derive an SP-K4 value ([vm-08-sensitivity-v1](vm-08-sensitivity-v1.md) §5).

## 5. Resource profile

Indicative SP-K8-style values for the **alignment step only**: RC-SIM rc-sim/0.1.2-uncalibrated, LC-0 (4 CPUs). One run per song: aligner process on an existing Spleeter stem; wall time = RC-SIM run (scope start, model load, decode, emissions, forced alignment). Separation cost comes on top ([st1-l1](st1-l1.md) §4). Songs at duration Q1 / median / Q3 of each language group.

| Model | valid runs | audio (s) | wall (s) | wall / audio | memory.peak, max (GiB) | OOM |
|---|---|---|---|---|---|---|
| CTC en (base) | 3 of 3 | 201 / 233 / 265 | 32.4 / 39.2 / 41.8 | 0.16–0.17 | 1.95 | 0 |
| CTC de (XLSR-53 large) | 2 of 3 | 197 / 221 | 72.2 / 81.1 | 0.37 | 2.09 | 0 |

One en attempt was invalid (host non-scope use 10.27 %) and repeated. The third de run and `MMS_FA` (eval-only) were not obtained: the host and the measurement lock were held by parallel jobs. Limits: n ≤ 3, one repetition, RC-SIM uncalibrated (R-19, R-20; KPI-G33: no strategic redirect), CPU share and LC-2/MD2 not measured, no SP-K8 judgement. No ADR-0013 resource stop. Wall times of the bulk run were taken on a loaded host and are not performance values.

## 6. Licences and admission

Register rows: [third-party.md](../../legal/third-party.md). All three weights are eval-only today.

| Model | Open point before product use |
|---|---|
| en `wav2vec2-base-960h` | Apache-2.0 weights; trained on LibriSpeech (CC BY 4.0, [openslr.org/12](https://www.openslr.org/12)). Needs the admission decision (GOV-DR11). |
| de `wav2vec2-large-xlsr-53-german` | Apache-2.0 card; the base XLSR-53 was pre-trained on Multilingual LibriSpeech, CommonVoice **and IARPA BABEL** ([Conneau et al., arXiv 2006.13979](https://arxiv.org/abs/2006.13979), §3), BABEL being listed in the LDC catalogue. Its terms were not read; GOV-RV1 / admission must decide. |
| `MMS_FA` | CC BY-NC 4.0 ([torchaudio](https://docs.pytorch.org/audio/stable/generated/torchaudio.pipelines.MMS_FA.html)): never product. It is also worse here than the admissible-conditional models. |

## 7. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus; the English values rest on 47 of 216 DS-DEV songs. Duets are excluded.
- **Optimistic against user-supplied lyrics (SP-F6):** the `.txt` token stream already carries the author's syllable split, line breaks and continuation notes. Plain text needs `usn.syllabify` and has no `~`; not measured.
- Reference onsets are the community `.txt` timing (beat-quantised, author conventions), not annotated acoustic onsets.
- Overlap between corpus songs and the models' training data is not checked; the speech models were not trained on singing by their cards.
- Five method/source combinations compared on DS-DEV: selection bias; only a held-out run confirms (KPI-G40).
- Whole-song CTC assumes the text matches what is sung; missing or extra text (other song version) was not tested.

## 8. Recommendations `[PROPOSAL]`

1. cto credits ML-C13 L1 with this report.
2. ML-C13 L2 (DR-M03): full DS-DEV (en 216), the 11 missing songs, a resource profile with enough songs for SP-K8 including LC-2/MD2, and a plain-lyrics variant with `usn.syllabify`.
3. Keep the Spleeter stem as ST3-A input: on English it beats `mask` and the mix by a wide margin.
4. English has the thinner margin: at L2 compare a larger or singing-adapted admissible English acoustic model, and measure note-informed placement and a global-offset check (SP-A3.4) on the ST2 notes of [st2-l1](st2-l1.md).
5. Decide OQ-30 before the L2 judgement; settle the BABEL terms question before admitting the German model.
6. Other languages stay line-level (SP-F7) until an admissible model per language exists; measure them with n ≥ 10 before judging.

## 9. Reproduce

Commands: [experiment README](../../../experiments/DR-EX09-st3a/README.md#reproduce-host-not-usn-dev-adr-0021). No weights, audio, lyrics or per-song rows are committed.
