---
id: technology-candidates
title: Technology candidates under evaluation (research note for development-roadmap.md §4)
status: draft
version: 0.2
date: 2026-11-29
depends_on: [development-roadmap, ADR-0028, ADR-0011, ADR-0020, ADR-0023]
traces: [CEO-14, ANA-111, ANA-112, SYS-16, SYS-18..SYS-20, DR-TE01..DR-TE17, DR-DS01..DR-DS03, DR-TC01]
prefix: TCN-
---

# Technology candidates

Rules:
- Candidates only. Nothing listed here is admitted. Admission happens through the docs/legal/third-party.md checklist and a register row before any use beyond reading documentation. [SOURCE docs/legal/third-party.md]
- Licences are indicative. DR-N09 checks code licence, weights licence and training-data terms per candidate and updates this note. [PROPOSAL]
- Decision rows, criteria, experiments, owners and LRMs: development-roadmap.md §4.2 (SSOT). This note holds only the named candidates. [DERIVED ADR-0008]
- Strong copyleft (GPL/AGPL) in the shipped product, and code reuse from GPL predecessors: admissible [DECISION ADR-0028]; every product component must be AGPL-3.0-compatible (third-party.md checklist item 2). Non-commercial / research-only items: eval-only per ADR-0023.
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
| C#/.NET + MonoGame or FNA | .NET game framework | Ms-PL | not admissible: Ms-PL is GPL/AGPL-incompatible (ADR-0028) |
| Python + pygame-ce | Python game library | LGPL-2.1 | packaging, real-time GC behaviour |
| Python + pyglet / Kivy | Python media/UI | BSD-3 / MIT | — |
| Tauri (web UI) / Flutter | web-tech shell / cross-platform UI | MIT/Apache-2.0 / BSD-3 | Flutter relevant for later mobile (SR-Z5) |
| Predecessors as reference or code source: UltraStar Deluxe (Pascal), Vocaluxe (C#), Performous (C++), UltraStar Play (Unity/C#) | reference implementations | GPL-2.0-or-later / GPL-3.0-or-later / GPL-2.0-or-later (parts differ) / MIT (checked 2026-11-30; re-check per file) | concepts, format behaviour and code reuse (ADR-0028; licensing.md §Third-party code + register row). UltraStar Play: own code MIT, but the Unity engine is proprietary and not admissible |

## TCN-02 Audio API level and library (DR-TE03)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| PipeWire native / JACK API via pipewire-jack / PulseAudio API via pipewire-pulse / ALSA | API level | system libraries | xrun callbacks differ per level |
| PortAudio | cross-platform library | MIT-style | statusFlags for under/overflow |
| miniaudio | cross-platform library | public domain / MIT-0 | single file |
| RtAudio | cross-platform library | MIT-like | — |
| cpal | Rust library | Apache-2.0 | xrun observability to verify |
| SDL3 audio | media layer | zlib | — |
| JUCE | C++ framework | AGPL-3.0 / commercial | admissible under AGPL-3.0; combined work AGPL-3.0 (ADR-0028) |

## TCN-03 Media decoding (DR-TE04)

FFmpeg libraries (LGPL build options), GStreamer (LGPL), libsndfile (LGPL-2.1), symphonia (Rust, MPL-2.0), dr_libs / minimp3 (public domain). Format coverage is checked against the DR-EX05 variant catalogue.

## TCN-04 i18n (DR-TE05)

Project Fluent (fluent-rs, python-fluent, fluent.js; Apache-2.0), GNU gettext (.po; libintl LGPL), ICU MessageFormat (Unicode licence), framework-native catalogues (Qt .ts, Flutter ARB).

## TCN-05 Live pitch detection (DR-TE06)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| YIN / pYIN, McLeod Pitch Method, autocorrelation/cepstrum | classical | own implementation or permissive library | baseline |
| CREPE-tiny / torchcrepe | neural f0 | MIT | CPU cost in RC-SIM |
| SPICE, FCPE, RMVPE, SwiftF0 | neural f0 | verify | — |
| PESTO | neural f0 | LGPL-3.0 (verify) | — |
| aubio | library | GPL-3.0-or-later | admissible; combined work AGPL-3.0 (ADR-0028) |

## TCN-06 Vocal separation (DR-TE07)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| Demucs v4 / HTDemucs | quality-oriented | MIT code; weights and training data to check | — |
| BS-RoFormer / Mel-RoFormer community weights | quality-oriented | often unclear | admission risk (R-02) |
| MDX-Net / UVR model zoo | mixed | varied | per-model check |
| Spleeter | speed-oriented | MIT (code and models) | quality vs newer models |
| Open-Unmix | speed-oriented | MIT code; weights trained on MUSDB18 (NC terms) | weights eval-only per ADR-0023 if NC |
| Classical centre-channel / spectral masking, REPET/NMF (librosa) | baseline SP-A1.3 | ISC (librosa) | always evaluated |

## TCN-07 Transcription (DR-TE08)

f0 on stem: pYIN (librosa, ISC), CREPE/torchcrepe (MIT), RMVPE, FCPE (verify). Note models: basic-pitch (Apache-2.0); singing-specific note extractors such as SOME, ROSVOT (verify). Beat/tempo: librosa (ISC), Beat This! (verify), BeatNet (verify); madmom (code BSD, models CC BY-NC-SA → eval-only per ADR-0023); essentia (AGPL-3.0-or-later → admissible, ADR-0028). Classic .txt as reference (SP-A2.5).

## TCN-08 Known-lyrics alignment (DR-TE09)

Whisper family with word timestamps (MIT); WhisperX (BSD-2; wav2vec2 alignment models with per-language licences); NeMo Forced Aligner (Apache-2.0); Montreal Forced Aligner (MIT; acoustic-model licences vary); torchaudio MMS_FA (weights CC BY-NC → eval-only per ADR-0023); aeneas (AGPL-3.0 → admissible, ADR-0028). Syllabification: hyphenation patterns (pyphen/Hyphen, LGPL/MPL).

## TCN-09 Lyrics recognition / ASR (DR-TE10)

Whisper (MIT) via faster-whisper / CTranslate2 (MIT) or whisper.cpp (MIT); Vosk (Apache-2.0; per-model licences); wav2vec2-CTC models (per-model licences).

## TCN-10 Inference runtime (DR-TE11)

ONNX Runtime (MIT) CPU EP, optional OpenVINO EP (Apache-2.0) for Intel CPU/iGPU; Vulkan-based: ncnn (BSD-3), IREE (Apache-2.0 with LLVM exceptions), ggml (MIT); Rust-native: tract (MIT/Apache-2.0), burn (MIT/Apache-2.0, wgpu); CTranslate2 (MIT) for ASR; PyTorch CPU (BSD-3) for experiments only.

## TCN-11 Packaging (DR-TE13)

Flatpak (launch runs in a transient `app-flatpak-*` scope, so it escapes the RC-SIM scope unless shown otherwise; R-25), AppImage, distribution packages (RPM/COPR), relocatable tarball, optional Bazzite integration (ujust recipe).

## TCN-12 Library storage (DR-TE14)

SQLite (public domain) with FTS5 (diacritics-insensitive tokenizer); embedded key-value stores; in-memory index rebuilt from scan.

## TCN-13 Evaluation datasets (DR-DS01..03)

| Need | Candidates | Indicative terms | Rule |
|---|---|---|---|
| DR-DS01 multitrack | MUSDB18 / MUSDB18-HQ, MedleyDB, MoisesDB, ccMixter stems | NC / NC-SA / research terms / CC BY or BY-SA per item | NC items eval-only (ADR-0023) |
| DR-DS02 free vocal songs | ccMixter, Free Music Archive, Jamendo items under CC BY / BY-SA / CC0 | per item | register row; no NC/ND; fetched by hash |
| DR-DS03 singing data | public singing datasets | per dataset | eval-only per ADR-0023 if NC |
