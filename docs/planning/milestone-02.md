---
id: milestone-02
title: Operational plan M2 – classic play loop (ML-P1) and F3 lane toward ML-T2; early partial cut
status: approved
version: 0.1
date: 2026-11-30
depends_on: [milestone-01, maturity-levels, metrics, development-roadmap, governance, process, ADR-0006, ADR-0013, ADR-0018, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0026, ADR-0027]
traces: [CEO-17, CEO-55, CEO-56, ML-P1, ML-T2, AC-P1, SR-H1, SR-LA4, DR-N02, DR-N11, DR-N17, DR-N19..DR-N30, DR-M01..DR-M06, DR-M15, DR-M16, DR-AD01..DR-AD04, GOV-P2, GOV-P5, GOV-HQ9, GOV-DOR1..5]
prefix: WP-M2-
---

# Operational plan M2

SSOT for M2 scope and cut. Format, field meanings, rules M1-R1..R6, gating and size follow [milestone-01.md](milestone-01.md) (M1-01..M1-03, PL-1, ADR-0026) and are not restated. `milestone-02-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; `milestone-02-issue-map.md` = WP → issue mapping. M1 stays the current milestone (PL-4): the README pointer moves with the M1 exit PR, not with this plan.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M2-00 | Trigger: RP-11 / PL-3 (fewer executable WPs than HQ `issue_buffer`, no further M1 WP cuttable). Early partial cut: this plan consumes milestone-01.md §12 (M2-O1..O6 and the deferred stubs) and the DR-N/DR-M rows named there. M2-O5 "cut at DR-AD01 or M1 exit" is applied in two steps: stack- and corpus-independent rows now (§3), the rest by M2-RP1/RP2. | [DERIVED milestone-01.md §11 RP-11, §12; GOV-P2] |
| M2-R1 | A row is cut in full (WP block, issue) only if it needs neither DR-AD01 (product stack) nor OQ-03 (corpus). A row needing DR-AD01 or OQ-03 stays coarse (§5): no WP ID, no issue, no files named (GOV-DOR5, M1-J2, CEO-55). Content is not invented beyond the DR rows; a shortfall is named (§1.3). | [DECISION ADR-0026 cut rules, applied] |
| M2-R2 | Rules M1-R1..R6 apply to every WP (corpus, host execution, third-party, delivery, evidence, done). WPs are created with `hq:hold` by the plan job's brief; the next cto cycle writes the backlog row (`issue_kind` research for WP-M2-05/06; implement rows have none) and removes the label per DoR (GOV-HQ9). They have no condition beyond DoR. | [DERIVED GOV-HQ9, M1-R4] |
| M2-R3 | Field `priority` for M2: P0 = output needed by an M2 exit condition (§2); P1 = lookahead or not exit-gating; P2 = optional, ML-P2 scope, carried over without blocking exit. Other fields as M1-02. | [DECISION ADR-0026, adapted] |
| M2-R4 | Dependencies on M1 WPs are blocked-by links to the M1 issues (issue map of M1); links to closed issues are recorded for traceability and do not block. | [DERIVED GOV-DOR1] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M2-D1 | Name / target | M2 – classic play loop on the dev PC: ML-P1 reached (AC-P1 rows 1–7); the F3 lane continues toward ML-T2 (not exit-gating). | [PROPOSAL milestone-01.md M2-O1] |
| M2-D2 | Scope (DR rows) | As milestone-01.md M2-O2. Cut in full now: DR-N02 library part, DR-N24 tooling part, DR-N30, DR-M16 (§3). Coarse: all other rows (§5). | [DERIVED milestone-01.md §12] |
| M2-D3 | Critical path | F1: audio engine → live pitch in product → scoring v1 → game flow → exit pack (DR §12). Everything on it is coarse until DR-AD01 (M2-RP1). | [HYPOTHESIS DR §12] |
| M2-D4 | Owner inputs | OB-02: nothing due. OQ-13 reminder and OQ-03 (only if RP-01 fires) fall due at the M1 exit or M2 start (milestone-01.md M2-O4); no bundle drafted. | [DERIVED milestone-01.md M2-O4, GOV-OB1] |

### 1.2 Why these rows

| ID | Reason | Marker |
|---|---|---|
| M2-J1 | DS-LIB-FAULT, DS-LIB-SCALE, DS-Q are generated in `tools/` from the M1 fixture generator; they are inputs of KPI-03/KPI-06 and DR-N25 (AC-P1 row 5) and need no stack and no corpus. | [DERIVED metrics.md DS-*, DR-N02] |
| M2-J2 | The DS-REC-R reference tracker and replay manifests are tooling; recordings creation needs the DS-GATE-C list (OQ-03). Tooling first removes the wait of DR-N11 part 2, DR-N22, DR-N23 (AC-P1 rows 3, 4). | [DERIVED DR-N24, DR-N04] |
| M2-J3 | DR-N30 (readiness draft) and DR-M16 (CI automation feasibility) have no dependency (DR §12, §13) and no stack coupling. | [DERIVED DR-N30, DR-M16] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M2-S1 | Six WPs are cuttable in full against HQ `issue_buffer` 8; two are dependency-free (05, 06), 01..04 follow merged M1 WPs. The gap is not filled with invented scope. Further supply needs DR-AD01 (M2-RP1: product rows) or OQ-03 (M2-RP2: corpus rows) or the M1 exit. | [DERIVED GOV-P2, M2-R1] |
| M2-S2 | DR-N17 (runtime L1) and DR-M15 (search and selection) were named as lookahead candidates but do not qualify: DR-N17 depends on DR-N13 (WP-M1-47, corpus stems; OQ-03), DR-M15 on DR-N25 (library v1, product stack). | [DERIVED DR-N17, DR-M15] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M2-X1 | ML-P1 reached: AC-P1 rows 1–7 pass and the listed ML-C levels are credited (ML-R9). | WP-M2-01/02/03/04 feed rows 3, 4, 5; remaining carriers coarse (§5) | [SOURCE ML-P1, AC-P1] |
| M2-X2 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason. | exit report | [DERIVED GOV-AC4] |
| M2-X3 | Registers reviewed (GOV-RK1), fired TD rows scheduled or deferred (GOV-TD3), ADR revisit triggers checked (GOV-AD2). | exit report | [SOURCE GOV-RK1, GOV-TD3] |
| M2-X4 | Exit PR scope `exit` (GOV-RV3), `docs/evidence/reports/exit-M2.md`, CEO result notice; carrier DR-N29 (M2-C09). | M2-C09 | [SOURCE GOV-V3, GOV-RP2] |

## 3. Work packages (cut in full)

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

6 WPs: implement 4, research 2; P0 4, P1 1, P2 1. All size S, `hq:hold` until the cto cycle (M2-R2). `Depends on`: WP-M1-NN = M1 issue (closed at plan time unless stated); WP-M2-NN = this plan.

| WP | Title | Kind | Prio | Crit | Strand | DR | Depends on | Stub |
|---|---|---|---|---|---|---|---|---|
| WP-M2-01 | Generate the DS-LIB-FAULT fault-injection library with oracle verdicts | implement | P0 | no | F2 | DR-N02, DR-N25 input | WP-M1-05, WP-M1-09 | WP-M1-08 (part) |
| WP-M2-02 | Generate DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results | implement | P0 | no | F2 | DR-N02, DR-N25 input | WP-M1-05, WP-M1-09 | WP-M1-08 (part) |
| WP-M2-03 | Implement the frozen offline reference tracker for DS-REC-R | implement | P0 | no | F1 | DR-N24 | WP-M1-07, WP-M1-29 | WP-M1-44 (part) |
| WP-M2-04 | Define the DS-REC-R replay manifest and replay driver on AT-02 | implement | P0 | no | F1 | DR-N24 | WP-M2-03, WP-M1-32 | WP-M1-44 (part) |
| WP-M2-05 | Draft the readiness semantics: DR-IF03 states, transitions, fallback offers, VM-12 scenarios | research | P1 | no | F2 | DR-N30, DR-IF03 | — | WP-M1-59 |
| WP-M2-06 | Test headless Gamescope and uinput automation on a hosted runner (DR-EX17) | research | P2 | no | F4 | DR-M16, DR-EX17, DR-TE16 | — | — |

### 3.2 WP details

#### WP-M2-01 Generate the DS-LIB-FAULT fault-injection library with oracle verdicts

```yaml
id: WP-M2-01
title: Generate the DS-LIB-FAULT fault-injection library with oracle verdicts
kind: implement
role: engineer
priority: P0
critical: false
strand: F2
traces: DR-N02, DR-N25, DS-LIB-FAULT, KPI-03, VM-12, ML-C6, R-27
goal: Library import and rescan work (KPI-03, DR-N25) get a seeded fault catalogue whose every entry has an oracle verdict, before any library code exists.
deliverables:
- 'usn-fixtures library-fault --seed <n> --out <dir>: generates, from the DS-FIX generator and song model (tools/src/usn/fixtures.py), a library tree covering every DS-LIB-FAULT catalogue item of metrics.md (missing audio, missing/extra referenced files, duplicates, non-UTF-8 .txt, malformed headers/notes, unreadable files, symlink loops, non-ASCII/long paths, zero-length audio) plus a mutation script for add/remove/modify/rename between scans'
- 'oracle file (JSON, language-neutral, one verdict per entry: valid|invalid + reason code from the reference codec; expected library state after each mutation step)'
- 'tests/conformance/library/README.md for the oracle format; generated audio stays under USN_WORK_DIR (guard, M1-R1)'
acceptance:
- Every DS-LIB-FAULT catalogue item has at least one entry and one oracle verdict; a test lists catalogue item → entry
- Reference parser/validator (usn-codec) reproduces the oracle verdict of every .txt-level entry; deterministic per seed
- Unreadable-file and symlink-loop entries are created and cleaned up without leaving the work dir
validation: Unit tests (VM-01); scripts/check.sh guards (no media in the repo).
depends_on:
- WP-M1-05
- WP-M1-09
dor: ready
host_execution: none
corpus: none
notes: Files are the library catalogue of metrics.md DS-LIB-FAULT; the product-side KPI-03 suite is DR-N25 (coarse, M2-C06).
```

#### WP-M2-02 Generate DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results

```yaml
id: WP-M2-02
title: Generate DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results
kind: implement
role: engineer
priority: P0
critical: false
strand: F2
traces: DR-N02, DR-N25, DS-LIB-SCALE, DS-Q, KPI-04, KPI-06, ML-C7
goal: Scale and search measurements (KPI-04, KPI-06) get deterministic synthetic libraries and queries with known answers.
deliverables:
- 'usn-fixtures library-scale --size 500|5000|10000 --seed <n> --out <dir>: generated metadata (artist/title/genre/language/year incl. diacritics, duplicates), tiny audio stubs and valid synthetic .txt per DS-LIB-SCALE; 10000 only on explicit request'
- 'usn-fixtures queries --library <dir> --out <file>: DS-Q set per class (exact title, exact artist, prefix >= 3 chars, case/diacritics-insensitive, multi-word, fuzzy/typo separate) with an oracle result set per query'
acceptance:
- Sizes 500 and 5,000 generate within a stated time and disk bound on the dev PC; output deterministic per seed
- Every DS-Q class has queries; every query has a non-empty oracle set computed independently of any product search code; fuzzy class marked separately
- Generated .txt pass the reference validator; no audio or lyrics enter the repo (M1-R1)
validation: Unit tests (VM-01); a test recomputes oracle sets with a naive reference matcher.
depends_on:
- WP-M1-05
- WP-M1-09
dor: ready
host_execution: none
corpus: none
notes: Search implementation and KPI-06 suite are DR-M15 (coarse, M2-C13).
```

#### WP-M2-03 Implement the frozen offline reference tracker for DS-REC-R

```yaml
id: WP-M2-03
title: Implement the frozen offline reference tracker for DS-REC-R
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
traces: DR-N24, DS-REC-R, F3S-02, ADR-0012, TL-K4.S, TL-K3.S, R-35, ADR-0027
goal: DS-REC-R recordings get reference f0 and onsets from a frozen tracker that is independent of the live method under test.
deliverables:
- 'usn-reftrack run --wav <file> --out <json>: offline f0 and onset tracker (baseline per f3-shortlist.md F3S-02; another admissible candidate only with a finding in the PR); frozen parameter file with version and SHA-256 recorded in every output (pattern of tools/src/usn/screen-v1.toml); high-confidence frames only'
- 'spot-check helper: lists a seeded sample of frames/onsets per recording for manual review; documented in tools/README.md'
- 'independence note: the module imports nothing from the live-pitch tooling (ADR-0012 analogue); third-party rows per M1-R3 in the same PR'
acceptance:
- On DS-SYN tone sequences (usn-fixtures synth) f0 and onsets agree with the exact truth JSON within stated tolerances; test with known answers
- Output is deterministic and carries parameter version and hash; a parameter change without version bump fails a test
- Licence check (usn-licence-check) passes with the new dependencies
validation: Unit tests (VM-01); GOV-RV1 legal row for admitted dependencies.
depends_on:
- WP-M1-07
- WP-M1-29
dor: ready
host_execution: none
corpus: none
notes: 'Recordings (>= 10 on >= 5 DS-GATE-C songs) need the gate list and are coarse (M2-C10). R-35: the manifest of WP-M2-04 carries the source-realism note.'
```

#### WP-M2-04 Define the DS-REC-R replay manifest and replay driver on AT-02

```yaml
id: WP-M2-04
title: Define the DS-REC-R replay manifest and replay driver on AT-02
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
traces: DR-N24, DS-REC-R, AT-02, VM-04, DR-IF07, R-35
goal: Any DS-REC-R recording can be replayed deterministically as microphone input and compared with its reference truth.
deliverables:
- 'replay manifest schema v0 (JSON, committed under tests/conformance/ with an example on a synthetic DS-SYN recording): song id, WAV SHA-256, reference-truth file and tracker parameter version (WP-M2-03), source kind and source-realism note (R-35), replay settings; lyric-free, WAV path relative to USN_WORK_DIR'
- 'usn-audio replay --manifest <file>: validates the manifest, injects the WAV via AT-02 (usn-audio at02) and writes a replay record JSON (timestamps, discontinuities); manifest validation fails on hash mismatch or missing truth'
acceptance:
- Manifest validator rejects a wrong hash, a missing truth file, an unknown tracker version and a missing realism note (one test each)
- Replay of the example manifest on the dev PC records zero discontinuities and the injected delay within one quantum, as in the AT-02 self-test (host log in the PR)
- Manifest and record contain no lyrics, audio or song text
validation: 'Unit tests plus host self-test log (M1-R2: PipeWire on the host, not inside usn-dev).'
depends_on:
- WP-M2-03
- WP-M1-32
dor: ready
host_execution: host PipeWire (not inside usn-dev); no RC-SIM
corpus: none
notes: 'Consumers: DR-N11 part 2, DR-N22, DR-N23 (coarse). Real DS-REC-R v1 manifests come with M2-C10.'
```

#### WP-M2-05 Draft the readiness semantics: DR-IF03 states, transitions, fallback offers, VM-12 scenarios

```yaml
id: WP-M2-05
title: 'Draft the readiness semantics: DR-IF03 states, transitions, fallback offers, VM-12 scenarios'
kind: research
role: researcher
priority: P1
critical: false
strand: F2
traces: DR-N30, DR-IF03, SR-LA4, OQ-12, ML-C9 L1:auto, DR-AD09, VM-12, KPI-07, ML-F15
goal: The readiness contract has a reviewed draft (enum, transitions, fallback offers, failure scenarios) before DR-AD09 and before any library or pipeline code depends on it.
deliverables:
- 'docs/development/research/readiness-semantics.md (IDs RDY-nn; this WP adds the prefix row to docs/README.md): state enum refining the DR-IF03 draft, transition table with triggers (on-demand, enqueue, cancel, retry, invalidate), reason codes, fallback offers per SP-F chain, invariants checked against DR-IF03 and TL-K1 oracle (c)'
- 'VM-12 scenario list draft for KPI-07 (failure injection, expected end state and offer per scenario) inside the same note'
- 'docs/registers/open-questions.md OQ-12: Ref points to the note; open items of the draft listed as questions for DR-AD09'
acceptance:
- Every DR-IF03 state and transition has an RDY row; every failure scenario ends in a defined state with reason code and fallback offer (DR-IF03 invariant)
- Each scenario is traceable to a KPI-07 / ML-F15 check; no threshold value restated
- Draft marked [PROPOSAL]; DR-AD09 stays open and is named as the closing decision
validation: GOV-RV1 against DR-IF03, SP-I2, ML-C9 L1:auto; link check (scripts/check.sh).
depends_on: []
dor: ready
experiment:
  served: ML-C9 L1:auto (modelled); input to DR-AD09
  hypothesis: ML-F15 (draft states and fallback offers hold under failure injection)
  metric: scenario coverage of the DR-IF03 invariants (paper check; no measurement)
  decision_rule: draft accepted for DR-AD09 input when every invariant is covered
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: contradiction between DR-IF03 invariants and SP-F chain that the draft cannot resolve -> record as OQ-12 sub-question
  fallback: playable / not playable + reason (ML-F15 fallback)
host_execution: none
corpus: none
notes: Stub WP-M1-59. Whether a docs-only draft earns ML-C9 L1:auto is decided by the credit PR (GOV-V2), not here.
```

#### WP-M2-06 Test headless Gamescope and uinput automation on a hosted runner (DR-EX17)

```yaml
id: WP-M2-06
title: Test headless Gamescope and uinput automation on a hosted runner (DR-EX17)
kind: research
role: researcher
priority: P2
critical: false
strand: F4
traces: DR-M16, DR-EX17, DR-TE16, KPI-08, KPI-15, R-28, DR-TV05
goal: It is known whether KPI-08/KPI-15 flows can run in GitHub Actions; if not, a local dev-PC job definition produces equivalent evidence.
deliverables:
- 'experiments/DR-EX17-ci-automation/ (README with ADR-0013 fields; disposable, ADR-0022): a workflow or script trying a headless Gamescope backend and a uinput virtual controller on a hosted runner, with logs'
- 'docs/evidence/reports/dr-ex17.md: outcome per mechanism (works / missing capability / cost), the DR-TE16 recommendation, and when negative the local job definition (R-28); no change to ci-ok before the cto decides'
acceptance:
- Result states per mechanism whether the hosted runner provided it (run link or log as evidence), or why the attempt could not run
- A negative result includes a runnable local job definition that scripts a nested Gamescope plus virtual controller flow on the dev PC
- DR-TE16 decision input stated; DR-TV05 row consequence named
validation: GOV-RV1; evidence ML-E5-equivalent per DR-EX17.
depends_on: []
dor: ready
experiment:
  served: KPI-08/KPI-15 automatability (DR-TE16)
  hypothesis: DR-EX17 (headless Gamescope plus uinput run in GitHub Actions)
  metric: mechanism available on a hosted runner (yes/no, with log)
  decision_rule: yes -> propose a CI job; no -> local scripted run on the dev PC (R-28)
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: runner lacks uinput or DRM -> local job definition
  fallback: local scripted run on the dev PC
host_execution: hosted runner for the attempt; local job definition runs on the host (M1-R2)
corpus: none
notes: 'Gamescope is a dev/test tool here (M1-R3: lockfile or workflow pin covers it; no product admission).'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links (M2-R4). Chains: WP-M1-05/09 → 01 ∥ 02; WP-M1-07/29 → 03 → 04 (also WP-M1-32); 05 and 06 stand alone. No critical path claim (M2-D3 is coarse).

## 5. Coarse rows (no WP, no issue)

Each row is cut by plan PR (GOV-DR15) when its gate opens: M2-RP1 (DR-AD01 accepted; M1 RP-07) or M2-RP2 (OQ-03 answered). The cut takes the next free WP-M2 number, lists the C-ID in `absorbs` and names the files (GOV-DOR5).

| ID | DR row / stub | Content | Gate | Kind (DR) |
|---|---|---|---|---|
| M2-C01 | DR-N19 | Audio engine deepen (ML-C18 L2) | DR-AD01 | implement + qa |
| M2-C02 | DR-N20 | Product codec + song model (ML-C5 L3; KPI-02 F on corpus) | DR-AD01; OQ-03 for the corpus check | implement |
| M2-C03 | DR-N21 | Timeline and presentation (ML-C1 L3) | DR-AD01 | implement |
| M2-C04 | DR-N22 | Live pitch in product (ML-C2 L3) | DR-AD01; M2-C11 (DR-AD02) | implement |
| M2-C05 | DR-N23 | Scoring in product + baseline (ML-C3 L3:classic) | DR-AD01; DS-REC-R v1 (M2-C10) | implement + qa |
| M2-C06 | DR-N25 | Library v1; consumes WP-M2-01/02 for KPI-03 | DR-AD01 | implement |
| M2-C07 | DR-N27 | Game flow loop (ML-C4 L3:loop) | DR-AD01 | implement |
| M2-C08 | DR-N28 | German catalogue and KPI-09 check (ML-C22 L3:de) | DR-AD01 | implement |
| M2-C09 | DR-N29 | ML-P1 exit pack (carrier of M2-X4) | M2-C01..C08, C13 | qa |
| M2-C10 | DR-N24 creation (stub WP-M1-45) | >= 10 DS-REC-R recordings on DS-GATE-C songs with WP-M2-03/04 | OQ-03 (gate list, WP-M1-14) | qa |
| M2-C11 | DR-N11 part 2 + DR-AD02 (stub WP-M1-46) | Live-pitch evaluation on DS-REC-R; pitch-method ADR | M2-C10 | research |
| M2-C12 | DR-N17 (stub WP-M1-51) | Runtime L1 (DR-EX11 start), optional | WP-M1-47 (OQ-03) | research |
| M2-C13 | DR-M15 | Search and selection; KPI-06 suite on WP-M2-02 output | DR-AD01 | implement |
| M2-C14 | DR-M01..M05 | ML-T2 F3 lane: strands to L2, ST3-R L1, assembly + export prototype | OQ-03 (DS-DEV/gate lists), M1 exit | research + implement |
| M2-C15 | DR-AD02, DR-AD03, DR-AD04 | Decisions by the cto plan cycle, not WPs: after M2-C11 / WP-M1-14 / WP-M1-40 | their evidence | — |

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M2-RP1 | DR-AD01 accepted (= milestone-01.md RP-07) | Cut M2-C01..C09, C13 into WPs by plan PR; hold per GOV-DOR5 until the cto writes the paths | cto (GOV-DR15) | [DERIVED milestone-01.md RP-07] |
| M2-RP2 | OQ-03 answered | Cut M2-C10..C12, C14 by plan PR | cto | [DERIVED OQ-03, M1-R1] |
| M2-RP3 | M1 closes without ML-T1 (RP-01) | Carried-over M1 WPs keep their IDs in M2; update §2 and §5 | cto | [DERIVED milestone-01.md RP-01, M1-X5] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | none new; cut conventions ADR-0026 |
| Open questions | OQ-12 Ref (WP-M2-05); none added |
| Risks | R-35 handled in WP-M2-03/04 and M2-C10; R-28 in WP-M2-06 |
| Pointer edits | planning/README.md table; docs/README.md prefix and map rows; milestone-01.md §12 stubs, M1-E3, M1-A7 |
