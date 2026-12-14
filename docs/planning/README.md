---
id: planning-index
status: living
audience: autonomous agents (ADR-0008)
---

# Operational planning (docs/planning/)

Current milestone: **M3** – [milestone-03.md](milestone-03.md) (status approved, partial cut; WP prefix WP-M3-; authoritative). `milestone-03-issues.yaml` = one-time issue-creation input (not maintained after consumption); [milestone-03-issue-map.md](milestone-03-issue-map.md) = WP → issue mapping.

Next milestone: **M4** – [milestone-04.md](milestone-04.md) (status approved, partial cut; WP prefix WP-M4-; ML-P3). It does not become current before the M3 exit PR moves this pointer (PL-4). `milestone-04-issues.yaml` = one-time issue-creation input; [milestone-04-issue-map.md](milestone-04-issue-map.md) = WP → issue mapping.

| ID | Rule | Ref |
|---|---|---|
| PL-1 | One plan per operational milestone: `milestone-NN.md` (WP prefix `WP-MN-`, authoritative) + `milestone-NN-issues.yaml` (same IDs; one-time creation input) + `milestone-NN-issue-map.md` (mapping). GitHub issues are the operational copy, updated after re-plan PRs. Format and cut rules = the M1 plan and ADR-0026. | process.md GOV-P2, GOV-P5; ADR-0026 |
| PL-2 | Created by the cto plan cycle: decision → one `docs` job writes the plan, creates WP issues (`work-package` + `hq:hold`, blocked-by links) and drafts the owner bundle; the next cto cycle writes backlog rows and removes `hq:hold` per DoR; a WP whose DoR the plan confirms (all kinds, incl. research/qa) is created without `hq:hold` (GOV-HQ9, ADR-0026). | process.md GOV-P2; governance.md GOV-HQ7, GOV-HQ9 |
| PL-3 | Trigger for the next plan: current plan's exit conditions met, or fewer executable WPs than HQ `issue_buffer` and none can be cut (fired for M2: early partial cut); plan-specific triggers (M1: RP-07). | process.md GOV-P2 |
| PL-4 | Closed by the exit PR (qa; GOV-V3, GOV-RV3) with `docs/evidence/reports/exit-<ID>.md`; the next plan's docs job moves the "current milestone" pointer here. | process.md GOV-V3, GOV-RP2 |
| PL-5 | Re-planning inside a plan: cto by plan-doc PR (GOV-DR15), front-matter version bump (GOV-FB6). | process.md GOV-P6, GOV-FB6 |
| PL-6 | Owner bundles of a plan live next to it (`owner-bundle-NN.md`, GOV-T2); answers are recorded per GOV-ES6. | governance.md GOV-OB1, GOV-ES6 |

| File | Milestone | State |
|---|---|---|
| [milestone-01.md](milestone-01.md) | M1 – evidence baseline (ML-T1), product-stack decision, walking skeleton | closed ([exit report](../evidence/reports/exit-M1.md)) |
| `milestone-01-issues.yaml` | M1 issue-creation input (37 WPs) | approved |
| [milestone-01-issue-map.md](milestone-01-issue-map.md) | M1 WP → issue mapping (#1–#37) | created 2026-11-30 |
| [milestone-02.md](milestone-02.md) | M2 – classic play loop (ML-P1), F3 lane | closed ([exit report](../evidence/reports/exit-M2.md)) |
| `milestone-02-issues.yaml` | M2 issue-creation input (17 WPs) | consumed |
| [milestone-02-issue-map.md](milestone-02-issue-map.md) | M2 WP → issue mapping | created |
| [milestone-03.md](milestone-03.md) | M3 – classic play on the reference platform (toward ML-P2); WP-M3- cut for rows with open gates, rest coarse (current milestone) | approved (partial cut) |
| `milestone-03-issues.yaml` | M3 issue-creation input (14 WPs; WP-M3-15..17 cut later, issues only) | consumed |
| [milestone-03-issue-map.md](milestone-03-issue-map.md) | M3 WP → issue mapping | created |
| [owner-bundle-03.md](owner-bundle-03.md) | M3 owner items (sync point ML-P2 gate) | draft |
| [milestone-04.md](milestone-04.md) | M4 – auto-prepared offline play on the dev PC (ML-P3); WP-M4- cut for rows whose inputs exist, rest coarse (next milestone) | approved (partial cut) |
| `milestone-04-issues.yaml` | M4 issue-creation input (5 WPs) | consumed |
| [milestone-04-issue-map.md](milestone-04-issue-map.md) | M4 WP → issue mapping | created |
| [owner-bundle-04.md](owner-bundle-04.md) | M4 owner items (sync point ML-P3; no owner gate) | draft |
