---
id: strategic-roadmap
title: Integrated strategic roadmap – four synchronised strands (F1–F4), maturity-defined horizons, decision points, alternative paths
status: approved
version: 0.8
date: 2026-12-30
depends_on: [src-00, src-01, src-02, src-03, src-04, src-05, src-06, hoshin-top-level, hoshin-song-processing, maturity-levels, metrics, ADR-0002, ADR-0004, ADR-0005, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015, ADR-0016, ADR-0017, ADR-0018, ADR-0019]
traces: [CEO-13, CEO-16, CEO-51, CEO-52, CEO-53, CEO-54, CEO-55, CEO-56, CEO-61, FLD-07..FLD-10, FLD-13, FLD-14, FLD-42, FLD-77..FLD-98, FLD-144, BZ-04, BZ-08..BZ-19, BZ-22..BZ-29, HKS-20, HKS-31..HKS-38, VIS-21..VIS-31, VIS-52, VIS-53, ANA-67..ANA-72, ANA-77, ANA-78, SYS-23..SYS-27, OQ-11]
prefix: SR-
---

# Integrated strategic roadmap

Notation: maturity-levels.md notation applies (`ML-Cn≥Lk`, `L5[Pn]`, `@MDk`, `:scope`). KPI criteria are written `KPI F:<class>` / `KPI Q:<class>`; classes TH-B-SRC/B-QA/A/H/X per metrics.md §1.1 (shortened B-QA, A, H, X; `H→X` = provisional until its VM runs); `*` = Q value needs CEO confirmation (metrics.md §5 column CEO, KPI-G31). No threshold value is stated here: values, data sets and reference conditions are in metrics.md (SSOT, KPI-G01). Correlation legend TL-07.

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| SR-00 | One roadmap over F1–F4. Strands keep their identity (subject, guiding question, success criteria) but are synchronised only through the shared milestones ML-T1, ML-T2, ML-P1..ML-P6 (maturity-levels.md §7). Not four independent roadmaps. | [SOURCE CEO-13, FLD-13, FLD-75]; sync rule [DECISION ADR-0019] |
| SR-01 | Horizons are defined by target state (milestones), not by calendar. Work toward a later horizon may start at any time (ML-R2); a horizon only fixes which target states are planned at which detail. | [SOURCE ADR-0005, CEO-11]; [DECISION ADR-0019] |
| SR-02 | Decreasing detail: H1 = capability levels, feasibility proofs, acceptance checklists; H2 = product capabilities and integrated milestones; H3 = target states, entry conditions and decision points only. Rolling wave: when a horizon becomes active (SR-U2) the cto refines it to H1 detail. | [SOURCE CEO-13]; rolling wave [PROPOSAL] basis CEO-54 |
| SR-03 | Implementation-independent: what, why, dependencies. No technology, architecture or tool choice; those are in development-roadmap.md and technology ADRs. | [SOURCE CEO-13, CEO-14, CEO-55] |
| SR-04 | SSOT: capability levels, milestone requirements, feasibility proofs, alternatives ML-A* = maturity-levels.md; KPIs, thresholds, checklists AC-* = metrics.md; F3 strategy = hoshin-song-processing.md. This document adds: strand view, horizon cut, synchronisation matrix, critical path, decision points, branch roadmaps, trade-off principles, perspectives beyond ML-P6. | [DERIVED ADR-0008, CEO-41] |
| SR-05 | No ML milestone is re-cut. Two cross-strand dependencies are made explicit as sync conditions: (a) ML-F4 evidence (classic .txt parse coverage + variant catalogue) is required before the ML-C23 L2 screening (ML-D29); a parser shared with ML-C5 is recommended [PROPOSAL], so F2 contributes to ML-T1; (b) a scoring module (ML-C3 L1) is recommended before the ML-T1 exit so that VM-08 can derive the SP-K2..K4 F thresholds for AC-T1 row 4; fallback: cto-confirmed provisional values, which a later VM-08 run may replace before ML-T2 evidence is judged (ML-R5). One sub-state is added without changing exits: gate candidate (SR-R0). | [DERIVED ML-F4, ML-D29, metrics.md VM-08, AC-T1 row 4]; shared parser, SR-R0 [PROPOSAL] |
| SR-06 | Asymmetry kept: F1/F2 carry user value, F3/F4 enable it. F3/F4 progress counts as roadmap progress only when it moves a milestone requirement. This is a progress measure, not a work permission: work may start any time (ML-R2). | [SOURCE FLD-144, FLD-145]; [DERIVED FLD-128, SR-PR3] |
| SR-07 | Overall planning frame of S (BZ1, BZ2): 3–5 years; used only as a frame, never as a milestone date. | [SOURCE BZ-04, ADR-0005] |

## 1. Strands

Primary assignment of each capability to one strand = planning ownership only; the "Field" column of maturity-levels.md §4 stays authoritative for shared capabilities. [DECISION ADR-0019]

| ID | Strand | Guiding question | TL-P | Primary capabilities | Shared with | ML-PT tracks touched | Marker |
|---|---|---|---|---|---|---|---|
| SR-S1 | F1 Karaoke and player experience | What do players experience? | TL-P1, TL-P2 | ML-C1, ML-C2, ML-C3, ML-C4, ML-C22 (all UI, TL-P1) | ML-C2 (F4), ML-C5/ML-C7 (F2), ML-C15 correction UI (F3) | PT1 | [SOURCE FLD-07, FLD-15..28]; assignment [DECISION ADR-0019] |
| SR-S2 | F2 Music access and song library | How does music become findable and usable? | TL-P3 | ML-C5, ML-C6, ML-C7, ML-C8, ML-C9, ML-C10 | ML-C5/ML-C7 (F1), ML-C9 (F3) | PT1, PT4 | [SOURCE FLD-08, FLD-29..44]; assignment [DECISION ADR-0019] |
| SR-S3 | F3 Automatic song preparation | How does music become technically playable? | TL-P4 (+TL-P6 part) | ML-C11..ML-C16, ML-C23 (evidence enabler) | ML-C9 (F2), ML-C20 (F4), ML-C23 (F1, F2 corpus credits) | PT2 (ML-C23), PT3, PT4 | [SOURCE FLD-09, FLD-45..60, HKS-04]; assignment [DECISION ADR-0019] |
| SR-S4 | F4 Technical accessibility | Where and under which conditions does the game work? | TL-P5 (+TL-P6 part) | ML-C17, ML-C18, ML-C19 (evidence enabler), ML-C20, ML-C21 | ML-C2 (F1), ML-C20 (F3) | PT1, PT2 | [SOURCE FLD-10, FLD-61..74]; assignment [DECISION ADR-0019] |

Strands (user-value/enablement cut, FLD-144) and tracks ML-PT1..PT4 (dependency cut, maturity-levels.md §6.4) are two views of the same capabilities; credits meet at the joins J1–J5 and at milestones. [DERIVED ADR-0015, maturity-levels.md §6.4]

## 2. Horizons

| ID | Horizon | Target states (sync points) | Detail level | Becomes active | Exit | Marker |
|---|---|---|---|---|---|---|
| SR-H1 | Short term: classic product and feasibility proofs | ML-T1, ML-P1, ML-T2, ML-P2 (MVP candidate, ML-V1) | Capability levels, ML-F proofs, AC-T1/T2/P1/P2 | now | ML-P2 reached and (ML-T2 reached or SR-DP03 decided ML-A1) | [DECISION ADR-0019] |
| SR-H2 | Mid term: auto-prepared play and first regular release | ML-P3, ML-P4 (first-regular-release candidate ML-V2) or ML-V3 | Product capabilities, integrated milestones, KPI criteria; levels by reference | when ML-P1 and ML-T2 are reached (both are ML-P3 inputs) | ML-P4 reached, or ML-V3 released on branch SR-B1 | [DECISION ADR-0019] |
| SR-H3 | Long term: live modes and perspectives | ML-P5, ML-P6; perspectives SR-Z1..SR-Z10 (no milestone) | Target states, entry conditions, decision points | when ML-P4 is reached, or the first regular release ships on SR-B1; individual perspectives per §3.4 earliest sync point | open-ended; perspectives become milestones only via SR-DP11..DP13 | [DECISION ADR-0019]; perspectives [SOURCE ML-06, TL-05] |

### 2.1 Overview

```mermaid
flowchart LR
  subgraph H1[SR-H1 short term]
    T1[ML-T1 evidence baseline<br/>crit: F3+F4]
    P1[ML-P1 classic loop, dev PC<br/>crit: F1]
    T2[ML-T2 offline feasibility<br/>crit: F3]
    P2[ML-P2 classic, ref. platform<br/>MVP ML-V1 · crit: F4]
  end
  subgraph H2[SR-H2 mid term]
    P3[ML-P3 auto offline, dev PC<br/>crit: F3]
    P4[ML-P4 auto, ref. platform<br/>ML-V2 · crit: F3xF4]
  end
  subgraph H3[SR-H3 long term]
    P5[ML-P5 progressive start<br/>crit: F3xF4]
    P6[ML-P6 full live<br/>crit: F3xF4]
    Z[SR-Z1..Z10 perspectives:<br/>video, online, platforms, 8 GB, game modes]
  end
  T1 --> T2
  T1 -.->|ML-C19 L2, ML-C23 L1| P2
  P1 --> P2
  P1 -->|ML-C3 L2 baseline J1| P3
  T2 --> DP03{SR-DP03 F3 go / redirect}
  DP03 -->|continue / ML-A2..A4| P3
  DP03 -.->|ML-A1| B1[SR-B1 classic-only:<br/>ML-V3 first regular release]
  P2 --> DP06{SR-DP06 MVP gate}
  P2 --> P4
  P3 --> P4
  DP02{SR-DP02 ref. class N250} -.->|R-20| P4
  P4 --> DP09{SR-DP09 live investment}
  DP09 -->|ML-F12 positive| P5
  DP09 -.->|ML-A5 / ML-A6| B3[SR-B3 ML-P4 end state<br/>or class split]
  P5 --> DP10{SR-DP10 full-live checkpoint}
  DP10 -->|ML-F13 positive| P6
  DP10 -.-> B3
  P4 --> Z
  B1 -.-> Z
  B3 -.-> Z
```

## 3. Target states per horizon and strand

### 3.1 SR-H1 short term (concrete target states and feasibility proofs)

| ID | Target state at H1 exit | Priority and direction | Capabilities → levels (path) | Feasibility proofs | Success criteria (checklist; 2–4 lead KPIs; SSOT metrics.md) | Cross-strand dependencies | Marker |
|---|---|---|---|---|---|---|---|
| SR-H1.F1 | Classic play loop: a user picks a classic song, sings, sees lyrics/notes/live pitch synchronous to audio and gets a reproducible pitch+timing score; highscores persist; German UI with i18n. First on the dev PC (ML-P1), then with product quality on the reference platform (ML-P2). | Critical path at ML-P1. Order inside F1: microphone pitch → scoring baseline (ADR-0015 c) → game flow. Game consumes an in-memory song model decoupled from disk format (ADR-0015 a). Scoring tolerates imperfect reference data (FLD-98). One singer at a time (ADR-0015). | ML-C3 L1 early (VM-08, SR-05 b) → L2:classic → L3:classic → L5[P2]:classic; ML-C1, ML-C2 L3 → L5[P2]; ML-C4 L3:loop → L5[P2]:full; ML-C22 L3:de → L5[P2]:de | ML-F2, ML-F5 | AC-P1, AC-P2. Lead: TL-K6 F:H / Q:H→X*; TL-K7 F:H / Q:H*; TL-K4.S F:H / Q:H*; TL-K5 F:H / Q:A* | SR-I14: ML-C18 L2 before ML-C1/C2/C3 L4; ML-C18 L5 before ML-C3 L5 (ML-D23/D24). SR-I12: ML-C6 L3:classic before ML-C4 L3 (ML-D08). SR-I13: ML-C3 L2:classic = SP-K6 baseline → ML-C15 L2 (J1); ML-C3 L1 recommended → VM-08 thresholds for AC-T1 row 4 (ML-T1 exit) | levels [SOURCE maturity-levels.md §7.3]; direction [DERIVED ADR-0015, FLD-98]; order [PROPOSAL] |
| SR-H1.F2 | Classic collection is a usable library on the reference platform: folder scan, robust corpus-scale import, persistence and rescan, search/browse by controller, invalid songs flagged with reason. Readiness semantics for plain audio files specified (OQ-12) but not yet credited. | Supports ML-P1/ML-P2; early ML-F4 evidence also feeds ML-T1 (SR-05 a, ML-D29). Library model holds audio-only entries with a readiness state from the start (ML-C6 scope auto, R-15). No on-disk native format (ADR-0039). Organisation (ML-C8) not needed in H1. | ML-C5 L1 (early; parser shared with ML-F4 recommended) → L3 → L4; ML-C6 L3:classic → L4:classic; ML-C7 L3 → L5[P2]; lookahead: ML-C9 L1:auto (states modelled) | ML-F4; ML-F15 started (lookahead) | AC-P1 rows 1, 5; AC-P2 rows 6, 7. Lead: KPI-02 F:H; KPI-03 suite (B-QA); KPI-04 Q:H* | SR-I23: ML-F4 evidence → ML-C23 L2 screening (ML-D29); ML-C5 L1 → ML-C15 L1 export format (J5). SR-I24: corpus-scale import within RC-SIM budget (ML-C6 L4); controller lists ML-C7 L3 → ML-C17 L3 (ML-D25). SR-I12 | levels [SOURCE maturity-levels.md §7.3]; [DERIVED ML-F4, R-15]; lookahead [PROPOSAL] |
| SR-H1.F3 | Evidence baseline (ML-T1) and offline feasibility per strand on the dev PC (ML-T2): curated subset with frozen split; ST1, ST2, ST3-A fit for purpose on the dev subset; ST3-R measured; outputs assemble into song data with classic .txt export; one selection ADR per strand with licence admission. | Critical path at ML-T1 (with F4) and ML-T2. Staffed from the start (ADR-0015 d). Reuse-first (ADR-0011); product KPIs decide, method KPIs diagnose (ADR-0013); ST3-A before ST3-R; single lead voice first. Record a resource profile per candidate in RC-SIM already at L1/L2 (ML-R2) to expose R-20 early. | ML-C23 L1 → L2; ML-C11, ML-C12, ML-C13 L1 → L2; ML-C14 L1; ML-C15 L0 → L1; optional ML-C16 L1 (enables B-CAL v1) | ML-F6, ML-F7 (proxy part), ML-F8, ML-F9 iff OQ-13 | AC-T1 (incl. row 4: ML-T2 F thresholds recorded), AC-T2. Lead: SP-K1 F:X; SP-K2, SP-K3 F:H→X; SP-K4 F:H | SR-I13: SP-I1 requirements; VM-08 for AC-T1 row 4 needs ML-C3 L1 (fallback provisional values). SR-I23: ML-F4 evidence (ML-D29); OQ-13 scope gate for ML-C14 L2+. SR-I34: ML-C19 L2 for profile evidence; ML-C20 L1 (CPU, vendor-independent) for candidates | levels [SOURCE maturity-levels.md §7.2]; direction [SOURCE ADR-0011, ADR-0013, ADR-0015]; early profiling [PROPOSAL] basis R-20 |
| SR-H1.F4 | NUC simulation profile operational (ML-T1); audio I/O and Gamescope/controller stack proven on the dev PC; installable product passes the owner MVP gate on the real NUC (ML-P2). Reference CPU N250 (ADR-0018). | Critical path at ML-P2. ML-C19 L2 co-critical at ML-T1. NUC never blocks (ADR-0009); non-simulatable risks surfaced early on the dev PC (nested Gamescope, loopback; R-18). OS-specific code encapsulated (SYS-27). CPU-only inference baseline; acceleration optional (SYS-20). | ML-C19 L1 → L2 (T1) → L3 (P2); ML-C18 L1 → L2 (P1) → L5[P2]; ML-C17 L1 → L3 → L5[P2]; ML-C21 L1 → L3 → L5[P2]; ML-C20 L1 (→ L2 lookahead for ML-P3) | ML-F1, ML-F3, ML-F14 started | AC-T1 row 2; AC-P2 rows 1, 5, 8, 9. Lead: KPI-11 F (B-QA+H); TL-K5 Q:A*; TL-K8 Q (RAM):H*; KPI-01 Q:H* | SR-I14, SR-I24, SR-I34 (§4) | levels [SOURCE maturity-levels.md §7]; [SOURCE ADR-0009, ADR-0018, SYS-20, SYS-27] |

### 3.2 SR-H2 mid term (product capabilities and integrated milestones)

| ID | Target state at H2 exit | Priority and direction | Product capabilities (ML-C, level by reference) | Feasibility proofs | Success criteria (checklist; 2–4 lead KPIs; SSOT metrics.md) | Cross-strand dependencies | Marker |
|---|---|---|---|---|---|---|---|
| SR-H2.F1 | Auto-prepared song data is played and scored as first-class: reduced or flagged segments are displayed and scored using confidence flags; scoring perceived fair on auto songs; minimal correction available; ML-P2 quality sustained under background-preparation load; UI German + English. | Sync partner, not critical. Auto data first-class (R-15, ADR-0015 b). Scoring rules versioned against the SP-K6 baseline. Reduced scoring mode kept ready (ML-A4). English localisation is independent of F3 and can be finished early (ML-V3 option). | ML-C3 L3:auto (P3) → L5[P4] classic+auto; ML-C1, ML-C2, ML-C4, ML-C7 L5[P4] re-evidenced (ML-R6); ML-C22 L5[P4]:en; correction UI with ML-C15 L3 | (ML-F7 SP-K6 part, shared with F3) | AC-P3 row 2; AC-P4 rows 1, 4, 7. Lead: SP-K6.R F:X / Q:X*; TL-K6 Q (auto scope); KPI-09 suite (en) | SR-I13: ML-C15 flags → ML-C3 L3:auto (credited jointly); SP-K6 needs independent performances (OQ-16). SR-I14: LC-2/MD2 load | [SOURCE maturity-levels.md ML-P3, ML-P4]; direction [DERIVED R-15, ADR-0015] |
| SR-H2.F2 | Own music collection becomes a karaoke library: plain audio files appear with readiness state, are prepared on demand or in the background, failures are flagged and fallbacks offered; organisation by artist, genre, language, decade; collections and singing-evening lists. | Sync partner at ML-P3 (ML-C6 L3:auto, ML-C9 L3:auto are hard inputs of ML-C15 L3, ML-D17). Organisation (ML-C8) does not depend on F3 and may advance at any time (FLD-42); it is also ML-V3 content. RSS-U from ML-P4 on the owner collection (KPI-G18). | ML-C6 L3:auto → L4 (classic+auto); ML-C9 L2:auto → L3:auto → L5[P4]; ML-C8 L3 → L5[P4] | ML-F15 | AC-P3 row 5; AC-P4 rows 2, 7. Lead: SP-K7 F:X / Q:X*; KPI-05 Q:X*; KPI-07 suite | SR-I23: readiness contract (SP-I2, OQ-12); ML-C15 L2 → ML-C9 L2:auto; ML-C9 L3 → ML-C15 L3. SR-I24: background scheduling within budget. SR-I12: collections → spontaneous flow | [SOURCE maturity-levels.md ML-P3, ML-P4]; [SOURCE FLD-42]; [DECISION ADR-0017] |
| SR-H2.F3 | Auto-prepared offline play on the dev PC (ML-P3), then background preparation within the reference budget with product quality on the representative stock (ML-P4). | Critical path at ML-P3; co-critical with F4 at ML-P4. MD1 → MD2. Scoring fit (SP-K6) and auto-playable share decide. Data-model ADR after ML-F10 (SR-DP05). Lighter variants before class split (ML-F11 order). Lyrics scope per SR-DP04. | ML-C11..C13 L3@MD1 → L4@MD2 (ML-C11 L5[P4]); ML-C14 per OQ-13; ML-C15 L2 → L3 → L5[P4]@MD2; ML-C16 L3@MD1 → L5[P4]@MD2; ML-C23 sustained (held-out discipline KPI-G40/G41) | ML-F7 (SP-K6 part), ML-F10, ML-F11 | AC-P3, AC-P4. Lead: TL-K1 measured (P3), F:H (NI) / Q:X* (P4); SP-K6.R F:X / Q:X*; SP-K8 F:H / Q:X*; SP-K1 Q:X* | SR-I13 (OQ-16, ML-C3 L2 baseline), SR-I23 (OQ-12, OQ-13), SR-I34 (ML-C20 L3/L4; ML-F11; KPI-G33) | [SOURCE maturity-levels.md ML-P3, ML-P4, ML-F11]; [SOURCE ADR-0013] |
| SR-H2.F4 | Local inference runtime integrated; whole product including background preparation fits the reference budget (LC-2/MD2); MD2 performance-class question answered (ML-F11); RC-SIM-CAL done or an explicit CEO decision before any strategic redirect (KPI-G33). | Co-critical at ML-P4. CPU-only baseline, acceleration reported next to it (RC-SIM-iGPU). Preparation/playback decoupling decided on evidence (C-12, development-roadmap.md). F4 detail-matrix review after robust NUC results (SR-DP07). | ML-C20 L2 → L3 (P3) → L4 (P4); ML-C19 L3 sustained (L4 calibration optional); ML-C17, ML-C18, ML-C21 L5[P4] re-evidenced | ML-F14, ML-F11 (shared) | AC-P4 rows 1, 5. Lead: TL-K8 Q:H/X*; SP-K9 Q:H; TL-K5 Q:A* | SR-I34, SR-I24, SR-I14 | [SOURCE maturity-levels.md ML-P4]; [SOURCE ADR-0018 KPI-G33, C-12, HKS-36] |

### 3.3 SR-H3 long term (strategic target states and perspectives)

| ID | Target state | Direction | Capabilities / criteria (by reference) | Entry condition | Dependencies | Marker |
|---|---|---|---|---|---|---|
| SR-H3.F1 | First-loaded songs start with an acceptable start experience and are scored on progressively or streamed data like prepared songs. Perspectives SR-Z8 (new scoring methods, game modes, forms of interaction) and SR-Z9 (shared note tracks and further multi-singer modes) and SR-Z10 (Hi-Fi theme). | Proven principles retained where they convince, not as limits (VIS-21, VIS-22). New modes only via the HKS-32 trigger and SR-DP13. | ML-C1, ML-C3 L5[P5]/[P6]; TL-K2.F Q:H* (MD3), Q:A* (MD4), KPI-13 Q:H*; OA-18 | ML-P4 reached | SR-I13 (progressive data quality, KPI-13); SR-I14 (BZ-19 at MD3/MD4) | [SOURCE ML-P5, ML-P6, VIS-21/22, HKS-32]; [PROPOSAL] |
| SR-H3.F2 | Readiness covers progressive start. Perspectives SR-Z1 (music video as karaoke source) and SR-Z2 (lawful online sources): ML-C10 leaves L0 only after SR-DP13. | Sources are variants of one problem, not separate fields (FLD-43/44). Legal preconditions first (VIS-43, VIS-52). Possible F2 detail-matrix trigger (HKS-33). | ML-C9 states for MD3 (lookahead SR-LA8); ML-C10 no target level (ML-06) | ML-P4 reached; SR-DP13 | SR-I23 (F3 pipeline must accept audio from video/online sources); SR-I24 (media and access paths per platform, FLD-95) | [SOURCE FLD-37/38, VIS-25/26, ML-06, HKS-33] |
| SR-H3.F3 | Progressive start @MD3 (ML-P5), then streaming @MD4 (ML-P6); otherwise a valid end state: ML-P4 (ML-A5) or class split (ML-A6). | Spike before investment (ML-F12); no standing effort for MD4 (SP-R5); reassessment only at gates (SP-P11). | ML-C11..C13, ML-C15 L4@MD3 / @MD4; ML-C16 L5[P5]@MD3 / L5[P6]@MD4; SP-K10 F:H, Q:H+A*; TL-K5 Q:A*; KPI-13 Q:H* | ML-F12 positive (ML-P5); ML-F13 positive (ML-P6) | SR-I34 (headroom under LC-2/MD3/MD4) | [SOURCE ML-P5, ML-P6, SP-R5, HKS-20] |
| SR-H3.F4 | Live modes under BZ-19 within the reference budget, or on a stronger class only (ML-A6). Perspectives SR-Z3..Z6 (Windows → macOS → Mobile → Raspberry Pi) and SR-Z7 (8 GB class). | Platform order is a source priority (ANA-67..72); the architecture must not block it (SYS-27, ML-06); F4 detail-matrix trigger HKS-34. KPIs for a new platform or class are defined only when activated (no new numbers). | SP-K10, TL-K5, TL-K8 under LC-2/MD3/MD4 | ML-P4 reached; SR-DP11, SR-DP12 | SR-I34, SR-I24 | [SOURCE ANA-67..72, BZ-23, BZ-25, C-03, SYS-27, HKS-34] |

### 3.4 Perspectives beyond ML-P6 (no milestone, no target level)

| ID | Perspective | Source | Preconditions | Activation | Earliest sync point | Strands | Marker |
|---|---|---|---|---|---|---|---|
| SR-Z1 | Music video as direct basis of a karaoke song (no conversion, no manual sync, no separate karaoke version) | VIS-26, FLD-37, PVR-02, PVR-03 | Local video file accepted as song input and prepared from its audio track (plain-file-songs.md PFS-30, PFS-41); F1 plays the video as background (PFS-42); rights respected (VIS-43) | activated by the CEO (src-08, C-22) | local video input now; background play with DR-TE04 | F2 lead, F3, F1, F4 | [SOURCE VIS-26, FLD-37, PVR-02] |
| SR-Z2 | Lawfully usable online sources as karaoke source | VIS-25, VIS-29, FLD-38, VIS-52 | Legal basis clarified; local processing kept (BZ-24); access paths per platform (FLD-95) | SR-DP13 (CEO), OQ-24 | after ML-P4 | F2 lead, F3, F4 | [SOURCE VIS-52]; [OPEN] OQ-24 |
| SR-Z3 | Windows | ANA-69, BZ-23, SYS-27 | OS-specific code encapsulated (ML-C21 L2 review check sustained); MVP released | SR-DP11 (cto; CEO only if the H2 critical path is affected), OQ-22 | after first regular release (default) | F4 lead, all | [SOURCE ANA-69]; timing [PROPOSAL] |
| SR-Z4 | macOS | ANA-70 | SR-Z3 reached | SR-DP11 | after SR-Z3 | F4 | [SOURCE ANA-70] |
| SR-Z5 | Mobile | ANA-71 | SR-Z4 reached; interaction and microphone model per device class | SR-DP11 | after SR-Z4 | F4, F1 | [SOURCE ANA-71] |
| SR-Z6 | Raspberry Pi | ANA-72 | SR-Z7 evidence (small-memory class) | SR-DP11 | after SR-Z5 | F4 | [SOURCE ANA-72]; precondition [DERIVED ANA-72, ANA-77] |
| SR-Z7 | 8 GB RAM reference class | BZ-25, ANA-77/78, HKS-38, C-03 | TL-K8 margins measured at ML-P4; 8 GB variant of RC-SIM defined (cto, metrics change authority) | SR-DP12 (CEO), OQ-23 | after ML-P4 | F4 lead, F3 | [SOURCE C-03: hypothesis without requirement status] |
| SR-Z8 | New scoring methods, game modes, forms of musical interaction | VIS-22, FLD-19/20, HKS-32 | ML-P2 released (proven baseline); trigger HKS-32 | SR-DP13 (CEO) | after ML-P2 | F1 | [SOURCE VIS-22, HKS-32] |
| SR-Z9 | Shared note tracks (two singers on one track; four singers on one track or two tracks of two) and further multi-singer modes (duets as two voices) | ADR-0015, FLD-16 | First regular release with separate tracks shipped (SR-R2 / SR-R2a); ui-direction.md UID-V4, UID-V5 | SR-DP13 (CEO) | after the first regular release | F1, F4 | [DECISION ADR-0015]; duets [PROPOSAL] |
| SR-Z10 | Hi-Fi theme in the Komet style (spectrum, VU meters, LED notes), selectable, never the default | ADR-0029 | Komet theme released; ui-direction.md UID-V6 | SR-DP13 (CEO) | after the first regular release | F1 | [DECISION ADR-0029] |

## 4. Cross-strand interfaces over the horizons

| ID | Interface | Shared topic | H1 state required | H2 state required | H3 state required | Open | Marker |
|---|---|---|---|---|---|---|---|
| SR-I13 | F1↔F3 | Vocal scoring, reference data (SP-I1) | Scoring baseline on classic data (ML-C3 L2:classic, ML-F5); F1 side of OQ-07 answered; VM-08 derives SP-K2..K4 F thresholds | SP-K6 judged (ML-C15 L2, independent performances, OQ-16); confidence flags consumed by scoring (ML-C3 L3:auto); fairness accepted on auto songs (OA-14) | Progressive/streamed data quality non-inferior (KPI-13) | OQ-07, OQ-16 | [SOURCE FLD-84/85, FLD-96..98]; [DERIVED ML-D07, ML-D16] |
| SR-I23 | F2↔F3 | Song processing, readiness (SP-I2) | ML-F4 evidence feeds the screening (ML-D29); ML-C5 L1 feeds the export format (J5); readiness states specified (OQ-12 draft) | Readiness contract credited (ML-C9 L2/L3:auto, ML-F15); lyrics input policy fixed (OQ-13) | Readiness for progressive start; audio from video/online sources (SR-Z1/Z2) | OQ-12, OQ-13 | [SOURCE FLD-86/87]; [DERIVED ML-D11, ML-D17] |
| SR-I34 | F3↔F4 | AI inference, budget (SP-I3) | Profile operational (ML-C19 L2); candidates execute on CPU vendor-independently (ML-C20 L1); resource profile per candidate recorded | Runtime integrated (ML-C20 L3/L4); offline budget fit (ML-F11); KPI-G33 guard before strategic redirects | Live headroom (ML-F12, ML-F13); class split decision (ML-A6) | OQ-09, OQ-11 | [SOURCE FLD-90/91]; [DECISION ADR-0018] |
| SR-I14 | F1↔F4 | Playback and input | Concurrent playback/recording and latency measured (ML-C18 L2); Gamescope/controller on dev PC (ML-F3); real-device latency accepted at gate (OA-06) | Runtime quality sustained under LC-2/MD2 | Runtime quality under LC-2/MD3/MD4 | OQ-18, OQ-19 | [SOURCE FLD-92/93]; [DERIVED ML-D23..D25] |
| SR-I24 | F2↔F4 | Sources and formats | Corpus-scale import within budget (ML-C6 L4); controller-navigable library (ML-C7 L3 → ML-C17) | Background preparation scheduling within budget (ML-C9 L4) | Media and access paths per platform (SR-Z1..Z6) | — | [SOURCE FLD-94/95] |
| SR-I12 | F1↔F2 | Song selection | Folder → select → sing for classic songs (ML-D08, ML-C7) | Collections, singing-evening lists, auto entries in the same flow (ML-C8, ML-C6:auto) | Spontaneous selection over sources (SR-Z1/Z2) | — | [SOURCE FLD-88/89] |

## 5. Synchronisation matrix

Cell = required strand state for the milestone (maturity-levels.md §7 is SSOT; "—" = no requirement). Critical path = strand whose open requirements are expected to determine when the milestone is reached [HYPOTHESIS, re-assessed at each milestone planning, SR-U1]. Milestone state lives only in maturity-levels.md §7.1.

| ID | Milestone | F1 | F2 | F3 | F4 | Critical path | Why | Marker |
|---|---|---|---|---|---|---|---|---|
| SR-SY-T1 | ML-T1 evidence baseline | — (ML-C3 L1 recommended: VM-08 for AC-T1 row 4; fallback provisional values) | ML-F4 evidence (classic .txt parse coverage + variant catalogue) before ML-C23 L2 screening (ML-D29); shared parser with ML-C5 recommended [PROPOSAL] | ML-C23≥L2; ML-C11..C13≥L1; ML-C15 = L0 | ML-C19≥L2 (ML-F1); ML-C20 L1 recommended | F3 (+F4) | ML-C23 L2 needs corpus availability and a frozen screening; ML-C19 L2 needs ML-F1 | [SOURCE ML-T1]; F2 cell [DERIVED ML-F4, ML-D29]; F1 cell [DERIVED AC-T1 row 4] |
| SR-SY-P1 | ML-P1 classic loop, dev PC | ML-C1, ML-C2≥L3; ML-C3≥L3:classic (L2 baseline); ML-C4≥L3:loop; ML-C22≥L3:de | ML-C5≥L3; ML-C6≥L3:classic | ML-C23≥L1 (corpus access for KPI-02) | ML-C18≥L2 | F1 | Longest chain ML-C2 → ML-C3 → ML-C4 incl. ML-F2, ML-F5 | [SOURCE ML-P1] |
| SR-SY-T2 | ML-T2 offline feasibility | ML-C1 L1 (spot-check play, J5) | ML-C5 L1 (export format, J5) | ML-C11..C13≥L2; ML-C14≥L1; ML-C15≥L1; ML-E7 per strand | ML-C20 L1 recommended | F3 | Research uncertainty (HKS-10); ML-F6/F7/F8 | [SOURCE ML-T2, ML-D15] |
| SR-SY-P2 | ML-P2 classic, reference platform (MVP) | L5[P2]: ML-C1, ML-C2; ML-C3:classic; ML-C4:full; ML-C22:de | ML-C5≥L4; ML-C6≥L4:classic; ML-C7 L5[P2] | ML-C23≥L1 + frozen gate list (DS-GATE-C); no F3 metric work | L5[P2]: ML-C17, ML-C18, ML-C21; ML-C19≥L3 | F4 | Gamescope/controller and real audio device (ML-F3, R-18); owner gate ML-E6 | [SOURCE ML-P2, ML-X5] |
| SR-SY-P3 | ML-P3 auto offline, dev PC | ML-P1 sustained; ML-C3≥L3:auto | ML-C6≥L3:auto; ML-C9≥L3:auto | ML-T2; ML-C11..C13≥L3@MD1 (ML-C14 iff OQ-13); ML-C15≥L3; ML-C16≥L3@MD1 | ML-C20≥L3 | F3 | ML-C15 L2: SP-K6 (independent performances, OQ-16), ML-F10 (ADR-0039) | [SOURCE ML-P3, ML-D16] |
| SR-SY-P4 | ML-P4 auto, reference platform (ML-V2) | All ML-P2 L5 re-evidenced as L5[P4] under LC-2/MD2; ML-C3 L5[P4] classic+auto; ML-C22 L5[P4]:en | ML-C6≥L4 classic+auto; ML-C8, ML-C9 L5[P4] | ML-C11..C13≥L4@MD2 (ML-C14≥L4@MD2 iff OQ-13); ML-C11 L5[P4]; ML-C15, ML-C16 L5[P4]@MD2 | ML-C20≥L4; ML-C17, ML-C18, ML-C21 L5[P4]; TL-K8 Q under LC-2/MD2 | F3×F4 | Offline budget fit ML-F11 (R-08, R-20) | [SOURCE ML-P4] |
| SR-SY-P5 | ML-P5 progressive start | ML-C1, ML-C3 L5[P5] under BZ-19 | ML-P4 sustained (MD3 readiness: lookahead SR-LA8) | ML-F12 positive; ML-C11..C13, ML-C15≥L4@MD3 (ML-C14≥L4@MD3 iff OQ-13); ML-C16 L5[P5]@MD3 | Headroom under LC-2/MD3; ML-A6 allowed | F3×F4 | ML-F12 lead-time spike (R-09) | [SOURCE ML-P5] |
| SR-SY-P6 | ML-P6 full live | as P5 at MD4 | ML-P5 sustained | ML-F13 positive; ML-C11..C13, ML-C15≥L4@MD4 (ML-C14≥L4@MD4 iff OQ-13); ML-C16 L5[P6]@MD4 | Headroom under LC-2/MD4 | F3×F4 | Feasibility open (VIS-52) | [SOURCE ML-P6] |

### 5.1 Lookahead work (non-critical strands prepare the next sync point; ML-R2)

| ID | Start in | Work | Prepares | Strand | Marker |
|---|---|---|---|---|---|
| SR-LA1 | H1 | ML-F4 evidence (parse coverage + variant catalogue) before ML-C23 L2 screening; parser shared with ML-C5 recommended | ML-T1 | F2 | [DERIVED ML-F4, ML-D29]; shared parser [PROPOSAL] |
| SR-LA2 | H1 | ML-C3 L1 scoring module so VM-08 can run before the ML-T1 exit (AC-T1 row 4); otherwise provisional values, replaceable by a later VM-08 run before ML-T2 judging | ML-T1 exit | F1 | [DERIVED metrics.md VM-08, AC-T1 row 4] |
| SR-LA3 | H1 | Resource profile (SP-K8/SP-K9 indicative) of each strand candidate in RC-SIM | ML-P4 risk (R-20) | F3, F4 | [PROPOSAL] basis R-20 |
| SR-LA4 | H1 | Readiness semantics drafted (OQ-12, ML-C9 L1:auto, ML-F15 started) | ML-P3 | F2 | [PROPOSAL] basis ML-D17 |
| SR-LA5 | H1 | Source of independent performances found: singing dataset, else owner recordings per VM-07 (OQ-16, GOV-HQ4) | ML-C15 L2 / ML-P3 | F1×F3 | [DERIVED ML-D16] |
| SR-LA6 | H1 | Runtime spike ML-F14 (ML-C20 L1 → L2) | ML-P3 | F4 | [DERIVED ML-P3 ML-C20 L3] |
| SR-LA7 | H1/H2 | English catalogue (ML-C22:en) and organisation (ML-C8) advanced independent of F3 | first regular release (ML-V2 or ML-V3) | F1, F2 | [DERIVED maturity-levels.md §11]; mitigates R-22 |
| SR-LA8 | H2/H3 | Readiness states extended for progressive start of first-loaded songs (MD3) | ML-P5 | F2 | [PROPOSAL] basis ML-C9, SP-I2 |

## 6. Decision points

Authority per CEO-16 (CEO: strategic direction, fundamental product requirements, binding principles, significant risks, external costs, irreversible consequences; agents: routine and reversible decisions) and the change-authority table of ADR-0016. Defaults if evidence is missing always pick the reversible option (CEO-55). Final escalation process: docs/governance/governance.md GOV-ES1..ES7.

| ID | Position | What is decided | Evidence required | Decides | Options | Default if evidence missing | Links | Marker |
|---|---|---|---|---|---|---|---|---|
| SR-DP01 | decided | MVP scope | — | CEO (release roles, product requirement; ML-91) | ML-P2 as MVP: classic play on the NUC, German UI, one singer at a time, competition via highscores | — | ADR-0015, ML-V1, SR-Z9 | [DECISION ADR-0015] |
| SR-DP02 | First SP-K8 judgement in RC-SIM | RC-SIM parameters and feasibility outlook of ML-P4/P5 on the N250 (ADR-0018) | SR-LA3 profiles; RC-SIM-CAL (OA-19) if run | cto: RC-SIM parameter change (ADR-0016 table, ADR-0018). CEO: change of the reference device; permanent end-state choices per SR-DP09 | Keep v0.1, cto reassesses ML-P4/P5 (R-20), branch SR-B2 armed; after RC-SIM-CAL: recalibrate f_core; CEO chooses another reference device (BZ-26: 16 GB first reference system stays binding) | Keep RC-SIM v0.1; no strategic redirect (KPI-G33) | R-20, ADR-0018 | [PROPOSAL basis CEO-16] |
| SR-DP03 | ML-T2 exit, or earlier when ML-F6/ML-F7 fail after the ADR-0013 redirect order | F3 continue / redirect | AC-T2; ML-F6, ML-F7, ML-F8 (ML-F9 iff OQ-13); ADR-0013 stop records; ADR-0011 trigger check | cto: per-strand redirects ML-A2, ML-A3, ML-A4, training fallback ML-A8 (ADR-0011). CEO: switch to ML-A1 (defers BZ1) | Continue to ML-P3; partial redirect (ML-A2..A4, reduced TL-K1); ML-A8; ML-A1 (branch SR-B1) | Continue the evidence track within ADR-0013 timeboxes; no ML-A1 without CEO decision | ML-A1..A4, ML-A8, OQ-07 | [DECISION ADR-0040: partial redirect ML-A4, reversible]; [SOURCE ML-A1, ADR-0011, ADR-0013] |
| SR-DP04 | Before ML-P3 scope is fixed (SP-M3); request early in H1 | Lyrics source policy: does user-supplied or embedded lyrics count as manual (BZ-11); is external lyrics acquisition in scope | ML-F8 (and ML-F9 if run); legal assessment (R-11); TL-K1 variants V0..V2 on dev data | CEO (legal, product requirement) | (a) audio only counts (V0; ML-C14 L3 required at ML-P3); (b) embedded tags allowed (V1); (c) user plain text allowed (V2); external acquisition yes/no | Report V0..V2 without headline claim; ML-C14 not required (ML-A3 path); no external lyrics service (R-11) | OQ-13, KPI-G15, ML-A3 | [OPEN] OQ-13; default [PROPOSAL] |
| SR-DP05 | ML-C15 L2 (before ML-P3) | Song-data representation | ML-F4 variant catalogue; ML-F10; ST4 L1 evidence; SP-K6 | cto (ADR, reversible) | SP-A4.1 classic .txt native; SP-A4.2 own internal model with .txt import/export | In-memory model (already required, ADR-0015 a) with classic .txt as the only on-disk import/export format; no own on-disk format until evidence shows .txt cannot carry required data | ADR-0039, ML-D16 | [DECISION ADR-0039] |
| SR-DP06 | ML-P2 gate (pattern for every release-milestone gate, SR-R0) | MVP gate decision: Q confirmations, accepted deviations, latency binding status, desktop-mode fallback | AC-P2 incl. ML-E6; KPI-G31 bundle | CEO | ML-P2 credited; credited with accepted deviations; ML-A9 (desktop mode on NUC); not credited (fix round) | No ML-P2 credit until ML-E6 is recorded; releases continue (SR-R4); ML-E6 itself never blocks ML-P1/P3/ML-T* (ML-R7) | OQ-10, OQ-19, ML-A9 | [SOURCE ML-R7, KPI-G31] |
| SR-DP07 | After robust NUC results (ML-P2 gate) and at every later release gate | Need for a further level-2 matrix (F4: HKS-34/HKS-36; F1: HKS-32; F2: HKS-33) | Gate results; number of competing F4 programmes (platforms, optimisation) | cto proposes; CEO decides (changes ADR-0004 structure) | No new matrix; new matrix via ADR | No new matrix (ADR-0004, HKS-05) | HKS-31..36, TL-08 | [PROPOSAL basis CEO-04, TL-11]; [SOURCE HKS-36, ADR-0004] |
| SR-DP08 | Trigger: ML-P2 reached and ML-F11 not positive (R-22 trigger); also when SR-B1 applies | Content of the first regular release | ML-P4 forecast from ML-F11 status; readiness of ML-C22:en and ML-C8 | cto proposes; CEO decides (release roles, ML-91) | ML-V2 (= ML-P4); ML-V3 (ML-P2 + ML-C22 L5:en + ML-C8 L5) | No intermediate release: ML-V2 (= ML-P4) stays the target; cto re-checks at each milestone exit; ML-V3 on branch SR-B1 | ADR-0015 (at least two singers in either route), ML-V2, ML-V3, R-22, OQ-27 | [SOURCE maturity-levels.md §11]; [PROPOSAL] |
| SR-DP09 | From ML-P4 (spike may run earlier) | Live-mode investment (MD3) | ML-F12 (SP-K10 F under LC-2/MD3); ML-F11 headroom; KPI-G33 guard for permanent choices | cto: spike, temporary deferral (ML-A5 temporary), ML-P5 under a performance-class split (ML-A6 allowed by ML-P5) once the KPI-G33 guard holds. CEO: ML-A5 as permanent end state (OQ-11 answer) or permanently no live mode on the reference platform | Invest MD3 (ML-P5); ML-A6; ML-A5 temporary; ML-A5 permanent (branch SR-B3) | ML-A5 temporary; reassess at next gate | OQ-11, ML-F12, R-09 | [PROPOSAL basis CEO-16]; [SOURCE ML-A5, ML-A6, ML-P5, KPI-G33] |
| SR-DP10 | ML-P5 gate and later gates only | Full-live commitment (MD4) | ML-F13 (SP-K10 F at MD4) | cto: deferral. CEO: permanent stop of ML-P6 | Commit ML-P6; defer; ML-A5/ML-A6 permanent | Defer; no standing effort (SP-R5) | OQ-11, ML-F13, SP-P11 | [SOURCE SP-R5, ML-F13] |
| SR-DP11 | After the first regular release (earliest default) | Start of the second platform (Windows), then the next in source order | ML-C21 L2 encapsulation check sustained; H2 critical path not starved (R-16); first regular release shipped | cto decides start timing within the source order (ANA-67..72); CEO asked only if the H2 critical path would be affected (CEO-16) | Start Windows; defer | Defer while an H2 milestone critical path needs the capacity; keep the encapsulation review check (SYS-27) | OQ-22, SR-Z3..Z6 | [OPEN] OQ-22; [PROPOSAL basis CEO-16] |
| SR-DP12 | After ML-P4 | Status of the 8 GB class (target class or not) | TL-K8 margins at ML-P4; measurement in an 8 GB RC-SIM variant (cto defines, metrics change authority) | CEO (would create a product requirement); cto runs the measurement | Adopt as target class (new milestone via ML-91); keep as hypothesis | Keep as hypothesis (C-03); measurement only when triggered | OQ-23, SR-Z7, C-03 | [OPEN] OQ-23 |
| SR-DP13 | After ML-P2 (SR-Z8) / after the first regular release (SR-Z9, SR-Z10) / after ML-P4 (SR-Z1, SR-Z2) | Activation of a perspective as a milestone | Proposal with served BZ or vision item, preconditions met (§3.4), capacity; legal assessment for SR-Z1/Z2 | CEO (strategic direction; legal/external for SR-Z1/Z2); cto proposes | Activate (new ML-P via ML-91, possibly level-2 matrix via SR-DP07); defer | Defer; no standing effort (CEO-53) | OQ-24, HKS-32, HKS-33 | [OPEN] OQ-24; [PROPOSAL] |

### 6.1 CEO input by sync point (R-23 mitigation)

| Before | CEO input | Blocking? | Ref | Marker |
|---|---|---|---|---|
| OB-01 | Product language and UI framework | answered by CEO | ADR-0028 | [DECISION ADR-0028] |
| ML-P2 gate | MVP gate checklist, Q confirmations, latency status | yes for milestone credit | SR-DP06, OQ-19 | [SOURCE KPI-G31] |
| ML-P3 scope (request in H1) | Lyrics policy | no (default applies) | OQ-13, SR-DP04 | [PROPOSAL] |
| ML-P3 planning bundle, only if no dataset fits | Own recordings (about 3 h) | yes for SP-K6 | OQ-16, GOV-HQ4, SR-LA5 | [DECISION ADR-0024] |
| ML-P4 gate | Gate checklist, first-regular-release content | yes for milestone credit | SR-DP08, SR-DP06 pattern | [PROPOSAL] |

## 7. Alternative development paths (branch roadmaps)

Switch criteria and product effects: maturity-levels.md §10 (SSOT). This section shows where each branch leaves the main roadmap and what the strands do on it.

| ID | Branch | ML-A | Branch point | Roadmap on the branch (per strand) | Return condition | Marker |
|---|---|---|---|---|---|---|
| SR-B1 | F3 underdelivers fully | ML-A1 | SR-DP03 (ML-T2 not reachable) | H1 unchanged (ML-P2 MVP). H2 becomes: first regular release ML-V3. F1: English, polish, perceived quality. F2: organisation and collections (ML-C8 L5), library scale, readiness simplified to classic states. F3: gate-only re-assessment of failed ML-F; no standing effort. F4: packaging, robustness; SR-DP11 (second platform) may move earlier. ML-P3..P6 deferred. BZ1 deferred, BZ2 pursued with classic data. | Failed ML-F passes on re-assessment at a later gate | [SOURCE ML-A1, SP-F1, VIS-40]; strand content [PROPOSAL] |
| SR-B1p | F3 underdelivers partially | ML-A2, ML-A3, ML-A4 | SR-DP03 per strand | ML-P3/P4 kept with reduced scope: stored or reduced accompaniment (ML-A2), user-supplied/line-level lyrics (ML-A3), contour scoring (ML-A4; F1 must accept the mode in ML-C3). TL-K1 lower; affected songs outside the BZ1 share. Live branch less likely (ML-A2 a). | As SR-B1 | [SOURCE ML-A2..A4] |
| SR-B2 | Reference NUC is N250-class (R-20) | ML-A6, ML-A5 (and ML-A2 a) | SR-DP02; armed (ADR-0018), fires at the first SP-K8 in RC-SIM | H1 unchanged; classic play is expected to fit [HYPOTHESIS, evidenced at ML-P2]. H2: F3 favours lighter variants (SP-A1.2) and MD2 with longer background time; SP-K8 Q at risk → CEO accepts a Q miss or ML-A6. F4: budget work dominant; ML-F11 early. H3: ML-P5 likely only on a stronger class (ML-A6) or deferred (ML-A5). Permanent choices only within the KPI-G33 guard. | Calibration shows larger budget; lighter methods reach F | [SOURCE R-20, ML-F11, KPI-G33]; [PROPOSAL] |
| SR-B3 | Live infeasible on the reference platform | ML-A5, ML-A6 | SR-DP09 / SR-DP10 | ML-P4 is the end state on the reference platform (BZ-12 limited for first-loaded songs, BZ-15 unmet), or live only on a stronger class. H3 weight shifts to F2 perspectives (SR-Z1/Z2), F1 perspectives (SR-Z8) and F4 platforms (SR-Z3..Z7). | ML-F12/ML-F13 positive at a later gate | [SOURCE ML-A5, ML-A6, HKS-20]; [PROPOSAL] |
| SR-B4 | Gamescope/controller fails | ML-A9 | ML-F3 or OA-02/OA-03 at the ML-P2 gate | MVP in Bazzite desktop session; F4 Gamescope support continues toward ML-P4 gate. | OA-02/OA-03 pass | [SOURCE ML-A9] |
| SR-B5 | Training fallback | ML-A8 | SR-DP03 or any strand stop where ADR-0011 conditions hold | F3 strand-local; corpus-trained weights stay local (ADR-0012); release content unaffected unless CEO clears distribution (R-12). | Trigger no longer holds | [SOURCE ADR-0011, ADR-0012] |
| — | Manual correction | ML-A7 | per song, always available | Not a roadmap branch; songs outside the BZ1 share. | — | [SOURCE ML-A7] |

## 8. Cross-cutting product milestones (releases)

| ID | Release | Milestone | UI language | Content | Gate | Marker |
|---|---|---|---|---|---|---|
| SR-R0 | Gate-candidate rule | any release milestone | — | A release milestone is a gate candidate when every AC row except the ML-E6 row passes in RC-SIM and all required levels are credited except those needing ML-E6. Then the gate package (VM-06) goes to the owner; the milestone is credited after gate pass and CEO decision (SR-DP06 pattern). Holds no release (SR-R4). Adopted and extended by docs/governance/process.md GOV-RG1..RG3 (ADR-0025). | AC-Px, ML-E6 | [PROPOSAL] basis ML-R7, VM-06 |
| SR-R1 | MVP (ML-V1) | ML-P2 | German; i18n in place | Classic play on the reference platform; independent of F3 (ML-X5). | AC-P2, SR-DP06 | [SOURCE ML-V1, ADR-0002]; [DECISION ADR-0015] |
| SR-R2 | First regular release (ML-V2) | ML-P4 | German + English (required) | BZ1 on the reference platform; BZ2 under concurrent model processing; organisation; at least two simultaneous singers with separate note tracks (ADR-0015, OQ-27). | AC-P4, SR-DP06 pattern | [SOURCE CEO-20, ADR-0002]; [PROPOSAL ML-V2]; singers [DECISION ADR-0015] |
| SR-R2a | First regular release, alternative (ML-V3) | ML-P2 + ML-C22 L5:en + ML-C8 L5 | German + English (required) | Used on SR-B1 or when this stage is chosen between ML-P2 and ML-P4 (SR-DP08). ML-P4 then becomes a later regular release. Contains at least two simultaneous singers with separate note tracks (ADR-0015, OQ-27). | AC-V3 (metrics.md §9): ML-C22 L5:en and ML-C8 L5 credited per maturity-levels.md §5, plus OA-11, OA-16 | [SOURCE maturity-levels.md §11]; singers [DECISION ADR-0015] |
| SR-R3 | Later releases (ML-V4) | ML-P5, ML-P6; activated perspectives | de + en | Live steps; platforms and perspectives only after SR-DP11..DP13 | AC-P5, AC-P6 | [SOURCE ML-V4]; [PROPOSAL] |

ML-P1 and ML-P3 are internal milestones, never releases. [SOURCE maturity-levels.md §11]

SR-R1..SR-R3 are product content stages (release roles, maturity-levels.md §11), not version numbers; releases between stages are normal (SR-R4).

Every release is published as a GitHub release (ADR-0037). Versions:

| ID | Rule | Marker |
|---|---|---|
| SR-R4 | Scheme 0.MINOR.PATCH (SemVer 0.x). A release carries a change its user notices, never one per fix or merge batch. Minor = new features; patch = repairs a main flow broken in the released version. No release candidates or other pre-release tags. Neither a release nor its version number waits for a milestone, an ML-E6 owner acceptance or a CEO go. | [DECISION ADR-0037] |
| SR-R5 | The first release is **v0.1.0**; each later one takes the next free minor or patch per SR-R4. No version is reserved for a milestone or content stage, except **v0.9.0 = feature complete** (final release definition, development-roadmap.md §10), assigned by the cto when its content is reached; releases after v0.9.0 continue v0.10.0, v0.11.0, … | [DECISION ADR-0037] |
| SR-R6 | No version ≥ 1.0.0 without explicit CEO approval (GOV-DR4). | [DECISION ADR-0037] |

## 9. Priorities and trade-off principles

Two kinds [DECISION ADR-0019]: (a) constraints, never traded: SR-PR1, SR-PR2, SR-PR4, SR-PR5, SR-PR6, SR-PR9; (b) allocation heuristics, applied in the order SR-PR3, SR-PR7, SR-PR8, SR-PR10 within the constraints.

| ID | Kind | Principle | Application | Basis | Marker |
|---|---|---|---|---|---|
| SR-PR1 | constraint | Guardrails are not traded: free/open source, free of charge, local processing, lawful music use, licence admission. | A capability that needs a non-admissible component or a non-local service does not count toward any milestone. | C-11, FLD-11, HKS-42, docs/legal/third-party.md | [SOURCE] |
| SR-PR2 | constraint | Classic play never regresses. | SP-F1 is always available; a change that breaks classic play is a regression (ML-R3) and is fixed before new strand work. | ADR-0015, SP-F1 | [DERIVED ADR-0015] |
| SR-PR4 | constraint | The F3 evidence track is never starved. | Even under SR-PR3, ML-T1/T2 work continues (ADR-0015 d); rebalancing per R-16. | ADR-0015 d, CEO-52 | [SOURCE ADR-0015] |
| SR-PR5 | constraint | The NUC never blocks. | Reference-platform evidence via RC-SIM; owner checks bundled at release gates; a missing calibration never blocks; only permanent redirects need the KPI-G33 guard. | ADR-0009, CEO-61, KPI-G33 | [SOURCE ADR-0009] |
| SR-PR6 | constraint | Evidence before investment. | No MD3 work beyond the spike before ML-F12; no MD4 before ML-F13; no port before SR-DP11; no perspective before SR-DP13. | CEO-52, SP-R5 | [SOURCE CEO-52, SP-R5] |
| SR-PR9 | constraint | Reversible before irreversible. | Defaults of SR-DP* pick the reversible option; irreversible choices go to the CEO. | CEO-16, CEO-55 | [SOURCE CEO-16, CEO-55] |
| SR-PR3 | heuristic 1 | Product value first: the critical path of the next release milestone gets capacity priority. | cto allocates per milestone; non-critical strands do lookahead work (§5.1). | CEO-51, ML-R2 | [DERIVED CEO-51]; order [DECISION ADR-0019] |
| SR-PR7 | heuristic 2 | Interfaces before dependent levels. | The interface content (SR-I*) is agreed before the dependent level is credited; F1 does not presume reference data F3 cannot deliver; F3 optimises for scoring and display. | FLD-83, FLD-97, FLD-98 | [SOURCE FLD-97/98] |
| SR-PR8 | heuristic 3 | Long term does not block short term; the architecture must not block it either. | H3 perspectives get no standing effort; reviews check that OS-specific code is encapsulated and that the library and song model admit further sources. | CEO-53, VIS-53, SYS-27, ML-06 | [SOURCE CEO-53, SYS-27] |
| SR-PR10 | heuristic 4 | Capacity realism. | At most one active milestone-critical item per strand at a time, set by the cto (R-16). | CEO-56, R-16 | [PROPOSAL basis CEO-56, R-16] |

## 10. Traceability

| SR | TL-P | SP-S | TL-M / ML milestone | KPI (lead) | BZ | Field | Marker |
|---|---|---|---|---|---|---|---|
| SR-H1.F1 | TL-P1, TL-P2 | (SP-S2 baseline) | TL-M1, TL-M4 / ML-P1, ML-P2 | TL-K3.S, TL-K4.S, TL-K5, TL-K6, TL-K7, TL-K2, KPI-01, KPI-10 | BZ2 (BZ-14, BZ-16..18), BZ1 flow (BZ-09) | F1 | [DERIVED] |
| SR-H1.F2 | TL-P3 | — | TL-M1 / ML-P1, ML-P2 (ML-T1 input) | KPI-02, KPI-03, KPI-04, KPI-06, TL-K8 | BZ1 flow (BZ-09), BZ-30 | F2 | [DERIVED] |
| SR-H1.F3 | TL-P4, TL-P6 | SP-S1, SP-S2 (feasibility) | TL-M2 / ML-T1, ML-T2 | SP-K1..K5, KPI-12, KPI-16 | BZ1 (BZ-10, BZ-11 prep.), BZ2 (BZ-16) | F3 | [DERIVED] |
| SR-H1.F4 | TL-P5, TL-P6 | (SP-S3 prep.) | TL-M1, TL-M2, TL-M4 / ML-T1, ML-P2 | KPI-11, TL-K5, TL-K8, KPI-01, KPI-08, KPI-14 | BZ2 (BZ-14, BZ-17, BZ-19 partial) | F4 | [DERIVED] |
| SR-H2.F1 | TL-P1, TL-P2 | SP-S2 | TL-M3, TL-M4 / ML-P3, ML-P4 | SP-K6, TL-K6, TL-K5, TL-K7, KPI-09 | BZ2 (BZ-16, BZ-18, BZ-19), BZ1 | F1 | [DERIVED] |
| SR-H2.F2 | TL-P3 | SP-S1 | TL-M3 / ML-P3, ML-P4 | SP-K7, KPI-05, KPI-04, KPI-07 | BZ1 (BZ-09, BZ-11), BZ-30 | F2 | [DERIVED] |
| SR-H2.F3 | TL-P4 | SP-S1, SP-S2, SP-S3 | TL-M3, TL-M4 / ML-P3, ML-P4 | TL-K1, SP-K1, SP-K2..K4, SP-K6, SP-K7, SP-K8, SP-K9 | BZ1 (BZ-09..11), BZ2 (BZ-16, BZ-19) | F3 | [DERIVED] |
| SR-H2.F4 | TL-P5 | SP-S3 | TL-M4 / ML-P4 | TL-K8, SP-K9, TL-K5 | BZ2 (BZ-19), BZ1 (BZ-12 prepared) | F4 | [DERIVED] |
| SR-H3.F1 | TL-P1, TL-P2 | SP-S4 | TL-M5, TL-M6 / ML-P5, ML-P6 | TL-K2.F, KPI-13 | BZ1 (BZ-12), BZ2 | F1 | [DERIVED] |
| SR-H3.F2 | TL-P3 | SP-S4 | TL-M5 / ML-P5; SR-Z1, SR-Z2 | — (defined on activation) | BZ1 (BZ-09 extended); VIS-25/26 | F2 | [DERIVED] |
| SR-H3.F3 | TL-P4 | SP-S4 | TL-M5, TL-M6 / ML-P5, ML-P6 | SP-K10, TL-K2.F, TL-K5, KPI-13 | BZ1 (BZ-12), BZ2 (BZ-15, BZ-19) | F3 | [DERIVED] |
| SR-H3.F4 | TL-P5 | SP-S3, SP-S4 | TL-M5, TL-M6 / ML-P5, ML-P6; SR-Z3..Z7 | SP-K10, TL-K5, TL-K8 | BZ2 (BZ-19); BZ-23, BZ-25 | F4 | [DERIVED] |
| SR-Z1..Z10 | TL-05 (no TL-P) | — | none (ML-06) | — | VIS-22, VIS-25..29, BZ-23, BZ-25 | per §3.4 | [SOURCE TL-05, ML-06] |
| SR-R1, SR-R2, SR-R2a, SR-R3 | all | — | ML-V1..V4 | release AC-* | BZ1, BZ2 | all | [SOURCE maturity-levels.md §11] |
| SR-B1..B5 | TL-P4, TL-P5 | SP-S1, SP-S3, SP-S4 | ML-A1..A9 | per ML-A | BZ1 (deferred/reduced), BZ2 | F3, F4 | [SOURCE maturity-levels.md §10] |
| SR-DP01..DP13 | — | — | positions per §6 | per §6 | per §6 | per §6 | [DERIVED CEO-16] |

## 11. Maintenance

| ID | Trigger | Update | Owner / approval | Marker |
|---|---|---|---|---|
| SR-U1 | Milestone exit (ML-R9) or milestone lost (ML-R3) | Re-assess critical path and lookahead (§5, §5.1); move closed DPs to "decided" with ADR/OQ link | cto; reviewer check with the milestone exit | [PROPOSAL] basis ML-90 |
| SR-U2 | Horizon becomes active (§2) | Refine the horizon to H1 detail (rolling wave); development-roadmap.md and the next milestone plan follow | cto | [PROPOSAL] basis CEO-54 |
| SR-U3 | Failed feasibility proof (ML-F*) or ADR-0013 stop | Mark the active branch (§7); adjust affected strand rows and sync cells; open the DP of §6 | cto; CEO where §6 names CEO | [PROPOSAL] basis SP-R6 |
| SR-U4 | CEO decision or OQ answer (OQ-11, OQ-13, OQ-22..24) | Replace defaults by the decision; update branches and releases | cto | [PROPOSAL] |
| SR-U5 | Change of an ML milestone cut, release role or level-2 trigger (ML-91, SR-DP07) | Re-derive sync matrix and traceability; changes to release roles or horizon target states that change S/P need CEO approval | cto; CEO per TL-11, ML-91 | [PROPOSAL] basis TL-11, ML-91 |
| SR-U6 | — | Full feedback process (findings → development roadmap → this roadmap → Hoshin): docs/governance/process.md GOV-FB1..FB6 | — | [SOURCE CEO-15] |

Registers touched by this document: OQ-22, OQ-23, OQ-24, OQ-27 (new); R-22, R-23 (new); ADR-0019 (new); OQ-11 (roadmap pointer added).
