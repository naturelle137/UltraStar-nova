---
id: ADR-0012
title: Owner song corpus is evaluation ground truth first; curated reference subset with held-out split
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-05, CEO-34, ADR-0006, ADR-0011, OQ-03, R-07, R-12, SP-C1..SP-C10, SP-P1]
supersedes: []
superseded_by: null
---

## Context
CEO-05 makes ~500 classic UltraStar songs available "for analysis and training"; ADR-0006 keeps them outside the repo. Their community-authored .txt timing quality varies. Permission scope is open (OQ-03). Weights trained on copyrighted recordings raise distribution questions (R-12).

## Decision
Use the corpus by default as evaluation ground truth for F3 and scoring fit (derive reference annotations from .txt + audio). Build a curated reference subset by a documented, result-independent screening and stratification procedure (structural/consistency checks; any audio-based check uses a screening tool distinct from all candidates under evaluation, with tool and parameters frozen before any candidate evaluation; residual bias recorded in R-07), split into a dev subset (tuning, candidate selection) and a held-out test subset (gate measurements only; never used for tuning or training). Training/fine-tuning on corpus data only under ADR-0011 and within the permission answered in OQ-03. Weights trained or fine-tuned on corpus data stay local and are not distributed without CEO legal clearance. Storage and commit rules remain ADR-0006.

## Alternatives considered
| Option | Why not |
|---|---|
| Use whole corpus unscreened | Noisy ground truth biases metrics (R-07). |
| Use corpus as training data by default | Contradicts reuse-first (ADR-0011), legal risk (R-12), destroys held-out validity. |
| Hand-pick "good" songs by method results | Selection bias; overstates quality. |
| Screen by agreement with a candidate method's own output | Circular: favours songs the candidate already handles well. |

## Consequences
SP-P1 implements the procedure (hoshin-song-processing §11). metrics.md defines sample sizes and the representative song stock separately (OQ-06). Revisit after OQ-03 is answered.
