---
id: ADR-0015
title: Classic-first product path with a parallel song-preparation evidence track
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-05, CEO-51, CEO-52, CEO-53, CEO-55, BZ-22, VIS-33, VIS-36, VIS-37, VIS-53, SP-F1, R-13, R-15, R-16, TL-M1, TL-M2, ML-P1, ML-P2, ML-T1, ML-T2, ML-X1..ML-X6]
---

## Context
The owner provides about 500 playable classic UltraStar songs (CEO-05). Classic songs are an always-available fallback (SP-F1). BZ-22: an early intermediate step allows testing game quality under controlled conditions. Scoring-fit validation of auto-generated data (SP-K6) needs a working F1 scoring implementation (R-13). F3 carries the main feasibility uncertainty (HKS-10), which must be proven, not presumed (CEO-52). Long-term vision must not block short-term steps (CEO-53, VIS-53). Countervailing points: the project is not a modernised UltraStar with some AI (VIS-33, VIS-50), and classic formats are not binding architecture (VIS-36, ADR-0039). Options ML-X1..ML-X4 are evaluated in maturity-levels.md §8.

## Decision
Follow option ML-X1. The first product milestone is classic play: ML-P1 on the dev PC, then ML-P2 on the reference platform. The F3 evidence track (ML-T1 → ML-T2) runs in parallel; the two tracks join at ML-P3. Guard rails (= ML-X6):
- (a) F1 consumes an in-memory song model decoupled from any on-disk format; ADR-0039 keeps classic .txt as the only on-disk import/export format.
- (b) ML-C3 L3:auto (scoring of reduced or confidence-flagged auto-prepared data) is required at ML-P3.
- (c) The ML-C3 L2:classic scoring baseline (TL-K6; reference for SP-K6) is a required ML-P1 output.
- (d) The ML-T1/T2 track is staffed from the start, not after ML-P2.

MVP [DECISION CEO, CEO-16]: ML-P2, i.e. classic play on the NUC with German UI and one singer at a time (competition via highscores). Simultaneous multi-singer is not in the MVP.

Multi-singer staging [DECISION CEO, 2026-12-01]: the first regular release (SR-R2 or SR-R2a) supports at least two simultaneous singers, each with an own note track. Shared tracks (two singers on one track; four singers on one track or on two tracks of two) follow in later releases (SR-Z9). Which milestone carries the first regular release and its other content stay with SR-DP08.

## Alternatives considered
| Option | Why not |
|---|---|
| ML-X2 F3-first offline pipeline before any game | No product value until pipeline and game both exist. BZ2 cannot be validated on the own stack. SP-K6 is blocked by missing F1 scoring (R-13). If F3 fails, nothing is usable. |
| ML-X3 Integrated auto-first (game built only around auto-prepared songs) | Couples every product step to the most uncertain field; highest effort before first value (CEO-56). |
| ML-X4 Strictly sequential: classic MVP first, F3 starts afterwards | F3 uncertainty discovered late (CEO-52); strongest lock-in risk toward classic format and workflow (VIS-33, R-15). |

## Consequences
Task 4/5 roadmaps run the classic product track and the evidence/F3 tracks as parallel strands. Their credits meet at the joins J1–J5 (maturity-levels.md §6.4), mainly at ML-P3 (ML-C3 L2:classic → ML-C15 L2) and through the shared enablers ML-C19/ML-C23. Monitor R-15 (classic lock-in) and R-16 (capacity contention between tracks) at every milestone exit. Revisit if either track stalls while the other proceeds (cto rebalances), or if the ML-P1 exit review finds a design choice that blocks auto-prepared data.
