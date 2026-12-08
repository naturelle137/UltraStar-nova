---
id: ADR-0013
title: Experiment guardrail for song preparation: capability trace and stop/redirect criteria
status: accepted
date: 2026-12-07
authority: CEO
reversibility: high
traces: [HKS-30, CEO-01, CEO-50, CEO-51, FLD-97, FLD-128, R-10, SP-R1..SP-R6]
---

## Context
HKS-30: the song-preparation matrix must not become a detached AI research project. FLD-97: analysis must not be optimised for isolated AI metrics. Agent-run experiments need machine-checkable entry and exit rules.

## Decision
Every F3 measure, experiment or research job declares: served capability (TL-P + BZ criterion), hypothesis, SP-K metric, decision rule or threshold (or the procedure to set it), timebox, fallback; otherwise it is not ready. Product-level KPIs (scoring fit, auto-playable share, time/resource) decide; method metrics are diagnostics. Stop when any of: timebox exhausted without decision-grade evidence (at most one extension, granted by cto); an iteration improves less than the minimum effect size fixed before it starts (the smallest gain that matters for the product; CEO); licence admission fails; resource demand exceeds the metrics.md budget without an identified reduction path; method gains do not transfer to product KPIs; the current fallback already satisfies the active maturity objective. On stop redirect to the next strand alternative, then a fallback, then the training fallback only under ADR-0011. Record negative results.

## Alternatives considered
| Option | Why not |
|---|---|
| Leave to per-job judgement | Not verifiable by agents; drift risk (R-10). |
| Fixed numeric timeboxes now | No basis yet (CEO-12); set per job by cto. |

## Consequences
Task 6 (governance) integrates these fields into DoR/DoD of research jobs and may refine, not weaken, them. Applies to hoshin-song-processing SP-P1..SP-P12.
