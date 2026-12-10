---
id: usn-prep-asr-pitch
status: evidence
evidence: ML-E2 (DS-DEV sample, RC-DEV); no maturity, exit or release credit
---

# Product preparation: recognised lyrics and singable pitches (#585)

Scope: bug fix of the shipped preparation. Not a WP-M2-34 MS2/MS3 iteration claim. Data: DS-DEV only; per-song outputs and lyrics under `USN_WORK_DIR` (`runs/job-8409/`).

## 1. Pitch cleanup (`usn_prep.clean`)

Sample: first 24 sorted song ids of the stored Spleeter stems of the `st1-l1-dev60` run, all in `dev_ids` of split-v2. `usn.contour` notes, snapped to the product grid, against the hand-made charts with `usn.metrics.sp_k2_song`; generated pitches first moved by the song's global octave offset (charts use differing octaves). The constants were chosen on these 24 songs, so the figures are optimistic for other songs.

| Aggregate | Raw contour | With cleanup | Hand-made |
|---|---|---|---|
| Octave-error share (mean) | 0.098 | 0.064 | – |
| SP-K2 match (mean) | 0.192 | 0.195 | – |
| Jumps >= 10 semitones, pause <= 0.2 s (sum) | 403 | 19 | 20 |
| Pitch range, semitones (median) | 36.5 | 19.5 | 17 |

- Rejected: folding single notes toward the median of their neighbourhood (octave error 0.088, 195 jumps).
- The octave-error gain (-3.4 pp) is below the WP-M2-34 MS2 minimum effect (-5 pp); SP-K2 match is unchanged and stays low (timing, not octave).

### With the lead-voice gate (the shipped order)

The worker runs `usn_prep.lead` first, then the cleanup. Cached features of run `wp-m2-34-lead-gate-02`, draws and metrics of [wp-m2-34-lead-gate](wp-m2-34-lead-gate.md); gate only → gate and cleanup. Jumps as above (sum), range = median semitones.

| Draw (songs) | match | outside | gap | cover | Jumps (hand-made) | Range (hand-made) |
|---|---|---|---|---|---|---|
| fresh (30) | 72.3 → 72.8 | 8.2 → 8.2 | 9.9 → 10.0 | 83.4 → 84.2 | 1103 → 18 (52) | 34 → 21.5 (19) |
| confirm (24) | 72.4 → 73.1 | 5.6 → 5.6 | 6.3 → 6.4 | 83.1 → 84.2 | 984 → 43 (37) | 33 → 22 (19) |
| tune (40) | 70.0 → 70.9 | 6.3 → 6.3 | 6.8 → 6.9 | 83.0 → 84.0 | 1404 → 39 (24) | 33 → 22 (17) |

### What's Up (the reported song, DS-DEV)

| | Before (`usn-prep/1-thin` rules) | After | Hand-made |
|---|---|---|---|
| Notes / lines | 579 / 77 | 536 / 80 | 488 / 93 |
| Range, semitones | 38 | 24 | 24 |
| Jumps >= 10 semitones | 39 | 11 | 13 |
| Octave-error share of matched note time | 0.033 | 0.078 | – |

The octave-error share of this song rises: the smoothing moves some correctly tracked notes. The cost constant trades this against jumps (cost 2: share 0.114, 3 jumps; cost 6: 0.057, 13 jumps, 39 jumps on the sample). Scoring ignores the octave (ADR-0034, 1 semitone, octave-folded), so only what the player reads changes.

## 2. Recognised lyrics

- Whisper small (int8, CPU), seed 0, What's Up: two runs on the same WAV give byte-identical `song.txt` (305 words, 354 syllables, 3 words without a sung note). On the WAV of the product decoder the same song gave 373 words, 70 of them without a sung note (dropped): the transcript is sensitive to small input differences.
- Accuracy of the product chain (SP-K4, WER) is not measured. Basis: ST3-R, Whisper small WER 0.43 English / 0.48 German on vocal stems without voice-activity filter ([st3r-l1](st3r-l1.md) §3): expect many wrong words.
- Language: Whisper's detection over up to four 30 s windows of the stretches that carry notes, restricted to the common song languages of `usn_prep.song.LANGUAGE` (accuracy not measured). Detection on the start of the stem alone labelled What's Up as Welsh in the game while the same song read as English from a differently decoded WAV.

## 3. Resources (SP-K8, indicative; no judgement, n = 1)

`product/tests/measure_prepare.py`, RC-SIM LC-0 (4 CPUs, `rc-sim/0.2-uncalibrated`), release build, What's Up (292.6 s), recognition on. **The run is invalid** (host hygiene: other processes used 18 % of the host, limit 10 %): the values show the order of magnitude only.

| Quantity | Value |
|---|---|
| Wall time, request to playable | 310.6 s (RTF 1.06; SP-K8 F: p90 <= 15) |
| Stages | separate 16.8 s, pitch 137.7 s, lyrics 154.0 s |
| Peak memory of the scope | 3.27 GB |
| Peak RSS of the worker | 2.67 GiB |
