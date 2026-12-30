---
id: maturity-levels
title: Maturity levels – capability ladder, capability inventory, dependencies, product milestones, feasibility proofs, alternative paths
status: approved
version: 0.20
date: 2026-12-30
depends_on: [src-00, src-01, src-02, src-03, src-04, src-05, src-06, hoshin-top-level, hoshin-song-processing, ADR-0002, ADR-0005, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015]
traces: [CEO-11, CEO-12, CEO-20, CEO-51, CEO-52, CEO-53, CEO-55, CEO-56, CEO-60, CEO-61, BZ-08..BZ-19, BZ-22, BZ-27, BZ-29, BZ-30, HKS-16..HKS-20, FLD-15..FLD-98, SYS-21..SYS-32, VIS-33, VIS-36, VIS-37, VIS-53]
prefix: ML-
---

# Maturity levels

Notation: `ML-Cn≥Lk` = capability ML-Cn credited at least at level Lk. `@MDk` = processing mode (§2.2). `L5[Pn]` = L5 credited at product milestone ML-Pn (ML-R6). `:scope` = scope qualifier (§2.4), e.g. `L3:classic`, `L5[P2]:de`; full form `Ln[Pm]@MDk:scope`. `K≥F` / `K≥Q` = KPI K meets its feasibility (F) / product-quality (Q) threshold. **All threshold values: metrics.md (KPI SSOT; F/Q per KPI §6, milestone checklists AC-* §9).** Correlation legend: TL-07.

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| ML-00 | Maturity objectives fill the "annual objectives" quadrant of both X-matrices. No calendar date is a goal in this document. | [SOURCE ADR-0005, C-02] |
| ML-01 | Maturity is credited only for an achieved capability with named evidence (§1). Elapsed effort or closed tasks never count. | [SOURCE CEO-11] |
| ML-02 | No forced linear order. Capabilities and milestones progress in parallel as far as the dependencies in §6 allow. | [SOURCE CEO-11, FLD-82] |
| ML-03 | Two dimensions. Technology maturity: per capability, ladder L0–L5 (§2). Product maturity: integrated milestones ML-P* (§7), each a set of required capability levels plus exit evidence. Technology milestones ML-T* group evidence states that have no user-visible effect. | [DECISION ADR-0014] |
| ML-04 | Feasibility evidence (F) and product-quality evidence (Q) are distinct. F thresholds gate L2 and L4; Q thresholds gate L5. For every KPI used by a level, metrics.md provides both or the procedure to set them; Q ≥ F. ML-04 supersedes the "Type" column of hoshin-song-processing §8 as threshold rule: there, Type = primary use only. | [SOURCE CEO-12]; split [DECISION ADR-0014]; values: metrics.md |
| ML-05 | Dev-PC feasibility is no proof of product goals. Reference-platform evidence comes from the NUC simulation profile (L4, L5) plus bundled owner acceptance at release gates for non-simulatable checks only. | [SOURCE SYS-32, ADR-0009, CEO-60, CEO-61] |
| ML-06 | No target level in ML-P1..P6 for: online sources and video-derived content as karaoke source (ML-C10; a local video file as audio input belongs to ML-C6, C-22), platforms after Linux, new game modes, the 8 GB class. The architecture must not block them. | [DERIVED TL-05, C-03]; [SOURCE SYS-27] |
| ML-07 | Corpus use: L1/L2 evidence and tuning use the dev subset. Gate measurements (L4, L5, milestone exits) of KPIs against .txt ground truth use the held-out subset. Other corpus-based gate measurements use a frozen gate song list (ML-D02). Storage per ADR-0006. | [SOURCE ADR-0012, ADR-0006] |

## 1. Evidence types

| ID | Evidence type | Minimum content | Produced on | Class | Marker |
|---|---|---|---|---|---|
| ML-E1 | Demo | Scripted, reproducible run: command, inputs (fixture or corpus song IDs), versions, output log. Media/lyrics outputs stay under USN_WORK_DIR; the repo gets the run summary. | dev PC | F | [DECISION ADR-0014]; details [PROPOSAL] basis ADR-0006 |
| ML-E2 | Dev-subset measurement report | KPI distributions on the curated dev subset, or on a named test set for non-corpus KPIs. Includes procedure, versions, residual-bias note (R-07). Aggregated, lyric-free. | dev PC, unconstrained | F | [DECISION ADR-0014]; details [PROPOSAL] basis ADR-0012, SP-C8 |
| ML-E3 | Gate measurement report | As ML-E2, on the held-out subset (corpus KPIs) or the frozen gate test set (other KPIs). Threshold fixed before evaluation (ML-R5). | dev PC (unconstrained or profile; stated) | F at L4, Q at L5 | [DERIVED ADR-0012] |
| ML-E4 | NUC-simulation-profile report | Time, resource, dropout and accuracy KPIs inside the profile. States profile version, calibration status and load condition (standalone / playback + recording / BZ-19 incl. model processing). | dev PC, profile | F or Q | [SOURCE ADR-0009, BZ-19] |
| ML-E5 | Automated test evidence | CI tests on synthetic or freely licensed fixtures, incl. end-to-end user-flow tests; green on main. | CI | integration | [DERIVED ADR-0006] |
| ML-E6 | Owner acceptance record | Bundled checklist run by the owner on the real NUC at a release gate: Gamescope/controller, real audio latency, listening sample, perceived scoring fairness, UI language, installation. Results recorded. | real NUC, release gate | Q | [SOURCE ADR-0009, CEO-61] |
| ML-E7 | Decision record | ADR closing a feasibility question or selecting a technology. Cites ML-E2..E4 and the third-party admission result. | repo | — | [SOURCE ADR-0011, docs/legal/third-party.md] |

## 2. Technology maturity ladder

### 2.1 Levels (generic; per-capability meaning in §5)

| Level | Name | Credit condition (achieved capability) | Min. evidence | Class | Marker |
|---|---|---|---|---|---|
| L0 | Identified | Capability defined in §4 (scope, basis). F3 capabilities: candidate approaches (SP-A*) named and a fallback (SP-F*) in use. | §4 row | — | [DECISION ADR-0014] |
| L1 | Feasible on dev PC | A candidate runs end-to-end on the dev PC on representative inputs. A KPI measurement procedure exists and first values are reported (no threshold). | ML-E1 + ML-E2 | F | [DECISION ADR-0014] |
| L2 | Fit for purpose | KPIs ≥F on the dev subset or named test set, on the unconstrained dev PC, incl. downstream fit where §5 names it. Every third-party component used passes licence admission, and any technology choice is recorded. | ML-E2 + ML-E7 | F | [DECISION ADR-0014] |
| L3 | Integrated | Usable through the product's normal user flow on the dev PC, with no script. Failures surface as readiness/fallback states, not crashes. UI strings externalised (ADR-0002). Covered by CI. | ML-E5 + ML-E1 (user flow) | integration | [DECISION ADR-0014] |
| L4 | Reference-budget fit | The L2 KPIs stay ≥F on the gate test set inside the NUC simulation profile, within the resource budget (TL-K8, SP-K9), under the capability's load condition. Load conditions: standalone for MD1/MD2 preparation; playback + recording for runtime capabilities; BZ-19 for MD3/MD4. | ML-E3 + ML-E4 | F (reference platform) | [DECISION ADR-0014] |
| L5 | Product quality proven | KPIs ≥Q on the gate test set inside the profile, under the load condition of the product milestone that credits the level. Owner acceptance is added where §5 marks E6 required. | ML-E3 + ML-E4 (+ ML-E6) | Q | [DECISION ADR-0014] |

### 2.2 Processing modes (F3 capabilities ML-C11..ML-C16 only)

| ID | Mode | Meaning | Marker |
|---|---|---|---|
| ML-MD1 | On-demand precompute | Whole-song processing starts when the user requests the song; the user waits. | [DERIVED hoshin-song-processing §2.1 ST5 L0] |
| ML-MD2 | Background precompute + cache | Processing after import or queued in the background; results stored (stored accompaniment = SP-F4). | [DERIVED SP-A5.1]; [SOURCE ANA-20, SYS-24] |
| ML-MD3 | Progressive (partial live) | Play starts after a lead time while processing runs ahead of playback. A fast whole-song pre-pass inside the lead time is allowed. | [DERIVED SP-A5.2]; [SOURCE ANA-23]; lead time [HYPOTHESIS BZ-27]; pre-pass [PROPOSAL] |
| ML-MD4 | Streaming live | All required data generated during play over the whole song, with buffering-scale delay only and no whole-song pre-pass. | [SOURCE BZ-15, VIS-31]; [DERIVED SP-A5.3]; feasibility open (VIS-52) |

Mode rules [DECISION ADR-0014]:
- L1–L2 are offline (MD1) unless the evidence states otherwise.
- From L3 upward the mode is stated for ML-C11..C16.
- Credit at one mode does not imply credit at another.
- Non-F3 capabilities carry no mode.
- Exception: ML-C16 L2@MD3/MD4 is evidenced inside the NUC simulation profile under BZ-19 (ML-F12, ML-F13), because the question is whether processing keeps ahead of playback on the reference platform.

### 2.3 Crediting rules

| ID | Rule | Marker |
|---|---|---|
| ML-R1 | Cumulative: Ln is credited only when the evidence for Ln and for every applicable lower level exists and is current. | [DECISION ADR-0014] |
| ML-R2 | Levels certify evidence; they do not schedule work. Work toward any level may start at any time, and evidence may be collected in any order (e.g. profile measurements before integration). Credit follows ML-R1. | [DECISION ADR-0014] basis CEO-11 |
| ML-R3 | Regression: if the method is replaced, a KPI regresses, a threshold changes or the held-out split changes, the level drops to the highest level that is still valid until re-evidenced. Milestone credits that depend on it are re-checked. | [DECISION ADR-0014] |
| ML-R4 | A level that is not meaningful for a capability is marked n/a in §5, with the reason, and passes through. | [DECISION ADR-0014] |
| ML-R5 | Thresholds are fixed before evaluation. For a threshold that metrics.md defines as "determined experimentally", run the procedure and record the value in metrics.md before producing the evidence that is judged against it. | [DECISION ADR-0014] basis CEO-12, ADR-0012 |
| ML-R6 | L5 is milestone-scoped (L5[Pn]). A later milestone with a stronger load condition (e.g. ML-P4 adds background model processing) requires re-evidence. | [DECISION ADR-0014] |
| ML-R7 | ML-E6 is collected only at release gates, bundled per gate. It never blocks L1–L4, ML-T* or internal milestones (ML-P1, ML-P3). | [SOURCE ADR-0009, CEO-61] |
| ML-R8 | Crediting process. The producing role (qa, engineer or researcher) produces the evidence. L2, L4 and L5 credits and milestone exits get an independent reviewer check against this document before the cto updates "Current level" (§4) and "State" (§7.1). L1 and L3 are credited by the cto with an evidence link, and the reviewer batch-checks them at the next milestone exit. The CEO records ML-E6 and confirms Q thresholds (OQ-10). Final process: docs/governance/process.md GOV-V1, GOV-V2, GOV-RV2, GOV-RV3 (ADR-0025). | [PROPOSAL] basis CEO-16, AGENTS.md |
| ML-R9 | A milestone (ML-P/ML-T) is reached when all required capability levels are credited and its exit evidence exists. It is lost under ML-R3 until re-evidenced. | [DECISION ADR-0014] |

### 2.4 Scope qualifiers

| Capability | Scopes | Meaning |
|---|---|---|
| ML-C3 | classic, auto | classic: scoring against classic song data. auto: scoring of auto-prepared song data, incl. reduced or confidence-flagged segments, using ML-C15 flags. |
| ML-C4 | loop, full | loop: select → sing → result. full: adds persisted highscores/personal bests and pause/abort. |
| ML-C6 | classic, auto | classic: classic song entries. auto: plain audio-file entries carrying a readiness state (ML-C9). |
| ML-C9 | classic, auto | classic: playable/invalid state of classic songs. auto: preparation states, progress, preparation triggers, fallback offers. |
| ML-C22 | de, en | UI language catalogue. |

Scope rules [DECISION ADR-0014]:
- A scoped credit covers only that scope; ML-R1 applies per scope.
- An unscoped level for a capability listed above means all of its scopes.
- Capabilities not listed have no scopes.
- A colon is used instead of brackets to avoid a clash with L5[Pn].

## 3. Translation of the SP ladder sketch (hoshin-song-processing §2.1)

The sketch is no longer normative; it is read through this table [DECISION ADR-0014]. ML L3 (integrated) and L5 (product quality) have no sketch equivalent; product milestones add them.

| Sketch | ST1, ST2, ST3-A, ST3-R | ST4 | ST5 |
|---|---|---|---|
| L0 | L0 (fallback SP-F* in use) | ML-C5≥L3 (classic play), ML-C15 = L0 | ML-C16 L3@MD1 |
| L1 | L1 | ML-C15 L1 | ML-C16 L3@MD2 |
| L2 | L2 | ML-C15 L2 (+ ML-C9 L2) | ML-C16 L4@MD3 |
| L3 | L4@MD2 | ML-C15 L4@MD2 | ML-C16 L4@MD4 |
| L4 | L4@MD3 | ML-C15 L4@MD3 | — |
| L5 | L4@MD4 | ML-C15 L4@MD4 | — |

## 4. Capability inventory

"Current level" is the living status; initial state at document creation: nothing implemented. Basis column = source IDs; every row is [DERIVED] from that basis unless marked otherwise.

| ID | Capability | Field | Scope: in / not in | TL-P | Basis | Current level |
|---|---|---|---|---|---|---|
| ML-C1 | Playback and synchronous presentation | F1 | In: audio playback; lyrics + note display synchronous to audio over the whole song; live pitch-feedback display. Classic background video optional [PROPOSAL]. Not: video as karaoke source (ML-C10). | TL-P1, TL-P2 | FLD-21, BZ-14, BZ-20 | L5[P2] ([exit M3](../evidence/reports/exit-M3.md) §5; E6 optional; L3 [exit M2](../evidence/reports/exit-M2.md) §4) |
| ML-C2 | Microphone input and live pitch detection | F1×F4 | In: capture of one microphone; real-time pitch/onset of sung input. Not up to ML-P2: simultaneous multi-singer (ADR-0015; first regular release, levels OQ-27). | TL-P1, TL-P5 | FLD-17, FLD-67, FLD-92/93, ANA-29 | L4 ([exit M3](../evidence/reports/exit-M3.md) §5; L5 needs ML-E6) |
| ML-C3 | Scoring | F1 | In: pitch + timing scoring against song data; points; reproducibility. Scope auto adds confidence-flagged or reduced data (§2.4). Not: new scoring methods (TL-05, HKS-32). | TL-P1, TL-P2 | FLD-17, FLD-26, FLD-98, BZ-16, BZ-18, ANA-28/29 | L4:classic ([exit M3](../evidence/reports/exit-M3.md) §5; L5 needs ML-E6 and ML-C18 L5, ML-D24) |
| ML-C4 | Game flow, results, highscores | F1 | In: select → sing → result; highscores/personal bests; pause/abort; spontaneous flow. Not: new game modes (TL-05); online/social functions (ANA-117). | TL-P1 | FLD-18, FLD-22, VIS-20 | L4 ([exit M3](../evidence/reports/exit-M3.md) §5; L3:full and L4; L5 needs ML-E6) |
| ML-C5 | Classic song support | F2×F1 | In: parse/validate classic UltraStar .txt + audio (cover/video optional media); flag unsupported variants; play. Duets detected, played as one selected voice (ADR-0015). Not: on-disk native format (ADR-0039). | TL-P1, TL-P3 | CEO-05, VIS-36, ANA-37, ANA-83, SP-F1 | L4 ([exit M3](../evidence/reports/exit-M3.md) §5) |
| ML-C6 | Library import and persistence | F2 | In: song-folder scan of classic songs and plain audio files (MP3/WAV/FLAC); metadata; persistence; rescan/change detection. | TL-P3 | FLD-31/32, BZ-09, ANA-18 | L4:classic ([exit M3](../evidence/reports/exit-M3.md) §5) |
| ML-C7 | Search and selection | F2×F1 | In: search by title/artist; browse/sort; selection operable by controller. | TL-P3, TL-P1 | FLD-35/36, FLD-88/89, BZ-30 | L4 ([search](../evidence/reports/ac-p2-search.md) L2; [exit M3](../evidence/reports/exit-M3.md) §5; L5 needs ML-E6) |
| ML-C8 | Organisation and collections | F2 | In: filter/group by artist, genre, language, decade; user collections; singing-evening lists. | TL-P3 | FLD-33/34/36, VIS-24, BZ-30 | L0 |
| ML-C9 | Song readiness and preparation orchestration | F2×F3 | In: readiness state per song (OQ-12); progress; triggering of on-demand/background preparation; fallback offers. | TL-P3, TL-P4 | FLD-86/87, SP-I2, SP-A4.5 | L0 |
| ML-C10 | Online sources and video-derived content as karaoke source | F2 | Long-term; no target level in ML-P1..P6; trigger HKS-33. Not: a local video file as audio container (ML-C6, plain-file-songs.md PFS-30, C-22). | — | FLD-37/38, VIS-25/26, VIS-52, TL-05 | L0 |
| ML-C11 | Vocal separation and accompaniment | F3 ST1 | As SP-ST1 / hoshin-song-processing §3. | TL-P4 | SP-G1.1..1.3 | L1 ([report](../evidence/reports/st1-l1.md)); L2 open: SP-K1 components (1), (2) hold ([st1-l2](../evidence/reports/st1-l2.md)), component (3) downstream F missed with the selected stem Spleeter ([st1-downstream-l2](../evidence/reports/st1-downstream-l2.md), ADR-0035) |
| ML-C12 | Musical transcription | F3 ST2 | As SP-ST2 / §4; single lead voice first. | TL-P4, TL-P2 | SP-G2.1..2.3 | L1 ([report](../evidence/reports/st2-l1.md)) |
| ML-C13 | Known-lyrics alignment | F3 ST3-A | As SP-ST3 variant A / §5. | TL-P4, TL-P1 | SP-G3.1, SP-G3.3 | L1 ([report](../evidence/reports/st3a-l1.md)) |
| ML-C14 | Lyrics recognition | F3 ST3-R | As SP-ST3 variant R / §5. L1 required for ML-T2; scope of L2+ [OPEN] OQ-13. | TL-P4 | SP-G3.2 | L1 ([report](../evidence/reports/st3r-l1.md)) |
| ML-C15 | Song-data integration | F3 ST4 (+F1 correction UI) | As SP-ST4 / §6: assembly, classic .txt export, confidence flags, readiness verdict, fallback chain, minimal correction. | TL-P4, TL-P3, TL-P1 | SP-G4.1..4.3 | L1 ([report](../evidence/reports/st4-l1.md)) |
| ML-C16 | Processing mode offline → live | F3 ST5 | As SP-ST5 / §7: orchestration of ML-MD1..MD4. | TL-P4, TL-P5 | SP-G5.1..5.3 | L0 |
| ML-C17 | Reference-platform operation | F4 | In: Gamescope full-screen; controller operation; launch from Bazzite gaming mode. | TL-P5 | SYS-12, SYS-21/22, FLD-66 | L3 ([exit M3](../evidence/reports/exit-M3.md) §5; L5 needs ML-E6 on the NUC) |
| ML-C18 | Audio I/O and latency | F4 | In: concurrent playback + recording; device handling; latency measurement and compensation; dropouts. | TL-P5 | FLD-67, SYS-22, BZ-17 | L4 ([exit M3](../evidence/reports/exit-M3.md) §5; AT-02 only, OQ-18; L5 needs real-device latency) |
| ML-C19 | NUC simulation profile and resource fit | F4 (enabler) | In: profile per ADR-0009 (cores, RAM, clock, iGPU, no dGPU); automated measurement jobs; whole-product resource fit (TL-K8). | TL-P5, TL-P6 | ADR-0009, SYS-15, ADR-0018 | L3 ([exit M3](../evidence/reports/exit-M3.md) §5; [report](../evidence/reports/ac-p2-resources.md)) |
| ML-C20 | Local inference runtime | F4×F3 | In: local execution of admitted F3 models; CPU baseline; optional vendor-independent acceleration. | TL-P5, TL-P4 | FLD-64, SYS-18..20, SP-I3 | L1 ([report](../evidence/reports/dr-ex11-l1.md)) |
| ML-C21 | Packaging and portability | F4 | In: installable build for Bazzite; OS-specific code encapsulated; runs on a non-Bazzite Linux. Not: Windows and later platforms (no level here). | TL-P5 | SYS-25..27, FLD-62, FLD-69, CEO-61 | L3 ([exit M3](../evidence/reports/exit-M3.md) §5; [kpi-14](../evidence/reports/kpi-14.md); L5 needs the owner install) |
| ML-C22 | UI languages and i18n | cross | In: externalised strings; locale-aware formatting; de (MVP); en (first regular release). Song lyrics are content, not UI. | TL-P1 (all UI) | CEO-20, ADR-0002 | L3:de ([exit M2](../evidence/reports/exit-M2.md) §4) |
| ML-C23 | Evaluation harness and corpus ground truth | cross (enabler) | In: SP-P1 (reference annotations, curated subset, dev/held-out split, metric suite, aggregated reports). Not: recorded vocal performances; these are their own prerequisites of ML-C3 L2 and ML-C15 L2 (ML-D07, ML-D16). | TL-P6 | ADR-0012, SP-P1, SP-C1..C10 | L2 ([report](../evidence/reports/ds-cur-v2.md)) |

## 5. Capability level profiles

Per-capability meaning of L1–L5 [PROPOSAL; ladder semantics ADR-0014]. KPI IDs per hoshin-top-level §4 and hoshin-song-processing §8. Definitions and F/Q thresholds of all KPIs: metrics.md. Gate test set per ML-07.

| ID | L1 feasible | L2 fit (F) | L3 integrated | L4 profile (F) | L5 product (Q) | E6 at L5 |
|---|---|---|---|---|---|---|
| ML-C1 | Classic song audio plays with lyrics/notes displayed in time. | TL-K7, TL-K5 ≥F over whole songs (classic dev subset). | In game flow; CI timeline test on fixture song. | TL-K7, TL-K5 ≥F under playback + recording + UI; TL-K8. | TL-K5, TL-K7 ≥Q under milestone load. | optional (visual sync) |
| ML-C2 | Live pitch contour from microphone shown. | Pitch accuracy on a recorded test set (sung + synthetic tones) ≥F (TL-K4.S); input latency measured (KPI-01); method choice ADR. | Live feedback in game; device selection; CI test with recorded input file. | Accuracy and latency ≥F with playback running. | ≥Q under milestone load. | required (real microphone, latency feel) |
| ML-C3 | classic: score computed for a recorded performance against classic song data. | classic: TL-K6 ≥F on repeatable vocal recordings (agent-made or synthetic) against classic songs; score-ordering sanity check [PROPOSAL]; baseline report = SP-K6 reference (R-13). auto: SP-K6, judged at ML-C15 L2. | classic: points and results in game; CI tests. auto: reduced/flagged segments scored using ML-C15 flags (credited with ML-C15 L3, at ML-P3). | TL-K6 ≥F with playback + recording. | TL-K6 and TL-K3.S/K4.S (classic), TL-K3.G/K4.G via SP-K6 (auto) ≥Q under milestone load. | required (perceived fairness) |
| ML-C4 | loop: select → sing → result runs. | TL-K2 (prepared songs) ≥F on dev PC; scripted UI test without dead ends. | loop: flow in product with de strings. full: adds persisted highscores/personal bests and pause/abort. CI UI tests. | TL-K2 (prepared) ≥F; TL-K8. | TL-K2 ≥Q. | required (flow under Gamescope, with ML-C17) |
| ML-C5 | Parser reads classic .txt + audio; sample song plays. | Corpus parse/playable share ≥F (KPI-02); variant catalogue reported (format versions, encodings, duets). | Import via library; invalid songs flagged with reason; CI on synthetic .txt fixtures. | Full-corpus import within budget (time, RAM; TL-K8). | Share ≥Q. | optional (own collection) |
| ML-C6 | classic: folder scan lists classic songs. auto: plain audio files listed. | Import robustness on corpus (duplicates, missing files, encodings) and rescan correctness ≥F (KPI-03). | classic: persistent library, incremental rescan. auto: audio-only entries carry readiness (ML-C9 L3:auto). | Corpus-scale import/rescan within budget; responsiveness (KPI-04). | ≥Q. | optional |
| ML-C7 | Text search over title/artist. | Search correctness on test queries at corpus scale (KPI-06); responsiveness (KPI-04). | In game flow; controller-navigable lists. | Responsiveness ≥F at corpus scale. | ≥Q. | required (find and start a song with controller; bundled with ML-C4) |
| ML-C8 | Grouping/filter by metadata. | Metadata coverage on corpus (genre/language/decade available or derivable) measured (KPI-05); collection CRUD tests. | Collections and singing-evening lists in product; CI. | Responsiveness at scale. | ≥Q. | required (organisation UX) |
| ML-C9 | classic: playable/invalid states. auto: preparation states modelled (OQ-12). | State transitions verified with failure injection. auto: SP-K7 false-ready rate ≥F (needs ML-C15 L2). | classic: state shown in library. auto: progress, preparation triggers (ML-C16), fallback offers per SP-F chain. | Background scheduling keeps TL-K5 ≥F during play. | SP-K7 ≥Q. | required (readiness/fallback UX) |
| ML-C10 | n/a in this document (ML-06). | — | — | — | — | — |
| ML-C11 | Candidates separate dev-subset songs; SP-K1 proxies and downstream SP-K2..K4 measured. | SP-K1 proxies ≥F; downstream SP-K2..K4 ≥F with this stem; licence admission; selection ADR. | Accompaniment used for auto-prepared songs (credited with ML-C15 L3). | @MD2: SP-K8, SP-K9 ≥F standalone; downstream ≥F on held-out. @MD3/MD4: SP-K10 ≥F under BZ-19. | SP-K1 ≥Q incl. listening sample. | required (listening sample) |
| ML-C12 | Contour + note events on stems; SP-K2, SP-K3 measured. | SP-K2, SP-K3 ≥F with the selected ML-C11 stem; selection ADR. SP-K6 is judged at ML-C15 L2; a miss there revokes this L2 (ML-R3). | Notes drive display and scoring (with ML-C15 L3). | As ML-C11 L4 with SP-K2/K3. | SP-K2, SP-K3, SP-K6 ≥Q. | — (covered by ML-C3) |
| ML-C13 | Known lyrics (corpus .txt text) aligned on stems; SP-K4 measured. | SP-K4 ≥F; language coverage reported (corpus-share priority). | Aligned lyrics displayed (with ML-C15 L3); sources: classic .txt, user text, embedded tag (per OQ-13). | As ML-C11 L4 with SP-K4. | SP-K4 ≥Q. | optional (display sync) |
| ML-C14 | Recognition on stems; SP-K5 per language. | SP-K5 ≥F for prioritised languages. | Recognised lyrics used when none supplied. | As ML-C11 L4 with SP-K5. | SP-K5 ≥Q. Required only if OQ-13 makes recognition necessary for BZ1. | optional |
| ML-C15 | Outputs assembled into song data + classic .txt export; spot-check play in game (ML-C1 L1). | SP-K6 ≥F against classic data (needs ML-C3 L2, OQ-16); SP-K7 measured with readiness verdict. | Game plays auto song data; confidence flags drive display/scoring; correction path SP-A4.3/A4.4. | @MD2: TL-K1/SP-K7 ≥F on held-out within budget. | TL-K1, SP-K6, SP-K7 ≥Q on representative stock (metrics.md §3.1). | required (fairness and fallback UX, bundled with ML-C3, ML-C9) |
| ML-C16 | Pipeline runs on demand end-to-end on a song (MD1). | SP-K8 per audio minute ≥F (MD1/MD2, dev PC). L2@MD3: ML-F12 spike evidence, SP-K10 ≥F inside the profile under BZ-19 (exception, §2.2). | Mode available in product (MD1 on-demand, MD2 background + cache, MD3 progressive). | @MD2: SP-K8, SP-K9 ≥F standalone and alongside play. @MD3/MD4: SP-K10, TL-K5 ≥F under BZ-19. | TL-K2 (first-loaded for MD3/MD4), SP-K10, TL-K5 ≥Q. | required at MD3/MD4 (start experience) |
| ML-C17 | Game runs full-screen in a nested Gamescope session on the dev PC with controller input. | Every flow controller-operable (scripted checklist); Gamescope issues catalogued. | Input mapping, full-screen, launch entry integrated; CI input-mapping tests. | n/a: not simulatable beyond L2/L3 (ADR-0009). | Owner acceptance on the real NUC in gaming mode. | required |
| ML-C18 | Concurrent playback + recording; latency measured by loopback. | TL-K5 ≥F; latency measured (KPI-01); compensation concept. | Device selection and latency-offset calibration in product. | TL-K5 ≥F under load. | TL-K5 ≥Q; real-device latency accepted. | required (real device latency) |
| ML-C19 | Profile defined from the NUC spec (N250, ADR-0018); benchmark runs. | Profile operational and reproducible; assumptions documented. | Automated measurement jobs stamp profile version on every ML-E4. | Optional calibration run against the real NUC (ADR-0009); not required by any ML-P. | n/a (enabler; product resource fit is in milestone exits via TL-K8). | — |
| ML-C20 | Selected candidates execute on CPU via a vendor-independent path on the dev PC. | CPU-only performance and optional iGPU acceleration measured; runtime ADR with licence admission. | Runtime part of the product build. | Summed SP-K9 ≥F in profile. | n/a (judged via ML-C11..C16 L5). | — |
| ML-C21 | Builds and runs on the Bazzite dev PC. | Reproducible install procedure. OS-specific code encapsulated (review check, SYS-27). Smoke run on a non-Bazzite Linux (SYS-25). | CI produces an installable artefact (format: development-roadmap.md DR-TE13 / DR-AD10). | Footprint within storage budget (TL-K8). | Owner installs on the NUC. | required |
| ML-C22 | String externalisation mechanism and locale switch shown. | Per scope: automated check finds no hard-coded UI strings; the catalogue is complete for implemented UI. | All UI from catalogues; locale-aware formatting; language selectable (per scope). | n/a (no resource relevance). | L5:de: German UI accepted. L5:en: English catalogue complete and accepted. | required |
| ML-C23 | .txt + audio → reference annotations for sample songs; metric code runs (uses the corpus under ADR-0012). | Curated subset with frozen dev/held-out split (ADR-0012); metrics for the KPIs in use validated for self-consistency; residual bias recorded (R-07). | Reproducible automated report job; CI on synthetic fixtures. | n/a (profile provided by ML-C19). | n/a (enabler). | — |

## 6. Functional dependencies

### 6.1 General rules

| ID | Dependent | Requires | Type | Basis |
|---|---|---|---|---|
| ML-D01 | Any capability at L4 or L5 | ML-C19≥L2 | hard | [SOURCE ADR-0009] |
| ML-D02 | Corpus-based evidence: (a) any L1; (b) L2+ against .txt ground truth (SP-K2..K7) and every F3 L4/L5; (c) other corpus-based L2+ (classic parse share; TL-K5/K6/K7 on classic songs; library scale) | (a) ML-C23≥L1; (b) ML-C23≥L2 (frozen dev/held-out split); (c) ML-C23≥L1 plus a named, frozen gate song list (no curation needed) | hard | [DERIVED ADR-0012] |
| ML-D03 | Any UI-bearing capability at L3 | ML-C22≥L1. The ADR-0002 DoD (i18n) applies to all UI code regardless of level. | hard | [SOURCE ADR-0002] |
| ML-D04 | ML-C11..C14 at L3 | Credited jointly with ML-C15≥L3 (the game consumes strand outputs only via song data) | hard | [DERIVED SP-G4.1] |

### 6.2 Specific dependencies

| ID | Dependent | Requires | Type | Basis |
|---|---|---|---|---|
| ML-D05 | ML-C1 L1 | ML-C5 L1 | hard | [DERIVED] song data to present |
| ML-D06 | ML-C3 L1 | ML-C2 L1, ML-C5 L1 | hard | [DERIVED ANA-29] |
| ML-D07 | ML-C3 L2:classic | ML-C2 L2; repeatable vocal recordings (agent-made or synthetic). Independent performances (OQ-16) are not required. | hard | [DERIVED BZ-18] input pitch accuracy bounds scoring reproducibility |
| ML-D08 | ML-C4 L3:loop | ML-C1 L3, ML-C3 L3:classic, ML-C6 L3:classic | hard | [DERIVED FLD-77..79] |
| ML-D09 | ML-C6 L1 | ML-C5 L1 (classic entries); audio-only entries also ML-C9 L1 | soft | [DERIVED] |
| ML-D10 | ML-C7 L3, ML-C8 L3 | ML-C6 L3:classic | hard | [DERIVED FLD-88] |
| ML-D11 | ML-C9 L3 / ML-C9 L2:auto | ML-C6 L3 (same scope) / ML-C15 L2 | hard | [DERIVED FLD-87, SP-I2] |
| ML-D12 | ML-C12 L1 / L2 | ML-C11 L1 / L2 | hard | [DERIVED hoshin-song-processing §7.1 ST1→ST2] |
| ML-D13 | ML-C13 L1 / L2 | ML-C11 L1 / L2; ML-C12 L1 soft (note-informed alignment SP-A3.4) | hard / soft | [DERIVED hoshin-song-processing §7.1 ST1→ST3, ST2→ST3] |
| ML-D14 | ML-C14 L1 | ML-C13 L1 (baseline first), ML-C11 L1. The scope gate OQ-13 applies to L2+ only; L1 (measurement) is unconditional and its result informs OQ-13 / SR-DP04 | hard | [DERIVED SP-P5 sequencing] |
| ML-D15 | ML-C15 L1 | ML-C11 L1, ML-C12 L1, ML-C13 L1 (or ML-C14 L1), ML-C5 L1 (export format), ML-C1 L1 (spot-check play) | hard | [DERIVED hoshin-song-processing §7.1 ST2/ST3→ST4] |
| ML-D16 | ML-C15 L2 | ML-C11..C13 L2 (ML-C14 L2 iff OQ-13); ML-C3 L2:classic (SP-K6 baseline, R-13); independent vocal performances (dataset, else owner recordings; OQ-16); ML-F7 SP-K6 part; ML-F10 (ADR-0039) | hard | [DERIVED SP-K6, R-13, OQ-16] |
| ML-D17 | ML-C15 L3 | ML-C9 L3:auto, ML-C6 L3:auto, ML-C4 L3:loop, ML-C3 L3:classic (ML-C3 L3:auto credited jointly), ML-C16 L3@MD1 | hard | [DERIVED FLD-84, FLD-87] |
| ML-D18 | ML-C16 L1 | ML-C11 L1, ML-C12 L1, ML-C13 L1 | hard | [DERIVED hoshin-song-processing §7.1 ST1–ST4→ST5] |
| ML-D19 | ML-C11..C13, ML-C15 at L4@MD2 | ML-C20 L2; ML-C15 additionally ML-C11..C13 L4@MD2 | hard | [DERIVED SP-I3] |
| ML-D20 | ML-C16 L4@MD2 | ML-C15 L4@MD2, ML-C9 L3; alongside play also ML-C1 L4, ML-C3 L4 | hard | [DERIVED BZ-19, SYS-24] |
| ML-D21 | Any capability at L3/L4@MD3 beyond the spike | ML-F12 positive; ML-C16 L4@MD3 additionally ML-C11..C13, ML-C15 L4@MD3 and ML-C1, ML-C3 L4 | hard | [DERIVED SP-P10, HKS-41] |
| ML-D22 | Any capability at L3/L4@MD4 | ML-F13 positive, plus as ML-D21 at MD4 | hard | [DERIVED SP-P11, SP-R5] |
| ML-D23 | ML-C1 L4, ML-C2 L4, ML-C3 L4 | ML-C18 L2 | hard | [DERIVED FLD-92/93] |
| ML-D24 | ML-C3 L5 | ML-C18 L5 (latency compensation accepted) | hard | [DERIVED FLD-93] |
| ML-D25 | ML-C17 L3 / L5 | ML-C4 L3:loop, ML-C7 L3 / ML-C21 L3 | hard | [DERIVED SYS-22] |
| ML-D26 | ML-C20 L2 | At least one of ML-C11..C13 at L2 (runtime needs known) | soft | [DERIVED SP-I3] |
| ML-D27 | ML-C19 L1 | N250 decision recorded (ADR-0018) | soft | [DERIVED C-06, ADR-0009] |
| ML-D28 | ML-C2 ↔ ML-C12 | No dependency. Shared pitch-estimation technology may be reused [HYPOTHESIS]; evaluate jointly under HKS-17. | — | [HYPOTHESIS] basis HKS-17 |
| ML-D29 | ML-C23 L2 | ML-F4 evidence (classic .txt parse coverage + variant catalogue; parser shared with ML-C5 [PROPOSAL]) | hard | [DERIVED ML-F4, SP-C2/C3] |

### 6.3 Graph (overview of main edges only; tables ML-D* in §6.1–6.2 are authoritative; edge label = prerequisite level → enabled level)

```mermaid
flowchart LR
  subgraph PT2[ML-PT2 evidence]
    C23[ML-C23 eval harness]
    C19[ML-C19 NUC sim profile]
    C20[ML-C20 inference runtime]
  end
  subgraph PT1[ML-PT1 classic product]
    C5[ML-C5 classic songs]
    C1[ML-C1 playback/sync]
    C2[ML-C2 mic pitch]
    C3[ML-C3 scoring]
    C4[ML-C4 game flow]
    C6[ML-C6 library]
    C7[ML-C7 search]
    C8[ML-C8 organisation]
    C17[ML-C17 Gamescope/controller]
    C18[ML-C18 audio I/O]
    C21[ML-C21 packaging]
    C22[ML-C22 i18n]
  end
  subgraph PT3[ML-PT3 F3 strands]
    C11[ML-C11 separation ST1]
    C12[ML-C12 transcription ST2]
    C13[ML-C13 lyrics align ST3-A]
    C14[ML-C14 lyrics recog ST3-R]
  end
  subgraph PT4[ML-PT4 integration]
    C15[ML-C15 song data ST4]
    C16[ML-C16 processing mode ST5]
    C9[ML-C9 readiness]
  end
  ALL4([all capabilities at L4/L5])
  UI3([UI capabilities at L3])
  C19 -->|L2→L4| ALL4
  C22 -->|L1→L3| UI3
  C23 -->|L1→L1, L2→L2| C11
  C5 -->|L1→L1| C1
  C5 -->|L1→L1| C3
  C2 -->|L1→L1, L2→L2| C3
  C5 -.->|L1→L1| C6
  C1 -->|L3→L3| C4
  C3 -->|L3→L3| C4
  C6 -->|L3→L3| C4
  C6 -->|L3→L3| C7
  C6 -->|L3→L3| C8
  C6 -->|L3→L3| C9
  C4 -->|L3→L3| C17
  C7 -->|L3→L3| C17
  C21 -->|L3→L5| C17
  C18 -->|L2→L4| C1
  C18 -->|L2→L4| C2
  C18 -->|L5→L5| C3
  C11 -->|L1→L1, L2→L2| C12
  C11 -->|L1→L1, L2→L2| C13
  C12 -.->|L1→L2| C13
  C13 -->|L1→L1| C14
  C11 & C12 & C13 -->|L1→L1, L2→L2| C15
  C14 -.->|iff OQ-13| C15
  C5 -->|L1→L1| C15
  C3 -->|L2→L2| C15
  C15 -->|L2→L2| C9
  C9 -->|L3→L3| C15
  C4 -->|L3→L3| C15
  C11 & C12 & C13 -->|L1→L1| C16
  C15 -->|L4→L4| C16
  C16 -->|L3@MD1→L3| C15
  C20 -->|L2→L4| C15
  C12 -.->|L2→L2| C20
```

The cycles ML-C9↔ML-C15 and ML-C15↔ML-C16 link different levels; they are not circular at any single level.

### 6.4 Parallel tracks

| ID | Track | Capabilities | First credit possible | Joins | Marker |
|---|---|---|---|---|---|
| ML-PT1 | Classic product | ML-C1..C8, ML-C17, ML-C18, ML-C21, ML-C22 | Immediately for L1 on fixtures; corpus-based credits after ML-C23 L1 (J4) | J1 ML-C3 L2:classic → ML-C15 L2; J3 ML-C4/ML-C9 L3 → ML-C15 L3; J5 ML-C5 L1, ML-C1 L1 → ML-C15 L1 | [DERIVED §6.2] |
| ML-PT2 | Evidence | ML-C23, ML-C19, ML-C20 | Immediately (ML-C23 requires corpus availability) | J2 ML-C19 L2 → every L4; J4 ML-C23 L1/L2 → corpus-based credits in PT1 and PT3 (ML-D02) | [DERIVED §6.1] |
| ML-PT3 | F3 strands | ML-C11 → (ML-C12 ∥ ML-C13) → ML-C14 (L2+ gated by OQ-13) | L1 credit after ML-C23 L1 (J4) | ML-C11..C13 → ML-C15 | [DERIVED hoshin-song-processing §7.1] |
| ML-PT4 | Integration | ML-C15, ML-C16, ML-C9 (auto songs) | ML-C15 L1 credit after ML-C11..C13 L1 and J5 | Joins PT1 and PT3 at ML-P3 | [DERIVED] |

Work in all tracks may start at any time (ML-R2). Credits depend across tracks only at the joins J1–J5. Inside ML-PT1, the sub-chains {ML-C5→C1, C2→C3→C4}, {ML-C6→C7, C8}, {ML-C18}, {ML-C21}, {ML-C22} are mutually parallel up to L2. [DERIVED §6.2]

## 7. Milestones

### 7.1 Overview

| ID | Name | Kind | Refines | Release role [PROPOSAL] | State |
|---|---|---|---|---|---|
| ML-P1 | Classic play loop on dev PC | product, internal | TL-M1 (part) | none (internal) | reached ([exit report](../evidence/reports/exit-M2.md)) |
| ML-P2 | Classic play on the reference platform | product, release | TL-M1 (part), TL-M4 (classic part) | MVP candidate (ML-V1) | not reached; gate candidate ([exit report](../evidence/reports/exit-M3.md): GOV-RG1 (a)–(e) met); owner gate (GOV-RG2 steps 3–6) pending |
| ML-T1 | Evidence baseline | technology | TL-M2 (part), SP-M1 | none | reached ([exit report](../evidence/reports/exit-M1.md)) |
| ML-T2 | Offline feasibility proven | technology | TL-M2 (part), SP-M2 | none | not reached |
| ML-P3 | Auto-prepared offline play on dev PC | product, internal | TL-M3, SP-M3 | none (internal) | not reached |
| ML-P4 | Auto-prepared play on the reference platform | product, release | TL-M3 (budget part), TL-M4, SP-M4 | first-regular-release candidate (ML-V2) | not reached |
| ML-P5 | Progressive start (partial live) | product, release | TL-M5, SP-M5 | later release | not reached |
| ML-P6 | Full live | product, release | TL-M6, SP-M6 | long-term | not reached |

Milestone structure (split of TL-M1, re-cut of TL-M2..M4): [DECISION ADR-0014]. Content of each milestone: [PROPOSAL]. Milestones are not linear (ML-02): ML-P2 ∥ ML-T1/T2 ∥ ML-P3.

### 7.2 Technology milestones

| ID | Required capability levels | Exit evidence | Unblocks | Marker |
|---|---|---|---|---|
| ML-T1 | ML-C23≥L2; ML-C19≥L2; ML-C11, ML-C12, ML-C13≥L1; ML-C15 = L0 | ML-E2 harness self-consistency report; ML-F4 report (ML-D29); ML-E4 profile sanity report; ML-E1 + first ML-E2 per strand | Credit of ML-C15 L1 and of L2 in ML-PT3; every L4 credit | [PROPOSAL] basis SP-M1, ADR-0012, ADR-0009 |
| ML-T2 | ML-C11, ML-C12, ML-C13≥L2; ML-C14≥L1; ML-C15≥L1 (transitively ML-C1 L1, ML-C5 L1 via ML-D15) | ML-E2 at F thresholds per strand; ML-F6, ML-F8 answered (ML-F9 iff OQ-13); ML-F7 judged on the proxies SP-K2/K3 (R-13 mitigation; SP-K6 confirmation, ML-F10 and the data-model ADR (ADR-0039) are decided; SP-K6 confirmation follows at ML-C15 L2 / ML-P3); ML-E7 technology selection ADR per strand (with third-party register rows); strand part of OQ-07 (HKS-16) answered | Credit of ML-P3; ML-F11; decision on ML-A2..A4 | [PROPOSAL] basis SP-M2, HKS-16 |

### 7.3 Product milestones

#### ML-P1 Classic play loop on dev PC

| Item | Content | Marker |
|---|---|---|
| User-visible capability | On the dev PC's Linux desktop, a user points the game at a folder of classic UltraStar songs and picks one from a list. The user sings into a microphone and sees lyrics and notes in sync with the audio, with live pitch feedback, and gets a pitch + timing score. German UI. | [PROPOSAL] basis TL-M1, BZ-22 |
| Required levels | ML-C5, ML-C1, ML-C2≥L3; ML-C3≥L3:classic; ML-C4≥L3:loop; ML-C6≥L3:classic; ML-C22≥L3:de; ML-C18≥L2; ML-C23≥L1 | [PROPOSAL] |
| Exit evidence | ML-E1 user-flow demo; ML-E5 CI end-to-end test on fixture song; ML-E2: TL-K6 scoring baseline, TL-K7 drift, classic parse share (ML-C5 L2) | [PROPOSAL] |
| BZ advanced | BZ-14, BZ-16, BZ-18 under controlled dev-PC conditions (classic reference data); provides the SP-K6 baseline (R-13) | [DERIVED BZ-22] |
| Not included | Reference platform (profile, Gamescope, controller); plain audio files / AI preparation; English; organisation/collections; persisted highscores; release | [PROPOSAL] |
| Prerequisite decisions | ML-F2, ML-F4, ML-F5 | [DERIVED §9] |

#### ML-P2 Classic play on the reference platform

| Item | Content | Marker |
|---|---|---|
| User-visible capability | The owner installs the game on the Bazzite NUC and starts it from gaming mode (Gamescope). With a controller, the owner imports the classic collection, finds songs by search/browse and sings whole songs with synchronous display, scoring and no dropouts. Local highscores/personal bests. German UI. | [PROPOSAL] basis TL-M1, TL-M4, SYS-21/22 |
| Required levels | L5[P2]: ML-C1, ML-C2, ML-C7, ML-C17, ML-C18, ML-C21; ML-C3 L5[P2]:classic; ML-C4 L5[P2]:full; ML-C22 L5[P2]:de. ML-C5≥L4; ML-C6≥L4:classic. ML-C19≥L3; ML-C23≥L1 with a frozen gate song list (ML-D02 c). No F3 metric work required (ML-X5) | [PROPOSAL] |
| Exit evidence | ML-E4 under playback + recording + UI load: TL-K5, TL-K6, TL-K7, TL-K8, TL-K2 (prepared); ML-E3 on gate test set; ML-E6 MVP-gate checklist (Gamescope, controller, real latency, perceived fairness, German UI, install, search with controller) | [PROPOSAL] |
| BZ advanced | BZ-14, BZ-16 (sung-input reading TL-K3.S/K4.S, ADR-0017), BZ-17, BZ-18 on the reference platform with classic data. BZ-19 partially: playback + recording, no model processing. BZ-09 flow (folder → select → sing) for prepared songs. BZ-12 for prepared songs | [DERIVED] |
| Not included | Auto-preparation (BZ-10, BZ-11, BZ-15); English; organisation/collections (ML-C8); simultaneous multi-singer (ADR-0015); BZ-19 with model processing | [PROPOSAL] |

#### ML-P3 Auto-prepared offline play on dev PC

| Item | Content | Marker |
|---|---|---|
| User-visible capability | On the dev PC, the user drops a plain audio file (no .txt, no instrumental) into the song folder. The library shows its readiness state. After on-demand (or background) preparation, the song plays with generated accompaniment, notes, timing and lyrics (lyrics input per OQ-13) and is scored like a classic song. Failed or reduced songs are flagged and offered fallbacks (SP-F chain). | [PROPOSAL] basis TL-M3, BZ-09/10, SP-S1 |
| Required levels | ML-P1 levels sustained; ML-T2 reached; ML-C11, ML-C12, ML-C13≥L3@MD1; ML-C14≥L3@MD1 iff OQ-13 requires recognition; ML-C15≥L3; ML-C16≥L3@MD1; ML-C3≥L3:auto; ML-C6≥L3:auto; ML-C9≥L3:auto; ML-C20≥L3 | [PROPOSAL] basis SP-M3 |
| Exit evidence | ML-E3 held-out on unconstrained dev PC: TL-K1 via SP-K7 measured, SP-K6 ≥F, SP-K2..K5 ≥F; ML-E1 user-flow demo; ML-E5 CI test with freely licensed fixture audio | [PROPOSAL] |
| BZ advanced | BZ-09, BZ-10 (dev PC), BZ-11 measured (dev PC), BZ-16 via SP-K6 | [DERIVED SP-S1, SP-S2] |
| Not included | Reference budget; first-load time target; live modes; English; release | [PROPOSAL] |

#### ML-P4 Auto-prepared play on the reference platform

| Item | Content | Marker |
|---|---|---|
| User-visible capability | On the NUC, plain audio files in the song folder are prepared in the background within the reference budget, while the user plays other songs. Prepared songs play synchronously with reproducible scoring. The library offers organisation and collections. UI in German and English. | [PROPOSAL] basis TL-M3, TL-M4, SP-S3 |
| Required levels | All ML-P2 capabilities at their ML-P2 levels for all scopes; L5 re-evidenced as L5[P4] under background preparation load (ML-R6). This includes ML-C3 L5[P4] (classic + auto) and ML-C6≥L4 (classic + auto). ML-C11, ML-C12, ML-C13≥L4@MD2; ML-C11 L5[P4] (listening sample); ML-C14≥L4@MD2 iff OQ-13. L5[P4]@MD2: ML-C15, ML-C16. L5[P4]: ML-C9, ML-C8; ML-C22 L5[P4]:en (de sustained). ML-C20≥L4 | [PROPOSAL] basis SP-M4 |
| Exit evidence | ML-E3 Q report on held-out / representative stock: TL-K1, SP-K1, SP-K6, SP-K7. ML-E4 under BZ-19 (background preparation running while a song is played and recorded): TL-K5, TL-K6, TL-K7, TL-K8, SP-K8, SP-K9, TL-K2 (prepared). ML-E6 gate checklist: listening sample, perceived fairness on auto songs, readiness/fallback UX, organisation, English UI | [PROPOSAL] |
| BZ advanced | BZ-09, BZ-10, BZ-11 on the reference platform; BZ-12 (prepared songs; first-loaded songs wait for preparation, reported); BZ-14, BZ-16..BZ-19 incl. concurrent model processing | [DERIVED BZ-19, SYS-24] |
| Not included | Progressive start of first-loaded songs (BZ-12 for first-loaded only reported); data generation during play (BZ-15) | [PROPOSAL] |

#### ML-P5 Progressive start (partial live)

| Item | Content | Marker |
|---|---|---|
| User-visible capability | A first-loaded plain audio file starts playing after a short lead time on the reference platform, while preparation runs ahead during play. Quality is comparable to background-prepared songs. | [PROPOSAL] basis TL-M5, SP-S4 |
| Required levels | ML-P4 sustained; ML-F12 positive; ML-C11, ML-C12, ML-C13, ML-C15≥L4@MD3 (ML-C14 iff OQ-13); ML-C16 L5[P5]@MD3; ML-C1, ML-C3 L5[P5] under BZ-19 | [PROPOSAL] basis SP-M5 |
| Exit evidence | ML-E4 under BZ-19: SP-K10, TL-K2 (first-loaded), TL-K5. ML-E3: SP-K6, SP-K7 for progressive vs background-prepared songs (allowed deviation: metrics.md KPI-13). ML-E6: start experience | [PROPOSAL] |
| BZ advanced | BZ-12 for first-loaded songs; BZ-15 partially (data for upcoming segments generated during play); BZ-19 | [DERIVED] |
| Not included | Streaming without pre-pass (MD4). Performance-class split allowed (ML-A6) | [SOURCE SYS-23/24] |

#### ML-P6 Full live

| Item | Content | Marker |
|---|---|---|
| User-visible capability | Any suitable audio file plays after one click with buffering-scale delay. All data is generated during play over the whole song on the reference platform. | [PROPOSAL] basis TL-M6, VIS-31, BZ-15 |
| Required levels | ML-P5 sustained; ML-F13 positive; ML-C11, ML-C12, ML-C13, ML-C15≥L4@MD4; ML-C16 L5[P6]@MD4 | [PROPOSAL] basis SP-M6 |
| Exit evidence | As ML-P5 at MD4 | [PROPOSAL] |
| BZ advanced | BZ-15 fully; BZ-12 minimal | [DERIVED] |
| Not included | Standing effort before ML-P5 (SP-R5). Feasibility open (VIS-52, HKS-20) | [DERIVED SP-R5]; [SOURCE VIS-52, VIS-53] |

### 7.4 Mapping

| TL-M (hoshin-top-level §2) | ML |
|---|---|
| TL-M1 | ML-P1 (dev PC) + ML-P2 (reference platform) |
| TL-M2 | ML-T1 + ML-T2 |
| TL-M3 | ML-P3 (dev PC); budget part in ML-P4 |
| TL-M4 | ML-P2 (classic songs) + ML-P4 (auto-prepared songs) |
| TL-M5 | ML-P5 |
| TL-M6 | ML-P6 |

| SP-M (hoshin-song-processing §10.2) | ML | ML requirement (supersedes sketch notation via §3) |
|---|---|---|
| SP-M1 | ML-T1 | ML-C23≥L2, ML-C19≥L2, ML-C11..C13≥L1, ML-C15 = L0 |
| SP-M2 | ML-T2 | ML-C11..C13≥L2, ML-C14≥L1, ML-C15≥L1 |
| SP-M3 | ML-P3 | ML-C11..C13≥L3@MD1, ML-C15≥L3, ML-C16≥L3@MD1, ML-C14≥L3@MD1 iff OQ-13 |
| SP-M4 | ML-P4 | ML-C11..C13≥L4@MD2, ML-C15/ML-C16 L5[P4]@MD2, ML-C14≥L4@MD2 iff OQ-13 |
| SP-M5 | ML-P5 | ML-C11..C13, ML-C15≥L4@MD3, ML-C16 L5[P5]@MD3, ML-C14 iff OQ-13 |
| SP-M6 | ML-P6 | ML-C11..C13, ML-C15≥L4@MD4, ML-C16 L5[P6]@MD4, ML-C14 iff OQ-13 |

### 7.5 Milestone graph

```mermaid
flowchart LR
  P1[ML-P1 classic loop, dev PC] --> P2[ML-P2 classic, reference platform: MVP cand.]
  T1[ML-T1 evidence baseline] --> T2[ML-T2 offline feasibility]
  T1 -.->|ML-C19 L2, ML-C23 L1 only| P2
  P1 -->|ML-C3 L2 scoring baseline| P3[ML-P3 auto-prepared offline, dev PC]
  T2 --> P3
  P2 --> P4[ML-P4 auto-prepared, reference platform: 1st regular release cand.]
  P3 --> P4
  P4 --> P5[ML-P5 progressive start]
  F12{{ML-F12 lead-time spike}} --> P5
  P5 --> P6[ML-P6 full live]
  F13{{ML-F13 full-live checkpoint}} --> P6
```

## 8. Classic-first evaluation

### 8.1 Options

| ID | Option | Marker |
|---|---|---|
| ML-X1 | Classic-first with a parallel F3 evidence track: ML-P1 → ML-P2 alongside ML-T1 → ML-T2, joining at ML-P3. | [DECISION ADR-0015] |
| ML-X2 | F3-first offline pipeline before any game: prove ST1–ST4 offline, check exported .txt in an external player, build the game afterwards. | [PROPOSAL] evaluated, rejected |
| ML-X3 | Integrated auto-first: the game is built only around auto-prepared songs; classic songs serve only as test data. | [PROPOSAL] evaluated, rejected |
| ML-X4 | Strictly sequential: classic MVP first, F3 starts after it. | [PROPOSAL] evaluated, rejected |

### 8.2 Assessment (+ favourable · o neutral · − unfavourable)

| Criterion | Basis | ML-X1 | ML-X2 | ML-X3 | ML-X4 |
|---|---|---|---|---|---|
| Early product value | CEO-51, VIS-53 | + | − | − | + |
| Early proof of F3 feasibility | CEO-52, HKS-10 | + | + | + | − |
| BZ2 validated under controlled conditions | BZ-22 | + | − | o | + |
| Scoring baseline for SP-K6 | R-13, FLD-97/98 | + | − | o | + |
| Effort for solo owner + agents | CEO-56 | o (two tracks, R-16) | + | − | + |
| Lock-in / vision drift | VIS-33, VIS-36, VIS-50, CEO-55 | o (R-15 guard rails) | + | + | − |
| Product survives F3 failure | VIS-40, HKS-20, SP-F1 | + | − | − | + |

### 8.3 Recommendation

| ID | Statement | Marker |
|---|---|---|
| ML-X5 | Adopt ML-X1. It is the only option without a "−". It delivers product value independent of F3 maturity (SP-F1), validates BZ2 game quality under controlled conditions (BZ-22), produces the TL-K6/SP-K6 scoring baseline (R-13) and proves F3 feasibility in parallel (CEO-52). | [DECISION ADR-0015] |
| ML-X6 | Guard rails (ADR-0015 a–d): (a) F1 consumes an in-memory song model decoupled from the on-disk format, so ADR-0039 can keep classic .txt as the only on-disk import/export format; (b) ML-C3 L3:auto is required at ML-P3; (c) the ML-C3 L2:classic scoring baseline (TL-K6, SP-K6 reference) is a required ML-P1 output; (d) the ML-T1/T2 track is staffed from the start, not after ML-P2. | [DECISION ADR-0015] |

## 9. Required feasibility proofs

Every proof is run as a research/qa job under ADR-0013 (hypothesis, KPI, decision rule, timebox, fallback). [SOURCE ADR-0013]

| ID | Proof | Before (level / decision) | Evidence | Unblocks | Links | On failure | Marker |
|---|---|---|---|---|---|---|---|
| ML-F1 | NUC simulation profile reproduces the reference spec (N250; remaining values assumed) (cores, RAM, clock, iGPU or documented substitute). | ML-C19 L2; every L4 | ML-E4 sanity benchmark; assumption list | All reference-platform evidence | ADR-0009, ADR-0018 | Profile without iGPU, documented as more conservative/less faithful; optional calibration run | [PROPOSAL] |
| ML-F2 | Real-time microphone pitch detection is accurate enough with acceptable input latency, on the dev PC and in the profile while playback runs. | ML-C2 L2/L4; pitch-method ADR | ML-E2, ML-E4 | ML-C3 design; ML-P1 | FLD-93, KPI-01 | Next pitch-method candidate; coarser pitch classes in scoring [PROPOSAL] | [PROPOSAL] |
| ML-F3 | Linux audio playback + recording and controller input work stably inside a nested Gamescope session on the dev PC. | ML-C17 L1, ML-C18 L2; audio/platform stack ADR (development-roadmap.md DR-AD01) | ML-E1, ML-E2 | ML-P2 path | SYS-21/22, FLD-66/67 | ML-A9 (desktop mode on NUC) | [PROPOSAL] |
| ML-F4 | Classic corpus coverage: share of corpus .txt parsed/playable; variant catalogue. | ML-C5 L2; ML-C23 L2 screening | ML-E2 | Data-model ADR input (ADR-0039); curated subset | ADR-0012, ADR-0039, SP-C2/C3 | Restrict supported variants; flag the rest | [PROPOSAL] |
| ML-F5 | Scoring reproducibility baseline on classic data with repeatable vocal recordings (agent-made or synthetic). | ML-C3 L2:classic; SP-K6 baseline for ML-C15 L2 | ML-E2 | SP-K6 baseline; F1 side of OQ-07 (FLD-85) | OQ-07, R-13 (OQ-16 not required) | Scoring-rule redesign before any F3 scoring-fit claim | [PROPOSAL] |
| ML-F6 | Separation adequacy: accompaniment quality and stem fitness for ST2/ST3. | ML-C11 L2; ST1 selection ADR | ML-E2 (SP-K1 proxies, downstream SP-K2..K4) | ML-C12/C13 L2; ML-T2 | HKS-16, OQ-07, R-04, R-14 | ML-A2 | [PROPOSAL] |
| ML-F7 | Transcription scoring fitness. At ML-T2: proxies SP-K2/K3 ≥F. At ML-P3: SP-K6 ≥F against classic data. | ML-C12 L2 (proxies, ML-T2); SP-K6 confirmation at ML-C15 L2 (ML-P3); ST2 selection ADR | ML-E2 | ML-T2 (proxy part); ML-C15 L2, ML-P3 (SP-K6 part) | HKS-16, OQ-07, FLD-85, R-05, R-13 | ML-A4 | [PROPOSAL] |
| ML-F8 | Known-lyrics alignment feasibility across corpus languages. | ML-C13 L2; ST3-A selection ADR | ML-E2 (SP-K4 per language) | ML-T2 | HKS-16, OQ-07, R-06 | ML-A3 (line-level / lyrics-free) | [PROPOSAL] |
| ML-F9 | Lyrics recognition feasibility; only if OQ-13 requires recognition for BZ1. | ML-C14 L2 | ML-E2 (SP-K5 per language) | ML-P3/P4 scope | HKS-16, OQ-07, OQ-13, R-06, R-11 | ML-A3 | [PROPOSAL] |
| ML-F10 | Pipeline combination: mix vs stem input, sequential vs joint, note-informed alignment; summed resource profile. | ML-C15 L2; pipeline ADR; data-model ADR | ML-E2, ML-E4 (summed SP-K9) | ML-C15 L2; ML-P3 | HKS-17, ADR-0039 | Simplest sequential pipeline | [PROPOSAL] |
| ML-F11 | Offline budget fit: full pipeline time/RAM in the profile, standalone and alongside play; quality-vs-resource curves. | L4@MD2 of ML-C11..C16; decoupling ADR (C-12); performance-class decision | ML-E4, ML-E3 | ML-P4 | HKS-18, HKS-19, OQ-09, OQ-10, R-08 | Lighter variants (SP-A1.2) → ML-A6 → ML-A5 with longer background time | [PROPOSAL] |
| ML-F12 | Progressive lead-time spike: incremental processing stays ahead of playback in the profile under BZ-19. | Any MD3 investment beyond the spike; ML-P5 commitment | ML-E4 (SP-K10, achieved lead time) | ML-P5 | HKS-18, OQ-09, OQ-11, BZ-27, SP-P10, R-09 | ML-A5 or ML-A6 | [PROPOSAL] |
| ML-F13 | Full-live checkpoint, re-assessed only at maturity gates (no standing research). | ML-P6 commitment | ML-E4 | ML-P6 | HKS-20, OQ-11, SP-P11 | ML-A5/ML-A6 permanent | [DERIVED SP-P11, SP-R5] |
| ML-F14 | Vendor-independent local inference: CPU baseline; optional iGPU acceleration. | ML-C20 L2; runtime ADR | ML-E2, ML-E4 | ML-C11..C16 L4 | SYS-18..20, OQ-09 | CPU-only with lighter models | [PROPOSAL] |
| ML-F15 | Readiness semantics: defined states and fallback behaviour hold under failure injection. | ML-C9 L2; ML-C15 L3 | ML-E5, ML-E2 | ML-P3 | OQ-12, FLD-87 | Simplify to playable / not playable + reason | [PROPOSAL] |

## 10. Alternative development paths

| ID | Path | Switch criterion (evidence-based) | Product effect | Affected | Marker |
|---|---|---|---|---|---|
| ML-A1 | Classic-only product continuation | ML-T2 not reachable: ML-F6 or ML-F7 failed after the ADR-0013 redirect order is exhausted, or cto records a stop. The cto proposes the switch and the CEO decides, because it defers BZ1 (CEO-16). | Product grows on classic songs (SP-F1) plus library, i18n and platform work; first regular release per ML-V3; F3 limited to ML-F re-assessment at gates. | ML-P3..P6 deferred | [PROPOSAL] basis SP-F1, VIS-40 |
| ML-A2 | Stored or supplied instrumental | ML-F6: (a) quality model meets F only too slowly for MD3/MD4 → stored precomputed accompaniment only (SP-F4, MD2). (b) No candidate meets F → reduced-vocal mix (SP-F3) or user-supplied instrumental (SP-F2, outside the BZ1 share). | (a) none for ML-P3/P4; (b) BZ-10 unmet for affected songs. | ML-C11, ML-P5/P6 (a), TL-K1 (b) | [SOURCE ANA-26]; [DERIVED SP-F2..F4] |
| ML-A3 | User-provided lyrics / reduced lyrics | ML-F9 fails or OQ-13 excludes recognition → alignment of user-supplied or embedded lyrics only (SP-F6). ML-F8 fails → line-level or lyrics-free (SP-F7). | Counting per OQ-13; reduced display. | ML-C13, ML-C14, TL-K1 | [DERIVED SP-F6, SP-F7] |
| ML-A4 | Reduced scoring | ML-F7 fails at note level but pitch contour is usable → contour scoring (SP-F5). **Applied (partial) for auto-prepared songs by [ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)** as the reversible default (SR-DP03); confirm-or-revert trigger SP-K6.R on DS-REC-I (M4-C06). | Needs F1 acceptance as scoring mode (ML-C3): mode, labels and monotonicity check by WP-M4-06; credit with ML-C3 L3:auto (M4-C08). Auto songs are playable-reduced; TL-K1 reports the reduced share separately (metrics.md TL-K1 v2). | ML-C12, ML-C3 | [DERIVED SP-F5]; [DECISION ADR-0040] |
| ML-A5 | Offline-only with background preparation | ML-F12 negative, or ML-F13 negative at a gate. Temporary deferral of ML-P5/P6: cto. Adoption as permanent end state: cto proposes, CEO decides (CEO-16; this is the OQ-11 answer). | ML-P4 is the end state on the reference platform; BZ-12 limited for first-loaded songs; BZ-15 unmet. | ML-P5, ML-P6 | [DERIVED SP-F9]; [SOURCE HKS-20] |
| ML-A6 | Performance-class split | Live meets F only on a stronger class (e.g. dev-PC class) in ML-F11/F12. | Live modes only on the stronger class; reference platform precomputes. | ML-P5, ML-P6 | [DERIVED SP-F10]; [SOURCE SYS-23/24] |
| ML-A7 | Manual correction path | Song flagged reduced/failed. | Export .txt → external editor → re-import (SP-F8); song outside the BZ1 share. | ML-C15 | [DERIVED SP-F8]; [SOURCE ANA-37] |
| ML-A8 | Training/fine-tuning fallback | ADR-0011 trigger conditions all hold. | Effort/legal cost (R-12). | ML-C11..C14 | [SOURCE ADR-0011] |
| ML-A9 | Desktop mode on the reference platform | ML-F3 fails, or the ML-C17 owner check fails at a gate. | MVP runs in the Bazzite desktop session; Gamescope support follows later. | ML-C17, ML-P2 | [PROPOSAL] basis SYS-22, CEO-53 |

Return from an alternative: when the failed proof passes on re-assessment at a later gate. [PROPOSAL] basis SP-R6

## 11. Release mapping (language requirement)

Final release definition: development-roadmap.md §10; MVP = ML-P2 [DECISION ADR-0015]. [SOURCE CEO-14, CEO-16]

ML-V* are product content stages, not version numbers; releases between stages are normal (strategic-roadmap.md SR-R4, SR-R5). Rule: the first stage after the MVP is the first regular release and must include ML-C22 L5:en. ML-V2 = ML-P4 only if no earlier post-MVP stage is chosen; otherwise that earlier stage (minimum content ML-V3) is the first regular release and ML-P4 a later regular release. [DERIVED CEO-20]; release content [PROPOSAL]

| ID | Release | Milestone | Language | Rationale | Marker |
|---|---|---|---|---|---|
| ML-V1 | MVP | ML-P2 | German UI; i18n in place (ML-C22 L5[P2]:de) | First release with real user value on the reference platform, independent of F3 (ML-X5); validates BZ2 game quality | [PROPOSAL] basis CEO-20, ADR-0002 |
| ML-V2 | First regular release (if no earlier post-MVP stage is chosen) | ML-P4 | German + English (ML-C22 L5[P4]:en) | First release that delivers BZ1 on the reference platform and BZ2 under concurrent model processing | [PROPOSAL] basis CEO-20 |
| ML-V3 | First regular release (alternative) | ML-P2 + ML-C22 L5:en + ML-C8 L5 | German + English | Used when ML-A1 applies, or when this stage is chosen between ML-P2 and ML-P4 (cto proposes, CEO decides). L5 credits evidenced under the ML-P2 load condition (LC-1; LC-U for library KPIs); checklist metrics.md AC-V3 | [PROPOSAL] |
| ML-V4 | Later releases | ML-P5, ML-P6 | de + en | Live steps; long-term | [PROPOSAL] |

ML-P1 and ML-P3 are internal milestones, not releases. English localisation (ML-C22:en) is independent of F3. [PROPOSAL]

## 12. Registers and maintenance

| Item | Reference |
|---|---|
| New open questions | OQ-16 (independent vocal performances) |
| New risks | R-15 classic lock-in, R-16 track capacity contention, R-17 level inflation, R-18 late discovery of non-simulatable issues |
| Decisions | ADR-0014 (maturity model), ADR-0015 (classic-first path) |
| Related | OQ-07, OQ-09..OQ-13, R-04..R-14 (docs/registers/) |

| ID | Rule | Marker |
|---|---|---|
| ML-90 | Update this document when a level is credited or lost (§4 "Current level", §7.1 "State"), when a feasibility proof (§9) concludes, when an alternative path (§10) is switched, or when metrics.md changes a threshold that affects a credited level (ML-R3). Owner: cto. | [PROPOSAL] basis TL-11, SP-90 |
| ML-91 | Changes to milestone cuts or required levels follow catchball SP-91. CEO approval is needed only for changes to release roles (§11) or to product-quality acceptance (OQ-10). | [PROPOSAL] basis CEO-16, SP-91 |
