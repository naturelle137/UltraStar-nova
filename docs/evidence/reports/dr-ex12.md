---
id: dr-ex12
evidence: ML-E2 (RC-DEV offline, DS-DEV) and ML-E4 (RC-SIM LC-0, indicative) — composition of the preparation pipeline under SP-K6.S: PR 1 (mix vs stem input, sequential vs joint), PR 2 (note-informed alignment, lyric-informed note formation, resource profile)
wp: WP-M4-05 (DR-M20; issue #695), PR 1 and PR 2
traces: DR-EX12, ML-F10, DR-AD07, DR-AD08, ADR-0039, ADR-0013, ADR-0023, SP-K9,  ADR-0032, ADR-0033, ADR-0034, ADR-0035, SP-K2, SP-K3, SP-K4, SP-K6, ML-C15, TD-004, KPI-G08, KPI-G40, KPI-G42
kpis: SP-K6 version 1, SP-K2 version 3, SP-K3 version 3 (metrics.md 0.15; stamps in the JSON)
tool: `experiments/DR-EX12-composition/compose.py` (PR 1 arms), `compose2.py` (PR 2 arms, stages prep / ctc / arms), `usn.chainscore` (scoring), `paired.py` (paired comparison), `profile.py` (RC-SIM LC-0 profile)
host: dev PC, host execution, CPU only, 2 threads per song; PR 1: 4 to 10 songs per batch under the RC-SIM host lock, no timing claim; PR 2: 2 songs per batch (job memory limit 1 GiB on a shared host); resource profile: three RC-SIM LC-0 scopes (§6)
stamps: PR 2 generation run `695-pr2-dev275`, scoring run `dr-ex12-v2`, profile run `695-pr2-profile`; split v2 (manifest sha256 2e906d39…); gate list gate-c-v1; RC-DEV; Spleeter ONNX sha256 5e37dba9…; scoring rules v1; generation run `695-comp-dev275`, scoring run `dr-ex12-v1`; order seed `694-chain:20261205` (the population and order of WP-M4-04), bootstrap seed 20261214 (2000 resamples)
data: DS-DEV only; PR 1 the 275 single-voice songs of WP-M4-04, PR 2 the first 80 of them in the seeded order (19 for the eval-only arms); no DS-HO song (KPI-G40)
---

# Pipeline composition on DS-DEV (WP-M4-05)

Aggregates only: [dr-ex12-arms.json](dr-ex12-arms.json) and [dr-ex12-paired.json](dr-ex12-paired.json) (PR 1), [dr-ex12-pr2-arms.json](dr-ex12-pr2-arms.json) and [dr-ex12-pr2-paired.json](dr-ex12-pr2-paired.json) (PR 2; `usn.chainscore` aggregation per arm, the format of [sp-k6s-chain-v1](sp-k6s-chain-v1.json), and paired comparison), [dr-ex12-pr2-profile.json](dr-ex12-pr2-profile.json) (resource profile). No lyrics, no song ids, no per-song rows; generated songs hold the reference lyrics and stay under `$USN_WORK_DIR/runs/` (ADR-0021). The rules were committed before the scoring: [experiments/DR-EX12-composition/README.md](../../../experiments/DR-EX12-composition/README.md). No L2 credit, no threshold edited.

## 1. Result

| Question | Result |
|---|---|
| Deciding metric and rule | SP-K6.S in the metrics.md form (chart sung, scored against the generated data); minimum effect: paired song-level median gain >= 0.03 over `seq-stem` with the lower bound of the 95 % bootstrap CI > 0. |
| Baseline reproduced | `seq-stem` median **0.535** [0.521, 0.548] = arm `gated` of [sp-k6s-chain-v1](sp-k6s-chain-v1.md) (0.535). |
| Mix vs stem input | **No effect, clearly worse.** `seq-mix` is 0.338 below `seq-stem` per song at the median (CI [-0.357, -0.327]); all 275 songs are lower. `joint-mix` vs `joint-stem`: -0.335 [-0.355, -0.319]. |
| Sequential vs joint | **No effect.** `joint-stem` minus `seq-stem`: median 0.000 [-0.0002, 0.000], mean -0.003; 82 songs better, 128 worse. `joint-mix` vs `seq-mix`: 0.000. |
| PR 2: note-informed alignment (`phrase`) | **No effect** (product, training-free). Median difference 0.000 [0.000, 0.000], n = 80; it drops 0.17 % of the notes (20 of 80 songs change). |
| PR 2: lyric-informed note formation (`rsyl`, `phrase-rsyl`) | **Worse by the minimum effect** (product, training-free). -0.154 [-0.166, -0.143] and -0.151 [-0.162, -0.140], n = 80; all 80 songs lower. |
| PR 2: audio-anchored text, eval-only † (`ctc-lines`, `ctc-gate`, `ctc-rsyl`) | **No effect**: +0.004 [+0.001, +0.008], +0.007 [+0.005, +0.011], and -0.179 [-0.190, -0.140] (n = 19). Even forced alignment of the text on the stem does not reach 0.03. |
| Any arm that reaches the minimum effect | **None.** Fallback of ML-F10 stays: the simplest sequential pipeline on the vocal stem (`seq-stem`). Both iterations give the ADR-0013 verdict "no effect"; the strand stays stopped and the redirect is named in §8. |
| Resource profile of the winner (`seq-stem`, SP-K9) | RC-SIM LC-0, 3 valid scopes: wall 0.56 to 0.58 x the song length, memory peak 2.1 to 2.7 GiB of 12 GiB, no OOM (§6). † The eval-only aligner: 3.7 to 4.0 GiB, not summed. |

## 2. Per arm (n = 275 prepared of 275 for every arm; 0 chain errors; 95 % song-bootstrap CI)

| Arm | Input / composition | SP-K6.S metrics.md form, median [CI] | diff to `seq-stem`, median [CI] | verdict | SP-K6.S issue form, median | SP-K2 match, mean | SP-K3 onset F, mean | outside the chart | recall |
|---|---|---|---|---|---|---|---|---|---|
| `seq-stem` (baseline) | Spleeter stem, lead gate + clean-up, pairing | 0.535 [0.521, 0.548] | — | — | 0.748 | 0.727 | 0.365 | 8.1 % | 85.1 % |
| `joint-stem` | `seq-stem`, notes without an aligned syllable dropped | 0.532 [0.518, 0.548] | 0.000 [-0.0002, 0.000] | no effect | 0.670 | 0.656 | 0.349 | 8.3 % | 76.7 % |
| `stem-clean` (control) | Spleeter stem, clean-up, no lead gate | 0.507 [0.495, 0.521] | -0.020 [-0.023, -0.015] | no effect (worse, below the minimum effect) | 0.730 | 0.705 | 0.343 | 12.4 % | 81.7 % |
| `seq-mix` | mono mix, clean-up, pairing | 0.173 [0.164, 0.186] | -0.339 [-0.357, -0.327] | worse by the minimum effect | 0.223 | 0.237 | 0.196 | 35.1 % | 48.8 % |
| `joint-mix` | `seq-mix`, notes without an aligned syllable dropped | 0.176 [0.164, 0.189] | -0.338 [-0.357, -0.326] | worse by the minimum effect | 0.191 | 0.195 | 0.180 | 34.8 % | 40.0 % |

Definitions: arms and the unit of comparison in the README rules 2 and 3. "Outside the chart" and "recall" are the definitions of sp-k6s-chain-v1 §5 (note time further than 0.25 s from every reference note; share of pitched reference time under a generated note). SP-K3 onset F, outside share and recall are macro means over songs. The SP-K3 (i) median error of the mix arms is about 4 s (the median is taken over mostly unmatched notes), so the timing diagnostics of the mix arms are not comparable with those of the stem arms and are not interpreted.

Paired contrasts (metrics.md form, median per-song difference, CI): `seq-mix` vs `seq-stem` -0.339 [-0.357, -0.327]; `joint-mix` vs `joint-stem` -0.335 [-0.355, -0.319]; `joint-stem` vs `seq-stem` 0.000 [-0.0002, 0.000]; `joint-mix` vs `seq-mix` 0.000 [0.000, 0.000]; `stem-clean` vs `seq-stem` -0.020 [-0.023, -0.015] (the lead gate of #589 is worth 0.02 on this metric, on top of the stem).

## 3. Reading

- **Mix input.** pYIN on the mix follows the accompaniment: more than a third of the note time lies outside the chart (35 %), recall falls to 49 %, and the SP-K6.S in both forms falls to about a third of the stem arms. The separation stage is not combinable away for this contour estimator. Whether a lighter or better separator or a mix-capable melody estimator changes this is not tested here; the arm shows only that the current estimator needs the stem.
- **Joint decision.** The lyric alignment (the monotone DP of `usn.align`, pairing rule P-2) places a syllable on almost every note, also on notes in instrumental or crowd sections: the number of songs with a note in a chart pause is 208 of 268 in `seq-stem` and the same in `joint-stem` (sp-k6s-chain-v1 §5 for the baseline). Dropping the notes without a syllable removes only continuation notes of held syllables (recall 85.1 % → 76.7 %), not false positives (outside share 8.1 % → 8.3 %). The metrics.md form stays at the median (per-song changes of both signs: 82 songs up, 128 down, mean -0.003), the issue form falls by 0.08 with the lost recall; the cause of the sign split was not investigated. Alignment as a note filter therefore carries no information about "who sings"; PR 2 tests whether note-informed alignment and audio-anchored text change that (§5, §7).
- **Where the ceiling is.** The metrics.md form of the baseline is 0.21 below its issue form (0.535 vs 0.748): the difference is notes outside the chart (8 % of the note time) and the maximum they enlarge. No composition tested here moves that gap; the lead gate (`stem-clean` → `seq-stem`) moved the metrics.md form by 0.028 (difference of medians; paired 0.020) and the issue form by 0.018.

## 4. Not judged, residual risks

- One definition of "joint": detection and alignment as one decision by pruning after the DP. Other joint formulations (joint note segmentation and text assignment, an acoustic model that sees text and pitch) are PR 2 and later; this report does not generalise from `joint-*` to every joint pipeline.
- The first draft of `joint-*` kept a note without syllable that started within 0.3 s after a kept note; a two-song smoke test (run `smoke695`, not scored) showed that it dropped no note on stem input, so the exemption was removed before any scoring ([README](../../../experiments/DR-EX12-composition/README.md)). Nothing was changed after the first full scoring; no second scoring run exists.
- Known-lyrics condition (reference text without timing), as WP-M4-04: pairing with recognised words (ST3-R, OQ-13) is not in these values. DS-SYN perfect performance, no real singer (SP-K6.R is not measured); DS-DEV is English-heavy (216 of 275); the reference charts have their own errors (R-07). No held-out song (KPI-G40).
- No timing and no resource figure is claimed (the host was shared; the run was restarted twice with smaller batches after memory pressure on the shared host; batch size changes no output; the songs of an interrupted batch were regenerated). The summed SP-K9 profile of the winner is in §6 (RC-SIM LC-0).
- Provenance: the generation run started at commit 272e02f; `compose.py` gained only the environment variable `DR_EX12_BATCH` afterwards (throughput).

## 5. PR 2: note-informed alignment and lyric-informed note formation

Rules: [README](../../../experiments/DR-EX12-composition/README.md) PR 2, committed before the first scoring. Same metric, minimum effect, bootstrap and baseline arm as PR 1. † = eval-only (ADR-0023): MMS_FA weights (CC BY-NC), never in the product, no product choice depends on them.

**Population.** The job ran under a 1 GiB memory limit on a shared host, so separation ran two songs at a time (about one song per minute) and the walk through the seeded order ended at **80 songs** (README PR 2 rule 7; no song chosen or skipped by content). The eval-only aligner (a 1.2 GB model, about 2 min per song) ran on the **first 19** of them. All arms of a comparison are paired on the songs both prepared. The baseline reproduces: `seq-stem` median **0.535** [0.516, 0.568] on the 80 songs (0.535 on all 275, PR 1).

| Arm | Mark | Content | n | SP-K6.S metrics.md form, median [CI] | diff to `seq-stem`, median [CI] | verdict | issue form, median | SP-K2 match, mean | SP-K3 onset F, mean | outside the chart | recall |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `seq-stem` | product | baseline | 80 | 0.535 [0.516, 0.568] | — | — | 0.734 | 0.716 | 0.356 | 7.7 % | 84.9 % |
| `phrase` | product | note-informed alignment: lines against note sections, unsung sections dropped | 80 | 0.536 [0.516, 0.568] | 0.000 [0.000, 0.000] | no effect | 0.734 | 0.716 | 0.356 | 7.5 % | 84.9 % |
| `rsyl` | product | lyric-informed note formation (`=rsyl`, product DP anchors) | 80 | 0.372 [0.355, 0.395] | -0.154 [-0.166, -0.143] | worse by the minimum effect | 0.709 | 0.722 | 0.307 | 24.2 % | 94.3 % |
| `phrase-rsyl` | product | `phrase`, then `rsyl` | 80 | 0.378 [0.357, 0.397] | -0.151 [-0.162, -0.140] | worse by the minimum effect | 0.709 | 0.723 | 0.308 | 23.7 % | 94.3 % |
| `ctc-lines` † | eval-only | `seq-stem` notes, pairing per line window from CTC line starts | 19 | 0.535 [0.491, 0.620] | +0.004 [+0.001, +0.008] | no effect | 0.737 | 0.735 | 0.386 | 6.1 % | 86.4 % |
| `ctc-gate` † | eval-only | notes outside CTC-anchored text regions dropped, then `ctc-lines` | 19 | 0.552 [0.491, 0.620] | +0.007 [+0.005, +0.011] | no effect | 0.717 | 0.725 | 0.384 | 5.4 % | 85.0 % |
| `ctc-rsyl` † | eval-only | `rsyl` with CTC syllable onsets as anchors (st2-iter3 mechanism) | 19 | 0.350 [0.320, 0.419] | -0.179 [-0.190, -0.140] | worse by the minimum effect | 0.651 | 0.720 | 0.395 | 21.0 % | 96.3 % |

On the same 19 songs `seq-stem` is 0.534 and `phrase`, `rsyl`, `phrase-rsyl` change by 0.000, -0.144 and -0.144 (`subset_control` in [dr-ex12-pr2-paired.json](dr-ex12-pr2-paired.json)), so the small n of the † rows does not change the product verdicts. Contrasts: `phrase-rsyl` vs `phrase` -0.154 [-0.165, -0.140]; `phrase-rsyl` vs `rsyl` 0.000; `ctc-gate` vs `ctc-lines` +0.002 [+0.001, +0.004]; `ctc-rsyl` vs `ctc-gate` -0.186 [-0.200, -0.150]. Definitions as in §2. SP-K4 is not a field of the chain scoring rows and is not reported here.

## 6. Resource profile of the winner (SP-K9, RC-SIM LC-0)

No product arm has an effect, so the winner is the fallback `seq-stem` (the chain of ADR-0032/0035 with known lyrics). Harness `profile.py`: one RC-SIM scope per song under the wrapper ([ADR-0018](../../decisions/0018-nuc-simulation-profile-v0-1.md), profile `rc-sim/0.2-uncalibrated`, 4 cores 2 to 5, quota 200 %, `MemoryMax` 12 G, host lock held), three DS-DEV songs at the Q1, median and Q3 of the prepared songs' duration, stage by stage in one process. All six scopes (three chain, three aligner) were valid at the first attempt (host non-scope CPU 0.4 % of the 10 % limit, no violation, no OOM kill). One run per song, uncalibrated profile: no NUC claim, no repeat statistics, no p90.

| Song (length) | wall (scope) | x song length | CPU (scope, product part) | memory peak (scope) | separation | contour | lead gate | clean + pairing + assembly |
|---|---|---|---|---|---|---|---|---|
| Q1 (217 s) | 121.6 s | 0.56 | 64.9 s | 2.12 GiB | 23.2 s, 15.2 cpu-s, 2.07 GiB | 71.5 s, 36.0 cpu-s, 1.24 GiB | 24.5 s, 12.2 cpu-s, 1.18 GiB | 0.3 s, 0.14 cpu-s, 0.48 GiB |
| median (238 s) | 137.7 s | 0.58 | 73.5 s | 2.26 GiB | 28.5 s, 18.0 cpu-s, 2.22 GiB | 79.6 s, 40.3 cpu-s, 1.34 GiB | 27.4 s, 13.7 cpu-s, 1.27 GiB | 0.1 s, 0.06 cpu-s, 0.51 GiB |
| Q3 (283 s) | 160.4 s | 0.57 | 85.4 s | 2.68 GiB | 29.7 s, 19.2 cpu-s, 2.63 GiB | 95.3 s, 48.1 cpu-s, 1.54 GiB | 32.7 s, 16.3 cpu-s, 1.46 GiB | 0.6 s, 0.31 cpu-s, 0.56 GiB |

- Summed profile: decode 0.8 s, then separation, contour and lead gate add up to 99 % of the time; the contour (pYIN) alone is 59 % of the wall time and the separation holds the memory peak (2.1 to 2.6 GiB, the stage peaks are not additive: the stages run one after the other in one process). Wall time grows about linearly with the song length (0.56 to 0.58 x).
- SP-K9 F (LC-0: no OOM and memory.peak <= MemoryMax) holds on the three songs (peak 2.7 GiB of 12 GiB, 22 %). SP-K9 Q (whole product <= 0.85 x MemoryMax) is not judged: only the preparation chain was measured, not the whole product, and the speech-recognition lyrics stage of the full worker is not in this chain (known-lyrics condition).
- † The eval-only aligner (MMS_FA, 4 threads, stem prepared before) took 69 to 88 s wall, 131 to 169 cpu-s and 3.7 to 4.0 GiB on the same songs: it would add about 55 % to the wall time of the chain, and its memory peak is 1.4 to 1.9 times that of the chain. It is a separate row and is not summed into the product profile.
- This profile is the input of the ML-C20 L2 gate; it credits nothing by itself (no ML-C20 L2, no SP-K8 claim).

## 7. Reading of PR 2

- **Note-informed alignment (`phrase`) changes nothing.** Matching lyric lines against sections of the notes (pauses of 2 s) leaves 99.8 % of the notes in place: the extra sections are rare, so there is almost nothing to drop. The mechanism is sound but the false notes are not in sections of their own. [HYPOTHESIS]
- **Audio-anchored text (eval-only) confirms it.** With the text forced-aligned on the stem, `ctc-gate` drops 2.4 % of the notes (at most 9.6 % in a song) and lowers the outside share by 0.7 points on average (6.1 → 5.4 % on the 19 songs, median difference -0.0002), but loses 1.4 points of recall; the metrics.md form gains 0.007. The notes outside the chart therefore sit **inside** the regions where text is sung (backing voices, harmony, octave and pitch ghosts of the contour estimator), not in instrumental gaps. Better placing of the text on the notes (`ctc-lines`, line windows from the CTC starts) does not move the metric either: SP-K2, onset F and the issue form are unchanged (paired differences 0.000), the metrics.md form gains 0.004.
- **Lyric-informed note formation (`=rsyl`) is harmful on this metric**, with product anchors and with CTC anchors alike. Each syllable's note runs to the last voiced pitch frame before the next anchor, so the total note time grows by 48 % (16 262 s against 11 019 s over the 80 songs; note count -4 %). Recall rises to 94 to 96 % but the outside share triples (7.7 → 24 %): the metrics.md form punishes notes outside the chart (they enlarge the maximum) and rewards no extra coverage. The issue form falls by 0.025 only (0.734 → 0.709), which is why the diagnostic alone would have shown "neutral". The st2-iter3 gain of `=rsyl` (SP-K2 +0.033) did not transfer to the product metric, as MS3 (wp-m2-34-ms3-lyrics.md) already found for the syllable share. The mechanism (note extension) is read from the totals, not isolated by an ablation. [HYPOTHESIS]
- **Ceiling.** The metrics.md form of every arm that keeps the notes is bound near 0.54 to 0.55; the largest single lever seen in two PRs is the lead gate (+0.020), the largest of any composition arm +0.007. The gap to the issue form (0.21) is the share of generated note time outside the chart (7.7 %), which is not placed in pauses and not removed by text evidence.

## 8. ADR-0013 record of the composition strand and the redirect

| Field | Content |
|---|---|
| serves | TL-P4 / BZ-10 |
| hypothesis | DR-EX12: a simple sequential pipeline is within margin of the combined variants; a variant beats the baseline by the minimum effect on SP-K6.S |
| metric, minimum effect | SP-K6.S metrics.md form; paired median gain >= 0.03 with the CI lower bound > 0 (fixed by the cto before the run) |
| iteration 1 (PR 1) | input x composition (275 songs): mix -0.34, joint pruning 0.000 -> no effect |
| iteration 2 (PR 2) | note-informed alignment 0.000; lyric-informed note formation -0.15 (n = 80); eval-only audio-anchored text +0.004, +0.007 and -0.179 (n = 19) -> no effect |
| timebox | 2 of 2 jobs used |
| verdict | No arm reaches the minimum effect in either iteration; the best is +0.007 and eval-only. **The composition strand stays stopped.** The fallback of ML-F10 (simplest sequential pipeline on the vocal stem, as shipped) is the decision (ADR-0039). |
| gain transfer | the method metric of st2-iter3 (`=rsyl`, SP-K2 +0.033) does not transfer to SP-K6.S (-0.15): ADR-0013 stop reason "method gains do not transfer to product KPIs" applies |
| resource | summed profile of the winner fits LC-0 with margin (§6); the aligner it was compared with does not need to be admitted for this strand |
| redirect for the cto (SR-DP03) `[PROPOSAL]` | **ML-A4 (reduced scoring, contour scoring SP-F5) for auto-prepared songs is the redirect this evidence supports**, with the chain as shipped: the scored share of a song that the chain produces cannot be raised by composing the stages (text evidence, note formation, joint decisions do not move SP-K6.S), the remaining error is note-level (false notes inside sung regions, pitch ghosts), and the one lever left in the strand is outside the composition: lead/backing isolation or a better contour estimator (M4-C04 gate: a model with disclosed training data admitted under ADR-0033). ML-A3 (user lyrics, reduced lyrics) is not indicated: text placement is not the bottleneck. ML-A8 (training fallback) is not indicated by this evidence: the ADR-0011 trigger conditions were not assessed here. "Continue" has no hypothesis left inside DR-EX12. Whether ML-F7 fails at note level is decided by SP-K6.R on DS-REC-I (M4-C06), not by SP-K6.S alone. |
| no L2 credit | ML-C15 stays at its level; ML-C20 L2 gets no credit from this report (the profile is its input, not its credit) |

## 9. Not judged, residual risks (PR 2)

- n = 80 of 275 for the product arms and n = 19 for the eval-only arms (compute limit, README PR 2 rule 7); the seeded order keeps the prefix unbiased by content, but the CIs of the † rows are wide ([0.49, 0.62] for the level) and the paired differences rest on 19 songs. The effect needed (0.03) is 4 to 7 times larger than the best paired gain observed (+0.007, CI up to +0.011), so the verdict does not hinge on the extra songs; this is a judgement, not a power calculation.
- One definition per idea: sections at 2 s with unlimited lines per section (`phrase`), `=rsyl` as coded in `usn_prep.evaluate.rsyl`, MMS_FA as the only aligner, one note-region rule for `ctc-gate`. Other formulations (a model that sees pitch and text jointly, note segmentation that avoids the extension) are not covered. All constants are `[PROPOSAL]` and were not tuned (one smoke-test change of `phrase` before scoring: README PR 2 rule 3).
- Known-lyrics condition, DS-SYN-like scoring against the hand-made chart, English-heavy corpus, no held-out song, no real singer (SP-K6.R not measured) as in PR 1.
- The profile is the chain stages in one process (`profile.py`), not the product worker with the Godot game and the speech-recognition stage; one run per song on the uncalibrated profile; the host was quiet (0.4 % non-scope CPU) but shared by other jobs before and after.
- A first run of the preparation stage with 4 and 8 songs per batch hung under the job's memory limit and was restarted with 2 songs per batch; a parallel first compilation of numba segfaulted once and was avoided by a warm-up song. No song of the final run was affected (0 errors in 80 songs); batch size changes no output.
- Provenance: generator commit of the README rules `aa2e872`; `compose2.py` gained only the default of the aligner stage (`procs=1, per_proc=6`) afterwards.

## 10. Reproduce

```
W=with-corpus  # owner wrapper; NUMBA_CACHE_DIR must point to a warmed directory; CTC_VENV = environment of experiments/DR-EX09-st3a/requirements-ctc.txt
C=experiments/DR-EX12-composition/compose2.py
DR_EX12_BATCH=2 $W uv run --project product/prep python $C prep 695-pr2-dev275 --limit 1      # warm-up, one process
DR_EX12_BATCH=2 $W uv run --project product/prep python $C prep 695-pr2-dev275 --limit 80     # resumable, seeded order
$W uv run --project product/prep python $C ctc 695-pr2-dev275 --limit 18                       # eval-only, 6 songs per chunk
$W uv run --project product/prep python $C arms 695-pr2-dev275
$W uv run --project tools python -m usn.chainscore run --run-id dr-ex12-v2 --gen-run 695-pr2-dev275 \
    --split-version v2 --manifest $USN_WORK_DIR/manifests/corpus-v2.jsonl
$W uv run --project tools python -m usn.chainscore report --run-id dr-ex12-v2 --out docs/evidence/reports/dr-ex12-pr2-arms.json
$W uv run --project tools python experiments/DR-EX12-composition/paired.py dr-ex12-v2 docs/evidence/reports/dr-ex12-pr2-paired.json pr2 ctc-lines,ctc-gate,ctc-rsyl
$W uv run --project tools python -m usn.chainscore recompute docs/evidence/reports/dr-ex12-pr2-arms.json   # {"ok": true}
# profile (quiet host, RC-SIM host lock):
$W uv run --project product/prep python experiments/DR-EX12-composition/profile.py run 695-pr2-profile
$W uv run --project product/prep python experiments/DR-EX12-composition/profile.py report 695-pr2-profile > docs/evidence/reports/dr-ex12-pr2-profile.json
```

PR 1:

```
W=with-corpus  # owner wrapper; NUMBA_CACHE_DIR must point to a fresh directory
DR_EX12_BATCH=4 $W uv run --project product/prep python experiments/DR-EX12-composition/compose.py 695-comp-dev275   # resumable
$W uv run --project tools python -m usn.chainscore run --run-id dr-ex12-v1 --gen-run 695-comp-dev275 \
    --split-version v2 --manifest $USN_WORK_DIR/manifests/corpus-v2.jsonl
$W uv run --project tools python -m usn.chainscore report --run-id dr-ex12-v1 --out docs/evidence/reports/dr-ex12-arms.json
$W uv run --project tools python experiments/DR-EX12-composition/paired.py dr-ex12-v1 docs/evidence/reports/dr-ex12-paired.json
$W uv run --project tools python -m usn.chainscore recompute docs/evidence/reports/dr-ex12-arms.json   # {"ok": true}
```
