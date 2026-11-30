---
id: hoshin-top-level
title: Top-level Hoshin X-matrix (level 1, BZ1 + BZ2)
status: approved
version: 0.3
date: 2026-11-30
depends_on: [src-00, src-01, src-03, src-04, src-05, src-06, ADR-0004, ADR-0005, ADR-0009]
traces: [HKS-03, HKS-46, BZ-08, BZ-13, BZ-11, BZ-12, BZ-16, BZ-17, BZ-18, BZ-19, FLD-07, FLD-08, FLD-09, FLD-10, CEO-04, CEO-10]
prefix: TL-
---

# Top-level Hoshin X-matrix

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| TL-00 | Level 1 of the two-matrix hierarchy; the only level-2 matrix is the song-preparation matrix [hoshin-song-processing.md](hoshin-song-processing.md). F1, F2, F4 have no own matrix; they are steered via maturity objectives, roadmap and work packages. | [SOURCE HKS-03, HKS-08..11, HKS-51, ADR-0004] |
| TL-01 | Planning horizon of S: 3–5 years. | [SOURCE BZ-04] |
| TL-02 | Quadrant "annual objectives" is replaced by maturity objectives (M); no calendar goals. | [SOURCE ADR-0005, C-02] |
| TL-03 | Both BZ are judged on the reference platform (NUC class); evidence from the NUC simulation profile on the dev PC; real NUC only for non-simulatable checks at release gates. | [DERIVED C-04]; [SOURCE ADR-0009] |
| TL-04 | Guardrails apply to every element without own matrix rows: free/open source, free of charge, local processing, lawful music use, technology openness, evolutionary development, resource realism. | [SOURCE C-11, FLD-11, HKS-42/43] |
| TL-05 | Topics outside BZ1/BZ2 get no TL-P now: music videos and online sources (FLD-37/38, VIS-25/26, trigger HKS-33), platforms after Linux (FLD-62; architecture must not block them, SYS-27), new game modes (FLD-20), 8 GB class (C-03). They are handled only where they contribute to BZ1/BZ2 or a guardrail. | [DERIVED BZ-31, HKS-05, CEO-53] |
| TL-06 | Quadrant mapping: S = breakthrough objectives (south), M = maturity objectives (west), P = improvement priorities (north), K = KPIs / targets to improve (east), R = resources/owners. | [DERIVED HKS-03, ADR-0005] |
| TL-07 | Correlation legend for all tables: ● strong · ○ medium · △ weak · blank = none. For P×R: ● accountable lead · ○ contributes · △ consulted / accepts. | [DERIVED ADR-0008] |

TL-0V Vision trace (src-01 → this matrix; where the content splits, the parts are listed):

| ID | VIS (content) | Carried by | Marker |
|---|---|---|---|
| TL-0V1 | VIS-05, VIS-12, VIS-13, VIS-41, VIS-49 (mission: free, open, free of charge, non-commercial common good) | Guardrails TL-04 (free/open source, free of charge) | [DERIVED src-01] |
| TL-0V2 | VIS-42..VIS-44 (music files outside the promise; users obtain songs lawfully) | TL-04 (lawful music use); corpus outside repo ADR-0006 | [DERIVED src-01] |
| TL-0V3 | VIS-06, VIS-09, VIS-20 (mission/principle: music, shared fun, points, competition, game feel) | F1: TL-P1 | [DERIVED src-01] |
| TL-0V4 | VIS-08 (mission: classic scoring game + modern software and AI) | TL-P1 (scoring game), TL-P4 (AI) | [DERIVED src-01] |
| TL-0V5 | VIS-21, VIS-22 (proven principles kept where convincing; new scoring methods/modes) | TL-P1; new modes no TL-P now (TL-05), perspective SR-Z8 | [DERIVED src-01] |
| TL-0V6 | VIS-07, VIS-10, VIS-14, VIS-16, VIS-19, VIS-30 (singing, not preparation; nearly any song at the push of a button; one music file suffices; largely automatic) | BZ1; F3: TL-P4; VIS-16 song folder also TL-P3; VIS-19 real-time part TL-M5/TL-M6 | [DERIVED src-01] |
| TL-0V7 | VIS-17 (AI recognises vocals, melody, pitch, rhythm, lyrics, timing) | BZ1; F3: TL-P4 | [DERIVED src-01] |
| TL-0V8 | VIS-18 (generates accompaniment; scores as immediately as possible) | TL-P4 (accompaniment); TL-P2 and BZ2 (scoring) | [DERIVED src-01] |
| TL-0V9 | VIS-23, VIS-24 (own collection as library; search, organise, compile evenings) | F2: TL-P3 | [DERIVED src-01] |
| TL-0V10 | VIS-25, VIS-26, VIS-29 (online sources, music video, every lawful source) | No TL-P now (TL-05); perspectives SR-Z1, SR-Z2 (F2 lead) | [DERIVED src-01, TL-05] |
| TL-0V11 | VIS-15, VIS-27, VIS-28 (cross-platform; independent of platforms, proprietary services, special hardware; affordable compact hardware) | F4: TL-P5; VIS-27 also TL-04 (technology openness); VIS-28 also BZ2; VIS-15 "without prepared song files" also BZ1 | [DERIVED src-01] |
| TL-0V12 | VIS-31, VIS-52, VIS-53 (one click to the first note; near-delay-free analysis and streaming are long-term, not a precondition) | BZ1 time-to-first-line criterion; TL-M5, TL-M6; streaming part SR-Z2; not a precondition (TL-05, CEO-53) | [DERIVED src-01] |
| TL-0V13 | VIS-36, VIS-37, VIS-38, VIS-39, VIS-40, VIS-45, VIS-51 (formats not fixed; evolutionary start; solo developer; feasibility open) | TL-04 (evolutionary development, resource realism); TL-M1 basis (VIS-36); feasibility proof TL-P6 | [DERIVED src-01] |

## 1. (S) Breakthrough objectives

| ID | Objective | Target state | Success criteria | Marker |
|---|---|---|---|---|
| BZ1 | Start own songs without manual preparation. | Place an existing audio file in the song folder, select it, sing; no manually created UltraStar file, no separately provided instrumental. | Share of a representative song stock playable without manual intervention; time from song selection to first singable line, incl. first-loaded songs. | [SOURCE BZ-08..12, BZ-28] |
| BZ2 | Sing and score reliably, locally, on compact hardware. | On the Linux reference mini-PC, instrumental, vocal display and microphone scoring run synchronously over the whole song; data generated locally during play. | Timing and pitch deviation vs reference data; audio dropouts; score deviation on repeated playback of the same recording; measured under simultaneous model processing, playback and recording. | [SOURCE BZ-13..19] |

Rationale for two objectives (fast start ≠ good playability): [SOURCE BZ-20..22].

## 2. (M) Maturity objectives (placeholders)

All TL-M are specified in [maturity-levels.md](maturity-levels.md), which is the SSOT for required capability levels and exit evidence (OQ-05 closed; ADR-0014). Intent lines are [PROPOSAL]. Order is not forced linear (CEO-11); TL-M1 and TL-M2 run in parallel (ADR-0015).

| ID | One-line intent | Marker | Specified by |
|---|---|---|---|
| TL-M1 | Classic play: classic UltraStar songs (audio + .txt) play and score end-to-end on the dev PC and in the NUC simulation profile; German UI with i18n. Product value independent of AI maturity. | [PROPOSAL] basis CEO-05, VIS-36, BZ-22, ADR-0002 | ML-P1 (dev PC) + ML-P2 (reference platform) |
| TL-M2 | Evidence baseline: measurement harness for TL-K/SP-K, curated reference subset, NUC simulation profile operational; offline feasibility evidence per F3 strand. | [PROPOSAL] basis CEO-52, ADR-0009, ADR-0012 | ML-T1 + ML-T2 |
| TL-M3 | Auto-prepared offline play: an unprepared audio file in the song folder becomes playable via precomputed automatic preparation without manual intervention for a measured share; fallbacks defined. | [PROPOSAL] basis BZ-09/10, BZ-29 | ML-P3 (dev PC); budget part in ML-P4 |
| TL-M4 | Reference-platform reliability: classic and auto-prepared songs play synchronously with reproducible scoring within the reference-platform budget (NUC simulation + owner acceptance at gate). | [PROPOSAL] basis BZ-14, BZ-16..19, ADR-0009 | ML-P2 (classic songs) + ML-P4 (auto-prepared songs) |
| TL-M5 | Partial live: first-loaded songs start after a lead time while preparation continues during play. | [PROPOSAL] basis BZ-12, BZ-27, BZ-29 | ML-P5 |
| TL-M6 | Full live: all required data generated locally during play over the whole song on the reference platform. | [PROPOSAL] basis BZ-15, FLD-54; long-term, feasibility open (VIS-52, HKS-20) | ML-P6 |

## 3. (P) Improvement priorities / strategic initiatives

| ID | Field | Priority | Basis | Marker |
|---|---|---|---|---|
| TL-P1 | F1 | Core karaoke game loop: playback, lyrics/note display, microphone pitch+timing scoring, points/highscores, spontaneous flow; must work with classic and auto-generated song data and tolerate imperfect reference data. | FLD-15..22, FLD-98, BZ-14 | [DERIVED] |
| TL-P2 | F1 (×F3) | Scoring and synchronicity quality: reproducible scoring, synchronous instrumental/display/scoring over whole song, defined reference-data requirements towards F3. | BZ-14, BZ-16, BZ-18, BZ-20, FLD-84/85, FLD-96/97 | [DERIVED] |
| TL-P3 | F2 | Library, import and readiness: song folder import of audio files and classic songs, readiness state per song, scheduling of background preparation, selection. | FLD-31..36, BZ-09, FLD-86/87 | [DERIVED] |
| TL-P4 | F3 | Automatic song preparation: from a suitable audio file to playable song data (accompaniment, notes, lyrics, timing), offline first, towards live. **Decomposed by the level-2 matrix** (§9). | HKS-04, HKS-23..30, FLD-45..54, CEO-10 | [SOURCE] mandate; cut [DERIVED] |
| TL-P5 | F4 | Reference-platform operability and performance: Linux/Bazzite/Gamescope, audio I/O and latency, resource budget, local inference with optional acceleration, performance classes, OS-specific code encapsulated. | FLD-61..68, SYS-15..27, ADR-0009 | [DERIVED] |
| TL-P6 | cross-cutting enabler | Evidence and measurement capability: corpus-based evaluation, NUC simulation profile measurement, KPI reporting; serves proof of feasibility and BZ success criteria; not an end in itself. | CEO-52, BZ-11/12/16..19, HKS-26, ADR-0009, ADR-0012 | [PROPOSAL] |

## 4. (K) KPIs / targets to improve

All target values, tolerances, procedures and reference conditions: `docs/strategy/metrics.md` (SSOT; OQ-06 closed). Rows here fix only the KPI identity and source.

| ID | KPI | Measurement idea | Basis | Marker |
|---|---|---|---|---|
| TL-K1 | Auto-playable share | Share of a representative song stock reaching "playable" without manual intervention. "Representative" and "manual intervention": metrics.md §3.1/§3.2 (ADR-0017); lyrics input variant open (OQ-13). | BZ-11 | [SOURCE] |
| TL-K2 | Time to first singable line | From song selection to first singable line; reported separately for prepared and first-loaded songs. | BZ-12, BZ-28 | [SOURCE] |
| TL-K3 | Timing deviation vs reference | Deviation of note/line timing vs reference data. Both readings defined as TL-K3.G (generated song data) and TL-K3.S (detected sung input): metrics.md §4 (ADR-0017). | BZ-16 | [SOURCE] |
| TL-K4 | Pitch deviation vs reference | As TL-K3 for pitch. | BZ-16 | [SOURCE] |
| TL-K5 | Audio dropouts | Count/rate of playback/recording dropouts per song under BZ-19 load. | BZ-17, BZ-19 | [SOURCE] |
| TL-K6 | Scoring reproducibility | Score deviation on repeated playback of the same vocal recording. | BZ-18, BZ-19 | [SOURCE] |
| TL-K7 | Synchronicity drift | Drift between instrumental, display and scoring timeline over the whole song. | BZ-14, BZ-20 | [DERIVED] |
| TL-K8 | Resource fit | Peak RAM / CPU / iGPU / storage in the NUC simulation profile under BZ-19 load vs reference-platform budget. | BZ-19, SYS-15, HKS-26 | [DERIVED] |

## 5. (R) Resources / owners

| ID | Role | Responsibility in this matrix | Marker |
|---|---|---|---|
| TL-R0 | CEO (owner) | Owns BZ1/BZ2 and strategic direction; approves this matrix; decides product-quality acceptance, legal/licence escalations, corpus permissions; performs bundled manual NUC acceptance. | [SOURCE CEO-16, CEO-61, C-18] |
| TL-R1 | cto | Maintains both matrices; prioritises TL-P; triage; architecture/technology ADRs. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |
| TL-R2 | engineer | Implements/fixes. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |
| TL-R3 | reviewer | One independent review per change. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |
| TL-R4 | researcher | Technology evaluation, feasibility experiments. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |
| TL-R5 | writer | Documentation. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |
| TL-R6 | qa | Measurement, validation, KPI reports. | [DERIVED C-18]; role set per Agent HQ (docs/governance/governance.md GOV-R1..GOV-R6) |

Role definitions and authority: `docs/governance/governance.md` (GOV-R*, GOV-DR*).

## 6. Correlation matrices

### 6.1 S × M

| | TL-M1 | TL-M2 | TL-M3 | TL-M4 | TL-M5 | TL-M6 |
|---|---|---|---|---|---|---|
| BZ1 | △ | ○ | ● | ○ | ● | ● |
| BZ2 | ○ | ○ | ○ | ● | ○ | ● |

### 6.2 M × P

| | TL-P1 | TL-P2 | TL-P3 | TL-P4 | TL-P5 | TL-P6 |
|---|---|---|---|---|---|---|
| TL-M1 | ● | ○ | ○ | | ○ | △ |
| TL-M2 | | ○ | | ● | ○ | ● |
| TL-M3 | ○ | ○ | ● | ● | △ | ○ |
| TL-M4 | ○ | ● | △ | ○ | ● | ○ |
| TL-M5 | △ | ○ | ○ | ● | ● | △ |
| TL-M6 | △ | ● | △ | ● | ● | △ |

### 6.3 P × K

| | TL-K1 | TL-K2 | TL-K3 | TL-K4 | TL-K5 | TL-K6 | TL-K7 | TL-K8 |
|---|---|---|---|---|---|---|---|---|
| TL-P1 | △ | ○ | | | ○ | △ | ● | ○ |
| TL-P2 | ○ | | ● | ● | | ● | ○ | △ |
| TL-P3 | ○ | ● | | | | | | △ |
| TL-P4 | ● | ● | ● | ● | △ | ○ | ○ | ● |
| TL-P5 | | ○ | △ | | ● | △ | ● | ● |
| TL-P6 | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |

### 6.4 K × S

| | BZ1 | BZ2 |
|---|---|---|
| TL-K1 | ● | △ |
| TL-K2 | ● | |
| TL-K3 | ○ | ● |
| TL-K4 | ○ | ● |
| TL-K5 | | ● |
| TL-K6 | | ● |
| TL-K7 | △ | ● |
| TL-K8 | ○ | ● |

### 6.5 P × R

| | CEO | cto | engineer | reviewer | researcher | writer | qa |
|---|---|---|---|---|---|---|---|
| TL-P1 | △ | ○ | ● | ○ | | | ○ |
| TL-P2 | △ | ○ | ● | ○ | ○ | | ○ |
| TL-P3 | △ | ○ | ● | ○ | | △ | ○ |
| TL-P4 | △ | ● | ○ | ○ | ○ | △ | ○ |
| TL-P5 | △ | ○ | ● | ○ | △ | | ○ |
| TL-P6 | △ | ○ | ○ | ○ | ○ | △ | ● |

Assignments: [PROPOSAL]; CEO △ = acceptance/escalation only (CEO-16).

## 7. Cross-field interfaces carried by TL-P

| Interface | Shared topic | Open clarification | Carried by | Marker |
|---|---|---|---|---|
| F1↔F3 | Vocal scoring / reference data | Which reference data and accuracy does playable scoring need? (OQ-07) | TL-P2 + TL-P4 (SP-I1) | [SOURCE FLD-84/85, FLD-96..98] |
| F2↔F3 | Song processing / readiness | When is a source ready to play; behaviour if analysis data missing? (OQ-12) | TL-P3 + TL-P4 (SP-I2) | [SOURCE FLD-86/87] |
| F3↔F4 | AI inference | Which methods offline/live on which hardware class? (OQ-09) | TL-P4 + TL-P5 (SP-I3) | [SOURCE FLD-90/91] |
| F1↔F2 | Song selection | Large collection → spontaneous flow | TL-P1 + TL-P3 | [SOURCE FLD-88/89] |
| F1↔F4 | Playback and input | Temporal/technical properties for good game feel | TL-P1 + TL-P5 | [SOURCE FLD-92/93] |
| F2↔F4 | Sources and formats | Media/access paths per platform | TL-P3 + TL-P5 | [SOURCE FLD-94/95] |

## 8. Lean-structure rules

| ID | Rule | Marker |
|---|---|---|
| TL-08 | New level-2 matrix only on a src-06 trigger (F1: HKS-32, F2: HKS-33, F4: HKS-34, F4 review HKS-36) and via new ADR. | [SOURCE ADR-0004, HKS-31..36] |
| TL-09 | Toolchain, DX, architecture, individual models, audio engine, UX: measure/work-package level, not matrix rows. | [SOURCE HKS-39] |
| TL-10 | A TL-P without a correlated TL-K and BZ is invalid; re-plan or delete it. | [DERIVED FLD-128, HKS-30, CEO-50] |

## 9. Link to the level-2 matrix

| Top-level element | Decomposed into / fed by (level 2) | Marker |
|---|---|---|
| TL-P4 | SP-S1..SP-S4 (sub-breakthrough objectives), SP-P1..SP-P12 | [SOURCE HKS-04, HKS-27] |
| TL-P2, TL-P3, TL-P5 | also correlated with SP-S2 (TL-P2 ●), SP-S1 (TL-P3 ○), SP-S3 (TL-P5 ●), SP-S4 (TL-P5 ○) | [DERIVED FLD-87, FLD-91, FLD-97] |
| TL-P2 | fed by SP-P3, SP-P7 (scoring-fit reference data) | [DERIVED FLD-97] |
| TL-P3 | fed by SP-P6, SP-P8, SP-P9 (readiness, fallback, background preparation) | [DERIVED FLD-87] |
| TL-P5 | fed by SP-P9, SP-P10, SP-P11 (resource profiles, live feasibility) | [DERIVED FLD-91] |
| TL-P6 | fed by SP-P1 (corpus ground truth, evaluation harness) | [DERIVED ADR-0012] |
| TL-M2..TL-M6 | refined by SP-M1..SP-M6: SP-M1, SP-M2 → TL-M2; SP-M3 → TL-M3; SP-M4 → TL-M3, TL-M4; SP-M5 → TL-M5; SP-M6 → TL-M6. Mapping via ML IDs in maturity-levels.md §7.4 | [DERIVED] |
| TL-K1, TL-K2, TL-K3, TL-K4, TL-K5, TL-K8 | fed by SP-K7 (+SP-K1, SP-K5, SP-K6); SP-K8, SP-K10; SP-K3, SP-K4, SP-K6; SP-K2, SP-K6; SP-K10; SP-K9 | [DERIVED HKS-26] |

Full SP↔TL correlation tables: [hoshin-song-processing.md](hoshin-song-processing.md) §10.10–10.13.

## 10. Maintenance

| ID | Rule | Marker |
|---|---|---|
| TL-11 | Update this matrix when: a TL-M is reached or re-cut (maturity-levels.md), KPI values change (metrics.md), a feasibility question HKS-16..20 is answered, or a level-2 trigger occurs. Owner: cto; approval of changes to S or P: CEO. | [PROPOSAL] basis CEO-16 |
| TL-12 | Catchball with level 2: SP evidence → cto proposal to adjust TL-K targets or TL-M cuts → CEO approval only for S/P changes (rule SP-91 in hoshin-song-processing). | [PROPOSAL] basis CEO-16, CEO-54 |
