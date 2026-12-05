---
id: ds-rec-r-v1
evidence: ML-E2 (dataset record DS-REC-R v1)
wp: WP-M2-19 (DR-N24)
kpis: none judged; input of TL-K4.S, TL-K3.S, TL-K6, KPI-10 (AC-P1 rows 3 and 4)
tool: usn-dsrecr (tools/src/usn/dsrecr.py), usn-reftrack (parameter version v1), usn-audio replay (usn.replay/0)
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), PipeWire 1.6.11; not an RC-SIM run
stamps: gate-c/v1 (file sha256 5ba96e14…); corpus manifest sha256 69c49262…; tracker parameters sha256 dd36ff4e…; generator sha256 b2f558f9…; seed 20261205
data: DS-GATE-C song .txt files (note timing and pitch only), read-only through the owner wrapper (M1-R1); no training
---

# DS-REC-R v1: synthetic-voice recordings on DS-GATE-C songs (WP-M2-19)

Per-take record (full hashes, seeds, parameters, spot-check, replay): [ds-rec-r-v1.json](ds-rec-r-v1.json). WAVs, reference truth, replay manifests, replay records and generator truth: `$USN_WORK_DIR/runs/ds-rec-r-v1/` (run id `ds-rec-r-v1`).

## 1. Result

| Item | Result |
|---|---|
| Set | 15 takes on 5 gate-c/v1 songs, each as `perfect`, `deviating`, `poor` (metrics.md DS-REC-R asks ≥ 10 on ≥ 5) |
| Manifests | 15 of 15 validate (`usn.replay/0`) |
| AT-02 replay | 15 of 15 records with 0 detected discontinuities, each on the first attempt (0 failed attempts) |
| Excluded takes | none |
| Reference truth | usn-reftrack v1 per take; spot-check §4 |
| Credit | none claimed; dataset record only. No threshold judged |

## 2. Regeneration

On the host, from the repository root, `W` = owner corpus wrapper (M1-R1):

```sh
W uv run --project tools usn-dsrecr generate   # needs $USN_WORK_DIR/manifests/corpus.jsonl
W uv run --project tools usn-dsrecr track
W uv run --project tools usn-dsrecr replay     # host PipeWire, quiet host
W uv run --project tools usn-dsrecr summary --out docs/evidence/reports/ds-rec-r-v1.json
uv run --project tools usn-audio at02 teardown
```

Inputs: the script, seed 20261205, and the corpus files pinned by `txt_sha256` per song in the JSON; generation stops if the manifest or a `.txt` hash differs. Checked 2026-12-05: a second `generate` + `track` into an empty work directory gave byte-identical WAVs, generator truth, reference truth, replay manifests and spot-check files (15 of each). Hash identity is shown for this host and the locked NumPy version only.

## 3. Content and parameters

- **Song choice.** Seeded order of the gate-c/v1 songs that are single-voice, end their notes within 240 s (bounds replay time) and have a rap/freestyle note share ≤ 5 %; one song per decade first; first five. Not a stratified sample of the corpus; long, duet and rap-heavy songs are absent.
- **Voice.** Additive formant synthesiser written for this WP (own code, EUPL-1.2): harmonics of a time-varying f0 weighted by textbook adult vowel formants (random vowel per note), vibrato, pitch wander, scoop into notes, amplitude swell, high-passed breath noise, noise floor. No third-party voice generator or model, so no new admission under third-party.md (NumPy: registered). Values: `voice` in the JSON.
- **Audio.** 48 kHz 16-bit mono. WAV time = song audio time of the `.txt` (GAP included); the WAV ends 1 s after the last note. Only `normal` and `golden` notes are sung. Each song is moved by whole octaves towards MIDI 60 (`transpose_semitones`); the reference truth is the f0 as sung.
- **Takes.** `families` in the JSON:

| Family | Pitch error per note (SD, cents) | Constant offset (cents) | Notes 2..N semitones off | Notes not sung | Onset error SD (ms) |
|---|---|---|---|---|---|
| perfect | 8 | 0 | 0 % | 0 % | 10 |
| deviating | 45 | −10 | 20 %, N = 2 | 3 % | 60 |
| poor | 90 | −40 | 60 %, N = 6 | 20 % | 150 |

## 4. Reference truth and spot-check

Truth per take: `usn-reftrack` (pYIN frames with probability ≥ 0.8, spectral-flux onsets), parameter version v1. Spot-check without human listening: each reference result is compared with the synthesiser's own f0 contour (10 ms grid) and note onsets, (a) on a seeded sample of 10 frames and 10 onsets per take (seed = take seed; same draw as `usn-reftrack spot-check --seed`), (b) over all frames and onsets. Silent-truth frames count as not within 50 cents in the sample column; the "voiced" columns exclude them.

| Take | Reference frames | On silent truth | Within 50 cents (voiced) % | Median / p95 abs cents | Octave errors | Voiced coverage % | Onsets ref / truth | Onset precision / recall % | Sample: frames within 50 cents, onsets within 50 ms |
|---|---|---|---|---|---|---|---|---|---|
| 1d30cb6e0311.perfect | 9403 | 1315 | 99.9 | 6.54 / 22.4 | 0 | 83.6 | 670 / 651 | 97.2 / 100.0 | 9/10, 10/10 |
| 1d30cb6e0311.deviating | 8328 | 1193 | 99.6 | 6.57 / 23.99 | 0 | 80.0 | 652 / 631 | 95.5 / 99.2 | 8/10, 10/10 |
| 1d30cb6e0311.poor | 5080 | 826 | 99.4 | 6.21 / 26.46 | 15 | 67.7 | 472 / 521 | 99.2 / 95.4 | 9/10, 10/10 |
| d5720ad9b7ba.perfect | 9249 | 766 | 99.6 | 4.22 / 22.88 | 0 | 93.7 | 380 / 292 | 76.8 / 100.0 | 9/10, 8/10 |
| d5720ad9b7ba.deviating | 8289 | 558 | 99.7 | 4.22 / 22.58 | 0 | 89.7 | 350 / 283 | 80.3 / 99.3 | 9/10, 8/10 |
| d5720ad9b7ba.poor | 5783 | 431 | 98.8 | 4.03 / 22.28 | 53 | 85.0 | 230 / 234 | 98.7 / 97.4 | 7/10, 10/10 |
| 2408c96face5.perfect | 7396 | 906 | 99.7 | 5.07 / 27.61 | 0 | 91.2 | 429 / 356 | 83.0 / 100.0 | 9/10, 8/10 |
| 2408c96face5.deviating | 6688 | 710 | 99.8 | 4.67 / 24.38 | 0 | 87.8 | 368 / 345 | 91.3 / 98.0 | 10/10, 7/10 |
| 2408c96face5.poor | 4668 | 519 | 98.8 | 5.19 / 26.89 | 35 | 80.9 | 274 / 285 | 98.9 / 96.5 | 8/10, 10/10 |
| 0800ebc96e7b.perfect | 11032 | 1535 | 99.6 | 4.59 / 28.56 | 0 | 89.7 | 682 / 629 | 92.2 / 100.0 | 8/10, 10/10 |
| 0800ebc96e7b.deviating | 9482 | 1159 | 99.7 | 4.54 / 27.05 | 0 | 84.5 | 616 / 610 | 95.5 / 97.0 | 8/10, 10/10 |
| 0800ebc96e7b.poor | 5766 | 812 | 98.6 | 4.71 / 29.49 | 53 | 71.8 | 447 / 503 | 99.8 / 93.6 | 10/10, 10/10 |
| 361afc076bbc.perfect | 9371 | 1222 | 99.4 | 5.06 / 28.53 | 0 | 94.9 | 510 / 451 | 88.4 / 100.0 | 8/10, 10/10 |
| 361afc076bbc.deviating | 8483 | 1002 | 99.2 | 4.95 / 27.76 | 10 | 92.5 | 473 / 437 | 92.0 / 99.8 | 8/10, 8/10 |
| 361afc076bbc.poor | 5506 | 770 | 98.1 | 5.04 / 31.52 | 73 | 83.3 | 343 / 361 | 99.4 / 97.2 | 7/10, 10/10 |

Findings:

| ID | Finding | Consequence for consumers (M2-C11, M2-C05) |
|---|---|---|
| F1 | Pitch agrees: 98.1–99.9 % of reference frames with voiced generator truth lie within 50 cents; median error 4–7 cents. In the seeded samples, 127 of the 128 frames with voiced truth are within 50 cents (22 of 150 sampled frames fall on silent truth) and 139 of 150 onsets are within 50 ms. | Usable as reference f0 for TL-K4.S. |
| F2 | 13,724 of 114,524 reference frames (12.0 %) lie where the generator is silent; all are within 40 ms of a voiced sample (analysis window smear at note edges). | A live method that is silent there is not necessarily wrong. TL-K4.S evaluation has to state how note edges are treated. |
| F3 | Octave errors occur in all five `poor` takes (15–73 frames) and in one `deviating` take (10 frames); none in `perfect`. | Small reference error floor; cause not analysed. |
| F4 | High-confidence frames cover 68–95 % of voiced truth, least on two `poor` takes (68 %, 72 %). | Frames that are hard to track are missing from the truth, so accuracy against it is optimistic. |
| F5 | Onsets: recall 94–100 % within 50 ms; precision 77–100 %, so some reference onsets are not note starts. | Do not treat every reference onset as a note onset in latency or timing evaluation (TL-K3.S). |

## 5. AT-02 replay

| Take | WAV s | Octave shift (semitones) | Sung / pitched notes | WAV SHA-256 (12) | Truth SHA-256 (12) | Manifest SHA-256 (12) | Record SHA-256 (12) | Discontinuities | Failed replays |
|---|---|---|---|---|---|---|---|---|---|
| 1d30cb6e0311.perfect | 226.1 | -24 | 651 / 651 | 0b26f198c5b3 | 917f0cdef037 | 6a6a74d8ec2c | 4bee160ef537 | 0 | 0 |
| 1d30cb6e0311.deviating | 226.1 | -24 | 631 / 651 | 40cae1f5826b | 2521228618de | 668c34399015 | ae6f16679976 | 0 | 0 |
| 1d30cb6e0311.poor | 226.1 | -24 | 521 / 651 | 4941cc018545 | 18d8327d0e7c | 914be01c1333 | 684aaa99191f | 0 | 0 |
| d5720ad9b7ba.perfect | 194.4 | -12 | 292 / 292 | 4eb33ea690f1 | 79d553f9b404 | 9ce46ba0354a | 5c0faf5f2e93 | 0 | 0 |
| d5720ad9b7ba.deviating | 194.4 | -12 | 283 / 292 | 65ca8aefdc25 | 7c93b4f3902d | 9a5c13f9af4b | 5a8b27ffabd8 | 0 | 0 |
| d5720ad9b7ba.poor | 194.4 | -12 | 234 / 292 | 9bb2307d77e2 | 9c808f283ed3 | 674cac9ca841 | 03a4e4d4e1df | 0 | 0 |
| 2408c96face5.perfect | 219.1 | 0 | 356 / 356 | eb7668b05201 | b22c7ec1113b | 60987ea1f6dc | 8df6d4499803 | 0 | 0 |
| 2408c96face5.deviating | 219.3 | 0 | 345 / 356 | 6509903b9b93 | de8def4f513d | a2d0221ab51d | d594e303f6c4 | 0 | 0 |
| 2408c96face5.poor | 219.2 | 0 | 285 / 356 | 7b1a4cf393e7 | 3d4065ae7f9f | 5022b916db35 | eb68ff2d7dca | 0 | 0 |
| 0800ebc96e7b.perfect | 214.5 | -24 | 629 / 629 | 78784838abaf | bbd2d2e15cc3 | b63e98bfab3a | 473816840ae5 | 0 | 0 |
| 0800ebc96e7b.deviating | 214.5 | -24 | 610 / 629 | a86b4d21ec9d | 579683cc2628 | 035305dacee8 | 4eef95306336 | 0 | 0 |
| 0800ebc96e7b.poor | 214.5 | -24 | 503 / 629 | 9b7f809376bd | cd3e6ac14f74 | 12d66bc70bcf | 689880382745 | 0 | 0 |
| 361afc076bbc.perfect | 225.7 | 0 | 451 / 451 | 1e4a37f5ead8 | a6ddc8e132ad | f311a16e58d4 | 06666c43ebed | 0 | 0 |
| 361afc076bbc.deviating | 225.7 | 0 | 437 / 451 | 5a41ac797b86 | 3b7143bbced2 | 83c3f195e55f | a1cbc446b642 | 0 | 0 |
| 361afc076bbc.poor | 225.7 | 0 | 361 / 451 | 62087e126026 | f2bd4938742a | 3a19cff00d26 | 8cfd8b0640cb | 0 | 0 |

- Driver: `usn-audio replay` through the `usn_at02_mic` null sink, mono, quantum 1024. Capture offset 28,672–30,720 samples (includes the 0.5 s lead of the driver). The module was unloaded afterwards.
- Detector limit: a quantum block counts as discontinuity when the aligned capture differs from the WAV by RMS > 0.03; small glitches and gaps in near-silent passages can escape. It is not a backend xrun counter. `delay_ms` is not requested (mono).
- Host condition: the HQ job ran with a quiet-host reservation. Window 15:28–16:13 CET (2026-12-05, 45 min bound); takes 1–9 ran inside it, take 10 straddled its end, takes 11–15 ran under normal scheduling. Jobs already running at the window start continued. 1-minute load average on 20 CPUs, sampled irregularly during the replay (147 samples): median 3.1, 90th percentile 13.7, maximum 21.4. The host was therefore not idle throughout; the acceptance basis is the per-take detector result, and no performance figure is taken from these runs.

## 6. Source realism (R-35)

- One synthetic voice. No words, consonants, formant transitions, room, microphone, bleed or other singers; vowels change per note at random. Vibrato, drift and breath are modelled with fixed distributions.
- Errors of the `deviating` and `poor` families are drawn per note from simple distributions; real singers err in correlated ways (phrases, register limits, late entries).
- Accuracy and scoring results on this set (TL-K4.S, TL-K6, ML-C2/ML-C3 L2) are therefore likely optimistic and do not show behaviour on real singing. Follow-up per R-35: singing datasets (OQ-16, DR-DS03), comparison on real vocal stems where available, owner acceptance at the ML-P2 gate.
- No human listened to the takes; audible realism is unjudged.

## 7. Use notes

- Score against the classic `.txt` of the song ID. UltraStar scoring ignores the octave; a consumer that compares absolute pitch must apply `transpose_semitones`.
- DS-GATE-C songs and these takes never enter training (M1-R1).
- The generator truth (`*.synth.json`) is a diagnostic; the DS-REC-R reference truth is the `usn-reftrack` result (metrics.md DS-REC-R).
