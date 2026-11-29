---
id: ADR-0011
title: Song preparation is reuse-first; own training/fine-tuning only as triggered fallback
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-01, CEO-10, CEO-52, CEO-55, CEO-56, ANA-112, HKS-30, ANA-61, R-02, SP-06, SP-A1.5, SP-A2.6, SP-A3.5, SP-P12, SP-F11]
supersedes: []
superseded_by: null
---

## Context
F3 is the most uncertain field (HKS-10). Goal is working software, not a research project (CEO-01); F3 must not become detached AI research (HKS-30). Feasibility must be proven, not presumed (CEO-52); avoid premature commitments and over-engineering (CEO-55); respect resource constraints: solo owner, self-described mid-level programmer, AI agents, no budget (CEO-56, ANA-58..61). No model is bindingly chosen (ANA-112), so the build-vs-reuse order is open. Licence compatibility of models, weights and training data with EUPL-1.2 distribution is an admission criterion (docs/legal/third-party.md, R-02).

## Decision
For every F3 strand (docs/strategy/hoshin-song-processing.md) first evaluate existing pretrained or classical off-the-shelf methods that pass the third-party admission checklist. Start own training or fine-tuning (SP-P12, SP-F11) only when all of the following hold: (1) the strand's SP-K threshold from metrics.md is missed on the held-out subset by every admitted candidate and by every fallback acceptable for the active maturity objective; (2) at least one candidate is within the per-KPI margin defined in metrics.md (Task 3, OQ-06) so that adaptation is plausible; (3) training data use is permitted (ADR-0012, OQ-03); (4) the cto records the trigger, the estimated achievable gain and the expected effort in a plan job.

## Alternatives considered
| Option | Why not |
|---|---|
| Train own models from the start | Research-heavy, high effort, data/legal burden; contradicts CEO-01, CEO-56, HKS-30. |
| Off-the-shelf only, never train | Removes a recovery path when a strand misses its threshold narrowly. |

## Consequences
Strand alternatives in hoshin-song-processing list training last. Technology selection ADRs (Task 5) must document admission-checklist results. Revisit if a strand repeatedly triggers the fallback.
