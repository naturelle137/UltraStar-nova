---
id: st2-iter3
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M2-33 (DR-M02 separable part, DR-EX08 iteration 3)
kpis: SP-K2 v3, SP-K3 v3; VM-09; no threshold judged
tool: experiments/DR-EX08-st2 (iter3.py, spike, ADR-0022) + usn.contour, usn.syllabify, usn.metrics, usn.corpus, usn.gt
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), CPU only, shared host (no time or resource value is reported)
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run id st2-iter3; rules and harness committed at b29bd32 before scoring, notes generated at that commit; usn.contour default parameters and pinned libraries as st2-iter2; stems of run st1-l1-dev60; aligned onsets of run st3a-l1; seed of the paired bootstrap 20261205
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX08 iteration 3: segmentation variants and ground-truth ceiling on L1 stems (WP-M2-33)

Aggregates: [st2-iter3.json](st2-iter3.json). Generated notes and per-song rows: `$USN_WORK_DIR/runs/st2-iter3/`. Variants and rules, committed before the sample was scored: [experiment README](../../../experiments/DR-EX08-st2/README.md#iteration-3-wp-m2-33). Previous: [st2-iter2](st2-iter2.md).

All values are DS-DEV comparisons: no F judgement, no L2 claim, no selection (§6). † = uses lyrics and eval-only alignment weights; never a DR-M02 candidate here.

## 1. Result

| Question | Result |
|---|---|
| Hypothesis (a segmentation variant improves SP-K2 or onset F over the st2-iter2 best beyond the paired CI) | Supported, with a small effect. |
| DR-M02 candidate by the decision rule (no selection) | `pyin+med+onset`: onset F +0.0025 [+0.0009, +0.0043] over `pyin+onset` (38 of 59 songs); nothing worse beyond the CI. It keeps the SP-K2 gain of `+med` and the onset gain of `+onset`; over `pyin+med` its SP-K2 difference is +0.0002 [−0.0002, +0.0006]. |
| Realistic syllabification † | `pyin+rsyl`: onset F +0.014 over `pyin+onset`, SP-K2 −0.008 against `pyin+med`. `pyin=rsyl`: SP-K2 +0.033 over `pyin+med`, onset F +0.023 over `pyin+onset`, SP-K3 (i) worse by 4.1 ms. |
| VM-09 ceiling between .txt versions | Not measurable on DS-DEV: 0 independent duplicate pairs (§4.2). VM-09 part skipped. |
| Frame share reachable by the tested sources (oracle, §4.1) | 0.842 [0.824, 0.860] against 0.648 [0.616, 0.681] for pYIN on the Spleeter stem; 0.158 of reference note-frame time is matched by no source. |
| ADR-0013 record | Third iteration. Gains exceed the paired CI, so "two consecutive iterations below noise" is not met. The admissible gain is of no practical size. SP-K6.S not measured. |

## 2. SP-K2 and SP-K3 per variant (n = 59; pYIN, Spleeter stem)

| Variant | SP-K2 match [95 % CI] | exact | octave error | match after offset (diag.) |
|---|---|---|---|---|
| `pyin` (voiced) | 0.671 [0.638, 0.703] | 0.279 | 0.348 | 0.704 |
| `pyin+med` (iter2 best, SP-K2) | 0.679 [0.646, 0.712] | 0.282 | 0.352 | 0.692 |
| `pyin+onset` (iter2 best, onset) | 0.671 [0.638, 0.704] | 0.278 | 0.348 | 0.712 |
| `pyin+med+onset` | 0.679 [0.646, 0.712] | 0.280 | 0.353 | 0.718 |
| `pyin+rsyl` † | 0.671 [0.638, 0.704] | 0.279 | 0.348 | 0.711 |
| `pyin=rsyl` † | 0.712 [0.685, 0.738] | 0.265 | 0.381 | 0.716 |
| `pyin+med+onset+rsyl` † | 0.679 [0.646, 0.712] | 0.280 | 0.353 | 0.721 |

| Variant | SP-K3 (i) median over songs, ms [95 % CI] | SP-K3 (ii) median over songs, ms [95 % CI] | onset F [95 % CI] | precision / recall | generated ÷ reference notes |
|---|---|---|---|---|---|
| `pyin` | 62 [55, 76] | 35 [25, 50] | 0.358 [0.332, 0.383] | 0.33 / 0.40 | 1.22 |
| `pyin+med` | 67 [56, 78] | 39 [23, 53] | 0.358 [0.332, 0.383] | 0.33 / 0.40 | 1.21 |
| `pyin+onset` | 58 [48, 69] | 39 [30, 57] | 0.376 [0.349, 0.402] | 0.32 / 0.46 | 1.42 |
| `pyin+med+onset` | 58 [50, 68] | 38 [29, 54] | 0.379 [0.352, 0.404] | 0.33 / 0.46 | 1.43 |
| `pyin+rsyl` † | 57 [49, 66] | 36 [30, 54] | 0.390 [0.364, 0.416] | 0.33 / 0.48 | 1.47 |
| `pyin=rsyl` † | 64 [57, 77] | 43 [31, 55] | 0.399 [0.369, 0.429] | 0.43 / 0.38 | 0.89 |
| `pyin+med+onset+rsyl` † | 56 [48, 63] | 38 [32, 49] | 0.391 [0.366, 0.416] | 0.32 / 0.51 | 1.60 |

`pyin`, `pyin+med` and `pyin+onset` reproduce the st2-iter2 values. Syllable cue for 58 of 59 songs.

## 3. Paired differences to the st2-iter2 best

SP-K2 match against `pyin+med`; onset F, SP-K3 (i) and (ii) against `pyin+onset` (README rule 3). SP-K2 and onset F: mean per-song difference (higher is better). SP-K3: median per-song difference in ms (lower is better). 95 % song-bootstrap CI; ▲ CI wholly on the better side, ▼ wholly on the worse side; in brackets the number of songs that are better. Differences to `voiced` and to the other best: [st2-iter3.json](st2-iter3.json) `paired`.

| Variant | SP-K2 match | onset F | SP-K3 (i), ms | SP-K3 (ii), ms |
|---|---|---|---|---|
| `pyin+med+onset` | +0.0002 [−0.0002, +0.0006] (23) | **+0.0025 [+0.0009, +0.0043]** ▲ (38) | +0.0 [−0.4, +0.5] (25) | +0.0 [−0.2, +0.4] (28) |
| `pyin+rsyl` † | −0.0076 [−0.0092, −0.0061] ▼ (2) | **+0.0138 [+0.0074, +0.0202]** ▲ (41) | **−1.2 [−2.4, −0.4]** ▲ (40) | −0.4 [−2.6, +1.5] (32) |
| `pyin=rsyl` † | **+0.0330 [+0.0161, +0.0497]** ▲ (38) | **+0.0225 [+0.0075, +0.0373]** ▲ (40) | +4.1 [+0.8, +9.8] ▼ (22) | +4.3 [−12.1, +17.7] (27) |
| `pyin+med+onset+rsyl` † | **+0.0005 [+0.0000, +0.0011]** ▲ (31) | **+0.0149 [+0.0102, +0.0197]** ▲ (48) | **−1.7 [−2.6, −0.9]** ▲ (41) | +1.0 [−0.8, +2.7] (25) |

Reading:

- Combining `+med` and `+onset` adds the two known gains and little else.
- Realistic syllabification keeps most of the iteration-2 known-split cue where it adds cuts (`+rsyl` onset F 0.390, `+syl` of st2-iter2 0.393) and less where syllables define the notes (`=rsyl` SP-K2 0.712 and onset F 0.399, `=syl` 0.728 and 0.425). Both iterations take word boundaries and word onsets from the .txt-based alignment, so both stay optimistic.

## 4. VM-09 ground-truth ceiling

### 4.1 Frame share (not a KPI)

Share of reference pitched-note frames matched within ±1 semitone, octave-folded; mean over 59 songs. "reliable" counts a frame only where the source calls it voiced; "any" ignores the voicing decision.

| Source | reliable [95 % CI] | any [95 % CI] |
|---|---|---|
| Spleeter `pyin` | 0.648 [0.616, 0.681] | 0.705 [0.677, 0.733] |
| Spleeter `praat` | 0.642 [0.612, 0.671] | 0.642 [0.612, 0.672] |
| Spleeter `harvest` | 0.605 [0.574, 0.636] | 0.608 [0.577, 0.639] |
| Spleeter `swiftf0` † | 0.575 [0.541, 0.609] | 0.703 [0.677, 0.728] |
| htdemucs `pyin` † | 0.665 [0.630, 0.698] | 0.720 [0.691, 0.749] |
| umxhq `pyin` † | 0.665 [0.631, 0.696] | 0.716 [0.688, 0.744] |

| Union (oracle: a frame counts when any source matches) | share [95 % CI] | minus Spleeter `pyin` reliable [95 % CI] | matched by no source |
|---|---|---|---|
| four estimators, Spleeter, reliable | 0.762 [0.736, 0.788] | +0.114 [+0.102, +0.128] | 0.238 |
| four estimators, Spleeter, any | 0.808 [0.788, 0.828] | +0.160 [+0.144, +0.177] | 0.192 |
| all six sources, reliable | 0.795 [0.770, 0.818] | +0.146 [+0.133, +0.161] | 0.205 |
| all six sources, any † | 0.842 [0.824, 0.860] | +0.193 [+0.174, +0.215] | 0.158 |

What this bound is and is not:

- It is the best result of a selector that knows the reference and picks per frame among these sources. No method without the reference reaches it by construction.
- It is inflated by chance hits: ±1 semitone with octave folding accepts 3 of 12 pitch classes, so every added source can match by accident. The size of this effect was not measured.
- It is a frame share, not SP-K2. SP-K2 counts time covered by notes, which also fills frames inside a note (`pyin`: 0.671 against 0.648). It is therefore no strict upper bound of SP-K2; README rule 6 reads it as the ceiling of the pYIN SP-K2 match, which holds only approximately.
- It says nothing about the error of the .txt reference itself.

### 4.2 Between two .txt versions

Search inside the 279 DS-DEV songs (same audio hash, or same normalised folder name with durations within 2 s): 2 candidate pairs. In both, every matched onset is identical and one version's onsets are all contained in the other, so they are one chart in two forms, not independent versions. Independent pairs: 0, below the 5 that VM-09 requires. No ceiling value; held-out songs were not read.

## 5. What is known about the gap `[HYPOTHESIS]`

- Choosing better among the tested estimators and stems has at most the room of §4.1, less the chance hits.
- Segmentation moves SP-K2 by 0.01 or less without lyrics, and by about 0.03 with the optimistic lyric cue.
- How much of the rest is reference error stays unknown: the corpus has no independent duplicate charts in DS-DEV.

## 6. Selection bias, limits and deviations

- Selection bias (KPI-G40): the st2-iter2 bests were chosen on this same sample, and no multiplicity correction is applied. The `+med+onset` gain over `pyin+onset` is small enough that it may not repeat. Only a held-out run can confirm a variant.
- Cue and filter constants are those of iteration 2; nothing was tuned.
- Deviations after the rules commit, none touching the scored notes or frame counts: the duplicate-pair search first kept only single-voice songs, a restriction the rules do not contain (removed); the same-chart exclusion of §4.2 was added after seeing the pair values, applying the word "independent" of rule 6 (b); the report prints no pair values.
- `+med+onset` takes the part pitch from a median filter over the gated voiced frames; `+med` forms its notes from the filter over pYIN's voiced runs.
- Before the rules commit the harness ran on synthetic data only. After it, a one-song run (first song by id) checked runtime; no rule changed.
- .txt timing and pitch errors bound every value. English-heavy sample (47 of 59); duets not measured. Stems and their limits: [st2-l1](st2-l1.md) §6.
- No new third-party item: libraries, models and eval-only status as in iteration 2 ([third-party](../../legal/third-party.md)).

## 7. Recommendations `[PROPOSAL]`

1. DR-M02 may carry `pyin+med+onset` as its segmentation candidate; more cue combinations of this family are not the next lever.
2. Lyric-informed note formation (`=rsyl`) is the larger lever. It needs admissible alignment weights and a run with word timing that does not come from the .txt, before it counts.
3. A ground-truth ceiling needs independently made charts of the same recording from outside DS-DEV, or a second annotation; without it the SP-K2 Q cap of metrics.md stays open.

## 8. Reproduce

Commands: [experiment README](../../../experiments/DR-EX08-st2/README.md#reproduce-host-not-usn-dev-adr-0021). No weights, audio, lyrics or per-song rows are committed.
