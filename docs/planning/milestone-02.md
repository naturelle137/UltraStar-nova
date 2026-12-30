---
id: milestone-02
title: Operational plan M2 – classic play loop (ML-P1) and F3 lane toward ML-T2; partial cut
status: approved
version: 0.17
date: 2026-12-10
depends_on: [milestone-01, maturity-levels, metrics, oq28-30-kpi-versions, development-roadmap, governance, process, ADR-0006, ADR-0011, ADR-0013, ADR-0018, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0026, ADR-0027, ADR-0028, ADR-0030, ADR-0031, ADR-0032, ADR-0033]
traces: [CEO-17, CEO-55, CEO-56, ML-P1, ML-T2, AC-P1, SR-H1, SR-LA4, DR-N02, DR-N11, DR-N17, DR-N19..DR-N30, DR-M01..DR-M06, DR-M15, PFS-43, PFS-45, PFS-48, DR-M16, DR-TE04, DR-AD01..DR-AD06, DR-AD11, DR-EX04, DR-EX06, DR-EX08..DR-EX11, ML-C2, ML-C11..ML-C15, ML-D12, ML-D13, SP-K1, SP-K4, GOV-P2, GOV-P5, GOV-HQ9, GOV-DOR1..5]
prefix: WP-M2-
---

# Operational plan M2

State: closed by the exit PR (WP-M2-48): ML-P1 reached, exit conditions §2 in [exit-M2](../evidence/reports/exit-M2.md). Carried over: WP-M2-47.

SSOT for M2 scope and cut. Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (M1-01..M1-03, PL-1, ADR-0026) and are not restated; WP size per GOV-P5 (S/M/L; an M/L WP lists its milestone PRs; one HQ kind per job). `milestone-02-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; `milestone-02-issue-map.md` = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M2-00 | Partial cut: this plan consumes milestone-01.md §12 (M2-O1..O6 and the deferred stubs) and the DR-N/DR-M rows named there. Rows whose gate is open are cut as WPs (§3); the rest stays coarse (§5) until its gate opens (§6). | [DERIVED milestone-01.md §12; GOV-P2, GOV-DR15] |
| M2-R1 | A row, or a separable part of it, is cut in full (WP block, issue) only when every input it needs exists or is a WP of this plan linked as blocked-by. A part with an open gate stays coarse (§5): no WP ID, no issue, no files named (GOV-DOR5, CEO-55). Content is not invented beyond the DR rows; a shortfall is named (§1.3). | [DECISION ADR-0026 cut rules, applied] |
| M2-R2 | Rules M1-R1..R6 apply to every WP (corpus, host execution, third-party, delivery, evidence, done). WPs whose DoR is confirmed here carry no `hq:hold` and are sequenced by blocked-by links (PL-2, GOV-HQ9). Backlog `issue_kind`: qa for WP-M2-28; WP-M2-34 is delivered by enqueued jobs (backlog state `delivering`). Host-measuring WPs (§3.2 `host_execution` with quiet host) need a quiet host, except TL-K5 and TL-K6 runs: their busy runs count (metrics.md §2.2 host hygiene (a)). | [DERIVED GOV-HQ9, M1-R4] |
| M2-R3 | Field `priority` for M2: P0 = output needed by an M2 exit condition (§2); P1 = lookahead or not exit-gating; P2 = optional, ML-P2 scope, carried over without blocking exit. Other fields as M1-02. | [DECISION ADR-0026, adapted] |
| M2-R4 | Dependencies on M1 WPs are blocked-by links to the M1 issues (issue map of M1); links to closed issues are recorded for traceability and do not block. | [DERIVED GOV-DOR1] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M2-D1 | Name / target | M2 – classic play loop on the dev PC: ML-P1 reached (AC-P1 rows 1–7); the F3 lane continues toward ML-T2 (not exit-gating). | [PROPOSAL milestone-01.md M2-O1] |
| M2-D2 | Scope (DR rows) | As milestone-01.md M2-O2. Cut: §3. Coarse: §5. | [DERIVED milestone-01.md §12] |
| M2-D3 | Critical path | F1: audio decode and measurement → live pitch method → scoring baseline → game flow → exit pack (DR §12). | [HYPOTHESIS DR §12] |
| M2-D4 | Owner inputs | OB-02: nothing due. OQ-13 reminder falls due at the M1 exit or M2 start (milestone-01.md M2-O4); no bundle drafted. | [DERIVED milestone-01.md M2-O4, GOV-OB1] |

### 1.2 Why these rows

| ID | Reason | Marker |
|---|---|---|
| M2-J1 | DS-LIB-FAULT, DS-LIB-SCALE, DS-Q are generated in `tools/` from the M1 fixture generator; they are inputs of KPI-03/KPI-06 and DR-N25 (AC-P1 row 5). | [DERIVED metrics.md DS-*, DR-N02] |
| M2-J2 | The DS-REC-R tooling feeds the recordings (WP-M2-19), which feed DR-N11 part 2, DR-N22, DR-N23 (AC-P1 rows 3, 4). | [DERIVED DR-N24, DR-N04] |
| M2-J3 | DR-N30 (readiness draft) and DR-M16 (CI automation feasibility) have no dependency (DR §12, §13) and no stack coupling. | [DERIVED DR-N30, DR-M16] |
| M2-J4 | The product plays only 16-bit PCM WAV at the device rate, while the corpus audio is MP3, FLAC and M4A (ml-f4-coverage-v1.md §3): no corpus-based AC-P1 row is measurable in the product before WP-M2-09. | [DERIVED KPI-02, AC-P1 rows 1, 2, 5] |
| M2-J5 | A song chosen in the song list is not scored (WP-M2-15) and the microphone is off unless a flag sets it (WP-M2-11): each blocks a ML-P1 level. | [DERIVED ML-P1, DR-N22, DR-N23, DR-N25, DR-N27] |
| M2-J6 | DS-REC-R v1 exists (WP-M2-19), so the live-pitch comparison and the DR-AD02 draft have every input (AC-P1 row 3). | [DERIVED DR-N11, DR-EX04] |
| M2-J7 | The M1 strand L1 results are merged: ST3-R L1, the ST4 assembly and export prototype and the parts of ST2 and ST3-A experimentation that need no open KPI decision have every input. | [DERIVED DR-M02..DR-M05, ML-D14, ML-D15, M2-R1] |
| M2-J8 | OQ-28..OQ-30 are answered ([oq28-30-kpi-versions](../evidence/reports/oq28-30-kpi-versions.md), metrics.md 0.13: SP-K1 version 3, SP-K3 version 3 kept, SP-K4 version 3). The functions of both versions are in usn.metrics (stamps version 3); the harness integration remains (WP-M2-29). The SP-K1 part of ML-C11 L2 then has every input (stems of the L1 run, split v2, harness). | [DERIVED metrics.md 0.13, ML-R5] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M2-S1 | AC-P1 is not reachable with the WPs of §3 alone: rules v1 in the product (ADR-0034, M2-C05) and the exit pack (M2-C09) keep open gates (§5). WP-M2-28 delivers sigma_take and rho_take on synthetic-voice takes only (no human variability, no DS-REC-I; OQ-16 open): the value anchors ML-C3 L2:classic (ML-D07) and does not stand in for the DS-REC-I sigma_take of metrics.md. The gap is not filled with invented scope. | [DERIVED GOV-P2, M2-R1] |
| M2-S2 | ML-T2 is not reachable with the WPs of §3 alone: ML-C11..C13 L2 credits stay open. The F3 lane is WP-M2-34: product chain first (ADR-0032), quality in MS2 (pitch) and MS3 (lyrics, syllables) with a minimum effect per iteration (ADR-0013); separation, ASR and VAD weights are admitted (ADR-0033), aligner weights are not. The L2 judgements and selection ADRs (DR-AD05) stay coarse (§5 M2-C14). OQ-13 still gates DR-M04 L2. | [DERIVED ADR-0013, ADR-0032, ADR-0033, M2-R1] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M2-X1 | ML-P1 reached: AC-P1 rows 1–7 pass and the listed ML-C levels are credited (ML-R9). | row 1: WP-M2-09/10; row 2: WP-M2-07/08; rows 3, 4: WP-M2-12/19/21/26/27/28, M2-C05; row 5: WP-M2-13/15/16; row 6: WP-M2-17; row 7: M2-C09 | [SOURCE ML-P1, AC-P1] |
| M2-X2 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason. | exit report | [DERIVED GOV-AC4] |
| M2-X3 | Registers reviewed (GOV-RK1), fired TD rows scheduled or deferred (GOV-TD3), ADR revisit triggers checked (GOV-AD2). | exit report | [SOURCE GOV-RK1, GOV-TD3] |
| M2-X4 | Exit PR scope `exit` (GOV-RV3), `docs/evidence/reports/exit-M2.md`, CEO result notice; carrier DR-N29 (M2-C09). | M2-C09 | DR-N29: ML-P1 exit pack, carrier of M2-X4 (qa) | — | WP-M2-48 | none (gate held: WPs of M2-C01..C08 and C13 merged, coarse part of M2-C05 delivered) |

## 3. Work packages (cut in full)

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

Size per GOV-P5. `Depends on`: WP-M1-NN = M1 issue; WP-M2-NN = this plan. `Row`: DR row and stub, or the absorbed coarse row. Merged: WP-M2-01..33, 35..41, 43..46, 48 (issues and PRs in [milestone-02-issue-map.md](milestone-02-issue-map.md)).

| WP | Title | Size | Kind | Prio | Crit | Strand | Row | Depends on | State |
|---|---|---|---|---|---|---|---|---|---|
| WP-M2-34 | Product: prepare a playable, scored song from a bare audio file | L | implement (MS1, MS4), research (MS2, MS3) | P0 | yes | F3 | M2-C14 (DR-M01..M05), DR-IF03, DR-AD06, DR-AD11 | — | MS1 merged #520, MS4 merged #523; MS2 #522 and MS3 #521 merged, both below the minimum effect → strand stopped (M2-RP8 fired); packaging WP-M2-38, hardening WP-M2-39 |
| WP-M2-35 | Re-measure TL-K5 on DS-GATE-C with the realtime audio threads | S | qa | P0 | yes | F1 | M2-C01 (TL-K5 confirmation after #510) | WP-M2-31 | merged #532: TL-K5 F missed, 1.99/h, all at stream start, 0 in play; fix #524 merged #534 |
| WP-M2-36 | Decide scoring rules v1 (DR-AD04) from the classic baseline values | S | research | P0 | yes | F1 | M2-C15 (DR-AD04), M2-C05 (rules v1 decision) | WP-M2-28, WP-M2-32 | merged #530 (ADR-0034) |
| WP-M2-37 | Product: score with scoring rules v1 and stamp the rule version | S | implement | P0 | yes | F1 | M2-C05 (rules v1 in product) | WP-M2-36 | merged #539 (part #533) |
| WP-M2-38 | Product: bundle the song preparation worker environment beside the game | S | implement | P1 | no | F3 | WP-M2-34 MS4 packaging remainder | WP-M2-34 | merged #538 |
| WP-M2-39 | Product: song preparation leaves no stale job directory, names the fallback separation and keeps failure verdicts per file | S | implement | P1 | no | F3 | WP-M2-34 review notes | WP-M2-34 | merged #531 |
| WP-M2-40 | Re-measure TL-K5 on DS-GATE-C with the stream-start stamp fix | S | qa | P0 | yes | F1 | M2-C01 (TL-K5 confirmation after #524) | WP-M2-35 | merged #562: TL-K5 F holds, 0 events in 2.066 h |
| WP-M2-41 | Re-measure TL-K6.D with scoring rules v1 on the product | S | qa | P0 | yes | F1 | M2-C05 (TL-K6.D with v1, ADR-0034) | WP-M2-37 | merged #566, #570: RC-DEV and RC-SIM F pass |
| WP-M2-42 | Judge the downstream F of the provisional ST1 stem on full DS-DEV and decide the ST1 selection (DR-AD05) | M | research | P1 | no | F3 | M2-C14 (DR-M01 rest) | — | #549: full DS-DEV (275 songs), ADR-0035 (Spleeter), ML-C11 L2 rejected on component (3) |
| WP-M2-43 | Product: write the prepared UltraStar .txt into the song folder | S | implement | P1 | no | F3 | plain-file-songs.md PFS-45 | — | merged #559 |
| WP-M2-44 | Product: filter the song list by genre, edition, tag, language and decade | S | implement | P1 | no | F1 | plain-file-songs.md PFS-48 (UI part) | — | merged #555 |
| WP-M2-45 | Product: keep the separated instrumental and vocals stems of a prepared song | S | implement | P2 | no | F3 | plain-file-songs.md PFS-43 | WP-M2-43 | merged #564, #579 |
| WP-M2-46 | Product: Settings screen sets difficulty and song-folder writes | S | implement | P2 | no | F1 | plain-file-songs.md PFS-47 (difficulty, library.write_song_files) | — | merged #568 |
| WP-M2-47 | Product: play a prepared song from its stems with a song vocals level | S | implement | P1 | no | F3 | plain-file-songs.md PFS-44 (mix part), PFS-47 (volume) | WP-M2-45 | open #572, carried over (P1, not exit-gating) |
| WP-M2-48 | Exit pack M2: ML-P1 user-flow demo, CI end-to-end test and exit report | S | qa | P0 | yes | F1 | M2-C09 (DR-N29) | #565 (product defect) | merged with the exit PR (#573) |

### 3.2 WP details

WP-M2-35..48: the YAML block of the issue body is the detail; WP-M2-47 and 48 follow here.

#### WP-M2-34 Product: prepare a playable, scored song from a bare audio file

```yaml
id: WP-M2-34
title: 'Product: prepare a playable, scored song from a bare audio file'
size: L
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
traces: ADR-0032, ADR-0033, ADR-0013, DR-IF03, DR-IF04, DR-ARC-B, DR-AD06, DR-AD11, SP-K2, SP-K4, SP-K6, SP-K8, KPI-07, KPI-16, VM-12, ML-C14, ML-C15, ML-P1
absorbs: M2-C14 (F3 research gates), WP-M2-24/25/33 follow-ups
goal: 'A plain audio file without a .txt is prepared inside the product (separate, pitch, lyrics, pair, assemble), sung and scored; quality work follows the largest error share.'
milestones:
- 'MS1 thin chain (engineer, desk): usn-prep worker process, Spleeter 2stems ONNX, readiness DR-IF03 in the song list with progress and cancel, store outside the song folder; synthetic product test; host screenshots. No quality claim.'
- 'MS2 pitch (research, difficult): baseline of the product chain on DS-DEV through the wrapper first, then iterations on octave errors and pitch class. Minimum effect per iteration: octave-error share -5 pp or SP-K2 match +0.03 (paired point estimate); stop at the first iteration below it (ADR-0013).'
- 'MS3 lyrics and syllables (research, difficult): syllable-driven note forming, forced alignment of user lyrics with Whisper word timestamps (admitted weights) or the training-free baseline `usn.align`, Whisper ASR with Silero VAD when no lyrics exist (ADR-0033). Any other aligner weights, including the wav2vec2 CTC weights of ST3-A, need admission first (GOV-DR11). Minimum effect: SP-K4 +0.05 or WER -0.05; lost syllables stay 0.'
- 'MS4 product readiness (implement): background queue with restart resume (KPI-07, VM-12), model installation with hash check outside the game process, resource profile in RC-SIM (SP-K8 indicative), packaging of the worker environment.'
acceptance:
- 'MS1: an audio file without .txt is offered, prepared (stage + progress, cancel), played and scored in the product; scripts/check.sh green; screenshots in the PR'
- 'MS2/MS3: each iteration reports the measured effect against its minimum effect before the next starts; product code changes ship with the report; no held-out song'
- 'MS4: preparation survives a restart and runs in the background without blocking the list'
validation: 'GOV-RV1; scripts/check.sh; ML-E2 for MS2/MS3 measurements (DS-DEV via with-corpus).'
dor: ready
host_execution: 'MS2/MS3 measured runs on the host through the owner wrapper; RC-SIM for MS4 resources'
corpus: 'DS-DEV only, read-only through the owner wrapper; per-song outputs under USN_WORK_DIR; weights under USN_MODEL_DIR'
notes: 'Size L (GOV-P5): one PR per milestone, each `Refs #517`; the MS4 PR closes the issue. Delivered by enqueued jobs, not the issue puller (backlog row `delivering`). MS1: PR from branch agent/f3-prepare-thin-chain.'
```

#### WP-M2-47 Product: play a prepared song from its stems with a song vocals level

```yaml
id: WP-M2-47
title: 'Product: play a prepared song from its stems with a song vocals level'
size: S
kind: implement
role: engineer
priority: P1
critical: false
strand: F3
traces: PFS-44, PFS-47, PFS-43, PVR-11, PVR-40, KPI-09, TL-K5
absorbs: plain-file-songs.md PFS-44 (mix part), PFS-47 (volume item)
goal: A prepared song plays from its instrumental and vocals stems with a "song vocals" level of 0-100 %, set on the Settings screen.
deliverables:
- 'product/core/crates/usn-core/src/audio.rs, playback.rs, decode.rs: decode `#INSTRUMENTAL` and `#VOCALS` (codec/src/parse.rs) and mix them in the output callback, level as gain on the vocals stem; audio clock unchanged; a song without stems plays as today'
- 'product/core/crates/usn-core/src/prefs.rs: key `audio.song_vocals` (integer 0-100, default per mode stated in config-files.md); invalid value shows the default and keeps the file'
- 'product/godot/main.gd: Settings item "Song vocals" with keyboard and controller operation; product/godot/i18n/de.po, en.po strings'
- 'docs/development/config-files.md: key, range, default, example; plain-file-songs.md PFS-44 and PFS-47 rows to the delivered state'
acceptance:
- 'Mix known-answer tests: level 100 % = sum of both stems, 0 % = instrumental only, missing stem falls back and the event log names it'
- 'No new xruns: the audio-thread test of the TL-K5 gate stays green (no allocation or file access in the callback)'
- 'product/tests/test_settings.py and settings_probe.gd: key written, restart keeps it, invalid hand edit shows the default and keeps the file'
- 'UI fit test with the real containers at the settings width (no size override), minimum font size asserted, shown to fail at the broken width; KPI-09 gate green'
- 'Screenshots of the Settings screen with the item in the PR'
validation: 'GOV-RV1; scripts/check.sh.'
depends_on:
- WP-M2-45
dor: 'ready once WP-M2-45 is merged'
notes: 'Test command: scripts/check.sh. PR uses Closes #N. Mic monitoring ("player voice") stays coarse until the AT-02 latency is measured (PFS-44).'
```

#### WP-M2-48 Exit pack M2: ML-P1 user-flow demo, CI end-to-end test and exit report

```yaml
id: WP-M2-48
title: 'Exit pack M2: ML-P1 user-flow demo, CI end-to-end test and exit report'
size: S
kind: qa
role: qa
priority: P0
critical: true
strand: F1
traces: DR-N29, M2-X1..M2-X4, AC-P1, ML-P1, ML-R8, ML-R9, GOV-V3, GOV-RV3, GOV-RP2
absorbs: M2-C09 (DR-N29)
goal: The ML-P1 exit pack and exit report exist, so the exit PR can credit ML-P1.
deliverables:
- 'docs/evidence/reports/exit-M2.md: verdict per AC-P1 row 1-7 and M2-X1..X4 with evidence links, credits (ML-R9), registers (GOV-RK1), TD rows (GOV-TD3), ADR revisit triggers (GOV-AD2); modelled on exit-M1.md'
- 'User-flow demo (ML-E1: list, sing, result, next song) recorded under USN_WORK_DIR, and a CI end-to-end test of the same flow'
- 'Links to the merged baseline reports (KPI-02, KPI-03, KPI-06, TL-K2.P, TL-K5/K7, TL-K6.D with rules v1, KPI-10); new measurement only for an exit row without valid evidence'
acceptance:
- 'Each AC-P1 row has a verdict with valid evidence (GOV-RV2..RV4), or the report names the open row and ML-P1 is not credited'
- 'A live-singing score is shown and non-zero in the demo and the end-to-end test (#565 fixed)'
- 'Exit PR scope `exit` (GOV-RV3); CEO result notice (GOV-RP2); scripts/check.sh green'
validation: 'Reviewer check (GOV-RV3); ML-E1 demo.'
depends_on: []
dor: 'ready once #565 (product defect, blocked-by link of the issue) is merged; the §5 gate of M2-C09 held on main at the cut (every WP of M2-C01..C08 and C13 merged, coarse part of M2-C05 delivered)'
notes: 'Test command: scripts/check.sh. PR uses Closes #N. Backlog issue_kind: qa.'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links (M2-R4). Open chains: none (WP-M2-45, the input of WP-M2-47, is merged).

## 5. Coarse rows and their state

`Delivered` lists merged PRs. The remaining part with an open gate has no WP, no issue and no named files; it is cut by plan PR (GOV-DR15) when the gate opens (§6), takes the next free WP-M2 number and lists the C-ID in `absorbs`.

| ID | DR row: content | Delivered (merged PRs) | Cut as | Remaining coarse part → gate |
|---|---|---|---|---|
| M2-C01 | DR-N19: audio engine (ML-C18 L2) | partial: audio clock and output driver #291, capture #344, xrun events #341, calibration #296, #343, #361; measurement #476, start-burst fix #494, realtime audio threads #512, TL-K5 re-measured (#532: 0 events in play; F missed at stream start), stream-start stamp fix #534, TL-K5 re-measured with it (#535: 0 events in 2.066 h, F holds on RC-DEV; ML-C18 L1 and TL-K7 display open) | WP-M2-07, 08, 31, 35, 40 | none |
| M2-C02 | DR-N20: product codec and song model (ML-C5 L3; KPI-02 F on corpus) | partial: codec #289, #324, song model #305, playback through the model #341, duet voice in the core #336, unplayable songs marked #372 | WP-M2-09, 10 | none |
| M2-C03 | DR-N21: timeline and presentation (ML-C1 L3) | partial: timeline #319, lyrics, highway and present trace #341, play screen #366, #379 | WP-M2-07, 08, 09 | none |
| M2-C04 | DR-N22: live pitch in product (ML-C2 L3) | partial: pitch detector #293, capture and live pitch #344, native MPM pitch and feedback #466, RC-SIM measurement #487 | WP-M2-11, 26, 27 | none |
| M2-C05 | DR-N23: scoring in product and baseline (ML-C3 L3:classic) | partial: rules v1 in the product (WP-M2-37, #526; rules v0 #292, #326), highscores #364; baseline report #489, aligned replay #491, #498, tail cause #505 (TL-K6.D F pass with the loopback replay #509, KPI-10 F pass, sigma_take, rho_take); TL-K6.D with v1 on the product: RC-DEV F pass (max range 0.36 %, scoring-rules-v1 §10), RC-SIM F pass (max range 0.24 %, 10 replays per recording, scoring-rules-v1 §10) | WP-M2-12 (rules v0), WP-M2-28 (baseline report: KPI-10, TL-K6, sigma_take, rho_take), WP-M2-32 (TL-K6.D tail cause), WP-M2-37, WP-M2-41 | none |
| M2-C06 | DR-N25: library v1 | partial: scan and index in the core #294, #338, song list #345, readiness reasons #372 | WP-M2-10, 13, 14 | none |
| M2-C07 | DR-N27: game flow loop (ML-C4 L3:loop) | partial: headless loop #323, session #321, #380, sing from the list #379, TL-K2.P measurement #477 | WP-M2-15, 16 | none |
| M2-C08 | DR-N28: German catalogue and KPI-09 check (ML-C22 L3:de) | partial: catalogues and locale switch #291 | WP-M2-17 | none |
| M2-C09 | DR-N29: ML-P1 exit pack, carrier of M2-X4 (qa) | exit pack ([exit-M2](../evidence/reports/exit-M2.md)) | WP-M2-48 | none |
| M2-C10 | DR-N24 creation: DS-REC-R v1 | tooling: WP-M2-03/04 | WP-M2-19 | none |
| M2-C11 | DR-N11 part 2 and DR-AD02: live-pitch evaluation on DS-REC-R, pitch-method ADR (research) | — | WP-M2-21 | none |
| M2-C12 | DR-N17: runtime L1 (DR-EX11 start), optional (research) | — | WP-M2-20 | none |
| M2-C13 | DR-M15: search and selection, KPI-06 | partial: sort and search core #306, product sort, search and controller operation with oracle tests #367, KPI-06 and KPI-04 measurement #448 | WP-M2-18 | none |
| M2-C14 | DR-M01..M05: ML-T2 F3 lane (research, implement) | strand L1 runs, assembly and export prototype, SP-K1/SP-K4 version 3 harness, ST1 L2 run, ST2 iterations (issue map) | WP-M2-22..25, 29, 30, 33; WP-M2-34, 42 | product chain and quality → WP-M2-34 (ADR-0032, ADR-0033), which claims no L2 credit; DR-M01 rest → WP-M2-42 (cto ordering: downstream F of ML-C11 L2 with the provisional stem first, then the ST1 ADR): ST1 selection ADR-0035 (Spleeter), ML-C11 L2 component (3) missed ([st1-downstream-l2](../evidence/reports/st1-downstream-l2.md)), not credited; the chain (ST2/ST3) is the lever; DR-M02 L2 judgement and selection ADR → ML-D12 (ML-C11 L2 credited); DR-M03 L2 judgement on full DS-DEV and selection ADR → ML-D13 (ML-C11 L2 credited), admission of the aligner weights if selected (GOV-DR11; German model: BABEL terms); DR-M04 L2 → OQ-13 |
| M2-C15 | DR-AD02, DR-AD03, DR-AD04: decisions of the cto plan cycle, not WPs | — | — | DR-AD02 accepted (ADR-0031); DR-AD03 accepted (ADR-0030); DR-AD04 accepted (ADR-0034) |

Open product issues outside the coarse rows: duet voice choice (#354), song video playback research (#387, DR-TE04). CEO refinement src-08 (plain-file songs): HQ implement jobs PFS-30..33 run outside the WP cut (plain-file-songs.md §3, P1, not exit-gating); PFS-45 → WP-M2-43, PFS-48 UI part → WP-M2-44, PFS-43 → WP-M2-45, PFS-44 mix part → WP-M2-47, PFS-47 difficulty and song-folder writes → WP-M2-46 (not exit-gating); the other items of PFS-40..51 are cut by plan PR when their gate opens (PFS-44 mic monitoring after the AT-02 latency measurement and the PFS-47 volume of it; PFS-48 storage DR-TE14, mood PFS-49 by #865).

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M2-RP5 | DR-AD04 accepted and M2-C04 delivered | Cut the rest of M2-C05; then M2-C09 (WP-M2-48) | cto | [DERIVED DR-N23, DR-N29] |
| M2-RP8 | A WP-M2-34 MS2 or MS3 iteration stays below its minimum effect | Stop that strand (ADR-0013); re-plan the milestone order of WP-M2-34 | cto (GOV-DR15) | [DERIVED ADR-0013] |
| M2-RP9 | OQ-13 answered so that recognition is required for BZ1 | Cut DR-M04 L2 | cto (GOV-DR15) | [DERIVED DR-M04, ML-D14] |
| M2-RP10 | WP-M2-42 merged (ML-C11 L2 credited or rejected) | Cut the L2 parts of M2-C14 (DR-M02, DR-M03) whose gates then all hold | cto (GOV-DR15) | [DERIVED ML-R5, ML-D12, ML-D13] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD02: ADR-0031; DR-AD03: ADR-0030; DR-AD04: ADR-0034; cut conventions ADR-0026; song preparation architecture ADR-0032; weights admission ADR-0033 |
| Open questions | OQ-13 gates DR-M04 L2 (§5); none added |
| Risks | R-35 in WP-M2-28; R-02, R-05, R-06, R-24 in WP-M2-34 (MS2, MS3) |
| Technical debt | TD-001 paid by WP-M2-12 |
