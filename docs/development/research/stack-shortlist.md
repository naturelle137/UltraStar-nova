---
id: stack-shortlist
title: Product-stack shortlist for DR-EX02 (two bundles and one reserve)
status: draft
version: 0.1
date: 2026-11-30
depends_on: [technology-candidates, development-roadmap, ADR-0001, ADR-0021, ADR-0023]
traces: [WP-M1-28, DR-N09, DR-TE01..DR-TE05, DR-TE13, DR-TC01..DR-TC09, DR-EX02, DR-EX03, OQ-25, R-26, R-33]
---

# Product-stack shortlist (WP-M1-28)

Scope: shortlist for the DR-EX02 slices (WP-M1-33, WP-M1-35); not a product-stack decision (DR-AD01 is WP-M1-37 and the cto). Nothing here is adopted; no dependency is added; no register row (third-party.md). Candidate licences: technology-candidates.md TCN-01..04, TCN-11 (verified 2026-11-30). All ratings [PROPOSAL]; licence verdicts [DERIVED] from the cited primary sources. Criteria: development-roadmap.md §4.1 DR-TC01..TC09.

## 1. Inputs and rules applied

- OQ-25 (owner preference on language/UI framework): not answered at 2026-11-30 (open-questions.md row open; decision issue #41 has no reply). Default applied: cto decides by DR-TE01/02 criteria with DR-TC05 weighted high; CEO veto window after the ADR (GOV-ES4, DR-AD01). A later answer re-ranks this list only; the slices run regardless (non-blocking). [SOURCE open-questions.md OQ-25]
- Gates: TC01 licence (AGPL-3.0-compatible, ADR-0001; NC/ND eval-only, ADR-0023) and TC09 Gamescope/controller. A bundle that fails either is dropped (DR-EX02). Bundle = language/runtime + UI/game framework + audio library + decoding + i18n + packaging candidate.
- Host-runnability (ADR-0021, DR-DX02): measured slices run on the host inside the RC-SIM scope wrapper, never via `distrobox enter`; the dev build must therefore be a bundled/relocatable artefact or built with a host-side user toolchain.
- Evidence level: licences are verified at primary sources; TC09 and host-runnability are desk-pre-screen expectations from documentation, confirmed or refuted by the slices (DR-EX02 stop rule). No code was built or run in this job (host_execution: none).

## 2. Gate results

TC01 licence (all mandatory components of the bundle, from TCN-01..04, TCN-11):

| Candidate / component | TC01 | Basis |
|---|---|---|
| Bevy, cpal, symphonia (MPL-2.0), fluent-rs | pass | MIT OR Apache-2.0 / Apache-2.0 / MPL-2.0 / Apache-2.0; AGPL-3.0-compatible |
| Godot (engine) | pass | MIT; bundled third-party parts to be checked at admission (`COPYRIGHT.txt`) |
| SDL3, Dear ImGui, miniaudio, minimp3/dr_libs | pass | Zlib / MIT / Unlicense-or-MIT-0 / CC0 + Unlicense-or-MIT-0 |
| FFmpeg (LGPL build) | pass with condition | LGPL-2.1-or-later only without `--enable-gpl`/`--enable-nonfree`; GPL build would also be AGPL-compatible but widens obligations |
| gettext (build tools) + libintl | pass | GPL tools are build-time; libintl LGPL; version suffix not verified |
| Qt (alternative, not shortlisted) | pass with condition | LGPL-3.0 modules only; GPL-only modules bind the build |
| Slint (alternative, not shortlisted) | pass via GPL-3.0-only option | v3-bound; royalty-free licence not AGPL-compatible |
| MonoGame, FNA | FAIL | Ms-PL (not admissible) → .NET game-framework bundles are out; Avalonia (MIT) remains licence-admissible |

TC09 Gamescope/controller (desk pre-screen): Gamescope renders applications through Xwayland and nested on a normal desktop; the project target is nested Gamescope under RC-DEV/RC-SIM (Gamescope README: runs on top of X11/Wayland desktops, applications run in its own Xwayland). [SOURCE github.com/ValveSoftware/gamescope README] Whether a framework fits is therefore a matter of X11/Wayland support, Vulkan/GL surface creation and gamepad API. Expectation by bundle: SDL3 (X11 and Wayland video backends, gamepad API; documented upstream), Godot (X11/Wayland, controller mapping built in), Bevy (winit + gilrs). These are expectations from framework documentation not re-read here; each is a pass/fail check in the slice. Gate status: all three bundles "expected pass, to be measured"; none is known to fail.

Host-runnability expectation (ADR-0021):

| Bundle | Expectation | Risk |
|---|---|---|
| A (Rust + Bevy) | host-side user toolchain (rustup in the user's home, no root) builds natively on the host; or build in the container and run on the host if the container glibc ≤ host glibc. Runtime needs system `libasound`/PipeWire (present on Bazzite) and Wayland/X11 libs loaded dynamically | long first build; Bevy system headers (alsa, udev, wayland) for compile-time |
| B (Godot) | official prebuilt editor/export-template binaries run unmodified on the host; no build toolchain; GDExtension code (pitch) would need a C++/Rust toolchain | native pitch/audio extension would reintroduce a toolchain |
| R (C++ + SDL3) | CMake + compiler on the host (or static SDL3/miniaudio/ImGui bundled; FFmpeg shared libs bundled next to the binary) | build-system complexity (TC05) |

## 3. Ratings TC03..TC08 (H = good, M = medium, L = weak)

TC02 is indicative only in slices (DR-EX02) and not rated here. TC10 not relevant (inference not in scope).

| Criterion | A: Rust + Bevy | B: Godot | R: C++ + SDL3 |
|---|---|---|---|
| TC03 portability (Linux→Windows→macOS→mobile) | H (Windows/macOS/mobile targets; mobile maturity M) | H (all targets, export templates) | H (SDL3 all targets incl. mobile; effort per platform higher) |
| TC04 i18n | M (fluent-rs; own screen plumbing) | H (built-in translation: gettext .po/CSV, plurals, locale switch) | M (gettext or ICU; own plumbing) |
| TC05 solo-maintainability with agents, high weight | M (strong agent proficiency in Rust; Bevy API churn pre-1.0 (0.20) makes version bumps costly) | H (GDScript readable for a mid-level programmer; very large documentation base; editor tooling; GDScript test tooling via GUT/gdUnit is third-party, not assessed) | M-L (C++ build/memory complexity; large predecessor code to reuse: Performous, GPL-2.0-or-later) |
| TC06 community/longevity | H (very active: 50 k stars; pre-1.0) | H (MIT, 121 k stars; 4.7.2) | H (SDL3 actively released; long history) |
| TC07 integration fit (real-time audio, harness callable) | M-H (cpal gives direct duplex and device streams; core codec/scoring crates callable from the Python harness via CLI/FFI; xrun visibility via cpal callbacks to verify) | M (built-in audio server is not low-latency by design; microphone input exists but latency/xrun observability weak → needs native extension or PipeWire sidecar; DR-EX03 decides) | H (miniaudio/PipeWire direct; full control of audio callback and xruns) |
| TC08 footprint | M (static binary, a few tens of MB; Bevy compile size large) | M (export template roughly tens of MB; engine overhead on iGPU not measured) | H (smallest) |
| Predecessor reuse (ADR-0001) | none | none | Performous (C++, GPL-2.0-or-later) concepts/code reuse feasible |

## 4. Shortlist

Bundle A: Rust + Bevy; audio cpal (or PipeWire client crate) for duplex; decoding symphonia; i18n fluent-rs; packaging evaluated per DR-AD10 (tarball/AppImage-class first, Flatpak only with the R-25 scope step). Rationale: agent proficiency in Rust is high, direct audio-callback control (TL-K5 xrun observability), permissive licences throughout (TC01 clean), contrasts with B on engine paradigm and audio path. Risk: Bevy pre-1.0 churn and thin built-in UI for menus/i18n; pin the version in the slice.

Bundle B: Godot 4 (GDScript; GDExtension only where measured necessary); audio and i18n built in; decoding via the engine's importers (MP3/WAV/Ogg) plus FFmpeg-LGPL only if DR-EX05 formats require it. Rationale: best followability for the owner (TC05 high), built-in controller mapping and translations, zero build toolchain for the host-runnable dev build. Risk: audio input latency/xrun observability (the slice must prove DR-EX03 via AT-02 or fall back to a native sidecar; stop rule applies if xruns are not observable), engine binary size, note highway performance on iGPU unmeasured.

Reserve R: C++ + SDL3 (+ Dear ImGui for tooling UI) with miniaudio (or PipeWire direct), FFmpeg-LGPL/minimp3, gettext. Rationale: fully permissive stack at TC01, strongest real-time control, direct reuse path from Performous; weakest on TC05. Used only if A or B fails a gate or is not host-runnable (RP-02); a 3rd slice only then (DR-EX02).

Not shortlisted: Qt/QML (licence ok via LGPL-3.0, module checks and build/host complexity, UI-centric rather than custom highway), Slint (v3-bound only via GPL-3.0 option, young ecosystem), Avalonia/.NET (MonoGame/FNA excluded; .NET runtime and audio story not screened), Python + pygame-ce/pyglet/Kivy (real-time GC behaviour and packaging; DR-TC05 weaker for the shipped product), egui/iced/macroquad (UI-centric or low release cadence; macroquad has no release since 2026-08), Flutter/Tauri (web/UI shells with weak real-time audio story; later mobile relevance only, SR-Z5).

Outcome RP-02: at least two bundles pass TC01; TC09 expected to pass for all, to be measured in the slices. No re-plan needed now. If a slice finds a TC09 failure, reserve R is the next slice.

## 5. Open uncertainties

- TC09 and host-runnability are not measured here (slices WP-M1-33/35).
- Bevy and Qt per-crate/per-module licences, Tauri workspace licence, gettext and Vocaluxe version suffixes are not fully verified (marked in TCN-01..04).
- Transitive dependency licences per bundle (cargo, Godot third-party) are not screened; ADR-0027 puts that at the product-stack ADR.
- Ratings TC04..TC08 are desk estimates from documentation and prior knowledge, not measurements.
