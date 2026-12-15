---
id: milestone-04
title: Operational plan M4 – auto-prepared offline play on the dev PC (ML-P3, join of the classic and F3 tracks); partial cut, re-planned after M4-RP1/RP2
status: approved
version: 0.2
date: 2026-12-15
depends_on: [milestone-03, maturity-levels, metrics, development-roadmap, strategic-roadmap, governance, process, ADR-0013, ADR-0015, ADR-0023, ADR-0026, ADR-0032, ADR-0033, ADR-0034, ADR-0035, ADR-0039, ADR-0040]
traces: [ML-P3, AC-P3, ML-A4, ML-A7, SR-DP03, SR-H2, SR-SY-P3, DR-M20, DR-M21, DR-INT09, DR-N31, DR-DEP03, OQ-16, GOV-P2, GOV-P5, GOV-HQ9, GOV-RG3, GOV-OB1, GOV-DOR1..5]
prefix: WP-M4-
---

# Operational plan M4

SSOT for M4 scope and cut. Current milestone since the M3 exit PR moved the pointer (PL-4, [exit-M3](../evidence/reports/exit-M3.md)). Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (PL-1, ADR-0026) and are not restated; cut rule M2-R1 / M3-R1 and WP size per GOV-P5. Version 0.2 (PL-5, GOV-FB6): WP-M4-01..05 are closed; M4-RP1 and M4-RP2 fired and SR-DP03 is decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); WP-M4-06..09 are cut from M4-C07 and M4-C08. `milestone-04-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; [milestone-04-issue-map.md](milestone-04-issue-map.md) = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M4-00 | Partial cut, triggered by M3-RP4 / PL-3: M3 has only the serial chain #598 → #673 → #674 left, the coarse rows M3-C03..C06 are gated, and the owner gate does not hold other work (GOV-RG3). M4 takes DR-M20 and DR-M21 (ML-P3, DR-INT09, AC-P3), the four coarse rows of M3 (§5) and the ADR-0034 note of M3 §7. | [DERIVED PL-3, M3-RP4, GOV-RG3] |
| M4-R1 | Cut rule M3-R1 applies: a row or separable part is cut only when every input exists or is a WP or open issue linked as blocked-by; an open gate keeps it coarse (§5) with the gate named. | [DECISION ADR-0026 cut rules, applied] |
| M4-R2 | M1-R1..R6 apply to every WP. WPs carry no `hq:hold` (GOV-HQ9) and are sequenced by blocked-by links. Backlog `issue_kind`: qa for qa WPs, research for research WPs, none for implement. | [DERIVED GOV-HQ9, M1-R4] |
| M4-R3 | `priority`: P0 = on the path to an M4 exit condition; P1 = needed by M4 but not on the critical path; P2 = optional. | [DECISION ADR-0026, adapted] |
| M4-R4 | Evidence on the preparation chain uses DS-DEV and the lyric-free aggregates only; no DS-HO song is read before the ML-P3 held-out run (KPI-G40, ADR-0012). F3 experiments declare the ADR-0013 fields in the WP. | [DERIVED ADR-0012, ADR-0013] |
| M4-R5 | Open product issue [#589](https://github.com/naturelle137/UltraStar-nova/issues/589) (prepared-song quality) runs outside the cut; its remainder is M4-C04. | [DERIVED M3-R4] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M4-D1 | Name / target | M4 – auto-prepared offline play on the dev PC: ML-P3 (internal milestone, never a release: maturity-levels.md ML-P3). The classic track (ML-P1, ML-P2) and the F3 evidence track join here (ADR-0015). | [DERIVED ML-P3, ADR-0015] |
| M4-D2 | Scope (DR rows) | DR-M20: DR-EX12, DR-AD07/AD08, SP-K6 with DS-REC-I, readiness v1 (DR-EX13, DR-AD09), runtime ADR (DR-AD06). DR-M21: MD1 integration, auto entries, scoring `:auto`, correction path (DR-INT09). Cut: §3. Coarse: §5. | [DERIVED DR §13] |
| M4-D3 | Critical path | Done: SP-K6.S baseline (WP-M4-04), composition and representation (WP-M4-05, ADR-0039), redirect (ADR-0040). Now: contour scoring `:auto` (WP-M4-06) → auto entries in the library (WP-M4-07) → correction path (WP-M4-08) → L3@MD1 credits (M4-C08) → AC-P3 held-out run (M4-C09). Parallel, outside the path: SP-K6.R on DS-REC-I (M4-C06) confirms or reverts the redirect. | [DERIVED ADR-0040, SR-SY-P3] |
| M4-D4 | Owner inputs | [owner-bundle-04.md](owner-bundle-04.md): nothing blocks an agent. ML-P3 has no owner gate (ML-R7, GOV-RG3). | [DERIVED GOV-OB1, GOV-HQ4] |
| M4-D5 | Player-visible increments | WP-M4-01..05: none (the product already prepares a plain audio file on demand, ADR-0032, WP-M2-34 MS1/MS4). WP-M4-06..08: the three increments of ML-P3: auto songs are scored in the named contour mode, auto songs are library items with readiness and verdict, a prepared song can be corrected as classic .txt. | [DERIVED ML-P3, ADR-0040] |

### 1.2 Independent-performance source (DR-N31, DR-DEP03, OQ-16) – checked before planning

| ID | Finding | Consequence | Marker |
|---|---|---|---|
| M4-S0 | The dataset part of DR-N31 is done and negative: no checked dataset combines classic song data, an original mix and ≥ 2 takes per singer-song ([FSS-04](../development/research/free-songs-shortlist.md); OQ-16 row: GOV-HQ4 condition met). Limits of the search: the owner's corpus titles were not matched against any dataset; DAMP/Smule, OpenSinger, M4Singer, Opencpop and the Children's Song Dataset were not covered. | The fallback of DR-DEP03 applies: owner takes per VM-07. SP-K6 without them has no Q anchor (sigma_take exists only for synthetic voice, R-35). | [SOURCE OQ-16, FSS-04] |
| M4-S0a | The second part of DR-N31 (owner package: song list, steps, recording tool, consent text) does not exist yet. It is built by WP-M4-01 without any owner answer. The ask to record about 3 h is OB-04.1 in the owner bundle, never work an agent waits for (GOV-HQ4). | Until the takes exist: DS-REC-R and DS-SYN proxies, SP-K6.S (WP-M4-04) as the synthetic end-to-end check; ML-C15 L2 stays open (M4-C06). | [DERIVED DR-DEP03, GOV-HQ4, GOV-OB1] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M4-S1 | ML-P3 is not reachable with the WPs of §3: it requires ML-T2, and ML-T2 is open: SP-K2 0.702 against F 0.90, SP-K3 61.1 ms against 36 ms, SP-K4 0.08..0.12 against 0.80 with the selected stem; ML-C11 L2 is rejected ([ADR-0035](../decisions/0035-st1-selection.md), [st1-downstream-l2](../evidence/reports/st1-downstream-l2.md)); the WP-M2-34 strands MS2/MS3 were stopped under ADR-0013 (M2-RP8). WP-M4-04/05 measured the end-to-end gap (SP-K6.S median 0.535, no composition arm reaches the minimum effect, ADR-0039); SR-DP03 is decided as the partial redirect ML-A4 (ADR-0040): auto songs are scored by contour scoring, ML-T2 is not reached and is not required by M4-X1. AC-P3 row 3 (SP-K2..K4 F on held-out) is not rescoped by this plan: the generated notes still drive display, and M4-C09 judges the row with the redirect on record. | [DERIVED ML-P3, ADR-0013, ADR-0039, ADR-0040] |
| M4-S2 | SP-K6 against independent takes (ML-C15 L2, AC-P3 row 2) waits for the owner takes (OB-04.1); M4-C06. Exit M4-X2 and M4-X4 stay open until the takes exist or AC-P3 row 2 is rescoped by plan PR (cto; a CEO decision request if the takes are still missing when M4-C09 is due). At M4-RP1 (2026-12-15) they are missing: USN_WORK_DIR/ds-rec-i holds songs.json and songs.txt, no takes; the redirect continues on the reversible default and holds no other work (GOV-RG3, ADR-0040). | [DERIVED OQ-16] |
| M4-S3 | Lyrics source policy (OQ-13) is unanswered; recognition (ML-C14 L2+) and the TL-K1 headline stay at the accepted default V0..V2 (M4-C03). | [DERIVED OQ-13] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M4-X1 | Met by the recorded redirect: SR-DP03 decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); AC-P3 rows 1 and 2 rescoped by plan PR (metrics.md: scoring mode of auto songs, TL-K1 counting). Revisited only by the confirm-or-revert trigger SP-K6.R on DS-REC-I (M4-C06). | WP-M4-04, 05, M4-RP2, ADR-0040 | [SOURCE SR-DP03, SR-H1] |
| M4-X2 | AC-P3 rows 1–7 as rescoped pass in RC-DEV (TL-K1 measured with the reduced share, SP-K7 F, SP-K6.R F in the shipped scoring mode, SP-K2..K4 F, KPI-07 green, oracle thresholds fixed before the held-out run, user-flow demo with CI fixture audio); required levels of ML-P3 credited (ML-C3 L3:auto read as contour mode). | WP-M4-03, 06..09, M4-C06, C08, C09 | [SOURCE AC-P3, ML-P3] |
| M4-X3 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason; registers, TD rows and ADR triggers reviewed (GOV-RK1, GOV-TD3, GOV-AD2). | M4-C09 | [DERIVED GOV-AC4] |
| M4-X4 | Exit PR (GOV-V3, GOV-RV3) with `docs/evidence/reports/exit-M4.md`. No owner gate (GOV-RG3). | M4-C09 | [DERIVED PL-4] |

## 3. Work packages

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

WP-M4-NN = this plan. Issues: [milestone-04-issue-map.md](milestone-04-issue-map.md). WP-M4-01..05 are closed (cut 2026-12-14); WP-M4-06..09 are cut by this version (2026-12-15, M4-R1: every input exists, checked in the repo; the contour persistence WP-M4-06 needs is part of that WP). No open M3 issue exists at the cut; WP-M4-06..09 touch the scoring crate, the library list and the result screen and run through the product's own host lock rules (RC-SIM only where a WP measures resources; none does).

| WP | Title | Size | Kind | Prio | Crit | Strand | DR row | Depends on |
|---|---|---|---|---|---|---|---|---|
| WP-M4-01 | Owner recording package for DS-REC-I: song list, recording command, German steps, consent text (VM-07) | S | implement | P1 | no | F1×F3 | DR-N31 (OQ-16, DR-DEP03) | — |
| WP-M4-02 | Re-derive the SP-K2..K4 candidate values under scoring rules v1 (ADR-0034 note) | S | research | P1 | no | F3 | DR-M20 (ADR-0034 note, VM-08, VM-10) | — |
| WP-M4-03 | Verify readiness states under failure injection (KPI-07, VM-12) on the product's real preparation worker | S | qa | P1 | no | F2×F3 | DR-M20 (DR-EX13 real part), DR-M21 (ML-C9) | — |
| WP-M4-04 | Measure SP-K6.S of the product's preparation chain on DS-DEV under rules v1 | S | qa | P0 | yes | F3 | DR-M20 (SP-K6.S end to end), AC-P3 row 2 (synthetic part) | — |
| WP-M4-05 | Compare pipeline compositions (mix vs stem input, sequential vs joint, note-informed alignment) and decide DR-AD07 and DR-AD08 | M | research | P0 | yes | F3 | DR-M20 (DR-EX12, ML-F10, DR-AD07, DR-AD08) | WP-M4-02, WP-M4-04 |
| WP-M4-06 | Score auto-prepared songs by contour scoring (`:auto`, SP-F5) and show the reduced mode to the player | M | implement | P0 | yes | F1×F3 | DR-M21 (scoring `:auto`, ADR-0034 change), ADR-0040 | — |
| WP-M4-07 | Auto-prepared songs as first-class library items: verdict and mode shown, result persisted and reused, flagged songs playable and scorable | M | implement | P0 | yes | F2×F3 | DR-M21 (auto entries, ML-C6/C9 L3:auto part) | WP-M4-06 |
| WP-M4-08 | Correction path for auto songs: export the prepared song as classic .txt, re-import the edited file, score it as classic (ML-A7) | M | implement | P1 | no | F1×F3 | DR-M21 (correction path) | WP-M4-07 |
| WP-M4-09 | Readiness contract v1, state-transition part (DR-AD09): decide the open points of RDY-41 on the evidence of WP-M4-03 | M | implement | P1 | no | F2×F3 | DR-M20 (DR-AD09, DR-EX13 closed part) | WP-M4-06 |

### 3.2 WP details

#### WP-M4-01 Owner recording package for DS-REC-I: song list, recording command, German steps, consent text (VM-07)

```yaml
id: WP-M4-01
size: S
kind: implement
priority: P1
traces: DR-N31, DR-DS03, DR-DEP03, OQ-16, VM-07, DS-REC-I, SP-K6, ML-C15, R-13, R-35, GOV-HQ4, GOV-OB4
goal: 'The dataset search of OQ-16 is negative (FSS-04), so the owner takes of VM-07 are the source of DS-REC-I: after this WP the owner can record them on the dev PC from one German page and one command, and nothing waits for an owner answer to build it.'
files:
- 'tools/src/usn/dsreci.py (new) and tools/tests: song pick from the lyric-free corpus manifest, take recorder with count-in click, take manifest with consent record and hashes, validator'
- 'docs/gate/ds-rec-i/README.md (new, German: steps, effort, consent text); docs/README.md map row; tools/README.md section'
- 'docs/registers/open-questions.md OQ-16 row (package location); docs/development/research/free-songs-shortlist.md FSS-04 last paragraph'
acceptance:
- 'The song list is generated by one command from the corpus manifest into USN_WORK_DIR: at least 20 solo songs that have classic data and an original mix, mixed registers and languages, DS-HO membership stated per KPI-G40 and the recording of DS-HO songs declared in the held-out ledger as no tuning use (the takes are an input of SP-K6 only); the repo holds no titles, lyrics or audio (check.sh guards stay green)'
- 'The recorder writes 48 kHz mono dry WAV takes with a count-in click aligned to song time, the singer hears the original on closed headphones; the manifest records consent per singer (scope: local evaluation only) and take hashes; the validator rejects wrong format, clipping, missing consent, fewer than 2 takes per singer-song or fewer than 4 deliberately poor takes, and bleed of the song into the take; tests run on synthetic takes (DS-REC-R voice)'
- 'The German page fits one sheet, states the effort (about 3 h for 40 takes, GOV-OB4), the consent scope and where the files stay; nothing is sent to the owner by this WP (owner-bundle-04.md OB-04.1 carries the ask, the cto decides when)'
validation: 'GOV-RV1; ML-E1; scripts/check.sh.'
notes: 'Does not need an owner answer; the recording itself is owner work (OB-04.1) and is never a blocker for agents (GOV-HQ4).'
```

#### WP-M4-02 Re-derive the SP-K2..K4 candidate values under scoring rules v1 (ADR-0034 note)

```yaml
id: WP-M4-02
size: S
kind: research
priority: P1
traces: ADR-0034, ADR-0013, VM-08, VM-10, SP-K2, SP-K3, SP-K4, SP-K6.S, DR-EX06, ML-C12, ML-C13
goal: 'The VM-08 candidate values for SP-K2..K4 are derived under the scoring rules the product uses (v1, ±40 ms per-note tolerance), so ML-T2 evidence is judged against values that fit them.'
files:
- 'tools/src/usn/vm08.py (rules switch; v0 stays default for the old report to recompute byte for byte), tools/tests'
- 'docs/evidence/reports/vm-08-sensitivity-v2.md and .json (new)'
acceptance:
- 'The run of vm-08-sensitivity-v1 is repeated on DS-DEV with `--rules 1` and the same level grids, hop and bootstrap; candidate F and Q for SP-K2, SP-K3 (i) and (ii) and, where derivable, SP-K4, with 95 % CI and the difference to v1; non-additivity (V8-1) re-measured with the joint injection'
- 'The report states which metrics.md values would change and proposes them; it edits no threshold (VM-10: cto sets them in a separate metrics.md PR before any judged ML-T2 evidence, ML-R5); no DS-HO song is read (KPI-G40)'
- 'ADR-0013 fields in the PR: serves TL-P4 / BZ-10; hypothesis: the v1 tolerance loosens the timing candidates; metric SP-K2..K4 (diagnostic); decision rule: values from the margin crossing as in v1; timebox 1 job; fallback: keep the v1 values and note that they were derived under rules v0'
validation: 'GOV-RV1/RV2; ML-E2; scripts/check.sh.'
host_execution: 'Offline runs on RC-DEV (ADR-0012), corpus only through with-corpus; no RC-SIM claim except the resource profile of WP-M4-05 PR 2 (ADR-0018, ADR-0021, host lock).'
notes: 'ADR-0013 fields in acceptance.'
```

#### WP-M4-03 Verify readiness states under failure injection (KPI-07, VM-12) on the product's real preparation worker

```yaml
id: WP-M4-03
size: S
kind: qa
priority: P1
traces: KPI-07, VM-12, ML-C9, ML-F15, DR-EX13, DR-IF03, DR-AD09, RDY-27..RDY-39, ADR-0032, OQ-12, ML-E5
goal: 'Every VM-12 scenario of KPI-07 ends in the specified state with the specified fallback offer on the real worker, with no crash, so the readiness contract v1 (DR-AD09) is decided on product evidence.'
files:
- 'product/tests/test_prepare.py, readiness_probe.gd, queue_probe.gd (extend: failure injection through the worker launcher), product/prep tests'
- 'tests/conformance/readiness (reuse the cases; new product adapter if needed), tools/src/usn/readyconf.py'
- 'docs/evidence/reports/kpi-07-product.md (new)'
acceptance:
- 'Scenarios: decode failure, stage crash, timeout, worker OOM, missing lyrics, low confidence, cancellation, restart during preparation, cache corruption; each against the product through its control interface, expected states and offers taken from readiness-semantics.md (RDY rows), not from the product''s output'
- 'Differences between the conformance reference (`usn.readiness`) and the product are listed per RDY row; each defect found opens an issue with severity, the open points of RDY-41 are listed for DR-AD09 and decided by none here'
- 'The suite runs in scripts/check.sh without models (stub worker) and on the host with the installed worker; ML-C9 L2:auto is proposed for the state-transition part only, the SP-K7 part waits for ML-C15 L2 (M4-C06)'
validation: 'GOV-RV3; ML-E5; scripts/check.sh.'
host_execution: 'Host run of the installed worker for states only; resource figures are not claimed.'
notes: 'Host run of the real worker follows the RC-SIM rules only where it measures resources; this WP measures states.'
```

#### WP-M4-04 Measure SP-K6.S of the product's preparation chain on DS-DEV under rules v1

```yaml
id: WP-M4-04
size: S
kind: qa
priority: P0
traces: SP-K6, VM-08, ADR-0034, ADR-0035, ADR-0013, ML-C15, ML-C12, ML-C3, AC-P3 row 2, DS-DEV, DS-SYN, KPI-G42
goal: 'One end-to-end number exists for the current chain: the score a perfect performance of the prepared song data earns against the hand-made chart (SP-K6.S), the binding product check that SP-K2..K4 only approximate (metrics.md note after VM-08).'
files:
- 'tools/src/usn (scoring, degrade, vm08 reuse; a runner that scores the DS-SYN perfect performance of the prepared notes against the hand-made chart under rules v1), tools/tests'
- 'docs/evidence/reports/sp-k6s-chain-v1.md and .json (new)'
acceptance:
- 'On all 275 single-voice DS-DEV songs of st1-downstream-l2, the chain of ADR-0035 (Spleeter, pYIN contour, product pairing, assembly, KPI-16 re-import) prepares the song; per song the ratio SP-K6.S = score of the perfect performance of the generated notes against the reference chart over the maximum, rules v1, with the stamps of KPI-G42; median, share of songs at or above the VM-08 F margin 0.90 (theta_a of the TL-K1 oracle) and macro CI (song bootstrap, KPI-G08)'
- 'Per-song ratio against SP-K2 and SP-K3 of the same song, so the report says which of them the score follows; false positives of the generator (notes outside the reference, instrumental and live sections) reported with recall, on the songs where #589 found instrument parts'
- 'Aggregates only, no lyrics, no per-song rows in the repo; no DS-HO song (KPI-G40); the result is a baseline for WP-M4-05 and judges nothing: no L2 credit, no threshold edited'
validation: 'GOV-RV2/RV3; ML-E2; scripts/check.sh.'
host_execution: 'Offline runs on RC-DEV (ADR-0012), corpus only through with-corpus; no RC-SIM claim except the resource profile of WP-M4-05 PR 2 (ADR-0018, ADR-0021, host lock).'
notes: 'Measured offline on RC-DEV; resource figures are not claimed.'
```

#### WP-M4-05 Compare pipeline compositions (mix vs stem input, sequential vs joint, note-informed alignment) and decide DR-AD07 and DR-AD08

```yaml
id: WP-M4-05
size: M
kind: research
priority: P0
traces: DR-EX12, ML-F10, DR-AD07, DR-AD08, ADR-0039, ADR-0013, ADR-0023, ADR-0032, ADR-0033, ADR-0034, ADR-0035, SP-K2, SP-K3, SP-K4, SP-K6, SP-K9, ML-C15, TD-004
goal: 'The composition of the preparation pipeline and the song-data representation are chosen from product-level evidence, and the next ADR-0013 redirect for the stopped F3 strand is named.'
files:
- 'experiments/DR-EX12-composition/ (new, ADR-0022; README with rules committed before scoring)'
- 'docs/decisions/0039-pipeline-composition.md (new ADR; DR-AD07, DR-AD08)'
- 'docs/evidence/reports/dr-ex12.md (new); docs/registers/open-questions.md (OQ-08, OQ-14 rows removed)'
acceptance:
- 'Milestone PR 1: rules committed first (ADR-0013: hypothesis, SP-K6.S of WP-M4-04 as the deciding metric, SP-K2..K4 as diagnostics with the values of WP-M4-02, minimum effect size fixed by the cto before the run, timebox 2 jobs, fallback: simplest sequential pipeline, ML-F10); comparison on DS-DEV with mix vs stem input and sequential vs joint, paired song-level CI'
- 'Milestone PR 2: note-informed alignment and lyric-informed note formation (st2-iter3 `=rsyl` lever) on the songs of PR 1; candidates without admitted weights run eval-only (ADR-0023) and are marked so; summed resource profile of the winner in RC-SIM LC-0 (SP-K9, t_SIM as in the Hotel California evidence) for the gate of ML-C20 L2'
- 'The ADR records the composition, the representation (default: in-memory model, classic .txt only as import/export) and the ADR-0013 verdict per iteration; below the minimum effect the strand stays stopped and the report names the redirect for the cto (SR-DP03: ML-A2..A4, ML-A8, or continue); no held-out song (KPI-G40); no L2 credit'
validation: 'GOV-RV1/RV2; ML-E2; scripts/check.sh.'
host_execution: 'Offline runs on RC-DEV (ADR-0012), corpus only through with-corpus; no RC-SIM claim except the resource profile of WP-M4-05 PR 2 (ADR-0018, ADR-0021, host lock).'
notes: 'ADR-0013 fields: serves TL-P4 / BZ-10; hypothesis DR-EX12; decision rule and timebox above; metric SP-K6.S.'
```

#### WP-M4-06 Score auto-prepared songs by contour scoring (`:auto`, SP-F5) and show the reduced mode to the player

```yaml
id: WP-M4-06
size: M
kind: implement
priority: P0
traces: ADR-0040, ADR-0034, ADR-0039, SP-F5, ML-A4, ML-C3, ML-C15, SP-K6, KPI-10, DR-INT09, DR-IF08, DR-SUB03, RDY-10, TL-K1
goal: 'A song the product prepared from plain audio is scored in the declared contour mode, and the player sees on the song and on the result screen that the score is a reduced-mode score; classic songs keep rules v1.'
files:
- 'tests/conformance/scoring/SPEC.md (contour mode of `:auto`: per-tick reference pitch from the persisted contour of the prepared vocal stem, octave-folded 1.0 semitone and ±40 ms as ADR-0034, unvoiced reference ticks outside the maximum, segments[] and confidence flags excluded and reported as in v1), new golden cases, tools/src/usn/scoring.py (`--mode contour`) and tools/tests; the SP-K6.S:c runner of ADR-0040 item 2'
- 'product/prep (the worker persists the contour of the lead-gated stem in the store entry next to song.txt and prep.json, with the stamp; today only the notes are stored), product/core/crates/scoring, usn-core prepare/songlist/session (mode selection by song origin, flag `SCORING_CONTOUR` and verdict `playable-reduced`, result and highscore carry mode and rule version), product/godot (song screen label, result screen label, German strings in the catalogue)'
- 'docs/decisions/0034-scoring-rules-v1.md (reduced / `:auto` row changed in place: contour mode for auto songs; flagged segments as before), docs/decisions/README.md row if the title changes'
acceptance:
- 'The reference (usn.scoring) and the product pass the new golden cases; KPI-10 holds in contour mode on the DS-SYN families (strictly monotone in graded error, silence 0); the mode is selected by song origin, never by a user setting; a classic song and its rules-v1 cases stay byte for byte unchanged'
- 'A scripted flow with CI fixture audio (synthetic audio generated at test time): drop an audio file, prepare, sing a synthetic take, result screen shows the contour label and the score; the same flow on a classic fixture shows no label. Frontend: the app runs and the PR carries screenshots of the song screen and the result screen'
- 'Checked on at least one real DS-DEV song through with-corpus against its hand-made chart: range, octave jumps and text shown on the play screen (lead gate and clean-up as shipped); a DS-SYN perfect performance of the hand-made chart scores against the generated contour, SP-K6.S:c reported on the 275 DS-DEV songs of WP-M4-04 (aggregates only, no lyrics, no DS-HO song, KPI-G40) as the baseline of the TL-K1 oracle (a) under ADR-0040; no threshold edited, no L2/L3 credit (ML-C3 L3:auto is credited by M4-C08)'
- 'F1 acceptance of the mode (ML-C3, ML-A4): the label texts, the rule text and the comparability statement (contour scores are not ranked against note scores, ADR-0034 highscore rule) are in the PR; ML-A4 in maturity-levels.md is not changed by this WP'
validation: 'GOV-RV1/RV2; ML-E1, ML-E2; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Corpus checks offline on RC-DEV through with-corpus (ADR-0012); no RC-SIM claim.'
notes: 'Input check at the cut: the scoring crate, SPEC, cases-v1, usn.scoring and the pYIN contour of the worker exist; the contour is not yet persisted (part of this WP). Blocks WP-M4-07 and WP-M4-09.'
```

#### WP-M4-07 Auto-prepared songs as first-class library items: verdict and mode shown, result persisted and reused, flagged songs playable and scorable

```yaml
id: WP-M4-07
size: M
kind: implement
priority: P0
traces: DR-M21, DR-INT09, ML-C6, ML-C9, ML-C15, ML-C16, ML-A4, ADR-0032, ADR-0036, ADR-0040, KPI-03, KPI-04, KPI-06, RDY-10, RDY-20, RDY-35
goal: 'A plain audio file in the song folder is a library item like a classic song: it shows its readiness state and, once prepared, verdict and scoring mode, is found by search and filters, keeps its prepared result across restarts and rescans, and a song flagged reduced can still be played and scored under WP-M4-06.'
files:
- 'product/core/crates/library, usn-core songlist/prepare (entry identity of an audio-only file across scan, preparation, restart and rescan; title and artist from the file tags where present, else the file name; store entry reused by key, never rewritten while valid), product/godot/library (row and panel: state, verdict, flags, mode)'
- 'product/tests (scan, restart and rescan with a prepared store; search and filter find the auto entry; flagged song start), tests/conformance/readiness cases only where a state row changes'
- 'docs/evidence: none; the PR carries the checks'
acceptance:
- 'After preparation the entry is found by title and artist search and by the filters of KPI-04/06 with the same code path as a classic entry; a rescan and an app restart keep state, verdict and result without preparing again (store key unchanged, no rewrite); a corrupt or invalidated store entry falls back to the states of readiness-semantics.md (RDY rows), never to a silent re-preparation of a valid one'
- 'A song with `playable-reduced` and its flags is listed with the verdict and flags, can be started and is scored in the mode of WP-M4-06; a failed or fallback-offered song shows the offers of the readiness contract and no score start; scripted flow with CI fixture audio, controller-operable (KPI-08 suite green)'
- 'Frontend: the app runs and the PR carries screenshots of the list (unprepared, preparing, prepared, reduced, failed). A preparation change is not part of this WP; if it touches the chain, the real DS-DEV song check of WP-M4-06 is repeated'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim (library scale and TL-K8 belong to ML-P4).'
notes: 'Takes the library part of M4-C08. ML-C6/C9 L3:auto are credited by M4-C08, not here.'
```

#### WP-M4-08 Correction path for auto songs: export the prepared song as classic .txt, re-import the edited file, score it as classic (ML-A7)

```yaml
id: WP-M4-08
size: M
kind: implement
priority: P1
traces: ML-A7, SP-F8, SP-A4.3, SP-A4.4, ADR-0020, ADR-0039, ADR-0040, ML-C15, KPI-16, KPI-G20, DR-INT09
goal: 'A player who finds a prepared song wrong can export it as a classic .txt, edit it in an external editor, put it back, and the song then plays and scores as a classic song.'
files:
- 'product/core/crates/corrections (wire the existing export and re-import into usn-core and usn-gdext; identity binding SHA-256 as implemented), product/core/crates/usn-core (export action: writes `<audio stem>.txt` next to the audio file only on the explicit user action, never overwrites, refuses a read-only folder with a catalogue reason), library scan (a classic .txt that belongs to an audio file replaces the auto entry of that file)'
- 'product/godot (action in the song panel for a prepared song, German strings, result text), product/tests'
- 'docs/evidence: none; the PR carries the checks'
acceptance:
- 'Export of a prepared song produces a .txt that the classic codec reads without a chain error (KPI-16 path) and that references the audio; the song folder is written only by this action; an existing .txt is never overwritten'
- 'An edited .txt placed next to the audio is imported by the normal scan, the auto entry for that audio file disappears, the song plays and is scored in rules v1 as a classic song (no contour label); a re-import that does not match its export identity is handled as a classic import, not as a correction of the prepared model (ADR-0020); a corrected song is a manual intervention and is marked out of the TL-K1 count (KPI-G20)'
- 'Scripted flow with CI fixture audio; frontend: the app runs, screenshots of the action and the result in the PR; one real DS-DEV song through with-corpus: export, change one note, re-import, score (range, octave jumps and text on the play screen as exported)'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'Takes the correction path of M4-C08. Minimal in-game adjustments (global offset, tempo/gap, SP-A4.3) are not in this WP. Depends on WP-M4-07 for the library entry.'
```

#### WP-M4-09 Readiness contract v1, state-transition part (DR-AD09): decide the open points of RDY-41 on the evidence of WP-M4-03

```yaml
id: WP-M4-09
size: M
kind: implement
priority: P1
traces: DR-AD09, DR-EX13, OQ-12, RDY-10, RDY-13, RDY-21, RDY-37, RDY-41, KPI-07, ML-C9, ML-F15, ADR-0032, ADR-0040, kpi-07-product
goal: 'The readiness contract v1 fixes the states, reasons, flags and offers the product really supports, including the reduced verdict of ADR-0040, so ML-C9 L2:auto can be credited for the state-transition part and library and worker implement one contract.'
files:
- 'docs/decisions/00NN-readiness-contract-v1.md (new ADR, next free number, authority cto per DR-AD09; open points of RDY-41 from docs/evidence/reports/kpi-07-product.md §4: offer eligibility and order, retry limits and recovery persistence, cancellation and event precedence, unknown-version migration (RDY-37), reason and flag granularity, reduced modes and the whole-song contract), docs/development/research/readiness-semantics.md (the rows the decision changes; draft status removed where decided), docs/development/development-roadmap.md DR-AD09 row'
- 'tests/conformance/readiness (cases follow the decided rows), tools/src/usn/readiness.py and readyconf.py, product/core/crates/readiness and usn-core prepare where the product differs from the decided rows, product/tests/test_readiness_failure.py'
- 'docs/registers/open-questions.md OQ-12 (narrowed to the SP-K7 part, remains open), docs/evidence/reports/kpi-07-product.md only if a result changes'
acceptance:
- 'Each open point of RDY-41 named in kpi-07-product §4 has a recorded decision with its reason; where the decision is "playable / not playable plus reason" (ML-F15 fallback) the ADR says which rows fall back; the flag `SCORING_CONTOUR` and the verdict `playable-reduced` for contour-scored auto songs (ADR-0040 item 2) are rows of the contract'
- 'The conformance cases, the reference and the product agree row for row; the KPI-07 suite is green without a defect row (scripts/check.sh, stub workers); the installed worker is run on the host for states only'
- 'ML-C9 L2:auto is proposed for the state-transition part only; the SP-K7 part (false-ready rate) stays open behind M4-C06 and keeps OQ-12 open in that narrowed form; no held-out song, no threshold edited'
validation: 'GOV-RV1/RV3; ML-E5; scripts/check.sh.'
host_execution: 'Host run of the installed worker for states only; resource figures are not claimed.'
notes: 'Takes the state-transition part of M4-C07. Depends on WP-M4-06 only for the verdict and flag of the contour mode.'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links. Closed: 01..05. Open chains: 06 → 07 → 08; 06 → 09. WP-M4-06 has no open dependency. Evidence tracks outside the chains: M4-C06 (owner takes) confirms or reverts ADR-0040; M4-C02 is superseded as a gate by the redirect (§5).

## 5. Coarse rows

No WP, no issue, no named files; cut by plan PR (GOV-DR15) when the gate opens, taking the next free WP-M4 number. M4-C01..C04 are the rows M3-C03..C06 taken over. M4-C07 and M4-C08 are reduced to what stays coarse after WP-M4-06..09; M4-C02 and M4-C05 are restated under the redirect.

| ID | DR row: content | Gate |
|---|---|---|
| M4-C01 | AT-03 device-level evidence (KPI-01.RTL, TL-K6.L, TL-K5 on the device path; from M3-C03) | OQ-18 answered (one cable); not asked while AT-02 is not stalling work (GOV-HQ4) |
| M4-C02 | DR-M02, DR-M03: L2 judgements and selection ADRs for ST2 and ST3-A, including the lyric-informed note formation of st2-iter3 (from M3-C04) | ML-C11 L2 credited, currently rejected; a new redirect or revert of ADR-0040 (M4-C06 note-level result); aligner weights admitted (ADR-0033 admits none). No work while ADR-0040 stands |
| M4-C03 | DR-M04 L2: lyrics recognition (from M3-C05) | OQ-13 requires recognition |
| M4-C04 | F3: lead-vocal isolation for live recordings (remainder of #589, DR-EX07 candidates; from M3-C06); also the only evidenced lever on note-level error (ADR-0039 item 4) | CEO admission of the KARA2 student weights ([third-party](../legal/third-party.md): eval-only until then); #589's remaining scope stated |
| M4-C05 | DR-AD06 runtime ADR and ML-C20 L2: CPU performance and optional iGPU path of the selected chain, licence admission | at least one strand at L2 (ML-D26); the summed profile of WP-M4-05 PR 2 exists (dr-ex12-pr2-profile); the gate is a strand at L2, which the redirect does not credit: stays coarse |
| M4-C06 | ML-C15 L2: SP-K6 on DS-REC-I against classic data (AC-P3 row 2 input), SP-K7 measured with the readiness verdict, DR-AD07 data-model ADR confirmed; the SP-K6.R note-level result is the confirm-or-revert trigger of ADR-0040 | owner takes recorded (OB-04.1, WP-M4-01 package); ML-C3 L2:classic holds (met) |
| M4-C07 | DR-AD09 remainder: SP-K7 part (false-ready rate, closes OQ-12) and ML-C9 L2:auto credit (state-transition part: WP-M4-09) | ML-C15 L2 (M4-C06) |
| M4-C08 | DR-M21 remainder: the L3@MD1 credits (ML-C3 L3:auto read as contour mode, ML-C6/C9 L3:auto, ML-C11..C13/C15/C16 L3@MD1) and the ML-A4 F1 acceptance record; the auto entries, scoring `:auto` and correction path are WP-M4-06..08 | WP-M4-06..08 merged; M4-C06 result or its absence stated; ML-C15 L2 for the L3 credit of ML-C15 |
| M4-C09 | AC-P3 evidence and ML-P3 exit pack: held-out run on DS-HO (RSS-0, ledger KPI-G40), TL-K1 via SP-K7 with the reduced share reported separately (ADR-0040 item 2), SP-K2..K5, TL-K3.G/K4.G, oracle thresholds fixed first (provisional values frozen, AC-P3 row 6; OQ-20 stays on its fallback), user-flow demo, CI test with freely licensed fixture audio, `exit-M4.md` | M4-C06..C08 merged and the plan frozen by M4-RP1 |

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M4-RP1 | WP-M4-04 and WP-M4-05 merged. **Fired 2026-12-15.** | Done by this version: M4-C02 stays gated (no work under ADR-0040), M4-C05 stays coarse, M4-C08 cut as WP-M4-06..08, M4-C07 cut as WP-M4-09 (state-transition part), SR-DP03 decided (ADR-0040) | cto (GOV-DR15) | [DERIVED ADR-0013] |
| M4-RP2 | WP-M4-05 shows the stopped F3 strand below its minimum effect, or ML-F6/ML-F7 failed after the ADR-0013 redirect order. **Fired 2026-12-15** (dr-ex12: no arm reaches +0.03). | Done: SR-DP03 decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); ML-A1 not requested | cto | [SOURCE SR-DP03, ML-A1] |
| M4-RP3 | OB-04.1 answered: takes exist under USN_WORK_DIR (not yet at 2026-12-15) | Cut M4-C06; its note-level SP-K6.R result confirms or reverts ADR-0040 | cto | [DERIVED OQ-16, ADR-0040] |
| M4-RP4 | OQ-13 answered, or a lead/backing model with disclosed training data admitted | Cut M4-C03 or M4-C04 | cto | [DERIVED OQ-13, #589] |
| M4-RP5 | Exit PR of M3 merged | The M3 exit PR moves the "current milestone" pointer to M4 (PL-4); re-check §3 against the then-open issues | cto | [DERIVED PL-4] |
| M4-RP6 | Fewer executable WPs than HQ `issue_buffer` and none can be cut | Next plan or re-cut (PL-3) | cto | [SOURCE PL-3] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD07, DR-AD08 (ADR-0039, done); SR-DP03 (ADR-0040, done); ADR-0034 reduced mode change (WP-M4-06); DR-AD09 state-transition part (WP-M4-09), SP-K7 part (M4-C07); DR-AD06 (M4-C05) |
| Open questions | OQ-16 (WP-M4-01, M4-C06), OQ-12 (WP-M4-09 narrows it to the SP-K7 part, M4-C07 closes it), OQ-13 (M4-C03), OQ-18 (M4-C01); none added |
| Risks | R-13 (scoring-fit validation, WP-M4-01, 04, M4-C06), R-35 (synthetic voice only) |
| Technical debt | TD-004 paid by WP-M3-13 (M3); no new row |
| Third-party register | lead/backing weights (M4-C04; KARA2 not admitted); aligner weights (M4-C02) |
