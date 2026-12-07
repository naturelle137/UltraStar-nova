---
id: milestone-02
title: Operational plan M2 – classic play loop (ML-P1) and F3 lane toward ML-T2; partial cut
status: approved
version: 0.11
date: 2026-12-07
depends_on: [milestone-01, maturity-levels, metrics, oq28-30-kpi-versions, development-roadmap, governance, process, ADR-0006, ADR-0011, ADR-0013, ADR-0018, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0026, ADR-0027, ADR-0028, ADR-0030, ADR-0031, ADR-0032, ADR-0033]
traces: [CEO-17, CEO-55, CEO-56, ML-P1, ML-T2, AC-P1, SR-H1, SR-LA4, DR-N02, DR-N11, DR-N17, DR-N19..DR-N30, DR-M01..DR-M06, DR-M15, DR-M16, DR-TE04, DR-AD01..DR-AD06, DR-AD11, DR-EX04, DR-EX06, DR-EX08..DR-EX11, ML-C2, ML-C11..ML-C15, ML-D12, ML-D13, SP-K1, SP-K4, GOV-P2, GOV-P5, GOV-HQ9, GOV-DOR1..5]
prefix: WP-M2-
---

# Operational plan M2

SSOT for M2 scope and cut. Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (M1-01..M1-03, PL-1, ADR-0026) and are not restated; WP size per GOV-P5 (S/M/L; an M/L WP lists its milestone PRs; one HQ kind per job). `milestone-02-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; `milestone-02-issue-map.md` = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M2-00 | Partial cut: this plan consumes milestone-01.md §12 (M2-O1..O6 and the deferred stubs) and the DR-N/DR-M rows named there. Rows whose gate is open are cut as WPs (§3); the rest stays coarse (§5) until its gate opens (§6). | [DERIVED milestone-01.md §12; GOV-P2, GOV-DR15] |
| M2-R1 | A row, or a separable part of it, is cut in full (WP block, issue) only when every input it needs exists or is a WP of this plan linked as blocked-by. A part with an open gate stays coarse (§5): no WP ID, no issue, no files named (GOV-DOR5, CEO-55). Content is not invented beyond the DR rows; a shortfall is named (§1.3). | [DECISION ADR-0026 cut rules, applied] |
| M2-R2 | Rules M1-R1..R6 apply to every WP (corpus, host execution, third-party, delivery, evidence, done). WPs whose DoR is confirmed here carry no `hq:hold` and are sequenced by blocked-by links (PL-2, GOV-HQ9). Backlog `issue_kind`: qa for WP-M2-28; WP-M2-34 is delivered by enqueued jobs (backlog state `delivering`). Host-measuring WPs (§3.2 `host_execution` with quiet host) need a quiet host. | [DERIVED GOV-HQ9, M1-R4] |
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
| M2-S1 | AC-P1 is not reachable with the WPs of §3 alone: rules v1 (DR-AD04, cto decision after WP-M2-28) and the exit pack (M2-C09) keep open gates (§5). WP-M2-28 delivers sigma_take and rho_take on synthetic-voice takes only (no human variability, no DS-REC-I; OQ-16 open): the value anchors ML-C3 L2:classic (ML-D07) and does not stand in for the DS-REC-I sigma_take of metrics.md. The gap is not filled with invented scope. | [DERIVED GOV-P2, M2-R1] |
| M2-S2 | ML-T2 is not reachable with the WPs of §3 alone: ML-C11..C13 L2 credits stay open. The F3 lane is WP-M2-34: product chain first (ADR-0032), quality in MS2 (pitch) and MS3 (lyrics, syllables) with a minimum effect per iteration (ADR-0013); separation, ASR and VAD weights are admitted (ADR-0033), aligner weights are not. The L2 judgements and selection ADRs (DR-AD05) stay coarse (§5 M2-C14). OQ-13 still gates DR-M04 L2. | [DERIVED ADR-0013, ADR-0032, ADR-0033, M2-R1] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M2-X1 | ML-P1 reached: AC-P1 rows 1–7 pass and the listed ML-C levels are credited (ML-R9). | row 1: WP-M2-09/10; row 2: WP-M2-07/08; rows 3, 4: WP-M2-12/19/21/26/27/28, M2-C05; row 5: WP-M2-13/15/16; row 6: WP-M2-17; row 7: M2-C09 | [SOURCE ML-P1, AC-P1] |
| M2-X2 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason. | exit report | [DERIVED GOV-AC4] |
| M2-X3 | Registers reviewed (GOV-RK1), fired TD rows scheduled or deferred (GOV-TD3), ADR revisit triggers checked (GOV-AD2). | exit report | [SOURCE GOV-RK1, GOV-TD3] |
| M2-X4 | Exit PR scope `exit` (GOV-RV3), `docs/evidence/reports/exit-M2.md`, CEO result notice; carrier DR-N29 (M2-C09). | M2-C09 | [SOURCE GOV-V3, GOV-RP2] |

## 3. Work packages (cut in full)

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

Size per GOV-P5. `Depends on`: WP-M1-NN = M1 issue; WP-M2-NN = this plan. `Row`: DR row and stub, or the absorbed coarse row. Merged: WP-M2-01..27, 29..33 (issues and PRs in [milestone-02-issue-map.md](milestone-02-issue-map.md)).

| WP | Title | Size | Kind | Prio | Crit | Strand | Row | Depends on | State |
|---|---|---|---|---|---|---|---|---|---|
| WP-M2-28 | Measure the classic scoring baseline (VM-09 (a)): KPI-10, TL-K6, sigma_take, rho_take on DS-SYN and DS-REC-R v1 | S | qa | P0 | no | F1 | M2-C05 (baseline report), M2-C15 (DR-AD04 input) | WP-M2-07, WP-M2-12, WP-M2-19 | partial #489, #491 and #498: aligned 150-replay TL-K6.D measured (F fail, max range 24.16 %); valid RC-SIM LC-1 repeat open (quiet host) |
| WP-M2-34 | Product: prepare a playable, scored song from a bare audio file | L | implement (MS1, MS4), research (MS2, MS3) | P0 | yes | F3 | M2-C14 (DR-M01..M05), DR-IF03, DR-AD06, DR-AD11 | — | MS1 in PR (agent/f3-prepare-thin-chain); MS2..MS4 enqueued |

### 3.2 WP details

#### WP-M2-28 Measure the classic scoring baseline (VM-09 (a)): KPI-10, TL-K6, sigma_take, rho_take on DS-SYN and DS-REC-R v1

```yaml
id: WP-M2-28
title: 'Measure the classic scoring baseline (VM-09 (a)): KPI-10, TL-K6, sigma_take, rho_take on DS-SYN and DS-REC-R v1'
kind: qa
role: qa
priority: P0
critical: false
strand: F1
traces: DR-EX06, DR-AD04, DR-N23, VM-09, VM-04, KPI-10, TL-K6, SP-K6, DS-SYN, DS-REC-R, AT-02, ML-C3, ML-D07, ADR-0015, R-35, AC-P1 rows 3 and 4
absorbs: M2-C05 (baseline report), M2-C15 (DR-AD04 input)
goal: DR-AD04 (scoring rules v1) has its VM-09 (a) input, measured on agent-available data (M2-C15): the ML-C3 L2:classic baseline of rules v0.
deliverables:
- 'KPI-10 on DS-SYN error families over at least 10 songs with the frozen scoring rules v0 (WP-M2-12 product scoring; usn-conformance kpi10 as the reference cross-check)'
- 'TL-K6.D per metrics.md TL-K6 on the DS-REC-R v1 recordings of WP-M2-19 (15 takes on 5 songs, 10 AT-02 replays each, same difficulty and settings), evaluated with `python -m usn.repro` (tools/src/usn/repro.py); RC-DEV LC-1 for the baseline, one RC-SIM LC-1 repeat for the spread (ADR-0018 wrapper); live-pitch method and product commit stamped per run'
- 'sigma_take and rho_take (VM-09 (a), SP-K6 anchor): a second take per song and family from the WP-M2-19 generator with a second recorded seed (take 2); per song and family the score difference take 1 minus take 2 on the same rules and settings; take pairs as ids, seeds and parameter hashes, audio only under USN_WORK_DIR'
- 'docs/evidence/reports/scoring-baseline-classic.md and scoring-baseline-classic.json: per-recording TL-K6 range and SD, headline max range and median SD, KPI-10 per family and song, sigma_take, rho_take with song-level bootstrap CI (KPI-G08), rule version (DR-IF08), host hygiene, invalid runs, limits'
acceptance:
- TL-K6.D and KPI-10 are reported against their F values without restating or changing them; Q parts that need DS-REC-I or OA-09 are marked not evaluated, never passed
- sigma_take and rho_take are recorded as the DS-REC-R value and named the ML-C3 L2:classic anchor (ML-D07); the report states that synthetic takes carry no human take-to-take variability, that the value is not the DS-REC-I sigma_take of metrics.md, and makes no DS-REC-I claim (R-35, OQ-16)
- Fewer than 10 recordings, 5 songs or 10 replays gives no verdict (usn.repro); a failed replay or a recording with a detected discontinuity is excluded with the reason and counted
- No credit is claimed; the report proposes the ML-C3 L2:classic evidence for the cto and names the values DR-AD04 consumes; counts, ids and statistics only, no corpus text or path in git
validation: 'GOV-RV1; evidence ML-E2 (RC-DEV) and ML-E4 (RC-SIM repeat); scripts/check.sh.'
depends_on:
- WP-M2-07
- WP-M2-12
- WP-M2-19
dor: ready
host_execution: 'host PipeWire (AT-02 replay); RC-DEV LC-1 and RC-SIM LC-1, quiet_host (M1-R4)'
corpus: 'DS-REC-R v1 under USN_WORK_DIR and DS-GATE-C songs read-only through the owner wrapper (M1-R1); no corpus copy'
notes: 'Test command: scripts/check.sh. WP-M2-07, 12 and 19 are merged; links to closed issues do not block (M2-R4). No dependency on WP-M2-26/27: the report stamps the live-pitch method of the measured build, and a later method change re-runs TL-K6 as a diagnostic. DR-AD04 (rules v1 ADR) stays a cto decision after this report (§5 M2-C15).'
```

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

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links (M2-R4). Open chains: 07/12/19 (merged) → 28; WP-M2-34 MS1 → MS2 ∥ MS3 → MS4.

## 5. Coarse rows and their state

`Delivered` lists merged PRs. The remaining part with an open gate has no WP, no issue and no named files; it is cut by plan PR (GOV-DR15) when the gate opens (§6), takes the next free WP-M2 number and lists the C-ID in `absorbs`.

| ID | DR row: content | Delivered (merged PRs) | Cut as | Remaining coarse part → gate |
|---|---|---|---|---|
| M2-C01 | DR-N19: audio engine (ML-C18 L2) | partial: audio clock and output driver #291, capture #344, xrun events #341, calibration #296, #343, #361; measurement #476, start-burst fix #494, TL-K5 confirmation #511 (F fails in play) | WP-M2-07, 08, 31 | none |
| M2-C02 | DR-N20: product codec and song model (ML-C5 L3; KPI-02 F on corpus) | partial: codec #289, #324, song model #305, playback through the model #341, duet voice in the core #336, unplayable songs marked #372 | WP-M2-09, 10 | none |
| M2-C03 | DR-N21: timeline and presentation (ML-C1 L3) | partial: timeline #319, lyrics, highway and present trace #341, play screen #366, #379 | WP-M2-07, 08, 09 | none |
| M2-C04 | DR-N22: live pitch in product (ML-C2 L3) | partial: pitch detector #293, capture and live pitch #344, native MPM pitch and feedback #466, RC-SIM measurement #487 | WP-M2-11, 26, 27 | none |
| M2-C05 | DR-N23: scoring in product and baseline (ML-C3 L3:classic) | partial: rules v0 in the core #292, #326, highscores #364; baseline report #489, aligned replay #491, #498, tail cause #505 (TL-K6.D F fail, KPI-10 F pass, sigma_take, rho_take) | WP-M2-12 (rules v0), WP-M2-28 (baseline report: KPI-10, TL-K6, sigma_take, rho_take), WP-M2-32 (TL-K6.D tail cause) | rules v1 → DR-AD04 (cto decision, §5 M2-C15), M2-C04 delivered |
| M2-C06 | DR-N25: library v1 | partial: scan and index in the core #294, #338, song list #345, readiness reasons #372 | WP-M2-10, 13, 14 | none |
| M2-C07 | DR-N27: game flow loop (ML-C4 L3:loop) | partial: headless loop #323, session #321, #380, sing from the list #379, TL-K2.P measurement #477 | WP-M2-15, 16 | none |
| M2-C08 | DR-N28: German catalogue and KPI-09 check (ML-C22 L3:de) | partial: catalogues and locale switch #291 | WP-M2-17 | none |
| M2-C09 | DR-N29: ML-P1 exit pack, carrier of M2-X4 (qa) | — | — | whole row → the WPs of M2-C01..C08 and C13 merged and the coarse part of M2-C05 delivered |
| M2-C10 | DR-N24 creation: DS-REC-R v1 | tooling: WP-M2-03/04 | WP-M2-19 | none |
| M2-C11 | DR-N11 part 2 and DR-AD02: live-pitch evaluation on DS-REC-R, pitch-method ADR (research) | — | WP-M2-21 | none |
| M2-C12 | DR-N17: runtime L1 (DR-EX11 start), optional (research) | — | WP-M2-20 | none |
| M2-C13 | DR-M15: search and selection, KPI-06 | partial: sort and search core #306, product sort, search and controller operation with oracle tests #367, KPI-06 and KPI-04 measurement #448 | WP-M2-18 | none |
| M2-C14 | DR-M01..M05: ML-T2 F3 lane (research, implement) | strand L1 runs, assembly and export prototype, SP-K1/SP-K4 version 3 harness, ST1 L2 run, ST2 iterations (issue map) | WP-M2-22..25, 29, 30, 33; WP-M2-34 | product chain and quality → WP-M2-34 (ADR-0032, ADR-0033), which claims no L2 credit; DR-M01 rest: ML-C11 L2 credit → downstream SP-K2..K4 ≥ F with the selected stem, ST1 selection ADR (DR-AD05); DR-M02 L2 judgement and selection ADR → ML-D12 (ML-C11 L2 credited); DR-M03 L2 judgement on full DS-DEV and selection ADR → ML-D13 (ML-C11 L2 credited), admission of the aligner weights if selected (GOV-DR11; German model: BABEL terms); ordering of ML-D12/ML-D13 against the downstream criterion of ML-C11 L2 → cto decision before the cut; DR-M04 L2 → OQ-13 |
| M2-C15 | DR-AD02, DR-AD03, DR-AD04: decisions of the cto plan cycle, not WPs | — | — | DR-AD02 accepted (ADR-0031); DR-AD03 accepted (ADR-0030); DR-AD04 → rules-v1 ADR after the WP-M2-28 report (VM-09 (a)) and WP-M2-32; the draft consumes its values and is not cut before they exist (M2-R1) |

Open product issues outside the coarse rows: duet voice choice (#354), song video playback research (#387, DR-TE04).

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M2-RP5 | DR-AD04 accepted and M2-C04 delivered | Cut the rest of M2-C05; then M2-C09 once its gate holds | cto | [DERIVED DR-N23, DR-N29] |
| M2-RP8 | A WP-M2-34 MS2 or MS3 iteration stays below its minimum effect | Stop that strand (ADR-0013); re-plan the milestone order of WP-M2-34 | cto (GOV-DR15) | [DERIVED ADR-0013] |
| M2-RP9 | OQ-13 answered so that recognition is required for BZ1 | Cut DR-M04 L2 | cto (GOV-DR15) | [DERIVED DR-M04, ML-D14] |
| M2-RP10 | WP-M2-34 MS2 and MS3 ended, or ML-C11 L2 credited, or the ML-D12 ordering decided (§5 M2-C14) | Cut the L2 parts of M2-C14 (DR-M01 rest, DR-M02, DR-M03) whose gates then all hold | cto (GOV-DR15) | [DERIVED ML-R5, ML-D12, ML-D13] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD02: ADR-0031; DR-AD03: ADR-0030; cut conventions ADR-0026; song preparation architecture ADR-0032; weights admission ADR-0033 |
| Open questions | OQ-13 gates DR-M04 L2 (§5); none added |
| Risks | R-35 in WP-M2-28; R-02, R-05, R-06, R-24 in WP-M2-34 (MS2, MS3) |
| Technical debt | TD-001 paid by WP-M2-12 |
