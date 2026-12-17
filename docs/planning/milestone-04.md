---
id: milestone-04
title: Operational plan M4 – auto-prepared offline play on the dev PC (ML-P3, join of the classic and F3 tracks); partial cut, re-planned after M4-RP1/RP2/RP3 (partial)/RP6
status: approved
version: 0.3
date: 2026-12-17
depends_on: [milestone-03, maturity-levels, metrics, development-roadmap, strategic-roadmap, governance, process, ADR-0013, ADR-0015, ADR-0023, ADR-0026, ADR-0032, ADR-0033, ADR-0034, ADR-0035, ADR-0039, ADR-0040]
traces: [ML-P3, AC-P3, ML-A4, ML-A7, SR-DP03, SR-H2, SR-SY-P3, DR-M20, DR-M21, DR-INT09, DR-N31, DR-DEP03, OQ-16, GOV-P2, GOV-P5, GOV-HQ9, GOV-RG3, GOV-OB1, GOV-DOR1..5]
prefix: WP-M4-
---

# Operational plan M4

SSOT for M4 scope and cut. Current milestone since the M3 exit PR moved the pointer (PL-4, [exit-M3](../evidence/reports/exit-M3.md)). Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (PL-1, ADR-0026) and are not restated; cut rule M2-R1 / M3-R1 and WP size per GOV-P5. Version 0.3 (PL-5, GOV-FB6): WP-M4-01..09 are closed; SR-DP03 is decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); M4-RP3 fired partially and M4-RP6 fired: WP-M4-10..12 are cut from M4-C06 (pilot), M4-C08 (ML-C6 L2:auto evidence) and M4-C09 (AC-P3 row 7), the rest stays coarse (§5). `milestone-04-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; [milestone-04-issue-map.md](milestone-04-issue-map.md) = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M4-00 | Partial cut, triggered by M3-RP4 / PL-3: M3 has only the serial chain #598 → #673 → #674 left, the coarse rows M3-C03..C06 are gated, and the owner gate does not hold other work (GOV-RG3). M4 takes DR-M20 and DR-M21 (ML-P3, DR-INT09, AC-P3), the four coarse rows of M3 (§5) and the ADR-0034 note of M3 §7. | [DERIVED PL-3, M3-RP4, GOV-RG3] |
| M4-R1 | Cut rule M3-R1 applies: a row or separable part is cut only when every input exists or is a WP or open issue linked as blocked-by; an open gate keeps it coarse (§5) with the gate named. | [DECISION ADR-0026 cut rules, applied] |
| M4-R2 | M1-R1..R6 apply to every WP. WPs carry no `hq:hold` (GOV-HQ9) and are sequenced by blocked-by links. Backlog `issue_kind`: qa for qa WPs, research for research WPs, none for implement. | [DERIVED GOV-HQ9, M1-R4] |
| M4-R3 | `priority`: P0 = on the path to an M4 exit condition; P1 = needed by M4 but not on the critical path; P2 = optional. | [DECISION ADR-0026, adapted] |
| M4-R4 | Evidence on the preparation chain uses DS-DEV and the lyric-free aggregates only; no DS-HO song is read before the ML-P3 held-out run (KPI-G40, ADR-0012). Exception: DS-REC-I songs that are DS-HO (ledger declaration 2026-12-14): an SP-K6 run on their takes reads them, is logged in the held-out ledger before it runs and counts against KPI-G41 (WP-M4-10, M4-C06). F3 experiments declare the ADR-0013 fields in the WP. | [DERIVED ADR-0012, ADR-0013] |
| M4-R5 | Open product issue [#589](https://github.com/naturelle137/UltraStar-nova/issues/589) (prepared-song quality) runs outside the cut; its remainder is M4-C04. | [DERIVED M3-R4] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M4-D1 | Name / target | M4 – auto-prepared offline play on the dev PC: ML-P3 (internal milestone, never a release: maturity-levels.md ML-P3). The classic track (ML-P1, ML-P2) and the F3 evidence track join here (ADR-0015). | [DERIVED ML-P3, ADR-0015] |
| M4-D2 | Scope (DR rows) | DR-M20: DR-EX12, DR-AD07/AD08, SP-K6 with DS-REC-I, readiness v1 (DR-EX13, DR-AD09), runtime ADR (DR-AD06). DR-M21: MD1 integration, auto entries, scoring `:auto`, correction path (DR-INT09). Cut: §3. Coarse: §5. | [DERIVED DR §13] |
| M4-D3 | Critical path | Done: SP-K6.S baseline (WP-M4-04), composition and representation (WP-M4-05, ADR-0039), redirect (ADR-0040), contour scoring `:auto`, auto entries, correction path (WP-M4-06..08), readiness contract v1 (WP-M4-09). Now: SP-K6 pilot on the recorded takes (WP-M4-10, after #757), ML-C6 L2:auto evidence (WP-M4-11), AC-P3 row 7 flow (WP-M4-12). Then, behind the remaining owner takes: SP-K6.R on DS-REC-I (M4-C06, confirms or reverts the redirect) → L3@MD1 credits (M4-C08) → AC-P3 held-out run (M4-C09). | [DERIVED ADR-0040, SR-SY-P3] |
| M4-D4 | Owner inputs | [owner-bundle-04.md](owner-bundle-04.md): nothing blocks an agent. ML-P3 has no owner gate (ML-R7, GOV-RG3). | [DERIVED GOV-OB1, GOV-HQ4] |
| M4-D5 | Player-visible increments | WP-M4-01..05: none (the product already prepares a plain audio file on demand, ADR-0032, WP-M2-34 MS1/MS4). WP-M4-06..08: the three increments of ML-P3: auto songs are scored in the named contour mode, auto songs are library items with readiness and verdict, a prepared song can be corrected as classic .txt. WP-M4-10..12: none (evidence). | [DERIVED ML-P3, ADR-0040] |

### 1.2 Independent-performance source (DR-N31, DR-DEP03, OQ-16) – checked before planning

| ID | Finding | Consequence | Marker |
|---|---|---|---|
| M4-S0 | The dataset part of DR-N31 is done and negative: no checked dataset combines classic song data, an original mix and ≥ 2 takes per singer-song ([FSS-04](../development/research/free-songs-shortlist.md); OQ-16 row: GOV-HQ4 condition met). Limits of the search: the owner's corpus titles were not matched against any dataset; DAMP/Smule, OpenSinger, M4Singer, Opencpop and the Children's Song Dataset were not covered. | The fallback of DR-DEP03 applies: owner takes per VM-07. SP-K6 without them has no Q anchor (sigma_take exists only for synthetic voice, R-35). | [SOURCE OQ-16, FSS-04] |
| M4-S0a | The second part of DR-N31 (owner package: song list, steps, recording tool, consent text) does not exist yet. It is built by WP-M4-01 without any owner answer. The ask to record about 3 h is OB-04.1 in the owner bundle, never work an agent waits for (GOV-HQ4). | Until the takes exist: DS-REC-R and DS-SYN proxies, SP-K6.S (WP-M4-04) as the synthetic end-to-end check; ML-C15 L2 stays open (M4-C06). | [DERIVED DR-DEP03, GOV-HQ4, GOV-OB1] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M4-S1 | ML-P3 is not reachable with the WPs of §3: it requires ML-T2, and ML-T2 is open: SP-K2 0.702 against F 0.90, SP-K3 61.1 ms against 36 ms, SP-K4 0.08..0.12 against 0.80 with the selected stem; ML-C11 L2 is rejected ([ADR-0035](../decisions/0035-st1-selection.md), [st1-downstream-l2](../evidence/reports/st1-downstream-l2.md)); the WP-M2-34 strands MS2/MS3 were stopped under ADR-0013 (M2-RP8). WP-M4-04/05 measured the end-to-end gap (SP-K6.S median 0.535, no composition arm reaches the minimum effect, ADR-0039); SR-DP03 is decided as the partial redirect ML-A4 (ADR-0040): auto songs are scored by contour scoring, ML-T2 is not reached and is not required by M4-X1. AC-P3 row 3 (SP-K2..K4 F on held-out) is not rescoped by this plan: the generated notes still drive display, and M4-C09 judges the row with the redirect on record. | [DERIVED ML-P3, ADR-0013, ADR-0039, ADR-0040] |
| M4-S2 | SP-K6 against independent takes (ML-C15 L2, AC-P3 row 2) waits for the rest of the owner takes (OB-04.1); M4-C06. Exit M4-X2 and M4-X4 stay open until all takes exist or AC-P3 row 2 is rescoped by plan PR (cto; a CEO decision request if the takes are still missing when M4-C09 is due). Checked 2026-12-17: `USN_WORK_DIR/ds-rec-i/takes.json` holds singer S1 with consent and 6 normal takes, 2 each of 3 of the 20 songs (all 3 are DS-HO; 2 takes of one song carry `bleed_suspect`, the check is non-specific, #757); no poor takes, no second singer. That is 3 of the 40 + 4 takes of the package: enough for a pilot (WP-M4-10, n = 6 performances, one singer; below the n >= 40 of SP-K6 (metrics.md SP-K6 tolerance), so nothing is judged), not for ML-C15 L2. The redirect continues on the reversible default (GOV-RG3, ADR-0040). | [DERIVED OQ-16] |
| M4-S3 | Lyrics source policy (OQ-13) is unanswered; recognition (ML-C14 L2+) and the TL-K1 headline stay at the accepted default V0..V2 (M4-C03). | [DERIVED OQ-13] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M4-X1 | Met by the recorded redirect: SR-DP03 decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); AC-P3 rows 1 and 2 rescoped by plan PR (metrics.md: scoring mode of auto songs, TL-K1 counting). Revisited only by the confirm-or-revert trigger SP-K6.R on DS-REC-I (M4-C06). | WP-M4-04, 05, M4-RP2, ADR-0040 | [SOURCE SR-DP03, SR-H1] |
| M4-X2 | AC-P3 rows 1–7 as rescoped pass in RC-DEV (TL-K1 measured with the reduced share, SP-K7 F, SP-K6.R F in the shipped scoring mode, SP-K2..K4 F, KPI-07 green, oracle thresholds fixed before the held-out run, user-flow demo with CI fixture audio); required levels of ML-P3 credited (ML-C3 L3:auto read as contour mode). | WP-M4-03, 06..12, M4-C06, C08, C09 | [SOURCE AC-P3, ML-P3] |
| M4-X3 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason; registers, TD rows and ADR triggers reviewed (GOV-RK1, GOV-TD3, GOV-AD2). | M4-C09 | [DERIVED GOV-AC4] |
| M4-X4 | Exit PR (GOV-V3, GOV-RV3) with `docs/evidence/reports/exit-M4.md`. No owner gate (GOV-RG3). | M4-C09 | [DERIVED PL-4] |

## 3. Work packages

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

WP-M4-NN = this plan. Issues: [milestone-04-issue-map.md](milestone-04-issue-map.md). WP-M4-01..09 are closed; WP-M4-10..12 are cut by this version (2026-12-17, M4-R1: every input exists or is the open issue linked as blocked-by, checked in the repo and in USN_WORK_DIR). WP-M4-10..12 are qa WPs on RC-DEV; none measures resources, none claims RC-SIM.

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
| WP-M4-10 | SP-K6 pilot on the recorded DS-REC-I takes: sigma_take and SP-K6.R in both scoring modes on 3 songs, after the specific bleed check (#757) | M | qa | P1 | no | F3 | DR-M20 (SP-K6 with DS-REC-I, pilot part of M4-C06), AC-P3 row 2 (harness) | #757 |
| WP-M4-11 | KPI-03 on plain audio entries: import robustness and rescan correctness of audio-only library entries on fault cases and the corpus (ML-C6 L2:auto) | M | qa | P1 | no | F2 | DR-M21 (ML-C6 L2:auto evidence) | — |
| WP-M4-12 | Scripted user flow with a freely licensed song (AC-P3 row 7): drop the audio, prepare, play, sing, result with the contour label; CI test and demo record | M | qa | P1 | no | F1×F3 | DR-M21 (AC-P3 row 7) | — |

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

#### WP-M4-10 SP-K6 pilot on the recorded DS-REC-I takes: sigma_take and SP-K6.R in both scoring modes on 3 songs, after the specific bleed check (#757)

```yaml
id: WP-M4-10
size: M
kind: qa
priority: P1
traces: SP-K6, SP-K6.R, VM-07, VM-09, ML-C15, ML-C3, AC-P3 row 2, OQ-16, DR-N31, ADR-0040, ADR-0034, ADR-0039, KPI-G40, KPI-G41, DS-REC-I, R-13, R-35
goal: 'The first measured SP-K6 on independent singing exists and the whole runner (takes in, classic score, auto score in the shipped contour mode and at note level, deltas out) is proven on the real takes, so that the full run of M4-C06 is a repeat on more takes and never a first run; the pilot judges nothing.'
files:
- 'tools/src/usn/k6r.py (new) and tools/tests: reads `takes.json` (song time = take time minus count_in_s, song_start_s), scores each take with `usn.scoring` against the classic .txt (rules v1) and against the auto data of the product chain (contour mode as shipped, notes mode on the generated notes), feeds `usn.metrics.sp_k6_r` and the VM-09 sigma_take / rho_take from the two takes of a singer-song; tests on synthetic takes (DS-REC-R voice) of DS-DEV songs'
- 'docs/evidence/ledger/held-out.jsonl (one ledger entry added with `usn-eval ledger add` before the auto side is run), docs/evidence/reports/sp-k6r-pilot.md and .json (new, aggregates only)'
- 'docs/registers/open-questions.md OQ-16 row (state: pilot done, takes still missing), docs/gate/ds-rec-i/README.md only if the bleed check of #757 changes a step'
acceptance:
- 'Precondition: the specific bleed check of #757 is merged; all 6 takes are re-judged with it and every take it rejects is excluded and listed (count, reason), not deleted. The runner and its tests on synthetic takes are committed before the first real take is scored'
- 'Held-out discipline (all 3 recorded songs are DS-HO, M4-R4): the ledger entry (`usn-eval ledger add --kpi SP-K6 --strand F3 --milestone M4 --method k6r@VER --purpose "pilot of SP-K6.R on DS-REC-I takes, harness proof, no tuning" --split-version split-v2`) is committed before the auto side runs and the runner goes through `usn-eval run` so the entry is marked used; it is the first of the 2 SP-K6 runs per strand and milestone allowed by KPI-G41; the full M4-C06 run and the M4-C09 held-out run together need a third, which needs a cto note and reviewer approval (`--approval`), or are the same run; this WP only flags that; no chain, scoring or oracle parameter, threshold or code is changed on these figures'
- 'Classic side: sigma_take and rho_take per song and pooled from the take pairs under rules v1, with n stated. Auto side per take: delta = score_auto minus score_classic in % of max, in the contour mode as shipped and at note level (the confirm-or-revert reading of ADR-0040 item 3); bias, SD(delta), rho, bootstrap CI as `sp_k6_r` reports them. False positives next to recall: share of generated notes and contour ticks outside the sung regions of the take, on the instrumental sections of the 3 songs (lesson: false positives are measured too)'
- 'No verdict: n is 6 or fewer performances of one singer on 3 songs, below the n >= 40 of SP-K6 (metrics.md SP-K6 tolerance); F and Q of SP-K6.R are not judged, ADR-0040 is neither confirmed nor reverted, no L2 credit (ML-C15 L2, ML-C3 L2:auto), no threshold edited. The report states what the figures allow (harness works end to end, order of magnitude of delta against sigma_take, which songs or sections drive it) and what the full run needs (takes still missing per M4-C06)'
validation: 'GOV-RV1/RV2; ML-E2, ML-E3 (pilot, not credited); scripts/check.sh.'
host_execution: 'Offline on RC-DEV (ADR-0012) through with-corpus (`USN_WORK_DIR/ds-rec-i`, original audio, product worker and models via USN_MODEL_DIR); no RC-SIM claim; takes never leave USN_WORK_DIR (consent scope: local evaluation only).'
notes: 'Input check at the cut: takes.json (S1, consent, 6 takes of 3 songs, 2 flagged), usn.dsreci, usn.metrics.sp_k6_r, usn.chainscore, usn.contourscore, the product worker and the held-out declaration of 2026-12-14 exist; the specific bleed check is #757 (open, blocked-by). The recorded songs are DS-HO: no per-song row, title or path in the repo, song ids as first 8 hex digits only. Takes of further songs, a second singer and the 4 poor takes stay owner work (OB-04.1).'
```

#### WP-M4-11 KPI-03 on plain audio entries: import robustness and rescan correctness of audio-only library entries on fault cases and the corpus (ML-C6 L2:auto)

```yaml
id: WP-M4-11
size: M
kind: qa
priority: P1
traces: ML-C6, ML-C9, KPI-03, KPI-02, DS-LIB-FAULT, DS-LIB-SCALE, PFS-16, ADR-0036, ADR-0032, RDY-20, RDY-35, ML-E2
goal: 'The auto side of ML-C6 L2 has evidence: plain audio files are imported and rescanned as library entries without a crash, duplicates and missing files are detected as in the manifest, and an add, remove, modify or rename sequence reaches the oracle library state.'
files:
- 'tools/src/usn/libfault.py and libindex.py (audio-only fault cases: unreadable or zero-byte audio, unsupported extension, audio beside a classic .txt of another name, same audio twice, tags with odd encodings, file renamed, modified and removed between scans; oracle states per the reference scanner), tools/tests'
- 'product/tests/test_library_faults.py (the same cases through the product scan, restart and rescan; a prepared store entry survives an unchanged file and is reset to `not-prepared` when the file changes), product/tests/measure_import.py (step for the corpus part)'
- 'docs/evidence/reports/kpi-03-audio-only.md and .json (new, aggregates only, no titles, no paths)'
acceptance:
- 'Every audio-only fault case reaches the oracle verdict (entry listed or invalid with the reason code, readiness state `not-prepared` or the RDY row of the case) in the reference and the product; the add/remove/modify/rename + rescan sequences reach the oracle library state; 0 crashes; the cases are in scripts/check.sh without the corpus'
- 'Corpus part through with-corpus: a folder of the corpus audio files without their .txt is built under USN_WORK_DIR by links (never copied, never inside the repo); the product import and a rescan list every file once, duplicates and missing files match the manifest per song, the rescan keeps the prepared state of unchanged files; failures catalogued by class; ids only in the report'
- 'The report proposes the credit ML-C6 L2:auto (cto decides) and names what L3:auto still needs (ML-D11, ML-C9 L3:auto behind ML-C15 L2); no L credit, no threshold edited'
validation: 'GOV-RV2/RV3; ML-E2; scripts/check.sh.'
host_execution: 'Offline on RC-DEV (KPI-03 at L2: RC-DEV; LC-U in RC-SIM is the L4 run), corpus only through with-corpus; no RC-SIM claim.'
notes: 'Input check at the cut: the reference scanner has the `audio_only` rows and the reset rule for a changed file (libindex.py), test_library_faults.py asserts SONG_NOT_PREPARED for audio-only rows, WP-M4-07 delivered the entry identity and the persistence, ac-p2-import holds the classic corpus figures. Takes the ML-C6 L2:auto part that M4-C08 listed; the L3:auto credit stays in M4-C08.'
```

#### WP-M4-12 Scripted user flow with a freely licensed song (AC-P3 row 7): drop the audio, prepare, play, sing, result with the contour label; CI test and demo record

```yaml
id: WP-M4-12
size: M
kind: qa
priority: P1
traces: AC-P3 row 7, ML-P3, ML-E1, ML-E5, DR-DX06, DR-DS02, FSS-02, FSS-04, ADR-0032, ADR-0040, KPI-07, KPI-08, KPI-16, ML-C3, ML-C6, ML-C9
goal: 'The user flow of ML-P3 is demonstrated and guarded in CI on a real, freely licensed song: a player drops one audio file into the song folder, the game prepares it, the player plays and sings, and the result screen shows the contour label and a score.'
files:
- 'tools/fixtures/free-songs.yaml and tools/src/usn/fetch.py (one pinned row that has a register row, FSS-02 or FSS-04: fetched by URL and SHA-256 into a cache at test time, media never committed), .github/workflows/ci.yml (cache key = SHA-256; no other change)'
- 'product/tests (new flow test: temporary song folder with the fetched file, scan, prepare through the product queue, start, a synthetic take (DS-SYN voice rendered at test time) through the virtual microphone, result screen; CI with the stub worker of test_prepare.py, host run with the installed worker and models via USN_MODEL_DIR), skipped with a named reason only when the cache is empty and the network is off, never green by silent skip'
- 'docs/evidence/reports/ac-p3-flow.md (new: steps, timings, states seen, verdict and flags, screenshots listed; no lyrics), docs/legal/third-party.md only if the register row of the chosen song needs the CI use added'
acceptance:
- 'The flow passes in CI with the stub worker and on the host with the installed worker on the same fetched file: readiness states in order (not prepared, preparing, prepared), the verdict and the flag `SCORING_CONTOUR` shown on the song, the result screen shows the contour label and a score above 0 for the in-tune synthetic take and 0 for silence; the same flow on a classic fixture shows no label; controller-operable steps run on the virtual pad of the KPI-08 suite'
- 'Frontend: the app runs and the PR carries screenshots of the song list with the prepared entry, the song screen, the play screen and the result screen in German and English; the report states the real worker run time and that the generated data of a song without a hand-made chart is not judged against one'
- 'The licence and attribution text of the chosen song is in the report; the fixture is fetched, never committed (DR-DX06 guard stays green); no threshold edited, no L credit; the report proposes AC-P3 row 7 evidence for the cto'
validation: 'GOV-RV2/RV3; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV after the one fetch; no RC-SIM claim; no corpus needed.'
notes: 'Input check at the cut: pinned free songs with SHA-256 (free-songs-shortlist FSS-02, 04, 05, 06 have register rows), usn.fetch, the stub worker pattern of test_prepare.py, the synthetic voice (DS-SYN), WP-M4-06..08 flow tests on synthetic audio. This WP only adds the real-song, CI-guarded form; it changes no preparation step (a change to preparation would repeat the real-song check against a hand-made chart).'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links. Closed: 01..09. Open: WP-M4-10 (blocked-by the open issue #757), WP-M4-11 and WP-M4-12 (no dependency); the three are independent of each other. Evidence tracks outside them: the rest of M4-C06 (remaining owner takes) confirms or reverts ADR-0040; M4-C02 is superseded as a gate by the redirect (§5).

## 5. Coarse rows

No WP, no issue, no named files; cut by plan PR (GOV-DR15) when the gate opens, taking the next free WP-M4 number. M4-C01..C04 are the rows M3-C03..C06 taken over. M4-C06, M4-C08 and M4-C09 are reduced to what stays coarse after WP-M4-10..12; M4-C02 and M4-C05 are restated under the redirect.

| ID | DR row: content | Gate |
|---|---|---|
| M4-C01 | AT-03 device-level evidence (KPI-01.RTL, TL-K6.L, TL-K5 on the device path; from M3-C03) | OQ-18 answered (one cable); not asked while AT-02 is not stalling work (GOV-HQ4) |
| M4-C02 | DR-M02, DR-M03: L2 judgements and selection ADRs for ST2 and ST3-A, including the lyric-informed note formation of st2-iter3 (from M3-C04) | ML-C11 L2 credited, currently rejected; a new redirect or revert of ADR-0040 (M4-C06 note-level result); aligner weights admitted (ADR-0033 admits none). No work while ADR-0040 stands |
| M4-C03 | DR-M04 L2: lyrics recognition (from M3-C05) | OQ-13 requires recognition |
| M4-C04 | F3: lead-vocal isolation for live recordings (remainder of #589, DR-EX07 candidates; from M3-C06); also the only evidenced lever on note-level error (ADR-0039 item 4) | CEO admission of the KARA2 student weights ([third-party](../legal/third-party.md): eval-only until then); #589's remaining scope stated |
| M4-C05 | DR-AD06 runtime ADR and ML-C20 L2: CPU performance and optional iGPU path of the selected chain, licence admission | at least one strand at L2 (ML-D26); the summed profile of WP-M4-05 PR 2 exists (dr-ex12-pr2-profile); the gate is a strand at L2, which the redirect does not credit: stays coarse |
| M4-C06 | ML-C15 L2, remainder after the pilot (WP-M4-10): SP-K6 on all DS-REC-I takes (at least 2 takes per singer-song of the 20 songs, 4 poor takes, validated) against classic data (AC-P3 row 2 input; at least 40 performances, SP-K6 tolerance), SP-K7 measured with the readiness verdict, DR-AD07 data-model ADR confirmed; the SP-K6.R note-level result is the confirm-or-revert trigger of ADR-0040 | the remaining owner takes recorded (OB-04.1, owner work, no CEO answer open; 3 of 20 songs at 2026-12-17); WP-M4-10 merged; ML-C3 L2:classic holds (met) |
| M4-C07 | DR-AD09 remainder: SP-K7 part (false-ready rate, closes OQ-12) and ML-C9 L2:auto credit (state-transition part: WP-M4-09) | ML-C15 L2 (M4-C06) |
| M4-C08 | DR-M21 remainder: the L3@MD1 credits (ML-C3 L3:auto read as contour mode, ML-C6/C9 L3:auto, ML-C11..C13/C15/C16 L3@MD1) and the ML-A4 F1 acceptance record; the auto entries, scoring `:auto` and correction path are WP-M4-06..08, the ML-C6 L2:auto evidence is WP-M4-11. Not cuttable now: ML-C9 L2:auto needs ML-C15 L2 (ML-D11), ML-C3 L2:auto is judged at ML-C15 L2, and L3 follows L2 | WP-M4-06..08 and WP-M4-11 merged (met for 06..08); ML-C15 L2 (M4-C06 remainder) |
| M4-C09 | AC-P3 evidence and ML-P3 exit pack: held-out run on DS-HO (RSS-0, ledger KPI-G40), TL-K1 via SP-K7 with the reduced share reported separately (ADR-0040 item 2), SP-K2..K5, TL-K3.G/K4.G, oracle thresholds fixed first (provisional values frozen, AC-P3 row 6; OQ-20 stays on its fallback), `exit-M4.md`; the user-flow demo and CI test with freely licensed fixture audio (row 7) are WP-M4-12 | M4-C06..C08 merged and the plan frozen by M4-RP1 |

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M4-RP1 | WP-M4-04 and WP-M4-05 merged. **Fired 2026-12-15.** | Done by this version: M4-C02 stays gated (no work under ADR-0040), M4-C05 stays coarse, M4-C08 cut as WP-M4-06..08, M4-C07 cut as WP-M4-09 (state-transition part), SR-DP03 decided (ADR-0040) | cto (GOV-DR15) | [DERIVED ADR-0013] |
| M4-RP2 | WP-M4-05 shows the stopped F3 strand below its minimum effect, or ML-F6/ML-F7 failed after the ADR-0013 redirect order. **Fired 2026-12-15** (dr-ex12: no arm reaches +0.03). | Done: SR-DP03 decided as the partial redirect ML-A4 ([ADR-0040](../decisions/0040-partial-redirect-contour-scoring.md)); ML-A1 not requested | cto | [SOURCE SR-DP03, ML-A1] |
| M4-RP3 | OB-04.1 answered: takes exist under USN_WORK_DIR. **Fired partially 2026-12-17** (6 takes, 3 of 20 songs). | Done: pilot cut as WP-M4-10. Next: when takes of all 20 songs, the poor takes and a validated manifest exist, cut the rest of M4-C06; its note-level SP-K6.R result confirms or reverts ADR-0040 | cto | [DERIVED OQ-16, ADR-0040] |
| M4-RP4 | OQ-13 answered, or a lead/backing model with disclosed training data admitted | Cut M4-C03 or M4-C04 | cto | [DERIVED OQ-13, #589] |
| M4-RP5 | Exit PR of M3 merged | The M3 exit PR moves the "current milestone" pointer to M4 (PL-4); re-check §3 against the then-open issues | cto | [DERIVED PL-4] |
| M4-RP6 | Fewer executable WPs than HQ `issue_buffer` and none can be cut. **Fired 2026-12-17** (one open WP, #739). | Done: WP-M4-10..12 cut; the coarse rows left are gated by a CEO answer or by owner takes (§5); a further re-cut follows RP3 or RP4 | cto | [SOURCE PL-3] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD07, DR-AD08 (ADR-0039, done); SR-DP03 (ADR-0040, done); ADR-0034 reduced mode change (WP-M4-06); DR-AD09 state-transition part (WP-M4-09), SP-K7 part (M4-C07); DR-AD06 (M4-C05) |
| Open questions | OQ-16 (WP-M4-01, WP-M4-10, M4-C06), OQ-12 (WP-M4-09 narrows it to the SP-K7 part, M4-C07 closes it), OQ-13 (M4-C03), OQ-18 (M4-C01); none added |
| Risks | R-13 (scoring-fit validation, WP-M4-01, 04, 10, M4-C06), R-35 (synthetic voice only) |
| Technical debt | TD-004 paid by WP-M3-13 (M3); no new row |
| Third-party register | lead/backing weights (M4-C04; KARA2 not admitted); aligner weights (M4-C02) |
