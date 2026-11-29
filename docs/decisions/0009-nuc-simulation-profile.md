---
id: ADR-0009
title: Measure on the development PC with a NUC simulation profile; real NUC never blocks
status: accepted
date: 2026-11-29
authority: CEO
reversibility: high
traces: [CEO-60, CEO-61, SYS (reference systems), BZ2]
supersedes: []
superseded_by: null
---

## Context
src-03 names the ASUS NUC as first optimisation and practice-test system and says AI functions must be evaluated on it. CEO-60/61 (newer) clarify: the owner must operate the NUC manually; it must never block development.

## Decision
All performance/resource measurements run autonomously on the development PC inside a NUC simulation profile (restricted cores, RAM limit, CPU clock cap or quota, iGPU if available, no dGPU). The real NUC is used only for checks that cannot be simulated (e.g. Gamescope/controller operation, real audio device latency), bundled as manual owner acceptance at release gates, and once to calibrate the profile (optional, non-blocking).

## Consequences
The NUC remains the reference platform for product goals (BZ2); evidence on it is collected at release gates. The simulation profile and its calibration status are documented in the development roadmap / metrics.
