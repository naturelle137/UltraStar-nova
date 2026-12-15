---
id: ADR-0039
title: "Pipeline composition and song-data representation (DR-AD08, DR-AD07): sequential chain on the vocal stem; in-memory model, classic .txt only as import/export"
status: accepted
date: 2026-12-15
authority: cto
reversibility: medium
traces: [DR-AD07, DR-AD08, DR-EX12, DR-TE17, ML-F10, ML-C15, HKS-17, ADR-0011, ADR-0013, ADR-0015, ADR-0023, ADR-0032, ADR-0033, ADR-0035, SP-K2, SP-K3, SP-K6, SP-K9, SR-DP03, SR-DP05, WP-M4-05]
---

## Context

DR-AD08 asks which steps of song preparation are combined (stem vs mix input, sequential vs joint, note-informed alignment); DR-AD07 asks for the song-data representation. Both defaults were recorded before evidence: the simplest sequential pipeline (ML-F10 fallback) and the in-memory model with classic .txt as the only on-disk import/export format (SR-DP05, ADR-0015 a). [dr-ex12](../evidence/reports/dr-ex12.md) judges them under rules committed before scoring ([experiments/DR-EX12-composition/README.md](../../experiments/DR-EX12-composition/README.md)): deciding metric SP-K6.S in the metrics.md form, baseline arm `seq-stem` (the chain of ADR-0035 with lead gate and clean-up, median 0.535), minimum effect (fixed by the cto before the run) a paired song-level median gain of 0.03 with the lower bound of the 95 % bootstrap CI above 0, timebox 2 jobs, fallback the simplest sequential pipeline. SP-K2..K4, the outside share and recall are diagnostics.

## Decision

1. **Composition (DR-AD08).** The preparation chain stays sequential on the Spleeter vocal stem: separation, pYIN contour, lead gate and fill, glide and octave clean-up, monotone-DP pairing with the lyric text, assembly (ADR-0032, ADR-0035). No variant tested reaches the minimum effect, so no stage is merged, replaced or reordered. Mix input is not used; a joint or note-informed variant is not built.
2. **Representation (DR-AD07).** The in-memory song model is the representation. Classic UltraStar .txt is the only on-disk import and export format; no own on-disk format. Nothing in the comparison needed a field that .txt cannot carry: every arm assembled to .txt and re-imported without a chain error (KPI-16 path). Own format stays excluded until a needed field cannot be carried by .txt 1.1.0 plus `#USNOVA-` headers (plain-file-songs.md PFS-46).
3. **ADR-0013 verdict per iteration.** Iteration 1 (275 songs): mix input -0.339 [-0.357, -0.327], joint pruning 0.000 [-0.0002, 0.000]: no effect. Iteration 2 (80 songs; † eval-only on 19, ADR-0023): note-informed alignment 0.000 [0.000, 0.000], lyric-informed note formation (`=rsyl`) -0.154 [-0.166, -0.143] and with note-informed alignment -0.151, † text anchored by forced alignment +0.004 [+0.001, +0.008] and +0.007 [+0.005, +0.011], † `=rsyl` on those anchors -0.179 [-0.190, -0.140]. No arm reaches +0.03; the best is +0.007 and eval-only. **The composition strand stays stopped.** The method gain of st2-iter3 `=rsyl` (SP-K2 +0.033) does not transfer to SP-K6.S (ADR-0013 stop reason "method gains do not transfer to product KPIs"). Timebox: 2 of 2 jobs used.
4. **Redirect for the cto under SR-DP03** `[PROPOSAL]`: the evidence supports ML-A4 (reduced scoring, contour scoring SP-F5) for auto-prepared songs, with the chain as shipped. Composition, text evidence and note formation do not move SP-K6.S; the remaining error is note-level (notes outside the chart sit inside sung regions: backing voices, pitch ghosts), which only a lead/backing isolation or a better contour estimator with admitted weights could change (M4-C04, ADR-0033). ML-A3 is not indicated (text placement is not the bottleneck). The ADR-0011 trigger for ML-A8 was not assessed. Whether ML-F7 fails at note level is decided by SP-K6.R on DS-REC-I (M4-C06). This ADR does not decide SR-DP03.
5. **Resource profile.** The chain `seq-stem` in RC-SIM LC-0 (three valid scopes, uncalibrated profile): 0.56 to 0.58 x the song length wall time, memory peak 2.1 to 2.7 GiB of the 12 GiB MemoryMax, no OOM (SP-K9 F for the chain without the speech-recognition stage); the contour estimator is 59 % of the time and the separation holds the memory peak. This is input of the ML-C20 L2 gate and credits nothing by itself.

No held-out song was used (KPI-G40); no L2 credit (ML-C15, ML-C20 stay at their levels).

## Alternatives considered

| Option | Why not |
|---|---|
| Mix input (no separation) | -0.339 on every one of 275 songs; pYIN follows the accompaniment (outside share 35 %, recall 49 %). |
| Joint decision by pruning notes without an aligned syllable | 0.000; the DP places a syllable on nearly every note, so pruning removes continuation notes, not false notes (PR 1). |
| Note-informed alignment (lines against note sections) | 0.000: only 0.17 % of the notes fall in sections no line takes. |
| Lyric-informed note formation (`=rsyl`) | -0.154: notes are stretched to the next anchor (total note time +48 %), the outside share triples (7.7 → 24 %). |
| Forced alignment of the text on the stem (MMS_FA †, eval-only) | At best +0.007 on 19 songs; the aligner is CC BY-NC and could not enter the product (ADR-0023); weights for the admissible models are not admitted (ADR-0033). |
| Classic .txt as the native in-memory model | Would bind the product to the classic field set without evidence that it is needed; ADR-0015 a keeps the model decoupled. |
| Own on-disk song format | No field found that .txt cannot carry; costs a second codec (PFS-46). |

## Consequences

- OQ-08 and OQ-14 are answered and removed from docs/registers/open-questions.md; references in the roadmap, maturity-levels.md, strategic-roadmap.md, hoshin-song-processing.md, milestone-04.md, ADR-0015, plain-file-songs.md and the risk register point here. DR-AD07 and DR-AD08 in development-roadmap.md are decided by this ADR.
- M4-C06 re-checks the representation once SP-K6 on DS-REC-I exists; revisit trigger of item 2 is a needed field that .txt cannot carry. Revisit trigger of item 1: a contour estimator that works on the mix, a lead/backing model with disclosed training data (M4-C04), or a note-formation method that is shown on SP-K6.S, not on SP-K2, to reach the minimum effect.
- Experiments stay under experiments/DR-EX12-composition/ (ADR-0022); the third-party row of MMS_FA names the use (eval-only).
- Reversible: a better admitted model or method replaces item 1 by a new decision on the same rules; item 2 is changed in this ADR by the authority GOV-DR requires.
