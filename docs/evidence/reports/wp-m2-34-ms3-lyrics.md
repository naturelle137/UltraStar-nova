---
id: WP-M2-34-MS3
status: evidence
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

Aggregates, per-song values, sample hashes and every RC-SIM scope: [wp-m2-34-ms3-lyrics.json](wp-m2-34-ms3-lyrics.json) (IDs and numbers only). Runs `wp-m2-34-ms3-base` and `wp-m2-34-ms3-rsyl` under `USN_WORK_DIR`; 20/20 songs exit 0 in both stages.

| Metric (macro over songs) | en baseline | en `=rsyl` | de baseline | de `=rsyl` |
|---|---|---|---|---|
| SP-K4 syllable share, mean [CI95] | 0.110 [0.051, 0.190] | 0.112 [0.049, 0.195] | 0.086 [0.040, 0.140] | 0.087 [0.041, 0.139] |
| SP-K4 line share, mean | 0.153 | 0.153 | 0.164 | 0.164 |
| Paired syllable-share gain [CI95] | — | +0.002 [−0.004, +0.010] | — | +0.000 [−0.002, +0.002] |
| Median of per-song median syllable onset error | 4046 ms | 3989 ms | 3897 ms | 3844 ms |
| SP-K3 note onset F, mean | 0.309 | 0.280 | 0.379 | 0.328 |

- Text: 8097 input syllables, 9467 transcribed notes; `text_kept` true for 20/20 songs, lost syllables 0 in both stages.
- Decision: `=rsyl` misses the registered +0.05 in both languages → **stop**. Negative result; the product pairing (ADR-0032) stays unchanged. Forced alignment and ASR candidates were not run in this WP (stop rule).
- Diagnosis: transcribed notes land near sung onsets (SP-K3 median per-song onset error 55–66 ms for matched notes), yet assigned syllables sit seconds away (median ≈ 4 s). The loss sits in syllable-to-note assignment: the monotone DP uses note order only and drifts across the song. Subdividing words inside DP anchors cannot repair a seconds-scale anchor drift; it also lowers SP-K3 note onset F.
- RC-SIM: hygiene valid in 2/20 baseline and 5/20 candidate scopes (shared host); no scope violation stopped a run. No timing, resource or SP-K8 claim.
- Provenance: baseline scopes ran on commits b8470ff, 0809fbc, b2586d6 and 39983af (resume after interruption); the separation/contour/pairing/assembly code and the baseline function are byte-identical across them (later commits add only the candidate, report and resume logic). One interrupted scope was discarded and re-run from scratch.

## Recommendations

1. Next lever is acoustic anchoring of the user lyrics (forced alignment per line), not note forming: the measured gap is assignment drift. Register it as its own experiment with its own minimum effect; en wav2vec2 needs the GOV-DR11 admission first, de a Whisper-based aligner under ADR-0033.
2. ASR (`asr` lyrics source, Whisper + Silero VAD) stays unmeasured in the product chain; ST3-R WER evidence (st3r-l1) remains the only basis.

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
