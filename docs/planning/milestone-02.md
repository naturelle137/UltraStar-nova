---
id: milestone-02
title: Operational plan M2 – classic play loop (ML-P1) and F3 lane toward ML-T2; partial cut
status: approved
version: 0.9
date: 2026-12-07
depends_on: [milestone-01, maturity-levels, metrics, oq28-30-kpi-versions, development-roadmap, governance, process, ADR-0006, ADR-0011, ADR-0013, ADR-0018, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0026, ADR-0027, ADR-0028, ADR-0030, ADR-0031]
traces: [CEO-17, CEO-55, CEO-56, ML-P1, ML-T2, AC-P1, SR-H1, SR-LA4, DR-N02, DR-N11, DR-N17, DR-N19..DR-N30, DR-M01..DR-M06, DR-M15, DR-M16, DR-TE04, DR-AD01..DR-AD04, DR-EX04, DR-EX06, DR-EX08..DR-EX11, ML-C2, ML-C11..ML-C15, SP-K1, SP-K4, GOV-P2, GOV-P5, GOV-HQ9, GOV-DOR1..5]
prefix: WP-M2-
---

# Operational plan M2

SSOT for M2 scope and cut. Format, field meanings, rules M1-R1..R6, gating and size follow [milestone-01.md](milestone-01.md) (M1-01..M1-03, PL-1, ADR-0026) and are not restated. `milestone-02-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; `milestone-02-issue-map.md` = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M2-00 | Partial cut: this plan consumes milestone-01.md §12 (M2-O1..O6 and the deferred stubs) and the DR-N/DR-M rows named there. Rows whose gate is open are cut as WPs (§3); the rest stays coarse (§5) until its gate opens (§6). | [DERIVED milestone-01.md §12; GOV-P2, GOV-DR15] |
| M2-R1 | A row, or a separable part of it, is cut in full (WP block, issue) only when every input it needs exists or is a WP of this plan linked as blocked-by. A part with an open gate stays coarse (§5): no WP ID, no issue, no files named (GOV-DOR5, CEO-55). Content is not invented beyond the DR rows; a shortfall is named (§1.3). | [DECISION ADR-0026 cut rules, applied] |
| M2-R2 | Rules M1-R1..R6 apply to every WP (corpus, host execution, third-party, delivery, evidence, done). WPs whose DoR is confirmed here carry no `hq:hold` (exception: WP-M2-32 until PR #498 is merged) and are sequenced by blocked-by links (PL-2, GOV-HQ9). Backlog `issue_kind`: research for WP-M2-05/06/20/21/22/24/25/30/32/33, qa for WP-M2-08/10/16/18/19/27/28/31, none for implement rows (WP-M2-29 included). Host-measuring WPs (§3.2 `host_execution` with quiet host) need a quiet host. | [DERIVED GOV-HQ9, M1-R4] |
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
| M2-J8 | OQ-28..OQ-30 are answered ([oq28-30-kpi-versions](../evidence/reports/oq28-30-kpi-versions.md), metrics.md 0.13: SP-K1 version 3, SP-K3 version 3 kept, SP-K4 version 3). The functions of both versions are in usn.metrics (stamps version 3); the harness integration remains (WP-M2-29). The SP-K1 part of ML-C11 L2 then has every input (stems of the L1 run, split v2, harness). | [DERIVED metrics.md 0.13, ML-R5, M2-RP8] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M2-S1 | AC-P1 is not reachable with the WPs of §3 alone: rules v1 (DR-AD04, cto decision after WP-M2-28) and the exit pack (M2-C09) keep open gates (§5). WP-M2-28 delivers sigma_take and rho_take on synthetic-voice takes only (no human variability, no DS-REC-I; OQ-16 open): the value anchors ML-C3 L2:classic (ML-D07) and does not stand in for the DS-REC-I sigma_take of metrics.md. The gap is not filled with invented scope. | [DERIVED GOV-P2, M2-R1] |
| M2-S2 | ML-T2 is not reachable with the WPs of §3 alone. Gates that stay open (named in §5): ML-D12 and ML-D13 (ML-C12 and ML-C13 L2 need ML-C11 L2, which is not credited and lists downstream SP-K2..K4 ≥ F as a criterion, today far from met); admission of the aligner weights (German model: BABEL terms unread) and of the Spleeter weights (GOV-DR11); the ordering of ML-D12 against that downstream criterion (cto, before the C12/C13 L2 cut); OQ-13 for DR-M04 L2. OQ-28..OQ-30 no longer gate. WP-M2-29 and 30 carry the SP-K1 part of ML-C11 L2 only. | [DERIVED DR-M01..DR-M03, ML-R5, ML-D12, ML-D13, M2-R1] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M2-X1 | ML-P1 reached: AC-P1 rows 1–7 pass and the listed ML-C levels are credited (ML-R9). | row 1: WP-M2-09/10; row 2: WP-M2-07/08; rows 3, 4: WP-M2-12/19/21/26/27/28, M2-C05; row 5: WP-M2-13/15/16; row 6: WP-M2-17; row 7: M2-C09 | [SOURCE ML-P1, AC-P1] |
| M2-X2 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason. | exit report | [DERIVED GOV-AC4] |
| M2-X3 | Registers reviewed (GOV-RK1), fired TD rows scheduled or deferred (GOV-TD3), ADR revisit triggers checked (GOV-AD2). | exit report | [SOURCE GOV-RK1, GOV-TD3] |
| M2-X4 | Exit PR scope `exit` (GOV-RV3), `docs/evidence/reports/exit-M2.md`, CEO result notice; carrier DR-N29 (M2-C09). | M2-C09 | [SOURCE GOV-V3, GOV-RP2] |

## 3. Work packages (cut in full)

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

33 WPs, all size S. `Depends on`: WP-M1-NN = M1 issue; WP-M2-NN = this plan. `Row`: DR row and stub, or the absorbed coarse row.

| WP | Title | Kind | Prio | Crit | Strand | Row | Depends on | State |
|---|---|---|---|---|---|---|---|---|
| WP-M2-01 | Generate the DS-LIB-FAULT fault-injection library with oracle verdicts | implement | P0 | no | F2 | DR-N02, DR-N25 input; WP-M1-08 (part) | WP-M1-05, WP-M1-09 | merged #70 |
| WP-M2-02 | Generate DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results | implement | P0 | no | F2 | DR-N02, DR-N25 input; WP-M1-08 (part) | WP-M1-05, WP-M1-09 | merged #68 |
| WP-M2-03 | Implement the frozen offline reference tracker for DS-REC-R | implement | P0 | no | F1 | DR-N24; WP-M1-44 (part) | WP-M1-07, WP-M1-29 | merged #72 |
| WP-M2-04 | Define the DS-REC-R replay manifest and replay driver on AT-02 | implement | P0 | no | F1 | DR-N24; WP-M1-44 (part) | WP-M2-03, WP-M1-32 | merged #84 |
| WP-M2-05 | Draft the readiness semantics: DR-IF03 states, transitions, fallback offers, VM-12 scenarios | research | P1 | no | F2 | DR-N30, DR-IF03; WP-M1-59 | — | merged #71 |
| WP-M2-06 | Test headless Gamescope and uinput automation on a hosted runner (DR-EX17) | research | P2 | no | F4 | DR-M16, DR-EX17, DR-TE16 | — | merged #77 |
| WP-M2-07 | Build the product audio measurement tooling for dropouts, latency and synchronicity on AT-02 | implement | P0 | yes | F1 | M2-C01 (tooling part), M2-C03 (tooling part) | — | merged #413 |
| WP-M2-08 | Measure dropouts, synchronicity and latency on DS-GATE-C songs and propose ML-C18 L2 | qa | P0 | yes | F1 | M2-C01 (qa part), M2-C03 (measurement) | WP-M2-07, WP-M2-09 | merged #476 |
| WP-M2-09 | Product: decode and resample the song audio formats of the corpus | implement | P0 | yes | F1 | M2-C02 (playback of corpus audio), M2-C03 (whole corpus songs) | — | merged #407 |
| WP-M2-10 | Measure KPI-02 and the corpus part of KPI-03 with the product | qa | P0 | no | F2 | M2-C02 (corpus check), M2-C06 (corpus check) | WP-M2-09, WP-M2-13 | merged #414 |
| WP-M2-11 | Product: choose microphone and output device in the settings | implement | P0 | no | F1 | M2-C04 (device selection only) | — | merged #408 |
| WP-M2-12 | Product: score with scoring rules v0 in place of naive-0 | implement | P0 | yes | F1 | M2-C05 (rules v0 and deterministic replay only) | — | merged #409 |
| WP-M2-13 | Product: persistent library with rescan and audio-only entries, passing KPI-03 | implement | P0 | no | F2 | M2-C06 (persistence, rescan, audio-only entries, KPI-03 suite) | — | merged #411 |
| WP-M2-14 | Product: song covers in the song list (UID-S3, DR-N25) | implement | P1 | no | F2 | M2-C06 (cover media) | — | merged #406 |
| WP-M2-15 | Product: sing, see the result and continue with the next song from the list, passing KPI-15 | implement | P0 | yes | F1 | M2-C07 (flow and KPI-15 suite) | WP-M2-12 | merged #412, #415 |
| WP-M2-16 | Measure TL-K2.P on DS-GATE-C songs | qa | P0 | no | F1 | M2-C07 (TL-K2.P measurement) | WP-M2-07, WP-M2-09, WP-M2-15 | merged #477 |
| WP-M2-17 | Product: German and English catalogues complete and checked in the gate (DR-N28, ML-C22, KPI-09) | implement | P0 | no | F1 | M2-C08 | — | merged #390 |
| WP-M2-18 | Measure search correctness (KPI-06) and responsiveness (KPI-04) with the product | qa | P1 | no | F2 | M2-C13 (suite at scale and responsiveness) | WP-M2-13 | merged #448 |
| WP-M2-19 | Create the DS-REC-R v1 recordings on DS-GATE-C songs | qa | P0 | yes | F1 | M2-C10 | WP-M2-03, WP-M2-04 | merged #444 |
| WP-M2-20 | Export the pretrained ST1 models to an ONNX-class CPU runtime and check equivalence (DR-EX11 runtime L1) | research | P2 | no | F4 | M2-C12 | WP-M1-47 | merged #437 |
| WP-M2-21 | Compare the live-pitch methods on DS-REC-R v1 and DS-SYN and draft the pitch-method ADR (DR-EX04 part 2) | research | P0 | yes | F1 | M2-C11 | WP-M1-43, WP-M1-56, WP-M2-19 | merged #459 |
| WP-M2-22 | Measure lyrics recognition on DS-DEV stems and propose ML-C14 L1 (DR-EX10 L1) | research | P2 | no | F3 | M2-C14 (DR-M04, L1) | WP-M1-47, WP-M1-50 | merged #486 |
| WP-M2-23 | Assemble auto-prepared DS-DEV songs from the L1 strand outputs, export classic .txt, spot-check play and propose ML-C15 L1 | implement | P1 | no | F3 | M2-C14 (rest of DR-M05) | WP-M1-47, WP-M1-49, WP-M1-50, WP-M1-54 | merged #460 |
| WP-M2-24 | Iterate on the ST2 pitch estimate and note segmentation on DS-DEV stems (DR-EX08, no L2 judgement) | research | P1 | no | F3 | M2-C14 (DR-M02, separable part) | WP-M1-47, WP-M1-49 | merged #462 |
| WP-M2-25 | Measure note-informed placement and the plain-lyrics variant of ST3-A on DS-DEV (DR-EX09, no L2 judgement) | research | P2 | no | F3 | M2-C14 (DR-M03, separable part) | WP-M1-49, WP-M1-50 | merged #467 |

| WP-M2-26 | Product: implement MPM live pitch and feedback | implement | P0 | yes | F1 | M2-C04 | WP-M2-11, WP-M2-12, WP-M2-21 | merged #466 |
| WP-M2-27 | Measure native MPM pitch and feedback in RC-SIM | qa | P0 | yes | F1 | M2-C04 | WP-M2-07, WP-M2-19, WP-M2-26 | merged #487 |
| WP-M2-28 | Measure the classic scoring baseline (VM-09 (a)): KPI-10, TL-K6, sigma_take, rho_take on DS-SYN and DS-REC-R v1 | qa | P0 | no | F1 | M2-C05 (baseline report), M2-C15 (DR-AD04 input) | WP-M2-07, WP-M2-12, WP-M2-19 | partial #489, #491: AT-02 song-clock alignment implemented, diagnostic on one recording; aligned 150-replay TL-K6.D and valid RC-SIM LC-1 repeat open (quiet host) |
| WP-M2-29 | Harness: compute SP-K1 version 3 and SP-K4 version 3 on the stored DS-DEV runs through usn.metrics and reproduce the report values | implement | P1 | no | F3 | M2-C14 (DR-M01, DR-M03 harness integration of OQ-28, OQ-30) | WP-M1-47, WP-M1-50 | merged #488 |
| WP-M2-30 | Judge SP-K1 version 3 on full DS-DEV and propose the ST1 selection (DR-EX07, SP-K1 part of ML-C11 L2) | research | P1 | no | F3 | M2-C14 (DR-M01, SP-K1 part) | WP-M2-29, WP-M1-47 | merged #499 |
| WP-M2-31 | Confirm TL-K5 on DS-GATE-C after the capture start-burst fix | qa | P0 | yes | F1 | M2-C01 (TL-K5 confirmation) | WP-M2-08 | open |
| WP-M2-32 | Find the cause of the TL-K6.D low score tail on the perfect DS-REC-R takes | research | P0 | no | F1 | M2-C05 (DR-AD04 input) | WP-M2-28 | open, held until PR #498 is merged |
| WP-M2-33 | Test segmentation variants and measure the VM-09 ground-truth ceiling for ST2 on DS-DEV stems (DR-EX08, no L2 judgement) | research | P1 | no | F3 | M2-C14 (DR-M02, separable part) | WP-M2-24 | open |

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
notes: Files are the library catalogue of metrics.md DS-LIB-FAULT; the product-side KPI-03 suite is WP-M2-13.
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
notes: 'KPI-06 evidence with the product: WP-M2-18.'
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
notes: 'Recordings: WP-M2-19. R-35: the manifest of WP-M2-04 carries the source-realism note.'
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
notes: 'Consumers: DR-N11 part 2, DR-N22, DR-N23. DS-REC-R v1 manifests: WP-M2-19.'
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

#### WP-M2-07 Build the product audio measurement tooling for dropouts, latency and synchronicity on AT-02

```yaml
id: WP-M2-07
title: Build the product audio measurement tooling for dropouts, latency and synchronicity on AT-02
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N19, DR-N21, DR-IF06, DR-IF09, DR-IF10, TL-K5, TL-K7, KPI-01, AT-02, VM-04, ML-C18, ML-C1
absorbs: M2-C01 (tooling part), M2-C03 (tooling part)
goal: TL-K5, TL-K7 and KPI-01 can be computed from a scripted run of the product with its output captured on AT-02.
deliverables:
- 'tools/src/usn/dropouts.py (new, command usn-audio dropouts): TL-K5 event union per the metrics.md TL-K5 procedure from the product event log (xrun events) and a sink-monitor capture aligned to the rendered reference audio; extends tools/src/usn/audio.py'
- 'tools/src/usn/productrun.py (new): drives the product through the control interface on AT-02 (song list or --usn-song, --usn-present-trace, --usn-event-log), records the sink monitor, and computes TL-K7 (marker onsets vs present trace via usn.presentcontract), KPI-01.RTL software path and KPI-01.FB per the metrics.md procedures; records only under USN_WORK_DIR'
- 'product events or flags the metrics need and the product does not yet emit (pitch-indicator presentation for KPI-01.FB, capture timestamps) in product/core/crates/usn-core and usn-gdext; tools/README.md rows'
acceptance:
- 'Known-answer tests on synthetic captures: inserted gap, sample discontinuity, shifted marker and delayed tone are each recovered within a stated tolerance; a clean capture yields zero events'
- One host smoke run on the DS-FIX sync song produces a report with every quantity of TL-K5, TL-K7 and KPI-01 (software path) or the stated reason it is missing (log in the PR)
- Reports are lyric-free and path-free; no value is presented as threshold evidence
validation: 'Unit tests (VM-01) plus host smoke log (M1-R2: PipeWire on the host).'
depends_on: []
dor: ready
host_execution: host PipeWire (not inside usn-dev); no threshold evidence
corpus: none
notes: 'Test command: scripts/check.sh. AT-03 stays out (OQ-18); a method change to metrics.md is not part of this WP.'
```

#### WP-M2-08 Measure dropouts, synchronicity and latency on DS-GATE-C songs and propose ML-C18 L2

```yaml
id: WP-M2-08
title: Measure dropouts, synchronicity and latency on DS-GATE-C songs and propose ML-C18 L2
kind: qa
role: qa
priority: P0
critical: true
strand: F1
traces: DR-N19, DR-N21, TL-K5, TL-K7, KPI-01, DS-GATE-C, AC-P1 row 2, ML-C18 L2, ML-C1 L2, VM-02, VM-04
absorbs: M2-C01 (qa part), M2-C03 (measurement)
goal: AC-P1 row 2 has valid RC-DEV evidence and KPI-01 has measured values.
deliverables:
- 'host runs with WP-M2-07 tooling per the metrics.md TL-K5, TL-K7 and KPI-01 procedures on the DS-FIX sync song and DS-GATE-C songs (gate-c/v1), LC-1, RC-DEV'
- 'docs/evidence/reports/product-audio-sync.md (KPI-G42 stamps, per-song values by id, invalid runs, limits) with proposed credits ML-C18 L2 and ML-C1 L2/L3 where their maturity-levels.md conditions hold; product defects become issues'
acceptance:
- TL-K5 exposure and TL-K7 song count meet the metrics.md procedure; each is reported as pass or fail against F without restating or changing it
- KPI-01 values reported with session count; AT-02 limits (no device path) stated
- Credit proposal names every unmet ML-D dependency; PR declares scope credit (GOV-RV2) only if a level is proposed
validation: GOV-RV1 (GOV-RV2 if credit); evidence ML-E2.
depends_on:
- WP-M2-07
- WP-M2-09
dor: ready
host_execution: host PipeWire and a visible window on the dev PC, quiet host; RC-DEV (AC-P1 row 2), no RC-SIM
corpus: read-only through the owner wrapper (M1-R1)
notes: 'Test command: scripts/check.sh. No code, threshold or profile change.'
```

#### WP-M2-09 Product: decode and resample the song audio formats of the corpus

```yaml
id: WP-M2-09
title: 'Product: decode and resample the song audio formats of the corpus'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N20, DR-N21, DR-TE04, DR-IF06, KPI-02, AC-P1 rows 1 and 2, ML-C5, ML-C1, ADR-0028, ADR-0027
absorbs: M2-C02 (playback of corpus audio), M2-C03 (whole corpus songs)
goal: A classic song with MP3, FLAC, M4A or WAV audio at any common sample rate plays in the product; today only 16-bit PCM WAV at the device rate does (product/core/crates/usn-core/src/wav.rs).
deliverables:
- 'decoding behind product/core/crates/usn-core (wav.rs or a new decode module, song.rs): MP3, FLAC, M4A/AAC and WAV (formats of ml-f4-coverage-v1.md §3), off the real-time path (DR-AP03); resampling to the device rate'
- 'decoder choice per DR-TE04 with admission: docs/legal/third-party.md rows, runtime SBOM obligations (ADR-0028); the choice is documented in product/README.md; an inadmissible format stays a catalogued error with the finding in the PR'
- 'audio-start behaviour kept responsive: loading stays off the frame loop; memory per song bounded and reported for the longest corpus duration (KPI-02 data)'
acceptance:
- Tests generate fixtures per format and a differing sample rate at test time (no committed media); each plays to the end with the trace valid and duration within one device buffer of the source after resampling
- Seek-free start alignment is tested per format (encoder delay or padding does not shift a click marker beyond a stated tolerance)
- Truncated or unsupported audio gives a catalogued reason with de and en strings; no crash
- scripts/check.sh green locally and in CI; usn-licence-check passes
validation: Unit and headless product tests (VM-01); GOV-RV1 legal row for the decoder.
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: 'Test command: scripts/product-check.sh, then scripts/check.sh. Video playback is not part (research issue #387). No latency or corpus claim.'
```

#### WP-M2-10 Measure KPI-02 and the corpus part of KPI-03 with the product

```yaml
id: WP-M2-10
title: Measure KPI-02 and the corpus part of KPI-03 with the product
kind: qa
role: qa
priority: P0
critical: false
strand: F2
traces: DR-N20, DR-N25, KPI-02, KPI-03, AC-P1 rows 1 and 5, ML-C5 L2, ML-C6 L2, DR-AD03, VM-02
absorbs: M2-C02 (corpus check), M2-C06 (corpus check)
goal: The product's parse/playable share and its duplicate and missing-file detection on the full corpus are measured.
deliverables:
- 'product/tests/corpus_smoke.py (new, not part of check.sh): imports USN_CORPUS_DIR through the product and runs the KPI-02 smoke playback per song via the control interface'
- 'docs/evidence/reports/kpi-02-product.md: KPI-02 and KPI-03 corpus values, failures by catalogued reason, duplicate/missing detection compared with the manifest corpus-v2; counts and ids only'
acceptance:
- Every corpus song is in the denominator; each failure has a catalogued reason; uncatalogued failures become defect issues
- Values are reported against the metrics.md F without restating it; ML-C5 L2 is proposed only if DR-AD03 is accepted and its other conditions hold, else the missing decision is named
- No title, artist, lyric or path in git or in the PR
validation: GOV-RV1 (GOV-RV2 if credit); evidence ML-E2.
depends_on:
- WP-M2-09
- WP-M2-13
dor: ready
host_execution: host, null audio driver admissible for the smoke run if stated; quiet host not required (no timing claim)
corpus: read-only through the owner wrapper (M1-R1)
notes: 'Test command: scripts/check.sh. DR-AD03 is a cto decision (M2-C15).'
```

#### WP-M2-11 Product: choose microphone and output device in the settings

```yaml
id: WP-M2-11
title: 'Product: choose microphone and output device in the settings'
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
traces: DR-N22, DR-N19, DR-SUB01, DR-SUB09, DR-IF06, DR-IF10, ML-C2 L3, ML-C18 L3, UID-F2
absorbs: M2-C04 (device selection only)
goal: A player selects the microphone and output device in the game and sings without command-line flags.
deliverables:
- 'device enumeration in product/core/crates/usn-core (capture.rs, audio.rs, platform layer), persisted choice (prefs.rs); without --usn-mic a normal run captures from the chosen or default input; the stored calibration offset stays per microphone'
- 'settings UI entries in product/godot (settings, focus list) with strings in i18n/{de,en}.po; control interface and state report the choice'
- 'a missing or unplugged chosen device falls back to the default with a visible catalogued notice'
acceptance:
- Headless tests with an injected device list drive selection, persistence across restart, fallback and controller-only operation; no test needs hardware
- Flags --usn-mic, --usn-audio and USN_AUDIO_DEVICE keep their precedence; test runs open no real device
- Screenshots of the settings attached to the PR
validation: Unit and headless product tests (VM-01); a host smoke log with the real device list.
depends_on: []
dor: ready
host_execution: host smoke only
corpus: none
notes: 'Test command: scripts/product-check.sh, then scripts/check.sh. The pitch method stays unchanged (DR-AD02, M2-C04).'
```

#### WP-M2-12 Product: score with scoring rules v0 in place of naive-0

```yaml
id: WP-M2-12
title: 'Product: score with scoring rules v0 in place of naive-0'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N23, DR-IF08, DR-IF07, TD-001, ML-C3, R-27
absorbs: M2-C05 (rules v0 and deterministic replay only)
goal: Product points come from the conformance-passing Rust scoring rules (product/core/crates/scoring), and a logged performance replays to the same result.
deliverables:
- 'product/core/crates/usn-core (score.rs, app.rs, highscore.rs) and usn-gdext call usn-scoring with the song model and the calibrated pitch frames; naive-0 is removed; result screen shows the rule version values'
- 'replay test: --usn-pitch-log plus the song model scored offline by the reference (usn.scoring) equals the product result'
- 'TD-001 closed in docs/registers/technical-debt.md; product/README.md updated'
acceptance:
- Product result equals the reference scoring for the DS-SYN perfect, detuned and silent takes and for a duet voice fixture
- Highscores are stamped with the new rule version; older naive-0 entries are neither mixed into the list nor lost
- The end-to-end ordering test stays green; golden vectors unchanged
validation: Unit and headless product tests (VM-01).
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: 'Test command: scripts/product-check.sh, then scripts/check.sh. Rules v1 (DR-AD04), TL-K6 and the baseline report stay in M2-C05. No edit of the scoring SPEC or vectors.'
```

#### WP-M2-13 Product: persistent library with rescan and audio-only entries, passing KPI-03

```yaml
id: WP-M2-13
title: 'Product: persistent library with rescan and audio-only entries, passing KPI-03'
kind: implement
role: engineer
priority: P0
critical: false
strand: F2
traces: DR-N25, DR-IF03, DR-SUB06, KPI-03, KPI-04, DS-LIB-FAULT, AC-P1 row 5, ML-C6, R-15, R-27
absorbs: M2-C06 (persistence, rescan, audio-only entries, KPI-03 suite)
goal: The product keeps its library across restarts, picks up changes, lists plain audio files with their readiness state and passes the fault-injection oracle.
deliverables:
- 'product/core/crates/library (index.rs) wired into usn-core/songlist.rs: index outside the song folder, shown at start, incremental rescan off the frame loop and on request'
- 'audio-only entries (MP3/WAV/FLAC without .txt) in the product list with a readiness state from usn-readiness, not selectable for singing; de and en strings'
- 'product/tests/test_library_faults.py (new): runs the DS-LIB-FAULT initial state and every mutation step through the product and compares with the oracle'
acceptance:
- KPI-03 DS-LIB-FAULT states are reproduced by the product path with no crash; the test is part of scripts/check.sh
- After a restart the list is shown before the rescan finishes; an unchanged library is not re-parsed (counted, not timed)
- The song folder is never written; the conformance suites and oracles are unchanged, and a conflict between audio-only entries and the oracle is reported, not edited away
validation: Headless product tests (VM-01, VM-12).
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: 'Test command: scripts/product-check.sh, then scripts/check.sh. Corpus part of KPI-03: WP-M2-10.'
```

#### WP-M2-14 Product: song covers in the song list

```yaml
id: WP-M2-14
title: 'Product: song covers in the song list (UID-S3, DR-N25)'
kind: implement
role: engineer
priority: P1
critical: false
strand: F2
traces: DR-N25, UID-S3, ML-C5
absorbs: M2-C06 (cover media)
goal: As issue 385.
deliverables:
- 'issue #385 (authoritative for goal, files, acceptance and test command)'
acceptance:
- As issue 385
validation: As issue 385.
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: Existing issue; not in the issue-creation input.
```

#### WP-M2-15 Product: sing, see the result and continue with the next song from the list, passing KPI-15

```yaml
id: WP-M2-15
title: 'Product: sing, see the result and continue with the next song from the list, passing KPI-15'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N27, DR-SUB09, DR-IF10, KPI-15, AC-P1 row 5, ML-C4 L3:loop, UID-S4
absorbs: M2-C07 (flow and KPI-15 suite)
goal: A song chosen in the song list ends on the scored result screen and leads back to the list; today a list-chosen song returns to the list without a score (usn-gdext/src/lib.rs, presented).
deliverables:
- 'product/core/crates/usn-core/src/app.rs and usn-gdext: result and highscore entry for list-chosen songs; from the result the player returns to the list with the focus kept (next song)'
- 'product/tests/kpi15_adapter.py (new) mapping the product control interface to the usn.flow adapter contract (tools/src/usn/flow.py), run by a test in product/tests'
- 'error paths of the suite (missing audio, invalid song, unplugged microphone) end at the list with a catalogued message (de, en)'
acceptance:
- 'select -> sing -> result -> next works repeatedly in one process by control interface and controller-only input'
- Every usn.flow KPI-15 case passes against the product, or a case that contradicts the product contract is reported as a suite defect and the WP stays open
- Pause, abort and restart tests stay green; screenshots of the flow attached to the PR
validation: Headless product tests (VM-01); evidence ML-E5.
depends_on:
- WP-M2-12
dor: ready
host_execution: none
corpus: none
notes: 'Test command: scripts/product-check.sh, then scripts/check.sh. No maturity credit (ML-D08).'
```

#### WP-M2-16 Measure TL-K2.P on DS-GATE-C songs

```yaml
id: WP-M2-16
title: Measure TL-K2.P on DS-GATE-C songs
kind: qa
role: qa
priority: P0
critical: false
strand: F1
traces: DR-N27, TL-K2, KPI-G09, DS-GATE-C, AC-P1 row 5, ML-C4, VM-02
absorbs: M2-C07 (TL-K2.P measurement)
goal: The wait from choosing a prepared song to its first singable line is measured in the product on the dev PC.
deliverables:
- 'scripted runs per the metrics.md TL-K2 procedure for TL-K2.P (song count, repetitions, restart, page-cache eviction, P-warm diagnostic) with t_play validated at AT-02'
- 'docs/evidence/reports/tl-k2-product.md: TL-K2.P and TL-K2.raw per song id, aggregation per KPI-G09, invalid sessions, limits'
acceptance:
- Procedure conditions of metrics.md are met or each deviation is stated and the value marked diagnostic
- Pass or fail against F is reported without restating or changing it; defects become issues
- Counts and ids only; no corpus text or path in git
validation: GOV-RV1; evidence ML-E2.
depends_on:
- WP-M2-07
- WP-M2-09
- WP-M2-15
dor: ready
host_execution: host PipeWire and a visible window on the dev PC, quiet host; RC-DEV
corpus: read-only through the owner wrapper (M1-R1)
notes: 'Test command: scripts/check.sh. No maturity credit (ML-D08).'
```

#### WP-M2-17 Product: German and English catalogues complete and checked in the gate

```yaml
id: WP-M2-17
title: 'Product: German and English catalogues complete and checked in the gate (DR-N28, ML-C22, KPI-09)'
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
traces: DR-N28, KPI-09, AC-P1 row 6, ML-C22 L3:de
absorbs: M2-C08
goal: As issue 386.
deliverables:
- 'issue #386 (authoritative for goal, files, acceptance and test command)'
acceptance:
- As issue 386
validation: As issue 386.
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: Existing issue; not in the issue-creation input. WPs that add strings keep its check green.
```

#### WP-M2-18 Measure search correctness (KPI-06) and responsiveness (KPI-04) with the product

```yaml
id: WP-M2-18
title: Measure search correctness (KPI-06) and responsiveness (KPI-04) with the product
kind: qa
role: qa
priority: P1
critical: false
strand: F2
traces: DR-M15, KPI-06, KPI-04, DS-Q, DS-LIB-SCALE, ML-C7, VM-02
absorbs: M2-C13 (suite at scale and responsiveness)
goal: Search in the product is checked at library scale and on the corpus, and first responsiveness values exist.
deliverables:
- 'product/tests/measure_search.py (new, not part of check.sh): DS-Q on DS-LIB-SCALE 5,000 and the corpus through the control interface; KPI-04.SRCH/NAV/LIST/IMP from the product event log with tools/src/usn/response.py'
- 'docs/evidence/reports/kpi-06-04-product.md: results per query class (fuzzy separate), KPI-04 values, RC and LC stamps, limits'
acceptance:
- KPI-06 deterministic classes evaluated for every query at both data sets; misses become defect issues
- KPI-04 quantities follow the metrics.md procedure and conditions or are marked diagnostic with the reason
- Corpus queries and per-song results stay under USN_WORK_DIR
validation: GOV-RV1; evidence ML-E2.
depends_on:
- WP-M2-13
dor: ready
host_execution: host with a visible window, quiet host; RC-DEV
corpus: read-only through the owner wrapper (M1-R1)
notes: 'Test command: scripts/check.sh. Search, sort and controller operation are delivered (#367).'
```

#### WP-M2-19 Create the DS-REC-R v1 recordings on DS-GATE-C songs

```yaml
id: WP-M2-19
title: Create the DS-REC-R v1 recordings on DS-GATE-C songs
kind: qa
role: qa
priority: P0
critical: true
strand: F1
traces: DR-N24, DS-REC-R, DS-GATE-C, R-35, AT-02, VM-04, AC-P1 rows 3 and 4, ML-C2, ML-C3
absorbs: M2-C10
goal: Fixed recordings with frozen reference truth exist as input for the live-pitch evaluation and the scoring baseline.
deliverables:
- 'recordings per metrics.md DS-REC-R (count, song coverage, synthetic or agent-made voice) on gate-c/v1 songs, with at least perfect, deviating and poor takes; generation script under tools/ with seed and parameters; audio only under USN_WORK_DIR'
- 'reference truth per recording (usn-reftrack) with spot-check, replay manifest (usn-audio replay) and one AT-02 replay record each'
- 'docs/evidence/reports/ds-rec-r-v1.md: ids, hashes, parameter versions, spot-check findings, source-realism note (R-35); no lyrics, titles or paths'
acceptance:
- Every manifest validates and replays without a detected discrepancy, or the recording is excluded with the reason and the count still meets metrics.md
- Recordings are regenerable from script, seed and corpus hashes
- A voice generator or model beyond the repo tooling is admitted per docs/legal/third-party.md before use
validation: GOV-RV1; evidence ML-E2 (dataset record).
depends_on:
- WP-M2-03
- WP-M2-04
dor: ready
host_execution: host PipeWire (replay); quiet host
corpus: read-only through the owner wrapper (M1-R1); DS-GATE-C songs never enter training
notes: 'Test command: scripts/check.sh. Consumers: M2-C11, M2-C05.'
```

#### WP-M2-20 Export the pretrained ST1 models to an ONNX-class CPU runtime and check equivalence (DR-EX11 runtime L1)

```yaml
id: WP-M2-20
title: Export the pretrained ST1 models to an ONNX-class CPU runtime and check equivalence (DR-EX11 runtime L1)
kind: research
role: researcher
priority: P2
critical: false
strand: F4
traces: DR-N17, DR-EX11, DR-TE11, DR-AD06, ML-C20 L1, ML-F14, SP-K1 (a), DR-DX07, WP-M1-47, SR-H1.F4, SR-SY-T1, ADR-0013, ADR-0023
absorbs: M2-C12
goal: It is known whether the pretrained ST1 models of WP-M1-47 (htdemucs, umxhq) run CPU-only on a vendor-neutral runtime with results equivalent to their framework, and at what RC-DEV cost.
deliverables:
- 'experiments/DR-EX11-runtime/ (new; disposable, ADR-0022): README.md (ADR-0013 fields, equivalence rule); export.py (htdemucs and umxhq from the files pinned in experiments/DR-EX07-st1/models.yaml to an ONNX-class format); separate_onnx.py (one-song CPU worker with the decode and stem outputs of experiments/DR-EX07-st1/separate.py); ex11.py (spot check, timings, thread-cap sweep); requirements-*.txt (pinned); models.yaml (exported files with SHA-256)'
- 'tools/src/usn/metrics.py: sp_k1_vli also exposes its per-frame differences (SP-K1 values and stamp unchanged), with a test in tools/tests/'
- 'docs/evidence/reports/dr-ex11-l1.md and dr-ex11-l1.json (aggregates): export notes per model (runtime and version, steps left outside the exported graph and whether they need the framework), equivalence, RC-DEV timings, limits'
- 'docs/legal/third-party.md rows (runtime, exporter, exported weights); docs/development/development-roadmap.md DR-EX11 result link; docs/strategy/maturity-levels.md §4 ML-C20 only if L1 is proposed'
acceptance:
- 'Each of htdemucs and umxhq either runs one song end to end on CPU through the runtime, or the report names the failing export or inference step with its error; if both are infeasible within the WP, the report states that and takes no drop decision'
- 'Equivalence spot check per exported model on 5 DS-DEV songs drawn with a stated seed from the WP-M1-47 sample: per song, SP-K1 (a) of the runtime stem lies within the 95 % CI of the framework run on the same host (CI: seeded bootstrap over the reference-note frames of that song [PROPOSAL]); the rule is committed before runtime stems are scored; counts within CI and the spread of differences are reported, a miss is reported as not equivalent'
- 'RC-DEV wall time, RTF and peak RSS for framework and runtime per exported model, with a thread-cap sweep at 1, 2, 4 and 8 threads [PROPOSAL]; CPU only; host load stated; values are diagnostic (no SP-K8 or SP-K9 judgement); no RC-SIM run'
- 'ML-C20 L1 is proposed only if at least one model runs on CPU through the runtime and passes the spot check; the proposal states the eval-only status of both models (ADR-0023)'
- 'Weights and exported models only under USN_MODEL_DIR, stems and per-song rows only under USN_WORK_DIR; usn-work headroom checked before runs (R-24)'
validation: GOV-RV1 (GOV-RV2 if ML-C20 L1 is proposed, with GOV-V2); evidence ML-E1 + ML-E2.
depends_on:
- WP-M1-47
dor: ready
experiment:
  served: TL-P5, TL-P4 + BZ-15 (ML-C20)
  hypothesis: 'DR-EX11 L1 part: >= 1 of htdemucs and umxhq exports to a vendor-neutral CPU runtime and is equivalent to its framework run'
  metric: SP-K1 (a) VLI per song (equivalence); RC-DEV time and peak RSS (diagnostic)
  decision_rule: model equivalent when all 5 songs lie within the CI; L1 proposal when >= 1 model is equivalent
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria; no export path for either model within the timebox -> report it
  fallback: reference framework in a worker process (DR-ARC-B) or another model (DR-EX11); the cto decides
host_execution: host (ADR-0021), RC-DEV, CPU only
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only (M1-R5)
notes: 'Test command: scripts/check.sh. Both models are eval-only (ADR-0023); exported weights inherit that and never enter CI, git or the product. The runtime contract prototype tools/src/usn/runtime.py (DR-IF05) exists. No runtime choice (DR-AD06). RC-SIM timings are not part of this WP.'
```

#### WP-M2-21 Compare the live-pitch methods on DS-REC-R v1 and DS-SYN and draft the pitch-method ADR (DR-EX04 part 2)

```yaml
id: WP-M2-21
title: Compare the live-pitch methods on DS-REC-R v1 and DS-SYN and draft the pitch-method ADR (DR-EX04 part 2)
kind: research
role: researcher
priority: P0
critical: true
strand: F1
traces: DR-N11, DR-EX04, DR-TE06, DR-AD02, DR-N18, DR-IF07, TL-K4.S, TL-K3.S, KPI-01, DS-REC-R, DS-SYN, AT-02, VM-04, ML-F2, AC-P1 row 3, R-35, ADR-0013, ADR-0023
absorbs: M2-C11
goal: The cto can decide DR-AD02 from TL-K4.S values per candidate method on synthetic input and on the DS-REC-R v1 recordings.
deliverables:
- 'experiments/DR-EX04-live-pitch/ (extended; disposable, ADR-0022): dr_ex04.py evaluates against DS-REC-R v1 (replay manifests and reference truth under USN_WORK_DIR/runs/ds-rec-r-v1/) and compares methods paired per recording (KPI-G07); README.md part 2 with ADR-0013 fields and decision rules'
- 'methods: the walking-skeleton method of DR-N18 (product/core/crates/pitch, measured from the product per-frame pitch log) and the classical candidates of dr-ex04-part1.md §1; a small neural model of f3-shortlist F3S-01 only if no classical method meets TL-K4.S F on DS-REC-R (eval-only unless admitted)'
- 'docs/evidence/reports/dr-ex04-part2.md and dr-ex04-part2.json: per method TL-K4.S on DS-SYN and DS-REC-R v1 with the reported companion values, TL-K3.S, KPI-01.FB detector part, algorithmic delay, CPU share in RC-SIM LC-1, limits including R-35'
- 'docs/decisions/NNNN-live-pitch-method.md (next free number; DR-AD02) with its row in docs/decisions/README.md'
- 'docs/development/development-roadmap.md DR-EX04 result link; docs/legal/third-party.md rows for any new item'
acceptance:
- TL-K4.S is reported for every method on DS-SYN and on DS-REC-R v1 with CI, injected via AT-02 per the metrics.md procedure, or the deviation is stated and the value marked diagnostic; pass or fail against F is stated without restating or changing it
- Decision rules, parameters and the treatment of note-edge frames and reference onsets (ds-rec-r-v1.md §4) are committed before any method is scored on DS-REC-R; a variant tuned on DS-REC-R is reported separately as selection-biased
- CPU share of the walking-skeleton method (native) is measured in RC-SIM LC-1; part 1 values are reused only for unchanged prototypes and are marked as prototype values
- The ADR names one method or states that none qualifies, with alternatives and revisit trigger
- No maturity level is credited; recordings and per-frame outputs stay under USN_WORK_DIR
validation: GOV-RV1; evidence ML-E2 + ML-E4 (CPU share).
depends_on:
- WP-M1-43
- WP-M1-56
- WP-M2-19
dor: ready
experiment:
  served: TL-P1/TL-P2 + BZ-14, BZ-16 (ML-C2)
  hypothesis: 'DR-EX04: a classical method meets TL-K4.S F on DS-SYN and DS-REC-R v1 with acceptable feedback latency and a small CPU share in RC-SIM LC-1'
  metric: TL-K4.S; TL-K3.S, KPI-01.FB detector part and CPU share reported
  decision_rule: TL-K4.S F per data set; ranking by paired difference (KPI-G07), then octave errors, delay and CPU share; rule committed before scoring
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria; CPU share prevents LC-1 F -> next candidate
  fallback: keep the walking-skeleton method (DR-AD02 interim); coarser pitch classes (ML-F2 fallback)
host_execution: host PipeWire (AT-02) and RC-SIM LC-1 (M1-R2), quiet host; RC-DEV
corpus: none read directly; DS-REC-R v1 files under USN_WORK_DIR derive from DS-GATE-C songs and never enter training (M1-R1)
notes: 'Test command: scripts/check.sh. Part 1: dr-ex04-part1.md §7. Dataset record: ds-rec-r-v1.md. Product adoption of a method is M2-C04.'
```

#### WP-M2-22 Measure lyrics recognition on DS-DEV stems and propose ML-C14 L1 (DR-EX10 L1)

```yaml
id: WP-M2-22
title: Measure lyrics recognition on DS-DEV stems and propose ML-C14 L1 (DR-EX10 L1)
kind: research
role: researcher
priority: P2
critical: false
strand: F3
traces: DR-M04, DR-EX10, DR-TE10, ML-C14 L1, ML-D14, SP-K5, AC-T2 row 4, OQ-13, R-02, R-06, R-24, ADR-0013, ADR-0023
absorbs: M2-C14 (DR-M04, unconditional L1 part)
goal: First SP-K5 values per language and the RAM need of the ASR candidates exist, as input for ML-T2 and for OQ-13.
deliverables:
- 'experiments/DR-EX10-st3r/ (new; disposable, ADR-0022): README.md (ADR-0013 fields, sample and decision rules), harness, requirements-*.txt (pinned), models.yaml (weights with URL and SHA-256)'
- 'ASR candidates of f3-shortlist F3S-06 on the WP-M1-47 vocal stems of a stated DS-DEV sample (English and German at least), CPU only'
- 'docs/evidence/reports/st3r-l1.md and st3r-l1.json: SP-K5 per language and candidate (usn.metrics.sp_k5), observed text hallucination on non-vocal passages, indicative peak RAM and time in RC-SIM LC-0 on >= 3 songs, limits'
- 'docs/legal/third-party.md rows; docs/strategy/maturity-levels.md §4 ML-C14 (L1 proposal); docs/development/development-roadmap.md DR-EX10 result link'
acceptance:
- Sample and decision rules are committed before any song is scored; DS-DEV only (M1-R5); usn-work headroom checked before runs (R-24)
- ML-C14 L1 is proposed only if at least one candidate runs end to end and SP-K5 is reported per language; no SP-K5 F or Q judgement and no L2 claim
- RC-SIM runs are valid (PID in scope, host hygiene) or reported as not obtained; weights only under USN_MODEL_DIR; transcripts and per-song rows only under USN_WORK_DIR
validation: GOV-RV2 with GOV-V2 (L1); evidence ML-E1 + ML-E2 (+ indicative ML-E4).
depends_on:
- WP-M1-47
- WP-M1-50
dor: ready
experiment:
  served: TL-P4 + BZ-11 (ML-C14)
  hypothesis: 'DR-EX10 L1 part: >= 1 admissible-conditional ASR candidate produces text from a vocal stem with measurable SP-K5 within the RC-SIM memory limit'
  metric: SP-K5 (WER, CER) per language; peak RAM in RC-SIM (indicative)
  decision_rule: no threshold at L1
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria; model RAM exceeds the RC-SIM memory limit with no smaller variant
  fallback: ML-A3 (user-supplied or embedded lyrics)
host_execution: host; RC-DEV, RC-SIM LC-0 for the RAM values (M1-R2)
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only
notes: 'Test command: scripts/check.sh. L2 stays behind OQ-13 (M2-C14). Recognition is not adopted by this WP.'
```

#### WP-M2-23 Assemble auto-prepared DS-DEV songs from the L1 strand outputs, export classic .txt, spot-check play and propose ML-C15 L1

```yaml
id: WP-M2-23
title: Assemble auto-prepared DS-DEV songs from the L1 strand outputs, export classic .txt, spot-check play and propose ML-C15 L1
kind: implement
role: engineer
priority: P1
critical: false
strand: F3
traces: DR-M05, ML-C15 L1, ML-D15, KPI-16, AC-T2 row 5, ML-C1 L1, ML-C5, DR-IF01, OQ-14, ADR-0013, ADR-0023
absorbs: M2-C14 (rest of DR-M05)
goal: A classic .txt assembled from real strand outputs parses with the reference codec and plays in the product.
deliverables:
- 'tools/src/usn/strandrun.py (new) with tools/tests/test_strandrun.py (synthetic input only): converts the ST1 stem (WP-M1-47), ST2 notes (variant voiced, st2-l1.md §7), ST3-A syllable onsets (WP-M1-50, text from the .txt with timing stripped) and a beat grid (st2-l1.md §7) into usn.strands/0, runs usn.assemble and exports through the reference codec'
- 'product/tests/spotcheck_export.py (new): plays an exported .txt with its accompaniment stem in the product through the control interface; a headless test of the same path on a synthetic fixture runs in scripts/check.sh'
- 'docs/evidence/reports/st4-l1.md: selected song ids, outcome and reason code per song, counts of unpaired notes and syllables, KPI-16 results, spot-check records, limits'
- 'docs/strategy/maturity-levels.md §4 ML-C15 (L1 proposal); docs/legal/third-party.md use field of the eval-only inputs'
acceptance:
- The pairing rule for strand notes and syllables is written before the corpus run; it invents no note, syllable or timing, and everything left unpaired is counted
- On a seeded draw of >= 5 DS-DEV songs that have all strand outputs, every song ends in an export or a catalogued reason code
- Every export passes KPI-16 against the reference codec; the KPI-16 suite is green in scripts/check.sh
- ML-C15 L1 is proposed only if at least one corpus song is exported and its spot-check play in the product succeeds; otherwise the report names the blocking reasons and the PR is a partial delivery
- Stems, lyrics, exports and per-song rows stay under USN_WORK_DIR
validation: GOV-RV2 with GOV-V2 (L1); evidence ML-E1 + ML-E2; VM-01 (KPI-16).
depends_on:
- WP-M1-47
- WP-M1-49
- WP-M1-50
- WP-M1-54
dor: ready
experiment:
  served: TL-P4/TL-P3 + BZ-11 (ML-C15)
  hypothesis: 'ML-C15 L1: the L1 strand outputs of at least one DS-DEV song assemble into a .txt that passes KPI-16 and plays'
  metric: KPI-16; export count per reason code (diagnostic); no SP-K6 or SP-K7
  decision_rule: L1 proposed when >= 1 song is exported, passes KPI-16 and plays
  timebox: 1 implement job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria; no selected song assembles under the written pairing rule
  fallback: line-level placement (SP-F7, usn.lyricline); classic .txt (SP-F1)
host_execution: host with a visible window for the spot-check play; RC-DEV; no RC-SIM
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only (M1-R5)
notes: 'Test command: scripts/check.sh. Existing parts: usn.assemble, usn.lyricline, usn.pipeline, product assembly crate (#337). Readiness verdict, confidence-driven display and SP-K6 belong to ML-C15 L2/L3. No data-model decision (OQ-14).'
```

#### WP-M2-24 Iterate on the ST2 pitch estimate and note segmentation on DS-DEV stems (DR-EX08, no L2 judgement)

```yaml
id: WP-M2-24
title: Iterate on the ST2 pitch estimate and note segmentation on DS-DEV stems (DR-EX08, no L2 judgement)
kind: research
role: researcher
priority: P1
critical: false
strand: F3
traces: DR-M02, DR-EX08, DR-TE08, ML-C12, SP-K2, SP-K3, R-05, R-24, ADR-0013, ADR-0023
absorbs: M2-C14 (DR-M02, separable part)
goal: It is known how far a better f0 estimate and segmentation move SP-K2 and SP-K3 from the L1 diagnostic best.
deliverables:
- 'tools/src/usn/contour.py: default voicing gate changed per st2-l1.md §7 recommendation 1, with known-answer tests in tools/tests/test_contour.py'
- 'experiments/DR-EX08-st2/ (extended): further f0 estimator and segmentation variants per st2-l1.md §7 recommendations 2 and 3; decision rules for this iteration in README.md'
- 'docs/evidence/reports/st2-iter2.md and st2-iter2.json: SP-K2, SP-K3 and the frame diagnostic on the st2-l1 sample, paired against variant voiced; docs/development/development-roadmap.md DR-EX08 result link; docs/legal/third-party.md rows for new items'
acceptance:
- Variants and decision rules are committed before the sample is scored; DS-DEV only (M1-R5)
- At least one further admissible f0 estimator is compared, or the report names why none ran; eval-only items are diagnostics only (ADR-0023)
- SP-K2 and SP-K3 are reported per variant with CI and paired differences; no F judgement, no L2 claim, no selection; selection bias is stated (KPI-G40)
- Stems, notes and per-song rows stay under USN_WORK_DIR
validation: GOV-RV1; evidence ML-E1 + ML-E2.
depends_on:
- WP-M1-47
- WP-M1-49
dor: ready
experiment:
  served: TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12)
  hypothesis: a second admissible f0 estimator or an added onset cue improves SP-K2 or the onset F over variant voiced beyond the paired CI
  metric: SP-K2; SP-K3
  decision_rule: a variant is a DR-M02 candidate when its paired difference to voiced has a 95 % CI above zero
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria, including two consecutive iterations below noise
  fallback: ML-A4 contour scoring (SP-F5)
host_execution: host, RC-DEV, CPU only; no resource claim
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only
notes: 'Test command: scripts/check.sh. L2 judgement and ST2 selection ADR stay coarse (M2-C14: ML-D12).'
```

#### WP-M2-25 Measure note-informed placement and the plain-lyrics variant of ST3-A on DS-DEV (DR-EX09, no L2 judgement)

```yaml
id: WP-M2-25
title: Measure note-informed placement and the plain-lyrics variant of ST3-A on DS-DEV (DR-EX09, no L2 judgement)
kind: research
role: researcher
priority: P2
critical: false
strand: F3
traces: DR-M03, DR-EX09, DR-TE09, ML-C13, SP-K4, SP-A3.4, SP-F6, R-06, R-24, ADR-0013, ADR-0023
absorbs: M2-C14 (DR-M03, separable part)
goal: The open ST3-A method questions of DR-EX09 are measured before the L2 judgement run.
deliverables:
- 'experiments/DR-EX09-st3a/ (extended): note-informed placement on the ST2 notes of WP-M1-49 (SP-A3.4), a per-song global-offset check, and a plain-lyrics input variant through usn.syllabify (SP-F6); decision rules in README.md'
- 'docs/evidence/reports/st3a-iter2.md and st3a-iter2.json: SP-K4 per language and variant on the WP-M1-50 sample, paired against the L1 candidate, with the text-syllable diagnostic; docs/development/development-roadmap.md DR-EX09 result link; docs/legal/third-party.md use field'
acceptance:
- Variants and decision rules are committed before the sample is scored; DS-DEV only (M1-R5)
- Every variant reports SP-K4 per prioritised language with CI and paired differences; songs not scored are counted
- No F judgement, no L2 claim, no admission of weights; the weights stay as registered
- Lyrics text, stems and per-song rows stay under USN_WORK_DIR
validation: GOV-RV1; evidence ML-E1 + ML-E2.
depends_on:
- WP-M1-49
- WP-M1-50
dor: ready
experiment:
  served: TL-P4/TL-P1 + BZ-11 (ML-C13)
  hypothesis: note-informed placement or an offset check raises the SP-K4 syllable share over the L1 candidate for at least one prioritised language
  metric: SP-K4 per language
  decision_rule: a variant is kept for the L2 run when its paired difference has a one-sided 95 % lower bound above zero
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria
  fallback: the L1 candidate unchanged; line-level SP-F7
host_execution: host, RC-DEV, CPU only; no resource claim
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only
notes: 'Test command: scripts/check.sh. Full DS-DEV L2 judgement, resource profile for it and ST3-A selection ADR stay coarse (M2-C14: ML-D13, admission).'
```

#### WP-M2-26 Product: implement MPM live pitch and feedback

```yaml
id: WP-M2-26
title: 'Product: implement MPM live pitch and feedback'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N22, DR-IF07, DR-AD02, ADR-0031, ML-C2, TL-K4.S
absorbs: M2-C04
goal: Native MPM supplies the product live pitch and feedback with deterministic scoring replay.
deliverables:
- 'product/core/crates/pitch: own MPM implementation behind DR-IF07 with ADR-0031 prototype parameters; no DS-REC-R-tuned thresholds'
- 'product/core/crates/usn-core and product/godot: integrate live feedback to ML-C2 L3 and preserve per-frame pitch logging and WP-M2-12 scoring replay'
acceptance:
- DS-SYN known-answer vectors test voiced, unvoiced and pitch cases; DR-IF07 contract and existing scoring replay remain deterministic
- Live capture and feedback use the native detector; retain the walking-skeleton method until WP-M2-27 verifies ADR-0031 adoption conditions
validation: 'scripts/product-check.sh; scripts/check.sh.'
depends_on:
- WP-M2-11
- WP-M2-12
- WP-M2-21
dor: ready
host_execution: none
corpus: none
notes: 'Native adoption and ML-C2 credit depend on WP-M2-27; no maturity level is credited here.'
```

#### WP-M2-27 Measure native MPM pitch and feedback in RC-SIM

```yaml
id: WP-M2-27
title: Measure native MPM pitch and feedback in RC-SIM
kind: qa
role: qa
priority: P0
critical: true
strand: F1
traces: DR-N22, DR-EX04, DR-IF07, ADR-0031, TL-K4.S, TL-K3.S, KPI-01.FB, AT-02, ML-C2, R-35
absorbs: M2-C04
goal: Verify ADR-0031 adoption against product measurements and report live-feedback evidence.
deliverables:
- 'docs/evidence/reports/native-mpm.md and native-mpm.json: product per-frame pitch log on DS-SYN and DS-REC-R v1 via AT-02; TL-K4.S, TL-K3.S, KPI-01.FB and RC-SIM LC-1 CPU share with ML-E2 and ML-E4 evidence'
acceptance:
- TL-K4.S F holds on both datasets and CPU wall share stays below the DR-EX04 stop value for adoption; otherwise retain the walking-skeleton method and report the failed condition
- Report measured feedback latency and pitch metrics, host hygiene, uncertainty and R-35 limits; no per-song corpus outputs enter the repo
- Scoring replay remains deterministic; propose ML-C2 credit only with required evidence and declared PR scope
validation: 'scripts/check.sh; host AT-02 and quiet-host RC-SIM measurements per M1-R4 and ADR-0018.'
depends_on:
- WP-M2-07
- WP-M2-19
- WP-M2-26
dor: ready
host_execution: 'host AT-02; RC-SIM LC-1, quiet_host'
corpus: 'DS-REC-R v1 under USN_WORK_DIR; no corpus copy'
notes: 'Use product per-frame pitch logs; prototype measurements do not establish native adoption.'
```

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

#### WP-M2-29 Harness: compute SP-K1 version 3 and SP-K4 version 3 on the stored DS-DEV runs through usn.metrics and reproduce the report values

```yaml
id: WP-M2-29
title: 'Harness: compute SP-K1 version 3 and SP-K4 version 3 on the stored DS-DEV runs through usn.metrics and reproduce the report values'
kind: implement
role: engineer
priority: P1
critical: false
strand: F3
traces: DR-M01, DR-M03, ML-C11, ML-C13, SP-K1, SP-K4, KPI-G42, KPI-G43, ADR-0020
absorbs: M2-C14 (DR-M01 and DR-M03, harness integration of the KPI versions decided in metrics.md 0.13)
goal: The DR-EX07 and DR-EX09 harnesses compute SP-K1 (a) and SP-K4 as defined in metrics.md 0.13 through usn.metrics (functions and known-answer tests delivered with the plan PR #478) and reproduce the recomputed report values, before any judged run (ML-R5).
deliverables:
- 'experiments/DR-EX07-st1/st1.py: ΔL and VLI-L through the vectorised equivalent of usn.metrics.sp_k1_level_change_db (equal within 0.01 dB on synthetic audio, test in tools/tests/); a report command that recomputes ΔL and VLI-L from the stored stems'
- 'experiments/DR-EX09-st3a/st3a.py: the text-syllable share through usn.metrics.sp_k4_song (version 3) instead of the own vocabulary-character diagnostic; README reproduce commands updated for both harnesses'
acceptance:
- ΔL and VLI-L of the five methods on the stored st1-l1 stems reproduce the values of oq28-30-kpi-versions §2.1 within 0.01 dB (run through the owner wrapper; the stored rows are the oracle, not committed)
- SP-K4 text-syllable share of ctc/spleeter on the stored st3a-l1 rows reproduces §4.1 (en 0.851, de 0.928 to three digits)
- Stamps of both KPIs read version 3 in the harness output; SP-K3 unchanged (version 3)
- No song, lyrics or audio enters the repository (M1-R1); scripts/check.sh passes
validation: GOV-RV1; evidence ML-E1.
depends_on:
- WP-M1-47
- WP-M1-50
dor: ready
host_execution: host, tools environment; quiet host not required (no timing claim)
corpus: fixtures for the tests; the stored runs only through the owner wrapper (M1-R1), DS-DEV only
notes: 'Test command: scripts/check.sh. The definitions are in metrics.md (SP-K1, SP-K4) and the functions in usn.metrics; this WP changes no definition and no threshold.'
```

#### WP-M2-30 Judge SP-K1 version 3 on full DS-DEV and propose the ST1 selection

```yaml
id: WP-M2-30
title: Judge SP-K1 version 3 on full DS-DEV and propose the ST1 selection (DR-EX07, SP-K1 part of ML-C11 L2)
kind: research
role: researcher
priority: P1
critical: false
strand: F3
traces: DR-M01, DR-EX07, DR-TE07, ML-C11, ML-D12, SP-K1, R-02, R-14, R-24, ADR-0011, ADR-0013, ADR-0023
absorbs: M2-C14 (DR-M01, SP-K1 part)
goal: The SP-K1 (a) criterion of ML-C11 L2 is judged on full DS-DEV with the metrics.md 0.13 definition, and the ST1 selection and the admission rows are proposed, so that the open L2 criteria are named exactly.
deliverables:
- 'experiments/DR-EX07-st1/ (extended): decision rules for this run in README.md, committed before any song is scored; the baseline `centre` and the admissible candidate (Spleeter 2stems) on every DS-DEV song; eval-only separators only on the songs of the L1 sample as upper reference (ADR-0023); resumable batches'
- 'docs/evidence/reports/st1-l2.md and st1-l2.json: SP-K1 (a) VLI-L and ΔL per method with CI, paired difference to the baseline on its one-sided bound (KPI-G06 (3), KPI-G07), F components (1) and (2) of SP-K1 judged, per-stratum spread reported; downstream SP-K2..K4 with this stem quoted from the existing reports with their gap to F (component (3) not judged); songs not scored counted'
- 'docs/legal/third-party.md: admission checklist result proposed for the Spleeter weights (use, terms read, training data statement); docs/development/development-roadmap.md DR-EX07 result link; the ST1 selection proposal (candidate, baseline fallback per f3-shortlist F3S-03 stated gap) as a section of the report, no ADR file and no ML-C11 L2 credit'
acceptance:
- Rules and the sample are committed before scoring; DS-DEV only (M1-R5); no held-out song (KPI-G40); usn-work headroom checked before the run (R-24)
- SP-K1 (a) is computed by usn.metrics version 3 (WP-M2-29) and stamped (KPI-G42); the judged statistic is recomputable from the stored rows with the harness report command
- The report states which criteria of ML-C11 L2 hold and which stay open: downstream F, admission, selection ADR; it claims no L2 credit
- Stems, per-song rows and weights only under USN_WORK_DIR and USN_MODEL_DIR
validation: GOV-RV1 (legal row for the register rows); evidence ML-E2.
depends_on:
- WP-M2-29
- WP-M1-47
dor: ready
experiment:
  served: TL-P4 + BZ-11 (ML-C11)
  hypothesis: the admissible Spleeter stem beats the `centre` baseline on VLI-L over full DS-DEV with the one-sided bound below 0 and keeps ΔL >= -3 dB
  metric: SP-K1 (a) VLI-L paired difference; ΔL median
  decision_rule: SP-K1 F components (1) and (2) hold or do not hold as judged; both outcomes are reported
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria; no admissible candidate beats the baseline (then ST1 relies on the baseline per F3S-03)
  fallback: baseline `centre` stem
host_execution: host, RC-DEV, CPU only; no resource claim (SP-K8 belongs to L4); quiet host not required
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only
notes: 'Test command: scripts/check.sh. Stays coarse (M2-C14): ML-C11 L2 credit (downstream F, admission decision, selection ADR), ML-C12 and ML-C13 L2 (ML-D12, ML-D13).'
```

#### WP-M2-31 Confirm TL-K5 on DS-GATE-C after the capture start-burst fix

```yaml
id: WP-M2-31
title: Confirm TL-K5 on DS-GATE-C after the capture start-burst fix
kind: qa
role: qa
priority: P0
critical: true
strand: F1
traces: TL-K5, KPI-01, ML-C18, ML-C1, AC-P1 row 2, BZ-17, AT-02, ADR-0017, ADR-0018
absorbs: M2-C01 (TL-K5 confirmation)
goal: TL-K5 F is shown or missed on the product build that contains the capture start-burst fix (#492), so AC-P1 row 2 has a current value.
deliverables:
- 'TL-K5 per metrics.md on DS-GATE-C songs, RC-DEV LC-1, exposure >= 2 h of valid passes, procedure of docs/evidence/reports/product-audio-sync.md §3 (same tooling, host hygiene, stream-start split)'
- 'docs/evidence/reports/product-audio-sync.md §1, §4, §7, §8 updated to this run and its JSON per pass; product commit and run ids stamped (KPI-G42)'
acceptance:
- Events are counted from all three TL-K5 sources; stream-start and in-play events are reported separately and together; Poisson CI or rule of three (KPI-G06)
- Invalid runs (host hygiene) are excluded with reason and counted; a foreign CPU burst is reported, never subtracted from the verdict
- RC-SIM-STRESS is run only if metrics.md §2.1 triggers it
- No credit is claimed unless the report meets GOV-RV2; otherwise the credit proposal names the open items
validation: 'GOV-RV1; evidence ML-E2; scripts/check.sh.'
depends_on:
- WP-M2-08
dor: ready
host_execution: 'host PipeWire (AT-02), RC-DEV LC-1, quiet_host (M1-R4)'
corpus: 'DS-GATE-C songs read-only through the owner wrapper (M1-R1)'
notes: 'Test command: scripts/check.sh. #492 (PR #494) is merged. Capture buffer size and the KPI-01 device path stay out (AT-03, OQ-18).'
```

#### WP-M2-32 Find the cause of the TL-K6.D low score tail on the perfect DS-REC-R takes

```yaml
id: WP-M2-32
title: Find the cause of the TL-K6.D low score tail on the perfect DS-REC-R takes
kind: research
role: researcher
priority: P0
critical: false
strand: F1
traces: TL-K6, DR-AD04, DR-N23, DR-EX06, VM-09, AT-02, ML-C3, R-35
absorbs: M2-C05 (DR-AD04 input)
goal: The cause of the 3.88..24.16 % TL-K6.D range on the five perfect takes (scoring-baseline-classic.md, aligned replay) is known and attributed to replay injection, live pitch, timing alignment or the scoring rules, so DR-AD04 can address it.
deliverables:
- 'tools/src/usn/scorebase.py: per replay the injection offset and the product pitch log recorded (`--pitch-log`), with a test'
- 'Aligned replays of the five perfect takes, RC-DEV, enough replays per take to reproduce the low tail; per-note score differences between high and low replays'
- 'docs/evidence/reports/scoring-baseline-classic.md: new section with the attribution, the per-note evidence and a proposal (tool fix, product fix or rule change for DR-AD04)'
acceptance:
- Decision rules for the attribution are committed before the replays are scored
- The attribution is shown on per-note data of low and high replays of the same take, not inferred from totals
- A tool or product defect found is filed as one issue with the evidence; no rule change is made here (DR-AD04 stays a cto decision)
- Audio only under USN_WORK_DIR; ids and statistics only in git
validation: 'GOV-RV1; evidence ML-E2; scripts/check.sh.'
depends_on:
- WP-M2-28
dor: ready
experiment:
  served: VM-09 (a) + BZ-18 (ML-C3)
  hypothesis: the low tail comes from replay-time offset or pitch timing, not from the rules v0 note scoring
  metric: TL-K6.D range and per-note score difference
  decision_rule: a source is the cause when holding it fixed removes the low tail on all five takes
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria
  fallback: report the tail as unexplained; DR-AD04 drafts with the measured spread
host_execution: 'host PipeWire (AT-02), RC-DEV; quiet host not required'
corpus: 'DS-REC-R v1 under USN_WORK_DIR, DS-GATE-C songs read-only through the owner wrapper (M1-R1)'
notes: 'Test command: scripts/check.sh. Input: the aligned TL-K6.D values of all five perfect takes (3.88..24.16 %) from PR #498 (WP-M2-28, refs #482), not yet in scoring-baseline-classic.md on main. Issue #501 carries `hq:hold` until #498 is merged and the report states these values; then remove the label. The RC-SIM LC-1 repeat that remains in WP-M2-28 is not needed; no blocked-by link to #482.'
```

#### WP-M2-33 Test segmentation variants and measure the VM-09 ground-truth ceiling for ST2 on DS-DEV stems

```yaml
id: WP-M2-33
title: Test segmentation variants and measure the VM-09 ground-truth ceiling for ST2 on DS-DEV stems (DR-EX08, no L2 judgement)
kind: research
role: researcher
priority: P1
critical: false
strand: F3
traces: DR-M02, DR-EX08, DR-TE08, ML-C12, SP-K2, SP-K3, VM-09, R-05, R-24, ADR-0013, ADR-0023
absorbs: M2-C14 (DR-M02, separable part)
goal: It is known how much of the ST2 gap to F is reachable (VM-09 ceiling) and whether segmentation moves SP-K2/SP-K3, per st2-iter2.md §9 recommendations 2 and 3.
deliverables:
- 'experiments/DR-EX08-st2/ (extended): pre-registered variants `+med+onset` and syllable-informed segmentation from realistic syllabification of plain lyrics; decision rules in README.md'
- 'VM-09 ground-truth ceiling of SP-K2 and the frame share on the st2-l1 sample'
- 'docs/evidence/reports/st2-iter3.md and st2-iter3.json; docs/development/development-roadmap.md DR-EX08 result link; docs/legal/third-party.md rows for new items'
acceptance:
- Variants and decision rules are committed before the sample is scored; DS-DEV only (M1-R5)
- SP-K2 and SP-K3 per variant with CI and paired difference to the st2-iter2 best; ceiling reported with CI; no F judgement, no L2 claim, no selection; selection bias stated (KPI-G40)
- Stems, notes and per-song rows stay under USN_WORK_DIR
validation: GOV-RV1; evidence ML-E1 + ML-E2.
depends_on:
- WP-M2-24
dor: ready
experiment:
  served: TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12)
  hypothesis: a segmentation variant improves SP-K2 or the onset F over the st2-iter2 best beyond the paired CI
  metric: SP-K2; SP-K3; VM-09 ceiling
  decision_rule: a variant is a DR-M02 candidate when its paired difference has a 95 % CI above zero
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 stop criteria, including two consecutive iterations below noise
  fallback: ML-A4 contour scoring (SP-F5)
host_execution: host, RC-DEV, CPU only; no resource claim
corpus: read-only through the owner wrapper (M1-R1); DS-DEV only
notes: 'Test command: scripts/check.sh. L2 judgement and ST2 selection ADR stay coarse (M2-C14: ML-D12).'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links (M2-R4). Chains: WP-M1-05/09 → 01 ∥ 02; WP-M1-07/29 → 03 → 04 (also WP-M1-32) → 19; 07 ∥ 09 → 08; 09 ∥ 13 → 10; 12 → 15 → 16 (also 07, 09); 13 → 18; WP-M1-47 → 20; WP-M1-43/56 and 19 → 21; WP-M1-47/50 → 22; WP-M1-47/49/50/54 → 23; WP-M1-47/49 → 24; WP-M1-49/50 → 25; 11/12/21 → 26; 07/19/26 → 27; 07/12/19 → 28; WP-M1-47/50 → 29 → 30 (also WP-M1-47); 08 → 31; 28 → 32; 24 → 33; 05, 06, 11, 14, 17 stand alone.

## 5. Coarse rows and their state

`Delivered` lists merged PRs. The remaining part with an open gate has no WP, no issue and no named files; it is cut by plan PR (GOV-DR15) when the gate opens (§6), takes the next free WP-M2 number and lists the C-ID in `absorbs`.

| ID | DR row: content | Delivered (merged PRs) | Cut as | Remaining coarse part → gate |
|---|---|---|---|---|
| M2-C01 | DR-N19: audio engine (ML-C18 L2) | partial: audio clock and output driver #291, capture #344, xrun events #341, calibration #296, #343, #361; measurement #476, start-burst fix #494 | WP-M2-07, 08, 31 | none |
| M2-C02 | DR-N20: product codec and song model (ML-C5 L3; KPI-02 F on corpus) | partial: codec #289, #324, song model #305, playback through the model #341, duet voice in the core #336, unplayable songs marked #372 | WP-M2-09, 10 | none |
| M2-C03 | DR-N21: timeline and presentation (ML-C1 L3) | partial: timeline #319, lyrics, highway and present trace #341, play screen #366, #379 | WP-M2-07, 08, 09 | none |
| M2-C04 | DR-N22: live pitch in product (ML-C2 L3) | partial: pitch detector #293, capture and live pitch #344, native MPM pitch and feedback #466, RC-SIM measurement #487 | WP-M2-11, 26, 27 | none |
| M2-C05 | DR-N23: scoring in product and baseline (ML-C3 L3:classic) | partial: rules v0 in the core #292, #326, highscores #364; baseline report #489, aligned replay #491 (TL-K6.D F fail, KPI-10 F pass, sigma_take, rho_take) | WP-M2-12 (rules v0), WP-M2-28 (baseline report: KPI-10, TL-K6, sigma_take, rho_take), WP-M2-32 (TL-K6.D tail cause) | rules v1 → DR-AD04 (cto decision, §5 M2-C15), M2-C04 delivered |
| M2-C06 | DR-N25: library v1 | partial: scan and index in the core #294, #338, song list #345, readiness reasons #372 | WP-M2-10, 13, 14 | none |
| M2-C07 | DR-N27: game flow loop (ML-C4 L3:loop) | partial: headless loop #323, session #321, #380, sing from the list #379, TL-K2.P measurement #477 | WP-M2-15, 16 | none |
| M2-C08 | DR-N28: German catalogue and KPI-09 check (ML-C22 L3:de) | partial: catalogues and locale switch #291 | WP-M2-17 | none |
| M2-C09 | DR-N29: ML-P1 exit pack, carrier of M2-X4 (qa) | — | — | whole row → the WPs of M2-C01..C08 and C13 merged and the coarse part of M2-C05 delivered |
| M2-C10 | DR-N24 creation: DS-REC-R v1 | tooling: WP-M2-03/04 | WP-M2-19 | none |
| M2-C11 | DR-N11 part 2 and DR-AD02: live-pitch evaluation on DS-REC-R, pitch-method ADR (research) | — | WP-M2-21 | none |
| M2-C12 | DR-N17: runtime L1 (DR-EX11 start), optional (research) | — | WP-M2-20 | none |
| M2-C13 | DR-M15: search and selection, KPI-06 | partial: sort and search core #306, product sort, search and controller operation with oracle tests #367, KPI-06 and KPI-04 measurement #448 | WP-M2-18 | none |
| M2-C14 | DR-M01..M05: ML-T2 F3 lane: strands to L2, ST3-R L1, assembly and export prototype (research, implement) | partial (DR-M05): assembly in the core #337; corpus split and harness #363, #373, lyrics recognition #486, auto-prepared songs #460, ST2 iteration #462, ST3-A placement #467, SP-K1/SP-K4 version 3 harness #488, ST1 L2 run #499 | WP-M2-22 (DR-M04 L1), 23 (rest of DR-M05), 24, 33 (DR-M02 part), 25 (DR-M03 part), 29 (harness integration of SP-K1/SP-K4 version 3), 30 (DR-M01, SP-K1 part) | DR-M01 rest: ML-C11 L2 credit → downstream SP-K2..K4 ≥ F with the selected stem, admission of the Spleeter weights (GOV-DR11), selection ADR; DR-M02 L2 judgement and selection ADR → ML-D12 (ML-C11 L2 credited); DR-M03 L2 judgement on full DS-DEV and selection ADR → ML-D13 (ML-C11 L2 credited), admission of the aligner weights (GOV-DR11; German model: BABEL terms); ordering of ML-D12/ML-D13 against the downstream criterion of ML-C11 L2 → cto decision before the cut; DR-M04 L2 → OQ-13 |
| M2-C15 | DR-AD02, DR-AD03, DR-AD04: decisions of the cto plan cycle, not WPs | — | — | DR-AD02 accepted (ADR-0031); DR-AD03 accepted (ADR-0030); DR-AD04 → rules-v1 ADR after the WP-M2-28 report (VM-09 (a)) and WP-M2-32; the draft consumes its values and is not cut before they exist (M2-R1) |

Open product issues outside the coarse rows: duet voice choice (#354), song video playback research (#387, DR-TE04).

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M2-RP5 | DR-AD04 accepted and M2-C04 delivered | Cut the rest of M2-C05; then M2-C09 once its gate holds | cto | [DERIVED DR-N23, DR-N29] |
| M2-RP8 | WP-M2-30 merged, or ML-C11 L2 credited, or the ML-D12 ordering decided (§1.3) | Cut the parts of M2-C14 (DR-M01 rest, DR-M02, DR-M03) whose gates (§5) then all hold | cto (GOV-DR15) | [DERIVED ML-R5, ML-D12, ML-D13] |
| M2-RP9 | OQ-13 answered so that recognition is required for BZ1 | Cut DR-M04 L2 | cto (GOV-DR15) | [DERIVED DR-M04, ML-D14] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD02: ADR-0031; DR-AD03: ADR-0030; cut conventions ADR-0026 |
| Open questions | OQ-12 Ref (WP-M2-05); OQ-13 gates DR-M04 L2 (§5); none added |
| Risks | R-35 handled in WP-M2-03/04/19/21/28; R-05 in WP-M2-24; R-06 in WP-M2-22/25; R-02 in WP-M2-21..25, 30 (register rows); R-24 in WP-M2-22..25, 30; R-28 in WP-M2-06; R-15 in WP-M2-13; R-27 in WP-M2-12/13 |
| Technical debt | TD-001 paid by WP-M2-12 |
