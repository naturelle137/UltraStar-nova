---
id: ADR-0025
title: Independent validation inside the single PR review; release-milestone gate process (replaces SR-R0 proposal)
status: accepted
date: 2026-12-07
authority: CEO
reversibility: high
traces: [CEO-15, CEO-16, CEO-61, ADR-0009, ADR-0014, ADR-0016, ADR-0037, ML-R1, ML-R3, ML-R5, ML-R7, ML-R8, ML-R9, KPI-G31, KPI-G40..G44, VM-06, SR-R0, SR-DP06, DR-REL-R1..R3, R-17, R-21, GOV-V1..GOV-V5, GOV-RV1..GOV-RV4, GOV-RG1..GOV-RG4]
---

## Context
ML-R8 [PROPOSAL] requires an independent reviewer check of L2/L4/L5 credits and milestone exits before the cto updates levels, and a batch check of L1/L3 at the next exit; final process deferred to governance. SR-R0 [PROPOSAL] defines a gate candidate "to be adopted or replaced by governance". KPI-G41 requires reviewer approval before a 3rd held-out evaluation. HQ §10 forbids per-step reviews, verification and acceptance jobs; HQ §11 allows exactly one independent fresh-session review per change. R-17 (level inflation) and R-21 (held-out overuse) need real checks. Evidence raw outputs stay in USN_WORK_DIR on the same PC (ADR-0021), so a reviewer can recompute statistics cheaply.

## Decision
Validation happens inside the one review of the PR that carries the claim. L2/L4/L5 credits: the producing job's PR contains the evidence report and the maturity-levels.md §4 level update; the reviewer applies GOV-RV2 (evidence type, ML-R1/R3, measurement-validity rules, threshold on `main` before the run, i.e. the KPI-G42 version stamp points to a `main` commit older than the run; recomputation of the judged statistic from stored outputs with the DR-N05 report command, or, where the review job cannot read USN_WORK_DIR, check of the stored aggregate and hashes with the recomputation done by the producing qa job); merge = credit. L1/L3: merge with evidence link, batch-checked at the next exit PR. Milestone exit and plan close: one exit PR (qa) with exit report and state update, reviewed with GOV-RV3; merge = milestone reached. 3rd held-out run: ledger note PR merged before the run. A PR that only brings `docs/planning/` to the current state (label `plan-sync`) needs no review job and merges on green CI (CEO). Release-milestone gate: SR-R0 adopted with three additions (no open blocker/critical issue, no credit flagged under an outdated RC-SIM version, CI build of the assessed commit), then gate bundle, owner OA session on the real NUC (owner fills the checklist; qa commits it as the ML-E6 record), findings with severity, CEO gate decision, credit. The gate credits maturity and holds no release or version number (CEO; ADR-0037). ML-E6 never blocks internal milestones.

## Alternatives considered
| Option | Why not |
|---|---|
| Separate validation/acceptance job per credit or exit | Forbidden by HQ §10; doubles review cost. |
| cto plan job updates levels after a review job | Extra hop and extra PR; plan jobs do not deliver product-repo PRs. |
| Full re-run of evidence by the reviewer | Corpus/RC-SIM runs take hours; recomputation from stored outputs plus stamp and order checks catches the realistic failure modes. |
| Owner gate before every release | CEO: the game keeps developing and ships SemVer 0.x releases; the owner acceptance (CEO-61) checks maturity only. |

## Consequences
docs/governance/process.md §5.1–§7 implement this. maturity-levels.md ML-R8 and strategic-roadmap.md SR-R0 remain as [PROPOSAL] text with their pointer now resolved by GOV-V*/GOV-RG*; a later editorial pass may replace them with pointers. Revisit if a credit merged under GOV-RV2 is later found invalid twice in one milestone (add a check), or if PR conflicts on the maturity-levels.md §4 table become frequent (R-30; then move current levels into a ledger file).
