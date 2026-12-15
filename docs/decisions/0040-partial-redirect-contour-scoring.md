---
id: ADR-0040
title: "SR-DP03 partial redirect ML-A4: auto-prepared songs are scored by contour scoring (SP-F5) as the reversible default"
status: accepted
date: 2026-12-15
authority: cto
reversibility: high
traces: [SR-DP03, ML-A4, ML-A7, ML-F7, ML-C3, ML-C15, SP-F5, SP-F8, SP-K6, SP-K7, TL-K1, AC-P3, DR-INT09, ADR-0011, ADR-0013, ADR-0034, ADR-0039, M4-RP1, M4-RP2, M4-X1]
---

## Context

SR-DP03 (F3 continue / redirect) is due: M4-RP1 and M4-RP2 fired when WP-M4-04 and WP-M4-05 merged. [dr-ex12](../evidence/reports/dr-ex12.md) and [ADR-0039](0039-pipeline-composition.md): SP-K6.S of the shipped chain has median 0.535 against the 0.90 margin; no composition arm reaches the minimum effect (+0.03); the best arm is +0.007 and eval-only. The remaining error is note-level (notes outside the chart inside sung regions: backing voices, pitch ghosts). ADR-0039 item 4 proposes ML-A4 and decides nothing. The owner takes for SP-K6.R on DS-REC-I (OB-04.1) do not exist (USN_WORK_DIR holds the song list, no takes), so SP-K6.R at note level cannot be measured now (M4-RP3 open).

## Decision

1. **Partial redirect ML-A4 (reversible default).** Auto-prepared songs are scored by contour scoring (SP-F5: the sung pitch against the pitch contour of the prepared vocal stem per tick, no note segmentation) with the preparation chain as shipped (ADR-0039 item 1). Classic songs keep rules v1 (ADR-0034) unchanged. The generated notes still drive display (note bars, text); they do not drive the score of an auto song. The mode is named on the song and on the result screen; its scores are not ranked against note-scored results (highscore comparability follows the rule version, ADR-0034). The scoring change is made in ADR-0034 (reduced / `:auto` row), cut as WP-M4-06.
2. **Counting in TL-K1 (the "reduced TL-K1" of SR-DP03).** An auto song scored in contour mode has the readiness verdict `playable-reduced` with the flag `SCORING_CONTOUR`; the verdict `playable` (full) is reserved for note scoring. The headline counts `playable` plus `playable-reduced` as today (metrics.md TL-K1, KPI-G31 default); the full share (note scoring) and the reduced share are reported separately and never merged into one number. Oracle (a) of AP for a contour-scored song uses SP-K6.S:c (the score ratio of the perfect performance of the hand-made chart against the generated contour under contour scoring), same provisional theta_a = 0.90; oracle (b), (c) and the manual-intervention rule are unchanged. Applied in metrics.md TL-K1 version 2.
3. **Confirm-or-revert trigger: SP-K6.R on DS-REC-I (M4-C06).** If ML-F7 holds at note level there (SP-K6.R F), note scoring for auto songs returns by a later decision on the same rules (new ADR, verdict `playable` possible again). If it fails at note level, ML-A4 is confirmed. SP-K6.R in the shipped mode is reported either way.
4. **Correction path ML-A7 is part of the delivered auto path.** Export the prepared song as classic .txt, edit it in an external editor, re-import, re-score as a classic song (SP-F8, SP-A4.4; the corrections crate and ADR-0020 exist). A corrected song is a manual intervention and leaves the TL-K1 count (KPI-G20).
5. **Not chosen.**

| Option | Why not |
|---|---|
| Continue (F3 composition) | No hypothesis left in DR-EX12: mix input, joint pruning, note-informed alignment, `=rsyl` and forced alignment were tested; ADR-0013 stop reason "method gains do not transfer to product KPIs". |
| ML-A3 (reduced lyrics) | Text placement is not the bottleneck (ADR-0039 item 4). |
| ML-A8 (training / fine-tuning, ADR-0011) | Trigger not met: condition (2) fails, because no admitted candidate is within the per-KPI margin (SP-K6.S 0.535 against 0.90; best variant +0.007, eval-only), so adaptation is not plausible on this evidence. Check repeated when M4-C04 or a new admitted candidate changes it. |
| ML-A1 (classic-only continuation) | CEO decision (defers BZ1), not requested. The ML-T2 path stays open through M4-C04 and M4-C06: a lead/backing isolation or a better contour estimator with admitted weights, or SP-K6.R F on DS-REC-I, reverses this decision. |

## Consequences

- M4-X1 is satisfied by this recorded redirect; AC-P3 rows 1 and 2 are rescoped by the same PR (metrics.md 0.16: scoring mode of auto songs, TL-K1 counting). Rows 3, 4 are unchanged; their values are judged at M4-C09 with the redirect on record.
- ML-A4 in maturity-levels.md is marked applied (partial). It needs F1 acceptance as scoring mode (ML-C3): WP-M4-06 provides the mode, its labelling on the song and result screen and the KPI-10 monotonicity check in that mode; the ML-C3 L3:auto credit stays with M4-C08 after WP-M4-06..08.
- Reversible: a later decision replaces item 1 by note scoring for auto songs on the evidence of item 3; the contour mode then stays as the mode of songs flagged reduced (ML-C15 flags, ADR-0034).
- Costs: auto songs score less finely than classic ones; their results are not comparable to classic results (labelled); TL-K1 headline counts reduced songs but reports them separately.
