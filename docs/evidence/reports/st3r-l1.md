---
id: st3r-l1
evidence: ML-E2 (DS-DEV sample, RC-DEV) + indicative ML-E4 (RC-SIM LC-0, recognition step)
wp: WP-M2-22 (DR-M04, DR-EX10 L1 part)
kpis: SP-K5 v1 (metrics.md 0.12); no threshold judged
tool: experiments/DR-EX10-st3r (spike, ADR-0022) + usn.metrics (sp_k5, macro), usn.gt, usn.corpus
host: dev PC (i9-10900K, 20 CPUs, kernel 7.3.5), host execution (M1-R2), CPU only, 4 threads per process (accuracy run on a shared host); tools CPython 3.13, ASR environment CPython 3.11
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV and RC-SIM rc-sim/0.2-uncalibrated LC-0; run commit e8dc434 (harness; rules committed before any song was scored at 9cd8d77), report aggregation at the merge commit of this PR; models and versions experiments/DR-EX10-st3r/models.yaml and requirements-asr.txt, Spleeter stems experiments/DR-EX07-st1/models.yaml; bootstrap seed 20261205; product commit n/a
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX10 L1: ST3-R lyrics recognition on L1 stems (WP-M2-22)

Aggregates: [st3r-l1.json](st3r-l1.json). Recognised words (lyrics), per-song rows: `$USN_WORK_DIR/runs/st3r-l1/`; RC-SIM records: `$USN_WORK_DIR/runs/st3r-rcsim-*` and `st3r-rcsim-attempts.jsonl`; stems: `$USN_WORK_DIR/runs/st1-l1-dev60/` and `st3a-l1/`. Run 2026-12-05/06, continued 2026-12-06. Rules committed before any song was scored: [experiment README](../../../experiments/DR-EX10-st3r/README.md#reading-rules).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C14 L1 | **Proposed: met** `[PROPOSAL]`. Rule 4: all nine pre-registered methods returned a hypothesis for every song of their sample (0 failures) and SP-K5 is reported for English and German (§3). RC-SIM values: §5. No threshold applies at L1; credit applies with the merge (GOV-V2). |
| Hypothesis (README) | **Supported**: every candidate produced text with measurable SP-K5 (§3); the RC-SIM peaks of §5 are far below `MemoryMax` 12 GiB. |
| Rule 3 (lowest mean WER, admissible-conditional ranks 1 and 2) | en: `fw-small` (Whisper small, faster-whisper int8) 0.428 [0.382, 0.474]. de (50 songs): `fw-small-vad` 0.465 [0.403, 0.529], not distinguishable from `fw-small` 0.477 (paired −0.011 [−0.094, 0.045]). de draw (11): `wcpp-small` 0.374 against `fw-small` 0.377 (paired −0.003 [−0.056, 0.052]). Nothing is adopted. |
| Accuracy level | Weak to moderate on singing, as expected for speech models without singing training. Model size dominates: tiny → base → small lowers mean WER by about 0.12–0.13 per step in English (§3.1). Whether any candidate is good enough is not judged; the SP-K5 F and Q anchors need the SP-K4 comparison and OQ-13. |
| Hallucination | Present on non-vocal passages for all Whisper methods without the voice-activity filter (2–6 % of the words); the Silero filter removes all "quiet" words (stem 30 dB down) but costs English WER (§4). |
| Completeness | **Full** for the pre-registered sample (97 songs for the faster-whisper and Vosk methods, the 58-song draw for whisper.cpp). RC-SIM cells: §5. |

## 2. Method and deviations

- Method, sample, candidates and reading rules: [experiment README](../../../experiments/DR-EX10-st3r/README.md). Sample: 97 single-voice DS-DEV songs on their Spleeter vocal stems (6.2 h of audio): English 47 (WP-M1-47 draw), German 50 (11 of the draw, 39 further with WP-M1-50 stems). whisper.cpp ran on the draw only (47 en, 11 de).
- **Run history.** The first background run was cut at the 2 h limit of the job harness (host-lock waits) after `fw-tiny` (97) and 31 songs of `fw-base`; the continuation job resumed the same command (`st3r.py run st3r-l1`, resumable by song) and completed all other methods. The run was restarted several times (session restarts); every restart resumed from the stored per-song results, so no song was scored twice. Rules, order and settings are unchanged.
- **RC-SIM** (README rule 6): see §5 for valid runs and cells not obtained.
- Aggregation in `st3r.py report` uses `usn.metrics.macro` (mean, median, bootstrap CI over songs) and `usn.metrics.sp_k5_song` per song; no rule or setting was changed after the first song was scored.
- Language was given to the recogniser from the manifest; automatic language detection is not measured (README). Duets, other languages and held-out songs are not used.

## 3. SP-K5 per language (DS-DEV, RC-DEV; mean WER / CER over songs [95 % CI], bootstrap)

Normalisation of `usn.metrics.normalise_text`. WER above 1 is possible (insertions). Rank: faster-whisper = 1, whisper.cpp = 2, Vosk = 3 (unverified).

| Method | en WER (n = 47) | en CER | de WER (n = 50) | de CER | de draw WER (n = 11) |
|---|---|---|---|---|---|
| `fw-tiny` | 0.678 [0.616, 0.740] | 0.501 [0.447, 0.559] | 0.736 [0.674, 0.799] | 0.494 [0.434, 0.557] | 0.693 [0.593, 0.775] |
| `fw-base` | 0.554 [0.502, 0.604] | 0.396 [0.353, 0.438] | 0.648 [0.569, 0.730] | 0.414 [0.346, 0.488] | 0.554 [0.461, 0.653] |
| `fw-small` | **0.428** [0.382, 0.474] | **0.313** [0.275, 0.353] | 0.477 [0.386, 0.600] | **0.292** [0.223, 0.385] | 0.377 [0.301, 0.459] |
| `fw-base-vad` | 0.637 [0.580, 0.691] | 0.525 [0.470, 0.579] | 0.638 [0.569, 0.713] | 0.427 [0.365, 0.493] | 0.552 [0.450, 0.656] |
| `fw-small-vad` | 0.549 [0.490, 0.607] | 0.463 [0.403, 0.524] | **0.465** [0.403, 0.529] | 0.314 [0.259, 0.367] | 0.395 [0.312, 0.484] |
| `wcpp-tiny` | 0.756 [0.679, 0.845] | 0.575 [0.506, 0.648] | — | — | 0.804 [0.658, 0.933] |
| `wcpp-base` | 0.729 [0.631, 0.830] | 0.550 [0.471, 0.631] | — | — | 0.587 [0.467, 0.710] |
| `wcpp-small` | 0.524 [0.422, 0.657] | 0.363 [0.293, 0.445] | — | — | **0.374** [0.291, 0.490] |
| `vosk-small` | 0.819 [0.790, 0.846] | 0.612 [0.582, 0.641] | 0.782 [0.735, 0.824] | 0.549 [0.500, 0.596] | 0.788 [0.679, 0.875] |

Median WER (en / de): `fw-small` 0.442 / 0.413, `fw-base` 0.603 / 0.638, `fw-tiny` 0.682 / 0.746, `vosk-small` 0.850 / 0.817. Hypothesis-to-reference word ratio: 0.87–0.92 for the faster-whisper methods without filter, 0.62–0.65 (en) and 0.81–0.83 (de) with filter, 0.64 / 0.68 for Vosk, 1.09 (en) for `wcpp-small` (insertions). Pooled (word-weighted) WER is within 0.03 of the mean WER for every method. No method returned an empty hypothesis for a song.

Rule 3 (§1) names `fw-small` for English and, for German, `fw-small-vad` by a margin inside the interval; the German 50-song figure has a wide interval (0.39–0.60 for `fw-small`) because a few songs are far worse than the rest (Spleeter stem quality and sung-versus-written text differ by song). Sample sizes below 10 are not judged; German is 50 songs (39 of them an extension of the draw), so it is reported and not generalised.

### 3.1 Paired difference, WER (candidate − reference, same songs; negative = candidate better)

| Pair | en (n = 47) | de (n = 50) | de draw (n = 11) |
|---|---|---|---|
| `fw-base` − `fw-tiny` | −0.124 [−0.164, −0.093] (44 better) | −0.088 [−0.142, −0.035] (38) | — |
| `fw-small` − `fw-base` | −0.126 [−0.154, −0.100] (43) | −0.172 [−0.234, −0.105] (48) | — |
| `-vad` − same size, base | +0.083 [0.042, 0.129] (15) | −0.010 [−0.065, 0.043] (26) | — |
| `-vad` − same size, small | +0.121 [0.072, 0.173] (13) | −0.011 [−0.094, 0.045] (23) | — |
| `vosk-small` − `fw-small` | +0.391 [0.356, 0.426] (0) | +0.306 [0.203, 0.377] (1) | — |
| `wcpp-tiny` − `fw-tiny` | +0.078 [0.023, 0.141] (14) | — | +0.111 [0.024, 0.199] (3) |
| `wcpp-base` − `fw-base` | +0.175 [0.106, 0.250] (13) | — | +0.032 [−0.043, 0.090] (3) |
| `wcpp-small` − `fw-small` | +0.097 [0.010, 0.216] (20) | — | −0.003 [−0.056, 0.052] (6) |

Reading: the larger Whisper size is clearly better in both languages; the voice-activity filter is neutral in German and worse in English (it drops sung words: word ratio 0.62–0.65); Vosk is clearly worse than every Whisper size; whisper.cpp with the same weights is worse than faster-whisper in English at every size and indistinguishable in German on 11 songs (the two decoders use different default thresholds and fallbacks, so the difference is a pipeline difference, not a weight difference).

## 4. Hallucination on non-vocal passages (README rule 5)

A passage: at least 7 s without a `.txt` note, shrunk by 1 s next to notes. English: 130 passages in 45 songs (35.5 min); German: 107 passages in 45 songs (29.7 min). Cells: words per passage minute / "quiet" words (stem 30 dB down) / songs with a quiet word. Share of all recognised words in passages in brackets.

| Method | en | de |
|---|---|---|
| `fw-tiny` | 12.2 / 160 / 10 (3.6 %) | 22.2 / 168 / 18 (5.8 %) |
| `fw-base` | 13.4 / 206 / 23 (3.8 %) | 16.8 / 60 / 8 (3.9 %) |
| `fw-small` | 7.1 / 27 / 15 (2.0 %) | 14.2 / 26 / 6 (3.2 %) |
| `fw-base-vad` | 2.8 / 0 / 0 (1.1 %) | 13.1 / 0 / 0 (3.4 %) |
| `fw-small-vad` | 3.5 / 0 / 0 (1.4 %) | 12.9 / 0 / 0 (3.3 %) |
| `wcpp-tiny` (draw) | 17.1 / 305 / 31 (4.9 %) | 7.2 / 23 / 7 (2.5 %, n = 11) |
| `wcpp-base` (draw) | 21.9 / 361 / 37 (5.8 %) | 12.7 / 51 / 6 (2.9 %, n = 11) |
| `wcpp-small` (draw) | 20.6 / 327 / 34 (4.7 %) | 20.2 / 82 / 6 (4.3 %, n = 11) |
| `vosk-small` | 3.3 / 0 / 0 (1.3 %) | 11.9 / 0 / 0 (3.7 %) |

- The voice-activity filter and Vosk produce no quiet words; the Whisper methods without the filter do, concentrated in few songs (repetition loops on near silence; for `fw-tiny` one song holds 133 of the 160 quiet English words). whisper.cpp shows more quiet words than faster-whisper at the same size.
- Larger models do not remove the problem: `fw-small` still has quiet words in 15 of 45 English songs with a passage, but about half the passage rate of `fw-tiny`/`fw-base`.
- Upper bound: a `.txt` need not annotate every sung sound (backing vocals, ad libs) and the Spleeter stem leaks accompaniment, so not every word in a passage is invented; the quiet count is text on near silence. Not measured: recognition on the mix.

## 5. Resource profile

Indicative: RC-SIM rc-sim/0.2-uncalibrated, LC-0 (4 CPUs, ballast, `MemoryMax` 12 GiB, no swap). One run per song: one recognition process on an existing stem; wall time = RC-SIM run (scope start, model load, decode, recognition). Songs at duration Q1 / median / Q3 of the English draw (201 / 233 / 265 s).

| Method | valid runs | audio (s) | wall (s) | wall / audio | memory.peak (MiB) | OOM |
|---|---|---|---|---|---|---|
| `fw-tiny` | 3 of 3 | 201 / 233 / 265 | 11.6 / 11.1 / 6.6 | 0.06 / 0.05 / 0.02 | 481 / 493 / 550 | 0 |
| `fw-base` | 2 of 3 (songs 1, 2) | 201 / 233 | 14.2 / 22.9 | 0.07 / 0.10 | 499 / 607 | 0 |
| `fw-small` | 1 of 3 (song 1) | 201 | 36.0 | 0.18 | 1216 | 0 |

- Not obtained: `fw-small` songs 2 and 3, `fw-base` song 3, `fw-base-vad`, `fw-small-vad`, `vosk-small` (en and de), `wcpp-tiny`, `wcpp-base`, `wcpp-small`. The continuation job queued the missing cells (`st3r.py rcsim st3r-rcsim`, resumable) for more than 2 h behind other jobs' measured runs without receiving the host lock once, so no further cell was run; the table above is unchanged from the first round. Invalid attempts (host non-scope use above 10 %, listed in the JSON): `fw-base` song 2 (once, repeated valid) and song 3 (once), `fw-small` song 2 (once). `fw-tiny` song 3 (6.6 s) is half the wall time of songs 1 and 2 on a longer audio, in the same scope, so the values vary by host load and are indicative only. The unmeasured cells are not needed for the verdict: the memory of every unmeasured method is bounded by `fw-small`'s measured 1.2 GiB only by analogy (VAD adds a small ONNX model; whisper.cpp ggml f16 weights are about 0.5 GiB for small), which is an expectation, not a measurement.
- Limits: n ≤ 3, one repetition, RC-SIM uncalibrated (R-19, R-20; KPI-G33: no strategic redirect), peak RSS of a single process, no concurrent load (LC-2/MD2 not measured), no SP-K8 judgement. No ADR-0013 resource stop: the largest measured peak is 10 % of `MemoryMax`.

## 6. Licences and admission

Register rows: [third-party.md](../../legal/third-party.md). All weights are eval-only today; none is admitted to the product.

| Item | Open point before product use |
|---|---|
| Whisper weights (CTranslate2 and ggml forms) | MIT weights; training data 680 000 h of web audio, not itemised (model card). Needs the admission decision (GOV-DR11, ADR-0027 (b)); R-02. |
| Vosk small en-us 0.15, de 0.15 | Apache-2.0 (model page); training data not stated; no result in this report. |
| Silero VAD (inside the faster-whisper wheel) | MIT; training data not screened; no result in this report. |

## 7. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus; English rests on 47 of 216 DS-DEV songs, German on 50 of 50 single-voice songs but 39 of them are an extension of the draw; whisper.cpp German rests on 11 songs.
- The reference is the `.txt` of the community: spelling variants, repeated lines written out or not, and non-lexical syllables count as errors for all methods alike.
- Stem quality: Spleeter leaks accompaniment and the models were not trained on singing; the overlap of the corpus songs with Whisper's web training data is unknown.
- One decoding configuration per model (beam 5, no conditioning on previous text); the Whisper temperature fallback samples (seed 0), so a rerun on another CTranslate2 build may differ slightly. Differences between faster-whisper and whisper.cpp reflect pipeline defaults.
- RC-SIM coverage is incomplete (§5); resource values are indicative (n ≤ 3, uncalibrated).
- No SP-K5 F or Q judgement and no ranking claim beyond the paired intervals of §3.1.

## 8. Recommendations `[PROPOSAL]`

1. cto credits ML-C14 L1 with this report (OQ-13 is unaffected: L2 stays behind it).
2. For OQ-13 input: best measured values are mean WER 0.43 (en) and 0.47 (de) with Whisper small (CPU, int8; about 0.2 × real time, 1.2 GiB peak in RC-SIM). Larger Whisper sizes (medium, large) were not measured and are the obvious next step if L2 is requested; ML-A3 (user-supplied or embedded lyrics) remains the fallback. The SP-K5 F and Q anchors and the owner readability rating (OQ-20 (c)) decide.
3. Treat repetition loops on near-silent passages as a product risk (R-06): the Silero filter removes all quiet words at no German cost but costs about 0.08–0.12 English WER; a stem-energy gate is an alternative; both belong in the L2 comparison.
4. Complete the missing RC-SIM cells (§5) when the host lock is available; they do not change the verdict.

## 9. Reproduce

Commands: [experiment README](../../../experiments/DR-EX10-st3r/README.md#reproduce-host-not-usn-dev-adr-0021). No weights, audio, lyrics, recognised text or per-song rows are committed.
