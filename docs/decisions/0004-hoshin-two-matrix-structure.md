---
id: ADR-0004
title: Two Hoshin X-matrices: top-level and automatic song preparation
status: accepted
date: 2026-11-29
authority: CEO
reversibility: medium
traces: [HKS-03, HKS-04, HKS-51, CEO-04, BZ1, BZ2, F3]
supersedes: []
superseded_by: null
---

## Context
src-06 recommends one top-level X-matrix (BZ1, BZ2) plus one subordinate X-matrix for F3; further detail matrices only on a documented trigger. CEO-04 adopts this.

## Decision
Maintain exactly two X-matrices: docs/strategy/hoshin-top-level.md and docs/strategy/hoshin-song-processing.md. Additional matrices only via a new ADR when a trigger from src-06 occurs.

## Consequences
F1, F2, F4 are steered via maturity levels, roadmap and work packages.
