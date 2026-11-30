---
id: technology-candidates
title: Technology candidates under evaluation (research note for development-roadmap.md §4)
status: draft
version: 0.2
date: 2026-11-29
depends_on: [development-roadmap, ADR-0001, ADR-0011, ADR-0020, ADR-0023]
traces: [CEO-14, ANA-111, ANA-112, SYS-16, SYS-18..SYS-20, DR-TE01..DR-TE17, DR-DS01..DR-DS03, DR-TC01]
prefix: TCN-
---

# Technology candidates

Rules:
- Candidates only. Nothing listed here is admitted. Admission happens through the docs/legal/third-party.md checklist and a register row before any use beyond reading documentation. [SOURCE docs/legal/third-party.md]
- Licences are indicative. DR-N09 checks code licence, weights licence and training-data terms per candidate and updates this note. [PROPOSAL]
- Decision rows, criteria, experiments, owners and LRMs: development-roadmap.md §4.2 (SSOT). This note holds only the named candidates. [DERIVED ADR-0008]
- Strong copyleft (GPL/AGPL) in the shipped product, and code reuse from GPL predecessors: admissible [DECISION ADR-0001]; every product component must be AGPL-3.0-compatible (third-party.md checklist item 2). Non-commercial / research-only items: eval-only per ADR-0023.
- All rows [PROPOSAL].

## TCN-01 Product language/runtime and UI/game framework (DR-TE01 + DR-TE02)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| Rust + Bevy | Rust game engine | MIT/Apache-2.0 | ECS; check iGPU footprint |
| Rust + macroquad | Rust 2D game library | MIT/Apache-2.0 | small, simple |
| Rust + egui/eframe | Rust immediate-mode UI | MIT/Apache-2.0 | UI-centric; custom note highway |
| Rust + iced | Rust UI | MIT | — |
| Rust + Slint | Rust/C++ UI | GPL-3.0 / royalty-free / commercial (verify terms) | licence-model check needed |
| C++ + SDL3 (+ Dear ImGui) | C/C++ media layer | zlib (SDL3), MIT (Dear ImGui) | SDL gamepad API helps controller mapping |
| C++ + Qt/QML | C++ UI framework | LGPL-3.0; some modules GPL-3.0-only | module-level licence check |
| Godot (GDScript/C#/GDExtension) | game engine | MIT | export templates; audio-input latency to check |
| C#/.NET + Avalonia | .NET UI | MIT | — |
| C#/.NET + MonoGame or FNA | .NET game framework | Ms-PL | not admissible: Ms-PL is GPL/AGPL-incompatible (ADR-0001) |
| Python + pygame-ce | Python game library | LGPL-2.1 | packaging, real-time GC behaviour |
| Python + pyglet / Kivy | Python media/UI | BSD-3 / MIT | — |
| Tauri (web UI) / Flutter | web-tech shell / cross-platform UI | MIT/Apache-2.0 / BSD-3 | Flutter relevant for later mobile (SR-Z5) |
| Predecessors as reference or code source: UltraStar Deluxe (Pascal), Vocaluxe (C#), Performous (C++), UltraStar Play (Unity/C#) | reference implementations | GPL-2.0-or-later / GPL-3.0-or-later / GPL-2.0-or-later (parts differ) / MIT (checked 2026-11-30; re-check per file) | concepts, format behaviour and code reuse (ADR-0001; licensing.md §Third-party code + register row). UltraStar Play: own code MIT, but the Unity engine is proprietary and not admissible |

## TCN-02 Audio API level and library (DR-TE03)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| PipeWire native / JACK API via pipewire-jack / PulseAudio API via pipewire-pulse / ALSA | API level | system libraries | xrun callbacks differ per level |
| PortAudio | cross-platform library | MIT-style | statusFlags for under/overflow |
| miniaudio | cross-platform library | public domain / MIT-0 | single file |
| RtAudio | cross-platform library | MIT-like | — |
| cpal | Rust library | Apache-2.0 | xrun observability to verify |
| SDL3 audio | media layer | zlib | — |
| JUCE | C++ framework | AGPL-3.0 / commercial | admissible (ADR-0001); check if AGPL-3.0-only = v3-bound |

## TCN-03 Media decoding (DR-TE04)

FFmpeg libraries (LGPL build options), GStreamer (LGPL), libsndfile (LGPL-2.1), symphonia (Rust, MPL-2.0), dr_libs / minimp3 (public domain). Format coverage is checked against the DR-EX05 variant catalogue.

## TCN-04 i18n (DR-TE05)

Project Fluent (fluent-rs, python-fluent, fluent.js; Apache-2.0), GNU gettext (.po; libintl LGPL), ICU MessageFormat (Unicode licence), framework-native catalogues (Qt .ts, Flutter ARB).

## TCN-05 Live pitch detection (DR-TE06)

Pre-screen 2026-11-30 (DR-N09, WP-M1-29). Status: ADM = passes DR-TC01 pre-screen (still needs the register row before use); EVAL = eval-only (ADR-0023); EXC = excluded; UNV = a required fact is unverified (not usable until closed). Sources: repository licence files and READMEs on GitHub (default branch), Zenodo/Hugging Face records; checked 2026-11-30. [SOURCE primary pages]

| Candidate | Code licence | Weights licence | Training-data terms | Size / CPU | Status |
|---|---|---|---|---|---|
| YIN / pYIN, McLeod, autocorrelation (own implementation; librosa pYIN) | own code EUPL-1.2 / librosa ISC | none | none | no weights; CPU trivial | ADM (baseline) |
| aubio (yin, yinfft, mcomp, schmitt) | GPL-3.0 (GitHub licence file; last push 2026-04-10) | none | none | C library, no weights | ADM (GPL admissible, ADR-0001; v3-bound check at register row) |
| CREPE (marl/crepe, Keras) | MIT | in repo, MIT | MIR-1K, Bach10, RWC-Synth, MedleyDB, MDB-STEM-Synth, NSynth (README); MIR-1K is research-only, MedleyDB is NC | size not measured; CPU cost for LC-1 to be measured [HYPOTHESIS] | EVAL (training data) |
| torchcrepe | MIT | MIT (same weights) | as CREPE | PyTorch CPU; size not measured | EVAL (training data) |
| PESTO | LGPL-3.0 | in repo, LGPL-3.0 | single model trained on MIR-1K (README) = research-only | very small; streaming support | EVAL (training data) |
| SwiftF0 | MIT | MIT (model.onnx in package, 135 KB) | training corpora published as CC BY-NC-SA 4.0 research compilation (swift-f0-training README, HF dataset card) | 14 386 parameters (README), ONNX Runtime CPU; streaming needs 176 ms lookahead (README) = algorithmic delay to weigh against live latency | EVAL (training data) |
| FCPE (CNChTu/FCPE) | MIT | not verified | README states nothing on weights/training data | — | UNV |
| RMVPE (yxlllc/RMVPE) | no licence file (GitHub: none) | not stated | not stated | — | EXC (no licence) |
| SPICE | not verified (google-research/spice not found on GitHub) | not verified | not verified | TF Hub model | UNV |

Gap: no neural f0 model with admissible weights AND training-data terms found. The admissible set is the classical family; a neural model enters only through DR-EX04 as eval-only comparison or after own training (dormant, ADR-0011). [DERIVED DR-TC01]

## TCN-06 Vocal separation (DR-TE07)

| Candidate | Code licence | Weights licence | Training-data terms | Size / CPU | Status |
|---|---|---|---|---|---|
| Classical centre-channel / REPET / NMF (librosa) | ISC | none | none | none | ADM (baseline SP-A1.3) |
| Spleeter 2/4/5 stems (deezer/spleeter v1.4.0) | MIT (LICENSE file) | no separate weights licence stated; release assets sit in the MIT repository; README names none | Deezer-internal data (not in README; not verified in this job) | 2stems.tar.gz 73 109 797 B, 4stems 146 MB, 5stems 183 MB; TensorFlow, CPU-capable | ADM (conditional: weights licence implicit; confirm in register row, GOV-DR4) |
| Demucs v4 / HTDemucs (adefossez/demucs, repo MIT; facebookresearch/demucs archived 2024-04-24) | MIT | "not clear" (README License section) | MUSDB HQ + 800 extra songs; 6-source variant on Meta-internal data, "likely CC-NC-BY"; MUSDB has research-only parts | size not measured; CPU cost to be measured (DR-EX07) | EVAL (provisional; weights not admissible while terms unclear) |
| Open-Unmix umxhq | MIT | MIT (Zenodo 3370489) | MUSDB18-HQ (Zenodo 1117372: other-NC) | size not measured | EVAL (training data) |
| Open-Unmix umxl | MIT | CC BY-NC-SA 4.0 (README) | private stems dataset | — | EVAL (NC weights) |
| BS-RoFormer (lucidrains) / ZFTurbo Music-Source-Separation-Training | MIT / MIT | none shipped in the code repos; community checkpoints carry no checked terms | unknown | size not measured | UNV (per-checkpoint check; R-02) |
| MDX-Net / UVR model zoo (Anjok07/ultimatevocalremovergui) | MIT (GitHub licence) | per model, not checked | unknown | — | UNV (R-02) |
| demucs.cpp (sevagh) | MIT | converts Demucs weights | as Demucs | C++ runtime option | follows Demucs weights |

Gap: no separation model with fully verified weights AND training-data terms. Spleeter is the only admissible-conditional candidate; residual risk: Deezer data terms unstated. [DERIVED DR-TC01]

## TCN-07 Transcription (DR-TE08)

| Candidate | Code licence | Weights licence | Training-data terms | Size / CPU | Status |
|---|---|---|---|---|---|
| pYIN on stem (librosa) + heuristic segmentation | ISC | none | none | none | ADM (baseline) |
| basic-pitch (spotify/basic-pitch) | Apache-2.0 | model files ship in the repository under the repository licence | not verified (paper arXiv 2203.09893 names the datasets) | small CNN, CPU/ONNX | ADM (conditional: training data unchecked) |
| Beat This! (CPJKU/beat_this) beat/downbeat | MIT | MIT ("published model weights", README) | 16 beat datasets; README: "some of the training files are fully copyrighted or under limited Creative Commons licenses", user must assess | small 8.1 MB, final 78 MB per model | ADM (conditional: README disclaims training-data terms; GOV-RV1) |
| SOME (OpenVPI/SOME) singing note extraction | MIT | not stated in README | not stated | — | UNV |
| ROSVOT | not verified (no canonical repository found) | — | — | — | UNV |
| madmom | code BSD; models CC BY-NC-SA (existing note) | CC BY-NC-SA | — | — | EVAL (models) |
| essentia | AGPL-3.0 (GitHub) | per model, not checked | per model | C++ | ADM for code (ADR-0001); models UNV |
| Classic .txt as reference (SP-A2.5) | — | — | — | — | corpus, not a candidate |

## TCN-08 Known-lyrics alignment (DR-TE09)

| Candidate | Code licence | Weights licence | Training-data terms | Size / CPU | Status |
|---|---|---|---|---|---|
| WhisperX (m-bain/whisperX) + wav2vec2 CTC aligners | BSD-2-Clause | facebook/wav2vec2-base-960h Apache-2.0; jonatasgrosman/wav2vec2-large-xlsr-53-german Apache-2.0 (HF cards) | LibriSpeech (en); Common Voice (de); XLSR-53 pre-training data not verified | size not measured | ADM (en conditional on LibriSpeech terms; de conditional on XLSR-53 pre-training) |
| NeMo Forced Aligner (NVIDIA-NeMo/NeMo) | Apache-2.0 [existing note; repository moved, licence file not re-read] | nvidia/stt_en_fastconformer_hybrid_large_pc CC-BY-4.0 (HF card) | card lists LibriSpeech, Fisher, Common Voice, National Singapore Corpus, VCTK, SPGI, VoxPopuli, Europarl, MLS; Fisher/SPGI terms not verified | large dependency tree | UNV (training data) |
| Montreal Forced Aligner | MIT | acoustic-model licences not checked | not checked | CPU OK | UNV |
| aeneas (ReadBeyond/aeneas) | AGPL-3.0 | none | none | DTW on synthetic speech; speech-oriented | ADM (AGPL admissible, ADR-0001) |
| torchaudio MMS_FA | BSD-3 | CC BY-NC | — | — | EVAL (existing note) |
| Hyphenation (pyphen etc.) | LGPL/MPL | none | none | trivial | ADM (not re-verified) |

## TCN-09 Lyrics recognition / ASR (DR-TE10)

| Candidate | Code licence | Weights licence | Training-data terms | Size / CPU | Status |
|---|---|---|---|---|---|
| Whisper (openai/whisper) tiny/base/small | MIT | MIT ("model weights are released under the MIT License", README; HF card of whisper-tiny says Apache-2.0) | 680 k h weakly supervised web audio, not itemised (model card) | base.pt 145 262 807 B, SHA-256 in release URL; CPU OK for tiny/base | ADM (conditional: training data undisclosed; GOV-RV1) |
| faster-whisper + CTranslate2 | MIT / MIT | Systran/faster-whisper-* MIT (HF) | as Whisper | CT2 int8 CPU; base model.bin 145 217 532 B | ADM (same condition) |
| whisper.cpp (ggml) | MIT | converts Whisper weights | as Whisper | CPU, no Python | ADM (same condition) |
| Vosk | Apache-2.0 | per model (not checked) | per model | small offline models | UNV (per model) |
| wav2vec2-CTC per language | — | see TCN-08 | see TCN-08 | — | see TCN-08 |

## TCN-10 Inference runtime (DR-TE11)

| Candidate | Code licence | Notes | Status |
|---|---|---|---|
| ONNX Runtime CPU EP | MIT (PyPI metadata 1.32.0; github.com/microsoft/onnxruntime returned HTTP 404 on 2026-11-30, repository licence file not read) | de facto exchange format; SwiftF0 ships ONNX | ADM (licence re-check when the repository is reachable) |
| OpenVINO EP / OpenVINO | Apache-2.0 (GitHub) | Intel CPU/iGPU path; DR-TC10 vendor neutrality partial | ADM |
| CTranslate2 | MIT (GitHub) | ASR only; int8 CPU | ADM |
| ggml / whisper.cpp | MIT (GitHub) | ASR; Vulkan backend optional | ADM |
| ncnn | BSD-3-Clause (LICENSE.txt) | Vulkan; model conversion needed | ADM |
| tract | Apache-2.0 OR MIT (LICENSE) | Rust-native ONNX subset | ADM |
| burn | MIT (LICENSE-MIT) and Apache-2.0 (GitHub API) | Rust, wgpu | ADM |
| IREE | Apache-2.0 with LLVM exceptions [existing note, not re-read] | — | UNV |
| PyTorch CPU / TensorFlow | BSD-3 / Apache-2.0 [existing note] | experiments only; Spleeter needs TensorFlow | ADM (experiments) |

CPU throughput and iGPU paths are measured in DR-EX11, not here. [DERIVED DR-TE11]

## TCN-11 Packaging (DR-TE13)

Flatpak (launch runs in a transient `app-flatpak-*` scope, so it escapes the RC-SIM scope unless shown otherwise; R-25), AppImage, distribution packages (RPM/COPR), relocatable tarball, optional Bazzite integration (ujust recipe).

## TCN-12 Library storage (DR-TE14)

SQLite (public domain) with FTS5 (diacritics-insensitive tokenizer); embedded key-value stores; in-memory index rebuilt from scan.

## TCN-13 Evaluation datasets (DR-DS01..03)

Findings per need: DR-DS01 multitrack below; DR-DS02 songs and DR-DS03 singing datasets in free-songs-shortlist.md (SSOT for the song list, hashes and the OQ-16 finding). [DERIVED WP-M1-29]

| Need | Candidate | Terms found (primary) | Status |
|---|---|---|---|
| DR-DS01 | MUSDB18 / MUSDB18-HQ | Zenodo 1117372: licence other-NC (research/education) | EVAL |
| DR-DS01 | MoisesDB (240 tracks) | moises-ai/moises-db README: cc-by-nc-sa-4.0; the Zenodo record 10265363 is the paper PDF (CC BY 4.0), not the data | EVAL |
| DR-DS01 | MedleyDB 2.0 | Zenodo 1715175: restricted access; terms not read in this job | UNV (eval-only expected) |
| DR-DS01 | ccMixter stems / a cappella pairs | per upload CC BY / BY-SA / CC0 (see free-songs-shortlist.md) | ADM per item, after register row |
| DR-DS02 | free vocal songs | free-songs-shortlist.md | see there |
| DR-DS03 | vocadito, VocalSet, NUS-48E, SingStyle111, MIR-1K, Choral Singing Dataset, ESMUC Choir Dataset, DALI | free-songs-shortlist.md | none fits OQ-16 |
