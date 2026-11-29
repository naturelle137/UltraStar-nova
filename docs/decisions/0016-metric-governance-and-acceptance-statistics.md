---
id: ADR-0016
title: Metric governance, threshold classes and acceptance statistics
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-12, CEO-16, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ML-04, ML-R3, ML-R5, OQ-06, OQ-15, OQ-10, R-17, R-21, KPI-G06..G12, KPI-G30, KPI-G40..G44, VM-10, VM-11]
supersedes: []
superseded_by: null
---

## Context
CEO-12 requires KPIs, targets, tolerances, measurement procedures and acceptance criteria. It also requires separating mandatory requirements, aspired targets, provisional hypotheses and experimentally determined thresholds, with no pseudo-precise values. ML-04 (ADR-0014) requires an F and a Q threshold, or a procedure, per KPI used by a level. ML-R5 fixes thresholds before evaluation. ADR-0012 reserves the held-out subset for gates. No source or CEO decision fixes any numeric KPI value (ANA-52, ANA-114, PRV-23). ADR-0011 and ADR-0013 point to a margin and a budget in metrics.md. The held-out set is small: ~500 corpus songs, so on the order of 100 held-out songs.

## Decision
docs/strategy/metrics.md is the SSOT for all TL-K, SP-K and KPI-* definitions and thresholds.
- Every threshold value has one class: TH-B-SRC (binding; source or CEO only; currently empty), TH-B-QA (deterministic oracle checks: all cases pass), TH-A (aspired), TH-H (provisional hypothesis with stated basis) or TH-X (set by a named procedure before the judged evidence).
- Judgement forms (KPI-G06/G07):
  - Means, medians and shares: F and TH-H/TH-A Q values on the point estimate, CI reported.
  - CEO-set Q values (TL-K1, SP-K7, SP-K6, SP-K1) on the one-sided 95 % confidence bound.
  - Max, every-case, count and percentile forms on the observed value; zero-event criteria state their exposure (rule of three).
  - Relative and non-inferiority criteria are paired and judged on their confidence bound, also at F.
  - The song (or performance) is the unit of analysis, with Wilson or bootstrap CIs.
- TH-B-QA checks are VM-01 suites ("suite green on main"), not versioned KPIs. Their former KPI IDs remain as suite aliases.
- The held-out set is used only for gates and logged in a committed ledger. Cap: at most 2 held-out evaluations per strand or capability per milestone; a 3rd needs a cto note and reviewer approval; beyond that comes a new frozen split.
- Expensive checks run only when triggered: RSS-U and the domain-shift check, the ground-truth ceiling check, the 10,000-entry library scale and RC-SIM-STRESS.
- Evidence reports carry version stamps; KPI blocks are versioned. A NUC-simulation-profile version change (e.g. after calibration) requires re-evidence of affected L4/L5 credits at the next milestone exit; credits stand, flagged, until then.
- Change authority: the cto may add or refine KPIs, set TH-X F values via their procedure, tighten thresholds and loosen F thresholds with a recorded rationale. The CEO decides Q thresholds of release milestones, Q loosening, accepted Q misses and any promotion to TH-B-SRC.
- The ADR-0011 margin is 0.1 × |T − B|, with the CI reported and flagged when it exceeds the margin. The ADR-0013 budget is the RC-SIM limits plus SP-K8/SP-K10 F.

## Alternatives considered
| Option | Why not |
|---|---|
| Absolute numeric targets for every KPI now | No basis for most values (CEO-12, ANA-52); would be pseudo-precise. |
| Judge every Q on point estimates | With n ≈ 100, sampling noise of about ±10 pp would let chance pass CEO-set product claims (R-21). For agent-set TH-H values the bound adds rigour without a basis for the value itself, so point estimates suffice there. |
| Every functional check as a versioned KPI | Bookkeeping overhead without decision value (CEO-55). |
| Dev–held-out gap analysis as overfitting guard | Hard to judge with small n; a hard cap is simpler and verifiable. |
| Judge F on confidence bounds as well | Feasibility evidence on small dev sets would rarely pass; F only needs plausibility. |
| Every threshold change by CEO | Contradicts CEO-16 (routine, reversible decisions by agents). |

## Consequences
metrics.md §1, §10 and §11 implement this. Governance (Task 6) adopts the change-authority table and the held-out ledger into DoR/DoD and the review checklist. Revisit if Q bounds prove unreachable because of sample size alone (then enlarge data sets, not loosen rules), or if the CEO wants a different confirmation scope.
