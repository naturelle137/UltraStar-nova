---
id: ADR-0045
title: "Process model of background preparation next to play (DR-AD11): worker process on one CPU while a song plays; no pause, no two-CPU limit"
status: accepted
date: 2026-12-19
authority: cto
reversibility: high
traces: [DR-AD11, DR-EX14, DR-HW04, DR-M22, ML-F11, ML-A5, ML-A6, TL-P4, TL-K5, TL-K7, SP-K8, KPI-G33, BZ-19, ADR-0013, ADR-0028, ADR-0032, ADR-0040, WP-M5-10]
---

## Context

Preparation in the background must not disturb play (BZ-19, TL-K5). The product has a queue in the game process and one worker process per song (ADR-0032), with an in-process decode at nice 19, and keeps the worker on one CPU while a song plays (#749). No priority policy separates from nice 19 ([dr-ex14-priority](../evidence/reports/dr-ex14-priority.md)). Measured under LC-2/MD2 on 30 DS-GATE-C songs, with and without the ballast, by rules fixed before the run ([dr-ex14-process](../evidence/reports/dr-ex14-process.md)): no tested model reaches the LC-1 level (0 events), and none separates from the shipped one.

## Decision

Keep the shipped process model for MD2: the queue lives in the game process, one separate worker process per song (DR-ARC-B), nice 19, and the worker's threads on one CPU of its set while a song plays. Do not pause the queue or stop the worker during play, and do not widen the limit to two CPUs. Product defaults do not change.

## Alternatives considered

| Arm | Events against shipped (ballast / no ballast) | Why not |
|---|---|---|
| Pause during play (queue held, worker stopped, decode waiting) | 5 against 13 / 745 against 17 | Without the ballast the output drops single audio quanta (cause not established); RTF ratio 2.37 there; prepares nothing during play (about 9 against 15 songs per hour at half play time, ballast). |
| Worker on two CPUs during play | 19 against 13 / 20 against 17 | No effect; with the ballast the events at the hand-over between preparations return (14 against 2). Costs less preparation time than one CPU (6 % against 22 % lost to play), which does not pay for more events. |
| Worker without a limit during play | 21 against 13 / 12.7 against 12.4 per chunk | Not a candidate (cost reference of the report). |

The two-CPU arm reads "the cores the game does not use" as a narrower CPU set for the worker, because the RC-SIM profile leaves no CPU free of the game. A static partition of the game's own threads was not tested. Reading confirmed by the cto (M5-RP6); the arm fails with the ballast under either reading of the cost.

## Consequences

- DR-AD11 row of the development roadmap points here. No product change; the pause and core-limit switches of the experiment are not part of the product.
- M5-C02 stays gated: "pause under play" there cannot mean stopping a running worker on this evidence.
- TL-K5 events on the shipped play path had causes outside the process model: a `fork` of the game at the worker start (hand-over between two preparations) and memory compaction for huge pages by the worker; both are fixed without changing the model. The shipped path has 0 events in 1.83 h on 30 valid chunks ([lc2-md2-tlk5-749 §9](../evidence/reports/lc2-md2-tlk5-749.md)).
- ML-A5/ML-A6 are unchanged; no model reaches the LC-1 level on the uncalibrated profile, and no permanent redirect follows (KPI-G33).
- Revisit when the chain changes (M5-RP3) or RC-SIM is calibrated.
