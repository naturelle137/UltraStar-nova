---
id: st2-l1
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M1-49 (DR-N14, DR-EX08 L1 part)
kpis: SP-K2 v2, SP-K3 v2 (metrics.md 0.10); no threshold judged
tool: experiments/DR-EX08-st2 (spike, ADR-0022) + usn.contour, usn.beatgrid, usn.metrics, usn.corpus, usn.gt
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), CPU only, shared and loaded host (no time or resource value is reported)
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run id st2-l1-dev; generated notes at commits 0d50b88 (8 songs) and 021623b (all others, note model), recompute at ff6036b; usn.contour parameters sha256 base 9ba6a756…, voiced 8c73ed6c…; librosa 0.11.0, NumPy 2.5.5; stems of run st1-l1-dev60 (Spleeter 2stems v1.4.0, SP-A1.3 mask); basic-pitch 0.4.0 (model hash in experiments/DR-EX08-st2/models.sha256); seeds: sample st1:20261204, KPI bootstrap 1, paired bootstrap 20261205
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX08 L1: ST2 transcription baseline on L1 stems (WP-M1-49)

Aggregates: [st2-l1.json](st2-l1.json). Generated notes and per-song rows: `$USN_WORK_DIR/runs/st2-l1-dev/`. Rules written after a one-song smoke test and committed before the sample was scored: [experiment README](../../../experiments/DR-EX08-st2/README.md#decision-rules).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C12 L1 | **Proposed: met.** Pitch contour and note events were produced from the Spleeter vocal stem for 59 of 59 DS-DEV songs; SP-K2 and SP-K3 are measured (§3). No threshold applies at L1. Credit applies with the merge (GOV-V2). |
| DR-EX08 L1 hypothesis (note events with measurable SP-K2/SP-K3) | Supported. |
| Headline (frozen `usn.contour` defaults) | SP-K2 match 0.207; SP-K3 median over songs of the median onset deviation 138 ms, onset F 0.145. Far from the provisional F values (0.80; 100 ms in 80 % of songs: 22 of 59 = 37 %). |
| Main cause | The voicing gate `min_probability` 0.5 rejects most sung frames: a reliable frame exists on 26 % of reference note time, against 83 % with pYIN's own voicing decision (§5). |
| Best diagnostic (`voiced`) | SP-K2 match 0.671 [0.638, 0.703]; 46 of 59 songs within 100 ms; onset F 0.358. Chosen from DS-DEV results: a DR-M02 candidate, not a selection and not an F judgement. |
| Pretrained note model (diagnostic) | Basic Pitch is worse than `voiced` on SP-K2 on 34 of 34 songs and is eval-only (§4). |
| ADR-0013 record | First iteration, no stop criterion met. SP-K6.S not measured (it needs the DR-EX06 oracle chain; L2). ML-A4 is not triggered: no F judgement at L1. |

## 2. Method

- **Sample.** The 60-song stratified DS-DEV sample of [st1-l1](st1-l1.md) (stems exist); 59 single-voice songs used, 1 duet excluded (single lead voice first). English 47, German 11, other 1.
- **Reference.** Notes of the curated .txt (`usn.gt`); SP-K2 over normal and golden notes, SP-K3 over all notes.
- **Sources.** Spleeter vocal stem (primary), `mask` vocal stem (control), mix (lower anchor).
- **Chain.** Mono 44.1 kHz WAV → librosa [pYIN](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html) (22.05 kHz, hop 256, C2–C6) → rule segmentation of `usn.contour` → notes.
- **Variants.** `base`: unchanged defaults (headline). `voiced`: `min_probability` 0, so pYIN's `voiced_flag` plus the RMS gate decide. `+grid` / `+lgrid`: notes snapped to a quarter-beat grid on the mix from `usn.beatgrid` / a constant-tempo line through `librosa.beat.beat_track`. `basicpitch`: [Basic Pitch](https://github.com/spotify/basic-pitch) with library defaults, reduced to one voice.
- **Metrics.** `usn.metrics.sp_k2`, `sp_k3` (WP-M1-17): macro over songs, song-level bootstrap 95 % CI.

## 3. SP-K2 and SP-K3 (n = 59)

### 3.1 SP-K2 pitch (share of reference voiced-note time)

| Source / variant | match [95 % CI] | exact | octave error | match after offset (diag.) | songs ≥ 0.80 |
|---|---|---|---|---|---|
| **Spleeter / base (headline)** | **0.207 [0.179, 0.238]** | 0.098 | 0.102 | 0.192 | 0 |
| Spleeter / voiced | 0.671 [0.638, 0.703] | 0.279 | 0.348 | 0.704 | 9 |
| Spleeter / base+grid | 0.213 [0.185, 0.244] | 0.101 | 0.105 | 0.193 | 0 |
| Spleeter / base+lgrid | 0.218 [0.189, 0.250] | 0.102 | 0.108 | 0.184 | 0 |
| Spleeter / voiced+grid | 0.664 [0.631, 0.697] | 0.271 | 0.347 | 0.690 | 8 |
| Spleeter / voiced+lgrid | 0.665 [0.633, 0.697] | 0.273 | 0.346 | 0.695 | 7 |
| mask / base | 0.016 [0.011, 0.022] | 0.006 | 0.009 | 0.009 | 0 |
| mask / voiced | 0.241 [0.210, 0.277] | 0.047 | 0.187 | 0.187 | 0 |
| mix / base | 0.007 [0.004, 0.010] | 0.003 | 0.003 | 0.002 | 0 |
| mix / voiced | 0.216 [0.189, 0.248] | 0.035 | 0.176 | 0.168 | 0 |

### 3.2 SP-K3 timing

Deviation columns: median over songs of the per-song value. Means are dominated by songs with very few generated notes, where the estimated global offset is many seconds (all means are in the JSON).

| Source / variant | median \|onset dev.\| (ms) | \|GAP error\| (ms) | songs within 100 ms [Wilson 95 %] | within 50 ms | onset F [95 % CI] | precision / recall | generated ÷ reference notes |
|---|---|---|---|---|---|---|---|
| **Spleeter / base (headline)** | **138** | **135** | **22/59 = 0.37 [0.26, 0.50]** | 2/59 | **0.145 [0.124, 0.168]** | 0.24 / 0.11 | 0.45 |
| Spleeter / voiced | 62 | 35 | 46/59 = 0.78 [0.66, 0.87] | 16/59 | 0.358 [0.332, 0.383] | 0.33 / 0.40 | 1.22 |
| Spleeter / base+grid | 184 | 177 | 20/59 | 2/59 | 0.141 | 0.23 / 0.11 | 0.45 |
| Spleeter / base+lgrid | 212 | 212 | 19/59 | 2/59 | 0.152 | 0.25 / 0.12 | 0.45 |
| Spleeter / voiced+grid | 65 | 36 | 48/59 | 14/59 | 0.353 | 0.33 / 0.39 | 1.22 |
| Spleeter / voiced+lgrid | 70 | 41 | 44/59 | 12/59 | 0.332 | 0.31 / 0.37 | 1.22 |
| mask / base | 24 635 | 24 635 | 2/59 | 0/59 | 0.018 | 0.15 / 0.01 | 0.06 |
| mask / voiced | 5 083 | 5 083 | 8/59 | 0/59 | 0.206 | 0.19 / 0.24 | 1.32 |
| mix / base | 21 714 | 21 714 | 1/59 | 0/59 | 0.007 | 0.12 / 0.00 | 0.03 |
| mix / voiced | 3 293 | 3 293 | 7/59 | 0/59 | 0.198 | 0.19 / 0.22 | 1.23 |

### 3.3 Paired differences (mean per song [95 % CI], n = 59)

| A − B | SP-K2 match | songs higher | onset F |
|---|---|---|---|
| Spleeter/base − mask/base | 0.191 [0.163, 0.219] | 59 | 0.127 [0.107, 0.147] |
| Spleeter/base − mix/base | 0.200 [0.171, 0.229] | 59 | 0.137 [0.117, 0.158] |
| Spleeter/voiced − Spleeter/base | 0.464 [0.438, 0.491] | 59 | 0.214 [0.184, 0.242] |
| Spleeter/base+grid − base | 0.007 [0.003, 0.011] | 13 | −0.003 [−0.011, 0.002] |
| Spleeter/base+lgrid − base | 0.011 [0.008, 0.014] | 50 | 0.008 [−0.006, 0.020] |
| Spleeter/voiced+grid − voiced | −0.006 [−0.017, 0.001] | 4 | −0.005 [−0.015, 0.004] |
| Spleeter/voiced+lgrid − voiced | −0.005 [−0.009, −0.002] | 25 | −0.026 [−0.051, −0.005] |

### 3.4 Strata (small classes merged as in split/2; no per-stratum judgement)

| Stratum | n | SP-K2 mask/base | SP-K2 Spleeter/base | SP-K2 Spleeter/voiced | within 100 ms Spleeter/base | within 100 ms Spleeter/voiced |
|---|---|---|---|---|---|---|
| decade=1970 | 6 | 0.015 | 0.177 | 0.626 | 2/6 | 4/6 |
| decade=1980 | 12 | 0.009 | 0.159 | 0.603 | 4/12 | 10/12 |
| decade=1990 | 10 | 0.015 | 0.209 | 0.672 | 3/10 | 8/10 |
| decade=2000 | 11 | 0.017 | 0.211 | 0.675 | 4/11 | 8/11 |
| decade=2010 | 15 | 0.023 | 0.259 | 0.735 | 6/15 | 12/15 |
| decade=2020 | 3 | 0.010 | 0.232 | 0.742 | 2/3 | 3/3 |
| decade=other | 2 | 0.008 | 0.112 | 0.598 | 1/2 | 1/2 |
| genre=other | 7 | 0.033 | 0.156 | 0.602 | 1/7 | 4/7 |
| genre=pop | 20 | 0.022 | 0.250 | 0.701 | 11/20 | 18/20 |
| genre=rock | 7 | 0.005 | 0.149 | 0.609 | 1/7 | 6/7 |
| genre=schlager | 2 | 0.000 | 0.084 | 0.603 | 0/2 | 1/2 |
| genre=unknown | 23 | 0.010 | 0.213 | 0.690 | 9/23 | 17/23 |
| language=english | 47 | 0.018 | 0.219 | 0.676 | 20/47 | 38/47 |
| language=german | 11 | 0.008 | 0.165 | 0.637 | 2/11 | 7/11 |
| language=other | 1 | 0.000 | 0.103 | 0.773 | 0/1 | 1/1 |
| rap=rap | 5 | 0.020 | 0.141 | 0.568 | 0/5 | 2/5 |
| rap=sung | 54 | 0.016 | 0.213 | 0.680 | 22/54 | 44/54 |
| register=high | 30 | 0.021 | 0.182 | 0.622 | 10/30 | 20/30 |
| register=low | 29 | 0.011 | 0.232 | 0.721 | 12/29 | 26/29 |
| tempo=t1 | 22 | 0.017 | 0.191 | 0.652 | 7/22 | 17/22 |
| tempo=t2 | 23 | 0.010 | 0.204 | 0.661 | 9/23 | 18/23 |
| tempo=t3 | 14 | 0.024 | 0.235 | 0.715 | 6/14 | 11/14 |
| vocal=solo | 59 | 0.016 | 0.207 | 0.671 | 22/59 | 46/59 |

## 4. Pretrained note model (diagnostic, n = 34)

The note-model pass stopped at the job's two-hour limit after 34 of 59 songs: the first 34 in id (content-hash) order, so not chosen by any result. All rows below use those 34 songs.

| Source / variant | SP-K2 match [95 % CI] | median \|onset dev.\| (ms) | within 100 ms | onset F | precision / recall |
|---|---|---|---|---|---|
| Spleeter / basicpitch | 0.499 [0.454, 0.542] | 72 | 28/34 | 0.279 [0.244, 0.313] | 0.32 / 0.25 |
| Spleeter / voiced | 0.675 [0.633, 0.715] | 59 | 28/34 | 0.362 [0.326, 0.398] | 0.33 / 0.40 |
| Spleeter / base | 0.217 [0.177, 0.261] | 161 | 10/34 | 0.147 [0.123, 0.174] | 0.24 / 0.11 |
| mask / basicpitch | 0.407 [0.366, 0.451] | 215 | 13/34 | 0.250 | 0.20 / 0.36 |
| mix / basicpitch | 0.421 [0.383, 0.460] | 148 | 14/34 | 0.263 | 0.20 / 0.40 |

Paired, Spleeter stem: basicpitch − voiced SP-K2 −0.176 [−0.205, −0.147] (higher on 0 of 34), onset F −0.082 [−0.117, −0.051]; basicpitch − base SP-K2 +0.282 [0.253, 0.311].

Reading: the model depends less on separation than the pYIN chain (mix 0.42 against 0.19 for `voiced` on the same songs), but on the better stem it loses to the ungated classical chain. Its parameters and the one-voice reduction were not tuned. Eval-only: its paper ([Bittner et al., ICASSP 2022](https://arxiv.org/abs/2203.09893), Table 1) lists GuitarSet, MAESTRO, Slakh, iKala and MedleyDB as training sets, and [MedleyDB](https://zenodo.org/records/1649325) is offered for non-commercial research use only (read 2026-12-05; iKala terms not readable).

## 5. Where the baseline loses (frame diagnostic, not a KPI)

Share of reference pitched-note time; "match" = within ±1 semitone, octave-folded.

| Source / variant | reliable frame | reliable and match | pYIN estimate matches, voicing ignored |
|---|---|---|---|
| Spleeter / base | 0.263 [0.232, 0.296] | 0.239 [0.209, 0.271] | 0.705 [0.677, 0.733] |
| Spleeter / voiced | 0.826 [0.799, 0.851] | 0.648 [0.616, 0.681] | 0.705 |
| mask / voiced | 0.496 [0.462, 0.534] | 0.233 [0.203, 0.268] | 0.337 [0.305, 0.371] |
| mix / voiced | 0.478 [0.441, 0.516] | 0.210 [0.184, 0.243] | 0.316 [0.288, 0.348] |

- The default gate discards correct estimates. pYIN's `voiced_prob` is not a confidence that is calibrated for a 0.5 cut on these stems.
- With `voiced`, the frame estimate itself is the next limit: it matches on 70 % of reference note time. Voicing and segmentation changes alone are unlikely to reach SP-K2 0.80 (not a strict bound: note-level median pitch repairs some frames, 0.671 against 0.648).
- Segmentation is weak independently of that: onset F 0.36 at 50 ms.
- Beat grid: `usn.beatgrid` returned a grid for only 13 of 59 mixes (tempo within 1 % of the .txt after folding by 1/4..4: 7). `librosa.beat.beat_track` returned 59 (within 1 %: 41; median folded error 0.17 %). Snapping notes to either grid changes SP-K2 by about 0.01 or less and does not improve onset F beyond 0.01.

## 6. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus; English-heavy; 11 German songs. Duets not measured.
- .txt timing and pitch errors bound every value; the ground-truth ceiling (VM-09) has not been run.
- Octave errors are as large as exact matches (0.35 against 0.28 for `voiced`). .txt octave notation varies by author, so this report cannot separate estimator errors from notation.
- SP-K3 deviations cover matched notes only: a song can be within 100 ms although most reference onsets are missed (`base`: recall 0.11, 22 of 59 within). OQ-29.
- `voiced` and the grid variants were compared on DS-DEV: selection bias; only a held-out run confirms (KPI-G40).
- Stems: Spleeter is eval-only for now ([third-party.md](../../legal/third-party.md)), 11 kHz band limit; overlap of corpus songs with its training data unknown. Other separators' stems were not transcribed with `voiced`.
- Notes of 8 songs were generated before and the rest after a scheduling fix of the harness (worker pool and host lock); the computation is identical.

## 7. Recommendations `[PROPOSAL]`

1. DR-M02 starts from `voiced`. Change the `usn.contour` default (`min_probability`) in a tooling change with its own known-answer tests; every consumer of the default chain inherits the gate, including the downstream values of st1-l1 §5.
2. Next lever is the f0 estimate: compare a second admissible f0 estimator and better stems (eval-only separators only as upper reference) on the frame diagnostic and SP-K2.
3. Then segmentation: onset cues beyond voicing gaps and pitch steps, or syllable boundaries from ST3-A.
4. Do not pursue Basic Pitch as a product candidate (eval-only, worse than `voiced` on the Spleeter stem).
5. Do not use `usn.beatgrid` for real mixes; for the ST4 export grid use `beat_track` or an admitted tracker. Tempo octave stays open for the export.
6. cto: decide OQ-29 before SP-K3 F is judged (ML-C12 L2, ML-R5).

## 8. Reproduce

Commands: [experiment README](../../../experiments/DR-EX08-st2/README.md#reproduce-host-not-usn-dev-adr-0021). `usn-work` headroom was checked before the run (R-24). No weights, audio, lyrics or per-song rows are committed.
