---
id: WP-M2-34-MS3
status: in-progress
---

# Product lyrics and syllables (WP-M2-34 MS3)

## Registered experiment

- Capability: known-lyrics song preparation (TL-P4, BZ1, BZ2, SP-K4), playable/scored song output (WP-M2-34, ADR-0032); no maturity, exit or release credit.
- Dataset: first ten sorted IDs each for English/German, single-voice DS-DEV with audio, split-v2. No held-out input. Exact IDs and manifest/split hashes in external run `sample.json`.
- Baseline: fresh product Spleeter ONNX separation → `usn.contour` → product pairing → product assembly and reimport. Input: reference text syllables and line breaks with every reference time stripped; no embedded/LRC timing. This is the known-syllable condition, not plain-text resyllabification or ASR.
- First hypothesis: form notes from product DP word anchors and subdivide each word's voiced-time span by its supplied text syllables (`=rsyl` mechanism without CTC acoustic anchors).
- Minimum effect fixed before measurement: paired macro SP-K4 syllable-share gain ≥ 0.05 **for each** English and German; lost syllables = 0. Report onset error and line share alongside SP-K4.
- Stop at the first iteration below the minimum (job-specific stricter ADR-0013 rule); no later alignment/ASR candidate after that stop. Four-hour timebox; fallback is the existing product pairing. No new weights admitted by this experiment.
- Runs: host through the owner corpus wrapper, one RC-SIM LC-0 scope per baseline song. Lyrics/audio/derived song data stay under `USN_WORK_DIR` (ADR-0021). Performance conclusions require valid RC-SIM evidence.

## Results

Pending measurement. No quality gain claimed.
