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

Aggregates: [st3r-l1.json](st3r-l1.json). Recognised words (lyrics), per-song rows: `$USN_WORK_DIR/runs/st3r-l1/`; RC-SIM records: `$USN_WORK_DIR/runs/st3r-rcsim-*` and `st3r-rcsim-attempts.jsonl`; stems: `$USN_WORK_DIR/runs/st1-l1-dev60/` and `st3a-l1/`. Run 2026-12-05/06. Rules committed before any song was scored: [experiment README](../../../experiments/DR-EX10-st3r/README.md#reading-rules).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C14 L1 | **Proposed: met** `[PROPOSAL]`. Rule 4: `fw-tiny` (Whisper tiny, faster-whisper int8, CPU) returned a hypothesis for all 97 sample songs (0 failures) and SP-K5 is reported for English and German (§3); the RC-SIM run of the same model is valid (§5). No threshold applies at L1; credit applies with the merge (GOV-V2). |
| Hypothesis (README) | **Supported** for `fw-tiny` and `fw-base`: both produced text with measurable SP-K5 (§3) and ran in RC-SIM with a peak of 0.5–0.6 GiB against `MemoryMax` 12 GiB (§5). `fw-small` ran in RC-SIM (1.2 GiB) but has no SP-K5. |
| Accuracy level | Weak on singing, as expected for speech models without singing training: mean WER 0.68 (en) and 0.74 (de) for `fw-tiny`; `fw-base` is better by about 0.14–0.16 WER on the songs both recognised (§3.1). Whether any candidate is good enough is not judged here; the SP-K5 F and Q anchors need the downstream SP-K4 comparison and OQ-13. |
| Hallucination | Present on non-vocal passages: 3.6 % (en) and 5.8 % (de) of the `fw-tiny` words fall into them, concentrated in few songs (§4). |
| Completeness | **Partial.** Of the nine pre-registered methods only `fw-tiny` ran on the whole sample; `fw-base` on 31 of 97 songs; `fw-small`, both `-vad` variants, `vosk-small` and the three whisper.cpp variants have no SP-K5 (§2). RC-SIM values exist for `fw-tiny`, `fw-base` and `fw-small` only (§5). |

## 2. Method and deviations

- Method, sample, candidates and reading rules: [experiment README](../../../experiments/DR-EX10-st3r/README.md). Sample: 97 single-voice DS-DEV songs on their Spleeter vocal stems (6.2 h of audio): English 47 (WP-M1-47 draw), German 50 (11 of the draw, 39 further with WP-M1-50 stems).
- **Run cut.** The bulk run is one background command; the job harness stops such a command after 2 h and forbids restarting it. Most of that time was spent waiting for the shared RC-SIM host lock (parallel jobs held it for up to 1 h at a time; the run took it per batch of 16 songs as the README says). It completed `fw-tiny` (97 of 97) and 31 songs of `fw-base` (25 en, 6 de; the first songs of the pre-registered id order inside the draw, so not selected by result). Everything after that point in the order of the README is unmeasured. The remaining scope is a resumable command: `st3r.py run st3r-l1` with the same arguments.
- **RC-SIM** (README rule 6) ran in two rounds under a busy host (non-scope use above the 10 % hygiene limit and quiet-host waits); invalid runs are listed in §5, cells without a valid run are "not obtained". No candidate other than the three of §5 was run.
- Aggregation in `st3r.py report` uses `usn.metrics.macro` (mean, median, bootstrap CI over songs) and `usn.metrics.sp_k5_song` per song; no rule or setting was changed after the first song was scored.
- Language was given to the recogniser from the manifest; automatic language detection is not measured (README). Duets, other languages and held-out songs are not used.

## 3. SP-K5 per language (DS-DEV, RC-DEV; mean over songs [95 % CI], bootstrap)

Normalisation of `usn.metrics.normalise_text`. WER above 1 is possible (insertions).

| Language | sample | n | method | WER | CER | median WER / CER |
|---|---|---|---|---|---|---|
| en | draw | 47 | `fw-tiny` | 0.678 [0.616, 0.740] | 0.501 [0.447, 0.559] | 0.682 / 0.526 |
| en | first 25 of draw | 25 | `fw-base` | 0.542 [0.479, 0.605] | 0.384 [0.330, 0.439] | 0.581 / 0.397 |
| de | draw + extension | 50 | `fw-tiny` | 0.736 [0.674, 0.799] | 0.494 [0.434, 0.557] | 0.746 / 0.525 |
| de | draw | 11 | `fw-tiny` | 0.693 [0.593, 0.775] | 0.447 [0.351, 0.529] | 0.715 / 0.480 |
| de | draw (first 6) | 6 | `fw-base` | 0.614 [0.521, 0.735] | 0.373 [0.298, 0.465] | 0.589 / 0.361 |

`fw-base` German has n = 6 (below 10 songs, reported not judged). Rule 3 (lowest mean WER among the admissible methods that recognised every song of the sample) names only `fw-tiny`, because no other method completed. On the songs both recognised the larger `fw-base` is clearly better (§3.1), so the larger Whisper sizes are the ones to complete. Nothing is adopted.

Distribution of `fw-tiny` song WER: en p10 / p25 / p75 / p90 = 0.40 / 0.52 / 0.84 / 0.89, one song above 1 (1.35); de 0.46 / 0.60 / 0.87 / 0.94, three songs above 1 (maximum 1.41). The recognised text is shorter than the reference: hypothesis-to-reference word ratio 0.87 (en), 0.81 (de). Pooled (word-weighted) WER 0.690 (en), 0.735 (de).

### 3.1 Paired difference, WER (candidate − reference, same songs; negative = candidate better)

| Pair | en | de |
|---|---|---|
| `fw-base` − `fw-tiny` | −0.163 [−0.231, −0.110] (n = 25; better on 24) | −0.138 [−0.205, −0.063] (n = 6; better on 5) |

Other pairs of the README have no data (§2).

## 4. Hallucination on non-vocal passages (README rule 5)

A passage: at least 7 s without a `.txt` note, shrunk by 1 s next to notes. `fw-tiny`, all songs: en 130 passages in 45 songs (35.5 min), de 107 passages in 45 songs (29.7 min).

| Language, method (songs) | words in passages | per passage minute | share of all words | songs with such a word | "quiet" words (stem 30 dB down) | songs with a quiet word |
|---|---|---|---|---|---|---|
| en `fw-tiny` (47) | 434 | 12.2 | 3.6 % | 26 of 45 | 160 | 10 |
| de `fw-tiny` (50) | 661 | 22.2 | 5.8 % | 22 of 45 | 168 | 18 |
| de `fw-tiny`, draw (11) | 13 | 2.4 | 0.6 % | 2 of 9 | 6 | 2 |
| en `fw-tiny`, the 25 songs of `fw-base` | 322 | 16.5 | — | 16 of 24 | 142 | — |
| en `fw-base` (25) | 119 | 6.1 | 1.8 % | 14 of 24 | 32 | 12 |

- Concentrated: one song holds 133 of the 160 quiet English words (a repetition loop on near silence) and one German song 120 of 168; the three largest songs hold 295 of 434 (en) and 482 of 661 (de) of the words in passages.
- On the same 25 English songs `fw-base` has about a third of the `fw-tiny` rate (6.1 against 16.5 words per passage minute; 32 against 142 quiet words).
- Upper bound: a `.txt` need not annotate every sung sound (backing vocals, ad libs) and the Spleeter stem leaks accompaniment, so not every word in a passage is invented; the quiet count is text on near silence. Not measured: the effect of the voice-activity filter (`-vad` methods, no data), recognition on the mix.

## 5. Resource profile

Indicative: RC-SIM rc-sim/0.2-uncalibrated, LC-0 (4 CPUs, ballast, `MemoryMax` 12 GiB, no swap). One run per song: one recognition process on an existing stem; wall time = RC-SIM run (scope start, model load, decode, recognition). Songs at duration Q1 / median / Q3 of the English draw (201 / 233 / 265 s).

| Method | valid runs | audio (s) | wall (s) | wall / audio | memory.peak (MiB) | OOM |
|---|---|---|---|---|---|---|
| `fw-tiny` | 3 of 3 | 201 / 233 / 265 | 11.6 / 11.1 / 6.6 | 0.06 / 0.05 / 0.02 | 481 / 493 / 550 | 0 |
| `fw-base` | 2 of 3 (songs 1, 2) | 201 / 233 | 14.2 / 22.9 | 0.07 / 0.10 | 499 / 607 | 0 |
| `fw-small` | 1 of 3 (song 1) | 201 | 36.0 | 0.18 | 1216 | 0 |

- Not obtained (no valid run before the budget ended on a host with other jobs' load): `fw-small` songs 2 and 3, `fw-base` song 3, `fw-base-vad`, `fw-small-vad`, `vosk-small` (en and de), `wcpp-tiny`, `wcpp-base`, `wcpp-small`. Invalid attempts (host non-scope use above 10 %, listed in the JSON): `fw-base` song 2 (once, repeated valid) and song 3 (once), `fw-small` song 2 (once). `fw-tiny` song 3 (6.6 s) is half the wall time of songs 1 and 2 on a longer audio, in the same scope, so the values vary by host load and are indicative only.
- Limits: n ≤ 3, one repetition, RC-SIM uncalibrated (R-19, R-20; KPI-G33: no strategic redirect), peak RSS of a single process, no concurrent load (LC-2/MD2 not measured), no SP-K8 judgement. No ADR-0013 resource stop: the largest measured peak is 10 % of `MemoryMax`.

## 6. Licences and admission

Register rows: [third-party.md](../../legal/third-party.md). All weights are eval-only today; none is admitted to the product.

| Item | Open point before product use |
|---|---|
| Whisper weights (CTranslate2 and ggml forms) | MIT weights; training data 680 000 h of web audio, not itemised (model card). Needs the admission decision (GOV-DR11, ADR-0027 (b)); R-02. |
| Vosk small en-us 0.15, de 0.15 | Apache-2.0 (model page); training data not stated; no result in this report. |
| Silero VAD (inside the faster-whisper wheel) | MIT; training data not screened; no result in this report. |

## 7. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus; English rests on 47 of 216 DS-DEV songs, German on 50 of 50 single-voice songs but 39 of them are an extension of the draw.
- The reference is the `.txt` of the community: spelling variants, repeated lines written out or not, and non-lexical syllables count as errors for all methods alike.
- Stem quality: Spleeter leaks accompaniment and the models were not trained on singing; the overlap of the corpus songs with Whisper's web training data is unknown.
- One decoding configuration per model (beam 5, no conditioning on previous text); the Whisper temperature fallback samples (seed 0), so a rerun on another CTranslate2 build may differ slightly.
- Partial sample for `fw-base` (first songs in id order inside the draw) and no data for the other candidates: **no ranking across candidates is supported**, only tiny against base on 31 songs.

## 8. Recommendations `[PROPOSAL]`

1. cto credits ML-C14 L1 with this report (OQ-13 is unaffected: L2 stays behind it).
2. Complete the pre-registered run for the missing methods (resumable, an estimated 4 h of recognition (tiny took 12 min of compute for 97 songs; small is several times slower)): `fw-base` rest, `fw-small`, `-vad` variants, `vosk-small`, whisper.cpp on the draw; then the missing RC-SIM cells.
3. For OQ-13 input: the best measured value so far (mean WER 0.54 en, `fw-base` on 25 songs) is not judged here; the SP-K5 F and Q anchors and the owner readability rating (OQ-20 (c)) decide, and ML-A3 (user-supplied or embedded lyrics) remains the fallback.
4. Treat repetition loops on near-silent passages as a product risk (R-06): a voice-activity gate or a stem-energy gate belongs in the L2 comparison.

## 9. Reproduce

Commands: [experiment README](../../../experiments/DR-EX10-st3r/README.md#reproduce-host-not-usn-dev-adr-0021). No weights, audio, lyrics, recognised text or per-song rows are committed.
