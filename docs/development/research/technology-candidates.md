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

Verified 2026-11-30 (WP-M1-28) at the primary source named in `Source` (file in the upstream repository, default branch; `GH:` = github.com). "Last push" = default-branch push date; "repo" = upstream repository size, not a build artefact. Verdict classes: admissible / admissible (v3-bound) / eval-only / excluded (ADR-0001, ADR-0023, third-party.md checklist item 2). A verdict is a licence verdict only (DR-TC01); bundle choice: stack-shortlist.md. [DERIVED]

| Candidate | Verified licence | Source | Maintenance (last push; latest release) | Repo | Verdict |
|---|---|---|---|---|---|
| Rust + Bevy | MIT OR Apache-2.0 | GH:bevyengine/bevy `Cargo.toml` | 2026-11-29; v0.20.1 (2026-10-28), pre-1.0 | 178 MB | admissible |
| Rust + macroquad | MIT OR Apache-2.0 | GH:not-fl3/macroquad `Cargo.toml` | 2026-08-18; no GitHub release | 19 MB | admissible |
| Rust + egui/eframe | MIT OR Apache-2.0 | GH:emilk/egui `Cargo.toml` | 2026-11-29; 0.37.0 (2026-10-15), pre-1.0 | 95 MB | admissible |
| Rust + iced | MIT | GH:iced-rs/iced LICENSE (GitHub SPDX MIT; workspace `Cargo.toml` inherits) | 2026-11-19 | 23 MB | admissible |
| Rust + Slint | tri-licence at the user's choice: Royalty-free 2.0 (proprietary, not OSI; excludes embedded), GPL-3.0-only, commercial. Documentation/examples MIT | GH:slint-ui/slint `LICENSE.md` | 2026-11-30; v1.19.1 (2026-11-24) | 114 MB | admissible via the GPL-3.0-only option (v3-bound: product build becomes AGPL-3.0-only); the royalty-free option is not AGPL-compatible |
| C++ + SDL3 | Zlib | GH:libsdl-org/SDL `LICENSE.txt` | 2026-11-30; release-3.4.20 (2026-11-03) | 150 MB | admissible |
| Dear ImGui | MIT | GH:ocornut/imgui `LICENSE.txt` | 2026-11-27 | 131 MB | admissible |
| C++ + Qt/QML | open-source Qt: LGPL-3.0 (most modules); some modules and Qt tools GPL-3.0 only (tools with Qt GPL exception 1.0); commercial | doc.qt.io/qt-6/licensing.html | 2026-11-30 (qt/qtbase) | 882 MB (qtbase) | admissible (LGPL-3.0: dynamic linking, relinkable); every used module needs its own check at admission; a GPL-only module makes the build GPL-3.0-bound |
| Godot | MIT (engine); third-party parts documented per file | GH:godotengine/godot `COPYRIGHT.txt`, GitHub SPDX MIT | 2026-11-26; 4.7.2-stable (2026-08-18) | 1946 MB | admissible (bundled third-party components checked at admission) |
| C#/.NET + Avalonia | MIT | GH:AvaloniaUI/Avalonia (GitHub SPDX MIT) | 2026-11-28 | 231 MB | admissible; .NET runtime itself not re-checked |
| C#/.NET + MonoGame | Ms-PL | GH:MonoGame/MonoGame `LICENSE.txt` ("Microsoft Public License (Ms-PL)") | 2026-11-28 | 117 MB | excluded (Ms-PL not admissible, third-party.md) |
| C#/.NET + FNA | Ms-PL | GH:FNA-XNA/FNA `licenses/LICENSE` | 2026-11-26 | 3 MB | excluded (Ms-PL) |
| Python + pygame-ce | LGPL-2.1 | GH:pygame-community/pygame-ce `docs/LGPL.txt`, `pyproject.toml` ("LGPL v2.1") | 2026-11-29; 2.5.8 | 46 MB | admissible (keep relinking possible) |
| Python + pyglet | BSD-3-Clause | GH:pyglet/pyglet (GitHub SPDX) | 2026-11-26 | 75 MB | admissible |
| Python + Kivy | MIT | GH:kivy/kivy (GitHub SPDX) | 2026-11-29 | 79 MB | admissible |
| Tauri (web UI) | Apache-2.0 per GitHub SPDX of the repository LICENSE (crate manifests inherit the workspace value; dual MIT/Apache not confirmed) | GH:tauri-apps/tauri | 2026-11-30 | 112 MB | admissible; web-view runtime from the OS (not re-checked) |
| Flutter | BSD-3-Clause | GH:flutter/flutter (GitHub SPDX) | 2026-11-30 | 477 MB | admissible |
| UltraStar Deluxe (Pascal) | GPL-2.0-or-later (LICENSE = GPLv2; file header "either version 2 of the License, or (at your option) any later version", e.g. `src/base/UCommon.pas`; GitHub search reports 2 files with "or later" text, not every file checked) | GH:UltraStar-Deluxe/USDX `LICENSE` | 2026-11-30 | 258 MB | admissible as code source (ADR-0001), per-file check at reuse |
| Vocaluxe (C#) | GPL-3.0 (README badge "GPLv3"; GitHub SPDX GPL-3.0; whether "-only" or "-or-later" is not stated in the files read) | GH:Vocaluxe/Vocaluxe `LICENSE.txt`, `README.md` | 2026-11-20 | 703 MB | admissible as code source; treat as v3-bound until a per-file check |
| Performous (C++) | GPL-2.0-or-later; some parts more liberal (listed in `docs/license`: Boost-1.0, CC BY 4.0, CC BY-SA 3.0, OFL, Apache-2.0 fonts) | GH:performous/performous `LICENSE.md`, `docs/license/` | 2026-11-26 | 84 MB | admissible as code source; CC BY-SA 3.0 assets only per item |
| UltraStar Play (Unity/C#) | own code MIT (copyright 2018 UltraStar Play contributors, repo `UltraStar-Deluxe/Play`); needs the proprietary Unity engine | GH:UltraStar-Deluxe/Play `LICENSE` | not assessed | not assessed | own code admissible as a reference or code source; the engine path is excluded (proprietary) |

Open points: Tauri crate-level and Vocaluxe/Qt per-file licences are not fully verified; they are deliberately left to the admission step (third-party.md). Dependencies of a candidate (transitive crates, NuGet, pip) are not screened here (ADR-0027: checked at the product-stack ADR).

## TCN-02 Audio API level and library (DR-TE03)

Verified 2026-11-30 (WP-M1-28); sources as in TCN-01. [DERIVED]

| Candidate | Verified licence | Source | Maintenance (last push; latest release) | Repo | Verdict |
|---|---|---|---|---|---|
| PipeWire native / JACK via pipewire-jack / PulseAudio via pipewire-pulse / ALSA | PipeWire: MIT (`COPYING` "Copyright © 2018 Wim Taymans … Permission is hereby granted"); the API levels are system libraries | GH:PipeWire/pipewire `COPYING` | 2026-11-27 | 41 MB | admissible; system-library exception for system-provided libraries (third-party.md item 2); linking `libpipewire` directly is MIT |
| PortAudio | MIT-style (LICENSE.txt, GitHub SPDX unclassified) | GH:PortAudio/portaudio `LICENSE.txt` | 2026-11-20 | 6 MB | admissible (permissive); exact text of the licence is custom, recorded verbatim at admission |
| miniaudio | dual: Unlicense (public domain) or MIT-0 at the user's choice | GH:mackron/miniaudio `miniaudio.h` footer | 2026-11-24 | 318 MB | admissible |
| RtAudio | MIT-style permission notice (Gary P. Scavone) | GH:thestk/rtaudio `LICENSE` | 2026-10-27 | 2 MB | admissible |
| cpal | Apache-2.0 | GH:RustAudio/cpal `Cargo.toml` | 2026-11-28; v0.18.2 (2026-08-16) | 10 MB | admissible |
| SDL3 audio | Zlib | GH:libsdl-org/SDL `LICENSE.txt` | 2026-11-30 | 150 MB | admissible |
| JUCE | modules dual-licensed AGPLv3 / commercial JUCE licence; README does not say "or later" | GH:juce-framework/JUCE `LICENSE.md` | 2026-11-27 | 284 MB | admissible, treated as AGPL-3.0-only = v3-bound; any other use falls under the JUCE EULA (not admissible) |

## TCN-03 Media decoding (DR-TE04)

Verified 2026-11-30 (WP-M1-28). Format coverage against the DR-EX05 catalogue is not part of this note. [DERIVED]

| Candidate | Verified licence | Source | Maintenance (last push) | Repo | Verdict |
|---|---|---|---|---|---|
| FFmpeg libraries | LGPL-2.1-or-later by default; GPL when built with `--enable-gpl`, non-redistributable with `--enable-nonfree` | ffmpeg.org/legal.html | 2026-11-30 | 503 MB | admissible as LGPL build (no `--enable-gpl`/`--enable-nonfree`; LGPL compliance checklist applies); some codecs have patent notes outside this screen |
| GStreamer | core packages LGPL (FAQ: all code in core packages is LGPL; GPL code is not accepted into plugins, LGPL plugins may use external GPL libraries); core repo `COPYING` = LGPL-2.1 | gstreamer.freedesktop.org FAQ (licensing), GH:GStreamer/gstreamer `COPYING` | 2026-11-29 | not assessed | admissible (LGPL packages only) |
| libsndfile | LGPL-2.1 | GH:libsndfile/libsndfile `COPYING` | 2026-10-28; slow cadence | 32 MB | admissible; WAV/FLAC/Ogg; MP3 support via external libraries (not assessed) |
| symphonia | MPL-2.0 | GH:pdeljanov/Symphonia `symphonia/Cargo.toml` | 2026-11-25 | 3 MB | admissible (MPL-2.0 without Exhibit B, file-level copyleft) |
| dr_libs | dual: public domain (Unlicense) or MIT-0 | GH:mackron/dr_libs `dr_wav.h` footer | 2026-11-26 | 5 MB | admissible |
| minimp3 | CC0-1.0 | GH:lieff/minimp3 `LICENSE` | 2026-11-22 | 18 MB | admissible |

## TCN-04 i18n (DR-TE05)

Verified 2026-11-30 (WP-M1-28). [DERIVED]

| Candidate | Verified licence | Source | Maintenance (last push) | Repo | Verdict |
|---|---|---|---|---|---|
| Project Fluent: fluent-rs | Apache-2.0 | GH:projectfluent/fluent-rs (GitHub SPDX; workspace manifest) | 2026-09-27 | 1 MB | admissible; slow cadence (pre-1.0 `fluent-bundle`) |
| python-fluent | Apache-2.0 | GH:projectfluent/python-fluent `fluent.runtime/pyproject.toml` | 2026-06-01 | 1 MB | admissible |
| fluent.js | Apache-2.0 | GH:projectfluent/fluent.js (GitHub SPDX) | 2026-05-22 | 10 MB | admissible; low activity |
| GNU gettext (.po) | tools and manual GPL (manual GPL/FDL); runtime `libintl` LGPL, per gnu.org manual §Licenses | gnu.org/software/gettext/manual (Licenses) | not assessed | not assessed | admissible (tools are build-time, libintl LGPL); version numbers (-only/-or-later) not verified |
| ICU MessageFormat (ICU) | Unicode License v3 | GH:unicode-org/icu `LICENSE` | 2026-11-28 | 5565 MB | admissible (permissive; attribution) |
| Framework-native catalogues (Qt .ts, Flutter ARB, Godot gettext/CSV) | follow the framework licence | see TCN-01 | — | — | follows the framework verdict |

## TCN-05 Live pitch detection (DR-TE06)

| Candidate | Class | Indicative licence | Note |
|---|---|---|---|
| YIN / pYIN, McLeod Pitch Method, autocorrelation/cepstrum | classical | own implementation or permissive library | baseline |
| CREPE-tiny / torchcrepe | neural f0 | MIT | CPU cost in RC-SIM |
| SPICE, FCPE, RMVPE, SwiftF0 | neural f0 | verify | — |
| PESTO | neural f0 | LGPL-3.0 (verify) | — |
| aubio | library | GPL-3.0-or-later | admissible (ADR-0001) |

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

f0 on stem: pYIN (librosa, ISC), CREPE/torchcrepe (MIT), RMVPE, FCPE (verify). Note models: basic-pitch (Apache-2.0); singing-specific note extractors such as SOME, ROSVOT (verify). Beat/tempo: librosa (ISC), Beat This! (verify), BeatNet (verify); madmom (code BSD, models CC BY-NC-SA → eval-only per ADR-0023); essentia (AGPL-3.0-or-later → admissible, ADR-0001). Classic .txt as reference (SP-A2.5).

## TCN-08 Known-lyrics alignment (DR-TE09)

Whisper family with word timestamps (MIT); WhisperX (BSD-2; wav2vec2 alignment models with per-language licences); NeMo Forced Aligner (Apache-2.0); Montreal Forced Aligner (MIT; acoustic-model licences vary); torchaudio MMS_FA (weights CC BY-NC → eval-only per ADR-0023); aeneas (AGPL-3.0 → admissible, ADR-0001). Syllabification: hyphenation patterns (pyphen/Hyphen, LGPL/MPL).

## TCN-09 Lyrics recognition / ASR (DR-TE10)

Whisper (MIT) via faster-whisper / CTranslate2 (MIT) or whisper.cpp (MIT); Vosk (Apache-2.0; per-model licences); wav2vec2-CTC models (per-model licences).

## TCN-10 Inference runtime (DR-TE11)

ONNX Runtime (MIT) CPU EP, optional OpenVINO EP (Apache-2.0) for Intel CPU/iGPU; Vulkan-based: ncnn (BSD-3), IREE (Apache-2.0 with LLVM exceptions), ggml (MIT); Rust-native: tract (MIT/Apache-2.0), burn (MIT/Apache-2.0, wgpu); CTranslate2 (MIT) for ASR; PyTorch CPU (BSD-3) for experiments only.

## TCN-11 Packaging (DR-TE13)

Verified 2026-11-30 (WP-M1-28). Packaging tools are build-time/distribution tools; the format choice itself is DR-AD10 (not decided here). Flatpak launch runs in a transient `app-flatpak-*` scope, so it escapes the RC-SIM scope unless shown otherwise (R-25). [DERIVED]

| Candidate | Verified licence | Source | Maintenance (last push) | Repo | Verdict |
|---|---|---|---|---|---|
| Flatpak | LGPL-2.1 | GH:flatpak/flatpak `COPYING` | 2026-11-26 | 60 MB | admissible (tool; runtime/SDK contents checked per component at DR-AD10) |
| AppImage (AppImageKit, appimagetool) | MIT ("MIT License … If not stated otherwise within the individual file or subdirectory") | GH:AppImage/appimagetool and GH:AppImage/AppImageKit `LICENSE` | appimagetool 2026-11-06; AppImageKit 2026-07-26 (legacy repo) | 0 MB / 15 MB | admissible (tool); bundled libraries checked per component |
| Distribution packages (RPM/COPR) | system tooling, no component licence | — | — | — | admissible; no product-licence impact |
| Relocatable tarball | none (own build output) | — | — | — | admissible; licences of bundled libraries apply (third-party.md checklist) |
| Bazzite integration (ujust recipe) | recipe is own text; Bazzite itself not distributed | — | — | — | admissible as optional, never the only path (SYS-25) |

## TCN-12 Library storage (DR-TE14)

SQLite (public domain) with FTS5 (diacritics-insensitive tokenizer); embedded key-value stores; in-memory index rebuilt from scan.

## TCN-13 Evaluation datasets (DR-DS01..03)

| Need | Candidates | Indicative terms | Rule |
|---|---|---|---|
| DR-DS01 multitrack | MUSDB18 / MUSDB18-HQ, MedleyDB, MoisesDB, ccMixter stems | NC / NC-SA / research terms / CC BY or BY-SA per item | NC items eval-only (ADR-0023) |
| DR-DS02 free vocal songs | ccMixter, Free Music Archive, Jamendo items under CC BY / BY-SA / CC0 | per item | register row; no NC/ND; fetched by hash |
| DR-DS03 singing data | public singing datasets | per dataset | eval-only per ADR-0023 if NC |
