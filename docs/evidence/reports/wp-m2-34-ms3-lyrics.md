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

## Primary sources and applicability

| Source | Supported use | Limit |
|---|---|---|
| [librosa pYIN 0.11.0 API](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html) | F0 and voiced-frame estimates used by the product and the subdivision candidate | Pitch/voicing estimates provide no phonetic word alignment. |
| [Meta wav2vec2-base-960h model card](https://huggingface.co/facebook/wav2vec2-base-960h) | English CTC candidate; model card requires 16 kHz input and identifies LibriSpeech training | Speech model; no song-accuracy claim follows from the model card. Product admission remains GOV-DR11, separate from ADR-0033. |
| [OpenAI Whisper repository](https://github.com/openai/whisper) | Official multilingual speech-recognition implementation and MIT code/weights terms | No singing WER or product-chain alignment gain inferred here. ADR-0033 governs product admission. |
| [Project metric SSOT](../../strategy/metrics.md), SP-K4 version 3 | Text-syllable denominator, song-level macro aggregation and timing tolerance | Supplied reference segmentation is a diagnostic input condition, not an ASR or plain-text result. |

## Applicability and uncertainty

- This is a fixed, non-random 20-song development sample, not the full DS-DEV population or held-out evidence. English and German only; single lead voice only. No maturity credit.
- Audio ingress uses the registered host FFmpeg as an evaluation-only decoder to the worker's 44.1 kHz stereo PCM16 input contract. Separation, contour, pairing, assembly and reimport are the product functions; this does not test the Rust decoder or the worker event/UI path.
- The supplied syllable boundaries and line breaks come from text; all source timing is removed. Embedded-tag loading, LRC timestamp accuracy and automatic resyllabification are outside this comparison.
- `=rsyl` here uses product DP word anchors. The st2-iter3 mechanism used separate CTC word anchors; its earlier result cannot be transferred to this product candidate.
- Text preservation includes syllables joined onto a shared note: every input syllable is evaluated at that note's emitted onset. It does not imply a separately timed note for every input syllable.
- Scope hygiene and offline accuracy are reported separately. An invalid RC-SIM hygiene verdict supplies no reference-platform timing/resource evidence; no preparation-time, SP-K8 or release-readiness claim is made.
