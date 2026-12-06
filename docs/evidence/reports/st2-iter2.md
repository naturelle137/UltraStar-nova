---
id: st2-iter2
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M2-24 (DR-M02 separable part, DR-EX08 iteration 2)
kpis: SP-K2 v3, SP-K3 v3 (metrics.md 0.12); no threshold judged
tool: experiments/DR-EX08-st2 (iter2.py, spike, ADR-0022) + usn.contour, usn.metrics, usn.corpus, usn.gt
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), CPU only, shared host (no time or resource value is reported)
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run id st2-iter2; rules committed at 3adbd59 before scoring; notes generated at 3adbd59 (1 song) and d29bdf2 (58 songs; only the host-lock poll interval differs); usn.contour default parameters sha256 8c73ed6c…; librosa 0.11.0, NumPy 2.5.5, praat-parselmouth 0.4.7 (Praat 6.1.38), pyworld 0.3.5, swift-f0 0.3.0 (model hash in experiments/DR-EX08-st2/models.sha256); stems of run st1-l1-dev60; syllable cue from run st3a-l1; seeds: KPI bootstrap 1, paired bootstrap 20261205
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX08 iteration 2: f0 estimate and note segmentation on L1 stems (WP-M2-24)

Aggregates: [st2-iter2.json](st2-iter2.json). Generated notes and per-song rows: `$USN_WORK_DIR/runs/st2-iter2/`. Variants and rules, committed before the sample was scored: [experiment README](../../../experiments/DR-EX08-st2/README.md#rules-committed-before-the-sample-was-scored). Baseline: [st2-l1](st2-l1.md).

All values are DS-DEV comparisons of many variants: no F judgement, no L2 claim, no selection (§7). † = eval-only or optimistic variant, never a DR-M02 candidate here.

## 1. Result

| Question | Result |
|---|---|
| How far does a better f0 estimator move SP-K2/SP-K3 from `voiced`? | Not upwards. Praat −0.041 and WORLD Harvest −0.060 in SP-K2 match (paired, CI below zero); neither moves onset F or SP-K3 (i)/(ii) beyond the CI. SwiftF0 (eval-only) −0.118. |
| How far does a better stem move them (eval-only upper reference)? | pYIN on htdemucs +0.017 and on umxhq +0.016 SP-K2; onset F +0.017 on htdemucs only. |
| How far does segmentation move them (admissible cues)? | Small: onset F +0.012 (`pyin+dip`) to +0.020 (`praat+med`) on a base of 0.358; SP-K2 +0.008 (`pyin+med`); SP-K3 (i) −2.4 ms (`pyin+onset`, paired median). |
| Known-lyrics syllable cue † (optimistic bound) | `pyin=syl`: SP-K2 +0.057, onset F +0.067; SP-K3 (i)/(ii) not beyond the CI. |
| Hypothesis (a second admissible estimator or an added onset cue improves SP-K2 or onset F beyond the paired CI) | Estimator part: not supported. Onset-cue part: supported for onset F, with small effects. |
| DR-M02 candidates by the decision rule (no selection) | `pyin+med`, `pyin+onset`, `pyin+dip`, `praat+med`, `praat+onset`, `praat+dip` (§4). |
| `usn.contour` default | Changed to pYIN's voicing decision plus the RMS gate; `usn.pipeline` pins the former gate until its note grouping can take it (§8, TD-004). |
| ADR-0013 record | Second iteration. Gains exceed the paired CI, so "two consecutive iterations below noise" is not met. SP-K6.S not measured. |

## 2. Method

- **Sample.** The 59 single-voice songs of the st2-l1 sample; reference notes of the curated .txt.
- **Reference variant.** pYIN on the Spleeter stem with the `usn.contour` default, which is pYIN's own voicing decision plus the RMS gate (`min_probability` 0): variant `voiced` of st2-l1. Recomputed here; SP-K2 match 0.671, onset F 0.358 and SP-K3 (i)/(ii) 62/35 ms equal the st2-l1 values.
- **Estimators** in the unchanged note formation: [Praat](https://github.com/YannickJadoul/Parselmouth) autocorrelation (GPL, admissible), [WORLD Harvest](https://github.com/mmorise/World) (admissible), [SwiftF0](https://github.com/lars76/swift-f0) (eval-only: [training data](https://github.com/lars76/swift-f0-training) CC BY-NC-SA). Library defaults, nothing tuned.
- **Segmentations** (Spleeter stem): `+med`, `+onset`, `+dip`, `+syl`, `=syl` as defined in the README rules. Syllable cue for 58 of 59 songs.
- **Stems** htdemucs and umxhq (eval-only, plain segmentation).

## 3. SP-K2 and SP-K3 per variant (n = 59)

Spleeter stem unless named.

### 3.1 SP-K2 pitch

| Variant | SP-K2 match [95 % CI] | exact | octave error | match after offset (diag.) |
|---|---|---|---|---|
| `pyin` (voiced, reference) | 0.671 [0.638, 0.703] | 0.279 | 0.348 | 0.704 |
| `pyin+med` | 0.679 [0.646, 0.712] | 0.282 | 0.352 | 0.692 |
| `pyin+onset` | 0.671 [0.638, 0.704] | 0.278 | 0.348 | 0.712 |
| `pyin+dip` | 0.671 [0.638, 0.703] | 0.279 | 0.348 | 0.704 |
| `pyin+syl` † | 0.671 [0.638, 0.704] | 0.278 | 0.348 | 0.710 |
| `pyin=syl` † | 0.728 [0.700, 0.754] | 0.276 | 0.389 | 0.737 |
| `praat` | 0.630 [0.598, 0.660] | 0.251 | 0.339 | 0.682 |
| `praat+med` | 0.661 [0.629, 0.691] | 0.263 | 0.357 | 0.710 |
| `praat+onset` | 0.630 [0.598, 0.661] | 0.251 | 0.340 | 0.684 |
| `praat+dip` | 0.630 [0.598, 0.661] | 0.251 | 0.339 | 0.681 |
| `praat+syl` † | 0.630 [0.598, 0.661] | 0.251 | 0.339 | 0.683 |
| `praat=syl` † | 0.726 [0.702, 0.750] | 0.257 | 0.404 | 0.738 |
| `harvest` | 0.610 [0.579, 0.641] | 0.252 | 0.312 | 0.647 |
| `harvest+med` | 0.646 [0.615, 0.676] | 0.263 | 0.332 | 0.671 |
| `harvest+onset` | 0.611 [0.579, 0.641] | 0.251 | 0.312 | 0.650 |
| `harvest+dip` | 0.611 [0.579, 0.641] | 0.252 | 0.312 | 0.645 |
| `harvest+syl` † | 0.611 [0.580, 0.642] | 0.252 | 0.312 | 0.649 |
| `harvest=syl` † | 0.730 [0.704, 0.754] | 0.262 | 0.384 | 0.736 |
| `swiftf0` † | 0.553 [0.517, 0.588] | 0.253 | 0.268 | 0.598 |
| `swiftf0+med` † | 0.580 [0.544, 0.616] | 0.264 | 0.283 | 0.625 |
| `swiftf0+onset` † | 0.553 [0.518, 0.588] | 0.252 | 0.268 | 0.598 |
| `swiftf0+dip` † | 0.553 [0.518, 0.588] | 0.253 | 0.268 | 0.597 |
| `swiftf0+syl` † | 0.553 [0.518, 0.588] | 0.253 | 0.268 | 0.599 |
| `swiftf0=syl` † | 0.707 [0.680, 0.731] | 0.284 | 0.363 | 0.726 |
| htdemucs `pyin` † | 0.687 [0.653, 0.721] | 0.287 | 0.358 | 0.720 |
| htdemucs `praat` † | 0.633 [0.599, 0.665] | 0.252 | 0.344 | 0.681 |
| htdemucs `harvest` † | 0.615 [0.580, 0.648] | 0.258 | 0.317 | 0.659 |
| htdemucs `swiftf0` † | 0.601 [0.567, 0.634] | 0.269 | 0.296 | 0.654 |
| umxhq `pyin` † | 0.687 [0.655, 0.718] | 0.291 | 0.355 | 0.713 |
| umxhq `praat` † | 0.637 [0.606, 0.668] | 0.266 | 0.336 | 0.684 |
| umxhq `harvest` † | 0.637 [0.606, 0.667] | 0.269 | 0.328 | 0.666 |
| umxhq `swiftf0` † | 0.603 [0.570, 0.636] | 0.271 | 0.298 | 0.652 |

### 3.2 SP-K3 timing

| Variant | SP-K3 (i) median over songs, ms [95 % CI] | SP-K3 (ii) median over songs, ms [95 % CI] | onset F [95 % CI] | precision / recall | generated ÷ reference notes |
|---|---|---|---|---|---|
| `pyin` (voiced, reference) | 62 [55, 76] | 35 [25, 50] | 0.358 [0.332, 0.383] | 0.33 / 0.40 | 1.22 |
| `pyin+med` | 67 [56, 78] | 39 [23, 53] | 0.358 [0.332, 0.383] | 0.33 / 0.40 | 1.21 |
| `pyin+onset` | 58 [48, 69] | 39 [30, 57] | 0.376 [0.349, 0.402] | 0.32 / 0.46 | 1.42 |
| `pyin+dip` | 59 [52, 69] | 36 [26, 48] | 0.370 [0.344, 0.396] | 0.33 / 0.44 | 1.36 |
| `pyin+syl` † | 56 [48, 63] | 34 [30, 52] | 0.393 [0.367, 0.420] | 0.33 / 0.48 | 1.46 |
| `pyin=syl` † | 56 [51, 61] | 40 [30, 51] | 0.425 [0.392, 0.457] | 0.44 / 0.42 | 0.96 |
| `praat` | 61 [55, 73] | 47 [35, 58] | 0.366 [0.340, 0.394] | 0.33 / 0.42 | 1.32 |
| `praat+med` | 59 [53, 70] | 44 [31, 51] | 0.378 [0.351, 0.405] | 0.34 / 0.44 | 1.34 |
| `praat+onset` | 58 [54, 69] | 48 [38, 61] | 0.376 [0.348, 0.404] | 0.32 / 0.46 | 1.46 |
| `praat+dip` | 59 [53, 68] | 46 [33, 58] | 0.373 [0.346, 0.399] | 0.32 / 0.45 | 1.41 |
| `praat+syl` † | 56 [53, 69] | 49 [36, 60] | 0.390 [0.362, 0.417] | 0.33 / 0.48 | 1.50 |
| `praat=syl` † | 56 [50, 62] | 42 [35, 51] | 0.432 [0.398, 0.464] | 0.43 / 0.43 | 1.00 |
| `harvest` | 65 [59, 78] | 37 [31, 50] | 0.348 [0.329, 0.370] | 0.32 / 0.39 | 1.25 |
| `harvest+med` | 64 [60, 80] | 41 [30, 46] | 0.351 [0.332, 0.371] | 0.32 / 0.39 | 1.24 |
| `harvest+onset` | 57 [55, 71] | 43 [30, 62] | 0.366 [0.344, 0.387] | 0.31 / 0.45 | 1.43 |
| `harvest+dip` | 60 [55, 69] | 36 [30, 50] | 0.360 [0.341, 0.380] | 0.32 / 0.43 | 1.38 |
| `harvest+syl` † | 58 [51, 64] | 43 [33, 59] | 0.381 [0.360, 0.402] | 0.33 / 0.47 | 1.45 |
| `harvest=syl` † | 55 [51, 61] | 40 [33, 51] | 0.428 [0.393, 0.459] | 0.44 / 0.42 | 0.97 |
| `swiftf0` † | 69 [56, 79] | 51 [37, 67] | 0.341 [0.312, 0.369] | 0.34 / 0.35 | 1.02 |
| `swiftf0+med` † | 66 [53, 79] | 41 [31, 58] | 0.359 [0.328, 0.390] | 0.36 / 0.37 | 1.03 |
| `swiftf0+onset` † | 68 [54, 77] | 53 [38, 67] | 0.349 [0.321, 0.378] | 0.34 / 0.38 | 1.13 |
| `swiftf0+dip` † | 68 [53, 76] | 53 [34, 65] | 0.346 [0.318, 0.374] | 0.34 / 0.36 | 1.09 |
| `swiftf0+syl` † | 64 [51, 73] | 52 [40, 64] | 0.364 [0.335, 0.393] | 0.34 / 0.40 | 1.17 |
| `swiftf0=syl` † | 56 [52, 60] | 40 [31, 51] | 0.422 [0.388, 0.454] | 0.44 / 0.41 | 0.94 |
| htdemucs `pyin` † | 64 [52, 79] | 36 [23, 52] | 0.375 [0.346, 0.404] | 0.34 / 0.42 | 1.23 |
| htdemucs `praat` † | 61 [54, 72] | 45 [33, 67] | 0.370 [0.339, 0.402] | 0.33 / 0.43 | 1.32 |
| htdemucs `harvest` † | 63 [56, 70] | 39 [28, 63] | 0.358 [0.331, 0.385] | 0.32 / 0.41 | 1.28 |
| htdemucs `swiftf0` † | 62 [55, 74] | 43 [33, 60] | 0.361 [0.327, 0.395] | 0.34 / 0.39 | 1.16 |
| umxhq `pyin` † | 61 [54, 74] | 36 [24, 53] | 0.355 [0.329, 0.381] | 0.33 / 0.39 | 1.21 |
| umxhq `praat` † | 65 [56, 73] | 45 [33, 62] | 0.354 [0.326, 0.382] | 0.32 / 0.41 | 1.32 |
| umxhq `harvest` † | 65 [61, 74] | 42 [30, 51] | 0.344 [0.321, 0.367] | 0.31 / 0.40 | 1.30 |
| umxhq `swiftf0` † | 67 [58, 78] | 47 [31, 67] | 0.339 [0.309, 0.369] | 0.32 / 0.37 | 1.19 |

## 4. Paired differences to `voiced`

SP-K2 match and onset F: mean per-song difference (higher is better). SP-K3 (i)/(ii): median per-song difference in ms (lower is better). 95 % song-bootstrap CI; ▲ CI wholly on the better side, ▼ wholly on the worse side; in brackets the number of songs that are better.

| Variant − voiced | SP-K2 match | onset F | SP-K3 (i), ms | SP-K3 (ii), ms |
|---|---|---|---|---|
| `pyin+med` | **+0.0081 [+0.0067, +0.0096]** ▲ (58) | -0.0005 [-0.0027, +0.0018] (28) | +0.5 [+0.0, +1.4] (19) | +0.0 [-1.1, +1.1] (29) |
| `pyin+onset` | **+0.0004 [+0.0001, +0.0007]** ▲ (28) | **+0.0182 [+0.0115, +0.0252]** ▲ (44) | **-2.4 [-5.4, -0.7]** ▲ (41) | +1.9 [-4.5, +6.8] (25) |
| `pyin+dip` | **+0.0002 [+0.0000, +0.0004]** ▲ (17) | **+0.0123 [+0.0068, +0.0193]** ▲ (39) | **-1.3 [-2.9, -0.8]** ▲ (43) | +0.2 [-0.7, +0.9] (28) |
| `pyin+syl` † | **+0.0007 [+0.0003, +0.0013]** ▲ (28) | **+0.0351 [+0.0280, +0.0428]** ▲ (52) | **-4.7 [-6.9, -3.6]** ▲ (49) | +0.8 [-2.2, +2.9] (28) |
| `pyin=syl` † | **+0.0571 [+0.0417, +0.0729]** ▲ (49) | **+0.0669 [+0.0481, +0.0867]** ▲ (46) | -4.6 [-10.1, +0.0] (36) | +0.8 [-4.6, +8.9] (26) |
| `praat` | -0.0409 [-0.0509, -0.0304] ▼ (6) | +0.0082 [-0.0072, +0.0240] (31) | +0.8 [-5.5, +7.5] (28) | +15.5 [-7.4, +20.1] (24) |
| `praat+med` | -0.0101 [-0.0195, +0.0001] (18) | **+0.0202 [+0.0077, +0.0330]** ▲ (33) | -1.1 [-5.5, +3.6] (30) | +11.5 [-9.4, +14.3] (25) |
| `praat+onset` | -0.0406 [-0.0507, -0.0300] ▼ (6) | **+0.0178 [+0.0006, +0.0355]** ▲ (36) | -0.2 [-7.9, +3.7] (30) | +20.4 [-4.3, +26.5] (23) |
| `praat+dip` | -0.0407 [-0.0509, -0.0301] ▼ (6) | **+0.0147 [+0.0002, +0.0293]** ▲ (38) | -4.5 [-8.5, +2.7] (32) | +14.4 [-7.1, +18.3] (23) |
| `praat+syl` † | -0.0405 [-0.0506, -0.0297] ▼ (6) | **+0.0314 [+0.0160, +0.0463]** ▲ (43) | -7.3 [-11.4, +2.5] (34) | +18.4 [-5.3, +22.7] (24) |
| `praat=syl` † | **+0.0552 [+0.0368, +0.0755]** ▲ (44) | **+0.0742 [+0.0538, +0.0961]** ▲ (46) | -3.6 [-10.3, +0.2] (36) | +3.2 [-4.6, +9.9] (26) |
| `harvest` | -0.0602 [-0.0726, -0.0485] ▼ (8) | -0.0097 [-0.0227, +0.0024] (28) | +3.0 [-1.1, +8.3] (25) | +3.0 [-9.1, +11.4] (27) |
| `harvest+med` | -0.0251 [-0.0374, -0.0129] ▼ (19) | -0.0071 [-0.0193, +0.0046] (28) | +4.0 [-2.3, +6.9] (23) | -1.9 [-3.5, +4.1] (32) |
| `harvest+onset` | -0.0599 [-0.0723, -0.0482] ▼ (8) | +0.0075 [-0.0071, +0.0217] (33) | -0.5 [-7.6, +1.9] (30) | +8.0 [-5.2, +21.9] (26) |
| `harvest+dip` | -0.0601 [-0.0726, -0.0484] ▼ (8) | +0.0019 [-0.0110, +0.0139] (31) | -3.7 [-5.8, +3.6] (33) | +1.2 [-9.7, +7.7] (29) |
| `harvest+syl` † | -0.0598 [-0.0722, -0.0482] ▼ (8) | **+0.0225 [+0.0090, +0.0354]** ▲ (42) | **-5.5 [-9.4, -0.3]** ▲ (38) | +7.0 [-9.9, +13.1] (27) |
| `harvest=syl` † | **+0.0593 [+0.0382, +0.0808]** ▲ (47) | **+0.0694 [+0.0494, +0.0909]** ▲ (46) | -4.2 [-10.3, +1.1] (35) | +3.5 [-6.4, +9.9] (26) |
| `swiftf0` † | -0.1181 [-0.1380, -0.0980] ▼ (4) | -0.0172 [-0.0367, +0.0025] (25) | +4.2 [-4.6, +11.2] (26) | +18.0 [+2.2, +30.1] ▼ (22) |
| `swiftf0+med` † | -0.0904 [-0.1107, -0.0703] ▼ (4) | +0.0011 [-0.0176, +0.0203] (29) | +0.2 [-5.1, +6.6] (29) | +11.8 [+3.7, +17.9] ▼ (22) |
| `swiftf0+onset` † | -0.1180 [-0.1379, -0.0979] ▼ (4) | -0.0089 [-0.0297, +0.0116] (29) | +1.1 [-7.8, +6.2] (29) | +26.8 [+6.3, +32.2] ▼ (21) |
| `swiftf0+dip` † | -0.1181 [-0.1379, -0.0980] ▼ (4) | -0.0120 [-0.0307, +0.0072] (23) | +2.5 [-5.6, +6.3] (28) | +18.0 [+1.7, +24.7] ▼ (22) |
| `swiftf0+syl` † | -0.1178 [-0.1377, -0.0977] ▼ (4) | +0.0060 [-0.0143, +0.0258] (33) | -0.6 [-10.5, +4.9] (30) | +20.5 [+5.1, +29.4] ▼ (22) |
| `swiftf0=syl` † | **+0.0364 [+0.0172, +0.0557]** ▲ (42) | **+0.0638 [+0.0442, +0.0849]** ▲ (46) | **-3.7 [-10.3, -0.0]** ▲ (37) | +1.1 [-4.7, +9.9] (28) |
| htdemucs `pyin` † | **+0.0168 [+0.0103, +0.0233]** ▲ (46) | **+0.0172 [+0.0100, +0.0243]** ▲ (45) | -1.2 [-3.1, +0.0] (36) | -0.0 [-1.1, +0.7] (30) |
| htdemucs `praat` † | -0.0381 [-0.0503, -0.0256] ▼ (12) | +0.0118 [-0.0058, +0.0294] (32) | +1.1 [-6.6, +5.6] (28) | +16.9 [-5.1, +21.3] (24) |
| htdemucs `harvest` † | -0.0560 [-0.0705, -0.0419] ▼ (9) | -0.0002 [-0.0140, +0.0135] (27) | +1.0 [-5.7, +3.8] (28) | +10.0 [-5.1, +12.6] (24) |
| htdemucs `swiftf0` † | -0.0699 [-0.0873, -0.0519] ▼ (8) | +0.0030 [-0.0192, +0.0252] (33) | -1.9 [-8.2, +5.1] (32) | +15.7 [+0.7, +22.1] ▼ (22) |
| umxhq `pyin` † | **+0.0163 [+0.0067, +0.0264]** ▲ (47) | -0.0028 [-0.0108, +0.0051] (24) | -0.2 [-1.6, +1.4] (32) | -0.4 [-2.0, +3.3] (30) |
| umxhq `praat` † | -0.0333 [-0.0463, -0.0203] ▼ (12) | -0.0039 [-0.0201, +0.0130] (27) | +1.7 [-5.3, +4.8] (26) | +10.4 [-8.8, +17.5] (24) |
| umxhq `harvest` † | -0.0339 [-0.0498, -0.0183] ▼ (15) | -0.0141 [-0.0284, -0.0002] ▼ (27) | +3.3 [+0.5, +4.8] ▼ (21) | +2.5 [-4.0, +8.4] (26) |
| umxhq `swiftf0` † | -0.0680 [-0.0862, -0.0489] ▼ (6) | -0.0191 [-0.0384, +0.0009] (23) | +0.6 [-6.2, +8.9] (28) | +13.4 [-6.1, +22.2] (24) |

Candidates under rule 6 and what comes with them:

| Variant | Improves beyond the CI | Worse beyond the CI |
|---|---|---|
| `pyin+med` | SP-K2 +0.0081 (58 songs) | none |
| `pyin+onset` | onset F +0.018; SP-K3 (i); SP-K2 +0.0004 (no practical size) | none |
| `pyin+dip` | onset F +0.012; SP-K3 (i); SP-K2 +0.0002 (no practical size) | none |
| `praat+med` | onset F +0.020 | none (SP-K2 −0.010, CI reaches zero) |
| `praat+onset` | onset F +0.018 (CI from +0.0006) | SP-K2 −0.041 |
| `praat+dip` | onset F +0.015 (CI from +0.0002) | SP-K2 −0.041 |

The Praat rows are compared with `voiced`, so they mix estimator and cue.

## 5. Frame diagnostic (not a KPI)

Share of reference pitched-note time; "match" = within ±1 semitone, octave-folded. Praat and Harvest give no estimate on frames they call unvoiced.

| Stem / estimator | reliable frame | reliable and match | estimate matches, voicing ignored | reliable and match − voiced |
|---|---|---|---|---|
| spleeter `pyin` | 0.826 [0.799, 0.851] | 0.648 [0.616, 0.681] | 0.705 [0.677, 0.733] | reference |
| spleeter `praat` | 0.881 [0.860, 0.901] | 0.642 [0.612, 0.671] | n/a | -0.006 [-0.016, +0.005] (21) |
| spleeter `harvest` | 0.829 [0.801, 0.855] | 0.605 [0.574, 0.636] | n/a | -0.044 [-0.054, -0.033] ▼ (10) |
| spleeter `swiftf0` † | 0.733 [0.698, 0.766] | 0.575 [0.541, 0.609] | 0.703 [0.677, 0.728] | -0.073 [-0.091, -0.056] ▼ (5) |
| htdemucs `pyin` † | 0.844 [0.817, 0.870] | 0.665 [0.630, 0.698] | 0.720 [0.691, 0.749] | **+0.016 [+0.010, +0.023]** ▲ (48) |
| htdemucs `praat` † | 0.879 [0.857, 0.900] | 0.645 [0.613, 0.676] | n/a | -0.003 [-0.015, +0.009] (24) |
| htdemucs `harvest` † | 0.858 [0.831, 0.882] | 0.617 [0.584, 0.650] | n/a | -0.031 [-0.043, -0.019] ▼ (14) |
| htdemucs `swiftf0` † | 0.802 [0.774, 0.830] | 0.623 [0.591, 0.655] | 0.708 [0.682, 0.734] | -0.025 [-0.041, -0.010] ▼ (14) |
| umxhq `pyin` † | 0.845 [0.818, 0.869] | 0.665 [0.631, 0.696] | 0.716 [0.688, 0.744] | **+0.016 [+0.007, +0.026]** ▲ (47) |
| umxhq `praat` † | 0.865 [0.843, 0.886] | 0.644 [0.614, 0.673] | n/a | -0.004 [-0.017, +0.007] (30) |
| umxhq `harvest` † | 0.865 [0.841, 0.889] | 0.630 [0.600, 0.660] | n/a | -0.018 [-0.032, -0.004] ▼ (18) |
| umxhq `swiftf0` † | 0.800 [0.772, 0.827] | 0.621 [0.589, 0.653] | 0.705 [0.679, 0.730] | -0.028 [-0.044, -0.010] ▼ (16) |

Reading:

- Praat calls more reference time voiced than pYIN (0.88 against 0.83) without more matching frames. SwiftF0 at its library threshold calls less voiced (0.73).
- With voicing ignored, pYIN and SwiftF0 match on the same 0.70 of reference note time on the Spleeter stem, and 0.71..0.72 on the better stems. Neither a second estimator nor a better separator moves this share by more than about 0.02. `[HYPOTHESIS]` Much of the remainder is not an estimator error: .txt notes cover consonants, breaths and glides, and .txt timing and pitch carry their own errors. The ground-truth ceiling (VM-09) has not been measured.
- Octave errors stay as large as exact matches or larger for every variant.

## 6. Strata (Spleeter stem, plain segmentation; SP-K2 match / onset F; small classes merged as in split/2; no per-stratum judgement)

| Stratum | n | `pyin` | `praat` | `harvest` | `swiftf0` † |
|---|---|---|---|---|---|
| decade=1970 | 6 | 0.626 / 0.345 | 0.584 / 0.347 | 0.577 / 0.326 | 0.538 / 0.331 |
| decade=1980 | 12 | 0.603 / 0.331 | 0.574 / 0.352 | 0.549 / 0.328 | 0.470 / 0.330 |
| decade=1990 | 10 | 0.672 / 0.335 | 0.646 / 0.376 | 0.606 / 0.359 | 0.578 / 0.361 |
| decade=2000 | 11 | 0.675 / 0.374 | 0.622 / 0.358 | 0.625 / 0.345 | 0.544 / 0.309 |
| decade=2010 | 15 | 0.735 / 0.379 | 0.684 / 0.380 | 0.666 / 0.363 | 0.607 / 0.354 |
| decade=2020 | 3 | 0.742 / 0.413 | 0.692 / 0.379 | 0.655 / 0.380 | 0.632 / 0.361 |
| decade=other | 2 | 0.598 / 0.346 | 0.554 / 0.387 | 0.541 / 0.347 | 0.481 / 0.382 |
| genre=other | 7 | 0.602 / 0.319 | 0.553 / 0.319 | 0.548 / 0.339 | 0.504 / 0.296 |
| genre=pop | 20 | 0.701 / 0.407 | 0.653 / 0.403 | 0.644 / 0.387 | 0.589 / 0.378 |
| genre=rock | 7 | 0.609 / 0.339 | 0.576 / 0.344 | 0.538 / 0.316 | 0.491 / 0.297 |
| genre=schlager | 2 | 0.603 / 0.229 | 0.554 / 0.301 | 0.522 / 0.279 | 0.360 / 0.279 |
| genre=unknown | 23 | 0.690 / 0.344 | 0.656 / 0.362 | 0.630 / 0.334 | 0.571 / 0.341 |
| language=english | 47 | 0.676 / 0.362 | 0.639 / 0.373 | 0.622 / 0.356 | 0.572 / 0.351 |
| language=german | 11 | 0.637 / 0.329 | 0.580 / 0.328 | 0.567 / 0.310 | 0.464 / 0.291 |
| language=other | 1 | 0.773 / 0.502 | 0.729 / 0.458 | 0.569 / 0.432 | 0.597 / 0.438 |
| rap=rap | 5 | 0.568 / 0.279 | 0.543 / 0.294 | 0.513 / 0.311 | 0.487 / 0.287 |
| rap=sung | 54 | 0.680 / 0.366 | 0.638 / 0.373 | 0.620 / 0.352 | 0.559 / 0.346 |
| register=high | 30 | 0.622 / 0.334 | 0.590 / 0.354 | 0.569 / 0.333 | 0.500 / 0.328 |
| register=low | 29 | 0.721 / 0.383 | 0.671 / 0.380 | 0.654 / 0.364 | 0.608 / 0.354 |
| tempo=t1 | 22 | 0.652 / 0.360 | 0.611 / 0.376 | 0.574 / 0.349 | 0.547 / 0.349 |
| tempo=t2 | 23 | 0.661 / 0.347 | 0.625 / 0.354 | 0.628 / 0.347 | 0.527 / 0.329 |
| tempo=t3 | 14 | 0.715 / 0.374 | 0.666 / 0.371 | 0.639 / 0.350 | 0.604 / 0.348 |
| vocal=solo | 59 | 0.671 / 0.358 | 0.630 / 0.366 | 0.610 / 0.348 | 0.553 / 0.341 |

## 7. Selection bias, limits and deviations

- Selection bias (KPI-G40): the reference variant was itself chosen on this sample (st2-l1), and about 30 variants are compared on it on four metrics without a multiplicity correction. Some CIs that touch zero by a small margin will not repeat. Only a held-out run can confirm any variant.
- Cue and filter constants (9-frame median, dip ratio 0.5, onset detector defaults) were fixed before scoring and not tuned. Cues were not combined.
- `+syl` and `=syl` take the number and split of syllables from the reference .txt (timing stripped), which equals the reference note split. Real lyrics input is syllabified differently, so both are upper bounds. The aligner weights are eval-only for now.
- .txt timing and pitch errors bound every value. English-heavy sample (47 of 59); duets not measured. Stems and their limits: [st2-l1](st2-l1.md) §6.
- Before the rules commit the harness ran on synthetic audio only. After it, a one-song run (first song by id) checked runtime; no rule changed afterwards. The full run was interrupted by a restart of the job session and resumed; scored songs are kept per file.

## 8. Effect of the new `usn.contour` default

- Callers of the default chain use pYIN's voicing decision, except `usn.pipeline` (and through it `usn.prepverdict`, `usn.combcmp`, `usn.alignprep`), which pins `min_probability` 0.5 (TD-004).
- Reason for the pin, seen on the two synthetic songs of `usn.combcmp` (seed 1; synthetic, not evidence about real songs): with the default the SP-K2 match rises to 1.0 (from 0.92..1.0), but 10 of 12 combinations fail instead of 4. Note tails close the gaps between lyric lines (`line_count_mismatch`, `incomplete_placement`) and beat-quantised notes overlap (`RC-ASM-NOTE-OVERLAP`). Line grouping and quantisation need work before the chain can take the default.
- Cost: on synthetic white noise the default yields a few short notes with confidence about 0.01 (known-answer test in `tools/tests/test_contour.py`); the former gate yielded none.
- `usn.contourscore` keeps its own cut of 0.5 on reference confidence, so contour scoring still drops the frames the old gate dropped.
- The experiments behind st1-l1 §5, st2-l1 `base` and st3a-l1 `base` pin `min_probability` 0.5 and stay reproducible.

## 9. Recommendations `[PROPOSAL]`

1. DR-M02 keeps pYIN on the stem. A further f0 estimator of the classical family is not the next lever.
2. Next lever is segmentation: test the combination of `+med` and `+onset` as a pre-registered variant, and a syllable-informed segmentation with realistic syllabification of plain lyrics instead of the .txt split.
3. Measure the ground-truth ceiling (VM-09) before further pitch-estimate work, to learn how much of the 0.70 frame share is reachable.
4. Decide in the contour-scoring work whether `usn.contourscore`'s 0.5 cut stays, given that the probability is not calibrated on stems.

## 10. Reproduce

Commands: [experiment README](../../../experiments/DR-EX08-st2/README.md#reproduce-host-not-usn-dev-adr-0021). No weights, audio, lyrics or per-song rows are committed.
