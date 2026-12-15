---
id: hoshin-song-processing
title: Level-2 Hoshin X-matrix – automatic song preparation (F3)
status: approved
version: 0.4
date: 2026-11-30
depends_on: [src-00, src-02, src-04, src-05, src-06, hoshin-top-level, ADR-0004, ADR-0005, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013]
traces: [HKS-04, HKS-13, HKS-14, HKS-16..30, CEO-10, C-10, FLD-45..58, FLD-84..91, FLD-96..98, BZ-08..19, BZ-27, ANA-19..27, ANA-38, ANA-83]
prefix: SP-
---

# Level-2 X-matrix: automatic song preparation

Legend for all correlation tables: ● strong · ○ medium · △ weak · blank none (TL-07). Strand short form ST1..ST5 = SP-ST1..SP-ST5.

## 1. Mandate, direction, scope

| ID | Statement | Marker |
|---|---|---|
| SP-01 | Mandate: enable automatic extraction, from a suitable music source, of the information and audio accompaniment necessary for a playable karaoke experience. | [SOURCE HKS-23] |
| SP-02 | Long-term direction: from precomputed automatic processing to the most immediate possible local processing during play. | [SOURCE HKS-24, FLD-52..54] |
| SP-03 | Assigned to both BZ: enables automatic playability of own songs (BZ1) and must meet synchronicity and local processing on compact hardware (BZ2). | [SOURCE HKS-27..29] |
| SP-04 | Not a detached AI research project; results count only by their use for scoring and display. | [SOURCE HKS-30, FLD-97, CEO-01] |
| SP-05 | No choice of concrete models, languages, libraries, frameworks in this document. | [SOURCE CEO-10, ANA-111/112] |
| SP-06 | Reuse-first: prefer existing pretrained/off-the-shelf components; own training/fine-tuning only as triggered fallback. | [DECISION ADR-0011] |
| SP-07 | Offline and live are one matrix (strand ST5), not separate matrices. | [SOURCE HKS-40/41, FLD-55/56] |
| SP-08 | Stored and live instrumental, precomputed and live song description are alternative paths at different processing times, not cumulative mandatory functions. | [SOURCE ANA-26/27] |

### 1.1 Scope delimitation

| Field | Owns | Explicitly owned here, not by F3 | Marker |
|---|---|---|---|
| F3 | Information and accompaniment derived from audio: accompaniment, reference pitch/notes, rhythm/timing, lyrics + sync, song data assembly, quality flags; processing mode (offline → live). | — | [SOURCE FLD-41, FLD-45..54, FLD-27] |
| F1 | How the game uses this information: scoring formula, presentation, lyrics display, user guidance, correction UX inside the game flow. | Scoring quality (FLD-26) | [SOURCE FLD-24..26] |
| F2 | Sources, import, library, selection; supplies source audio and optional side inputs (classic .txt, lyrics text, user instrumental). | Source availability (FLD-39/40) | [SOURCE FLD-29..40] |
| F4 | Platforms, hardware classes, inference runtime capability, audio I/O, resource budget. | Runtime/toolchain choice (FLD-70..72) | [SOURCE FLD-61..72] |

### 1.2 Interfaces

| ID | Interface | F3 provides | F3 needs | Open | Marker |
|---|---|---|---|---|---|
| SP-I1 | F1↔F3 (scoring) | Song data: notes (pitch, onset, duration), syllables + timing, tempo grid, per-segment confidence. | Required reference accuracy and data granularity for scoring/display; recorded performances for SP-K6. | OQ-07 | [SOURCE FLD-84/85, FLD-96..98] |
| SP-I2 | F2↔F3 (processing) | Readiness state per song (not prepared / preparing / playable with flags / fallback / failed); progress. | Source audio; optional classic .txt, lyrics text, user instrumental; trigger for background preparation. | OQ-12 | [SOURCE FLD-86/87] |
| SP-I3 | F3↔F4 (inference) | Resource profile per method (RAM, compute, time per audio minute, real-time factor). | Budget per performance class; runtime capability (CPU, iGPU, optional acceleration); NUC simulation profile. | OQ-09 | [SOURCE FLD-90/91, SYS-19/20/23/24, ADR-0009] |

Interface contracts: development-roadmap.md §2 (DR-IF*); only content is fixed here. [DERIVED CEO-55]

## 2. Strands and uniform maturity ladder

Strand cut per CEO-10 (resolves C-10). [SOURCE CEO-10, C-10]

| ID | Strand | Sub-problems | Marker |
|---|---|---|---|
| SP-ST1 | Vocal separation & instrumental generation | Lead-vocal stem, accompaniment | [SOURCE CEO-10, FLD-47, HKS-13] |
| SP-ST2 | Musical transcription | Pitch/melody, note segmentation, rhythm/tempo/beat | [SOURCE CEO-10, FLD-48/49] |
| SP-ST3 | Lyrics recognition & synchronisation | Variant ST3-A: alignment of known lyrics; variant ST3-R: recognition from audio | [SOURCE CEO-10, FLD-50] |
| SP-ST4 | Integration into playable song data | Song data model, classic .txt export, confidence/quality flags, manual-correction fallback, scoring fit | [SOURCE CEO-10, FLD-51, ANA-22] |
| SP-ST5 | Transition offline → live | Precomputed, partial live with lead time, full live | [SOURCE CEO-10, HKS-14, FLD-52..54] |

### 2.1 Maturity ladder sketch [PROPOSAL; not normative: levels defined in maturity-levels.md §2 (ADR-0014), sketch translated in maturity-levels.md §3]

Ladder for ST1, ST2, ST3-A, ST3-R (uniform):

| Level | Meaning |
|---|---|
| L0 | Not automated; fallback in use (SP-F*). |
| L1 | Candidate method runs offline on dev PC; SP-K metrics measured on reference subset. |
| L2 | Fit for purpose offline on dev PC: meets SP-K thresholds (metrics.md), incl. downstream/scoring fit. |
| L3 | L2 within reference-platform budget (NUC simulation profile) as background/advance job. |
| L4 | Incremental: processes segments ahead of playback with lead time, under BZ-19 concurrency. |
| L5 | Live over the whole song on the reference platform. |

Ladder ST4: L0 classic .txt import and play · L1 automatic outputs assembled to song data + classic .txt export (spot-checked) · L2 confidence flags, readiness state, fallback chain, scoring fit validated · L3 auto-playable share measured on representative stock within reference budget, no manual intervention · L4 segment-wise song data for progressive play · L5 streamed song data for full live.

Ladder ST5: L0 on-demand precompute (user waits for full processing) · L1 background/batch preparation after import + caching · L2 partial live: play starts after lead time while processing runs ahead [HYPOTHESIS ~5 s, BZ-27, C-13] · L3 full live on reference platform (BZ-15); performance-class split allowed (SYS-23/24).

## 3. ST1 – Vocal separation & instrumental generation

| Item | Content | Marker |
|---|---|---|
| SP-G1.1 | Provide karaoke accompaniment for any suitable song without a separately supplied instrumental. | [SOURCE BZ-10, ANA-19/20] |
| SP-G1.2 | Provide a lead-vocal stem good enough to drive ST2 and ST3. | [DERIVED FLD-58, HKS-13] |
| SP-G1.3 | Move from stored precomputed accompaniment towards live generation where hardware allows; stored file dispensable on success. | [SOURCE ANA-23, ANA-26, ANA-50/55] |
| Path | (sketch notation, see maturity-levels.md §3) L1 evaluate candidates → L2 select per quality → L3 lighter variant/optimisation for reference budget → L4 chunked processing → L5 live. | [PROPOSAL] |
| SP-A1.1 | Pretrained general-purpose source-separation model (quality-oriented). | [PROPOSAL] |
| SP-A1.2 | Lighter / low-latency separation model variant (speed-oriented; trades quality). | [PROPOSAL] |
| SP-A1.3 | Classical signal-processing vocal reduction (e.g. stereo-centre/spectral masking) as low-resource fallback. | [PROPOSAL] |
| SP-A1.4 | User-supplied instrumental via F2 (no separation). | [PROPOSAL] |
| SP-A1.5 | Own training/fine-tuning (only per ADR-0011 trigger). | [DECISION ADR-0011] |
| Depends on | F2 source audio (SP-I2); F4 budget (SP-I3). Feeds ST2, ST3 (vocal stem), ST4 (accompaniment). | [DERIVED] |
| Serves BZ | BZ-10 (no separate instrumental), BZ-14 (synchronous instrumental), BZ-15 (live generation). | [DERIVED] |
| Goal trace | SP-G1.1 → SP-S1 / SP-P2 / SP-K1, SP-K7 · SP-G1.2 → SP-S1, SP-S2 / SP-P2 / SP-K2..K5 (downstream) · SP-G1.3 → SP-S3, SP-S4 / SP-P9, SP-P10 / SP-K9, SP-K10 | [DERIVED] |
| KPIs | SP-K1; downstream SP-K2..K5; SP-K8/K9/K10. | |
| Risks | R-04, R-08, R-09, R-02, R-14 | |
| Fallbacks | SP-F2, SP-F3, SP-F4, SP-F1 | |

## 4. ST2 – Musical transcription

| Item | Content | Marker |
|---|---|---|
| SP-G2.1 | Derive reference pitch per note usable for pitch scoring. | [SOURCE ANA-21, ANA-43, FLD-48] |
| SP-G2.2 | Derive note segmentation and timing on a tempo/beat grid usable for display and timing scoring. | [SOURCE FLD-49, ANA-42] |
| SP-G2.3 | Optimise for scoring fitness (SP-K6), not isolated transcription metrics. | [SOURCE FLD-97] |
| Scope start | Single lead voice; duets, backing vocals, rap/freestyle sections later. | [PROPOSAL] basis CEO-53 |
| Path | (sketch notation, see maturity-levels.md §3) L1 frame-level pitch contour on vocal stem → L2 note events + tempo/beat grid, quantised, scoring fit validated → L3 reference budget → L4/L5 incremental/live. | [PROPOSAL] |
| SP-A2.1 | Pretrained monophonic pitch estimator on the vocal stem + segmentation heuristics. | [PROPOSAL] |
| SP-A2.2 | Pretrained end-to-end vocal-to-note transcription model. | [PROPOSAL] |
| SP-A2.3 | Classical signal-processing pitch estimation + rule-based segmentation (low resource). | [PROPOSAL] |
| SP-A2.4 | Beat/tempo tracking on the mix (pretrained or classical) providing the note grid. | [PROPOSAL] |
| SP-A2.5 | Use existing classic .txt as reference where available (no transcription). | [PROPOSAL] basis ANA-37, VIS-36 |
| SP-A2.6 | Own training/fine-tuning (ADR-0011 trigger only). | [DECISION ADR-0011] |
| Depends on | ST1 vocal stem (strong); F1 scoring requirements (SP-I1, OQ-07). Feeds ST3 (note onsets aid syllable placement), ST4. | [DERIVED] |
| Serves BZ | BZ-10 (no manual .txt), BZ-16 (pitch/timing vs reference). | [DERIVED] |
| Goal trace | SP-G2.1 → SP-S2 / SP-P3 / SP-K2, SP-K6 · SP-G2.2 → SP-S1, SP-S2 / SP-P3 / SP-K3, SP-K6 · SP-G2.3 → SP-S2 / SP-P7 / SP-K6 | [DERIVED] |
| KPIs | SP-K2, SP-K3, SP-K6; SP-K8..K10. | |
| Risks | R-05, R-07, R-08, R-02 | |
| Fallbacks | SP-F1, SP-F5, SP-F8 | |

## 5. ST3 – Lyrics recognition & synchronisation

| Item | Content | Marker |
|---|---|---|
| SP-G3.1 | Synchronise known lyrics to the vocal at syllable/word level for display (ST3-A). | [SOURCE FLD-50] |
| SP-G3.2 | Recognise lyrics from audio when none are available (ST3-R). | [SOURCE VIS-17, FLD-50] |
| SP-G3.3 | Per-segment confidence so uncertain lyrics degrade gracefully (line-level sync, lyrics-free). | [PROPOSAL] |
| Sequencing | ST3-A first (lower risk, uses corpus .txt and user lyrics); ST3-R after ST3-A baseline. Whether user-supplied lyrics count as manual intervention under BZ-11 and whether any external lyrics acquisition is in scope: OQ-13 (CEO). | [PROPOSAL]; [OPEN] OQ-13 |
| Language | Lyrics are content, not UI (ADR-0002); language coverage of a method is a selection criterion; prioritise languages by corpus share. | [DERIVED ADR-0002]; priority [PROPOSAL] |
| SP-A3.1 | Forced alignment of known lyrics (classic .txt, user text, lyrics embedded in audio-file metadata) against the vocal stem. | [PROPOSAL] |
| SP-A3.2 | General-purpose speech/singing recognition on the vocal stem with word timestamps. | [PROPOSAL] |
| SP-A3.3 | Hybrid: recognition to verify/locate, alignment to place known text. | [PROPOSAL] |
| SP-A3.4 | Syllabification + mapping of syllables to ST2 note events. | [PROPOSAL] |
| SP-A3.5 | Own training/fine-tuning (ADR-0011 trigger only). | [DECISION ADR-0011] |
| Depends on | ST1 vocal stem (strong); ST2 note onsets (medium); F2 optional lyrics input (SP-I2). Feeds ST4. | [DERIVED] |
| Serves BZ | BZ-09/10 (audio file suffices, no manual .txt), BZ-14 (synchronous vocal display). | [DERIVED] |
| Goal trace | SP-G3.1 → SP-S1 / SP-P4 / SP-K4 · SP-G3.2 → SP-S1 / SP-P5 / SP-K5 · SP-G3.3 → SP-S1 / SP-P6, SP-P8 / SP-K7 | [DERIVED] |
| KPIs | SP-K4 (ST3-A), SP-K5 (ST3-R); SP-K8..K10. | |
| Risks | R-06, R-11, R-07 | |
| Fallbacks | SP-F6, SP-F7, SP-F1 | |

## 6. ST4 – Integration into playable song data

| Item | Content | Marker |
|---|---|---|
| SP-G4.1 | Assemble ST1–ST3 outputs into song data that F1 can play and score. | [SOURCE ANA-22, FLD-51] |
| SP-G4.2 | Export classic UltraStar .txt as starting point and interop path without locking the internal representation. | [SOURCE ANA-22, ANA-38, ANA-83, ANA-115, VIS-36] |
| SP-G4.3 | Confidence/quality flags, readiness state, fallback chain and minimal manual correction. | [DERIVED FLD-87, BZ-11, VIS-10] |
| Data model | Classic .txt as native representation vs own representation with .txt import/export: [DECISION ADR-0039]: own in-memory model, classic .txt only as import/export (development-roadmap.md DR-AD07). Same representation for all operating modes not presumed (ANA-113). | [DECISION ADR-0039] |
| Path | (sketch notation, see maturity-levels.md §3) L0 classic play → L1 assembly + export → L2 flags + fallback + scoring fit → L3 auto-playable share in budget → L4/L5 segment-wise/streamed. | [PROPOSAL] |
| SP-A4.1 | Classic .txt as native model, extended only where needed. | [PROPOSAL] |
| SP-A4.2 | Own internal model; classic .txt import/export as compatibility layer. | [PROPOSAL] |
| SP-A4.3 | Correction: minimal in-game adjustments (global offset, tempo/gap) by F1. Counts as manual intervention: song is outside the BZ1 share, like SP-F2/SP-F8; counting rule: metrics.md KPI-G20..G22 (ADR-0017); lyrics part OQ-13. | [PROPOSAL]; counting [DECISION ADR-0017] |
| SP-A4.4 | Correction: export to classic .txt, edit in existing external editors, re-import. | [PROPOSAL] basis ANA-37 |
| SP-A4.5 | Confidence aggregation: per-segment flags from ST1–ST3 → song readiness verdict (playable / playable-reduced / fallback). | [PROPOSAL] |
| Depends on | ST1, ST2, ST3 (strong); SP-I1 (F1 data needs), SP-I2 (readiness). Feeds F1, ST5. | [DERIVED] |
| Serves BZ | BZ-10, BZ-11 (auto-playable share), BZ-16 (scoring-fit data). | [DERIVED] |
| Goal trace | SP-G4.1 → SP-S1, SP-S2 / SP-P6 / SP-K6, SP-K7 · SP-G4.2 → SP-S1 / SP-P6 / SP-K7 · SP-G4.3 → SP-S1 / SP-P6, SP-P8 / SP-K7 | [DERIVED] |
| KPIs | SP-K6, SP-K7. | |
| Risks | R-05, R-10, R-13 | |
| Fallbacks | SP-F1, SP-F5, SP-F8 | |

## 7. ST5 – Transition offline → live

| Item | Content | Marker |
|---|---|---|
| SP-G5.1 | Precompute reliably in background/advance on the reference platform. | [SOURCE SYS-24, BZ-22, BZ-29] |
| SP-G5.2 | Reduce first-load time to first singable line via progressive processing with lead time. | [SOURCE BZ-12, BZ-28, ANA-23]; lead time [HYPOTHESIS BZ-27] |
| SP-G5.3 | Generate required data during play over the whole song on the reference platform; keep a valid product path if not achieved. | [SOURCE BZ-15, FLD-54, HKS-20] |
| Order | Offline first; live steps only after offline L2 evidence. Decoupling of preparation and playback stays non-binding until feasibility evidence (C-12). | [DERIVED BZ-22, BZ-29, CEO-53, C-12] |
| SP-A5.1 | Precompute on import (batch/background) + cache results. | [PROPOSAL] |
| SP-A5.2 | Progressive/chunked processing running ahead of playback by a lead time. | [PROPOSAL] |
| SP-A5.3 | Full streaming processing. | [PROPOSAL] |
| SP-A5.4 | Performance-class split: weak hardware precomputes, stronger hardware enables live. | [SOURCE SYS-23/24] example |
| Depends on | ST1–ST4 at L3 (for L1/L2 of ST5) and incremental capability (L4); F4 budget and BZ-19 concurrency (SP-I3). | [DERIVED] |
| Serves BZ | BZ-12 (first-load time), BZ-15 (data during play), BZ-19 (concurrency). | [DERIVED] |
| Goal trace | SP-G5.1 → SP-S3 / SP-P9 / SP-K8, SP-K9 · SP-G5.2 → SP-S4 / SP-P10 / SP-K8, SP-K10 · SP-G5.3 → SP-S4 / SP-P11 / SP-K10 | [DERIVED] |
| KPIs | SP-K8, SP-K9, SP-K10. | |
| Risks | R-08, R-09 | |
| Fallbacks | SP-F9, SP-F10, SP-F4 | |

### 7.1 Cross-strand dependencies

| From → To | Strength | Nature | Marker |
|---|---|---|---|
| ST1 → ST2 | ● | Vocal stem quality bounds pitch/note accuracy. | [DERIVED FLD-58] |
| ST1 → ST3 | ● | Vocal stem quality bounds alignment/recognition. | [DERIVED FLD-58] |
| ST2 → ST3 | ○ | Note onsets anchor syllables (SP-A3.4). | [PROPOSAL] |
| ST2, ST3 → ST4 | ● | Content of song data. | [DERIVED] |
| ST1 → ST4 | ○ | Accompaniment reference in song data. | [DERIVED] |
| ST1–ST4 → ST5 | ● | Live requires incremental capability of every strand. | [DERIVED HKS-41] |
| F4 → all | ● | Budget per performance class (SP-I3). | [SOURCE FLD-81] |
| F1 ↔ ST2/ST4 | ● | Scoring requirements vs deliverable accuracy (SP-I1). | [SOURCE FLD-96..98] |

## 8. Success criteria (K quadrant)

Numeric targets, tolerances, sample sizes, reference conditions: `docs/strategy/metrics.md` (SSOT). Type: F = proof of technical feasibility, Q = proof of sufficient product quality (CEO-12). Type = primary use; thresholds per ML-04, maturity-levels.md.

| ID | KPI | Qualitative criterion | Measurement idea | Type | Feeds | Marker |
|---|---|---|---|---|---|---|
| SP-K1 | Accompaniment quality | Lead vocal inaudible enough to sing over; artefacts not disturbing. | Corpus has no stems: stratified listening sample rated by owner at gate (bundled); reference-free proxy metrics; objective separation metrics on a licence-checked multitrack eval set (eval-only, third-party checklist). | F+Q | TL-K1 | [PROPOSAL] |
| SP-K2 | Pitch accuracy | Detected note pitch matches reference within tolerance; octave errors reported separately. | Share of voiced reference-note time with pitch match vs curated .txt (held-out split). | F | TL-K4 | [PROPOSAL] |
| SP-K3 | Note timing accuracy | Onsets/durations and tempo grid match reference within tolerance. | Note-level onset/offset match rate vs .txt; BPM/GAP consistency. | F | TL-K3 | [PROPOSAL] |
| SP-K4 | Lyrics alignment accuracy (ST3-A) | Syllables/words appear in time for singing. | Share of syllable/word onsets within tolerance of .txt timing; line-level rate. | F+Q | TL-K3 | [PROPOSAL] |
| SP-K5 | Lyrics recognition accuracy (ST3-R) | Recognised text readable and singable. | Word/character error rate vs .txt lyrics, per language. | F | TL-K1 | [PROPOSAL] |
| SP-K6 | Scoring fit | Same performance scores comparably on auto vs classic song data. | Score difference/rank agreement for independent recorded performances (not derived from the song's own audio) scored on auto vs classic data. Replaying the separated original vocal is circular against auto data (transcribed from the same stem); use it only against classic data or as a sanity lower bound. Requires F1 scoring (SP-I1, R-13). | Q | TL-K3/K4, TL-K1 | [PROPOSAL] |
| SP-K7 | Auto-playable share + confidence calibration | Songs flagged playable are actually playable; failures are flagged, not hidden. | Share reaching readiness "playable" without manual intervention (variants per OQ-13); false-ready rate via SP-K6/spot checks. | Q | TL-K1 | [PROPOSAL] |
| SP-K8 | Processing time | Preparation time acceptable for first-load and background use. | Wall-clock per song and per audio minute in NUC simulation profile; contribution to first-line time. | F+Q | TL-K2 | [PROPOSAL] |
| SP-K9 | Resource demand | Fits reference budget alone and with game running. | Peak RAM, CPU/iGPU load, stored-artefact size in NUC simulation profile, standalone and under BZ-19 concurrency. | F | TL-K8 | [PROPOSAL] |
| SP-K10 | Live headroom (ST5) | Processing stays ahead of playback; no processing-induced dropouts. | Real-time factor, achieved lead time, dropouts attributable to processing under BZ-19 concurrency. | F+Q | TL-K5, TL-K2 | [PROPOSAL] |

Coverage of HKS-26 success evidence: auto-playable share → SP-K7; quality of scoring data → SP-K2..K6; processing time → SP-K8; resource demand → SP-K9; reference-hardware suitability → SP-K8..K10 in NUC simulation. [DERIVED HKS-26]

## 9. Fallback catalogue

| ID | Fallback | Strand | Product effect | Marker |
|---|---|---|---|---|
| SP-F1 | Classic songs (.txt + audio) played without AI; always available. | all | Playable product independent of AI maturity. | [DERIVED CEO-05, VIS-36, BZ-22] |
| SP-F2 | User-supplied instrumental. | ST1 | Manual input; outside BZ1 share. | [PROPOSAL] |
| SP-F3 | Original mix with signal-processing vocal reduction or original vocal at reduced level. | ST1 | Lower accompaniment quality. | [PROPOSAL] |
| SP-F4 | Stored precomputed instrumental instead of live separation. | ST1/ST5 | Storage cost; no live need. | [SOURCE ANA-26] |
| SP-F5 | Reduced scoring from pitch contour only (no note segmentation). | ST2/ST4 | Needs F1 acceptance as scoring mode. | [PROPOSAL] |
| SP-F6 | User-supplied plain lyrics + forced alignment. | ST3 | Counts per OQ-13. | [PROPOSAL] |
| SP-F7 | Line-level sync or lyrics-free singing (melody only). | ST3 | Reduced display. | [PROPOSAL] |
| SP-F8 | Export classic .txt, correct in external editor, re-import. | ST4 | Manual; outside BZ1 share. | [PROPOSAL] basis ANA-37 |
| SP-F9 | Offline-only product (precompute; no live). | ST5 | BZ1 first-load time limited; BZ-15 unmet. | [DERIVED HKS-20] |
| SP-F10 | Live only on stronger performance class; reference platform precomputes. | ST5 | Platform-dependent capability. | [SOURCE SYS-23/24] |
| SP-F11 | Own training/fine-tuning when a threshold is missed and no candidate meets it. | ST1–ST3 | Effort/legal cost (R-12). | [DECISION ADR-0011] |

## 10. X-matrix of the sub-strategy

### 10.1 (S) Sub-breakthrough objectives

| ID | Objective | Marker |
|---|---|---|
| SP-S1 | Automatic offline preparation: a suitable audio file becomes playable song data (accompaniment, notes, lyrics, timing) without manual intervention for a measured share of representative songs, with defined fallbacks. | [DERIVED HKS-23, HKS-28, BZ-09..11] |
| SP-S2 | Scoring-fit reference data: automatically generated song data supports fair, reproducible scoring comparable to classic song data. | [DERIVED HKS-26, FLD-97, BZ-16, BZ-18] |
| SP-S3 | Local preparation within the reference-platform budget, alone and alongside the running game. | [DERIVED HKS-29, BZ-19, SYS-15, ADR-0009] |
| SP-S4 | Progressive transition to live: data generated during play with lead time, towards full live; valid product path if full live fails. | [DERIVED HKS-24, BZ-12, BZ-15, BZ-27, HKS-20] |

### 10.2 (M) Maturity objectives (placeholders)

Specified in maturity-levels.md §7. Intent lines below use the §2.1 sketch notation; the binding ML requirements are in maturity-levels.md §7.4. Not forced linear (CEO-11).

| ID | Intent (strand levels) | Refines | Specified by |
|---|---|---|---|
| SP-M1 | (sketch notation, see maturity-levels.md §3) Measured baseline: evaluation harness live; ST1, ST2, ST3-A ≥ L1; ST4 = L0. | TL-M2 | ML-T1 |
| SP-M2 | (sketch notation, see maturity-levels.md §3) Offline feasibility proven: ST1, ST2, ST3-A ≥ L2; ST3-R ≥ L1; ST4 ≥ L1. | TL-M2 | ML-T2 |
| SP-M3 | (sketch notation, see maturity-levels.md §3) Auto-playable offline: ST4 ≥ L2; ST5 ≥ L0; ST3-R ≥ L2 if OQ-13 requires recognition for BZ1. | TL-M3 | ML-P3 |
| SP-M4 | (sketch notation, see maturity-levels.md §3) Offline within reference budget: ST1, ST2, ST3-A ≥ L3; ST3-R ≥ L3 only if OQ-13 requires recognition; ST4 ≥ L3; ST5 ≥ L1. | TL-M3, TL-M4 | ML-P4 |
| SP-M5 | (sketch notation, see maturity-levels.md §3) Partial live: ST1, ST2, ST3-A, ST4 ≥ L4; ST3-R ≥ L4 only if OQ-13 requires recognition; ST5 ≥ L2. | TL-M5 | ML-P5 |
| SP-M6 | (sketch notation, see maturity-levels.md §3) Full live: ST1, ST2, ST3-A, ST4 = L5; ST3-R = L5 only if OQ-13 requires recognition; ST5 = L3. | TL-M6 | ML-P6 |

### 10.3 (P) Measures / initiatives

Every SP-P names the product capability served (ADR-0013). All [PROPOSAL].

| ID | Measure | Strand | Serves (TL-P / BZ criterion) |
|---|---|---|---|
| SP-P1 | Corpus ground truth and evaluation harness: .txt+audio → reference annotations, curated reference subset with dev/held-out split, metric suite SP-K2..K7, aggregated reports (§11). | all | TL-P6, TL-P4; measurability of BZ-11, BZ-16 |
| SP-P2 | Separation candidate evaluation and selection per performance class. | ST1 | TL-P4; BZ-10 (no separate instrumental) |
| SP-P3 | Pitch and note transcription incl. tempo/beat grid and quantisation. | ST2 | TL-P4, TL-P2; BZ-10 (no manual .txt), BZ-16 |
| SP-P4 | Known-lyrics alignment (ST3-A). | ST3 | TL-P4, TL-P1 (lyrics display); BZ-09/10 |
| SP-P5 | Lyrics recognition from audio (ST3-R); starts after SP-P4 baseline; scope per OQ-13. | ST3 | TL-P4; BZ-09 (audio file suffices) |
| SP-P6 | Song data assembly, classic .txt export, confidence flags, readiness verdict. | ST4 | TL-P4, TL-P3, TL-P1; BZ-10/11 |
| SP-P7 | Scoring-fit validation loop with F1 (SP-K6). | ST4×F1 | TL-P2; BZ-16, BZ-18 |
| SP-P8 | Fallback chain and minimal manual correction path. | ST4 | TL-P3, TL-P1; BZ-11 |
| SP-P9 | Reference-platform profiling and background preparation in NUC simulation profile. | ST5, all | TL-P5, TL-P3; BZ-12, BZ-19 |
| SP-P10 | Progressive processing with lead time (partial live): feasibility spike, then implementation; tests BZ-27 hypothesis. | ST5 | TL-P4, TL-P5; BZ-12, BZ-15 |
| SP-P11 | Full-live feasibility checkpoint: re-assessment only at maturity gates, no standing research. | ST5 | TL-P4; BZ-15 |
| SP-P12 | Triggered training/fine-tuning fallback (dormant until ADR-0011 trigger). | ST1–ST3 | TL-P4; strand KPI that missed its threshold |

### 10.4 (K) KPIs: SP-K1..SP-K10 (§8). (R) Roles: TL-R0..TL-R6 (hoshin-top-level §5).

### 10.5 Correlation S × M

| | SP-M1 | SP-M2 | SP-M3 | SP-M4 | SP-M5 | SP-M6 |
|---|---|---|---|---|---|---|
| SP-S1 | ○ | ● | ● | ○ | △ | △ |
| SP-S2 | ○ | ○ | ● | ○ | ○ | ○ |
| SP-S3 | △ | △ | ○ | ● | ● | ● |
| SP-S4 | | | △ | ○ | ● | ● |

### 10.6 Correlation M × P

| | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | P10 | P11 | P12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP-M1 | ● | ○ | ○ | ○ | △ | △ | | | △ | | | |
| SP-M2 | ○ | ● | ● | ● | ○ | ○ | ○ | | △ | | | △ |
| SP-M3 | ○ | ○ | ○ | ○ | ○ | ● | ● | ● | △ | | | △ |
| SP-M4 | ○ | ○ | ○ | ○ | ○ | ○ | △ | ○ | ● | △ | | △ |
| SP-M5 | △ | ○ | ○ | ○ | △ | ○ | ○ | ○ | ● | ● | △ | |
| SP-M6 | △ | ○ | ○ | ○ | ○ | ○ | ○ | △ | ● | ○ | ● | |

(Pn = SP-Pn)

### 10.7 Correlation P × K

| | K1 | K2 | K3 | K4 | K5 | K6 | K7 | K8 | K9 | K10 |
|---|---|---|---|---|---|---|---|---|---|---|
| SP-P1 | △ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | △ |
| SP-P2 | ● | ○ | ○ | ○ | ○ | △ | ○ | ○ | ○ | ○ |
| SP-P3 | | ● | ● | | | ● | ● | ○ | ○ | △ |
| SP-P4 | | | | ● | | | ○ | △ | △ | |
| SP-P5 | | | | | ● | | ○ | ○ | ○ | |
| SP-P6 | | | △ | | | ○ | ● | △ | | |
| SP-P7 | | ○ | ○ | | | ● | ○ | | | |
| SP-P8 | | | | | | △ | ● | | | |
| SP-P9 | | | | | | | | ● | ● | ○ |
| SP-P10 | | | | | | | | ● | ○ | ● |
| SP-P11 | | | | | | | | | ○ | ● |
| SP-P12 | ○ | ○ | ○ | ○ | ○ | | | | △ | |

(Kn = SP-Kn; SP-P1 is an enabler: ○ = makes the KPI measurable.)

### 10.8 Correlation K × S

| | SP-S1 | SP-S2 | SP-S3 | SP-S4 |
|---|---|---|---|---|
| SP-K1 | ● | △ | | △ |
| SP-K2 | ● | ● | | △ |
| SP-K3 | ● | ● | | △ |
| SP-K4 | ● | ○ | | △ |
| SP-K5 | ● | △ | | |
| SP-K6 | ○ | ● | | |
| SP-K7 | ● | ○ | | |
| SP-K8 | ○ | | ● | ● |
| SP-K9 | △ | | ● | ● |
| SP-K10 | | | ○ | ● |

### 10.9 Correlation P × R [PROPOSAL]

| | CEO | cto | engineer | reviewer | researcher | writer | qa |
|---|---|---|---|---|---|---|---|
| SP-P1 | △ | △ | ● | ○ | ○ | △ | ○ |
| SP-P2 | △ | △ | ○ | ○ | ● | | ○ |
| SP-P3 | | △ | ○ | ○ | ● | | ○ |
| SP-P4 | | △ | ○ | ○ | ● | | ○ |
| SP-P5 | △ | △ | ○ | ○ | ● | | ○ |
| SP-P6 | | ○ | ● | ○ | | △ | ○ |
| SP-P7 | △ | △ | ○ | ○ | ○ | | ● |
| SP-P8 | △ | ○ | ● | ○ | | | ○ |
| SP-P9 | △ | △ | ● | ○ | △ | | ○ |
| SP-P10 | | ○ | ○ | ○ | ● | | ○ |
| SP-P11 | | ● | | | ○ | | ○ |
| SP-P12 | △ | ● | ○ | ○ | ○ | | |

CEO △: SP-P2 listening acceptance, licence escalation; SP-P5 OQ-13; SP-P7 perceived fairness at gate; SP-P8 fallback UX at gate; SP-P9 NUC calibration/acceptance (ADR-0009); SP-P12 copyright and distribution rights if needed (R-12, GOV-DR4).

### 10.10 SP-S ↔ BZ

| | BZ1 | BZ2 |
|---|---|---|
| SP-S1 | ● | ○ |
| SP-S2 | ○ | ● |
| SP-S3 | ○ | ● |
| SP-S4 | ● | ● |

Basis: SP-S1 = BZ-09..11; SP-S2 = BZ-16/18; SP-S3 = BZ-19 (BZ1 via first-load time on reference platform, C-04); SP-S4 = BZ-12 (first-load) and BZ-15 (data during play). [DERIVED]

### 10.11 SP-P ↔ TL-P

| | TL-P1 | TL-P2 | TL-P3 | TL-P4 | TL-P5 | TL-P6 |
|---|---|---|---|---|---|---|
| SP-P1 | | △ | | ○ | | ● |
| SP-P2 | | | | ● | △ | |
| SP-P3 | | ○ | | ● | | |
| SP-P4 | ○ | | | ● | | |
| SP-P5 | △ | | | ● | | |
| SP-P6 | ○ | | ○ | ● | | |
| SP-P7 | △ | ● | | ○ | | |
| SP-P8 | ○ | | ○ | ● | | |
| SP-P9 | | | ○ | ○ | ● | △ |
| SP-P10 | △ | | | ● | ○ | |
| SP-P11 | | | | ● | ○ | |
| SP-P12 | | | | ● | | |

### 10.12 SP-K → TL-K

| SP-K | TL-K fed | Strength |
|---|---|---|
| SP-K7 | TL-K1 | ● |
| SP-K1, SP-K5 | TL-K1 | ○ |
| SP-K8 | TL-K2 | ● |
| SP-K3 | TL-K3 | ● |
| SP-K2 | TL-K4 | ● |
| SP-K6 | TL-K3, TL-K4, TL-K1 | ○ |
| SP-K4 | TL-K3 | ○ |
| SP-K10 | TL-K5, TL-K2 | ○ |
| SP-K9 | TL-K8 | ● |

### 10.13 SP-S × TL-P

| | TL-P1 | TL-P2 | TL-P3 | TL-P4 | TL-P5 | TL-P6 |
|---|---|---|---|---|---|---|
| SP-S1 | | | ○ | ● | | |
| SP-S2 | | ● | | ● | | |
| SP-S3 | | | | ● | ● | |
| SP-S4 | | | | ● | ○ | |

Basis: TL-P4 is decomposed by all SP-S (HKS-04); SP-S1 readiness (FLD-87), SP-S2 scoring fit (FLD-97), SP-S3/S4 inference budget (FLD-91). [DERIVED]

## 11. Use of the owner corpus

SSOT for the policy: ADR-0012. Storage and commit rules: ADR-0006, docs/legal/third-party.md.

| ID | Rule / procedure | Marker |
|---|---|---|
| SP-C1 | Role: ground truth for evaluation of ST2, ST3-A/R, ST4 and scoring fit (SP-K2..K7); classic-song product content for SP-F1 (owner's local use). | [SOURCE CEO-05]; role [DECISION ADR-0012] |
| SP-C2 | Ground truth derivation: parse classic .txt (BPM, GAP, note type, start beat, length, pitch, syllable, line breaks, duet/voice markers) → absolute times; pair with audio by declared file + duration check; video/cover unused by F3. | [PROPOSAL] |
| SP-C3 | Curated reference subset: plausibility screening by structural/consistency checks (parse errors, BPM/GAP plausibility, note-range and overlap checks, audio-duration vs last note); any audio-based check (e.g. .txt notes vs a pitch contour) uses a screening tool that is distinct from all candidates under evaluation and whose tool and parameters are frozen before any candidate evaluation. Stratified by genre, decade, language, tempo, voice type, duet/solo; reference GAP/BPM screen `usn-refscreen` (tools/README.md) runs before DS-GATE-C and DS-CUR: flagged and unknown references are excluded until independently resolved; optional owner spot-check bundled at gate. Procedure documented, not hand-picked by result; residual bias recorded in R-07. | [DECISION ADR-0012]; screening criteria [PROPOSAL] |
| SP-C4 | Split: dev subset (tuning, candidate selection) and held-out test subset (gate measurements only, never used for tuning or training). | [DECISION ADR-0012] |
| SP-C5 | Eval-only by default. Owner permits training/fine-tuning on all 525 songs, only under ADR-0011; frozen held-out and gate-list songs never enter training (ADR-0012). | [DECISION ADR-0011, ADR-0012] |
| SP-C6 | Weights trained/fine-tuned on corpus stay local; not distributed without legal clearance by CEO. | [DECISION ADR-0012]; risk R-12 |
| SP-C7 | Separation (ST1) has no stem ground truth in the corpus → proxies per SP-K1 (downstream accuracy, listening sample, licence-checked multitrack eval set). | [DERIVED CEO-05 corpus content] |
| SP-C8 | Ground truth quality varies (community-authored timing) → metrics use tolerances and report per-song distributions; outlier songs reviewed before blaming the method. | [DERIVED]; risk R-07 |
| SP-C9 | Outputs: per-song artefacts with lyrics/audio under USN_WORK_DIR; repo receives tooling, lyric-free manifests, aggregated metrics only; CI uses synthetic/freely licensed fixtures. | [SOURCE ADR-0006] |
| SP-C10 | Representative song stock for BZ-11/TL-K1 is not automatically the corpus; definition in metrics.md §3.1 (RSS-0/RSS-U). | [DECISION ADR-0017] |

## 12. Feasibility questions

| HKS | Question | Strands | Evidence required | Unblocks | OQ |
|---|---|---|---|---|---|
| HKS-16 | Which methods are sufficiently accurate and robust? | ST1, ST2, ST3, ST4 | SP-K1..K5 on held-out subset per candidate; SP-K6 scoring fit; robustness across strata (SP-C3). | Technology selection ADR per strand (development-roadmap.md DR-AD05); SP-M2 exit; F1 scoring requirements (FLD-85). | OQ-07 |
| HKS-17 | Which processing steps can be combined? | ST1→ST2/ST3, ST2↔ST3, ST4 | Pipeline comparisons: mix vs stem input, sequential vs joint methods, note-informed alignment; summed resource profile (SP-K9). | [ADR-0039](../decisions/0039-pipeline-composition.md). | ADR-0039 |
| HKS-18 | Which functions offline, which at runtime? | ST5 × ST1–ST4 | SP-K8..K10 per method in NUC simulation profile and dev-PC class, standalone and under BZ-19 concurrency. | ST5 path; preparation/playback decoupling (C-12); performance classes (SYS-23); FLD-91. | OQ-09 |
| HKS-19 | Which quality losses / resource demands are acceptable? | all | Quality-vs-resource curves per candidate; sensitivity of SP-K6 to degraded SP-K2/K3/K4; owner acceptance sample at gate. | Thresholds in metrics.md; CEO product-quality acceptance. | OQ-10 |
| HKS-20 | Which paths remain sensible without full real-time? | ST5 (all) | Outcomes of SP-P10 spike and SP-P11 checkpoints; SP-K10 trend. | Keep offline/partial-live product plan (SP-F9/F10); roadmap alternative path (strategic-roadmap.md SR-DP09, SR-DP10). | OQ-11 |

## 13. Anti-research guardrail

SSOT: ADR-0013. Governance process detail: `docs/governance/process.md` (GOV-DOR2, GOV-FB*).

| ID | Rule | Marker |
|---|---|---|
| SP-R1 | Every SP-P, experiment and research job names: served capability (TL-P + BZ criterion), hypothesis, SP-K metric, decision rule/threshold (or the procedure to set it), timebox, fallback. Missing field = job not ready. | [DECISION ADR-0013] basis HKS-30, CEO-50 |
| SP-R2 | Primary judgement metric is the product-level KPI (SP-K6, SP-K7, SP-K8..K10); isolated method metrics (SP-K1..K5) are diagnostics. | [DERIVED FLD-97, FLD-128] |
| SP-R3 | Stop when: timebox exhausted without decision-grade evidence (one extension max, by cto); an iteration improves less than the minimum effect size fixed before it starts; candidate fails licence admission; resource demand exceeds the metrics.md budget with no identified reduction path; method-metric gains do not transfer to SP-K6/SP-K7; current fallback already satisfies the active maturity objective. | [DECISION ADR-0013] |
| SP-R4 | Redirect order on stop: next alternative of the strand (SP-A*) → fallback (SP-F*) → training fallback (SP-F11) only if a candidate is within the per-KPI margin defined in metrics.md (KPI-G30), the cto records the estimated achievable gain in the plan job, and the other ADR-0011 conditions hold. | [DECISION ADR-0011, ADR-0013] |
| SP-R5 | Long-term items (SP-P11 full live) get no standing effort; reassessed only at maturity gates. | [DERIVED CEO-53, VIS-53] |
| SP-R6 | Results (positive and negative) are recorded and feed back into this matrix (§14) and the roadmaps. | [DERIVED CEO-15, VIS-40] |

## 14. Risks and maintenance

| Risk | Strands | Register |
|---|---|---|
| R-02 non-free model licences | ST1–ST3 | docs/registers/risks.md |
| R-04 separation quality | ST1 | idem |
| R-13 scoring-fit validation needs F1 scoring first (sequencing) | ST4×F1 | idem |
| R-14 no licence-admissible multitrack eval set for SP-K1 | ST1 | idem |
| R-05 transcription accuracy for scoring | ST2, ST4 | idem |
| R-06 lyrics recognition/alignment reliability | ST3 | idem |
| R-07 ground-truth quality bias | ST2–ST4 | idem |
| R-08 offline pipeline cost on reference platform | ST1–ST5 | idem |
| R-09 live infeasible on reference platform | ST5 | idem |
| R-10 research/metric drift | all | idem |
| R-11 lawful lyrics acquisition | ST3 | idem |
| R-12 corpus-trained weights not distributable | ST1–ST3 | idem |

| ID | Rule | Marker |
|---|---|---|
| SP-90 | Update when: an HKS-16..20 answer arrives, a strand changes level, a stop/redirect happens, a fallback becomes the default, or ADR-0011 trigger fires. Owner cto; changes to SP-S need CEO approval. | [PROPOSAL] basis CEO-16 |
| SP-91 | Catchball: SP evidence (SP-K results, feasibility answers) → cto proposal to adjust TL-K targets (metrics.md) or TL-M/SP-M cuts (maturity-levels.md) → CEO approval only for changes to S or P quadrants of either matrix; K/M adjustments within agent authority unless they change a product-quality acceptance threshold (OQ-10). | [PROPOSAL] basis CEO-16, CEO-54 |
