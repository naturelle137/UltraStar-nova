---
id: milestone-01
title: Operational plan M1 – evidence baseline (ML-T1), product-stack decision and walking skeleton
status: approved
version: 0.4
date: 2026-11-30
depends_on: [src-00, maturity-levels, metrics, strategic-roadmap, development-roadmap, governance, process, technology-candidates, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015, ADR-0016, ADR-0018, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0024, ADR-0025, ADR-0026, ADR-0027]
traces: [CEO-01, CEO-16, CEO-17, CEO-34, CEO-35, CEO-50, CEO-52, CEO-54, CEO-55, CEO-56, CEO-60, CEO-61, ML-T1, ML-P1, ML-F1..ML-F8, AC-T1, AC-P1, SR-H1, SR-SY-T1, SR-SY-P1, SR-PR4, SR-PR10, SR-LA1..SR-LA5, DR-N01..DR-N32, DR-EX01..DR-EX11, DR-AD01, DR-AD02, DR-U2, GOV-P2, GOV-P5..GOV-P7, GOV-OB1, GOV-HQ9, GOV-TD3]
prefix: WP-M1-
---

# Operational plan M1

This file is authoritative (SSOT). `docs/planning/milestone-01-issues.yaml` is a one-time creation input (same IDs): consumed at activation, not maintained afterwards; GitHub issues are the operational copy, updated by the cto after re-plan PRs to this file. Process for plans, DoR/DoD, review scopes, exit: docs/governance/process.md (GOV-P2, GOV-DOR*, GOV-DOD*, GOV-RV*, GOV-V3). Thresholds, data sets, RC/LC/VM/AC rows: docs/strategy/metrics.md (never restated here, KPI-G01).

## 0. Frame and plan rules

| ID | Statement | Marker |
|---|---|---|
| M1-00 | This plan answers CEO-17: first milestone, work packages (WP = GitHub issue, GOV-P5), priorities, dependencies, responsibilities, acceptance criteria, experiments, validation, exit conditions. It consumes development-roadmap.md §12 rows by ID (DR-U2). Product implementation is planned here, not done. | [SOURCE CEO-17]; [DERIVED DR-U2] |
| M1-01 | Marker convention for §4: every WP block is [DERIVED] from the DR row(s) in its `traces`; the cut into WPs, priorities, critical flags, strands, gating and order are [DECISION ADR-0026]. Values inside WP fields point to SSOT IDs. A merged WP keeps the lowest ID and lists `absorbs`; deferred IDs keep a stub in §12; IDs are not renumbered. | [DECISION ADR-0026] |
| M1-02 | Field meanings: `priority` P0 = output needed by an M1 exit condition (§1.4); P1 = not exit-gating, useful for M1 evidence or the M2 critical path; P2 = optional/conditional, carried over without blocking exit. `critical` = on a hypothesised critical chain (§5) [HYPOTHESIS, re-assessed by the cto, SR-U1]. `strand` = SR-S1..S4 as F1..F4 (planning ownership, ADR-0019); X = cross-cutting. `dor` = DoR status at plan time (GOV-DOR1..5); "ready" means complete except open WP dependencies, which are GitHub blocked-by links. | [DECISION ADR-0026] |
| M1-03 | Size: every WP is S (one HQ job, one reviewable PR, GOV-P5). A DR row is split only where HQ kinds differ or one job would exceed one reviewable PR; related S items of one DR row are merged into one WP. | [DERIVED GOV-P5, DR-00]; cut [DECISION ADR-0026] |

| ID | Plan rule (applies to every WP that names it; M1-R4..R6 apply to all) | Marker |
|---|---|---|
| M1-R1 | Corpus: read `USN_CORPUS_DIR` read-only; per-song outputs (stems, annotations, lyrics text, recordings) only under `USN_WORK_DIR`; commit only lyric-free manifests, split/gate ID lists and aggregated reports; no song text, audio, video or covers in the repo, CI or CI artefacts. A WP needing the corpus waits for OQ-03 (blocking); fixture work proceeds (DR-DEP01). | [SOURCE ADR-0006, CEO-34, GOV-DOD2]; [DERIVED DR-DEP01] |
| M1-R2 | Host execution: every RC-SIM-measured process runs on the host inside `usn-rcsim` (WP-M1-23), never via `distrobox enter`; tooling through host `uv`; product/slice dev builds host-runnable. A run with any measured PID outside the scope or with an invalid host-hygiene verdict does not count. Jobs running inside `usn-dev` call the host via `distrobox-host-exec`. Long exposures are scheduled overnight (DR-DX11; none planned in M1). | [SOURCE ADR-0021, ADR-0018, KPI-11 (a), DR-DX02] |
| M1-R3 | Third-party: register rows per the scope of ADR-0027 in the PR that first uses the item (shipped/runtime components, model weights incl. training-data terms, datasets/songs/media incl. eval-only, assets, evidence-relevant external programs with strong-copyleft/NC/unknown licence); dev/build/test tools are covered by the committed lockfile and the automated licence check of WP-M1-02. NC/research-only items are eval-only (ADR-0023) and never enter CI; GPL/AGPL admissible in product and tools (ADR-0028; AGPL-3.0 compatibility required, copied/ported code per licensing.md §Third-party code); weights pinned by URL + SHA-256 in a committed model manifest, never committed (DR-DX07). | [DECISION ADR-0027]; [SOURCE ADR-0023]; [DECISION ADR-0028] |
| M1-R4 | Delivery and gating: implement/docs WPs whose DoR is confirmed in this plan are created without `hq:hold`, backlog `planned` (P2 `deferred`) and sequenced only by GitHub blocked-by links; the issue puller delivers them. `hq:hold` stays only on decision issues, research/qa WPs (enqueued by the cto; PR `Refs #N`; cto closes after merge, GOV-HQ9), WP-M1-41 (until the cto writes the VM-10 values) and the skeleton WPs 52/54/56/57 (until the cto writes the DR-AD01 file paths, once for all). Docs backlog rows set `issue_kind: docs` (R-32). Stack slices are `implement` WPs with disposable code under `experiments/` (ADR-0022), so the PR monitor delivers them. One independent review per PR; PR description = GOV-HO1; credit PRs declare scope `credit` (GOV-RV2), the exit PR `exit` (GOV-RV3). | [DERIVED GOV-HQ9, hq/issue_pull.py, GOV-HO1]; gating [DECISION ADR-0026] |
| M1-R5 | Evidence: all M1 evidence uses RC-DEV, RC-SIM, DS-FIX/DS-SYN or DS-DEV/DS-GATE-C; no held-out (DS-HO) evaluation in M1 (AC-T1 needs none; KPI-G41 budget untouched). L1 credits carry no threshold; the L2 credits of M1 (ML-C23 via KPI-12 suite, ML-C19 via KPI-11 F) use thresholds already on `main` (GOV-DOR3, ML-R5). F3 research WPs carry ADR-0013 fields (GOV-DOR2). | [SOURCE ML-R5, KPI-G40, KPI-G41, ADR-0013]; [DERIVED AC-T1] |
| M1-R6 | Done: GOV-DOD1..DOD8 for every WP (not repeated per WP). Code under `experiments/` is disposable and never imported (ADR-0022); kept shortcuts become TD rows (GOV-TD1). | [SOURCE process.md §3, ADR-0022] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M1-D1 | Name | M1 – Evidence baseline and walking skeleton | [DECISION ADR-0026] |
| M1-D2 | Goal | (a) The F3/F4 evidence baseline exists and is credited: curated corpus subset with frozen split, validated harness, operational and reproducible NUC simulation profile, first measured values per strand (ML-T1). (b) The product stack is decided on slice evidence (DR-AD01) and the first playable classic loop runs on the dev PC as a walking skeleton at L1 (DR-N18). | [DERIVED SR-H1.F1..F4, ML-T1, DR-INT01..INT03]; cut [DECISION ADR-0026] |
| M1-D3 | Targets (ML) | ML-T1 complete (AC-T1 rows 1–5; ML-C23 ≥ L2, ML-C19 ≥ L2, ML-C11..C13 ≥ L1, ML-C15 = L0). ML-P1 partial: ML-C1, ML-C2, ML-C3, ML-C5, ML-C22 at L1 (ML-C21 L1, ML-C4 L1:loop where evidenced); DR-AD01 accepted. DR-AD02 and DS-REC-R move to M2 (§12). | [SOURCE maturity-levels.md §7.2]; partial cut [DECISION ADR-0026] |
| M1-D4 | Strategic frame | SR-H1 (first two sync points SR-SY-T1, SR-SY-P1); both tracks staffed from the start (SR-PR4, ADR-0015 d); critical strands F3+F4 (ML-T1) and F1 (ML-P1 path via F4 stack evidence). | [SOURCE SR-H1, SR-PR4, ADR-0015] |

### 1.2 Justification of the cut

| ID | Reason | Marker |
|---|---|---|
| M1-J1 | ML-T1 needs no product stack (ADR-0020 tooling in Python) and is on the F3+F4 critical path (SR-SY-T1): its work starts on activation. | [DERIVED ADR-0015 d, ADR-0020, SR-SY-T1] |
| M1-J2 | Every ML-P1 product row after DR-AD01 (DR-N19..N29) depends on stack-specific files, build and layout; cutting them before DR-AD01 is speculative (CEO-55; GOV-DOR5 asks for named files; rolling wave DR-02, SR-U2). | [DERIVED DR-DEP11, DR-02, SR-U2] |
| M1-J3 | The walking skeleton yields working software early (CEO-01, CEO-54) and tests the stack choice while code is small, inside the OQ-25 veto window (R-26). | [DERIVED CEO-01, CEO-54, R-26] |
| M1-J4 | A full-ML-P1 M1 would place about 25 more WPs behind one uncertain decision and delay the first exit/re-plan point (SR-U1); capacity realism (CEO-56, R-16). Instead M2 is cut as soon as DR-AD01 is accepted (RP-07). | [DERIVED CEO-56, R-16, GOV-P2] |
| M1-J5 | Cheap lookahead is included where it feeds M1 evidence: scoring reference (SR-LA2; ML-C3 L1), VM-08 as preferred basis for AC-T1 row 4 (P1), live-pitch evaluation part 1 (P1). DS-REC-R, DR-EX04 part 2/DR-AD02, runtime L1 and the readiness draft move to M2 (§12). | [SOURCE SR §5.1]; inclusion [DECISION ADR-0026] |
| M1-J6 | The playable loop comes early: slices need only the usable RC-SIM wrapper (WP-M1-23), not the KPI-11 evidence run; DR-N10 is planning-owned by F1, so slices do not wait behind the F4 measurement chain. Product chain: 02 → 03 → 23 ∥ 32 ∥ 05 → 33 ∥ 35 → 37 → 52 → 54 → 56 → 57 (8 edges). | [DERIVED DR-N10, DR-AP05]; [DECISION ADR-0026] |

### 1.3 Not in M1

| ID | Item | Where | Marker |
|---|---|---|---|
| M1-N1 | ML-P1 deepening and exit: DR-N19 audio engine, N20 product codec, N21 timeline, N22 live pitch in product, N23 scoring rules v1 in product, N25 library, N27 game flow, N28 German catalogue + KPI-09 check, N29 ML-P1 exit pack; AC-P1 as a whole | M2 (§12) | [DECISION ADR-0026] |
| M1-N2 | ML-T2 L2 work and selection ADRs (DR-M01..M06), ST3-R L1 (DR-M04) | M2/M3 | [SOURCE DR §13] |
| M1-N3 | ML-P2 work (DR-M10..M16), packaging, Gamescope integration in product, gate package, RC-SIM-CAL script | later | [SOURCE DR §13] |
| M1-N4 | Product code before DR-AD01; held-out evaluations; owner NUC sessions (no release gate in M1, GOV-RG3); public release; multi-singer (OQ-17 default) | — | [SOURCE DR-DEP11, ML-R7, GOV-RG3, OQ-17] |
| M1-N5 | Deferred M1 candidates with stub IDs (WP-M1-08, 44, 45, 46, 51, 59): library fixtures, DS-REC-R, DR-EX04 part 2 + DR-AD02, runtime L1, readiness draft | M2 (§12) | [DECISION ADR-0026] |

### 1.4 Exit conditions

| ID | Condition | Evidence / carrier | Ref | Marker |
|---|---|---|---|---|
| M1-X1 | ML-T1 reached: AC-T1 rows 1–5 pass and ML-C23 L2, ML-C19 L2, ML-C11/C12/C13 L1 are credited (ML-R9) | WP-M1-22 (row 1), WP-M1-25/27 (row 2), WP-M1-47/49/50 (row 3), WP-M1-41 (row 4; WP-M1-40 preferred basis, else cto-confirmed provisional values), WP-M1-14 (row 5) | metrics.md §9 AC-T1; maturity-levels.md §7.2 | [SOURCE ML-T1, AC-T1] |
| M1-X2 | DR-AD01 ADR accepted (merged); GOV-T3 veto notice sent | WP-M1-37 + cto notice | DR §3.3, GOV-DR10 | [DERIVED DR-AD01] |
| M1-X3 | Walking skeleton credited: ML-C1, ML-C2, ML-C5, ML-C22 L1 (WP-M1-57), ML-C3 L1 (WP-M1-38); DR-IF10 contract tests and the CI end-to-end test (DR-TV04) green on `main` (ML-E5). AC-P1 is not claimed. | WP-M1-38, WP-M1-52/54/56/57 | maturity-levels.md §5 L1 | [DECISION ADR-0026] |
| M1-X4 | OB-01 sent; every item answered or defaulted and recorded (GOV-ES6); OQ-03 answered (needed by M1-X1, else RP-01) | WP-M1-01 + cto records | GOV-OB1, GOV-ES6 | [DERIVED GOV-OB1] |
| M1-X5 | All P0 WPs merged or superseded by a recorded re-plan (§11); open P1/P2 WPs carried over to M2 with reason | exit report | GOV-AC4 | [DECISION ADR-0026] |
| M1-X6 | Registers reviewed (GOV-RK1); fired TD rows scheduled or deferred with reason (GOV-TD3); ADR revisit triggers checked (GOV-AD2) | exit report | process.md §8 | [SOURCE GOV-RK1, GOV-TD3] |
| M1-X7 | Exit PR merged after GOV-RV3 review; exit report `docs/evidence/reports/exit-M1.md` (GOV-RP2); CEO result notice | WP-M1-61 | GOV-V3, GOV-RP2 | [SOURCE ADR-0025] |

## 2. Activation preconditions (outside the WPs)

| ID | Precondition | Done by | Ref | Marker |
|---|---|---|---|---|
| M1-A1 | Project registered in Agent HQ with status `paused` and the GOV-H1 settings | coordinator / HQ flow | CEO-35, ADR-0010, GOV-H1 | [SOURCE ADR-0010] |
| M1-A2 | Repository setup GOV-H5 (labels `work-package`, `hq:hold`, `decision` among others; no further labels needed) | maintainer action | GOV-H5 | [SOURCE GOV-H5] |
| M1-A3 | GOV-H3: `docs` jobs touching docs/strategy, docs/governance, docs/planning not local-first (WP-M1-01, WP-M1-41) | HQ flow | GOV-H3, R-29 | [SOURCE GOV-H3] |
| M1-A4 | 37 WP issues created idempotently from milestone-01-issues.yaml (labels, blocked-by links via the issue-dependencies API), mapping recorded in `docs/planning/milestone-01-issue-map.md`, backlog rows written (`state`, `next_action`, `issue_kind` for docs). WP-M1-60 is not created up front. | coordinator | GOV-HQ9, GOV-P2 | [DERIVED GOV-HQ9]; procedure [DECISION ADR-0026] |
| M1-A5 | CEO sets the HQ project status `active` (project go) | CEO | CEO-35, GOV-DR21 | [SOURCE CEO-35] |
| M1-A6 | Recommended precondition for the ML-T1 research/qa wave (WP-M1-14 onward): GOV-H2 (issue puller supports research/qa kinds) and GOV-H8 (PR-monitor ownership of research/qa/docs PRs). This is an HQ change outside this repository. Fallback without it: GOV-HQ9 interim path, expected latency about 3 cto cycles per research/qa WP (enqueue, review, merge/close; §5 M1-CP-L), R-34 | HQ flow (cto proposes) | GOV-H2, GOV-H8 | [PROPOSAL]; latency [HYPOTHESIS] |
| M1-A7 | After WP-M1-03 merges: HQ docs job adds `usn-dev` to agent-hq `org/environment.md`; `toolbox = "usn-dev"` in portfolio.toml | cto (HQ) | ADR-0021, GOV-H1 | [SOURCE ADR-0021] |

## 3. Owner inputs: bundle OB-01 (prepared and sent by WP-M1-01)

One decision issue + one `hq escalate --default-after 168`; blocking item first; reply format "1 <path> 2 ok 3a …" (GOV-T2, GOV-ES3/ES4). Total effort to answer: about 15–20 min; accepted owner tasks add their own effort [PROPOSAL basis OQ rows]. Items and defaults are [SOURCE] of the cited OQ/GOV rows; the bundle composition is [DERIVED GOV-OB1 (a), DR-N32, SR §6.1].

| ID | Item | Decision class | Blocking | Default if unanswered (reversible) | Owner effort | Needed by |
|---|---|---|---|---|---|---|
| OB-01.1 | OQ-03 corpus path (`USN_CORPUS_DIR`) and permission scope (analysis; training only as ADR-0011 fallback; subsets) | GOV-DR4/DR8 (CEO-ordered, CEO-05/34) | yes, corpus credits only | Hold: corpus WPs wait, fixture work continues; re-raised once in the next bundle (GOV-ES4) | minutes + path provision | WP-M1-14 (then 22, 40, 47, 49, 50) |
| OB-01.2 | OQ-01 `lscpu`, `free -m` (gaming mode) and storage on the NUC | GOV-DR8 (CEO-ordered, CEO-61) | no | RC-SIM v0.1 N250 reading stays [HYPOTHESIS]; no strategic redirect (KPI-G33) | about 10 min | WP-M1-25 assumption list; SR-DP02 |
| OB-01.3 | OQ-17 MVP scope and release roles | GOV-DR2 | no | DR-REL1 option (a): ML-P2 as MVP, one singer at a time | minutes | M2 planning (SR-DP01) |
| OB-01.4 | OQ-25 preference/constraint on product language or UI framework | CEO preference; cto decides (GOV-DR10) | no | cto decides by DR-TE01/02 criteria (DR-TC05 high); GOV-T3 veto window after the ADR | minutes | WP-M1-28, WP-M1-37 |
| OB-01.5 | OQ-26 distribution channel (early notice) | GOV-DR4 | no | owner-installable CI artefact only; no public channel | minutes | ML-P2 gate |
| OB-01.6 | OQ-27 strong-copyleft components / GPL predecessor code: **answered 2026-11-30 (ADR-0028), do not ask again** | — | no | admissible; combined work AGPL-3.0 | — | — |
| OB-01.7 | OQ-13 lyrics policy (early notice, answer optional now) | GOV-DR2/DR4 | no | report TL-K1 variants V0..V2 without headline claim; no external lyrics service | minutes | ML-P3 scope (SR-DP04) |
| OB-01.8 | Consent question (GOV-DR8, GOV-HQ4): OQ-16 recorded performances (about 3 h, VM-07); OQ-18 loopback cable once (minutes); OQ-20 oracle labels (about 1.5 h) and listening sessions (about 15 min each); OQ-21 optional sudo rule | GOV-DR8 | no (OQ-16 blocks SP-K6 at ML-P3 only) | no; fallbacks DR-DEP03..DR-DEP05, AT-02 + backend latency, provisional frozen values | as listed | WP-M1-60 (created only on consent); M2 (OQ-18 for ML-C18 L2) |
| OB-01.9 | GOV-H7 HQ directive exception "owner tasks explicitly assigned or accepted by the CEO for a project" | CEO decision (GOV-DR3) | no | no directive change; C-19 project handling stands | minutes | — |

## 4. Work packages

### 4.1 Summary (authoritative for ID, kind, priority, critical flag, strand and dependencies)

37 WPs created at activation plus 1 conditional (WP-M1-60, docs, P2): implement 22, research 7, qa 6, docs 2; P0 35, P1 2, P2 0. Merged WPs keep the lowest ID (column Absorbs); deferred IDs: §12. `Depends on` lists WP numbers (WP-M1-NN). Role per kind: implement → engineer, research → researcher, qa → qa, docs → writer (GOV-R2..R6). [DECISION ADR-0026]

| WP | Title | Kind | Prio | Crit | Strand | DR / EX | Depends on | Absorbs | Gate at activation |
|---|---|---|---|---|---|---|---|---|---|
| WP-M1-01 | Prepare and send the H1 owner input bundle (OB-01) | docs | P0 | no | X | DR-N32 | — | — | planned; blocked-by sequences |
| WP-M1-02 | Bootstrap the tools/ uv project with lint, tests and a dependency licence check in check.sh and CI | implement | P0 | yes | F3 | DR-N01, DR-DX03, DR-DX08 | — | — | planned; blocked-by sequences |
| WP-M1-03 | Add the usn-dev setup script, data-directory conventions, work-dir retention and the evidence/experiment skeleton | implement | P0 | yes | F3 | DR-N01, DR-DX01, DR-DX04, DR-DX05, DR-DX10 | 02 | 04 | planned; blocked-by sequences |
| WP-M1-05 | Generate seeded DS-FIX fixtures: classic .txt variants/defects, synthetic audio and the sync song | implement | P0 | yes | F2 | DR-N02, DR-DX06 | 03 | 06 | planned; blocked-by sequences |
| WP-M1-07 | Render DS-SYN synthetic performances with graded error families | implement | P0 | no | F2 | DR-N02 | 05, 09 | — | planned; blocked-by sequences |
| WP-M1-09 | Define the song-model schema v0 and codec conformance suite, and implement the reference .txt parser/validator | implement | P0 | yes | F2 | DR-N03, DR-AD03 default | 05 | 10 | planned; blocked-by sequences |
| WP-M1-11 | Implement the reference .txt writer and the KPI-16 round-trip suite | implement | P0 | yes | F2 | DR-N03 | 09 | — | planned; blocked-by sequences |
| WP-M1-12 | Implement the lyric-free corpus manifest and stratified frozen gate-list/split selection | implement | P0 | yes | F2 | DR-N04, DR-N06 | 09, 03 | 13 | planned; blocked-by sequences |
| WP-M1-14 | Measure classic corpus coverage (ML-F4) and freeze gate-c/v1 | qa | P0 | yes | F2 | DR-N04, DR-EX05, DR-AD03, DR-AD07 | 12 · owner: OQ-03 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-15 | Implement the evidence report builder, evaluation run driver, held-out ledger and recompute command | implement | P0 | yes | F3 | DR-N05 | 03, 16 | 20 | planned; blocked-by sequences |
| WP-M1-16 | Implement ground-truth derivation from classic .txt (SP-C2) | implement | P0 | yes | F3 | DR-N05 | 11 | — | planned; blocked-by sequences |
| WP-M1-17 | Implement the SP-K1 (a), SP-K2, SP-K3 and SP-K4 metrics with known-answer tests | implement | P0 | yes | F3 | DR-N05 | 16, 05 | 18, 19 | planned; blocked-by sequences |
| WP-M1-21 | Implement the DS-CUR structural screening procedure (SP-C3) | implement | P0 | yes | F3 | DR-N06 | 12, 16 | — | planned; blocked-by sequences |
| WP-M1-22 | Screen the corpus, freeze split/v1 and report harness self-consistency (ML-C23 L1/L2) | qa | P0 | yes | F3 | DR-N06 | 14, 15, 17, 21 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-23 | Implement the usn-rcsim wrapper with PID-in-scope check, host-hygiene sampling and KPI-11 (a)/(d) checks | implement | P0 | yes | F4 | DR-N07a, DR-EX01 part 1 | 03 | 24 | planned; blocked-by sequences |
| WP-M1-25 | Measure KPI-11 (a) and (d) on the host and propose ML-C19 L1 (DR-EX01 part 1) | qa | P0 | yes | F4 | DR-N07a, DR-EX01 | 23 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-26 | Admit free DS-FIX/B-CAL songs, fetch them by hash and implement the B-CAL v0 workload | implement | P0 | no | F4 | DR-N07b, DR-DS02, DR-DX06, DR-DX07 | 23, 29 | 31 | planned; blocked-by sequences |
| WP-M1-27 | Measure KPI-11 (b) with B-CAL v0 and propose ML-C19 L2 (DR-EX01 part 2) | qa | P0 | yes | F4 | DR-N07b, DR-EX01 part 2 | 25, 26 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-28 | Scan product-stack candidates, pre-screen licences and shortlist two stack bundles | research | P0 | no | X | DR-N09 | — · owner: OQ-25 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-29 | Scan F3, live-pitch and runtime candidates, evaluation datasets and free vocal songs; pre-screen licences | research | P0 | no | X | DR-N09, DR-DS01..DR-DS03 | — | 30 | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-32 | Implement AT-02 virtual-loopback audio test tooling | implement | P0 | no | F4 | DR-EX03 | 03 | — | planned; blocked-by sequences |
| WP-M1-33 | Build stack slice A end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03) | implement | P0 | yes | F1 | DR-N10, DR-EX02, DR-EX03 | 28, 32, 05, 23 | 34 | planned; blocked-by sequences |
| WP-M1-35 | Build stack slice B end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03) | implement | P0 | yes | F1 | DR-N10, DR-EX02, DR-EX03 | 28, 32, 05, 23 | 36 | planned; blocked-by sequences |
| WP-M1-37 | Compare the stack slices and draft the DR-AD01 product-stack ADR | research | P0 | yes | F1 | DR-N10, DR-AD01 | 33, 35 · owner: OQ-25 answered or its 168 h default elapsed | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-38 | Specify scoring rules v0 with golden vectors and implement the scoring reference with batch interface and KPI-10 suite | implement | P0 | no | F1 | DR-N12, DR-AD04 default (rules v0) | 09, 07, 11 | 39 | planned; blocked-by sequences |
| WP-M1-40 | Run VM-08 degradation sensitivity and derive candidate SP-K2..SP-K4 F values (DR-EX06 part) | qa | P1 | no | F1 | DR-N12, DR-EX06 | 38, 22, 07 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-41 | Record the ML-T2 F thresholds and the SP-K1 baseline method in metrics.md (VM-10) | docs | P0 | no | F1 | DR-N12 | 47 | — | hq:hold until cto VM-10 values |
| WP-M1-42 | Implement TL-K4.S and TL-K3.S measurement procedures with known-answer tests | implement | P0 | no | F1 | DR-N11, DR-N18 | 15, 07 | — | planned; blocked-by sequences |
| WP-M1-43 | Evaluate classical live-pitch methods on DS-SYN offline and streaming (DR-EX04 part 1) | research | P1 | no | F1 | DR-N11, DR-EX04 | 42, 29, 25, 32 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-47 | Measure the ST1 baseline and pretrained separation candidates on DS-DEV and propose ML-C11 L1 (DR-EX07 L1) | research | P0 | yes | F3 | DR-N13, DR-EX07 | 22, 17, 29, 25 | 48 | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-49 | Measure the ST2 transcription baseline on L1 stems and propose ML-C12 L1 (DR-EX08 L1) | research | P0 | yes | F3 | DR-N14, DR-EX08 | 47, 17 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-50 | Measure ST3-A known-lyrics alignment on L1 stems and propose ML-C13 L1 (DR-EX09 L1) | research | P0 | yes | F3 | DR-N15, DR-EX09 | 47, 17 | — | hq:hold; cto enqueues (GOV-HQ9) |
| WP-M1-52 | Create the product app shell with build, CI job, i18n, platform boundary, event log and test-automation interface | implement | P0 | yes | F1 | DR-N18, DR-AD01 | 37 | 53 | hq:hold until cto writes DR-AD01 paths |
| WP-M1-54 | Play a classic fixture song through the product song model on the audio clock with lyrics and note highway | implement | P0 | yes | F1 | DR-N18 | 52, 11 | 55 | hq:hold until cto writes DR-AD01 paths |
| WP-M1-56 | Capture the microphone and show live pitch with the simplest classical method | implement | P0 | yes | F1 | DR-N18, DR-AD02 default | 54, 32 | — | hq:hold until cto writes DR-AD01 paths |
| WP-M1-57 | Close the playable loop with naive score, result screen and CI end-to-end test, and propose the skeleton L1 credits | implement | P0 | yes | F1 | DR-N18 | 56 | 58 | hq:hold until cto writes DR-AD01 paths |
| WP-M1-60 | Prepare the recorded-performance owner package (VM-07) after CEO consent | docs | P2 | no | X | DR-N31 | 01 · owner: OQ-16 consent = yes | — | not created until OQ-16 consent |
| WP-M1-61 | Assemble the M1 exit pack: exit report, ML-T1 state update and register review | qa | P0 | yes | X | DR-N29 pattern | 01, 14, 22, 27, 37, 41, 47, 49, 50, 57 | — | hq:hold; cto enqueues (GOV-HQ9) |

### 4.2 WP details

Field order: id · title · kind · role · priority · critical · strand · traces · goal · deliverables (paths per ADR-0022) · acceptance (checkable) · validation (VM/KPI/AC, review scope) · depends_on · owner_inputs · dor · experiment (ADR-0013 fields: served capability TL-P + BZ criterion, hypothesis, metric, decision rule, timebox, stop, fallback) · host_execution (M1-R2) · corpus (M1-R1) · notes.

#### WP-M1-01 Prepare and send the H1 owner input bundle (OB-01)

```yaml
id: WP-M1-01
title: Prepare and send the H1 owner input bundle (OB-01)
kind: docs
role: writer
priority: P0
critical: false
strand: X
traces: DR-N32, GOV-OB1 (a), GOV-HQ4, GOV-H7, GOV-T2, SR §6.1, OQ-01, OQ-03, OQ-13, OQ-16, OQ-17, OQ-18, OQ-20, OQ-21, OQ-25, OQ-26, R-23
goal: The CEO receives one compact bundle with every H1 owner input; each item states its reversible default, so only corpus credits wait (OQ-03).
deliverables:
- 'docs/planning/owner-bundle-01.md: GOV-T2 bundle (scope, total owner effort, reply format, items in GOV-T1 fields, blocking item first) with exactly the items of milestone-01.md §3'
- GitHub decision issue with that body (gh issue create --label decision --label hq:hold --body-file ...)
- 'one hq escalate (German, <= 2 lines + issue link; --recommendation = the §3 defaults incl. ''OQ-03: hold, fixture work continues''; --default-after 168), sent by this job (roles/_protocol.md)'
- 'docs/registers/open-questions.md: Answer/Ref of every bundled OQ gets ''asked in OB-01 (#N)''; no row closed'
acceptance:
- Bundle file lists exactly the §3 items in GOV-T2 order, each with all GOV-T1 fields
- OQ-03 is marked blocking with a hold recommendation; every other item names its non-blocking default (GOV-OB3)
- 'The consent question covers OQ-16, OQ-18, OQ-20, OQ-21 with effort per item and ''default: no, fallbacks apply'' (GOV-HQ4)'
- GOV-H7 is presented as a CEO decision with default 'no directive change'
- Decision issue exists with labels decision + hq:hold; escalation id and issue link are in the PR handover
- 'No CEO answer is anticipated: no OQ row is closed, no ADR written'
validation: Review GOV-RV1 against governance.md GOV-ES3..ES5, GOV-OB1..OB4, GOV-T1/T2; link check (scripts/check.sh).
depends_on: []
dor: ready
host_execution: none
corpus: none
notes: Answers are recorded by the cto plan cycle (GOV-ES6), which then updates affected WPs (RP-08) and creates WP-M1-60 only on OQ-16 consent.
```

#### WP-M1-02 Bootstrap the tools/ uv project with lint, tests and a dependency licence check in check.sh and CI

```yaml
id: WP-M1-02
title: Bootstrap the tools/ uv project with lint, tests and a dependency licence check in check.sh and CI
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
traces: DR-N01, DR-DX03, DR-DX08, ADR-0020, ADR-0022, ADR-0027, ML-C23 (enabler), SR-H1.F3, SR-SY-T1
goal: A pinned Python uv project exists under tools/; lint, tests and an automated licence check of the locked dependencies run in the local gate and in a CI job aggregated in ci-ok.
deliverables:
- tools/pyproject.toml, tools/uv.lock, tools/.python-version (CPython chosen per DR-DX03 against the indicative candidates of technology-candidates.md TCN-05..10; rationale in tools/README.md)
- package usn (src layout) with console script usn-version (one-line JSON, exit 0); ruff + pytest configuration; smoke test
- licence check of all locked packages (direct and transitive) failing on NC, ND, unknown or proprietary licences, with a committed allowlist for justified exceptions (ADR-0027 (b))
- 'scripts/check.sh step (d): tools lint, tests, licence check; .github/workflows/ci.yml job tools; ci-ok needs [checks, tools]'
- 'tools/README.md: agent-optimized command table (DR-DX08)'
acceptance:
- scripts/check.sh green locally with host uv only (no system packages, ADR-0021) and in CI; ci-ok fails when the tools job fails
- Licence check fails on a test lockfile containing an NC/unknown-licence package and passes on the real lockfile
- uv run --project tools usn-version prints one-line JSON and exits 0; uv.lock committed; tests need no network
validation: VM-01 (CI) + GOV-DOD1; reviewer runs scripts/check.sh.
depends_on: []
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-03 Add the usn-dev setup script, data-directory conventions, work-dir retention and the evidence/experiment skeleton

```yaml
id: WP-M1-03
title: Add the usn-dev setup script, data-directory conventions, work-dir retention and the evidence/experiment skeleton
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
absorbs:
- WP-M1-04
traces: DR-N01, DR-DX01, DR-DX04, DR-DX05, DR-DX10, ADR-0021, ADR-0022, R-24, GOV-HQ8, SR-SY-T1
goal: Agents can create the dev container idempotently, every tool resolves data paths only through USN_* variables, corpus-scale runs cannot fill the shared disk unnoticed, and the ADR-0022 layout exists.
deliverables:
- 'scripts/dev/setup-distrobox.sh: idempotent create/update of distrobox usn-dev from registry.fedoraproject.org/fedora-toolbox:44; package list in the script; --dry-run'
- '.env.example (USN_CORPUS_DIR, USN_WORK_DIR, USN_MODEL_DIR; sibling ultrastar-nova-data/{work,models} layout); module usn.paths: fail-fast resolution, no silent defaults, rejects paths inside the repo or an HQ worktree'
- usn-work headroom --need <GB> (fails closed below need + reserve; R-24), usn-work gc --dry-run|--apply (keeps runs referenced by evidence reports/ledger), run-directory manifest helper (run id, command, stamps)
- 'README files: experiments/README.md (ADR-0013 template, DR-DX10), docs/evidence/README.md + {reports,ledger,manifests,splits}/README.md, tests/conformance/README.md, tests/fixtures/README.md'
acceptance:
- Second run of setup-distrobox.sh is a no-op; --dry-run changes nothing
- 'usn.paths: unset variable -> non-zero exit with JSON message; path inside the repo -> rejected (tests)'
- headroom exits non-zero below the requested space; gc --dry-run deletes nothing; an evidence-referenced run is never deleted (tests)
- No root directory corpus/, data/ or runs/; scripts/check.sh green
validation: Unit tests (VM-01); setup-script run log in the PR handover.
depends_on:
- WP-M1-02
dor: ready
host_execution: none
corpus: none
notes: After merge the cto enqueues an HQ docs job adding usn-dev to agent-hq org/environment.md and sets toolbox in portfolio.toml (ADR-0021, GOV-H1).
```

#### WP-M1-05 Generate seeded DS-FIX fixtures: classic .txt variants/defects, synthetic audio and the sync song

```yaml
id: WP-M1-05
title: 'Generate seeded DS-FIX fixtures: classic .txt variants/defects, synthetic audio and the sync song'
kind: implement
role: engineer
priority: P0
critical: true
strand: F2
absorbs:
- WP-M1-06
traces: DR-N02, DR-DX06, DS-FIX, DR-IF02, AT-01, TL-K7 (sync song), ADR-0022, SR-H1.F2, SR-SY-T1, SR-SY-P1
goal: Deterministic synthetic fixtures cover every DR-IF02 variant class and the main defect classes with oracles, and provide fixture audio and the sync song without committing media.
deliverables:
- 'usn-fixtures generate --set ds-fix-txt --seed S: .txt for every DR-IF02 variant class and defect cases, each with oracle JSON; committed generated .txt under tests/fixtures/txt/ (synthetic text only); REUSE.toml annotation for tests/fixtures/** (ADR-0022 consequence)'
- 'usn-fixtures generate --set ds-fix-audio: harmonic tone with light vibrato from the generated note sequences, 48 kHz WAV (AT-01) into $USN_WORK_DIR/fixtures; DS-FIX sync song with click markers + marker JSON; pytest fixture generating on demand'
acceptance:
- Same seed -> identical output (byte-identical .txt; PCM hash or tolerance test for audio)
- Every DR-IF02 variant class has >= 1 fixture; every defect fixture has an oracle reason id; no real lyrics/titles/artists
- Sync-song marker times recoverable within one processing block; audio only under USN_WORK_DIR or pytest tmp; REUSE lint and media guard green
validation: Unit tests (VM-01); reviewer checks synthetic-only content (GOV-DOD2).
depends_on:
- WP-M1-03
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-07 Render DS-SYN synthetic performances with graded error families

```yaml
id: WP-M1-07
title: Render DS-SYN synthetic performances with graded error families
kind: implement
role: engineer
priority: P0
critical: false
strand: F2
traces: DR-N02, DS-SYN, VM-08, KPI-10, TL-K4.S, TL-K3.S, SR-LA2
goal: Scoring, pitch work and VM-08 get synthetic performances with exactly known error levels.
deliverables:
- usn-fixtures synth --song <txt|json> --family perfect|detune|shift|silence --level <l>, rendered from the song model per the DS-SYN definition; pure tone sequences with exact f0/onset truth JSON; outputs under USN_WORK_DIR
acceptance:
- Perfect render matches reference pitch within numeric tolerance (known-answer test)
- Error families apply exactly the defined share/shift (test on DS-FIX); deterministic per seed
validation: Unit tests (VM-01).
depends_on:
- WP-M1-05
- WP-M1-09
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-09 Define the song-model schema v0 and codec conformance suite, and implement the reference .txt parser/validator

```yaml
id: WP-M1-09
title: Define the song-model schema v0 and codec conformance suite, and implement the reference .txt parser/validator
kind: implement
role: engineer
priority: P0
critical: true
strand: F2
absorbs:
- WP-M1-10
traces: DR-N03, DR-IF01, DR-IF02, DR-TV02, DR-AD03 default, ADR-0015 a, ADR-0020, ADR-0022, ML-C5, R-27, SR-LA1, SR-SY-T1
goal: One language-neutral contract defines what any classic codec must produce, and the tooling reference satisfies it.
deliverables:
- tests/conformance/song-model/schema-v0.json (DR-IF01 content) + list of invariants checked in code
- 'tests/conformance/codec/: cases/<id>/{input.txt, expected.json | expected-reasons.json}, variants.yaml, reason-codes.yaml, README with the CLI contract; seed cases from WP-M1-05; runner usn-conformance codec --impl <command>'
- tools package usn.codec parse/validate -> song model v0 or {fatal | warnings[]} with catalogued codes; legacy 8-bit encodings; duets as voices[]; absolute times from BPM/GAP incl. relative mode; CLI usn-codec parse
acceptance:
- Schema validates every expected JSON; every DR-IF02 variant class has a catalogue entry
- Conformance suite green with the reference; every defect fixture yields its oracle reason code (no silent misparse)
- Runner works against any command implementing the CLI contract (stub test); text NFC-normalised
validation: Conformance suite + unit tests in CI (VM-01, DR-TV02).
depends_on:
- WP-M1-05
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-11 Implement the reference .txt writer and the KPI-16 round-trip suite

```yaml
id: WP-M1-11
title: Implement the reference .txt writer and the KPI-16 round-trip suite
kind: implement
role: engineer
priority: P0
critical: true
strand: F2
traces: DR-N03, DR-IF02, KPI-16, ML-C15 L1 input (J5), SR-SY-T1
goal: write(parse(x)) is proven on fixtures, so ground truth, export and later product codecs share one checked round trip.
deliverables:
- usn.codec write + CLI usn-codec write; round-trip cases in tests/conformance/codec; KPI-16 suite in CI on DS-FIX
acceptance:
- KPI-16 suite green for all supported DS-FIX variants; unsupported variants excluded with reason code; runs in CI
validation: KPI-16 suite (VM-01).
depends_on:
- WP-M1-09
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-12 Implement the lyric-free corpus manifest and stratified frozen gate-list/split selection

```yaml
id: WP-M1-12
title: Implement the lyric-free corpus manifest and stratified frozen gate-list/split selection
kind: implement
role: engineer
priority: P0
critical: true
strand: F2
absorbs:
- WP-M1-13
traces: DR-N04, DR-N06, DR-IF14, DS-GATE-C, DS-DEV/DS-HO, ADR-0006, ADR-0012, KPI-02 (input), KPI-G42, ML-R3, SR-LA1
goal: The corpus can be inventoried reproducibly without lyric/media content leaving USN_CORPUS_DIR, and gate list and split are reproducible and immutable once frozen.
deliverables:
- 'usn-corpus manifest: stable id (content hash .txt + audio), relative paths, durations, header metadata without lyrics, encoding, parse status/reason; JSON lines to USN_WORK_DIR; --commit-copy to docs/evidence/manifests/'
- usn-corpus gate-c --version vN --seed S and usn-corpus split --version vN --seed S (stratification and sizes per the DS-GATE-C and DS-DEV/DS-HO definitions) writing ID lists + seed + procedure version to docs/evidence/splits/; existing versions immutable
acceptance:
- 'On a synthetic corpus (DS-FIX + generated audio): deterministic, path-independent ids; no lyric field in the manifest (test)'
- Unreadable files produce reason entries; fails fast if USN_CORPUS_DIR is unset
- Selection deterministic for (manifest, seed, procedure version); strata and split sizes per definition; writing an existing version fails
validation: Unit tests on a synthetic corpus (VM-01).
depends_on:
- WP-M1-09
- WP-M1-03
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-14 Measure classic corpus coverage (ML-F4) and freeze gate-c/v1

```yaml
id: WP-M1-14
title: Measure classic corpus coverage (ML-F4) and freeze gate-c/v1
kind: qa
role: qa
priority: P0
critical: true
strand: F2
traces: DR-N04, DR-EX05, ML-F4, KPI-02, AC-T1 row 5, ML-D29, DR-AD03, DR-AD07, SR-LA1, SR-SY-T1
goal: Parse coverage and the variant catalogue are known before DS-CUR screening; DS-GATE-C is frozen.
deliverables:
- docs/evidence/manifests/corpus-v1 (lyric-free); docs/evidence/splits/gate-c-v1
- 'docs/evidence/reports/ml-f4-coverage-v1.md (ML-E2: KPI-02 share by reason, variant catalogue counts, KPI-G42 stamps; no threshold at ML-T1)'
- tests/conformance/codec/variants.yaml observed frequencies (counts only); development-roadmap.md §5 DR-EX05 result link (DR-U1)
acceptance:
- Manifest covers every song folder under USN_CORPUS_DIR; every failure has a catalogued reason (new reasons -> follow-up issue)
- 'Report: KPI-G42 stamps, no lyrics or per-song text; states that the 10 s playback smoke check is replaced by decode + structural checks until a product exists'
- gate-c/v1 frozen with seed and procedure version
validation: GOV-RV1 + GOV-Q3; evidence ML-E2; AC-T1 row 5.
depends_on:
- WP-M1-12
owner_inputs: OQ-03 (blocking; asked in OB-01; on timeout the hold continues and OQ-03 is re-raised in the next bundle, GOV-ES4)
dor: needs OQ-03 answer (corpus path and permission scope)
experiment:
  served: TL-P3/TL-P6 + BZ-09
  hypothesis: DR-EX05
  metric: KPI-02 (measured)
  decision_rule: measurement only; no threshold at ML-T1
  timebox: 1 qa job (size S); at most one extension by the cto (ADR-0013)
  stop: none (measurement)
  fallback: restrict supported variants; flag the rest (ML-F4)
host_execution: RC-DEV (no RC-SIM)
corpus: M1-R1
```

#### WP-M1-15 Implement the evidence report builder, evaluation run driver, held-out ledger and recompute command

```yaml
id: WP-M1-15
title: Implement the evidence report builder, evaluation run driver, held-out ledger and recompute command
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
absorbs:
- WP-M1-20
traces: DR-N05, DR-IF11, DR-IF13, KPI-G06..G09, KPI-G12, KPI-G40, KPI-G41, KPI-G42, VM-02, VM-11, GOV-RV2, ADR-0022, ADR-0025, KPI-12
goal: Harness runs are reproducible and split-aware, reports carry complete stamps and statistics, held-out use needs a ledger entry, and reviewers can recompute judged statistics.
deliverables:
- 'usn-report build: report with all KPI-G42 stamps auto-filled (metrics.md and KPI block versions parsed from docs/strategy/metrics.md, split/gate, RC + calibration, LC, commits, methods/models, seeds); per KPI n, estimate, 95 % CI per KPI-G06..G09, strata, residual-bias slot; lyric-free guard; usn-report check (template validator)'
- usn-eval run --kpi <id> --split dev|ho --candidate <c> (per-song outputs + run manifest under USN_WORK_DIR); docs/evidence/ledger/ format (KPI-G40) + README; --split ho refuses without ledger entry
- usn-report recompute <report> (GOV-RV2 precondition)
acceptance:
- Known-answer tests for every CI method; build fails on any missing stamp; check rejects a report lacking a KPI-G12 element
- ho run without ledger entry exits non-zero; recompute reproduces a fixture-run report exactly
- No per-song text can enter a report (test)
validation: Unit/integration tests on fixtures (VM-01, KPI-12 elements).
depends_on:
- WP-M1-03
- WP-M1-16
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-16 Implement ground-truth derivation from classic .txt (SP-C2)

```yaml
id: WP-M1-16
title: Implement ground-truth derivation from classic .txt (SP-C2)
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
traces: DR-N05, SP-C2, ML-C23 L1, KPI-12, DR-IF11
goal: Classic songs become reference annotations (absolute note times, pitch, syllables, f0 track) for all F3 metrics.
deliverables:
- 'usn.gt: annotation from the song model (onsets/offsets in s, MIDI pitch, syllables, line breaks, voice), reference f0 track, audio pairing by declared file + duration check; round trip .txt -> annotation -> .txt'
acceptance:
- Round trip lossless on DS-FIX (KPI-12 element); duration mismatch flagged
- Annotations only under USN_WORK_DIR (test); known-answer tests on hand-computed fixtures
validation: Unit tests (VM-01).
depends_on:
- WP-M1-11
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-17 Implement the SP-K1 (a), SP-K2, SP-K3 and SP-K4 metrics with known-answer tests

```yaml
id: WP-M1-17
title: Implement the SP-K1 (a), SP-K2, SP-K3 and SP-K4 metrics with known-answer tests
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
absorbs:
- WP-M1-18
- WP-M1-19
traces: DR-N05, SP-K1 (a), SP-K2, SP-K3, SP-K4, SP-K5..SP-K7 (hooks), KPI-12, AC-T1 row 3, ML-C11..ML-C13 L1
goal: All metrics AC-T1 row 3 needs are computed exactly per their KPI blocks.
deliverables:
- usn.metrics sp_k2, sp_k3 (octave errors separate), sp_k4 (per language, line-level rate), sp_k1_vli per SP-K1 procedure (a); parameters from the KPI blocks, versions stamped; SP-K5..K7 stubs that fail loudly
acceptance:
- 'Known-answer tests per metric: exact match, tolerance edges, octave error, unvoiced/empty, per-language aggregation; VLI monotone in residual level on synthetic mixes'
- KPI block versions stamped; reruns deterministic
validation: Unit tests (VM-01, KPI-12).
depends_on:
- WP-M1-16
- WP-M1-05
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-21 Implement the DS-CUR structural screening procedure (SP-C3)

```yaml
id: WP-M1-21
title: Implement the DS-CUR structural screening procedure (SP-C3)
kind: implement
role: engineer
priority: P0
critical: true
strand: F3
traces: DR-N06, SP-C3, ADR-0012, R-07, DS-CUR, ML-C23 L2
goal: The curated subset is selected by a frozen, result-independent procedure before any candidate is evaluated.
deliverables:
- 'usn-corpus screen --version vN: structural/consistency checks with parameters in a committed, versioned config; no audio-based check in v1 unless a frozen tool distinct from every candidate is named; DS-CUR id list + catalogued exclusion reasons + residual-bias note template'
acceptance:
- Deterministic; parameters frozen in this PR; exclusion reasons catalogued; tests on DS-FIX defect fixtures
validation: Unit tests (VM-01).
depends_on:
- WP-M1-12
- WP-M1-16
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-22 Screen the corpus, freeze split/v1 and report harness self-consistency (ML-C23 L1/L2)

```yaml
id: WP-M1-22
title: Screen the corpus, freeze split/v1 and report harness self-consistency (ML-C23 L1/L2)
kind: qa
role: qa
priority: P0
critical: true
strand: F3
traces: DR-N06, ML-C23 L1, ML-C23 L2, KPI-12, AC-T1 row 1, ADR-0012, R-07, ML-D29, SR-SY-T1
goal: 'The evidence baseline exists: curated subset, frozen split, empty ledger, validated harness; ML-C23 reaches L2.'
deliverables:
- docs/evidence/splits/cur-v1, split-v1 (lyric-free id lists, seeds, procedure versions); ledger initialised (no entries)
- 'docs/evidence/reports/harness-self-consistency-v1.md (ML-E2: KPI-12 suite, round trip on a corpus sample, metric sanity on a DS-DEV sample, residual-bias note R-07)'
- 'maturity-levels.md §4: ML-C23 -> L2 proposal with L1 and L2 evidence (GOV-V1)'
acceptance:
- KPI-12 suite green; split frozen and hashed; ledger present; residual-bias note filled
- No held-out data used beyond split creation (M1-R5); stored outputs allow GOV-RV2 recomputation
validation: 'Credit PR: GOV-V1 / GOV-RV2; evidence ML-E2 + ML-E5; AC-T1 row 1.'
depends_on:
- WP-M1-14
- WP-M1-15
- WP-M1-17
- WP-M1-21
dor: ready
host_execution: RC-DEV (no RC-SIM)
corpus: M1-R1
```

#### WP-M1-23 Implement the usn-rcsim wrapper with PID-in-scope check, host-hygiene sampling and KPI-11 (a)/(d) checks

```yaml
id: WP-M1-23
title: Implement the usn-rcsim wrapper with PID-in-scope check, host-hygiene sampling and KPI-11 (a)/(d) checks
kind: implement
role: engineer
priority: P0
critical: true
strand: F4
absorbs:
- WP-M1-24
traces: DR-N07a, DR-EX01 part 1, DR-IF12, ADR-0018, ADR-0021, metrics.md §2.2, KPI-11 (a), KPI-11 (d), R-25, ML-F1, ML-C19 L1
goal: Any host command runs inside RC-SIM v0.1 with a run record; runs with a process outside the scope or invalid host hygiene are invalid by construction; fidelity checks exist.
deliverables:
- 'usn-rcsim run --lc <LC> -- <host command>: systemd-run --user --scope with MemoryMax, CPUQuota (10 ms period), affinity from a config mirroring metrics.md §2.2; SCHED_IDLE ballast bound to the product; harness pinned outside the scope; PID-in-scope sampling; run record JSON; re-executes on the host via distrobox-host-exec when called inside usn-dev'
- host-hygiene sampler (metrics.md §2.2 rule); DRM enumeration in scope + recorded iGPU device-selection variables; usn-rcsim check --kpi11 a,d (OOM allocation, CPU time vs quota, affinity, single-thread reference kernel, multi-thread micro-benchmark)
acceptance:
- 'Unit tests with fakes; host integration test: a child started via distrobox enter is detected outside the scope -> run invalid (reproduces DR-05)'
- Each check yields pass/fail JSON; hygiene verdict per the §2.2 rule from config; ballast stops with the product
- Record schema and commands documented in tools/README.md
validation: Unit tests (VM-01) + host integration/smoke log in the PR.
depends_on:
- WP-M1-03
dor: ready
host_execution: M1-R2 (creates the mechanism; integration test needs host user systemd)
corpus: none
```

#### WP-M1-25 Measure KPI-11 (a) and (d) on the host and propose ML-C19 L1 (DR-EX01 part 1)

```yaml
id: WP-M1-25
title: Measure KPI-11 (a) and (d) on the host and propose ML-C19 L1 (DR-EX01 part 1)
kind: qa
role: qa
priority: P0
critical: true
strand: F4
traces: DR-N07a, DR-EX01, ML-F1, KPI-11 (a), KPI-11 (d), ML-C19 L1, AC-T1 row 2, OQ-01, SR-SY-T1
goal: RC-SIM v0.1 is shown effective for host-executed processes and becomes the measurement basis for strand profiles and later L4 evidence.
deliverables:
- 'docs/evidence/reports/rc-sim-v0.1-sanity.md (ML-E4: run records, KPI-11 (a), (d) vs 1/f_core with/without ballast, assumption list incl. OQ-01 N250 reading, iGPU variables)'
- 'maturity-levels.md §4: ML-C19 -> L1 (GOV-V2); development-roadmap.md §5 DR-EX01 part 1 result link'
acceptance:
- KPI-11 (a) all checks pass with PID-in-scope verified for every counted run; (d) reported against its F
- Profile version stamped; every counted run hygiene-valid
validation: GOV-V2 (L1); GOV-Q3; evidence ML-E4.
depends_on:
- WP-M1-23
dor: ready
experiment:
  served: TL-P5/TL-P6 + BZ-14..BZ-19 via RC-SIM
  hypothesis: DR-EX01 part 1
  metric: KPI-11 (a), (d)
  decision_rule: (a) all pass (B-QA); (d) vs its F
  timebox: 1 qa job (size S); at most one extension by the cto (ADR-0013)
  stop: KPI-11 (a) fails after one fix round -> cto decides a mechanism change (ADR-0018 revisit), RP-06
  fallback: profile without iGPU, documented (ML-F1)
host_execution: M1-R2
corpus: none
```

#### WP-M1-26 Admit free DS-FIX/B-CAL songs, fetch them by hash and implement the B-CAL v0 workload

```yaml
id: WP-M1-26
title: Admit free DS-FIX/B-CAL songs, fetch them by hash and implement the B-CAL v0 workload
kind: implement
role: engineer
priority: P0
critical: false
strand: F4
absorbs:
- WP-M1-31
traces: DR-N07b, DR-DS02, DR-DX06, DR-DX07, metrics.md §2.3 step 2, KPI-11 (b), ADR-0027, DR-M14 (reuse)
goal: Freely licensed songs are usable without committing media, and a fixed hash-pinned calibration workload exists for KPI-11 (b) and the later RC-SIM-CAL script.
deliverables:
- docs/legal/third-party.md rows for the admitted songs (ADR-0027 (c)) and the B-CAL v0 model unless already admitted (ADR-0027 (b)); tools/fixtures/free-songs.yaml (URL, SHA-256, licence, attribution); usn-fixtures fetch into $USN_WORK_DIR/cache by hash; attribution notice if required
- 'usn-rcsim bcal --version v0: CPU-only inference of the candidate designated by WP-M1-29 on 3 admitted songs + the WP-M1-23 micro-benchmarks; fixed threads/seed; model from USN_MODEL_DIR via the committed model manifest'
acceptance:
- Register rows complete; fetch verifies the hash and fails closed; CI skips network tests with a notice when offline
- Workload definition deterministic (model and song hashes recorded), CPU-only, runs inside usn-rcsim on the host, documented for RC-SIM-CAL reuse
validation: Unit tests with a stub model + host smoke log; GOV-RV1 legal row.
depends_on:
- WP-M1-23
- WP-M1-29
dor: ready
host_execution: M1-R2
corpus: none
```

#### WP-M1-27 Measure KPI-11 (b) with B-CAL v0 and propose ML-C19 L2 (DR-EX01 part 2)

```yaml
id: WP-M1-27
title: Measure KPI-11 (b) with B-CAL v0 and propose ML-C19 L2 (DR-EX01 part 2)
kind: qa
role: qa
priority: P0
critical: true
strand: F4
traces: DR-N07b, DR-EX01 part 2, KPI-11 (b), ML-C19 L2, ML-F1, AC-T1 row 2, SR-SY-T1
goal: RC-SIM is reproducible enough for L4 evidence; ML-C19 reaches L2 and AC-T1 row 2 passes.
deliverables:
- docs/evidence/reports/rc-sim-v0.1-reproducibility.md (5 B-CAL v0 runs, CV, stamps)
- 'maturity-levels.md §4: ML-C19 -> L2 proposal (GOV-V1); DR §5 DR-EX01 part 2 result link'
acceptance:
- KPI-11 (b) CV judged against its F; (a) re-verified in the same runs; (e) recorded as following once ML-C18 >= L1
- All counted runs hygiene-valid
validation: 'Credit PR: GOV-V1 / GOV-RV2; evidence ML-E4; AC-T1 row 2.'
depends_on:
- WP-M1-25
- WP-M1-26
dor: ready
experiment:
  served: TL-P6 + all BZ criteria judged via RC-SIM
  hypothesis: DR-EX01 part 2
  metric: KPI-11 (b)
  decision_rule: CV vs KPI-11 F
  timebox: 1 qa job (size S); at most one extension by the cto (ADR-0013)
  stop: 'CV above F after one tuning round -> cto: RC-SIM parameter change under GOV-DR12 (version bump) or documented limitation'
  fallback: ML-F1 fallback
host_execution: M1-R2
corpus: none
```

#### WP-M1-28 Scan product-stack candidates, pre-screen licences and shortlist two stack bundles

```yaml
id: WP-M1-28
title: Scan product-stack candidates, pre-screen licences and shortlist two stack bundles
kind: research
role: researcher
priority: P0
critical: false
strand: X
traces: DR-N09, DR-TE01..DR-TE05, DR-TE13, DR-TC01..DR-TC10, TCN-01..TCN-04, TCN-11, OQ-25, ADR-0028, R-26, SR-SY-P1
goal: Two stack bundles (+ one reserve) for DR-EX02 are chosen on DR-TC criteria with verified licences.
deliverables:
- 'technology-candidates.md TCN-01..04 and TCN-11: verified code licence (primary source), maintenance, size, admissible/eval-only/excluded'
- 'docs/development/research/stack-shortlist.md: TC01/TC09 gate results, host-runnability expectation (ADR-0021), ratings TC03..TC08, 2 bundles + 1 reserve with rationale; German summary only in result.json'
acceptance:
- Every TCN-01..04 candidate has a verified licence finding with a primary source
- TC01/TC09 gates applied to every shortlisted bundle; AGPL-3.0 compatibility applied (ADR-0028); OQ-25 answer applied if present, else default noted
- Exactly 2 bundles + 1 reserve named; timebox 1 research job; if no bundle passes TC01 + TC09 the cto re-plans (RP-02)
validation: GOV-RV1 legal row; primary citations only.
depends_on: []
owner_inputs: OQ-25 (non-blocking default)
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-29 Scan F3, live-pitch and runtime candidates, evaluation datasets and free vocal songs; pre-screen licences

```yaml
id: WP-M1-29
title: Scan F3, live-pitch and runtime candidates, evaluation datasets and free vocal songs; pre-screen licences
kind: research
role: researcher
priority: P0
critical: false
strand: X
absorbs:
- WP-M1-30
traces: DR-N09, DR-TE06..DR-TE11, DR-DS01..DR-DS03, TCN-05..TCN-10, TCN-13, DR-TC01, DR-TC10, ADR-0011, ADR-0023, ADR-0028, R-02, R-10, R-14
goal: Every strand, the live-pitch/runtime decisions and the fixture/B-CAL songs have licence-screened shortlists before anything is used; the B-CAL v0 candidate is designated so WP-M1-26 does not wait for WP-M1-47.
deliverables:
- 'technology-candidates.md TCN-05..10 and TCN-13: code licence, weights licence, training-data terms, size, CPU feasibility, admissible/eval-only/excluded'
- 'docs/development/research/f3-shortlist.md: per strand (ST1, ST2, ST3-A, ST3-R), live pitch, offline reference tracker and runtime a ranked L1 shortlist (<= 3 + classical baseline); B-CAL v0 candidate designated: one admissible (not eval-only, ADR-0023), CPU-feasible strand candidate with weights URL + SHA-256 and licence finding (DR-DX07, metrics.md §2.3 step 2)'
- 'docs/development/research/free-songs-shortlist.md: >= 5 songs with lead vocal (CC BY / BY-SA / CC0), URL, licence evidence, attribution, SHA-256; DS-MT and singing-dataset findings (eval-only status)'
acceptance:
- Weights AND training-data terms checked per candidate; NC/research-only marked eval-only (ADR-0023); GPL/AGPL admissible per ADR-0028
- Per strand >= 1 admissible candidate or a stated gap; >= 3 songs suitable for B-CAL v0 (else the gap is recorded and B-CAL v0 uses synthetic audio)
- B-CAL v0 candidate designated (admissible, not eval-only, CPU-only feasible); if none qualifies the gap is recorded and the cto re-plans (WP-M1-26 then waits for the WP-M1-47 designation)
- Timebox 1 research job (+1 cto extension)
validation: GOV-RV1 legal row; primary citations only.
depends_on: []
owner_inputs: none
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-32 Implement AT-02 virtual-loopback audio test tooling

```yaml
id: WP-M1-32
title: Implement AT-02 virtual-loopback audio test tooling
kind: implement
role: engineer
priority: P0
critical: false
strand: F4
traces: DR-EX03, VM-04, AT-01, AT-02, KPI-01, TL-K5, DR-TE03, R-28
goal: Slices, pitch work and the skeleton share one deterministic microphone-injection and latency-measurement path.
deliverables:
- usn-audio at02 setup|teardown (PipeWire virtual source playing a WAV as microphone input; capture from the sink monitor); stimulus generator (clicks, tones); latency extraction and capture-discontinuity detection -> JSON
acceptance:
- Loopback self-test on the dev PC recovers the injected delay within one quantum
- Discontinuity detector flags an injected gap (synthetic WAV tests); teardown idempotent
validation: Unit tests + host self-test log.
depends_on:
- WP-M1-03
dor: ready
host_execution: host PipeWire (not inside usn-dev); no RC-SIM
corpus: none
```

#### WP-M1-33 Build stack slice A end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03)

```yaml
id: WP-M1-33
title: 'Build stack slice A end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03)'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
absorbs:
- WP-M1-34
traces: DR-N10, DR-EX02, DR-EX03, ML-F3, ML-F2 (latency part), DR-TE01..DR-TE05, DR-TC05, DR-TC07, DR-TC09, KPI-08 (subset), R-18, SR-H1.F1, SR-SY-P1
goal: Bundle A shows whether it meets every DR-EX02 gate on the dev PC with a host-runnable dev build; evidence ready for DR-AD01.
deliverables:
- 'experiments/DR-EX02-slice-a/ (disposable spike code, ADR-0022; README with experiment fields and reproduce command): note highway at 1080p60 on the iGPU, DS-FIX song playback, AT-02 capture, live pitch (simplest classical method), observable xruns, nested Gamescope + controller navigation, one de/en screen via the bundle''s i18n mechanism'
- host-runnability check; DR-EX03 quantum sweep; one indicative usn-rcsim run (LC-1-like)
- docs/evidence/reports/dr-ex02-slice-a.md (diagnostic ML-E1/ML-E2; RC-SIM indicative only, no credit); third-party rows per ADR-0027
acceptance:
- Each DR-EX02 hypothesis element recorded pass/fail; dev build runs on the host (ADR-0021)
- Xrun observability shown or the limitation recorded (DR-EX03 stop rule); Gamescope + controller flow and locale switch recorded
- RC-SIM run valid (PID-in-scope) or invalid with cause recorded as host-runnability/TC07 failure
validation: GOV-RV1; usn-report check where applicable. Delivered via the issue puller (implement).
depends_on:
- WP-M1-28
- WP-M1-32
- WP-M1-05
- WP-M1-23
dor: ready
experiment:
  served: TL-P1/TL-P5 + BZ-14, BZ-17
  hypothesis: DR-EX02 / DR-EX03
  metric: TL-K5 (indicative), KPI-01.FB, KPI-08 subset, peak RSS (diagnostic)
  decision_rule: bundle stays in the race iff TC01, TC09 and host-runnability pass and xruns are observable
  timebox: 1 implement job (size S); at most one extension by the cto (DR §5)
  stop: TC01/TC09 fail, not host-runnable, or xruns not observable -> drop bundle
  fallback: reserve bundle (RP-02); ML-A9 desktop path
host_execution: RC-DEV; M1-R2 for the RC-SIM run
corpus: none
```

#### WP-M1-35 Build stack slice B end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03)

```yaml
id: WP-M1-35
title: 'Build stack slice B end to end: highway, duplex audio, live pitch, Gamescope, controller, translated screen (DR-EX02/EX03)'
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
absorbs:
- WP-M1-36
traces: DR-N10, DR-EX02, DR-EX03, ML-F3, ML-F2 (latency part), DR-TE01..DR-TE05, DR-TC05, DR-TC07, DR-TC09, KPI-08 (subset), R-18, SR-H1.F1, SR-SY-P1
goal: Bundle B shows whether it meets every DR-EX02 gate on the dev PC with a host-runnable dev build; evidence ready for DR-AD01.
deliverables:
- experiments/DR-EX02-slice-b/ (as WP-M1-33 for bundle B)
- host-runnability check; DR-EX03 quantum sweep; one indicative usn-rcsim run
- docs/evidence/reports/dr-ex02-slice-b.md (diagnostic); third-party rows per ADR-0027
acceptance:
- As WP-M1-33 for bundle B
validation: GOV-RV1. Delivered via the issue puller (implement).
depends_on:
- WP-M1-28
- WP-M1-32
- WP-M1-05
- WP-M1-23
dor: ready
experiment:
  served: TL-P1/TL-P5 + BZ-14, BZ-17
  hypothesis: DR-EX02 / DR-EX03
  metric: as WP-M1-33
  decision_rule: as WP-M1-33
  timebox: 1 implement job (size S); at most one extension by the cto (DR §5)
  stop: as WP-M1-33
  fallback: reserve bundle (RP-02); ML-A9 desktop path
host_execution: RC-DEV; M1-R2 for the RC-SIM run
corpus: none
```

#### WP-M1-37 Compare the stack slices and draft the DR-AD01 product-stack ADR

```yaml
id: WP-M1-37
title: Compare the stack slices and draft the DR-AD01 product-stack ADR
kind: research
role: researcher
priority: P0
critical: true
strand: F1
traces: DR-N10, DR-AD01, DR-TE01..DR-TE05, ML-E7, ML-F3, OQ-25, ADR-0028, ADR-0027, R-26, GOV-DR10, GOV-T3, SR-SY-P1
goal: The product stack is decided on slice evidence, so product code (walking skeleton) can start.
deliverables:
- 'docs/decisions/NNNN-product-stack.md (next free number at PR creation; authority agent; reversibility medium): language/runtime, UI/game framework, audio library, media decoding, i18n mechanism, product code location/layout, host-runnable dev-build path, winning slice path; decisions/README.md index row'
- register rows for directly used shipped components; transitive runtime deps checked via generated notices/SBOM (ADR-0027 (a))
- development-roadmap.md §3.3 DR-AD01 row -> ADR link; §5 DR-EX02/EX03 result links (DR-U1)
acceptance:
- ADR cites both slice reports, gate results TC01/TC09, ratings, OQ-25 answer or applied default, AGPL-3.0 compatibility (ADR-0028); reversibility not low (GOV-AD2)
- Winning slice path and product code location named for WP-M1-52
- SBOM/notice check of transitive runtime dependencies recorded
validation: GOV-RV1 + ML-E7 content; after merge the cto sends the GOV-T3 veto notice (hq escalate, recommendation 'keep the decision', --default-after 168) and writes the skeleton file paths into the WP-M1-52/54/56/57 backlog rows.
depends_on:
- WP-M1-33
- WP-M1-35
owner_inputs: OQ-25 answered or its 168 h default elapsed (OB-01)
dor: needs OQ-25 answered or defaulted
experiment:
  served: TL-P1/TL-P5 + BZ-14, BZ-17
  hypothesis: one bundle satisfies all DR-EX02 gates with the best DR-TC05 rating
  metric: DR-TC ratings + slice diagnostics
  decision_rule: choose the bundle passing all gates with the best weighted rating (DR-TC05 weighted high)
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: both bundles fail a gate -> reserve bundle slice (RP-02)
  fallback: reserve bundle; ML-A9
host_execution: none
corpus: none
```

#### WP-M1-38 Specify scoring rules v0 with golden vectors and implement the scoring reference with batch interface and KPI-10 suite

```yaml
id: WP-M1-38
title: Specify scoring rules v0 with golden vectors and implement the scoring reference with batch interface and KPI-10 suite
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
absorbs:
- WP-M1-39
traces: DR-N12, DR-IF08, DR-AD04 default (rules v0), DR-TV02, KPI-10, ADR-0020, ML-C3 L1, R-13, R-27, SR-LA2, SR-SY-T1
goal: Scoring semantics v0 are pinned by language-neutral golden vectors, and a deterministic reference scores pitch tracks against classic song data; ML-C3 reaches L1 (reference).
deliverables:
- 'tests/conformance/scoring/SPEC.md (rules v0: tolerances, octave handling, note kinds, line bonus, totals, rule version, declared reduced/flagged handling; each value marked [PROPOSAL]/[HYPOTHESIS] with basis) + golden vectors cases/<id>/{song.json, pitch-track.json, expected-score.json} + CLI contract'
- usn.scoring + usn-score batch --song <txt|json> --perf <pitch.json> -> JSON; KPI-10 suite on DS-SYN families in CI
- ML-E1 demo + ML-E2 first values (score distribution per DS-SYN family); maturity-levels.md §4 ML-C3 -> L1:classic proposal (GOV-V2)
acceptance:
- Golden vectors cover perfect, silence, detune families, timing shifts, golden notes, freestyle; rule version on every output; no per-song parameters
- Reference passes the golden vectors; deterministic; KPI-10 F check result reported (monotone in graded error)
validation: VM-01 (golden vectors, KPI-10); GOV-V2 for the L1 credit.
depends_on:
- WP-M1-09
- WP-M1-07
- WP-M1-11
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-40 Run VM-08 degradation sensitivity and derive candidate SP-K2..SP-K4 F values (DR-EX06 part)

```yaml
id: WP-M1-40
title: Run VM-08 degradation sensitivity and derive candidate SP-K2..SP-K4 F values (DR-EX06 part)
kind: qa
role: qa
priority: P1
critical: false
strand: F1
traces: DR-N12, DR-EX06, VM-08, VM-10, SP-K2..SP-K4, SP-K6.S, AC-T1 row 4 (preferred basis), DR-DEP13
goal: ML-T2 F thresholds for the proxies get an evidence basis; not exit-gating (AC-T1 row 4 accepts cto-confirmed provisional values).
deliverables:
- 'docs/evidence/reports/vm-08-sensitivity-v1.md (ML-E2 on DS-DEV: SP-K6.S as a function of injected SP-K2/K3/K4 error levels, derived candidate F values with CI); no metrics.md edit'
acceptance:
- DS-DEV only (KPI-G40, M1-R5); procedure per VM-08 incl. its SP-K6.S margin hypothesis; KPI-G42 stamps; recompute possible
validation: GOV-RV1 + GOV-Q3; evidence ML-E2.
depends_on:
- WP-M1-38
- WP-M1-22
- WP-M1-07
dor: ready
experiment:
  served: TL-P2 + BZ-16
  hypothesis: DR-EX06 (VM-08 part)
  metric: SP-K6.S vs SP-K2..K4
  decision_rule: 'procedure (VM-10): derived values proposed to the cto'
  timebox: 1 qa job (size S); at most one extension by the cto (ADR-0013)
  stop: KPI-10 not monotone -> ML-F5 failure handling (RP-09)
  fallback: provisional SP-K2..K4 values confirmed by the cto (AC-T1 row 4)
host_execution: RC-DEV (offline)
corpus: M1-R1
```

#### WP-M1-41 Record the ML-T2 F thresholds and the SP-K1 baseline method in metrics.md (VM-10)

```yaml
id: WP-M1-41
title: Record the ML-T2 F thresholds and the SP-K1 baseline method in metrics.md (VM-10)
kind: docs
role: writer
priority: P0
critical: false
strand: F1
traces: DR-N12, AC-T1 row 4, VM-10, ML-R5, GOV-DR12, GOV-FB2, ADR-0016, KPI-G43
goal: 'AC-T1 row 4 passes: thresholds that ML-T2 will be judged against are on main before any judged run.'
deliverables:
- 'docs/strategy/metrics.md: SP-K2, SP-K3, SP-K4 F values (from WP-M1-40 if merged, else cto-confirmed provisional values) and the SP-K1 baseline method (from WP-M1-47); KPI block versions, metrics.md version, change-log row (KPI-G43)'
acceptance:
- Values and basis equal the cto decision written in the backlog next_action / job brief
- Change-log row present; no other threshold changed; merged before any ML-T2 judged run
validation: GOV-RV1; reviewer checks the change against the cto decision and ADR-0016 authority.
depends_on:
- WP-M1-47
dor: needs the cto VM-10 decision (values) in the backlog next_action / brief (GOV-HQ7)
host_execution: none
corpus: none
```

#### WP-M1-42 Implement TL-K4.S and TL-K3.S measurement procedures with known-answer tests

```yaml
id: WP-M1-42
title: Implement TL-K4.S and TL-K3.S measurement procedures with known-answer tests
kind: implement
role: engineer
priority: P0
critical: false
strand: F1
traces: DR-N11, DR-N18, TL-K4.S, TL-K3.S, KPI-01.FB, KPI-12, DS-SYN
goal: Live-pitch accuracy and sung-input timing can be measured on frame streams for experiments and for skeleton L1 evidence.
deliverables:
- usn.metrics tl_k4s, tl_k3s on frame streams shaped as DR-IF07 against truth JSON; known-answer tests
acceptance:
- Known-answer tests incl. octave errors, unvoiced frames, latency offsets; KPI block version stamped
validation: Unit tests (VM-01, KPI-12).
depends_on:
- WP-M1-15
- WP-M1-07
dor: ready
host_execution: none
corpus: none
```

#### WP-M1-43 Evaluate classical live-pitch methods on DS-SYN offline and streaming (DR-EX04 part 1)

```yaml
id: WP-M1-43
title: Evaluate classical live-pitch methods on DS-SYN offline and streaming (DR-EX04 part 1)
kind: research
role: researcher
priority: P1
critical: false
strand: F1
traces: DR-N11, DR-EX04, ML-F2, TL-K4.S, TL-K3.S, KPI-01.FB, DR-TE06, ML-C2 L1 (tooling evidence), SR-SY-P1
goal: The live-pitch method question (DR-AD02) gets first evidence on synthetic input, incl. CPU share in RC-SIM; part 2 (DS-REC-R, ADR) follows in M2.
deliverables:
- experiments/DR-EX04-live-pitch/ (README with ADR-0013 fields)
- 'docs/evidence/reports/dr-ex04-part1.md (ML-E2 on DS-SYN tones/voice: TL-K4.S, octave errors, algorithmic delay, CPU share in RC-SIM LC-1 indicative, streaming via AT-02); register rows per ADR-0027'
acceptance:
- TL-K4.S per candidate with CI; octave errors separate; CPU share from valid RC-SIM runs
validation: GOV-RV1 + GOV-Q3; evidence ML-E2.
depends_on:
- WP-M1-42
- WP-M1-29
- WP-M1-25
- WP-M1-32
dor: ready
experiment:
  served: TL-P1/TL-P2 + BZ-14, BZ-16
  hypothesis: DR-EX04
  metric: TL-K4.S (+ TL-K3.S, KPI-01.FB, CPU share)
  decision_rule: candidate ranking for part 2 (M2); F applies at ML-C2 L2
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: two iterations below noise, or CPU share prevents LC-1 F -> next candidate (small neural f0)
  fallback: coarser pitch classes (ML-F2 fallback)
host_execution: M1-R2 for CPU-share runs
corpus: none
```

#### WP-M1-47 Measure the ST1 baseline and pretrained separation candidates on DS-DEV and propose ML-C11 L1 (DR-EX07 L1)

```yaml
id: WP-M1-47
title: Measure the ST1 baseline and pretrained separation candidates on DS-DEV and propose ML-C11 L1 (DR-EX07 L1)
kind: research
role: researcher
priority: P0
critical: true
strand: F3
absorbs:
- WP-M1-48
traces: DR-N13, DR-EX07, ML-C11 L1, SP-K1 (a), SP-A1.3, SP-K8, SP-K9, SR-LA3, DR-HW01, AC-T1 row 3, R-04, R-20, R-24, ADR-0011, ADR-0013, ADR-0023
goal: ML-C11 reaches L1 with a resource profile; the SP-K1 baseline method is fixed; one admissible candidate feeds ST2/ST3-A.
deliverables:
- experiments/DR-EX07-st1/ README (ADR-0013 fields)
- SP-A1.3 classical baseline + <= 3 shortlisted candidates (WP-M1-29; register rows, eval-only allowed per ADR-0023) run CPU-only on DS-DEV or a stated stratified DS-DEV sample; stems under USN_WORK_DIR (FLAC); VLI paired against the baseline; indicative SP-K8/SP-K9 in RC-SIM LC-0 on >= 3 songs; committed model manifest (DR-DX07)
- docs/evidence/reports/st1-l1.md; maturity-levels.md §4 ML-C11 -> L1 (GOV-V2); SP-K1 baseline method named for WP-M1-41; stem source for WP-M1-49/50 designated (the B-CAL v0 candidate is designated by WP-M1-29)
acceptance:
- usn-work headroom checked before runs (R-24); DS-DEV only (M1-R5)
- L1 met per maturity-levels.md §5 ML-C11 L1; VLI with n, CI, strata, residual-bias note, KPI-G42 stamps
- Indicative RC-SIM runs valid (PID-in-scope); CPU-only result present; no weights committed
validation: GOV-V2 (L1) + GOV-Q3; evidence ML-E1 + ML-E2 (+ indicative ML-E4).
depends_on:
- WP-M1-22
- WP-M1-17
- WP-M1-29
- WP-M1-25
dor: ready
experiment:
  served: TL-P4 + BZ-11, BZ-12
  hypothesis: 'DR-EX07 L1 part: >= 1 admissible candidate runs end-to-end and beats the baseline VLI indicatively'
  metric: SP-K1 (a); SP-K8/K9 indicative
  decision_rule: L1 credited when >= 1 candidate runs end-to-end with values reported (no threshold); stem source = best VLI among admissible non-eval-only candidates, else baseline
  timebox: '1 research job; if the PR would exceed one reviewable change, baseline and candidates are two PRs under this WP (Refs #N + next); one extension by the cto'
  stop: no candidate passes TC01 -> ML-A2; RTF far beyond the KPI-G32 budget without lighter variant -> ML-A2 (a) noted for SR-DP03
  fallback: SP-A1.3 baseline; ML-A2
host_execution: RC-DEV; M1-R2 for SP-K8/K9
corpus: M1-R1
```

#### WP-M1-49 Measure the ST2 transcription baseline on L1 stems and propose ML-C12 L1 (DR-EX08 L1)

```yaml
id: WP-M1-49
title: Measure the ST2 transcription baseline on L1 stems and propose ML-C12 L1 (DR-EX08 L1)
kind: research
role: researcher
priority: P0
critical: true
strand: F3
traces: DR-N14, DR-EX08, ML-C12 L1, SP-K2, SP-K3, DR-TE08 interim, AC-T1 row 3, R-05, SR-SY-T1
goal: 'ML-C12 reaches L1: note events from stems with first SP-K2/SP-K3 values.'
deliverables:
- experiments/DR-EX08-st2/ (README with ADR-0013 fields)
- pYIN-class f0 + heuristic note segmentation + beat grid (admitted items) on WP-M1-47 stems for DS-DEV; optional one pretrained note model (diagnostic)
- docs/evidence/reports/st2-l1.md; maturity-levels.md §4 ML-C12 -> L1 (GOV-V2)
acceptance:
- L1 met per maturity-levels.md §5 ML-C12 L1; metrics via WP-M1-17; KPI-G42 stamps; DS-DEV only
validation: GOV-V2 (L1) + GOV-Q3; evidence ML-E1 + ML-E2.
depends_on:
- WP-M1-47
- WP-M1-17
dor: ready
experiment:
  served: TL-P4/TL-P2 + BZ-11, BZ-16
  hypothesis: the baseline pipeline yields note events on stems with measurable SP-K2/SP-K3
  metric: SP-K2, SP-K3
  decision_rule: no threshold at L1
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: ADR-0013 generic; method gains without SP-K6.S transfer (relevant from ML-T2)
  fallback: ML-A4 contour scoring
host_execution: RC-DEV
corpus: M1-R1
```

#### WP-M1-50 Measure ST3-A known-lyrics alignment on L1 stems and propose ML-C13 L1 (DR-EX09 L1)

```yaml
id: WP-M1-50
title: Measure ST3-A known-lyrics alignment on L1 stems and propose ML-C13 L1 (DR-EX09 L1)
kind: research
role: researcher
priority: P0
critical: true
strand: F3
traces: DR-N15, DR-EX09, ML-C13 L1, SP-K4, DR-TE09, AC-T1 row 3, R-06, OQ-13 (default), SR-SY-T1
goal: 'ML-C13 reaches L1: known lyrics aligned on stems with SP-K4 per language.'
deliverables:
- experiments/DR-EX09-st3a/ (README with ADR-0013 fields)
- '>= 1 admitted alignment candidate with timing-stripped corpus .txt text (text stays under USN_WORK_DIR) on WP-M1-47 stems'
- docs/evidence/reports/st3a-l1.md (SP-K4 per language, corpus-share priority); maturity-levels.md §4 ML-C13 -> L1 (GOV-V2)
acceptance:
- L1 met per maturity-levels.md §5 ML-C13 L1; per-language results; no lyrics in any committed file
validation: GOV-V2 (L1) + GOV-Q3; evidence ML-E1 + ML-E2.
depends_on:
- WP-M1-47
- WP-M1-17
dor: ready
experiment:
  served: TL-P4/TL-P1 + BZ-11
  hypothesis: DR-EX09 L1 part
  metric: SP-K4 per language
  decision_rule: no threshold at L1
  timebox: 1 research job (size S); at most one extension by the cto (ADR-0013)
  stop: language without admissible model -> line-level for that language
  fallback: ML-A3 (SP-F7 line-level)
host_execution: RC-DEV
corpus: M1-R1
```

#### WP-M1-52 Create the product app shell with build, CI job, i18n, platform boundary, event log and test-automation interface

```yaml
id: WP-M1-52
title: Create the product app shell with build, CI job, i18n, platform boundary, event log and test-automation interface
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
absorbs:
- WP-M1-53
traces: DR-N18, DR-INT03, DR-AD01, DR-IF10, DR-IF15, DR-IF16, DR-AP07, DR-AP09, DR-AP10, DR-AP13, DR-SUB15, DR-TV03, ML-C22 L1, ML-C21 L1, SR-H1.F1, SR-SY-P1
goal: Product code exists on the decided stack with a host-runnable build, platform boundary, i18n from the first string and instrumentation/scriptability from the first feature.
deliverables:
- product code at the location fixed by the DR-AD01 ADR, seeded from the winning slice (copied and cleaned; experiments/ never imported); platform layer boundary (DR-IF16); i18n mechanism (DR-IF15) with de catalogue + locale switch
- append-only event log (monotonic clock, ms; app start, screen change, t_sel, t_play, presentation, xruns, onset hooks); control interface (navigate, select, start, abort, quit, folder injection, settings) + state query; headless mode; dev/test builds or explicit flag only, no network listener
- product build + unit/contract tests in scripts/check.sh and a CI job aggregated in ci-ok
acceptance:
- check.sh and ci-ok green incl. product build, unit and DR-IF10 contract tests; headless start/quit in CI
- App starts on the dev-PC desktop with a catalogue-driven screen; locale switch works; no user-facing literal outside catalogues
- OS-specific code only behind the platform layer; event schema versioned; no network socket by default (test)
validation: VM-01 (CI, DR-TV03); GOV-RV1 (i18n, DR-AP07 review checks).
depends_on:
- WP-M1-37
dor: needs DR-AD01 accepted and the file paths written by the cto (once for all skeleton WPs)
host_execution: none
corpus: none
```

#### WP-M1-54 Play a classic fixture song through the product song model on the audio clock with lyrics and note highway

```yaml
id: WP-M1-54
title: Play a classic fixture song through the product song model on the audio clock with lyrics and note highway
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
absorbs:
- WP-M1-55
traces: DR-N18, DR-IF01, DR-IF02, DR-IF06, DR-IF09, DR-AP03, DR-AP04, ADR-0015 a, ADR-0020, ML-C5 L1, ML-C1 L1, TL-K7, R-27
goal: A DS-FIX song plays end-to-end, read only through the song model with codec behaviour pinned to the shared conformance suite, and displayed from the audio clock.
deliverables:
- product song model (schema v0) + classic-codec subset, or direct reuse of the Python reference (ADR-0020); conformance runner integration (recorded subset; rest flagged unsupported with reason codes); TD row if logic is duplicated (payoff trigger DR-N20)
- audio playback via the stack's audio library; song time from the audio output clock; lyrics + note highway on the iGPU; presentation timestamps and xruns into the event log; TL-K7 drift computation for the sync song
acceptance:
- Conformance subset green in CI for the product implementation; consumers read only the model (review)
- DS-FIX song plays end-to-end; no independent wall-clock song timer; real-time path does no disk/inference waits (review + test)
- TL-K7 first value computed from a sync-song run (no threshold at L1)
validation: Conformance suite + VM-01 + scripted run log.
depends_on:
- WP-M1-52
- WP-M1-11
dor: needs DR-AD01 accepted and the file paths written by the cto
host_execution: none
corpus: none
```

#### WP-M1-56 Capture the microphone and show live pitch with the simplest classical method

```yaml
id: WP-M1-56
title: Capture the microphone and show live pitch with the simplest classical method
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
traces: DR-N18, DR-IF07, DR-AD02 default, ML-C2 L1, AT-02, TL-K4.S
goal: Sung input is captured and shown as live pitch behind a replaceable method interface.
deliverables:
- duplex capture; default + configured device; live pitch frames {song time (compensated), f0/unvoiced, confidence, onset} behind DR-IF07; live pitch display; replay mode; frames logged
acceptance:
- 'With AT-02 injection of a DS-SYN tone sequence, the TL-K4.S first value is measured with the WP-M1-42 metric (acceptance reference, not a hard dependency: if WP-M1-42 is not merged, frames are compared with the truth JSON directly)'
- Deterministic replay; xruns observable in the event log
validation: VM-01 + AT-02 run log.
depends_on:
- WP-M1-54
- WP-M1-32
dor: needs DR-AD01 accepted and the file paths written by the cto
host_execution: RC-DEV (host PipeWire)
corpus: none
```

#### WP-M1-57 Close the playable loop with naive score, result screen and CI end-to-end test, and propose the skeleton L1 credits

```yaml
id: WP-M1-57
title: Close the playable loop with naive score, result screen and CI end-to-end test, and propose the skeleton L1 credits
kind: implement
role: engineer
priority: P0
critical: true
strand: F1
absorbs:
- WP-M1-58
traces: DR-N18, DR-INT03, DR-IF08 (product side), DR-TV04, ML-C1 L1, ML-C2 L1, ML-C5 L1, ML-C22 L1, ML-C21 L1, ML-C4 L1:loop (optional), ML-E1, ML-E2, ML-E5, GOV-V2
goal: The first playable loop closes (song -> sing -> score -> result), is proven by a CI end-to-end test, and the walking skeleton is credited at L1.
deliverables:
- naive score (pitch hit ratio + timing; rule version 'naive-0'; rules v0/v1 adoption is DR-N23, M2) + result screen from catalogues; TD row (payoff trigger DR-N23)
- 'CI end-to-end test via DR-IF10: headless start -> load DS-FIX song -> inject DS-SYN WAV -> finish -> assert ordering perfect > detuned > silence -> quit'
- docs/evidence/reports/walking-skeleton-l1.md (ML-E1 scripted demo on the dev-PC desktop; ML-E2 first values TL-K7, TL-K4.S, score ordering; ML-E5 CI link); maturity-levels.md §4 L1 updates for ML-C1, ML-C2, ML-C5, ML-C22 (ML-C21 L1, ML-C4 L1:loop where evidenced)
- 'optional: local ML-E1 demo with one real owner song from USN_CORPUS_DIR once OQ-03 is answered (never in CI; run log only, no song data committed)'
acceptance:
- CI e2e green under ci-ok; deterministic; ordering perfect > detuned > silence; all UI strings from the catalogue
- Each proposed L1 meets its maturity-levels.md §5 L1 meaning; evidence links present; RC-DEV stated
validation: VM-01 (DR-TV04) = ML-E5; GOV-V2 for the L1 credits (batch-checked at exit by GOV-RV3).
depends_on:
- WP-M1-56
dor: needs DR-AD01 accepted and the file paths written by the cto
host_execution: RC-DEV
corpus: M1-R1 (optional owner-song demo only)
```

#### WP-M1-60 Prepare the recorded-performance owner package (VM-07) after CEO consent

```yaml
id: WP-M1-60
title: Prepare the recorded-performance owner package (VM-07) after CEO consent
kind: docs
role: writer
priority: P2
critical: false
strand: X
conditional: created by the cto only after OB-01 OQ-16 consent = yes
traces: DR-N31, SR-LA5, VM-07, DS-REC-I, OQ-16, GOV-HQ4, ML-D16
goal: If the CEO accepts OQ-16, the recording session can start without further agent questions.
deliverables:
- 'docs/planning/owner-package-recordings.md (English): pointer to VM-07 (not restated), consent form text, recording steps, storage under USN_WORK_DIR, effort; German summary via hq send-file'
acceptance:
- Package matches VM-07 and DS-REC-I without restating values; consent scope local evaluation only, never committed, never used for training
validation: GOV-RV1.
depends_on:
- WP-M1-01
owner_inputs: OQ-16 consent = yes (OB-01)
dor: 'conditional: issue created by the cto only after OQ-16 consent = yes'
host_execution: none
corpus: none
```

#### WP-M1-61 Assemble the M1 exit pack: exit report, ML-T1 state update and register review

```yaml
id: WP-M1-61
title: 'Assemble the M1 exit pack: exit report, ML-T1 state update and register review'
kind: qa
role: qa
priority: P0
critical: true
strand: X
traces: GOV-V3, GOV-RV3, GOV-RP2, ML-R9, AC-T1, DR-N29 pattern, SR-U1, GOV-TD3, GOV-RK1, ADR-0025
goal: M1 closes with ML-T1 reached and evidence-checked, and the next plan has its inputs.
deliverables:
- 'docs/evidence/reports/exit-M1.md (GOV-RP2): AC-T1 rows pass/fail with links; M1 exit conditions (milestone-01.md §1.4) with links or carry-over; credits changed; ADRs; defaulted OB-01 items; deviations; risk/OQ/TD changes; feedback-loop updates; critical path re-assessment (SR-U1); owner input needed next'
- maturity-levels.md §7.1 ML-T1 -> reached; registers reviewed (GOV-RK1); result.json notification (German, <= 5 lines + link)
acceptance:
- GOV-RV3 checklist passes; batch check of all L1/L3 credits since plan start recorded
- Every exit condition M1-X1..X7 has an evidence link or a recorded carry-over
validation: Exit PR reviewed with GOV-RV3 (GOV-V3); merge = ML-T1 reached and plan closed.
depends_on:
- WP-M1-01
- WP-M1-14
- WP-M1-22
- WP-M1-27
- WP-M1-37
- WP-M1-41
- WP-M1-47
- WP-M1-49
- WP-M1-50
- WP-M1-57
dor: ready
host_execution: none
corpus: none
notes: Does not edit docs/planning/; the M2 planning docs job (GOV-P2) moves the README pointer.
```

## 5. Dependency graph and critical paths

The `Depends on` column of §4.1 (= `depends_on` in §4.2) is authoritative; the coordinator enters each edge as a GitHub blocked-by link (GOV-DOR1). Owner inputs are DoR conditions with defaults (§3), not edges. Acceptance references (e.g. WP-M1-56 uses the WP-M1-42 metric if available) are not edges.

| ID | Chain | WPs | Marker |
|---|---|---|---|
| M1-CP-A | Product path (stack → playable loop) | 02 → 03 → {23, 32, 05} → {33 ∥ 35} → 37 → 52 → 54 → 56 → 57 → 61; feeders 28 → 33/35; 11 → 54. Slices need the usable wrapper (23), not the KPI-11 evidence run (25). | [HYPOTHESIS] 8 edges to the playable loop (57) |
| M1-CP-B | ML-T1 path | 02 → 03 → 05 → 09 → 11 → 16 → {15, 17, 21} → 22 → 47 → {49 ∥ 50}; 12 → 14 (OQ-03) → 22; B-CAL branch 03 → 23 → 25 → 27 and {23, 29} → 26 → 27 (independent of 47); 47 → 41; → 61 | [HYPOTHESIS] 10 edges to 61 via 47 → 49/50; dominated by OQ-03 timing and research/qa latency |
| M1-CP-L | Research/qa latency (R-34) | 13 of the 37 WPs are research/qa, 7 of them on CP-B (14, 22, 25, 27, 47, 49, 50). Without GOV-H2/GOV-H8 each waits about 3 cto cycles (enqueue after dependency merge, review via cto-cycle step 3, merge/close) instead of being pulled and monitored automatically. | [HYPOTHESIS] |
| M1-CP-U | Largest uncertainties | OQ-03 answer (CP-B); DR-EX02 gates and the OQ-25 window (CP-A); KPI-11 (a) on the host (B-CAL path) | [HYPOTHESIS] |

```mermaid
flowchart LR
  subgraph X[X cross-cutting]
    01[01 owner bundle]; 28[28 stack scan]; 29[29 F3 + songs scan]; 61[61 exit pack]
  end
  subgraph F2[F2 classic data]
    05[05 DS-FIX fixtures] --> 09[09 schema + parser] --> 11[11 writer]
    09 --> 12[12 manifest + selection] --> 14[14 ML-F4 run · OQ-03]
    05 --> 07[07 DS-SYN]
  end
  subgraph F3[F3 evidence]
    02[02 tools] --> 03[03 env + retention] --> 05
    11 --> 16[16 ground truth] --> 17[17 SP-K metrics] --> 22[22 split + ML-C23 L2]
    16 --> 15[15 report + run driver] --> 22
    16 --> 21[21 screening] --> 22
    14 --> 22 --> 47[47 ST1 L1] --> 49[49 ST2 L1] --> 61
    47 --> 50[50 ST3-A L1] --> 61
  end
  subgraph F4[F4 measurement]
    03 --> 23[23 rcsim] --> 25[25 ML-C19 L1] --> 27[27 ML-C19 L2] --> 61
    03 --> 32[32 AT-02]
    23 --> 26[26 songs + B-CAL] --> 27
    29 --> 26
  end
  subgraph F1[F1 player + stack]
    23 --> 33[33 slice A]
    23 --> 35[35 slice B]
    28 --> 33 --> 37{{37 DR-AD01}}
    28 --> 35 --> 37
    37 --> 52[52 shell + event log] --> 54[54 model + playback] --> 56[56 live pitch] --> 57[57 loop + L1 credits] --> 61
    09 --> 38[38 scoring ref] --> 40[40 VM-08 P1]
    47 --> 41[41 thresholds] --> 61
  end
```

## 6. Execution order and lanes

| ID | Rule | Marker |
|---|---|---|
| M1-E1 | Order is dependency-driven, not calendar-driven. `priority_rank_in_project` (issues YAML) orders WPs by critical > P0 > P1 > P2 > number; the cto supplies the next ready WP by that rank (cto-cycle step 5). | [DERIVED HQ cto-cycle]; rank [DECISION ADR-0026] |
| M1-E2 | WIP (SR-PR10): at most one active milestone-critical DR initiative per strand F1..F4. WPs of the same DR-N row run in parallel (slices A ∥ B). DR-N14 and DR-N15 (WP-M1-49, 50) are exempt from serialisation: both consume the same stems and are S. Strand X and non-critical WPs fill capacity. | [DECISION ADR-0026] basis SR-PR10 |
| M1-E3 | `issue_buffer` counts only executable planned rows (no open blocker, no hold label); planned rows still blocked by a GitHub dependency and research/qa rows (label hold) do not count, so the cto does not under-supply. | [DERIVED hq/issue_pull.py, cto-cycle step 5] |
| M1-E4 | P0 start set at activation (no open dependency): WP-M1-01 (docs), WP-M1-02 (implement), WP-M1-28 and WP-M1-29 (research, enqueued by the cto). | [DERIVED §4.1] |

| Lane | Sequence (→ = after merge; ∥ = parallel) | Critical initiative(s) | Marker |
|---|---|---|---|
| X | 01, 28 ∥ 29 at activation; 61 last; 60 only after OQ-16 consent | none (not WIP-limited) | [DERIVED §4.1] |
| F2 | 05 → 09 → 11 ∥ 12 → 14 (needs OQ-03); 07 after 05 + 09 | DR-N02/N03, then DR-N04 | [DERIVED DR-N02..N04] |
| F3 | 02 → 03; 16 (after 11) → 15 ∥ 17 ∥ 21 → 22 → 47 → 49 ∥ 50 | DR-N01, DR-N05, DR-N06, DR-N13, then DR-N14 ∥ DR-N15 | [DERIVED DR §12 critical path] |
| F4 | 23 → 25; 32; 26 (after 23, 29) → 27 | DR-N07a, then DR-N07b | [DERIVED DR-N07a, DR-N07b] |
| F1 | 33 ∥ 35 (after 23, 28, 32, 05) → 37 → 52 → 54 → 56 → 57; lookahead: 38 → 40 (P1); 42 → 43 (P1); 41 after 47 | DR-N10, then DR-N18 | [DERIVED DR-N10, DR-N18, SR-LA2]; F1 ownership of DR-N10 [DECISION ADR-0026] |

Typical wave sequence [HYPOTHESIS]: W0 {01, 02, 28, 29} → W1 {03} → W2 {05, 23, 32} → W3 {09, 25, 26, 33, 35} → W4 {07, 11, 12, 27, 37} → W5 {14 (OQ-03), 16, 38, 52} → W6 {15, 17, 21, 42, 54} → W7 {22, 43, 56} → W8 {40, 47, 57} → W9 {41, 49, 50} → W10 {61}.

## 7. Responsibilities

| Role | M1 responsibilities | WPs | Ref |
|---|---|---|---|
| CEO | Answer OB-01 (OQ-03 blocking); set the project `active`; veto window on DR-AD01 (GOV-T3); accepted owner tasks only if consented (OB-01.8). No NUC session in M1. | 01 (answers), 37 (veto), 60 (consent) | GOV-R0, GOV-DR1..DR8 |
| cto | Plan cycle: enqueue research/qa jobs as dependencies merge (GOV-HQ9) and integrate their PRs (cto-cycle step 3); record escalation answers/defaults (GOV-ES6) and apply re-plan triggers (§11); write the VM-10 values into the WP-M1-41 row; after WP-M1-37: GOV-T3 notice and the DR-AD01 file paths once into the rows of 52/54/56/57, then remove their hold; create WP-M1-60 on OQ-16 consent; WIP per M1-E2; M2 plan job after DR-AD01 (RP-07); HQ-side M1-A6/A7. | all (supply), 37, 41, 52..57, 60 | GOV-R1, GOV-DR10..DR21 |
| engineer | 22 implement WPs incl. the two stack slices (experiments/), TD rows for deliberate shortcuts, L1 credit proposals (WP-M1-38, WP-M1-57) | 02, 03, 05, 07, 09, 11, 12, 15, 16, 17, 21, 23, 26, 32, 33, 35, 38, 42, 52, 54, 56, 57 | GOV-R2 |
| researcher | 7 research WPs: scans and licence pre-screens, stack comparison and DR-AD01 ADR draft, live-pitch part 1, strand L1 experiments, register rows, technology-candidates.md updates | 28, 29, 37, 43, 47, 49, 50 | GOV-R3 |
| qa | 6 qa WPs: corpus and RC-SIM evidence runs on the host, credit PRs ML-C19/ML-C23, VM-08, exit pack | 14, 22, 25, 27, 40, 61 | GOV-R4 |
| reviewer | One review per PR (GOV-RV1); GOV-RV2 with recomputation (WP-M1-15 command) for WP-M1-22 and WP-M1-27; GOV-V2 for L1 credit PRs; GOV-RV3 for WP-M1-61 | all | GOV-R5, ADR-0025 |
| writer | 2 docs WPs (+1 conditional): owner bundle, metrics threshold record (per cto decision), recording package on consent | 01, 41, (60) | GOV-R6 |

## 8. Technical-debt budget

| ID | Statement | Marker |
|---|---|---|
| M1-TD1 | docs/registers/technical-debt.md is empty at plan start; no payoff trigger has fired, so M1 schedules no repayment WP. | [DERIVED GOV-TD3] |
| M1-TD2 | Expected intake: duplicated codec logic in the product (WP-M1-54, payoff trigger DR-N20), naive score (WP-M1-57, payoff trigger DR-N23), slice code carried into the skeleton without tests (WP-M1-52, if any). Each enters as a TD row in its PR (GOV-TD1). | [DERIVED GOV-TD1, R-27] |
| M1-TD3 | A row whose trigger fires during M1 is scheduled as a `fix` WP by the cto or deferred with reason in the exit report (checked by GOV-RV3). | [SOURCE GOV-TD3] |

## 9. Risks specific to M1

| Risk | M1 exposure | Affected WPs | Mitigation in this plan | Trigger |
|---|---|---|---|---|
| R-23 owner-input bottleneck | OQ-03 late stalls CP-B | 14, 22, 40, 41, 47, 49, 50 | OB-01 is the first WP; corpus-independent tooling first; RP-01 | OQ-03 open when RP-01 condition holds |
| R-24 disk exhaustion | stems for several candidates × DS-DEV | 14, 22, 47, 49, 50 | headroom/gc in WP-M1-03 before corpus runs; FLAC stems; DS-DEV sample rule (WP-M1-47); RP-10 | headroom check fails |
| R-25 scope escape | false RC-SIM evidence | 23, 25, 26, 27, 33, 35, 43, 47 | PID-in-scope check built first (WP-M1-23); invalid runs never count (M1-R2) | any invalid run |
| R-26 stack mismatch | DR-AD01 | 28, 33, 35, 37, 52 | two slices + reserve; DR-TC05 weighted high; OQ-25 + veto window; skeleton tests the choice while small | DR-AD01; M1 exit review |
| R-27 reference/product drift | codec and scoring | 09, 38, 54, 57 | conformance suites before product code; TD rows | conformance subset gaps |
| R-29, R-32 HQ misrouting | research/qa/docs WPs | all non-implement | `delivery`, `backlog_issue_kind`; GOV-HQ9 issue_kind rule; M1-A3, M1-A6 | first misrouted job |
| R-33 DR-AD01 slips | CP-A blocked | 33, 35, 37, 52..57 | timeboxes per slice; reserve bundle; RP-02; ML-T1 track unaffected | slice timebox extension used |
| R-34 research/qa latency | 7 research/qa WPs on CP-B | 14, 22, 25, 27, 47, 49, 50 | M1-A6 (GOV-H2/H8); fallback about 3 cto cycles per WP (M1-CP-L) | ready research/qa WP waits > 1 cto cycle |
| R-07 residual bias | DS-CUR | 21, 22 | screening parameters frozen before any candidate run | — |
| R-10 research drift | strand L1 work | 43, 47, 49, 50 | ADR-0013 fields per F3 WP; L1 without thresholds; one-job timeboxes | timebox extension requested |
| R-02 licence | candidates, songs, datasets | 26, 28, 29, 33, 35, 37, 43, 47, 49, 50 | M1-R3 / ADR-0027; eval-only marking; licence check in WP-M1-02 | unregistered in-scope item in a PR |
| R-20 weak NUC | indicative SP-K8/K9 | 25, 27, 47 | indicative profiles only; OB-01.2; no strategic redirect (KPI-G33) | first SP-K8 far beyond budget |
| R-16 capacity contention | five lanes | all | M1-E2 WIP rule; both tracks staffed | a lane without progress over two cto cycles |
| R-28 platform tests not in CI | slices, skeleton audio | 33, 35, 56, 57 | run logs in PRs; headless e2e only; DR-M16 in M2 | — |

## 10. Milestone-exit validation procedure

| ID | Step | Marker |
|---|---|---|
| M1-V1 | WP-M1-61 starts when its dependencies are merged; open P1/P2 WPs are listed as carry-over (M1-X5). | [DERIVED GOV-V3] |
| M1-V2 | qa collects one evidence link per AC-T1 row and per M1-X condition; checks ML-R1 (lower levels current), ML-R3 (no invalidating change since the evidence), KPI-G44 (no credit under an outdated RC-SIM version). | [SOURCE ML-R1, ML-R3, KPI-G44] |
| M1-V3 | Batch check of all L1/L3 credits since plan start against maturity-levels.md §5 (GOV-V2 → GOV-RV3). | [SOURCE ADR-0025] |
| M1-V4 | Registers reviewed (open risks, OQ "needed by" for the next milestone, TD triggers); defaulted OB-01 items listed. | [SOURCE GOV-RK1, GOV-ES6] |
| M1-V5 | Critical-path re-assessment (SR-U1) and owner inputs due for M2 (SR §6.1) written into the exit report. | [SOURCE SR-U1, GOV-RP2] |
| M1-V6 | Exit PR declares scope `exit`; reviewer applies GOV-RV3; evidence-validity breaches block (GOV-HQ3). Merge = ML-T1 reached and M1 closed. | [SOURCE GOV-V3, GOV-HQ3] |
| M1-V7 | Next cto cycle: GOV-FB3 doc updates (DR §12 consumed rows, SR-U1), M2 plan if not yet written (GOV-P2). Under RP-01 the exit report states "plan close without ML-T1". | [SOURCE GOV-P2, GOV-FB3] |

## 11. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| RP-01 | OQ-03 unanswered when all corpus-independent P0 WPs of lanes F2/F3 are merged | Move 14, 22, 40, 41, 47, 49, 50 to M2; M1 closes with tooling, RC-SIM L1 and skeleton (plan close without ML-T1); OQ-03 re-raised in the next bundle | cto (GOV-DR15) | [DECISION ADR-0026] |
| RP-02 | Both stack bundles fail a DR-EX02 gate | Add one implement WP for the reserve-bundle slice; skeleton WPs stay on hold | cto | [SOURCE DR-EX02] |
| RP-03 | DR-AD01 chooses Python for the product | ADR-0020 revisit: product reuses the references; re-cut 52..57 | cto | [SOURCE ADR-0020] |
| RP-04 | CEO vetoes DR-AD01 in the window | Pause 52..57; re-run WP-M1-37 with the CEO constraint | cto; CEO | [SOURCE OQ-25, GOV-T3] |
| RP-05 | ADR-0013 stop in a strand L1 WP (e.g. no admissible candidate) | Redirect per DR §5 (ML-A2/A3/A4); record SR-U3; L1 with the fallback where §5 allows | cto (GOV-DR14, DR16) | [SOURCE ADR-0013, SR-U3] |
| RP-06 | KPI-11 (a) fails after one fix round | Mechanism change (ADR-0018 revisit); slice numbers become RC-DEV only; re-cut 23..27 | cto | [SOURCE DR-EX01] |
| RP-07 | DR-AD01 accepted | Cut M2 product WPs (DR-N19..N28) now via the GOV-P2 docs job, so engineers are not idle | cto | [DECISION ADR-0026] |
| RP-08 | OB-01 answer changes scope (OQ-17 b multi-singer; OQ-03 restricts subsets; OQ-16 consent given → create WP-M1-60) | Update affected WPs by plan PR, then the issues | cto (GOV-DR15; CEO record first) | [SOURCE GOV-ES6, GOV-FB5] |
| RP-09 | KPI-10 not monotone (WP-M1-38/40) | ML-F5 failure handling: rules redesign WP; AC-T1 row 4 via provisional values | cto | [SOURCE ML-F5, DR-EX06] |
| RP-10 | Disk headroom below need before a corpus run | Stop the run; `usn-work gc`; reduce sample; HQ storage escalation only via HQ | qa → cto | [SOURCE R-24] |
| RP-11 | Executable WPs below HQ `issue_buffer` and no WP can be cut (GOV-P2) | Start M2 planning early | cto | [SOURCE GOV-P2] |

## 12. Outlook: M2 (coarse)

| ID | Item | Content | Marker |
|---|---|---|---|
| M2-O1 | Name / target | M2 – Classic play loop on the dev PC: ML-P1 reached (AC-P1 rows 1–7); F3 lane continues toward ML-T2 | [PROPOSAL] |
| M2-O2 | Scope (DR rows) | F1/F2/F4 critical: DR-N19 → N22; N20 → N21; N25; N23 → N27 → N29; N28. Decisions: DR-AD02, DR-AD03, DR-AD04. Inputs: DR-N24 DS-REC-R, DR-N11 part 2. F3 lane: DR-M01..M03 (strands to L2 + selection ADRs), DR-M04, DR-M05; lookahead DR-M15, DR-M16, DR-N17, DR-N30. M1 carry-overs. | [DERIVED DR §12, §13] |
| M2-O3 | Critical path | F1: audio engine → live pitch in product → scoring v1 → game flow → exit pack (DR §12 hypothesis) | [HYPOTHESIS] |
| M2-O4 | Owner inputs (OB-02) | OQ-18 cable if consented (ML-C18 L2), OQ-17 if still open (latest at ML-P1 exit, SR-DP01), OQ-13 reminder; OQ-03 if RP-01 fired | [DERIVED SR §6.1] |
| M2-O5 | Cut timing and size | Cut by GOV-P2 when DR-AD01 is accepted (RP-07) or at M1 exit; about 20–30 WPs at the M1 grain (M1-03) | [HYPOTHESIS] |
| M2-O6 | Later | M3+: ML-P2 (MVP candidate, first owner gate) and ML-T2 exit; not planned here (SR-U2 rolling wave) | [SOURCE SR-H1] |

Deferred M1 IDs (stubs; the M2 plan re-cuts them and may keep the IDs as references) [DECISION ADR-0026]:

| Stub | Content | Moves to |
|---|---|---|
| WP-M1-08 | DR-N02 library fixtures (DS-LIB-FAULT, DS-LIB-SCALE, DS-Q); with DR-N25 | M2 |
| WP-M1-44 | DR-N24 DS-REC-R tooling (frozen offline reference tracker, replay manifests) | M2 |
| WP-M1-45 | DR-N24 DS-REC-R v1 creation on DS-GATE-C songs | M2 |
| WP-M1-46 | DR-N11 part 2 (DS-REC-R) + DR-AD02 pitch-method ADR | M2 |
| WP-M1-51 | DR-N17 runtime L1 (DR-EX11 start), optional | M2 |
| WP-M1-59 | DR-N30 readiness semantics draft (kind research) | M2 |
| WP-M1-60 | DR-N31 recording package: conditional, created in M1 only on OQ-16 consent (§4.2) | M1 conditional |

Absorbed IDs (merged WP keeps the lowest ID): 04→03, 06→05, 10→09, 13→12, 18→17, 19→17, 20→15, 24→23, 30→29, 31→26, 34→33, 36→35, 39→38, 48→47, 53→52, 55→54, 58→57.

## 13. Registers touched

| Item | Reference |
|---|---|
| Decisions | ADR-0026 (M1 scope, WP cut and gating conventions), ADR-0027 (third-party register scope) |
| New risks | R-32 (docs WPs pulled as implement), R-33 (DR-AD01 slip), R-34 (research/qa latency under GOV-HQ9), R-35 (DS-REC-R realism; M2) |
| Open questions | none added; OB-01 bundles existing OQ rows |
| Pointer edits | docs/README.md planning row; docs/planning/README.md; governance.md GOV-HQ9 (issue_kind rule); process.md GOV-DOD3 and docs/legal/third-party.md (ADR-0027); development-roadmap.md DR-N30 kind |
