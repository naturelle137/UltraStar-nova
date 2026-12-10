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

### What's Up (the reported song, DS-DEV)

| | Before (`usn-prep/1-thin` rules) | After | Hand-made |
|---|---|---|---|
| Notes / lines | 579 / 77 | 531 / 79 | 488 / 93 |
| Range, semitones | 38 | 24 | 24 |
| Jumps >= 10 semitones | 39 | 11 | 13 |
| Octave-error share of matched note time | 0.033 | 0.078 | – |

The octave-error share of this song rises: the smoothing moves some correctly tracked notes. The cost constant trades this against jumps (cost 2: share 0.114, 3 jumps; cost 6: 0.057, 13 jumps, 39 jumps on the sample). Scoring ignores the octave (ADR-0034, 1 semitone, octave-folded), so only what the player reads changes.

## 2. Recognised lyrics

- Whisper small (int8, CPU), seed 0: two runs on What's Up give byte-identical `song.txt`; about 300 words, 343 syllables, at most 3 words without a sung note.
- Accuracy of the product chain (SP-K4, WER) is not measured. Basis: ST3-R, Whisper small WER 0.43 English / 0.48 German on vocal stems without voice-activity filter ([st3r-l1](st3r-l1.md) §3): expect many wrong words.
- Whisper picks the language itself (not measured).
