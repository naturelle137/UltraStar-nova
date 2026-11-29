---
id: ADR-0014
title: Capability maturity model: generic ladder L0–L5 with processing-mode qualifier, evidence types, crediting rules
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-11, CEO-12, ADR-0005, ADR-0009, ADR-0012, SYS-32, FLD-128, BZ-22, OQ-05, OQ-15, ML-03, ML-04, ML-E1..ML-E7, ML-R1..ML-R9, ML-MD1..ML-MD4, hoshin-song-processing §8]
supersedes: []
superseded_by: null
---

## Context
ADR-0005 replaces calendar annual goals with maturity objectives; CEO-11 requires maturity verified by achieved capabilities, not in a forced linear order; CEO-12 requires separating proof of technical feasibility from proof of sufficient product quality. SYS-32: feasibility on the dev PC is not proof of product goals; ADR-0009: reference-platform evidence comes from the NUC simulation profile plus bundled owner acceptance. ADR-0012: gate measurements use the held-out subset. hoshin-song-processing §2.1 holds a ladder sketch [PROPOSAL] for F3 only. It mixes maturity with processing mode (L4 incremental, L5 live) and puts reference-budget fit before product integration. F1, F2 and F4 have no ladder.

## Decision
Use one generic ladder for every capability ML-C* in docs/strategy/maturity-levels.md:
- L0 identified.
- L1 feasible on the dev PC (runs, first measurement).
- L2 fit for purpose (feasibility thresholds on the dev subset or a named test set, licence admission, technology choice recorded).
- L3 integrated in the product's user flow on the dev PC, with CI coverage.
- L4 reference-budget fit (feasibility thresholds on the gate test set inside the NUC simulation profile under the capability's load condition).
- L5 product quality proven (product-quality thresholds under the load of the crediting product milestone, plus owner acceptance where required; notation L5[Pn]).

F3 capabilities carry a processing-mode qualifier ML-MD1..MD4 (on-demand, background + cache, progressive, streaming live) from L3 upward. One exception: ML-C16 L2@MD3/MD4 is evidenced in the profile. Capabilities with partial scopes carry a scope qualifier `:scope` (classic/auto, loop/full, de/en; maturity-levels.md §2.4); a scoped credit covers only that scope. Evidence types are ML-E1..E7. Crediting is cumulative and evidence-based, and work order is not constrained (ML-R1..R9). L2, L4, L5 credits and milestone exits get independent review; L1/L3 credits are batch-checked at the next milestone exit (ML-R8). The feasibility/quality split ML-04 is the threshold rule for every KPI used by a level, and it supersedes the "Type" column of hoshin-song-processing §8 (there: primary use only). Product milestones ML-P* and technology milestones ML-T* are defined as sets of required capability levels plus exit evidence. The SP §2.1 sketch is translated by maturity-levels.md §3 and is no longer normative.

## Alternatives considered
| Option | Why not |
|---|---|
| Keep the SP sketch for F3 and define separate ladders for F1/F2/F4 | Two level semantics; maturity and processing mode mixed; SP-M rows ambiguous for non-F3 dependencies. |
| Order L3 = reference-budget fit before L4 = integrated (SP sketch, initial task suggestion) | Delays integrated product feedback (BZ-22, CEO-51/54). Optimises components that are not integrated (FLD-128). F1/F4 runtime capabilities can only be measured meaningfully in the reference budget once integrated. Evidence order stays free anyway (ML-R2). |
| Generic TRL 1–9 scale | Heavier; hardware-oriented; no explicit integration and owner-acceptance steps; no F/Q split. |
| Calendar milestones | Excluded by ADR-0005. |

## Consequences
hoshin-top-level §2 TL-M rows and hoshin-song-processing §2.1/§10.2 point to maturity-levels.md. hoshin-song-processing §8 gets a pointer to ML-04. metrics.md (Task 3) must provide an F threshold and a Q threshold, or the procedure to set them, for every KPI used by a level, independent of the SP §8 Type (OQ-15). Governance (Task 6) adopts the crediting process ML-R8. Revisit if a capability cannot be expressed on the ladder or if level crediting proves unverifiable in practice (R-17).
