---
id: development-roadmap
title: Development roadmap – subsystems, interfaces, technology evaluation, experiments, architecture sequence, dev environment, integration, validation, releases, near-term initiatives
status: approved
version: 0.15
date: 2026-12-26
depends_on: [src-00, src-02, src-03, src-04, src-05, src-06, hoshin-top-level, hoshin-song-processing, maturity-levels, metrics, strategic-roadmap, ADR-0001, ADR-0002, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015, ADR-0016, ADR-0017, ADR-0018, ADR-0019, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0030, ADR-0031, ADR-0032]
traces: [CEO-14, CEO-16, CEO-20, CEO-50, CEO-51, CEO-52, CEO-53, CEO-54, CEO-55, CEO-56, CEO-60, CEO-61, ANA-36, ANA-37, ANA-111, ANA-112, ANA-113, SYS-15..SYS-27, SYS-32, FLD-70..FLD-72, FLD-97, FLD-98, HKS-16..HKS-20, HKS-39, C-12]
prefix: DR-
---

# Development roadmap

Notation: maturity-levels.md notation (`ML-Cn≥Lk`, `L5[Pn]`, `@MDk`, `:scope`). KPI IDs, thresholds, RC/LC/DS/VM/AC: metrics.md (SSOT, KPI-G01); no threshold value is restated here. Capabilities, milestones, ML-F proofs, ML-A paths: maturity-levels.md. Target states SR-H*, sync rows SR-SY-*, decision points SR-DP*: strategic-roadmap.md. Sizes: S = one HQ job / one PR; M = 2–4 jobs; L = 5–8 jobs; larger items are split [PROPOSAL basis CEO-56]. HQ job kinds: plan, research, implement, fix, review, docs, qa (src-00 common brief). Candidate technologies (§4, research note `docs/development/research/technology-candidates.md`) are candidates only, never admitted (docs/legal/third-party.md).

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| DR-00 | This document derives the technical development path from strategic-roadmap.md: subsystems, interfaces, technology evaluation, experiments, architecture decision sequence, dev environment, integration order, validation programme, performance track, releases, dependencies, near-term initiatives. It is structured by subsystem, not by field. Every item maps to an SR target state and a sync row (ADR-0019 consequence). | [SOURCE CEO-14]; [DERIVED ADR-0019] |
| DR-01 | No long-term binding technology decision is taken here. Product stack, models, runtime, packaging and data representation are decided by later ADRs at their latest responsible moment (LRM, §3.3) on experiment evidence (§5). Decisions taken now are cheap, reversible and unblock immediate work: ADR-0020 (tooling language), ADR-0021 (dev environment, data directories, host execution of measured runs), ADR-0022 (repository layout for tooling, experiments, fixtures, evidence). | [SOURCE CEO-14, CEO-55]; [DECISION ADR-0020, ADR-0021, ADR-0022] |
| DR-02 | Horizons follow SR-H1..H3. Detail decreases: H1 (ML-T1, ML-P1, ML-T2, ML-P2) concrete; ML-T1/ML-P1 at work-package grain (§12); H2/H3 coarse (§13). Rolling wave per SR-U2. | [SOURCE ADR-0019, SR-02] |
| DR-03 | Classic-first product track and F3 evidence track run in parallel from the start; they join at ML-P3 (ADR-0015). Both tracks start with tooling that does not depend on the product stack (§12 P0). | [SOURCE ADR-0015, SR-PR4] |
| DR-04 | Progress counts only through credited capability levels (ML-01); this document schedules work, maturity-levels.md credits it (ML-R2). | [SOURCE ML-01, ML-R2] |
| DR-05 | Observation 2026-11-29 (dev PC): a process started via `distrobox enter` under a host `systemd-run --user --scope` runs in the container's cgroup, not in the scope; `systemd-run` is absent inside a fedora-toolbox container. RC-SIM limits therefore do not apply to container-exec'd processes. Host provides uv 0.13, just, gamescope 3.17, PipeWire tools. | [DERIVED observation]; consequence [DECISION ADR-0021] |

## 1. Subsystem map

Columns: ML-C = capabilities the subsystem realises (primary in bold); Path = level path to the H1/H2 exits (maturity-levels.md §7 SSOT); SR = target states served. All rows [DERIVED maturity-levels.md §4/§5, strategic-roadmap.md §3]; responsibility cut [PROPOSAL].

| ID | Subsystem | Responsibility (in / not in) | ML-C | Path (H1 → H2) | SR | Interfaces | Lead KPIs | Open TE |
|---|---|---|---|---|---|---|---|---|
| DR-SUB01 | Audio I/O and latency engine | In: duplex playback + capture, device selection, audio output clock (master timeline, DR-AP03), xrun/discontinuity reporting, latency measurement and offset compensation, mixing of accompaniment. Not: pitch analysis, decoding policy. | **ML-C18**; ML-C1, ML-C2 (runtime part) | C18 L1 → L2 (P1) → L5[P2] → L5[P4] | SR-H1.F4, SR-H1.F1, SR-H2.F4 | DR-IF06, DR-IF16 | TL-K5, KPI-01, TL-K7 | DR-TE03, DR-TE04 |
| DR-SUB02 | Microphone pitch detection (live) | In: real-time f0/voicing/onset of one microphone stream with timestamps and confidence. Not up to the MVP: multi-singer (ADR-0015; first regular release, OQ-27). Not: offline transcription of stems (DR-SUB07b; shared technology possible, ML-D28). | **ML-C2** | L1 → L2 (pitch ADR) → L3 (P1) → L5[P2] | SR-H1.F1 | DR-IF07 | TL-K4.S, TL-K3.S, KPI-01.FB | DR-TE06 |
| DR-SUB03 | Scoring engine | In: pitch + timing scoring against the song model incl. confidence-flagged/reduced segments (`:auto`), deterministic replay mode, versioned scoring rules, per-note result log. Not: new scoring methods (SR-Z8). | **ML-C3** | L1 (early, SR-LA2) → L2:classic (P1 baseline) → L3:classic → L5[P2] → L3:auto (P3) → L5[P4] | SR-H1.F1, SR-H2.F1 | DR-IF08, DR-IF07, DR-IF01, DR-IF11 | TL-K6, KPI-10, SP-K6 | rules spec (DR-AD04) |
| DR-SUB04 | Playback, timeline and presentation | In: song timeline derived from the audio clock; lyrics/note highway; live pitch feedback; result screens rendering; presentation-timestamp logging; optional classic background video [PROPOSAL]. Not: video as karaoke source (ML-C10). | **ML-C1** | L1 → L2 → L3 (P1) → L5[P2] → L5[P4] | SR-H1.F1 | DR-IF09, DR-IF06, DR-IF01 | TL-K7, TL-K5, KPI-01.FB | DR-TE02 |
| DR-SUB05 | Song data model and classic codec | In: in-memory song model (ADR-0015 a); classic UltraStar .txt parse/validate/write; variant catalogue; encoding handling; conformance suite. Not: own on-disk format (ADR-0039). | **ML-C5**; ML-C15 (model + export) | C5 L1 → L3 (P1) → L4 (P2); C15 export L1 (T2) | SR-H1.F2, SR-H1.F3, SR-H2.F3 | DR-IF01, DR-IF02 | KPI-02, KPI-16 | DR-TE17 (ADR-0039) |
| DR-SUB06 | Library | In: song-folder scan (classic + plain audio, ANA-18), metadata extraction, persistent index, rescan/change detection, search, browse, organisation and collections, readiness store and display. Not: preparation itself. | **ML-C6, ML-C7, ML-C8, ML-C9** | C6 L3:classic (P1) → L4 (P2) → L3:auto (P3) → L4; C7 L3 → L5[P2]; C8 L3 → L5[P4]; C9 L1:auto (lookahead) → L2/L3:auto (P3) → L5[P4] | SR-H1.F2, SR-H2.F2 | DR-IF03, DR-IF14 (product side), DR-IF02 | KPI-03, KPI-04, KPI-05, KPI-06, KPI-07, SP-K7 | DR-TE14 |
| DR-SUB07 | Song-preparation pipeline | Sub-components: 07a separation (ST1), 07b transcription (ST2), 07c known-lyrics alignment (ST3-A), 07d lyrics recognition (ST3-R), 07e assembly + confidence + readiness verdict + .txt export (ST4), 07f orchestration: job queue, cache, background scheduling, modes MD1–MD4 (ST5). Not: model training (dormant, ADR-0011). | **ML-C11..ML-C16** | C11..C13 L1 (T1) → L2 (T2) → L3@MD1 (P3) → L4@MD2 (P4); C14 L1 (T2), further iff OQ-13; C15 L1 (T2) → L2 → L3 (P3) → L5[P4]@MD2; C16 L1 (optional, T1) → L3@MD1 (P3) → L5[P4]@MD2 | SR-H1.F3, SR-H2.F3, SR-H3.F3 | DR-IF04, DR-IF03, DR-IF05, DR-IF01, DR-IF11 | SP-K1..K10, TL-K1 | DR-TE07..TE10, DR-AD08, DR-AD11 |
| DR-SUB08 | Inference runtime | In: local execution of admitted models; CPU baseline; optional vendor-neutral acceleration; thread/priority caps; resource accounting. | **ML-C20** | L1 (T1, recommended) → L2 (ML-F14) → L3 (P3) → L4 (P4) | SR-H1.F4, SR-H2.F4 | DR-IF05 | SP-K8, SP-K9 | DR-TE11 |
| DR-SUB09 | Game shell and UI | In: application shell, screens, game flow select → sing → result, highscores/personal bests, settings incl. latency calibration UI, correction UI (ML-C15 L3), i18n catalogues (German first). | **ML-C4, ML-C22**; UI parts of ML-C7, ML-C8, ML-C9, ML-C15 | C4 L3:loop (P1) → L5[P2]:full; C22 L1 → L3:de (P1) → L5[P2]:de → L5[P4]:en | SR-H1.F1, SR-H2.F1 | DR-IF15, DR-IF10, DR-IF03 | TL-K2, KPI-15, KPI-09 | DR-TE02, DR-TE05 |
| DR-SUB10 | Platform integration layer | In: Gamescope full-screen, controller input mapping, launch entry for Bazzite gaming mode, XDG paths, OS-specific code behind one boundary (SYS-27), GPU device selection. | **ML-C17**; ML-C21 (encapsulation part) | C17 L1 (ML-F3) → L3 → L5[P2] | SR-H1.F4 | DR-IF16, DR-IF17 | KPI-08, OA-02, OA-03 | DR-TE02, DR-TE13 |
| DR-SUB11 | Evaluation harness and corpus tooling | In: `USN_CORPUS_DIR` access, lyric-free manifests, ground-truth derivation (SP-C2), DS-CUR screening (SP-C3), frozen splits, metric implementations with known-answer tests, held-out ledger, aggregated lyric-free reports with KPI-G42 stamps, fixture generators (DS-FIX, DS-SYN, DS-LIB-SCALE, DS-LIB-FAULT, DS-Q). Not part of the shipped product. | **ML-C23** | L1 → L2 (T1) → L3 (automated report job + CI on fixtures) | SR-H1.F3 | DR-IF11, DR-IF13, DR-IF14, DR-IF02 | KPI-12 | decided: ADR-0020 |
| DR-SUB12 | NUC simulation profile tooling | In: RC-SIM wrapper (`systemd-run --user --scope`, `taskset`, ballast, MemoryMax), host-hygiene sampling, cgroup/DRM readouts, KPI-11 checks, B-CAL v0/v1, RC-SIM-STRESS/-iGPU variants, RC-SIM-CAL owner script. | **ML-C19** | L1 → L2 (T1) → L3 (P2: automated stamping) | SR-H1.F4, SR-H2.F4 | DR-IF12, DR-IF13 | KPI-11, TL-K8 | decided: ADR-0018 mechanism, ADR-0021 host execution |
| DR-SUB13 | Packaging and distribution | In: installable Linux build, reproducible build, install/launch on Bazzite and one non-Bazzite Linux, footprint. Format: relocatable tarball ([ADR-0037](../decisions/0037-packaging-format.md)). Not: Windows and later (SR-Z3..Z6). | **ML-C21** | L1 → L2 → L3 (CI artefact) → L5[P2] | SR-H1.F4 | DR-IF17 | KPI-14, TL-K8 (storage) | DR-TE13 |
| DR-SUB14 | CI and quality gates | In: `scripts/check.sh` gate, GitHub Actions jobs aggregated in `ci-ok`, VM-01 suites, fixture-based end-to-end tests, licence/media guards. No corpus in CI (ADR-0006). | ML-E5 for all L3 credits | grows with each subsystem | all SR-H1/H2 | DR-IF10, DR-IF13 | VM-01 suites (KPI-03, 06..09, 12, 14..16), KPI-10 F | — |
| DR-SUB15 | Product instrumentation and test automation | In: product event log (monotonic clock, ms resolution), presentation timestamps, scoring event log, preparation chunk log, headless/scripted control interface, state query. Needed by TL-K2, TL-K3.S, TL-K7, KPI-01, KPI-04, KPI-15, TL-K1 procedure. | cross-cutting (no ML-C) | from first product code (DR-AP09) | all | DR-IF10 | enables TL-K*, KPI-* measurement | with DR-AD01 |

## 2. Technical interfaces (contract level)

Contracts state inputs, outputs and invariants only; data types, encodings and transport are fixed by the implementing ADRs. Every contract gets a version string and a contract test suite (DR-TV03) once implemented. All contracts [PROPOSAL] unless marked; content basis in the `basis` field.

```yaml
- id: DR-IF01
  name: Song model API (in-memory, format-independent)
  between: producers (DR-SUB05 classic codec, DR-SUB07e assembly) -> consumers (DR-SUB03, DR-SUB04, DR-SUB09, DR-SUB06 metadata)
  content: >
    Song = metadata (title, artist, language, year, genre, source refs) + media refs (audio, optional
    accompaniment, optional video/cover) + timing base (song time in seconds as primary axis; optional
    tempo/beat grid for classic data and display quantisation) + voices[] (one in the MVP, ADR-0015) of
    lines[] of notes {start, duration, pitch (MIDI number, may be fractional for auto data), kind
    (normal | golden | freestyle | rap; extensible), syllable text, confidence (null for classic)} +
    segment confidence/reduction flags + provenance (classic | auto + pipeline/version stamp).
  invariants:
    - Consumers never read on-disk formats directly (ADR-0015 a).
    - Notes within a voice are ordered and non-overlapping; durations > 0; song time monotonic.
    - Text is Unicode (NFC); lyrics are content, not UI (ADR-0002).
    - A reduced segment (no notes, contour only, or no lyrics) is representable without fake data (FLD-98, SP-F5/F7).
    - Classic songs round-trip through the model without loss of scoring-relevant data (KPI-16 analogue for classic).
  versioning: semantic version of the model schema; additive changes preferred.
  verified_by: DR-IF02 conformance suite; consumer contract tests on DS-FIX.
  basis: [ADR-0015 a, SP-I1, SP-G4.1, ANA-113, ADR-0039]
- id: DR-IF02
  name: Classic UltraStar .txt codec
  between: files <-> DR-IF01
  inputs: .txt bytes + referenced media paths
  outputs: song model or a validation result {fatal | warnings[] with catalogued reason codes}
  invariants:
    - Variant catalogue (format versions/#VERSION, header variants such as #MP3 vs #AUDIO, encodings incl. legacy 8-bit, relative mode, duets P1/P2, note kinds, #GAP/#BPM/#START/#END/#VIDEOGAP, medley/preview tags) is explicit; unsupported variants produce a reason code, never a silent misparse.
    - write(parse(x)) preserves notes, syllables and timing within beat quantisation (KPI-16).
    - The same conformance suite (inputs + expected model JSON + expected reason codes) applies to the tooling reference implementation and the product implementation (ADR-0020).
  verified_by: KPI-16 suite, KPI-02 (corpus), DS-FIX variant/defect fixtures.
  basis: [ML-C5, ML-F4, SP-C2, SP-G4.2, SR-LA1]
- id: DR-IF03
  name: Library <-> preparation orchestration (readiness)
  between: DR-SUB06 <-> DR-SUB07f
  content: >
    Readiness state per song from a closed enum (draft: classic-valid | classic-invalid(reason) |
    not-prepared | queued | preparing(progress, stage) | playable | playable-reduced(flags) |
    fallback-offered(options) | failed(reason)); transitions are events; triggers: on-demand (MD1),
    enqueue background (MD2), cancel, retry, invalidate (pipeline version change).
  invariants:
    - Every failure ends in a defined state with a reason code and fallback offer (SP-F chain); no crash (ML L3, KPI-07).
    - State survives restart; interrupted preparation resumes or restarts deterministically.
    - A playable verdict is only issued with complete artefacts for the whole song (TL-K1 oracle (c)).
  versioning: enum is extensible (MD3 states, SR-LA8); state v1 (state-transition part): [ADR-0041](../decisions/0041-readiness-contract-v1.md); the false-ready part (SP-K7) closes OQ-12 (DR-AD09).
  verified_by: KPI-07 suite (VM-12 scenarios), ML-F15.
  basis: [SP-I2, OQ-12, FLD-87, ML-C9, ML-F15]
- id: DR-IF04
  name: Preparation stage contract
  between: DR-SUB07f orchestrator <-> stages 07a..07e
  inputs: source audio ref + content hash; upstream artefacts; stage parameters; resource caps (threads, RAM); cancel token
  outputs: artefacts (e.g. accompaniment, vocal stem, f0 contour, note events, beat grid, aligned syllables) + per-segment confidence + resource profile {peak RSS, CPU time, wall time, RTF} + stamp {stage id, method, model version/hash, params hash}
  invariants:
    - Deterministic for fixed inputs, version and seed (reproducibility, KPI-G42).
    - Cache key = audio content hash + stage version + params hash; a version change invalidates dependants (ML-R3 detectability).
    - Stages are replaceable behind the contract (strand alternatives SP-A*, fallbacks SP-F*).
    - Incremental variant (chunk in/chunk out with lead position) is a later extension for MD3/MD4, not required before ML-F12.
  verified_by: stage contract tests on DS-FIX; harness runs (DR-IF11).
  basis: [SP-I3, HKS-17, SP-A5.1..A5.3, ADR-0013]
- id: DR-IF05
  name: Inference runtime abstraction
  between: stages 07a..07d <-> DR-SUB08
  inputs: model artefact (format per DR-TE11) + hash; device policy (default CPU); thread cap; precision
  outputs: tensors/results; measured latency and memory
  invariants:
    - CPU path always available and default (SYS-20); acceleration optional and vendor-neutral where possible (SYS-19).
    - A model admitted for the product has a third-party register row (code, weights, training-data terms).
    - dGPU results count only per the RC-DEV dGPU rule (metrics.md §2.1).
  verified_by: EX11 equivalence spot checks; SP-K9 in RC-SIM.
  basis: [SP-I3, ML-C20, ML-F14, SYS-16, SYS-18..20]
- id: DR-IF06
  name: Audio engine <-> game
  between: DR-SUB01 <-> DR-SUB04, DR-SUB03, DR-SUB02, DR-SUB15
  outputs: playback position on the audio output clock (song time) with device timestamps; capture stream frames with capture timestamps; xrun/underrun/overrun events; reported device latency; measured round-trip latency and active compensation offset
  invariants:
    - One master clock (audio output); no component keeps an independent wall-clock song timer (TL-K7).
    - Xruns and discontinuities are observable and logged (TL-K5 needs backend counts).
    - Real-time callbacks never block on disk, locks held by non-real-time threads, or inference.
  verified_by: VM-04 (AT-02 always, AT-03 when available), TL-K5, TL-K7, KPI-01.
  basis: [ML-C18, BZ-14, BZ-17, FLD-67, FLD-92/93]
- id: DR-IF07
  name: Live pitch frames
  between: DR-SUB02 -> DR-SUB03, DR-SUB04
  outputs: stream of {song time (compensated), f0 or unvoiced, confidence, onset flag}
  invariants:
    - Timestamped in song time after latency compensation; frame rate and algorithmic delay stated in the method ADR.
    - Same input file gives the same frames (offline replay mode for TL-K6.D and conformance).
  verified_by: TL-K4.S, TL-K3.S, KPI-01.FB on DS-SYN / DS-REC-R.
  basis: [ML-C2, ML-F2, ANA-29]
- id: DR-IF08
  name: Scoring engine
  between: DR-IF01 song model + DR-IF07 frames + scoring settings -> DR-SUB09, DR-SUB15, harness
  outputs: per-note results, line bonuses, totals, rule version; event log entries (detected onsets for TL-K3.S)
  invariants:
    - Deterministic given identical inputs (TL-K6.D replay).
    - Rule version stamped on every score; highscores keep the rule version (comparability after rule changes).
    - Confidence/reduction flags are consumed: reduced segments are scored by a declared reduced mode or excluded and the exclusion is reported (ML-C3 :auto, SP-F5).
    - Callable offline in batch (song + performance WAV or pitch track -> JSON) by the harness for VM-08, SP-K6 and KPI-10, using the product implementation or a conformance-equal reference (ADR-0020).
  verified_by: KPI-10, TL-K6, golden score vectors (DS-SYN), SP-K6.
  basis: [ML-C3, SP-I1, FLD-97/98, R-13, ADR-0015 c]
- id: DR-IF09
  name: Presentation timing
  between: DR-SUB04 -> DR-SUB15
  outputs: presentation timestamps (present/vblank) of note/line start events and pitch-indicator updates
  invariants: monotonic clock shared with the event log; one-frame uncertainty stated (TL-K7 tolerance)
  verified_by: TL-K7 with the DS-FIX sync song; KPI-01.FB
  basis: [TL-K7, KPI-01.FB]
- id: DR-IF10
  name: Product instrumentation and test-automation interface
  between: product <-> harness, CI, RC-SIM jobs
  content: >
    (a) Event log: append-only, machine-readable, monotonic clock, ms resolution; events at least t_sel,
    t_play, line/note presentation, detected onsets, xruns, readiness transitions, preparation chunk
    completion, UI input-to-presentation. (b) Control: scripted input (navigate, select, start, abort),
    folder injection, settings, quit; state query (current screen, library state, readiness, score).
    (c) Headless/offscreen mode for CI where rendering is not under test.
  invariants:
    - Allowed only in test/dev builds or behind an explicit flag; no network listener by default (local processing, no telemetry; DR-AP15).
    - Driving the product through this interface uses the normal user flow; no per-song parameters (KPI-G20..G22).
  verified_by: KPI-15, KPI-08, TL-K2 procedure, TL-K1 procedure.
  basis: [metrics.md TL-K1 procedure, TL-K2, TL-K3.S, KPI-04, KPI-15]
- id: DR-IF11
  name: Harness <-> product components
  between: DR-SUB11 -> DR-SUB05, DR-SUB07 (stages, CLI), DR-SUB03 (batch scoring), DR-SUB15
  inputs: song IDs/paths from manifests; split; stage or product command; RC/LC
  outputs: per-song results under USN_WORK_DIR; aggregated lyric-free report (DR-IF13)
  invariants:
    - Evidence is produced with the implementation that is credited (product build, or a reference proven conformance-equal; ADR-0020); otherwise the report says so and does not count for product levels.
    - Held-out runs are only issued with a ledger entry (KPI-G40/G41).
  verified_by: KPI-12 suite.
  basis: [ADR-0012, ADR-0016, VM-02, ML-E2/E3]
- id: DR-IF12
  name: RC-SIM wrapper
  between: harness/CI-local jobs -> host user systemd
  inputs: profile version, LC, product/harness command (host-executable), exposure plan
  outputs: run record: cgroup limits read back, PIDs-in-scope check, CPU time vs quota, peak memory, DRM device enumeration, host-hygiene verdict (valid/invalid), stamps
  invariants:
    - Measured processes run on the host inside the scope (DR-05, ADR-0021); a run where any measured PID is outside the scope cgroup is invalid.
    - Harness/loggers on CPUs 6–9 outside the scope; ballast lifecycle bound to the product (ADR-0018).
  verified_by: KPI-11 (a)–(e).
  basis: [ADR-0018, metrics.md §2.2, ADR-0021]
- id: DR-IF13
  name: Evidence report and ledger
  between: harness, RC-SIM wrapper -> repository (docs/evidence/, ADR-0022)
  content: front matter with KPI-G42 stamps (metrics.md version, KPI block versions, split, gate list, RC version + calibration, LC, product commit, method/model versions, seeds); per-KPI n, estimate, 95 % CI, strata, residual-bias note; no lyrics, no audio, no per-song text.
  verified_by: KPI-12 (report template check); reviewer at credit (ML-R8).
  basis: [KPI-G12, KPI-G40..G42, ML-E1..E4, ADR-0006]
- id: DR-IF14
  name: Corpus manifest and split
  between: USN_CORPUS_DIR -> harness; frozen artefacts in docs/evidence/
  content: per song a stable ID (content hash), relative paths, durations, header metadata without lyrics, parse status/reason; split/vN and gate-c/vN as ID lists with seed and procedure version.
  invariants: lyric-free; reproducible from the corpus; changes create a new version (ML-R3).
  basis: [ADR-0006, ADR-0012, DS-CUR, DS-DEV/HO, DS-GATE-C]
- id: DR-IF15
  name: i18n catalogue contract
  between: DR-SUB09 (all UI) <-> catalogues
  invariants: no user-facing literal in code (KPI-09 check); message IDs stable; plural and locale-aware formatting; fallback locale de until en exists; song lyrics never pass through catalogues.
  basis: [ADR-0002, ML-C22, KPI-09]
- id: DR-IF16
  name: Platform layer
  between: core subsystems <-> OS (paths, audio backend binding, input devices, GPU selection, launch environment)
  invariants: OS/distribution-specific code only behind this layer (review check, ML-C21 L2); core builds without Bazzite specifics.
  basis: [SYS-25..27, ML-C21, SR-PR8]
- id: DR-IF17
  name: Install and launch contract
  between: DR-SUB13 artefact <-> Bazzite desktop, Bazzite gaming mode (Gamescope), non-Bazzite Linux
  invariants: XDG-compliant config/data/cache locations; launchable from gaming mode without desktop dialogs (OA-02); uninstall leaves user songs untouched.
  basis: [ML-C17, ML-C21, KPI-14, OA-01, OA-02]
```

## 3. Architecture

### 3.1 Guiding principles

| ID | Principle | Basis | Marker |
|---|---|---|---|
| DR-AP01 | Evidence-gated commitments: a technology or architecture ADR is taken at its LRM (§3.3), citing ML-E2/E4 evidence and the third-party admission result (ML-E7). Before that, work proceeds behind interfaces. | CEO-52, CEO-55, ADR-0011, SR-PR6 | [DERIVED] |
| DR-AP02 | Song model as hub; on-disk formats only behind codecs (DR-IF01/02). | ADR-0015 a, ADR-0039 | [SOURCE ADR-0015] |
| DR-AP03 | Audio output clock is the master timeline; renderer, scoring and logs derive song time from it; logs use one monotonic clock. | BZ-14, TL-K7, TL-K2 | [PROPOSAL] |
| DR-AP04 | Real-time isolation: the playback/capture/scoring path never waits on disk, preparation or inference; heavy work runs at lower priority, preferably in a separate process (crash and OOM isolation, KPI-07 "worker OOM"). | BZ-19, KPI-07, C-12 (decoupling stays an ADR, DR-AD11) | [PROPOSAL] |
| DR-AP05 | Measure what you ship: RC-SIM evidence runs host-executable artefacts (packaged build, or host-runnable uv environment for tooling), never container-exec'd processes. | DR-05, ADR-0009, SYS-32 | [DECISION ADR-0021] |
| DR-AP06 | CPU baseline always; acceleration optional, vendor-neutral where possible; dGPU never a tacit requirement. | SYS-16, SYS-18..20 | [SOURCE] |
| DR-AP07 | OS-specific code behind the platform layer (DR-IF16); review check on every PR touching it. | SYS-27 | [SOURCE] |
| DR-AP08 | Graceful degradation: failures become readiness/fallback states with reason codes, never crashes or silent wrong data. | ML L3, FLD-87, FLD-98 | [DERIVED] |
| DR-AP09 | Instrumented by design: event log and test-automation interface exist from the first product commit (DR-IF10). | metrics.md §6 procedures | [DERIVED] |
| DR-AP10 | i18n from the first UI string (DR-IF15). | ADR-0002 | [SOURCE] |
| DR-AP11 | Shared logic between tooling and product (classic codec, scoring rules, metrics oracles) is pinned by language-neutral conformance suites; reuse the same implementation where the stack allows. | SR-05 a, R-27 | [DECISION ADR-0020] |
| DR-AP12 | Reuse-first and licence gate first: no component enters product or evidence chain without the third-party checklist. | ADR-0011, docs/legal/third-party.md, R-02 | [SOURCE] |
| DR-AP13 | Simplicity: one local single-user application (+ optional worker process); no plugin framework, no network service in the game process (the one exception is the opt-in LAN helper process of the song wishes, off by default, [PFS-58](plain-file-songs.md)), no cloud, no telemetry; no generic abstraction before a second concrete implementation exists. | CEO-55, ANA-117, BZ-24 | [DERIVED] |
| DR-AP14 | Preparation artefacts are content-addressed and version-stamped (DR-IF04); results are reproducible and regressions detectable (ML-R3). | KPI-G42, ML-R3 | [PROPOSAL] |
| DR-AP15 | No audio, lyrics or per-song outputs leave the machine or enter the repository; evidence is aggregated and lyric-free. | ADR-0006, VIS-43 | [SOURCE ADR-0006] |

### 3.2 Initial architecture sketch [PROPOSAL; component level only; not binding before DR-AD01/DR-AD11]

```mermaid
flowchart LR
  subgraph GP[Game process]
    UI[DR-SUB09 game shell + UI + i18n]
    PL[DR-SUB10 platform layer]
    AE[DR-SUB01 audio engine<br/>master clock]
    PD[DR-SUB02 live pitch]
    SC[DR-SUB03 scoring]
    PR[DR-SUB04 timeline + presentation]
    SM[(DR-IF01 song model)]
    CC[DR-SUB05 classic codec]
    LB[DR-SUB06 library + readiness store]
    IN[DR-SUB15 event log + test automation]
  end
  subgraph WP[Preparation worker - separate process, option B]
    OR[DR-SUB07f orchestrator, queue, cache]
    ST[07a-07e stages]
    RT[DR-SUB08 inference runtime]
  end
  subgraph TL[Tooling - not shipped]
    HA[DR-SUB11 harness + fixtures]
    RS[DR-SUB12 RC-SIM wrapper]
  end
  CC --> SM
  ST -->|assembly 07e| SM
  SM --> SC
  SM --> PR
  AE --> PR
  AE --> PD --> SC
  LB <-->|DR-IF03| OR
  OR --> ST --> RT
  UI --> LB
  UI --> PR
  PL --- AE
  PL --- UI
  HA -->|DR-IF10/IF11| IN
  HA -->|DR-IF11 batch| ST
  HA -->|DR-IF11 batch| SC
  RS -->|DR-IF12 scope| GP
  RS -->|DR-IF12 scope| WP
```

| ID | Option | Content | Pro | Contra | Decided by | Marker |
|---|---|---|---|---|---|---|
| DR-ARC-A | Single process, single language | Game and preparation in one process/language; preparation in low-priority threads. | Simplest build and packaging. | F3 model ecosystem may not exist in the game language; OOM/crash of preparation kills the game; priority isolation weaker under BZ-19. | DR-AD01 + DR-AD11 | [PROPOSAL] |
| DR-ARC-B | Game process + preparation worker process | Worker communicates via DR-IF03/IF04 (local IPC or files); may use another language/runtime than the game. | Real-time isolation (DR-AP04), OS-level priority/cgroup weights, crash/OOM isolation, polyglot freedom (game in a real-time-suited stack, F3 in the model ecosystem), MD1 at ML-P3 can be a subprocess call. | Two runtimes to package; IPC contract to maintain; footprint (TL-K8 storage/RAM). | DR-AD11 after EX12/EX14 | [PROPOSAL]; working hypothesis for sketches [HYPOTHESIS] |

### 3.3 Architecture decision sequence

Rule: an ADR in this table is taken only after its preceding evidence exists, and at the latest at its LRM; until then the default applies. Owner per CEO-16 and ADR-0016 change authority; escalation format: docs/governance/governance.md GOV-ES5, GOV-T1. All rows [PROPOSAL basis DR-AP01, SR-PR6, SR-PR9] unless marked.

| ID | Decision (ADR to write) | Preceded by | LRM (latest responsible moment) | Owner | Reversibility / cost of later change | Default until decided |
|---|---|---|---|---|---|---|
| DR-AD00 | Tooling language, dev environment, repo layout | — | now | cto (agent) | high: tooling is separate from product | [DECISION ADR-0020, ADR-0021, ADR-0022] |
| DR-AD01 | Product stack: Godot 4, Rust gdext core and separate Python preparation | [ADR-0028](../decisions/0028-product-stack.md); integration and RC-SIM evidence in WP-M1-52 | Before product code | CEO | medium | First integration verifies the unmeasured combination |
| DR-AD02 | Live pitch method (DR-TE06) | DR-EX04 | ML-C2 L2 credit | cto | high (behind DR-IF07) | MPM (ADR-0031); walking-skeleton method until native acceptance |
| DR-AD03 | Classic codec scope: supported variants, reason codes, conformance suite v1: [ADR-0030](../decisions/0030-classic-codec-scope.md) | DR-EX05 (ML-F4) | DS-CUR screening (ML-D29); ML-C5 L2 | cto | high | [DECISION ADR-0030]: parse what the reference parser handles; flag the rest |
| DR-AD04 | Scoring rules v1 (tolerances, reduced mode, versioning): [ADR-0034](../decisions/0034-scoring-rules-v1.md) | DR-EX06 (ML-F5), VM-09 (a) | ML-C3 L2:classic | cto; CEO confirms perceived fairness at the gate (OA-09) | medium: changes invalidate highscore comparability → rule version stamped (DR-IF08) | [DECISION ADR-0034]: v0 plus ±40 ms timing tolerance per note; the product scores v0 until WP-M2-37 |
| DR-AD05 | Strand selection ADRs ST1, ST2, ST3-A (ST3-R iff OQ-13) incl. admission results (DR-TE07..10) | DR-EX07..EX10 at F (AC-T2) | ML-T2 exit | cto | high (behind DR-IF04/IF05) | Best dev-subset candidate, flagged provisional |
| DR-AD06 | Inference runtime and acceleration policy (DR-TE11) | DR-EX11; ≥ 1 strand at L2 (ML-D26) | ML-C20 L2 (before ML-P3 needs ML-C20 L3) | cto | medium (model export formats) | CPU runtime used in DR-EX07..10; M2: CPU onnxruntime ([ADR-0032](../decisions/0032-song-preparation-architecture.md)) |
| DR-AD07 | Song-data representation (DR-TE17): [ADR-0039](../decisions/0039-pipeline-composition.md) | DR-EX05, DR-EX12, ML-C15 L1 | ML-C15 L2 | cto | medium | [DECISION ADR-0039]: in-memory model; classic .txt as only on-disk import/export |
| DR-AD08 | Pipeline composition (stem vs mix input, sequential vs joint, note-informed alignment): [ADR-0039](../decisions/0039-pipeline-composition.md) | DR-EX12 (ML-F10) | ML-C15 L2 | cto | high | [DECISION ADR-0039]: simplest sequential pipeline on the vocal stem (ML-F10 fallback) |
| DR-AD09 | Readiness contract v1: [ADR-0041](../decisions/0041-readiness-contract-v1.md) (state-transition part); the SP-K7 part (false-ready rate) closes OQ-12 | DR-EX13 (kpi-07-product), ML-C15 L2 (SP-K7 part) | ML-C9 L2:auto | cto; CEO sees UX at ML-P4 gate (OA-15) | high | [DECISION ADR-0041]: states, reasons, flags and offers the product supports; offers `CLASSIC`, `RETRY`, ML-F15 fallback for the rest |
| DR-AD10 | Packaging format: [ADR-0037](../decisions/0037-packaging-format.md); build pipeline (WP-M3-10); distribution channel (GitHub releases, ADR-0037) | DR-EX18 | Before ML-C21 L3 (CI artefact), i.e. before ML-P2 release-candidate preparation | cto (format); CEO (channel beyond GitHub releases) | medium (re-packaging is mechanical if DR-IF17 holds) | Tarball published as GitHub release |
| DR-AD11 | Preparation/playback decoupling and process model (C-12; DR-ARC-A vs B) | DR-EX12, DR-EX14 (ML-F11) | Before the first ML-C16 L4@MD2 evidence (ML-F11, start of ML-P4 work) | cto | medium (IPC seam DR-IF03/IF04 limits cost) | ML-P3 MD1 via subprocess invocation of the pipeline (reversible); M2: on-demand worker process ([ADR-0032](../decisions/0032-song-preparation-architecture.md)); decided for MD2: [ADR-0045](../decisions/0045-preparation-process-model.md) |
| DR-AD12 | Performance-class split (ML-A6) / permanent offline-only (ML-A5) | DR-EX14, DR-EX15; KPI-G33 guard (RC-SIM-CAL or explicit CEO decision) | SR-DP09 | cto temporary; CEO permanent | low (product promise) | ML-A5 temporary (SR-DP09 default) |
| DR-AD13 | Progressive (MD3) architecture: incremental stage contract, scheduling | DR-EX15 positive (ML-F12) | Any MD3 investment beyond the spike (SR-PR6) | cto | medium | No MD3 work beyond the spike |
| DR-AD14 | Second-platform abstraction refinements | SR-DP11 | Start of SR-Z3 | cto | medium | DR-IF16 review check only |

```mermaid
flowchart LR
  EX01[EX01 RC-SIM] --> AD01{{AD01 product stack}}
  EX02[EX02 stack slices] --> AD01
  EX03[EX03 audio] --> AD01
  EX04[EX04 live pitch] --> AD02{{AD02 pitch method}}
  EX05[EX05 corpus coverage] --> AD03{{AD03 codec scope}}
  EX06[EX06 scoring baseline] --> AD04{{AD04 scoring rules v1}}
  EX07[EX07 ST1] --> AD05{{AD05 strand ADRs}}
  EX08[EX08 ST2] --> AD05
  EX09[EX09 ST3-A] --> AD05
  EX10[EX10 ST3-R] -.->|iff OQ-13| AD05
  EX11[EX11 runtime] --> AD06{{AD06 runtime}}
  AD05 --> AD06
  EX05 --> AD07{{AD07 data repr.}}
  EX12[EX12 pipeline comb.] --> AD07
  EX12 --> AD08{{AD08 pipeline}}
  EX13[EX13 readiness] --> AD09{{AD09 readiness v1}}
  EX18[EX18 packaging] --> AD10{{AD10 packaging}}
  EX12 --> AD11{{AD11 decoupling/worker}}
  EX14[EX14 offline budget] --> AD11
  EX14 --> AD12{{AD12 class split / offline}}
  EX15[EX15 lead-time spike] --> AD12
  EX15 --> AD13{{AD13 MD3 arch}}
  AD01 --> P1[ML-P1 product work]
  AD05 --> T2[ML-T2]
  AD07 --> P3[ML-P3]
  AD11 --> P4[ML-P4]
```

### 3.4 Reversibility analysis

| Decision | Locked in after decision | Cost of later change | Seam that limits cost | When cost jumps | Marker |
|---|---|---|---|---|---|
| Product language/framework (DR-AD01) | All product code, build, packaging, agent familiarity | High after ML-P1 (rewrite of SUB01–06, 09, 10) | DR-IF01/02 conformance, DR-IF06/15/16, references in tooling (DR-AP11) | After ML-P1 code exists; again after release (user data, settings) | [DERIVED] |
| Audio library (part of DR-AD01) | DR-SUB01 implementation | Medium | DR-IF06; platform layer | After latency compensation and xrun handling are tuned (ML-C18 L5) | [DERIVED] |
| Live pitch method | DR-SUB02 | Low | DR-IF07 | Highscore comparability if scoring depends on frame characteristics (rule version) | [DERIVED] |
| Scoring rules | Score semantics, highscores | Medium | Rule version on every score (DR-IF08) | After first release (user highscores) | [DERIVED] |
| Strand models | DR-SUB07 stages, cached artefacts | Low–medium | DR-IF04/05; cache invalidation by version | After ML-P4 (L5 re-evidence, ML-R3; user caches re-prepared) | [DERIVED ML-R3] |
| Inference runtime | Model export formats, packaging size | Medium | DR-IF05 | After several stages ship on it | [DERIVED] |
| Song-data representation | Data at rest, interop | Medium if an own on-disk format ships | DR-IF01/02; SR-DP05 default avoids an own format | First release that stores auto songs in an own format | [DERIVED SR-DP05] |
| Process model (DR-ARC-A/B) | Packaging, IPC | Medium | DR-IF03/04 are process-agnostic | After ML-P4 release | [DERIVED] |
| Packaging format | Install path, update path for users | Low–medium | DR-IF17 | After the first GitHub release ships (ADR-0037) | [DERIVED] |
| GPL/AGPL material in product (ADR-0001) | Product as a whole bound to AGPL-3.0 | Very high / effectively irreversible after release | Own files stay EUPL-1.2 and separate (licensing.md §Third-party code) | First distributed build containing it | [DECISION ADR-0001] |
| Tooling language (ADR-0020), dev env (ADR-0021), layout (ADR-0022) | Tooling code only | Low | Separate from product | — | [DECISION] |

## 4. Technology evaluation and selection plan

### 4.1 Common criteria

| ID | Criterion | Use | Basis | Marker |
|---|---|---|---|---|
| DR-TC01 | Licence: code, weights and training-data terms pass the third-party checklist; AGPL-3.0-compatible (checklist item 2); GPL/AGPL admissible in the shipped product (ADR-0001). NC/ND/research-only: local evaluation only, recorded (ADR-0023). | gate (pass/fail) | ADR-0001, docs/legal/third-party.md, R-02, ADR-0023 | [SOURCE]; eval-only rule [DECISION ADR-0023] |
| DR-TC02 | NUC-class performance: fits RC-SIM limits under the relevant LC with KPI F thresholds (TL-K5, KPI-01, SP-K8/K9 indicative); CPU-only result mandatory; measured with a host-runnable build (ADR-0021). | gate at the ADR; indicative from L1 (SR-LA3) and in stack slices | ADR-0009, ADR-0018, SYS-15, KPI-G32 | [SOURCE] |
| DR-TC03 | Linux-first portability toward Windows → macOS → mobile (no Linux-only lock-in; Raspberry Pi last). | rated | SYS-25..27, ANA-67..72, C-14 | [SOURCE] |
| DR-TC04 | i18n support (catalogues, plurals, locale formatting, extraction/check tooling). | rated (UI-bearing choices) | ADR-0002, KPI-09 | [SOURCE] |
| DR-TC05 | Solo-maintainability with AI agents: mainstream, well documented, high agent proficiency, readable for a self-described mid-level programmer, small build complexity, good test tooling. | rated (weight high) | CEO-56, ANA-59..61 | [DERIVED] |
| DR-TC06 | Community and longevity: maintained releases, maintainer base, adoption, no single-vendor dependency risk. | rated | VIS-27 | [DERIVED] |
| DR-TC07 | Integration fit: real-time suitability where needed; callable from the harness (DR-IF11) or conformance-testable; fits DR-IF*; dev builds host-runnable (bundled/relocatable libraries or a host-side user toolchain; ADR-0021). | rated | DR-AP11, R-27 | [DERIVED] |
| DR-TC08 | Footprint: RAM and storage within TL-K8 (incl. packaging size). | rated | TL-K8, SP-K9 | [DERIVED] |
| DR-TC09 | Gamescope/controller compatibility (UI/game framework, input, launch). | gate for UI stack | SYS-21/22, ML-C17 | [SOURCE] |
| DR-TC10 | Vendor neutrality of acceleration (CPU baseline; Intel/AMD iGPU paths; no CUDA-only). | rated (inference) | SYS-18..20 | [SOURCE] |

Selection record: every DR-TE decision is an ADR (ML-E7) listing candidates, gate results (TC01, TC02, TC09 where applicable), ratings, evidence links, admission checklist result and register rows. [SOURCE ADR-0011, ML-E7]

### 4.2 Open decisions

Named candidates, indicative licences (incl. corrections) and per-candidate notes are in the research note `docs/development/research/technology-candidates.md` (TCN-*). It lists candidates only; nothing is admitted, and DR-N09 verifies the licences. This table is the SSOT for the decision rows. [PROPOSAL]

| ID | Decision | Candidate classes (named: TCN-*) | Key criteria | Required experiments | Owner | Reversibility / cost of change | LRM | Interim |
|---|---|---|---|---|---|---|---|---|
| DR-TE01 + DR-TE02 | Product language/runtime and UI/game framework (evaluated as stack bundles) | Rust + game/UI framework; C++ + media layer or UI framework; game engine; C#/.NET + UI/game framework; Python + game library; web-tech shell / cross-platform UI. Predecessor projects as references or as code source (ADR-0001). TCN-01 | TC09 gate, TC01 gate, host-runnable dev build (TC07, ADR-0021), TC05 high, TC02 (indicative only in slices), TC03, TC04, TC07 (harness callability of codec/scoring core), TC06 | DR-EX02 (2 bundles by default; a 3rd only if both fail a gate), DR-EX03 | CEO decision (ADR-0028) | low after ML-P1 code | DR-AD01 | none (no product code) |
| DR-TE03 | Linux audio API level and audio library | API level: PipeWire native, JACK via pipewire-jack, PulseAudio via pipewire-pulse, ALSA; cross-platform audio libraries. TCN-02 | Duplex sync, xrun observability (TL-K5), device timestamps (TL-K2 t_play, KPI-01), quantum/latency control, Windows/macOS backends (TC03), works in a Gamescope session and in the chosen packaging | DR-EX03 (inside DR-EX02 slices) | cto | medium (DR-IF06) | DR-AD01 | — |
| DR-TE04 | Media decoding (MP3/WAV/FLAC per ANA-18; other classic audio containers as found by DR-EX05; optional video) | multimedia frameworks (LGPL builds); single-format decoder libraries. TCN-03 | Format coverage vs corpus variant catalogue, licence build options, footprint, seek accuracy | DR-EX05 (formats found), DR-EX02 | cto | medium | DR-AD01 | video part decided: ADR-0038; tooling may use any admitted decoder |
| DR-TE05 | i18n mechanism | message-format catalogues; gettext; ICU MessageFormat; framework-native. TCN-04 | TC04, KPI-09 automatability (hard-coded string detection), translator tooling, German plurals/formatting | DR-EX02 (one translated screen per slice) | cto | low–medium | DR-AD01 | — |
| DR-TE06 | Live microphone pitch detection | classical estimators; small neural f0 models. TCN-05 | TL-K4.S F, KPI-01.FB, CPU share in RC-SIM LC-1, octave-error robustness, algorithmic delay | DR-EX04 (not a DR-AD01 prerequisite) | cto | high (DR-IF07) | DR-AD02 (ML-C2 L2) | simplest classical method (walking skeleton) |
| DR-TE07 | Vocal separation (ST1) | quality-oriented pretrained models; speed-oriented pretrained models; classical baseline SP-A1.3. TCN-06 | TC01 (weights + training data), SP-K1 proxies, downstream SP-K2..K4, SP-K8/K9 in RC-SIM (R-20), TC10 | DR-EX07, DR-EX11, DR-EX14 | cto | high (DR-IF04) | DR-AD05 (ML-T2) | classical baseline |
| DR-TE08 | Transcription (ST2: f0, note segmentation, tempo/beat grid) | f0 estimators on the stem; note-transcription models; beat/tempo trackers; classic .txt as reference (SP-A2.5). TCN-07 | SP-K2, SP-K3 (SP-K6.S reported), octave errors, SP-K8/K9 | DR-EX08 (+ VM-08 thresholds) | cto | high | DR-AD05 | pYIN-class + heuristic segmentation |
| DR-TE09 | Known-lyrics alignment (ST3-A) | ASR with word timestamps + forced aligners; hyphenation-based syllabification; note-informed placement SP-A3.4. TCN-08 | SP-K4 per language (corpus-share priority), language coverage, robustness to residual accompaniment | DR-EX09 | cto | high | DR-AD05 | line-level fallback SP-F7 |
| DR-TE10 | Lyrics recognition / ASR (ST3-R) | general-purpose multilingual ASR families; smaller offline ASR toolkits. TCN-09 | SP-K5 per language, RAM/time in RC-SIM, hallucination behaviour on music | DR-EX10 (L1 always; F only iff OQ-13) | cto | high | DR-AD05 iff OQ-13 | ML-A3 |
| DR-TE11 | Inference runtime and acceleration | ONNX-class CPU runtime with optional vendor execution providers; Vulkan-based vendor-neutral runtimes; language-native runtimes; framework CPU execution for experiments only. TCN-10 | TC02 (CPU-only in RC-SIM), TC10, export viability of strand models, packaging size (TC08), bindings for the stack | DR-EX11 | cto | medium | DR-AD06 | framework CPU execution in experiments |
| DR-TE12 | Harness and experiment tooling language | Python + uv | — | — | cto | high | decided | [DECISION ADR-0020] |
| DR-TE13 | Packaging and distribution (Linux first) | sandboxed app format (Flatpak); self-contained image (AppImage); distribution packages; relocatable tarball; Bazzite-specific integration only as an option, never the only path (SYS-25). TCN-11 | Gate: RC-SIM-measurable, i.e. all PIDs stay in the scope (KPI-11 (a)); Flatpak launches into a transient app-flatpak scope (R-25). KPI-14 (install on Bazzite + non-Bazzite), OA-01/OA-02, microphone/PipeWire access, GPU access, footprint, update path, worker-process packaging (DR-ARC-B) | DR-EX18 | cto (format); CEO (channel beyond GitHub releases) | medium | DR-AD10 | tarball as GitHub release |
| DR-TE14 | Library storage and search | embedded SQL database with full-text search; embedded key-value store; in-memory index rebuilt from scan. TCN-12 | KPI-04 at DS-LIB-SCALE 5,000 in RC-SIM, KPI-06 classes, robustness (KPI-03), migration path | inside DR-N25 / DR-M15 | cto (engineer proposes) | medium (schema migrations) | ML-C6 L3 | — |
| DR-TE15 | Dev environment and build tooling | distrobox `usn-dev` + uv; host execution of measured runs | — | DR-EX01 confirms | cto | high | decided | [DECISION ADR-0021] |
| DR-TE16 | CI extension | GitHub Actions (existing, `ci-ok`); headless Gamescope and uinput in CI to be tested; GPU-free runners | KPI-08/KPI-15 automatability; free of cost | DR-EX17 (DR-M16) | cto | high | before ML-C17 L3 | KPI-08 run locally on the dev PC |
| DR-TE17 | Song-data representation | SP-A4.1 classic .txt native; SP-A4.2 own model + .txt import/export | per SR-DP05 | DR-EX05, DR-EX12 | cto | medium | DR-AD07 | SR-DP05 default |

### 4.3 Datasets for evaluation (not technology, same admission rules)

| ID | Need | Candidate classes (named: TCN-13) | Rule | Marker |
|---|---|---|---|---|
| DR-DS01 | DS-MT multitrack set for SP-K1 diagnostics (optional, R-14) | multitrack stem collections (several under NC or research-only terms); CC BY / BY-SA stems | NC/research-only items: local evaluation only, never distributed, never in CI (ADR-0023); register row before use | [PROPOSAL]; rule [DECISION ADR-0023] |
| DR-DS02 | Freely licensed vocal songs for DS-FIX and B-CAL (CI and calibration) | CC BY / CC BY-SA / CC0 songs with lead vocal and known lyrics | register row; no NC/ND; fetched by hash into a cache at test time, never committed as media (check.sh guard) | [PROPOSAL] basis ADR-0006 |
| DR-DS03 | Singing dataset to complement TL-K6/SP-K6 (answers OQ-16; primary DS-REC-I source) | public singing datasets | eval-only per ADR-0023 if NC; DS-REC-I protocol unchanged | [PROPOSAL] |

## 5. Experiments and feasibility studies

All experiments run as HQ research/qa jobs under ADR-0013 (served capability, hypothesis, KPI, decision rule or procedure, timebox, fallback; stop rules SP-R3 plus the experiment-specific stop below). Timebox = job budget (size class); one extension by cto. Code lives in `experiments/` (ADR-0022) and is not product code; anything kept is promoted via a product PR or recorded as technical debt. All rows [PROPOSAL] basis maturity-levels.md §9.

| ID | ML-F | Hypothesis | Method | KPI | RC / LC / DS | Timebox | Decision unblocked | Stop criterion (specific) | Fallback |
|---|---|---|---|---|---|---|---|---|---|
| DR-EX01 | ML-F1 | Part 1 result: [rc-sim-v0.1-sanity](../evidence/reports/rc-sim-v0.1-sanity.md) (a) partial; (a) and (d) of the current profile 0.2 pass for 1 and 4 threads ([rc-sim-v0.2-gang-ballast](../evidence/reports/rc-sim-v0.2-gang-ballast.md)). The sanity report needs a host-hygiene re-check ([evidence/reports](../evidence/reports/README.md#rc-sim-records-with-double-subtracted-scope-cpu)). Part 2 result: [rc-sim-v0.1-reproducibility](../evidence/reports/rc-sim-v0.1-reproducibility.md) §8: KPI-11 (b) pass with B-CAL v0.1 (CV 0.68 %), (a) and (d) pass under profile 0.1.2 (profile 0.2 leaves the quota-only path of (b) unchanged). RC-SIM limits are effective for host-executed processes; runs are reproducible. | Part 1 (DR-N07a): wrapper (DR-IF12); KPI-11 (a) incl. PID-in-scope check and (d); record iGPU device-selection variables for rendering. Part 2 (DR-N07b): KPI-11 (b) with B-CAL v0 once freely licensed B-CAL songs (DR-DS02) are admitted and one strand candidate is designated by the DR-N09 scan. | KPI-11 | RC-SIM; B-CAL v0 on DS-FIX | S–M (part 1) + S (part 2) | part 1: ML-C19 L1, measurement basis for DR-AD01; both: ML-C19 L2, AC-T1 row 2, every L4 | KPI-11 (a) fails after one fix round → escalate mechanism change (ADR-0018 revisit) | Profile without iGPU, documented (ML-F1) |
| DR-EX02 | ML-F3 (platform), ML-F2 (latency part) | At least one stack bundle renders a note highway + live pitch at 1080p60 in nested Gamescope on the iGPU, with controller input, duplex audio, a translated screen and observable xruns, and its dev build runs on the host. | Vertical slice per bundle: 2 bundles from the DR-TE01/02 shortlist by default, a 3rd only if both fail a gate. Play a DS-FIX song, capture via AT-02, show pitch (simplest classical method), navigate by controller, one de/en screen; check host-runnability of the dev build (bundled/relocatable libraries or host-side user toolchain; ADR-0021); measure in RC-DEV; RC-SIM numbers are indicative only. Results: [slice A](../evidence/reports/dr-ex02-slice-a.md), [slice B](../evidence/reports/dr-ex02-slice-b.md); hybrid integration gate: ADR-0028. | TL-K5 (indicative), KPI-01.FB, peak RSS (TL-K8), frametime distribution (diagnostic only, ANA-56), KPI-08 subset | RC-DEV, RC-SIM (indicative); DS-FIX | M per bundle (default 2) | DR-AD01 | Bundle fails the TC01/TC09 gate, is not host-runnable, or xruns are not observable → drop bundle | ML-A9 desktop path stays available |
| DR-EX03 | ML-F3 (audio); [slice A](../evidence/reports/dr-ex02-slice-a.md), [slice B](../evidence/reports/dr-ex02-slice-b.md) | The chosen audio API level gives stable duplex at a quantum compatible with KPI-01.FB F and reports xruns and device timestamps. | AT-02 virtual loopback scripts (PipeWire virtual source/sink); click/tone stimuli; quantum sweep; AT-03 when OQ-18 cable exists. | KPI-01.RTL/FB, TL-K5 | RC-DEV, RC-SIM LC-1 | M (shared with EX02) | DR-TE03 within DR-AD01; ML-C18 L1/L2 | No library exposes xruns → measure via capture discontinuity only and record limitation | backend-reported latency (AT-02 fallback) |
| DR-EX04 | ML-F2; results: [part 1](../evidence/reports/dr-ex04-part1.md), [part 2](../evidence/reports/dr-ex04-part2.md) | A classical pitch method meets TL-K4.S F with acceptable feedback latency and small CPU share in RC-SIM; neural small models only if classical misses F. | Offline + streaming evaluation on DS-SYN tones/voice and DS-REC-R; octave-error report; CPU in RC-SIM LC-1. | TL-K4.S, TL-K3.S (reported), KPI-01.FB, CPU share | RC-DEV, RC-SIM LC-1 | M | DR-AD02; ML-C2 L2 (not a DR-AD01 prerequisite) | Two iterations below noise; CPU share prevents LC-1 F | next candidate; coarser pitch classes (ML-F2 fallback) |
| DR-EX05 | ML-F4; [result](../evidence/reports/ml-f4-coverage-v1.md) | The reference codec parses ≥ the KPI-02 F share of the corpus; failures cluster into a small variant catalogue. | Lyric-free manifest of the full corpus; parse/validate with reference codec; decode audio; 10 s smoke playback check via product once it exists (before: decode + structural checks); catalogue reasons. | KPI-02 (measured; F applies at ML-C5 L2) | RC-DEV; full corpus | S–M | DR-AD03; DS-CUR screening (ML-D29); DR-AD07 input | — (measurement) | restrict supported variants; flag the rest |
| DR-EX06 | ML-F5 | Scoring rules v0 are monotone in graded error and reproducible on replay; sigma_take measurable. | KPI-10 on DS-SYN families; TL-K6.D replays of DS-REC-R; VM-09 (a); VM-08 degradation sensitivity → SP-K2..K4 F values recorded before ML-T2 judging. | KPI-10, TL-K6, SP-K6.S (VM-08) | RC-DEV LC-1 (TL-K6), RC-DEV offline (VM-08) | M | DR-AD04; AC-T1 row 4; ML-C3 L2:classic | KPI-10 not monotone after rule redesign round → ML-F5 failure handling (scoring redesign before any F3 scoring claim) | provisional SP-K2..K4 values (AC-T1 row 4) |
| DR-EX07 | ML-F6; L1 part: [st1-l1](../evidence/reports/st1-l1.md); L2 run (SP-K1 version 3, full DS-DEV): [st1-l2](../evidence/reports/st1-l2.md); L2 downstream (SP-K2..K4, product chain, ST1 selection ADR-0035): [st1-downstream-l2](../evidence/reports/st1-downstream-l2.md) | At least one admissible separation candidate beats the classical baseline on SP-K1 proxies and yields stems that let ST2/ST3 reach F; its CPU profile in RC-SIM is plausible for MD2. | Candidates from DR-N09 shortlist + SP-A1.3 baseline on DS-DEV; SP-K1 proxies; feed stems to EX08/EX09 baselines; indicative SP-K8/K9 in RC-SIM LC-0 (SR-LA3). | SP-K1, SP-K2..K4 (downstream), SP-K8/K9 (indicative) | RC-DEV (dGPU rule applies), RC-SIM LC-0; DS-DEV | L | DR-AD05 (ST1); ML-C11 L1/L2 | No candidate passes TC01 → ML-A2; RTF far beyond KPI-G32 budget with no lighter variant → ML-A2 (a) | SP-A1.3; ML-A2 |
| DR-EX08 | ML-F7 (proxy part); L1 part: [st2-l1](../evidence/reports/st2-l1.md); iteration 2: [st2-iter2](../evidence/reports/st2-iter2.md); iteration 3: [st2-iter3](../evidence/reports/st2-iter3.md); SP-K6.S of the product chain, rules v1: [sp-k6s-chain-v1](../evidence/reports/sp-k6s-chain-v1.md) | f0 on the selected stem + segmentation reaches SP-K2/SP-K3 F. | pYIN baseline vs neural f0 vs note models on stems from EX07; quantisation to beat grid; octave errors; SP-K6.S reported once DR-EX06 scoring exists. | SP-K2, SP-K3, SP-K6.S (reported) | RC-DEV; DS-DEV | L | DR-AD05 (ST2); ML-C12 L2 | method gains without SP-K6.S transfer (ADR-0013) | ML-A4 contour scoring |
| DR-EX09 | ML-F8; L1 part: [st3a-l1](../evidence/reports/st3a-l1.md); SP-A3.4, offset check, plain lyrics (no F judgement): [st3a-iter2](../evidence/reports/st3a-iter2.md) | Known-lyrics alignment on stems reaches SP-K4 F for the corpus' prioritised languages. | Alignment candidates with corpus .txt text (timing stripped); per-language results; note-informed placement variant (SP-A3.4) on the EX08 notes. | SP-K4 | RC-DEV; DS-DEV | M–L | DR-AD05 (ST3-A); ML-C13 L2 | language without admissible model → line-level for that language | ML-A3 (SP-F7) |
| DR-EX10 | ML-F9 (iff OQ-13); L1 part: [st3r-l1](../evidence/reports/st3r-l1.md) | ASR on stems gives usable text for prioritised languages within the RAM budget. | L1 measurement for ML-T2 (required: ML-C14 ≥ L1); F evaluation only iff OQ-13 requires recognition. | SP-K5 | RC-DEV; DS-DEV; RAM in RC-SIM | M | ML-C14 L1; DR-AD05 iff OQ-13 | model RAM exceeds MemoryMax in RC-SIM with no smaller variant | ML-A3 |
| DR-EX11 | ML-F14; L1 part: [dr-ex11-l1](../evidence/reports/dr-ex11-l1.md) | Selected strand models run on CPU via a vendor-neutral runtime with results equivalent to the reference framework; optional iGPU path reported. | Export to runtime candidates; equivalence spot check (5 songs, per-song KPI within CI); CPU-only vs RC-SIM-iGPU timings; thread-cap sweep. | SP-K8, SP-K9, equivalence | RC-DEV, RC-SIM, RC-SIM-iGPU | M | DR-AD06; ML-C20 L1/L2 | export fails for a selected model → keep reference framework in worker (DR-ARC-B) or change model | CPU-only with lighter models (ML-F14) |
| DR-EX12 | ML-F10 | A simple sequential pipeline is within margin of combined variants; summed resource profile fits RC-SIM. | Compare mix vs stem input, sequential vs joint, note-informed alignment; summed SP-K9 in RC-SIM. | SP-K2..K4, SP-K6.S, SP-K9 (summed) | RC-DEV, RC-SIM LC-0 | M | DR-AD07, DR-AD08; ML-C15 L2 | — | simplest sequential pipeline |
| DR-EX13 | ML-F15 | Draft readiness states and fallback offers hold under failure injection. | VM-12 scenarios on a stub orchestrator, then on the real one; KPI-07 suite. | KPI-07 | CI, RC-DEV | S–M | DR-AD09; ML-C9 L2:auto (with ML-C15 L2) | — | playable / not playable + reason (ML-F15 fallback) |
| DR-EX14 | ML-F11 | The full pipeline at MD2 fits RC-SIM standalone and alongside play without breaking TL-K5. | SP-K8/K9 under LC-0; TL-K5/TL-K7 under LC-2/MD2; quality-vs-resource curves; worker priority settings (nice / SCHED_BATCH / cgroup weight, DR-HW04) compared with and without the RC-SIM ballast. | SP-K8, SP-K9, TL-K5, TL-K8 | RC-SIM LC-0, LC-2/MD2 (+ STRESS when triggered) | L | DR-AD11, DR-AD12 input; ML-P4 | KPI-G33 guard for permanent redirects | lighter variants → ML-A6 → ML-A5 |
| DR-EX15 | ML-F12 | Chunked processing stays ahead of playback with the BZ-27 lead-time hypothesis under LC-2/MD3. | Spike only (SR-PR6); chunk-completion log vs playback position. | SP-K10, TL-K2.F@MD3 | RC-SIM LC-2/MD3 | M | SR-DP09; DR-AD13 | negative → no MD3 investment | ML-A5 / ML-A6 |
| DR-EX16 | ML-F13 | Streaming MD4 feasible (re-assessed only at gates). | Gate-time checkpoint; no standing effort (SP-R5). | SP-K10 at MD4 | RC-SIM LC-2/MD4 | S per gate | SR-DP10 | — | ML-A5/A6 |
| DR-EX17 | — (KPI-08/KPI-15 automation) | Headless Gamescope plus uinput virtual controller can run KPI-08/KPI-15 in GitHub Actions. | Try headless backend and uinput on a hosted runner; else define a local dev-PC job that produces ML-E5-equivalent evidence. | KPI-08, KPI-15 | CI / RC-DEV | S | where KPI-08 runs (DR-TE16) | runner lacks uinput/DRM → local job | local scripted run on dev PC (R-28) |
| DR-EX18 | [dr-ex18](../evidence/reports/dr-ex18.md) (ML-C21 L2) | One packaging format installs and launches on Bazzite (desktop + gaming mode via Steam non-Steam entry) and on one non-Bazzite Linux with microphone access and iGPU rendering. | Package the ADR-0028 product integration in ≤ 3 formats; per format an explicit PID-in-scope step (launch via the format's normal launcher inside the RC-SIM wrapper, all PIDs sampled; KPI-11 (a)); KPI-14 procedure; footprint. | KPI-14, TL-K8 (storage) | RC-DEV (+ VM or second distro container for non-Bazzite smoke) | M | DR-AD10 | format cannot access microphone/PipeWire in sandbox, or its processes leave the RC-SIM scope with no verified workaround → drop as measured format | tarball/AppImage-class |

## 6. Dev environment, toolchain, developer experience

| ID | Item | Content | Marker |
|---|---|---|---|
| DR-DX01 | Container | Per-project distrobox `usn-dev` from `registry.fedoraproject.org/fedora-toolbox:44` (HQ convention), created/updated idempotently by `scripts/dev/setup-distrobox.sh`; package list in the script; the HQ environment record (agent-hq `org/environment.md`) gets a `usn-dev` entry via an HQ docs job. Used for builds, compilers, system libraries. | [DECISION ADR-0021] |
| DR-DX02 | Host execution of measured runs | Everything measured in RC-SIM runs on the host (DR-05): tooling via host `uv` (uv-managed CPython, wheels only, no system packages); slice and product dev builds must be host-runnable (bundled/relocatable libraries or a host-side user toolchain), checked per bundle in DR-EX02. Agents call `systemd-run` on the host (directly or via `distrobox-host-exec`); the PID-in-scope check (DR-IF12, KPI-11 (a)) is the backstop. | [DECISION ADR-0021] |
| DR-DX03 | Python tooling | `tools/` is one uv project (`pyproject.toml`, committed `uv.lock`, pinned CPython via `.python-version`; version chosen in DR-N01 as the newest one with wheels for all candidate frameworks). Lint/format/test: ruff + pytest [PROPOSAL]. Commands as console scripts (`uv run --project tools usn-<cmd>`). | [DECISION ADR-0020]; tool choices [PROPOSAL] |
| DR-DX04 | Data directories (env vars) | `USN_CORPUS_DIR` (owner path, read-only use; ADR-0012); `USN_WORK_DIR` (per-song outputs, caches, runs, scratch; outside repo and outside HQ worktrees); `USN_MODEL_DIR` (downloaded weights, shared across worktrees, never re-downloaded needlessly, never committed). Tools fail fast with a clear message when a needed variable is unset; no silent defaults. `.env.example` documents a layout mirroring the HQ data convention (a sibling `ultrastar-nova-data/{work,models}` directory). | [DECISION ADR-0021] |
| DR-DX05 | Storage hygiene | Stems/intermediates stored compressed (lossless FLAC for evaluation stems unless a stage needs float); per-run directories with manifest; `usn-work gc` command with dry-run; retention: keep evidence-referenced runs, prune scratch; disk headroom check before large runs (R-24). | [PROPOSAL] basis HQ storage policy |
| DR-DX06 | Fixtures (CI) | Synthetic first: DS-FIX/DS-SYN/DS-LIB-SCALE/DS-LIB-FAULT/DS-Q generated deterministically (seeded) by `tools/fixtures` at test time; generated .txt fixtures may be committed (text), generated audio never (guard). Freely licensed songs (DR-DS02) only after register row, fetched by URL + SHA-256 into a cache at test time. Licence sourcing plan: DR-N02 (synthetic), DR-N09 (free songs shortlist). REUSE annotation for committed fixtures added with the first fixture PR (licensing.md rule on generated content). | [DECISION ADR-0022]; sourcing [PROPOSAL] |
| DR-DX07 | Reproducibility | Lockfiles (uv.lock; product lockfile per stack); model weights pinned by URL + SHA-256 + licence in a committed model manifest (no weights in git); seeds recorded; KPI-G42 stamps filled automatically by the harness; RC-SIM version stamped by the wrapper. | [PROPOSAL] basis KPI-G42, ADR-0006 |
| DR-DX08 | Agent-friendly commands | Non-interactive, deterministic, exit code + one-line JSON summary on stdout; `--dry-run` where destructive; every command documented in `tools/README` (agent-optimized) and listed in §6.1. `scripts/check.sh` stays the single local gate; it gains tooling lint/tests when `tools/` exists. | [PROPOSAL] basis CONTRIBUTING.md, AGENTS.md |
| DR-DX09 | GPU use in experiments | CPU path is the default for every experiment. dGPU (ROCm) runs are only opportunistic overnight jobs for RC-DEV accuracy runs under the RC-DEV dGPU rule (VRAM is shared with HQ local models); no result may require them. | [PROPOSAL] basis metrics.md §2.1, agent-hq environment |
| DR-DX10 | Experiment hygiene | Each `experiments/DR-EXnn-<slug>/` has a README with ADR-0013 fields, the command to reproduce, links to evidence reports; spike code is not imported by product or tools. | [DECISION ADR-0022] |
| DR-DX11 | Long measurement runs | RC-SIM long exposures (TL-K5 Q ≥ 10 h) are split and scheduled overnight via HQ; host-hygiene verdict decides validity (metrics.md §2.2). | [SOURCE metrics.md §2.2] |

### 6.1 Command surface [PROPOSAL; names fixed by DR-N01/docs/planning/milestone-NN.md]

| Command | Purpose |
|---|---|
| `scripts/check.sh` | Local gate = CI gate (REUSE, links, media/weights guard; + tools lint/tests) |
| `scripts/dev/setup-distrobox.sh` | Create/update `usn-dev` |
| `uv run --project tools usn-fixtures generate` | Generate DS-FIX/DS-SYN/DS-LIB-* into `$USN_WORK_DIR/fixtures` |
| `uv run --project tools usn-corpus manifest` | Lyric-free corpus manifest (DR-IF14) |
| `uv run --project tools usn-corpus screen` / `split` | DS-CUR screening, frozen split/gate list |
| `uv run --project tools usn-eval run --kpi <id> --split dev|ho --candidate <c>` | Harness run; held-out requires ledger entry |
| `uv run --project tools usn-rcsim run --lc <LC> -- <host command>` | RC-SIM wrapped run with run record (DR-IF12) |
| `uv run --project tools usn-report build` | Aggregated lyric-free evidence report (DR-IF13) |
| `uv run --project tools usn-work gc --dry-run` | Work-dir retention |

## 7. Prototypes, implementation steps, integration order

| ID | Step | Content | Prerequisite | Produces | Marker |
|---|---|---|---|---|---|
| DR-INT01 | Tooling foundation | DR-N01..N03, N05, N07a/b (no product stack needed) | ADR-0020..0022 | references + harness + RC-SIM | [PROPOSAL] |
| DR-INT02 | Stack spikes | DR-EX02/03 slices (2 bundles by default); the hybrid in ADR-0028 seeds DR-INT03 | DR-N07a, DR-N09 | DR-AD01 | [PROPOSAL] |
| DR-INT03 | Walking skeleton (DR-N18) | App shell, platform layer, i18n mechanism, event log + test-automation interface, CI build/test job; a classic DS-FIX song plays end-to-end at L1: minimal conformance-passing codec subset → song model → note highway on the audio clock → live pitch (simplest method) → naive score. Uses the hybrid in ADR-0028. | DR-AD01 | ML-C5/C1/C2/C3/C22 L1; DR-IF10 | [PROPOSAL] basis CEO-01, CEO-54 |
| DR-INT04 | Classic deepening | Audio engine (latency, xruns), full codec conformance, presentation timing, pitch method per DR-AD02, scoring rules v1 → L2/L3; end-to-end on DS-FIX in CI | DR-INT03 | ML-C18 L2; ML-C5/C1/C2/C3 L2 → L3 | [PROPOSAL] basis ML-D05..D08 |
| DR-INT05 | Library slice | Scan → index → select → play; audio-only entries carry readiness (R-15); search follows in DR-M15 (needed at ML-P2, not ML-P1) | DR-INT03 (song model) | ML-C6 L3:classic, ML-C4 L3:loop | [PROPOSAL] |
| DR-INT06 | ML-P1 closure | Baseline measurements, demo, AC-P1 pack | DR-INT04/05 | ML-P1 | [PROPOSAL] |
| DR-INT07 | Reference-platform hardening | RC-SIM LC-1 runs, search/selection (DR-M15), Gamescope/controller, packaging, latency calibration UI, highscores persistence | DR-INT06, DR-AD10 | ML-P2 release candidate (SR-R0) | [PROPOSAL] |
| DR-INT08 | F3 evidence chain (parallel from DR-INT01) | Strand L1 → L2 in harness; assembly + export prototype (ML-C15 L1) using the reference codec | DR-N05/N06 | ML-T1, ML-T2 | [PROPOSAL] |
| DR-INT09 | Join at ML-P3 | Pipeline behind DR-IF04 invoked MD1 from the product (subprocess default), readiness in library, scoring :auto | ML-P1, ML-T2, DR-AD06..AD09 | ML-P3 | [PROPOSAL] basis ML-D17 |
| DR-INT10 | Background preparation in budget | MD2 queue, cache, worker priority; LC-2/MD2 measurements | ML-P3, DR-AD11 | ML-P4 | [PROPOSAL] |

Integration order inside ML-PT1 follows ML-D05..D10: codec before presentation and scoring; audio engine before live pitch; scoring before game flow; library before search/organisation; ML-C18 L2 before any L4 runtime credit. [DERIVED maturity-levels.md §6.2]

## 8. Test and validation programme

| ID | Layer | Content | Where | VM / evidence | Marker |
|---|---|---|---|---|---|
| DR-TV01 | Unit | Per subsystem; known-answer tests for metrics (KPI-12) | CI | VM-01, ML-E5 | [PROPOSAL] |
| DR-TV02 | Conformance | Classic codec (DR-IF02), scoring golden vectors (DR-IF08), song-model invariants (DR-IF01) – same suites for tooling references and product | CI | VM-01 (KPI-16) | [DECISION ADR-0020] |
| DR-TV03 | Contract | DR-IF03/IF04/IF06/IF07/IF10 contract tests with fakes | CI | VM-01 | [PROPOSAL] |
| DR-TV04 | End-to-end headless | Fixture song driven through the product via DR-IF10 (select → sing with injected WAV → result); readiness failure scenarios | CI | KPI-15, KPI-07, KPI-03 suites | [PROPOSAL] |
| DR-TV05 | Platform | Nested Gamescope + controller scripted flows | CI if DR-EX17 positive, else dev PC | KPI-08 | [PROPOSAL] |
| DR-TV06 | Corpus evaluation | Dev/held-out runs with ledger | dev PC | VM-02, ML-E2/E3 | [SOURCE metrics.md VM-02] |
| DR-TV07 | Profile measurement | RC-SIM runs per LC | dev PC (host) | VM-03, VM-04, ML-E4 | [SOURCE metrics.md] |
| DR-TV08 | Owner acceptance | Gate package (build, guide, checklist, songs) | RC-NUC at release gates | VM-06, ML-E6 | [SOURCE ADR-0009] |

Acceptance mapping (checklist rows → producing items; SSOT of rows: metrics.md §9):

| Checklist | Rows → DR items |
|---|---|
| AC-T1 | 1 → DR-N05, N06; 2 → DR-N07a + DR-N07b (EX01); 3 → DR-N13..N15; 4 → DR-N12 (EX06/VM-08); 5 → DR-N04 (EX05) |
| AC-P1 | 1 → DR-N04 + DR-N20; 2 → DR-N21, N19; 3 → DR-N22, N24; 4 → DR-N23, N24; 5 → DR-N25, N27; 6 → DR-N28; 7 → DR-N29 |
| AC-T2 | 1 → DR-M01 (EX07); 2 → DR-M02 (EX08); 3 → DR-M03 (EX09); 4 → DR-M04 (EX10); 5 → DR-M05; 6 → DR-M06 |
| AC-P2 | 1–5 → DR-M10 (RC-SIM LC-1 runs); 6 → DR-M11; 7 → DR-M11, DR-M15; 8 → DR-M12, DR-M13; 9 → DR-M14 (gate package); 10 → DR-M10 when triggered |
| AC-P3, AC-P4, AC-V3, AC-P5, AC-P6 | §13: AC-P3 → DR-M20, M21; AC-P4 → DR-M22..M24; AC-V3 → DR-M23 + DR-M10/M11 sustained; AC-P5/P6 → DR-L01, L02 |

## 9. Hardware and performance optimisation track

| ID | Item | Content | Marker |
|---|---|---|---|
| DR-HW01 | Profile from L1 | Every strand candidate and the stack slices record indicative SP-K8/SP-K9 (resp. RSS, CPU) in RC-SIM from their first run (SR-LA3); exposes R-20 early. | [SOURCE SR-LA3] |
| DR-HW02 | Budget ledger | Split of the RC-SIM budget (MemoryMax, CPUQuota) into runtime share (measured at ML-P2 under LC-1) and preparation share (= limit − runtime peak − headroom per TL-K8 Q); kept as a table in the evidence reports and re-measured at each release milestone. | [PROPOSAL] basis TL-K8, KPI-G32 |
| DR-HW03 | Lever order | (1) model/variant choice, (2) input reduction (mono, resample, segment), (3) quantisation (e.g. INT8) with SP-K re-check, (4) chunking/streaming, (5) thread caps and priorities, (6) optional iGPU acceleration (reported next to CPU-only), (7) performance-class split (ML-A6, KPI-G33). | [PROPOSAL] basis ML-F11 fallback order |
| DR-HW04 | Priority policy | Audio callback at real-time priority via the audio server; game threads normal; preparation worker at lower priority via nice, SCHED_BATCH or cgroup CPU weight, never SCHED_IDLE: a SCHED_IDLE worker can starve behind any other load. Thread count capped to leave cores for LC-1. Verified under LC-2/MD2 with and without ballast (DR-EX14). | [PROPOSAL] basis BZ-19 |
| DR-HW05 | Sensitivity | RC-SIM-STRESS only when triggered (metrics.md §2.1); RC-SIM-iGPU only next to CPU-only results. | [SOURCE ADR-0018] |
| DR-HW06 | Calibration | RC-SIM-CAL owner script prepared with the MVP gate package (DR-M14; earlier on request); profile version changes trigger KPI-G44 re-evidence. | [SOURCE metrics.md §2.3] |
| DR-HW07 | Owner gates | RC-NUC checks only at release gates (OA list per gate); optional smoke with calibration (R-18). | [SOURCE ADR-0009, CEO-61] |
| DR-HW08 | Storage | Artefact formats sized against TL-K8 storage (TH-X); cache eviction policy for user machines defined before ML-P4: [ADR-0042](../decisions/0042-cache-eviction-policy.md), in the product (WP-M5-06), off by default; the recommended budget stays TH-X (M5-C03). | [PROPOSAL]; [DECISION ADR-0042] |

## 10. Releases

| ID | Release | Milestone | Technical content | Not included | Gate | Marker |
|---|---|---|---|---|---|---|
| DR-REL1 | MVP (ML-V1) | ML-P2 | Linux x86_64 installable artefact (format per DR-AD10); German UI with i18n catalogues; classic songs (codec per DR-AD03; unsupported variants flagged with reason); library scan/rescan, search/browse by controller; one microphone, live pitch, scoring rules v1 with rule-versioned local highscores/personal bests; latency calibration flow; Gamescope launch from Bazzite gaming mode; event log (diagnostic, local); KPI evidence per AC-P2. | auto-preparation; English; organisation/collections; multi-singer (ADR-0015); online functions | AC-P2, SR-DP06 | [PROPOSAL]; scope [DECISION ADR-0015] |
| DR-REL2 | First regular release (ML-V2, default) | ML-P4 | MVP content re-evidenced under LC-2/MD2; plain audio files prepared in the background (worker per DR-AD11) with readiness/fallback UX; scoring of auto data incl. reduced segments; organisation and collections; German + English; at least two simultaneous singers with separate note tracks (ADR-0015, OQ-27); correction path (.txt export/re-import). | progressive start (MD3); live data generation | AC-P4 | [PROPOSAL] basis SR-R2 |
| DR-REL2a | First regular release (ML-V3, alternative) | ML-P2 + ML-C22 L5:en + ML-C8 L5 | MVP + English catalogue + organisation/collections + at least two simultaneous singers with separate note tracks (ADR-0015, OQ-27); chosen per SR-DP08 or on SR-B1. | auto-preparation | AC-V3 | [PROPOSAL] basis SR-R2a |
| DR-REL3 | Later (ML-V4) | ML-P5, ML-P6 | progressive start; streaming; activated perspectives only after SR-DP11..13 (shared note tracks SR-Z9, Hi-Fi theme SR-Z10) | — | AC-P5, AC-P6 | [PROPOSAL] |

| ID | Release engineering rule | Marker |
|---|---|---|
| DR-REL-R1 | Versions per SR-R4..SR-R6 (v0.1.0 = MVP); release artefacts built by CI from a tag and published as a GitHub release with the CHANGELOG.md section as notes (no author credits); CHANGELOG.md sections from `changelog.d/` fragments (GOV-RG4); release candidate per SR-R0 / docs/governance/process.md GOV-RG1; gate package per VM-06. | [PROPOSAL] |
| DR-REL-R2 | Channel is the GitHub release (ADR-0037); a further channel (store, Flathub) and any version ≥ 1.0.0 need a CEO decision. | [DERIVED SR-DP06] |
| DR-REL-R3 | Every release lists third-party notices from the register (checklist item 5). It is marked AGPL-3.0-or-later (AGPL-3.0-only with a v3-bound component) and meets the distribution duties of docs/legal/licensing.md §Product as a whole (corresponding source, notices, §13 source offer if networked). | [SOURCE docs/legal/third-party.md]; [DECISION ADR-0001] |

MVP [DECISION ADR-0015]: ML-P2, one singer at a time, competition via highscores. Rationale: no F3 dependency (ML-X5), smallest critical path, multi-singer adds a second capture/pitch/scoring stream and UI before any user value exists (CEO-56). First regular release: ML-V2 by default, ML-V3 if SR-DP08 triggers [PROPOSAL]; at least two singers with separate note tracks in either route [DECISION ADR-0015]. UI look, views and their staging: ui-direction.md (ADR-0029).

## 11. Dependencies

| ID | Dependent | Requires | Type | Blocking? | Non-blocking default | Ref |
|---|---|---|---|---|---|---|
| DR-DEP01 | Corpus-based credits (DR-N04, N06, N13..N15, DR-M04, KPI-02, DS-GATE-C) | Corpus path + permission scope | owner | yes for corpus credits | All DS-FIX/synthetic work proceeds; harness developed on fixtures | ADR-0012 |
| DR-DEP02 | Permanent redirects from RC-SIM evidence; RC-SIM fidelity | RC-SIM-CAL or explicit CEO decision | owner | no | RC-SIM v0.1 (N250, uncalibrated); no strategic redirect (KPI-G33) | ADR-0018, R-20 |
| DR-DEP03 | ML-C15 L2 (SP-K6), ML-P3 | Independent vocal performances: admissible singing dataset; if none fits, owner recordings (≈ 3 h, GOV-HQ4) | researcher; owner only if needed | yes for SP-K6 only | DS-REC-R/DS-SYN proxies meanwhile | OQ-16 |
| DR-DEP04 | KPI-01.RTL, TL-K6.L | Electrical loopback cable once | owner | no | AT-02 + backend latency, marked | OQ-18 |
| DR-DEP05 | TL-K1 oracle, SP-K1/SP-K5 Q | Owner labels and listening sessions | owner | no | Provisional values frozen before held-out run | OQ-20 |
| DR-DEP07 | ML-C14 scope, TL-K1 headline | Lyrics policy | owner | no | Report V0..V2; no external lyrics service | OQ-13 |
| DR-DEP08 | DR-AD01 product stack | CEO stack decision | CEO | no | recorded in ADR-0028 | OQ-25 answered |
| DR-DEP09 | Channel beyond GitHub releases | Channel decision | CEO | no | GitHub release only | ADR-0037 |
| DR-DEP11 | Product code (DR-INT03+) | DR-AD01 | technical | yes | Tooling, references, harness, experiments continue | §3.3 |
| DR-DEP12 | RC-SIM evidence of product | Host-executable product build | technical | yes for L4/L5 | — | ADR-0021 |
| DR-DEP13 | VM-08 thresholds (AC-T1 row 4) | Scoring reference (ML-C3 L1) | technical | no | cto-confirmed provisional values | SR-05 b, SR-LA2 |
| DR-DEP14 | DS-CUR screening | ML-F4 evidence (DR-EX05) | technical | yes (ML-D29) | — | ML-D29 |
| DR-DEP15 | Strand L1 | Licence pre-screen of candidates (DR-N09) | organisational | yes for use of a candidate | — | DR-TC01 |
| DR-DEP16 | All implementation | HQ project activation by owner; governance (docs/governance/governance.md) and milestone plan (docs/planning/milestone-NN.md) | organisational | yes | — | ADR-0010 |
| DR-DEP17 | ML-P2 gate | Owner NUC session (≈ 1–2 h) | owner | yes for release | — | VM-06 |

## 12. Near-term initiatives (through ML-T1 / ML-P1)

Priority: P0 start immediately (no product stack, no owner input needed except where noted) · P1 next · P2 after DR-AD01 · P3 closure. The milestone plan (docs/planning/milestone-NN.md) derives work packages directly from these rows and splits combined HQ kinds (e.g. "implement + qa") into one job per kind. Rows moved out of the near term keep a stub with their new ID. All rows [PROPOSAL].

| ID | Prio | Initiative | Outcome | Acceptance reference | Depends on | Size | HQ kind | SR target / sync | SUB |
|---|---|---|---|---|---|---|---|---|---|
| DR-N01 | P0 | Dev environment and tooling bootstrap | `usn-dev` setup script; `.env.example`; `tools/` uv project skeleton with ruff/pytest; `check.sh` runs tools lint/tests; CI job `tools` aggregated in `ci-ok`; experiments/ and docs/evidence/ skeleton with READMEs | `scripts/check.sh` green locally and in CI; ADR-0020..0022 conditions met | ADR-0020..0022 | S | implement | SR-H1.F3/F4 · SR-SY-T1 | SUB11, SUB14 |
| DR-N02 | P0 | Synthetic fixture generators v0 | Seeded generators for DS-FIX (.txt variants/defects, tone/voice-like audio, sync song with clicks), DS-SYN error families, DS-LIB-FAULT, DS-LIB-SCALE, DS-Q skeleton | KPI-12 KATs use them; generated audio never committed (guard) | DR-N01 | M | implement | SR-H1.F3, SR-H1.F2 · SR-SY-T1, SR-SY-P1 | SUB11 |
| DR-N03 | P0 | Classic .txt reference codec + conformance suite v0 | Python reference parser/validator/writer; variant catalogue skeleton; language-neutral conformance files (input → expected model JSON/reason codes) | KPI-16 round trip on DS-FIX; DR-IF02 invariants | DR-N01, DR-N02 | M | implement | SR-H1.F2 (SR-LA1) · SR-SY-T1 | SUB05 |
| DR-N04 | P1 | Corpus manifest + ML-F4 coverage run (DR-EX05) | Lyric-free manifest; KPI-02 measured on full corpus; variant catalogue; DS-GATE-C gate-c/v1 frozen | AC-T1 row 5; ML-D29 input; DR-AD03 | DR-N03; corpus availability | S–M | qa | SR-H1.F2 · SR-SY-T1 | SUB11, SUB05 |
| DR-N05 | P0 | Evaluation harness core | Ground-truth derivation (SP-C2); metric implementations SP-K2..K4 (+ hooks for K5..K7) with KATs; report builder with KPI-G42 stamps (DR-IF13); held-out ledger | KPI-12 suite green on DS-FIX | DR-N01, DR-N02, DR-N03 | L | implement | SR-H1.F3 · SR-SY-T1 | SUB11 |
| DR-N06 | P1 | DS-CUR screening + frozen split v1 | Screening procedure with frozen screening tool (distinct from candidates) and parameters; stratification; split/v1 committed; residual-bias note (R-07) | ML-C23 L2 (AC-T1 row 1) | DR-N04, DR-N05 | M | implement + qa | SR-H1.F3 · SR-SY-T1 | SUB11 |
| DR-N07a | P0 | RC-SIM wrapper (DR-EX01 part 1) | `usn-rcsim` per DR-IF12: scope, taskset, ballast, PID-in-scope check, hygiene sampling, cgroup/DRM readouts, iGPU device-selection variables recorded | KPI-11 F (a) (incl. scope membership) and (d); ML-C19 L1 | DR-N01 | S–M | implement + qa | SR-H1.F4 · SR-SY-T1 | SUB12 |
| DR-N07b | P1 | RC-SIM reproducibility with B-CAL v0 (DR-EX01 part 2) | B-CAL v0 workload (one strand candidate on freely licensed DS-FIX songs + micro-benchmarks); 5-run CV | KPI-11 F (b); with DR-N07a: ML-C19 L2, AC-T1 row 2 | DR-N07a, DR-N09 (DR-DS02 songs admitted; B-CAL v0 candidate designated) | S | qa | SR-H1.F4 · SR-SY-T1 | SUB12 |
| DR-N08 | — | Moved to DR-M14 (RC-SIM-CAL owner script, with the MVP gate package) | — | — | — | — | — | — | — |
| DR-N09 | P0 | Technology scan + licence pre-screen | Shortlists for DR-TE01..11, DR-TE13, DR-DS01..03 with code/weights/training-data licence findings, maintenance status, size; candidate rows marked eval-only/admissible/excluded; research note under docs/development/research/ | DR-TC01 applied to every candidate used in DR-EX02..11; no register row before admission | — | M | research | SR-H1.F3/F4 · SR-SY-T1 | all |
| DR-N10 | P1 | Product-stack spikes (DR-EX02 + DR-EX03) → DR-AD01 | 2 stack slices by default (a 3rd only if both fail a gate); host-runnability checked per bundle; RC-SIM numbers indicative; stack ADR (language, UI framework, audio library, decoding, i18n); ADR-0028 defines the hybrid for DR-N18 | DR-AD01 ADR with evidence; CEO decision recorded | DR-N07a, DR-N09, DR-N02; OQ-25 (via DR-N32) | L | research + implement | SR-H1.F1/F4 · SR-SY-P1 | SUB01, 04, 09, 10 |
| DR-N11 | P1 | Live pitch evaluation (DR-EX04) → DR-AD02 | Method comparison; pitch method ADR | TL-K4.S measured on DS-SYN/DS-REC-R; ML-C2 L1 evidence (tooling) | DR-N02, DR-N24 (for REC-R part) | M | research | SR-H1.F1 · SR-SY-P1 | SUB02 |
| DR-N12 | P1 | Scoring rules v0 + reference + golden vectors; VM-08 run (DR-EX06 part) | Scoring rules spec; reference implementation (tooling) with batch interface (DR-IF08); golden vectors; VM-08 → SP-K2..K4 F values recorded | AC-T1 row 4; KPI-10 on DS-SYN; ML-C3 L1 (reference) | DR-N03, DR-N05, DR-N02 | M | implement + qa | SR-H1.F1 (SR-LA2) · SR-SY-T1 | SUB03 |
| DR-N13 | P1 | ST1 separation L1 (DR-EX07 L1 part) | Candidates + classical baseline on DS-DEV; SP-K1 proxies; indicative SP-K8/K9 in RC-SIM | ML-C11 L1 (AC-T1 row 3) | DR-N05, DR-N06 (hard), DR-N09, DR-N07a | M | research | SR-H1.F3 · SR-SY-T1 | SUB07a |
| DR-N14 | P2 | ST2 transcription L1 (DR-EX08 L1) | f0/notes/beat candidates on L1 stems; SP-K2/K3 measured | ML-C12 L1 | DR-N13 | M | research | SR-H1.F3 · SR-SY-T1 | SUB07b |
| DR-N15 | P2 | ST3-A alignment L1 (DR-EX09 L1) | Alignment candidates on stems; SP-K4 per language | ML-C13 L1 | DR-N13 | M | research | SR-H1.F3 · SR-SY-T1 | SUB07c |
| DR-N16 | — | Moved to DR-M04 (ST3-R L1 measurement; ML-T2 scope) | — | — | — | — | — | — | — |
| DR-N17 | P2 (optional) | Runtime L1 (DR-EX11 start) | Strand candidates executed CPU-only via a vendor-neutral runtime path; export notes | ML-C20 L1 | DR-N13 | S | research | SR-H1.F4 · SR-SY-T1 (recommended) | SUB08 |
| DR-N18 | P2 | Walking skeleton (ADR-0028 hybrid) | App shell, platform layer, i18n mechanism with locale switch, event log + test-automation interface (DR-IF10), CI build/test job. A classic DS-FIX song plays end-to-end: minimal conformance-passing codec subset, note highway on the audio clock, live pitch (simplest classical method), naive score | ML-C5, ML-C1, ML-C2, ML-C3 L1 on DS-FIX; ML-C22 L1; DR-IF10 contract tests; CI end-to-end green (DR-TV04) | DR-AD01, DR-N03 | M–L | implement | SR-H1.F1 · SR-SY-P1 | SUB01..05, 09, 10, 15, 14 |
| DR-N19 | P2 | Audio engine (deepen) | Duplex, master clock, xrun logging, latency measurement via AT-02 scripts (+ AT-03 when OQ-18) | ML-C18 L1 → L2 (TL-K5 F, KPI-01 measured) | DR-N18 | M | implement + qa | SR-H1.F4 · SR-SY-P1 | SUB01 |
| DR-N20 | P2 | Product codec + song model (deepen) | Codec passing the full conformance suite (or reuse of the reference if the stack allows); full DR-IF01 model | ML-C5 L2 → L3; KPI-02 F on corpus (AC-P1 row 1) | DR-N18, DR-N03, DR-N04 | M | implement | SR-H1.F2 · SR-SY-P1 | SUB05 |
| DR-N21 | P2 | Timeline and presentation (deepen) | Lyrics + note highway synchronous to the audio clock over whole songs; presentation timestamps; DS-FIX sync song test | ML-C1 L2 → L3; TL-K7 F, TL-K5 F (AC-P1 row 2) | DR-N19, DR-N20 | M | implement | SR-H1.F1 · SR-SY-P1 | SUB04 |
| DR-N22 | P2 | Live pitch in product (deepen) | Method per DR-AD02 behind DR-IF07; live feedback; device selection | ML-C2 L2 → L3; TL-K4.S F (AC-P1 row 3) | DR-N19, DR-N11 | M | implement | SR-H1.F1 · SR-SY-P1 | SUB02 |
| DR-N23 | P2 | Scoring engine in product (deepen) + baseline (DR-EX06 rest) | Rules v1 (DR-AD04) passing golden vectors; deterministic replay; baseline report (TL-K6, KPI-10, sigma_take) | ML-C3 L2:classic → L3:classic (AC-P1 row 4) | DR-N12, DR-N22, DR-N24 | M | implement + qa | SR-H1.F1 · SR-SY-P1 | SUB03 |
| DR-N24 | P1 | DS-REC-R creation | ≥ 10 repeatable recordings on DS-GATE-C songs (synthetic voice or agent-made); frozen offline reference tracker; stored under USN_WORK_DIR | metrics.md DS-REC-R definition | DR-N04 (gate list), DR-N02 | S–M | qa | SR-H1.F1 · SR-SY-P1 | SUB11 |
| DR-N25 | P2 | Library v1 | Scan (classic + plain audio), index, persistence, rescan; audio-only entries with readiness field (R-15); KPI-03 suite on DS-LIB-FAULT | ML-C6 L1 → L3:classic (AC-P1 row 5) | DR-N20 | M | implement | SR-H1.F2 · SR-SY-P1 | SUB06 |
| DR-N26 | — | Moved to DR-M15 (search and selection; needed at ML-P2, not ML-P1) | — | — | — | — | — | — | — |
| DR-N27 | P2 | Game flow loop | select → sing → result → next; abort; KPI-15 suite; TL-K2.P measurement | ML-C4 L3:loop; TL-K2.P F (AC-P1 row 5) | DR-N21, DR-N23, DR-N25 | M | implement | SR-H1.F1 · SR-SY-P1 | SUB09 |
| DR-N28 | P2 | German catalogue + i18n check | All implemented UI from catalogues; KPI-09 check in CI | ML-C22 L3:de (AC-P1 row 6) | DR-N18 | S | implement | SR-H1.F1 · SR-SY-P1 | SUB09 |
| DR-N29 | P3 | ML-P1 exit pack | User-flow demo (ML-E1), CI end-to-end test, baseline reports; reviewer check | AC-P1 complete; ML-R8 | DR-N19..N25, DR-N27, DR-N28 | S | qa | SR-H1.F1 · SR-SY-P1 | — |
| DR-N30 | P0 | Readiness semantics draft (SR-LA4) | DR-IF03 draft enum, transitions, fallback offers; VM-12 scenario list draft | ML-C9 L1:auto modelled; input to DR-AD09 | — | S | research (plan jobs are cto cycles, not WPs; WP cut deferred to M2: milestone-01.md §12, ADR-0026) | SR-H1.F2 (lookahead) · SR-SY-P3 | SUB06, 07f |
| DR-N31 | P0 | Independent-performance source (SR-LA5) | Dataset shortlist for OQ-16 (DR-DS03, in WP-M1-29) with licence finding and coverage by classic song data; per dataset: classic song data, original mix, takes per singer-song. If none fits: owner package per VM-07 (song list, steps, recording tool, consent text) before ML-P3 planning | Dataset chosen, or reviewed negative finding in OQ-16 and package ready | — | S | research | SR-H1.F1×F3 · SR-SY-P3 | SUB11 |
| DR-N32 | P0 | Owner input bundle (H1) | One compact decision/input request: OQ-25 (before the DR-N10 shortlist), OQ-13 early notice | request issued; defaults stated (§11) | — (RC-SIM-CAL script follows with DR-M14) | S | docs | all H1 · SR-SY-T1/P1 | — |
| DR-N33 | — | Moved to DR-M16 (CI automation of Gamescope/uinput, DR-EX17) | — | — | — | — | — | — | — |

Critical path to ML-T1 [HYPOTHESIS]: DR-N01 → N03 → {N05 ∥ N04 (corpus available)} → N06 → N13 → N14/N15; parallel DR-N07a → N07b (ML-C19 L2). Critical path to ML-P1 [HYPOTHESIS]: DR-N09 + N07a → N10 (DR-AD01) → N18 (walking skeleton: first playable loop) → {N19 → N22; N20 → N21; N25} → N23 → N27 → N29; DR-N11, N12 and N24 feed N22/N23 and should finish before N22 ends.

Parallel start set (P0, no dependency between them except DR-N01 first): DR-N01, N02, N03, N05, N07a, N09, N30, N31, N32. Capacity rule SR-PR10 applies (one milestone-critical item per strand at a time). [PROPOSAL]

## 13. Mid-term and long-term (coarse)

| ID | Horizon / milestone | Initiative | Outcome | Size | Kind | SR / sync |
|---|---|---|---|---|---|---|
| DR-M01 | H1 / ML-T2 | ST1 to L2 (DR-EX07 full) + selection ADR | ML-C11 L2; AC-T2 row 1 | L | research | SR-H1.F3 · SR-SY-T2 |
| DR-M02 | H1 / ML-T2 | ST2 to L2 (DR-EX08) + ADR | ML-C12 L2 (proxies); AC-T2 row 2 | L | research | SR-H1.F3 · SR-SY-T2 |
| DR-M03 | H1 / ML-T2 | ST3-A to L2 (DR-EX09) + ADR | ML-C13 L2; AC-T2 row 3 | M–L | research | SR-H1.F3 · SR-SY-T2 |
| DR-M04 | H1 / ML-T2 | ST3-R L1 measurement (formerly DR-N16; DR-EX10): ASR candidates on stems, SP-K5 per language, RAM in RC-SIM; L1 unconditional, L2 iff OQ-13 | ML-C14 L1; AC-T2 row 4 | M | research | SR-H1.F3 · SR-SY-T2 |
| DR-M05 | H1 / ML-T2 | Assembly + .txt export prototype (ML-C15 L1) with reference codec; spot-check play in product (ML-C1 L1) | KPI-16 green; AC-T2 row 5 | M | implement | SR-H1.F3 · SR-SY-T2 |
| DR-M06 | H1 / ML-T2 | Strand ADRs with admission + register rows (DR-AD05) | AC-T2 row 6; ML-E7 | S per strand | plan + review | SR-H1.F3 · SR-SY-T2 |
| DR-M10 | H1 / ML-P2 | RC-SIM LC-1 evidence runs (overnight exposures), RC-SIM-STRESS when triggered | AC-P2 rows 1–5, 10 | M | qa | SR-H1.F4 · SR-SY-P2 |
| DR-M11 | H1 / ML-P2 | Corpus-scale import and search at scale in RC-SIM | AC-P2 rows 6–7 (ML-C5 L4, ML-C6 L4, ML-C7 L5) | M | implement + qa | SR-H1.F2 · SR-SY-P2 |
| DR-M15 | H1 / ML-P2 | Search and selection (formerly DR-N26): title/artist search, browse/sort, controller-navigable lists; KPI-06 suite on DS-Q/DS-LIB-SCALE; responsiveness logging (KPI-04) | ML-C7 L1 → L3 (input to DR-M11 and ML-C17 L3) | M | implement | SR-H1.F2 · SR-SY-P2 |
| DR-M12 | H1 / ML-P2 | Gamescope/controller integration + highscores (ML-C4 :full) + latency calibration UI | KPI-08, KPI-15; ML-C17 L3, ML-C18 L3 | M | implement | SR-H1.F4/F1 · SR-SY-P2 |
| DR-M13 | H1 / ML-P2 | Packaging (DR-EX18 → DR-AD10), CI artefact, install docs | KPI-14; ML-C21 L3 | M | implement | SR-H1.F4 · SR-SY-P2 |
| DR-M14 | H1 / ML-P2 | Gate package and owner session (VM-06), CEO decision bundle (KPI-G31); includes the RC-SIM-CAL owner script (formerly DR-N08: metrics.md §2.3 steps 1–2, output format, instructions; tested in RC-SIM against itself) for optional OA-19 | ML-E6; SR-DP06; OA-19 ready | S–M | qa + docs + implement | SR-H1 · SR-SY-P2 |
| DR-M16 | H1 / ML-P2 | CI automation feasibility (formerly DR-N33; DR-EX17): headless Gamescope + uinput on a hosted runner, or local job definition | DR-TE16 decided; KPI-08 runnable | S | research | SR-H1.F4 · SR-SY-P2 |
| DR-M20 | H2 / ML-P3 | DR-EX12, DR-AD07/AD08; SP-K6 with DS-REC-I (OQ-16); readiness v1 (DR-EX13, DR-AD09); runtime ADR (DR-AD06) | ML-C15 L2, ML-C9 L2:auto, ML-C20 L2 | L | research + implement | SR-H2.F3/F2 · SR-SY-P3 |
| DR-M21 | H2 / ML-P3 | MD1 integration: product invokes pipeline (subprocess default), auto entries in library, scoring :auto, correction path | ML-C11..C13/C15/C16 L3@MD1, ML-C3 L3:auto, ML-C6/C9 L3:auto; AC-P3 | L | implement | SR-H2.F1..F3 · SR-SY-P3 |
| DR-M22 | H2 / ML-P4 | DR-EX14 (ML-F11), DR-AD11 worker/decoupling, MD2 queue + cache + priorities, budget ledger | ML-C16 L5[P4]@MD2; AC-P4 rows 5–6 | L | research + implement | SR-H2.F3/F4 · SR-SY-P4 |
| DR-M23 | H2 / ML-P4 or ML-V3 | English catalogue, organisation and collections (SR-LA7; independent of F3) | ML-C22 L5:en, ML-C8 L5; AC-V3 / AC-P4 row 7 | M | implement | SR-H2.F1/F2 · SR-SY-P4 |
| DR-M24 | H2 / ML-P4 | L5[P4] re-evidence under LC-2/MD2, RSS-U run (KPI-G18), gate | AC-P4 | M | qa | SR-H2 · SR-SY-P4 |
| DR-L01 | H3 / ML-P5 | DR-EX15 spike → SR-DP09; if positive DR-AD13 and incremental stage contracts | ML-P5 | L | research + implement | SR-H3.F3 · SR-SY-P5 |
| DR-L02 | H3 / ML-P6 | DR-EX16 at gates only | SR-DP10 | S per gate | research | SR-H3.F3 · SR-SY-P6 |
| DR-L03 | H3 / SR-Z3..Z6 | Second platform after SR-DP11 (DR-AD14) | — | — | plan | SR-H3.F4 |
| DR-L04 | H3 / SR-Z1, Z2, Z7, Z8, Z9 | Only after SR-DP12/DP13 activation; no standing effort | — | — | plan | SR-H3 |

## 14. Registers and maintenance

| Item | Reference |
|---|---|
| Decisions | ADR-0020 (tooling language and conformance pattern), ADR-0021 (dev environment, data directories, host execution of measured runs), ADR-0022 (repository layout for tooling, experiments, fixtures, evidence), ADR-0023 (non-commercial / research-only items for local evaluation only) |
| New open questions | OQ-25 (owner preference on product language/framework) |
| New risks | R-24 (work-dir/model-cache disk exhaustion), R-25 (measured processes escape the RC-SIM scope), R-26 (product-stack choice mismatched with maintainability), R-27 (tooling reference vs product implementation drift), R-28 (platform/audio tests not runnable in CI) |
| Pointers updated in other documents (2026-11-30, editorial) | metrics.md VM-02 → `docs/evidence/reports/` (ADR-0022); TL-K1 → DR-IF10; §2.2 rendering → DR-EX01 (DR-N07a) / DR-AD01; §2.2 compute → DR-AD06; KPI-11 (a) v2 scope membership (R-25). maturity-levels.md ML-C21 L3 → DR-TE13/DR-AD10; ML-F3 → DR-AD01; §11 → §10 here; ML-C14/ML-D14/ML-PT3 L1 unconditional. hoshin-song-processing §1.2 → §2; HKS-16 → DR-AD05 |
| Moved near-term rows | DR-N08 → DR-M14; DR-N16 → DR-M04; DR-N26 → DR-M15; DR-N33 → DR-M16; DR-N07 → DR-N07a + DR-N07b |
| Third-party | Candidates under evaluation: §4.2, §4.3 and the research note `docs/development/research/technology-candidates.md` (not admitted; docs/legal/third-party.md); eval-only rule ADR-0023 |

| ID | Rule | Marker |
|---|---|---|
| DR-U1 | Update when: an experiment concludes (§5 row → result link), an ADR of §3.3 is taken (row → ADR link, default removed), a capability level changes the critical path, a horizon becomes active (SR-U2: refine §13 rows to §12 grain), an OQ in §11 is answered. Owner: cto. | [PROPOSAL] basis SR-U1..U4 |
| DR-U2 | Near-term rows (§12) are consumed by the milestone plan (docs/planning/milestone-NN.md); the plan references DR-N IDs and does not restate content. | [DERIVED ADR-0008] |
| DR-U3 | Feedback of experiment findings: DR-EX result → this document (§3.3/§5) → strategic-roadmap.md / maturity-levels.md / hoshin matrices per SR-U3 and catchball SP-91; process detail docs/governance/process.md GOV-FB1..FB6. | [SOURCE CEO-15]; [PROPOSAL] |
