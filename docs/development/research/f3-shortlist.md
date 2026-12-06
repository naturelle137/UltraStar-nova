---
id: f3-shortlist
title: F3 strand, live-pitch and runtime shortlists with B-CAL v0 designation (WP-M1-29)
status: draft
version: 0.4
date: 2026-12-06
depends_on: [technology-candidates, development-roadmap, ADR-0001, ADR-0011, ADR-0023]
traces: [DR-N09, DR-TE06..DR-TE11, DR-TC01, DR-TC10, DR-DX07, ML-C2, ML-C11..ML-C16, ML-C20, R-02, R-10, R-14]
prefix: F3S-
---

# F3 and live-pitch shortlists

Scope: ranked L1 shortlists (<= 3 + classical baseline) per strand ST1, ST2, ST3-A, ST3-R, for live pitch, offline reference tracker and inference runtime; B-CAL v0 designation. Per-candidate licence findings (code, weights, training data, size): technology-candidates.md TCN-05..TCN-10 (SSOT). Nothing here is admitted; admission = register row in docs/legal/third-party.md. All rows [PROPOSAL]; the classification follows ADR-0001 (GPL/AGPL admissible) and ADR-0023 (NC/research-only eval-only). [DERIVED WP-M1-29]

Method. Code licence from the repository licence file; weights licence and training-data terms from the README, model card or archive record named in TCN-*; checked 2026-11-30. Weights artefacts for the designated candidates were downloaded into fresh directories outside the repository, treated as untrusted data, never executed, hashed, and are not committed. A candidate whose weights licence or training-data terms could not be read is UNV and not ranked as admissible.

Ranking basis: DR-TC01 gate first (licence), then the criteria of the DR-TE row (development-roadmap.md §4.2), then CPU feasibility [HYPOTHESIS until DR-EX measurements].

## F3S-01 Live pitch (DR-TE06, ML-C2)

| Rank | Candidate | Class | Why |
|---|---|---|---|
| baseline | YIN/pYIN or McLeod (own implementation) | admissible | no weights; simplest method for the walking skeleton (DR-AD02 default) |
| 1 | aubio (yin/yinfft/mcomp) | admissible (GPL-3.0, ADR-0001) | real-time C library; no weights |
| 2 | SwiftF0 | eval-only | MIT code and weights, 14 386 parameters, ONNX; training data are research-licensed (CC BY-NC-SA compilation); 176 ms lookahead must be weighed against live latency |
| 3 | torchcrepe/CREPE or PESTO | eval-only | training data include MIR-1K / MedleyDB (research/NC) |

Stated gap: no neural live-pitch model with admissible training data. DR-EX04 adds an eval-only model only if no classical method meets TL-K4.S F on DS-REC-R (not triggered: [dr-ex04-part2](../../evidence/reports/dr-ex04-part2.md)); a neural model enters the product only after an own-trained or re-licensed variant (ADR-0011 trigger). FCPE and SPICE are unverified; RMVPE has no licence file (excluded).

## F3S-02 Offline reference tracker (DR-TE08 f0 part, SP-A2)

| Rank | Candidate | Class |
|---|---|---|
| baseline | pYIN (librosa, ISC) on the stem | admissible |
| 1 | aubio yinfft/mcomp on the stem | admissible |
| 2 | SwiftF0 | eval-only |
| 3 | torchcrepe | eval-only |

Reference-quality ranking among these needs SP-K2/K3 on DS-DEV (DR-EX08); this shortlist fixes only admissibility. DS-DEV comparison of pYIN, SwiftF0 and two admissible estimators outside this table (Praat, WORLD Harvest): [st2-iter2](../../evidence/reports/st2-iter2.md).

## F3S-03 ST1 separation (DR-TE07)

| Rank | Candidate | Class | Note |
|---|---|---|---|
| baseline | classical centre-channel / REPET / NMF (SP-A1.3) | admissible | always evaluated |
| 1 | Spleeter 2stems (4stems as variant) | admissible, conditional | MIT code; no separate weights licence; Deezer training data not itemised in the README; weights SHA-256 in F3S-08 |
| 2 | Demucs htdemucs | eval-only | weights "provided only for scientific purposes" (TCN-06), MUSDB research-only parts |
| 3 | Open-Unmix umxhq | eval-only | weights MIT but trained on MUSDB18-HQ (non-commercial) |

Stated gap: no quality-oriented model with clean weights and training data (BS-RoFormer/MDX community checkpoints unverified). If Spleeter fails SP-K1 proxies, ST1 relies on the baseline until a per-checkpoint check (R-02) or ADR-0011 applies. First DS-DEV values: [st1-l1](../../evidence/reports/st1-l1.md) (L1, no threshold); SP-K1 (a) is level-adjusted since version 3 ([oq28-30-kpi-versions](../../evidence/reports/oq28-30-kpi-versions.md) §2).

## F3S-04 ST2 transcription (DR-TE08)

| Rank | Candidate | Class | Note |
|---|---|---|---|
| baseline | pYIN + heuristic segmentation + beat grid (librosa, ISC) | admissible | |
| 1 | basic-pitch (Apache-2.0) | eval-only | training data include MedleyDB (non-commercial research) and iKala (terms not read); [third-party.md](../../legal/third-party.md) |
| 2 | Beat This! small/final (MIT, tempo/beat grid only) | admissible, conditional | README disclaims training-file licences |
| 3 | SOME (MIT code) | unverified | weights terms not stated |

## F3S-05 ST3-A known-lyrics alignment (DR-TE09)

| Rank | Candidate | Class | Note |
|---|---|---|---|
| baseline | line-level fallback (SP-F7) + hyphenation syllabification | admissible | |
| 1 | WhisperX with wav2vec2 aligners (en: wav2vec2-base-960h Apache-2.0, LibriSpeech; de: XLSR-53 German Apache-2.0, Common Voice) | admissible, conditional | XLSR-53 pre-training includes IARPA BABEL (LDC catalogue), terms not read (TCN-08) |
| 2 | aeneas (AGPL-3.0) | admissible | speech-oriented DTW; weak on singing [HYPOTHESIS] |
| 3 | NeMo Forced Aligner | unverified | model card lists Fisher/SPGI among training corpora; terms not read |

Montreal Forced Aligner (MIT code): acoustic-model licences not checked. torchaudio MMS_FA: eval-only (CC BY-NC).

## F3S-06 ST3-R lyrics recognition (DR-TE10; product use only iff OQ-13)

| Rank | Candidate | Class | Note |
|---|---|---|---|
| 1 | Whisper tiny/base/small via faster-whisper (CTranslate2) | admissible, conditional | MIT weights; 680 k h web training data not itemised |
| 2 | whisper.cpp | admissible, conditional | same weights |
| 3 | Vosk | unverified | licence per model |

Baseline for ST3-R is none (ML-A3). Whisper hallucination on music is a DR-EX10 criterion, not a licence matter.

## F3S-07 Inference runtime (DR-TE11, DR-TC10)

| Rank | Candidate | Class | Note |
|---|---|---|---|
| 1 | ONNX Runtime CPU EP (+ OpenVINO EP for Intel CPU/iGPU) | admissible | MIT (PyPI) / Apache-2.0; the GitHub repository was unreachable (404) on 2026-11-30, see F3S-10 |
| 2 | CTranslate2 + ggml/whisper.cpp | admissible | ASR only; CPU int8 |
| 3 | ncnn (Vulkan) or tract (Rust) | admissible | vendor-neutral GPU path / language-native |

Baseline: PyTorch/TensorFlow CPU for experiments only (Spleeter needs TensorFlow).

## F3S-08 B-CAL v0 designation (metrics.md §2.3 step 2, DR-DX07)

Designated candidate: Whisper `base` (ST3-R candidate; CPU-only inference of the 3 songs of F3S-09 plus the WP-M1-23 micro-benchmarks). Qualification: admissible conditional (not eval-only), CPU-feasible, weights SHA-256 verified by download.

| Field | Value |
|---|---|
| Weights (original) | https://openaipublic.azureedge.net/main/whisper/models/ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e/base.pt |
| SHA-256 | ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e (equals the hash in the URL in openai/whisper whisper/__init__.py; recomputed from the downloaded file, 145 262 807 B) |
| Weights (CTranslate2, CPU runtime form) | https://huggingface.co/Systran/faster-whisper-base (revision ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66), model.bin 145 217 532 B, SHA-256 d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9 (Hugging Face LFS object id; not recomputed locally) |
| Code licence | MIT (openai/whisper, SYSTRAN/faster-whisper, OpenNMT/CTranslate2) |
| Weights licence | MIT (openai/whisper README License section; Systran HF card: mit); the HF card of openai/whisper-tiny states Apache-2.0, i.e. both permissive |
| Training-data terms | 680 k hours of weakly supervised web audio, not itemised (openai/whisper model-card.md). Residual risk: unknown third-party content terms; GOV-RV1 legal row decides acceptance at the register row |
| Pinned in | tools/fixtures/bcal-v0-model.yaml (DR-DX07); weights under USN_MODEL_DIR, not in git |

Reserve designation if the legal row rejects Whisper: Spleeter 2stems, https://github.com/deezer/spleeter/releases/download/v1.4.0/2stems.tar.gz, SHA-256 f3a90b39dd2874269e8b05a48a86745df897b848c61f3958efc80a39152bd692 (equals Deezer's release checksum.json; recomputed from the downloaded file, 73 109 797 B); MIT code; weights licence implicit (F3S-03). [DERIVED WP-M1-29]

## F3S-09 Songs for B-CAL v0

Seven songs with SHA-256 are listed in free-songs-shortlist.md (FSS-01..07); B-CAL v0 uses 3 of them (>= 3 suitable: acceptance met). B-CAL v0 uses FSS-02, FSS-04, FSS-05 in this order (tools/src/usn/bcal-v0.1.toml).

## F3S-10 Open uncertainties

- U1 Whisper training-data terms undisclosed (F3S-08). Accepting or rejecting is a GOV-RV1/GOV-DR decision, not an agent finding.
- U2 Spleeter weights terms are implicit in the repository licence; Deezer training data are not itemised in the README.
- U3 github.com/microsoft/onnxruntime returned HTTP 404 on 2026-11-30 (also via the API); the MIT finding rests on PyPI metadata and onnxruntime.ai. Re-check before the register row.
- U4 Not verified (no primary source read): FCPE weights, SPICE, iKala terms, SOME weights, MFA acoustic models, NeMo licence file (repository moved), IREE, Vosk models, MedleyDB 2.0 terms, BS-RoFormer/MDX checkpoints. These stay UNV, not ADM.
- U5 CPU feasibility is stated qualitatively; measured numbers come from RC-SIM runs in WP-M1-26 and DR-EX07..EX11. [HYPOTHESIS]
- U6 The scan is bounded by the research timebox; absence from this list is not evidence of a licence problem.
