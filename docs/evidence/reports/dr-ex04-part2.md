---
id: dr-ex04-part2
evidence: ML-E2 (DS-SYN and DS-REC-R v1 through AT-02, RC-DEV) + ML-E4 (CPU share, RC-SIM LC-1, uncalibrated profile)
wp: WP-M2-21 (DR-N11, DR-EX04 part 2)
kpis: TL-K4.S (F: RPA ≥ 0.98 synthetic, ≥ 0.90 sung, `[HYPOTHESIS]`), TL-K3.S, KPI-01.FB (detector part), CPU share; metrics.md TL-K4 v1, TL-K3 v1 (usn.metrics stamps)
tool: experiments/DR-EX04-live-pitch (spike, ADR-0022; part2.py, bench.rs), usn.metrics, usn.productrun, usn-audio AT-02, usn-rcsim (profile rc-sim/0.2-uncalibrated)
stamps: capture run dr-ex04-p2-cap-a; eval run dr-ex04-p2-eval-a; DS-REC-R v1 ([record](ds-rec-r-v1.md)); product pitch crate usn-pitch 0.1.0 (release build)
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2); not a quiet host during capture (accuracy only, capture checked sample by sample, §2)
data: no corpus read; DS-REC-R v1 files under USN_WORK_DIR derive from DS-GATE-C songs (M1-R1). Recordings, captures and per-frame outputs stay under USN_WORK_DIR
---

# DR-EX04 part 2: live-pitch methods on DS-SYN and DS-REC-R v1

Rules, parameters and frame treatment were committed before any method was scored on DS-REC-R: [experiment README P2.1–P2.5](../../../experiments/DR-EX04-live-pitch/README.md). Machine-readable results: [dr-ex04-part2.json](dr-ex04-part2.json). Part 1: [dr-ex04-part1](dr-ex04-part1.md).

## 1. Verdict

TL-K4.S F judged on the point estimate (KPI-G06): DS-SYN condition `clean-pure`, DS-REC-R reading A (every reference frame). Values: RPA, mean over songs [95 % CI, song-level bootstrap].

| Method | Value class | DS-SYN `clean-pure` (F ≥ 0.98) | DS-REC-R v1 (F ≥ 0.90) | Both |
|---|---|---|---|---|
| `usn-pitch` walking skeleton (product pitch log) | TL-K4.S procedure | 0.950 [0.920, 0.970] **fail** | 0.878 [0.855, 0.906] **fail** | fails |
| `mpm` | diagnostic (prototype) | 0.992 [0.990, 0.995] pass | 0.917 [0.903, 0.935] pass | **qualifies** |
| `yin` | diagnostic (prototype) | 0.985 [0.974, 0.991] pass | 0.910 [0.892, 0.931] pass (CI lower bound below F) | **qualifies** |
| `acf` | diagnostic (prototype) | 0.686 [0.642, 0.717] fail | 0.561 [0.545, 0.585] fail | fails |
| `pyin` (non-causal, not a candidate) | diagnostic (prototype) | 0.919 [0.777, 0.991] fail | 0.861 [0.838, 0.891] fail | fails |

| Question | Result |
|---|---|
| DR-EX04 hypothesis (a classical method meets F on both sets) | Holds for the MPM and YIN prototypes (diagnostic values). It does not hold for the method in the product |
| Ranking (P2.4) | `mpm` > `yin` > `usn-pitch` > `acf` on paired DS-REC-R RPA, each step established per recording and per song (§4) |
| Neural model (F3S-01) | Not evaluated: trigger not met |
| Proposal for DR-AD02 | [ADR-0031](../../decisions/0031-live-pitch-method.md) (proposed): MPM, own native implementation; walking skeleton stays until it is measured in the product |
| Maturity | No level credited |

## 2. Method, injection and deviations

| Topic | Content |
|---|---|
| Methods | `usn-pitch`: product method of DR-N18 (YIN, 40 ms window, 50 frames/s, delay 20 ms). `acf`, `yin`, `mpm`, `pyin`: part 1 prototypes, `detectors.py` unchanged (window 42.7 ms, 10 ms hop; numpy 2.3.4, librosa 1.0.1) |
| Inputs | DS-SYN: part 1 set, 11 songs × 7 conditions (peak 0.5, one WAV per condition). DS-REC-R v1: 15 takes (5 songs × perfect/deviating/poor), manifests validated |
| AT-02, product | each of the 22 stimuli played into a private mono null sink; the release product records from it while singing a silent synthetic song and writes `--usn-pitch-log` (headless; product playback to a second null sink) |
| Capture check | recorder on the same monitor, 22 of 22 on the first attempt: gain 1.000000, 0 quantum blocks with residual RMS > 0.03, largest sample residual 0.0022 (0 for most stimuli); 0 capture xrun events |
| Product alignment | WAV sample 0 located in the product's frame grid from its own frames; at that offset every product frame (100 %, all 22 stimuli) has the identical f0 of the native `usn-pitch` command on the WAV. No truth enters the alignment |
| **Deviation, prototypes** | not in the product: they read the stored AT-02 capture, aligned by cross-correlation, and no product per-frame log exists. Their TL-K4.S values are **diagnostic** |
| Latency compensation | product frames: stamped at the window centre, none added; prototypes: W/2 = 21.33 ms; pYIN: centred |
| Truth | DS-SYN: exact synthesiser f0. DS-REC-R: `usn-reftrack` v1 (pYIN, probability ≥ 0.8), absolute pitch as sung |
| Aggregation | per song (DS-REC-R: mean of three takes), macro over songs, 2000-resample song-level bootstrap (KPI-G08); DS-REC-R has only 5 songs |

## 3. TL-K4.S

### 3.1 DS-REC-R v1: reading A (judged) with companion values

| Method | RPA (A) [CI] | RPA folded | octave error | voicing recall | voicing false alarm (C) | RPA B [CI] | RPA C [CI] |
|---|---|---|---|---|---|---|---|
| `usn-pitch` | 0.878 [0.855, 0.906] | 0.886 | 0.008 | 0.895 | 0.032 | 0.989 [0.981, 0.995] | 0.885 [0.854, 0.912] |
| `yin` | 0.910 [0.892, 0.931] | 0.918 | 0.008 | 0.926 | 0.029 | 0.990 [0.982, 0.996] | 0.947 [0.929, 0.962] |
| `mpm` | 0.917 [0.903, 0.935] | 0.921 | 0.004 | 0.922 | 0.027 | 0.998 [0.997, 0.999] | 0.969 [0.960, 0.978] |
| `acf` | 0.561 [0.545, 0.585] | 0.758 | 0.196 | 0.937 | 0.049 | 0.605 [0.584, 0.628] | 0.556 [0.545, 0.566] |
| `pyin` | 0.861 [0.838, 0.891] | 0.863 | 0.001 | 0.866 | 0.041 | 0.999 [0.998, 0.999] | 0.947 [0.936, 0.959] |

| RPA (A) by take family (mean over the 5 songs) | perfect | deviating | poor |
|---|---|---|---|
| `usn-pitch` | 0.897 | 0.907 | 0.831 |
| `yin` | 0.921 | 0.930 | 0.878 |
| `mpm` | 0.927 | 0.930 | 0.895 |
| `acf` | 0.560 | 0.566 | 0.558 |
| `pyin` | 0.865 | 0.878 | 0.840 |

`mpm` and `yin` are below 0.90 on the `poor` takes; F is judged on the whole set.

### 3.2 Note edges: what the verdict depends on (ds-rec-r-v1.md §4)

| Reading | Content | Effect |
|---|---|---|
| A (judged) | metric as written, all 114,524 reference frames | verdicts of §1 |
| B (sensitivity, never judged) | frames < 40 ms from the ends of their reference voiced run removed | removes 51 % of all reference frames, because high-confidence reference runs are short. All YIN-family and pYIN values rise to 0.989–0.999, so `usn-pitch` and `pyin` would be above 0.90. B is therefore far more than a note-edge filter and is no basis for a verdict |
| C (diagnostic) | exact generator f0 | same pass/fail as A for `usn-pitch` (0.885), `yin`, `mpm`, `acf`; `pyin` 0.947 would pass |

Reading `[HYPOTHESIS]`: for the YIN family the errors on DS-REC-R are mostly voicing at the ends of voiced runs, not wrong pitch (B interior RPA ≥ 0.989, octave error ≤ 0.008). The margin of `mpm` and `yin` above F under A is 1–2 points and smaller than the spread between the readings.

### 3.3 DS-SYN (RPA, mean over 11 songs)

| Method | `clean-pure` (judged) [CI] | `clean-harm` | `vibrato-80` | `low-oct` | `high-oct` | `noise-20dB` | `noise-10dB` |
|---|---|---|---|---|---|---|---|
| `usn-pitch` | 0.950 [0.920, 0.970] | 0.949 | 0.950 | 0.912 | 0.958 | 0.940 | 0.897 |
| `yin` | 0.985 [0.974, 0.991] | 0.985 | 0.984 | 0.957 | 0.974 | 0.982 | 0.950 |
| `mpm` | 0.992 [0.990, 0.995] | 0.992 | 0.992 | 0.955 | 0.966 | 0.990 | 0.951 |
| `acf` | 0.686 [0.642, 0.717] | 0.761 | 0.867 | 0.882 | 0.563 | 0.558 | 0.415 |
| `pyin` | 0.919 [0.777, 0.991] | 0.923 | 0.921 | 0.903 | 0.966 | 0.903 | 0.901 |

| Companion, `clean-pure` | RPA folded | octave error | voicing recall | voicing false alarm | octave error `high-oct` |
|---|---|---|---|---|---|
| `usn-pitch` | 0.950 | 0.000 | 0.960 | 0.032 | 0.003 |
| `yin` | 0.985 | 0.000 | 0.992 | 0.031 | 0.018 |
| `mpm` | 0.992 | 0.000 | 1.000 | 0.028 | 0.026 |
| `acf` | 0.827 | 0.141 | 1.000 | 0.043 | 0.251 |
| `pyin` | 0.919 | 0.000 | 0.929 | 0.035 | 0.026 |

F is passed or failed on `clean-pure` only. The prototype values equal part 1 stream-compensated and offline values where part 1 has them, now through AT-02 (the 3-point loopback loss of part 1 §4 does not occur with sample-exact alignment).

## 4. Paired comparison on DS-REC-R (KPI-G07, reading A; difference X − Y, mean [two-sided 95 % bootstrap])

| X − Y | RPA, per recording (n = 15) | RPA, per song (n = 5) | octave error, per recording | octave error, per song |
|---|---|---|---|---|
| `usn-pitch` − `yin` | −0.0315 [−0.0386, −0.0249] | −0.0315 [−0.0374, −0.0241] | −0.0003 [−0.0006, −0.0000] | −0.0003 [−0.0004, −0.0002] |
| `usn-pitch` − `mpm` | −0.0391 [−0.0501, −0.0290] | −0.0391 [−0.0478, −0.0289] | +0.0042 [+0.0008, +0.0093] | +0.0042 [+0.0010, +0.0082] |
| `yin` − `mpm` | −0.0076 [−0.0124, −0.0031] | −0.0076 [−0.0113, −0.0044] | +0.0045 [+0.0012, +0.0095] | +0.0045 [+0.0013, +0.0085] |

All pairs with `acf` favour the other method by more than 0.31 in RPA (JSON). RPA decides the ranking; the later steps of P2.4 were not needed.

## 5. Timing, delay and CPU share

### 5.1 TL-K3.S (reported, not judged; e = detected − true, matched onsets: median / p95 |e| ms, recall / precision)

| Method (onset rule) | DS-SYN `clean-pure` | DS-REC-R, reference onsets | DS-REC-R, generator onsets (diagnostic) |
|---|---|---|---|
| `usn-pitch` (product: voiced after unvoiced) | 17.0 / 27.0, 0.72 / 1.00 | 11.1 / 29.0, 0.91 / 0.97 | 23.9 / 41.9, 0.98 / 1.00 |
| `yin` (part 1 rule) | 8.0 / 18.0, 0.93 / 0.88 | −0.3 / 16.0, 0.84 / 0.95 | 10.9 / 24.9, 0.88 / 0.95 |
| `mpm` (part 1 rule) | 5.5 / 18.0, 0.92 / 0.89 | −2.3 / 16.0, 0.86 / 0.97 | 9.0 / 23.5, 0.91 / 0.98 |
| `acf` (part 1 rule) | 1.3 / 68.0, 0.99 / 0.18 | −9.4 / 29.5, 0.99 / 0.26 | 1.2 / 28.8, 1.00 / 0.25 |
| `pyin` (part 1 rule) | −7.6 / 16.7, 0.63 / 0.87 | −18.5 / 30.7, 0.77 / 0.95 | −7.5 / 17.0, 0.82 / 0.97 |

Onsets are the frames flagged by each method, not scoring-engine onsets. The two onset rules differ, so recall and precision are not a pure method property; the product rule finds no onset inside a voiced run (pitch change without a gap). Reference onsets are not all note starts (ds-rec-r-v1.md F5).

### 5.2 KPI-01.FB detector part and algorithmic delay

Time from a true onset (60 onsets after ≥ 100 ms silence, DS-SYN `clean-harm`) to the arrival of the first frame within 50 cents; direct streaming, no transport, capture buffer or render path. None missed.

| Method | algorithmic delay | median ms [CI] | p95 ms | max ms |
|---|---|---|---|---|
| `usn-pitch` | 20 ms (40 ms window), 20 ms frame step | 35.0 [33.3, 40.0] | 45.0 | 47.5 |
| `yin` | 21.3 ms (42.7 ms window), 10 ms step | 27.7 [26.0, 27.7] | 32.7 | 33.3 |
| `mpm` | idem | 25.2 [22.7, 26.0] | 30.2 | 32.7 |
| `acf` | idem | 55.6 [52.7, 57.2] | 119.3 | 122.7 |

pYIN has no streaming path. KPI-01.FB itself (tone onset to pitch-indicator presentation) is not measured here.

### 5.3 CPU share in RC-SIM LC-1

Native `usn-pitch` (release rlib of the product crate, `bench.rs`): 10 ms blocks over 120 s of DS-SYN `clean-harm`, one thread, inside `usn-rcsim run --lc LC-1` (rc-sim/0.2-uncalibrated). Share of one core per audio second; the loop excludes WAV reading, product capture, frame transport and rendering.

| Run id `dr-ex04-p2-cpu-…` | CPU share % | wall share % | non-scope CPU host / group % (limit 10) |
|---|---|---|---|
| `detect-013604` | 2.14 | 4.27 | 0.6 / 0.1 |
| `detect-023308` | 2.17 | 4.19 | 5.2 / 0.0 |
| `detect-025438` | 2.17 | 4.32 | 3.3 / 1.7 |
| **median, `usn-pitch` native** | **2.17** | **4.27** | |
| `noop-022110`, `noop-024411` (baseline loop) | 0.000 | 0.000 | 1.9 / 0.0, 6.7 / 2.5 |

All five records are valid without scope violation. Attempts started only after a 3 s window with host busy share at most 8 %; two further `noop` attempts left no run record (`020713`: host lock not obtained within 300 s; `025909`: stopped with the retry loop after the planned runs) and carry no value.

| Prototype values from part 1 §5 (unchanged code, profile rc-sim/0.1.2-uncalibrated; **prototype values**, Python/numpy, not comparable with the native figure) | ACF | YIN | MPM | pYIN (offline) |
|---|---|---|---|---|
| CPU share % (wall share %) | 1.41 (2.66) | 1.64 (3.10) | 2.79 (5.26) | 3.77 (7.14) |

All values are far below the stop value of 25 % wall share (P2.1), so CPU share stops no method. A native MPM is unmeasured. RC-SIM is uncalibrated (R-19, R-20).

## 6. Variants tuned on DS-REC-R (**selection-biased**, not candidates)

Voicing threshold of the prototypes loosened; chosen and scored on the same recordings. No F verdict.

| Variant | DS-REC-R RPA (A) [CI] | RPA (C) | voicing false alarm (C) | onset precision (A) | DS-SYN `clean-pure` RPA | voicing false alarm there |
|---|---|---|---|---|---|---|
| `yin` voiced_max 0.3 | 0.923 [0.909, 0.941] | 0.969 | 0.038 | 0.91 | 0.992 | 0.038 |
| `yin` voiced_max 0.5 | 0.930 [0.917, 0.946] | 0.979 | 0.051 | 0.85 | 0.992 | 0.043 |
| `mpm` voiced_min 0.6 | 0.936 [0.927, 0.949] | 0.993 | 0.047 | 0.87 | 0.992 | 0.040 |
| `mpm` voiced_min 0.4 | 0.941 [0.932, 0.952] | 0.995 | 0.059 | 0.83 | 0.992 | 0.048 |

Reading `[HYPOTHESIS]`: the voicing threshold is a lever of 1–3 RPA points, paid with onset precision and false alarms. It needs data that was not used to choose it.

## 7. Limits (R-07, R-35)

- **R-35: DS-REC-R is one synthetic voice** without words, consonants, room or bleed, on 5 songs. Accuracy on it is likely optimistic and says nothing about real singing.
- **Reference.** pYIN-based high-confidence frames; frames hard to track are missing (ds-rec-r-v1.md F4), 12 % of reference frames lie where the generator is silent (F2). The reference tracker shares its algorithm family with the candidates, so agreement may be favoured `[HYPOTHESIS]`.
- **Prototype versus product.** Only `usn-pitch` values follow the TL-K4.S procedure. A native MPM or YIN may differ (window, threshold, frame step, gate). Why `usn-pitch` is below the YIN prototype was not isolated; its window, silence gate and voicing rule differ.
- **AT-02** is the software path only: no converters, microphone, room or device latency. LC-1 playback ran on a silent synthetic song; ML-C2 L4 conditions are not claimed.
- **n.** 5 songs for DS-REC-R, 11 for DS-SYN. The bootstrap with 5 songs is coarse.
- **Register (ADR-0027).** No new item: own code, numpy and librosa as per-call evaluation tooling as in part 1; no weights.

## 8. Hand-off and reproduce

Reproduce: experiment README P2.5. Run ids under `USN_WORK_DIR/runs/`: `dr-ex04-p2-cap-a`, `dr-ex04-p2-eval-a`, `dr-ex04-p2-cpu-*`.

For M2-C04 after DR-AD02: implement the accepted method natively; measure TL-K4.S from the product pitch log with the same stimuli and readings; measure CPU share natively; judge voicing thresholds only on data not used to choose them.
