---
id: ADR-0026
title: Operational milestone M1 = ML-T1 + product-stack decision + walking skeleton; ML-P1 completion in M2; WP cut conventions
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-01, CEO-17, CEO-54, CEO-55, CEO-56, ML-T1, ML-P1, AC-T1, AC-P1, SR-H1, SR-PR4, SR-PR10, SR-U2, DR-02, DR-U2, DR-DEP11, DR-N01..DR-N32, GOV-P2, GOV-P5, GOV-DR15, GOV-HQ9, R-16, R-26, WP-M1-01..WP-M1-61]
supersedes: []
superseded_by: null
---

## Context
- CEO-17 orders the first operational plan, concrete enough for immediate agent start, near term detailed, later coarse. development-roadmap.md §12 lists near-term rows "through ML-T1 / ML-P1" at work-package grain; DR-U2 lets the milestone plan consume them.
- ML-T1 (AC-T1) needs no product stack (ADR-0015 d, ADR-0020) and is on the F3+F4 critical path (SR-SY-T1). Its corpus credits wait for OQ-03 (blocking).
- ML-P1 (AC-P1) needs DR-AD01 (product stack) before any product code (DR-DEP11). DR-AD01 needs DR-EX02/EX03 slices, the RC-SIM wrapper (DR-N07a) and the licence pre-screen (DR-N09). All ML-P1 rows after DR-AD01 (DR-N19..N29) depend on stack-specific files, build and layout; GOV-DOR5 asks for named files.
- Governance: WPs are size S, one HQ kind (GOV-P5); planning and prioritisation are cto authority (GOV-DR15); research/qa WPs are not pulled by the HQ issue puller (GOV-HQ9); the puller treats a backlog row without `issue_kind` as `implement`. SR-PR10 allows one active milestone-critical item per strand.

## Decision
Operational milestone M1 (docs/planning/milestone-01.md, prefix WP-M1-) targets ML-T1 completely and ML-P1 only up to the walking skeleton: DR-AD01 accepted, DR-N18 at L1 (ML-C1, ML-C2, ML-C5, ML-C22 L1; ML-C3 L1 via the scoring reference), plus lookahead that feeds M1 evidence (DR-N12, DR-N11 part 1). DR-N19..N23, N25, N27..N29 (ML-P1 deepening and exit), DR-N24, DR-N11 part 2 with DR-AD02, DR-N17 and DR-N30 form M2; the cto cuts M2 as soon as DR-AD01 is accepted (GOV-P2) so capacity is not idle.

WP cut conventions:
- Split a DR row only where HQ kinds differ or one job would exceed one reviewable PR; merge related S items of one DR row into one WP. A merged WP keeps the lowest ID and lists `absorbs`; deferred IDs keep a stub in the next-milestone outlook; IDs are not renumbered.
- Priorities: P0 = needed for an M1 exit condition; P1 = not exit-gating, useful for M1 evidence or the M2 critical path; P2 = optional/conditional. "Critical" marks WPs on a hypothesised critical chain; `priority_rank_in_project` orders critical > P0 > P1 > P2 > number.
- SR-PR10: an "item" is a DR initiative; WPs of one DR-N row run in parallel; DR-N14 and DR-N15 are exempt from serialisation; DR-N10 (stack slices) is planning-owned by strand F1 so it does not queue behind the F4 measurement chain; slices depend on the usable RC-SIM wrapper, not on the KPI-11 evidence run.
- Stack slices are `implement` WPs with disposable code under `experiments/` (ADR-0022), so the HQ PR monitor delivers them; DR-N30 (kind `plan`) is a research WP.
- Gating: implement/docs WPs whose DoR is confirmed in the plan are created without `hq:hold`, backlog `planned` (P2 `deferred`), sequenced only by GitHub blocked-by links. `hq:hold` stays only on decision issues, research/qa WPs (GOV-HQ9), WPs waiting for a cto decision (VM-10 values) and the skeleton WPs until the cto writes the DR-AD01 file paths once. Docs rows carry `issue_kind: docs`. A WP that only makes sense after an owner answer (recording package) is created only after that answer.
- The issues YAML is a one-time creation input; milestone-01.md is authoritative; GitHub issues are the operational copy.

## Alternatives considered
| Option | Why not |
|---|---|
| M1 = ML-T1 + full ML-P1 | ~25 further WPs behind one uncertain decision (DR-AD01) with unknown files; speculative cut (CEO-55, GOV-DOR5); late exit and re-plan point (SR-U1, R-16). |
| M1 = ML-T1 only | Leaves the F1 critical path (stack decision, first playable code) idle; contradicts SR-PR4/ADR-0015 parallel tracks and CEO-01 working software. |
| M1 = stack decision + full ML-P1, ML-T1 later | Starves the F3 evidence track (SR-PR4 constraint). |
| Keep DR rows at M/L size as WPs | Violates GOV-P5 (one job, one PR) and makes HQ partial deliveries the norm. |
| Split every DR row into the finest S pieces (first draft: 61 WPs) | Review and hand-over overhead per PR without decision value (CEO-55); more cto cycles for research/qa under GOV-HQ9 (R-34); later playable loop. |
| Keep every WP on hq:hold until the cto checks DoR | DoR is already checked in the plan; an extra cto hop per WP starves `issue_buffer`; blocked-by links already sequence the work. |
| Strict SR-PR10 per WP | Serialises parallel slices and harness metrics of one initiative without capacity benefit. |

## Consequences
- docs/planning/milestone-01.md and milestone-01-issues.yaml implement this; docs/planning/README.md points to M1.
- The first draft of the plan (61 WPs) is consolidated to 37 created WPs + 1 conditional; product chain 8 edges to the playable loop.
- M1 exit = ML-T1 reached + DR-AD01 accepted + walking-skeleton L1 credits (milestone-01.md §1.4); AC-P1 is not claimed in M1.
- Revisit when: OQ-03 stays unanswered after the corpus-independent WPs are merged (re-plan RP-01: M1 closes without ML-T1); both stack bundles fail a DR-EX02 gate (RP-02); DR-AD01 chooses Python (ADR-0020 revisit, RP-03); the CEO vetoes DR-AD01 (RP-04); HQ adds research/qa to the issue puller (GOV-H2), which removes the `cto-enqueue` delivery path.
