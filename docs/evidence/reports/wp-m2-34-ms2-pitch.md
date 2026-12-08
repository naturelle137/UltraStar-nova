---
id: wp-m2-34-ms2-pitch
wp: WP-M2-34 MS2
status: in-progress
---

# Product pitch quality: MS2

## Protocol (fixed before scoring)

Served capability: audio-only song preparation, TL-P4/TL-P2, BZ-11/BZ-16.
Authority: issue [#517](https://github.com/naturelle137/UltraStar-nova/issues/517)
MS2 order; GOV-DR16/17. No maturity credit, milestone exit or release claim.

- Baseline: actual `python -m usn_prep`, original audio decoded to stereo 44.1 kHz PCM;
  verified Spleeter ONNX separation, default `usn.contour`, product lyrics/pair/assembly;
  measure exported `song.txt` against the DS-DEV chart with `usn.metrics.sp_k2_song`.
- Sample: 12 single-voice songs from the existing ST1 DS-DEV sample, fixed `strandrun.draw`
  seed 20261205; intersect `split-v2.json` dev_ids, subtract ho_ids before opening any song.
  This bounded product sample is selected without inspecting outcomes. No held-out run.
- RC-DEV, host, CPU only, owner `with-corpus` wrapper. No runtime/resource claim.
  Per-song outputs stay under `USN_WORK_DIR`; source and manifest hashes checked.
- First hypothesis: duration-weighted phrase register correction reduces octave errors.
  Split phrases at gaps >= 0.6 s; anchor each phrase on its duration-weighted median pitch;
  move notes at least 9 semitones from the anchor by one octave only when closer to it.
  No reference pitch, chart lines, artist/gender labels or chart lyrics enter correction.
- Before **every** iteration: minimum effect versus the last kept chain, same 12 songs,
  mean paired SP-K2 match +0.03 OR octave-error share -0.05 (5 percentage points).
  First miss stops the entire strand, including further parameter searches.
- If correction passes: next `+med+onset` from DR-EX08; if that passes: compare admissible
  f0 estimators. Never run later iterations after a miss. Record unrun alternatives.
- Timebox: this research job; fallback: unchanged last kept product chain (ADR-0013).
  Report mean song shares, paired differences and uncertainty; these are development
  point estimates, not held-out acceptance or SP-K6 evidence.

## Results

Pending baseline and the first iteration.

## Primary sources and applicability

- [librosa 0.11 pYIN API](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html):
  pYIN estimates f0 candidates and probabilities, then uses Viterbi decoding for pitch and
  voicing. This is the pinned product estimator. Existing sequence decoding does not prove
  that an additional phrase-register rule improves exported notes; that needs the paired run.
- [Spleeter upstream usage](https://github.com/deezer/spleeter/wiki/2.-Getting-started):
  the two-stem configuration separates vocals and accompaniment. The measured implementation
  is the product's pinned ONNX export and numpy frontend, not a reused research stem.
- [Praat pitch-analysis FAQ](https://www.fon.hum.uva.nl/praat/manual/FAQ__Pitch_analysis.html):
  documents failures involving pitch floor, fast movement, noise and voicing decisions;
  lowering thresholds can introduce false voicing. It supports explicit voicing/error checks,
  not a claim that Praat is better on these songs.
- [WORLD upstream](https://github.com/mmorise/World): WORLD estimates f0 and includes Harvest;
  upstream identifies its modified BSD licence. Project admission remains governed by the
  [third-party register](../../legal/third-party.md), not by an upstream quality claim.

Sources checked 2026-12-07 UTC. No model or library is added by this experiment.
