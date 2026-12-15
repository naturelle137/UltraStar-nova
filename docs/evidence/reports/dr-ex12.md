---
id: dr-ex12
evidence: ML-E2 (RC-DEV offline, DS-DEV) — composition of the preparation pipeline under SP-K6.S, milestone PR 1 (mix vs stem input, sequential vs joint)
wp: WP-M4-05 (DR-M20; issue #695), PR 1 of 2
traces: DR-EX12, ML-F10, DR-AD07, DR-AD08, OQ-08, OQ-14, ADR-0013, ADR-0032, ADR-0033, ADR-0034, ADR-0035, SP-K2, SP-K3, SP-K4, SP-K6, ML-C15, TD-004, KPI-G08, KPI-G40, KPI-G42
kpis: SP-K6 version 1, SP-K2 version 3, SP-K3 version 3 (metrics.md 0.15; stamps in the JSON)
tool: `experiments/DR-EX12-composition/compose.py` (arms, per song) + `usn.chainscore` (scoring) + `experiments/DR-EX12-composition/paired.py` (paired comparison)
host: dev PC, host execution, CPU only, 2 threads per song, 4 to 10 songs per batch under the RC-SIM host lock; no timing or resource claim
stamps: split v2 (manifest sha256 2e906d39…); gate list gate-c-v1; RC-DEV; Spleeter ONNX sha256 5e37dba9…; scoring rules v1; generation run `695-comp-dev275`, scoring run `dr-ex12-v1`; order seed `694-chain:20261205` (the population and order of WP-M4-04), bootstrap seed 20261214 (2000 resamples)
data: DS-DEV only, the 275 single-voice songs of WP-M4-04; no DS-HO song (KPI-G40)
---

# Pipeline composition on DS-DEV, PR 1: input and joint decision (WP-M4-05)

Aggregates only: [dr-ex12-arms.json](dr-ex12-arms.json) (`usn.chainscore` aggregation per arm, the format of [sp-k6s-chain-v1](sp-k6s-chain-v1.json)) and [dr-ex12-paired.json](dr-ex12-paired.json) (paired comparison). No lyrics, no song ids, no per-song rows; generated songs hold the reference lyrics and stay under `$USN_WORK_DIR/runs/` (ADR-0021). The rules were committed before the scoring: [experiments/DR-EX12-composition/README.md](../../../experiments/DR-EX12-composition/README.md). No L2 credit, no threshold edited.

## 1. Result

| Question | Result |
|---|---|
| Deciding metric and rule | SP-K6.S in the metrics.md form (chart sung, scored against the generated data); minimum effect: paired song-level median gain >= 0.03 over `seq-stem` with the lower bound of the 95 % bootstrap CI > 0. |
| Baseline reproduced | `seq-stem` median **0.535** [0.521, 0.548] = arm `gated` of [sp-k6s-chain-v1](sp-k6s-chain-v1.md) (0.535). |
| Mix vs stem input | **No effect, clearly worse.** `seq-mix` is 0.338 below `seq-stem` per song at the median (CI [-0.357, -0.327]); all 275 songs are lower. `joint-mix` vs `joint-stem`: -0.335 [-0.355, -0.319]. |
| Sequential vs joint | **No effect.** `joint-stem` minus `seq-stem`: median 0.000 [-0.0002, 0.000], mean -0.003; 82 songs better, 128 worse. `joint-mix` vs `seq-mix`: 0.000. |
| Any arm that reaches the minimum effect | **None.** Fallback of ML-F10 stays: the simplest sequential pipeline on the vocal stem (`seq-stem`). The ADR-0013 verdict of this iteration is "no effect"; the strand stays stopped (§5). |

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
- **Joint decision.** The lyric alignment (the monotone DP of `usn.align`, pairing rule P-2) places a syllable on almost every note, also on notes in instrumental or crowd sections: the number of songs with a note in a chart pause is 208 of 268 in `seq-stem` and the same in `joint-stem` (sp-k6s-chain-v1 §5 for the baseline). Dropping the notes without a syllable removes only continuation notes of held syllables (recall 85.1 % → 76.7 %), not false positives (outside share 8.1 % → 8.3 %). The metrics.md form stays at the median (per-song changes of both signs: 82 songs up, 128 down, mean -0.003), the issue form falls by 0.08 with the lost recall; the cause of the sign split was not investigated. Alignment as a note filter therefore carries no information about "who sings"; this is the property that note-informed alignment (PR 2) has to change.
- **Where the ceiling is.** The metrics.md form of the baseline is 0.21 below its issue form (0.535 vs 0.748): the difference is notes outside the chart (8 % of the note time) and the maximum they enlarge. No composition tested here moves that gap; the lead gate (`stem-clean` → `seq-stem`) moved the metrics.md form by 0.028 (difference of medians; paired 0.020) and the issue form by 0.018.

## 4. Not judged, residual risks

- One definition of "joint": detection and alignment as one decision by pruning after the DP. Other joint formulations (joint note segmentation and text assignment, an acoustic model that sees text and pitch) are PR 2 and later; this report does not generalise from `joint-*` to every joint pipeline.
- The first draft of `joint-*` kept a note without syllable that started within 0.3 s after a kept note; a two-song smoke test (run `smoke695`, not scored) showed that it dropped no note on stem input, so the exemption was removed before any scoring ([README](../../../experiments/DR-EX12-composition/README.md)). Nothing was changed after the first full scoring; no second scoring run exists.
- Known-lyrics condition (reference text without timing), as WP-M4-04: pairing with recognised words (ST3-R, OQ-13) is not in these values. DS-SYN perfect performance, no real singer (SP-K6.R is not measured); DS-DEV is English-heavy (216 of 275); the reference charts have their own errors (R-07). No held-out song (KPI-G40).
- No timing and no resource figure is claimed (the host was shared; the run was restarted twice with smaller batches after memory pressure on the shared host; batch size changes no output; the songs of an interrupted batch were regenerated). The summed SP-K9 profile of the winner is PR 2 (RC-SIM LC-0).
- Provenance: the generation run started at commit 272e02f; `compose.py` gained only the environment variable `DR_EX12_BATCH` afterwards (throughput).

## 5. ADR-0013 record of this iteration and what follows

| Field | Content |
|---|---|
| iteration | DR-EX12 PR 1: input (mix vs stem) x composition (sequential vs joint pruning) |
| serves | TL-P4 / BZ-10 |
| metric, minimum effect | SP-K6.S metrics.md form; paired median gain >= 0.03, CI lower bound > 0 (fixed by the cto before the run) |
| verdict | no arm reaches it; mix input is worse by 0.34; joint pruning is neutral (0.000) |
| consequence | fallback of ML-F10 (simplest sequential pipeline on the stem) stays; DR-AD08 stays at its recorded default; DR-AD07 stays at its default (in-memory model, classic .txt as import/export only): nothing in PR 1 gives a reason against it |
| timebox | 1 of 2 jobs used; PR 2 (note-informed alignment, lyric-informed note formation with the st2-iter3 `=rsyl` lever, eval-only for candidates without admitted weights (ADR-0023), summed resource profile of the winner in RC-SIM LC-0) runs on the same 275 songs, the same metric and the same minimum effect |
| redirect | not named by PR 1: the strand is not exhausted until PR 2 has run. If PR 2 also stays below 0.03, the report names the redirect for the cto (SR-DP03: ML-A2..A4, ML-A8, or continue); the evidence so far points at the generator's notes outside the chart and at note segmentation, not at the composition. [HYPOTHESIS] |
| no L2 credit | ML-C15 stays at its level; ML-C20 L2 gets no credit from this report |

## 6. Reproduce

```
W=with-corpus  # owner wrapper; NUMBA_CACHE_DIR must point to a fresh directory
DR_EX12_BATCH=4 $W uv run --project product/prep python experiments/DR-EX12-composition/compose.py 695-comp-dev275   # resumable
$W uv run --project tools python -m usn.chainscore run --run-id dr-ex12-v1 --gen-run 695-comp-dev275 \
    --split-version v2 --manifest $USN_WORK_DIR/manifests/corpus-v2.jsonl
$W uv run --project tools python -m usn.chainscore report --run-id dr-ex12-v1 --out docs/evidence/reports/dr-ex12-arms.json
$W uv run --project tools python experiments/DR-EX12-composition/paired.py dr-ex12-v1 docs/evidence/reports/dr-ex12-paired.json
$W uv run --project tools python -m usn.chainscore recompute docs/evidence/reports/dr-ex12-arms.json   # {"ok": true}
```
