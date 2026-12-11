---
id: ADR-0031
title: "Live pitch method DR-AD02: McLeod pitch method (MPM), own implementation"
status: accepted
date: 2026-12-06
authority: agent
reversibility: high
traces: [DR-AD02, DR-EX04, DR-TE06, DR-N11, DR-N18, DR-IF07, TL-K4.S, ML-F2, ML-C2, R-35, ADR-0013]
---

## Context

DR-AD02 is a cto decision with the default "simplest classical method used in the walking skeleton" (DR-N18: plain YIN, `product/core/crates/pitch`). Its evidence DR-EX04 is [part 1](../evidence/reports/dr-ex04-part1.md) (DS-SYN) and [part 2](../evidence/reports/dr-ex04-part2.md) (DS-SYN and DS-REC-R v1 through AT-02, rules committed before scoring). TL-K4.S F (RPA ≥ 0.98 synthetic, ≥ 0.90 sung, `[HYPOTHESIS]` metrics.md):

| Method | DS-SYN pure tones | DS-REC-R v1 | Verdict |
|---|---|---|---|
| walking skeleton (product log) | 0.950 | 0.878 | fails both |
| MPM prototype (diagnostic) | 0.992 | 0.917 | passes both |
| YIN prototype (diagnostic) | 0.985 | 0.910 | passes both |
| ACF, pYIN (diagnostic) | 0.686, 0.919 | 0.561, 0.861 | fail both |

## Decision

Use the McLeod pitch method as own native implementation behind DR-IF07, with the parameters of the DR-EX04 prototype: window 2048 samples at 48 kHz, hop 480, 70–1000 Hz, RMS gate −60 dBFS, key-maximum factor k = 0.93, voiced iff the highest key maximum ≥ 0.8, W/2 (21.33 ms) as the method's configured delay, parabolic interpolation (`experiments/DR-EX04-live-pitch/detectors.py`). Unlike the prototype, every lag compares two stretches centred on the window centre, so the estimate describes the frame's `t_s` (the prototype's describes a time `(tau_max − tau)/2` samples earlier, up to about 7 ms). Do not adopt the thresholds tuned on DS-REC-R (selection-biased). Adoption in the product is M2-C04 and stands only if the native implementation, measured from the product per-frame pitch log, meets TL-K4.S F on both data sets and its CPU share in RC-SIM LC-1 stays below the DR-EX04 stop value; until then the walking-skeleton method stays (DR-AD02 interim).

## Alternatives considered

| Option | Why not |
|---|---|
| Keep the walking-skeleton method | Misses TL-K4.S F on DS-SYN and DS-REC-R v1; ranks below MPM and YIN on paired RPA (part 2 §4). |
| YIN with the prototype settings | Qualifies, but ranks below MPM on paired DS-REC-R RPA (−0.008, interval below 0 per recording and per song) with more octave errors. Cheaper than MPM as a prototype (1.64 % against 2.79 % of one core). |
| Change the walking-skeleton settings (window, hop, threshold) | Not evaluated as a variant; the prototype that differs in these and meets F is a candidate here as YIN. |
| pYIN | Non-causal as evaluated; misses F. |
| Plain autocorrelation | Octave errors (0.196 on DS-REC-R). |
| Small neural f0 model (F3S-01: SwiftF0, CREPE, PESTO) | Trigger not met (classical methods meet F); eval-only because of research-only or NC training data (ADR-0023). |
| aubio (GPL-3.0, admissible) | Did not build in the part 1 environment; own implementations meet F. |

## Consequences

- Adoption confirmed by docs/evidence/reports/native-mpm.md: `usn-pitch` replay and the frames conformance adapter (`--ops`) run the same native MPM as live capture.
- M2-C04 implements MPM in `product/core/crates/pitch`, re-measures TL-K4.S, TL-K3.S, KPI-01.FB and CPU share natively, and keeps rules and scoring replay (WP-M2-12) deterministic.
- The evidence is limited: prototype values marked diagnostic, one synthetic voice on 5 songs (R-35), and a verdict that depends on how reference note-edge frames are treated (part 2 §3.2). F is not restated.
- No maturity level is credited.
- Revisit trigger: the native implementation misses TL-K4.S F in the product on either data set or its CPU share exceeds the stop value; or results on real singing (DS-REC-I, vocal stems, OA items at the ML-P2 gate) contradict the DS-REC-R ranking; or a new `usn-reftrack` or DS-REC-R version changes the verdict.
