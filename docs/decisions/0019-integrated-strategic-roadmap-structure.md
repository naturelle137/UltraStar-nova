---
id: ADR-0019
title: Integrated strategic roadmap structure – maturity-defined horizons, strand ownership, milestone synchronisation, trade-off order
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-13, CEO-16, CEO-51, CEO-52, CEO-53, CEO-55, CEO-56, FLD-13, FLD-75, FLD-144, ADR-0005, ADR-0014, ADR-0015, SR-00, SR-01, SR-S1..SR-S4, SR-H1..SR-H3, SR-PR1..SR-PR10]
supersedes: []
superseded_by: null
---

## Context
CEO-13 requires one integrated strategic roadmap over F1–F4 as coordinated strands synchronised by shared product milestones, explicitly not four independent roadmaps, with short/mid/long horizons of decreasing detail. ADR-0005 excludes calendar goals. ADR-0014 defines capabilities ML-C*, levels L0–L5 and milestones ML-T*/ML-P*; ADR-0015 fixes the classic-first path with a parallel F3 evidence track. maturity-levels.md §4 assigns capabilities to fields, partly shared (e.g. ML-C2 F1×F4, ML-C9 F2×F3), and puts the evidence enablers ML-C19/ML-C23 in a cross-cutting track (ML-PT2) with no strand. Capacity is limited (solo owner + agents, CEO-56); conflicts between strands need a deterministic order.

## Decision
- Horizons are cut by target state: H1 = ML-T1, ML-P1, ML-T2, ML-P2; H2 = ML-P3, ML-P4 and the first regular release (ML-V2 or ML-V3); H3 = ML-P5, ML-P6 and the perspectives SR-Z1..Z9, which have no milestone. Work toward a later horizon may start any time (ML-R2); a horizon becomes active per strategic-roadmap.md §2 and is then refined to H1 detail.
- Strands are F1–F4. Each capability has one primary strand for planning ownership (strategic-roadmap.md §1): ML-C22 → F1, ML-C9 → F2, ML-C23 → F3, ML-C19 and ML-C20 → F4. The field column of maturity-levels.md §4 stays authoritative for shared capabilities.
- Strands synchronise only through the existing ML-T*/ML-P* milestones (no new milestones). For each milestone the roadmap names the required strand state and a critical-path strand (hypothesis, re-assessed at each milestone planning).
- Conflicts between strands are resolved in two layers: (a) constraints, never traded: SR-PR1 guardrails, SR-PR2 no classic regression, SR-PR4 F3 evidence track never starved, SR-PR5 NUC never blocks, SR-PR6 evidence before investment, SR-PR9 reversible before irreversible; (b) allocation heuristics, applied in this order within the constraints: SR-PR3 critical path of the next release milestone first, SR-PR7 interfaces before dependent levels, SR-PR8 long term neither blocks nor is blocked, SR-PR10 at most one active milestone-critical item per strand.
- Decision-point authority follows CEO-16 and the ADR-0016 change-authority table; a decision point's default when evidence is missing is always the reversible option.

## Alternatives considered
| Option | Why not |
|---|---|
| Four independent strand roadmaps | Excluded by CEO-13 and FLD-13; would hide the joins J1–J5. |
| Calendar horizons (e.g. year 1/2/3–5) | Excluded by ADR-0005; maturity, not time, defines progress (CEO-11). |
| Strands = tracks ML-PT1..PT4 | Dependency cut, not field cut; loses the F2 identity (FLD-126) and the user-value/enablement asymmetry (FLD-144). |
| Roadmap-own milestones beside ML-P*/ML-T* | Duplicates the SSOT of maturity-levels.md; drift risk. |
| No fixed trade-off order (judge per case) | Not verifiable by agents; capacity contention R-16 unresolved. |

## Consequences
docs/strategy/strategic-roadmap.md implements this. Task 5 maps every development-roadmap item to an SR target state and a sync row; Task 6 adopts the update triggers SR-U1..U6 and the decision-point authorities. Revisit when an ML milestone is re-cut (ML-91), when a level-2 matrix is added (SR-DP07), or when the critical-path hypothesis proves wrong at two consecutive milestone exits.
