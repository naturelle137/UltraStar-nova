---
id: ADR-0034
title: "Scoring rules v1 (DR-AD04): rules v0 plus a per-note timing tolerance of ±40 ms; contour mode for songs prepared from plain audio"
status: accepted
date: 2026-12-08
authority: agent
reversibility: medium
traces: [DR-AD04, DR-SUB03, DR-N23, DR-EX06, DR-IF08, ML-C3, ML-C15, ML-A4, ML-F5, VM-09, TL-K6, KPI-10, OA-09, M2-C05, M2-C15, R-35, SP-F5, DR-M21, WP-M4-06, RDY-10, ADR-0015, ADR-0040]
---

## Context

DR-AD04 (cto) asks for tolerances, reduced mode and versioning. Measured input: [scoring-baseline-classic](../evidence/reports/scoring-baseline-classic.md) §7 and §8.5.

- Rules v0 pass TL-K6.D F (max range 0.63 % RC-DEV, 0.53 % RC-SIM) and KPI-10 F.
- Rules v0 lose about 3..5 % of max per 10 ms of late input. Their only slack is the tick centre (half a beat, tempo-dependent).
- DS-REC-R anchors: sigma_take 2.21 % of max (CI 1.59..2.36), rho_take 0.979 (synthetic voice, R-35).
- Residual calibration error is **not measured**: the product has no calibration screen yet (ML-C18) and AT-03 is absent (OQ-18). The tooling estimator (`usn.latcal`, prototype) accepts a tap series with SD up to 40 ms and at least 8 used taps. With normal scatter the standard error of its median is then at most 1.253 × 40 / √8 = 17.7 ms, 95 % within ±35 ms `[HYPOTHESIS]`.

## Decision

Adopt rules v1 (`usn.scoring-rules/1`, version `1`): rules v0 with one change. The hits of a note are the maximum, over one common offset for all its ticks from −40 to +40 ms in 10 ms steps, of the ticks hit at the shifted times. Normative text: [SPEC.md](../../tests/conformance/scoring/SPEC.md) §Rules v1; reference: `usn.scoring` (`--rules 1`). Evaluation with decision rules committed first: [scoring-rules-v1](../evidence/reports/scoring-rules-v1.md) (R0..R5 pass).

| Item | Rules v1 |
|---|---|
| Timing tolerance | `timing_tolerance_s` 0.04, `timing_step_s` 0.01, symmetric, per note. 40 ms = the ±35 ms calibration bound rounded up to the 10 ms frame grid; below the 50 ms of TL-K3.S Q (p95); the largest 10 ms step that keeps KPI-10 strict on DS-SYN. It does not replace latency calibration. |
| Pitch tolerance | 1.0 semitone, octave-folded, unchanged: no measurement here argues for another value. No difficulty levels. |
| Other parameters, weights, line bonus | unchanged from v0 |
| `:auto` songs: contour mode | A song the product prepared from plain audio (a store entry of the preparation worker with its persisted contour) is scored in **contour mode**; any other song, classic or a `.txt` in a song folder, in notes mode, its rules-v1 results unchanged. The mode follows the origin of the song, never a user setting. Everything of rules v1 holds (ticks, octave-folded 1.0 semitone, ±40 ms per note, weights, totals); only the target of a pitched tick changes: the reference pitch of the persisted contour of the lead-gated vocal stem at the tick centre (`usn.contour-ref/0`, SPEC.md §Contour mode) instead of the note pitch. Ticks without a voiced reference leave earned and maximum and are reported (`contour.unvoiced_reference_ticks`). Ticks in a `segments[]` interval and notes with confidence < 0.5 stay excluded from earned and maximum points and reported (DR-IF08), decided on the unshifted tick centres. |
| Reduced-mode flag and label | The readiness verdict of such a song is `playable-reduced` with flag `SCORING_CONTOUR` (RDY-10). The song list says it in the row ("scored by contour (reduced)"), the result screen in a label with the comparability statement (result carries `mode` `contour`); texts in the catalogue, German and English. |
| Version stamp (DR-IF08) | every result carries `rules {id, version}` and all `params`; a contour-mode result also `mode` `contour`; every highscore entry carries `rule_version`, `1-contour` for the contour mode of rules v1 |
| Highscore comparability | rankings and personal bests only within one `(song_hash, rule_version)`; a contour score (`1-contour`) is never ranked against a note score (`1`), and the result screen says so. Version `0` entries stay stored, are never converted or ranked against version `1` (no pitch track is stored, so they cannot be re-scored). |
| When the version changes | any change of hit logic, parameter, weight or point formula. Also a change of live pitch method or frame time stamping that moves a DS-REC-R family median by more than 2 % of max. |
| Live display | a note's result is final when the pitch track reaches note end + 40 ms |

### AT-02 loopback reading of TL-K6.D: confirmed

The replay of scoring-baseline-classic §3.4 (the product plays the take as song audio and records the monitor of its own output sink) is AT-02, and the TL-K6.D F pass stands. Reason: AT-02 asks for deterministic digital input through a PipeWire virtual source into the product microphone; the sink monitor is such a source, and capture, live pitch, timing and scoring are all the product's own. TL-K6 asks for the spread of one fixed performance; a separately started player changes where the performance sits on the song clock from run to run, which is a different input, not product noise. Limits: the path does not exercise the start of an independent source; replays with a displaced take are excluded by rule (none in the judged runs); the 48 ms latency argument is a property of that host and build. TL-K6.L (AT-03) stays open (OQ-18). No metrics.md definition changes.

## Golden vectors

`tests/conformance/scoring/cases-v1/<id>/{song.json, pitch-track.json, expected-score.json}`, generated by `usn-conformance seed-scoring --rules 1`. An implementation passes iff `usn-conformance scoring --rules 1 --impl "<cmd>"` is green. Inputs: SPEC.md §Golden vectors. Expected totals (max 10000):

| Total | Cases |
|---|---|
| 10000 | `perfect`, `octave-up`, `octave-down`, `confidence-at-threshold`, `freestyle-sung-off-pitch`, `rap-voiced`, `late-40`, `early-40` |
| 9774 | `jitter-40` |
| 8170 | `detune-30` |
| 7726 | `shift-1`, `late-80`, `late-100` |
| 5643 | `flagged-segment` |
| 5492 | `golden-missed` |
| 5451 | `shift-2`, `clipped-60` |
| 4508 | `normal-missed` |
| 3866 | `coarse-frames` |
| 2761 | `detune-60` |
| 2500 | `rap-silent` |
| 1366 | `shift-4` |
| 0 | `silence`, `low-confidence`, `detune-100`, `all-freestyle` |

## KPI-10 monotonicity

- **Silence:** no voiced frame is a hit at any offset, so the total is 0.
- **Bounds:** offset 0 is among the candidates, so v1 ≥ v0 on equal input; the maximum is unchanged.
- **Detune** (300 cents on nested note sets): a detuned note's own frames miss at every offset. It can still collect ticks only from up to 40 ms of a neighbouring note whose pitch lies within the tolerance.
- **Shift** by Δ late: Δ ≤ 40 ms is absorbed (a tie that the tolerance implies, KPI-10 tie rule). For Δ > 40 ms at least Δ − 40 ms of lateness remains; a note then loses ticks once that remainder passes its first tick centre (half a beat). So a 1-beat shift can tie where one beat is at most about 80 ms.
- Strict decrease is not provable for any note sequence (repeated pitches; also true of v0). It is checked: 10 of 10 DS-SYN songs strictly monotone, silence 0, including the 62.5 ms beat songs (`tools/tests/test_scoring.py`).

## Alternatives considered

| Option | Why not |
|---|---|
| Keep v0, rely on calibration | a residual within the calibration bound still costs more than TL-K6 F allows between two runs (3..5 % per 10 ms) |
| Per-tick window (any matching frame within ±40 ms) | widens every sung note by 80 ms: singing short is rewarded (golden case `clipped-60`) |
| One offset for the whole song | matches a constant calibration error only, not onset scatter (`jitter-40`); the running score and per-note results would change retroactively |
| ±50 ms | ties the 1-beat shift on 3 of 10 DS-SYN songs |
| ±20 or ±30 ms | below the calibration bound; not evaluated on DS-REC-R because ±40 ms passed (decision rules) |
| Tolerance proportional to the beat | smallest where v0 already has the least slack (fast songs); device latency does not scale with tempo |
| Wider pitch tolerance, difficulty levels, onset or contour scoring | no measured need; new scoring methods are out of scope (SR-Z8) |

## Consequences

- Scores rise: DS-REC-R medians perfect 99.4..100 % (v0 93.9..96.3), deviating 62.9..73.0 (48.0..66.1), poor 14.6..17.7 (9.4..13.7). Families stay ordered; the perfect − deviating gap shrinks to 0.77..0.88 of v0. Perfect synthetic takes sit at the ceiling.
- **OA-09 (perceived fairness) is a CEO gate item at ML-P2. It is not claimed**: no human has sung against or judged v1.
- The product implements v1 (WP-M2-37, #526): `usn-scoring` v1 is the default and passes `cases-v1/`; rule version `1` in the result, `highscores` and `loop` (`known_rules` includes `0` and `1`); KPI-10 and totals on the product binary: [scoring-rules-v1](../evidence/reports/scoring-rules-v1.md) §9.
- **TL-K6.D must be re-measured with v1 on the product** before the ML-P1 exit pack (M2-C09) cites it: the offline re-scoring here is no product measurement. It does not block the WP-M2-37 merge.
- metrics.md is unchanged. Its note to revisit the SP-K2..K4 values (derived by VM-08 with rules v0) is now triggered (cto, before ML-T2 evidence is judged).
- Contour mode (WP-M4-06, #722): reference `usn.scoring --mode contour`, product `usn-scoring` and the song scorer; golden vectors `tests/conformance/scoring/cases-contour/` (20 cases), KPI-10 in contour mode on the 10 DS-SYN songs (strictly monotone, silence 0). SP-K6.S:c, the perfect performance of the hand-made chart scored against the generated contour on the DS-DEV songs, is the baseline of the TL-K1 oracle (a): [scoring-contour-mode](../evidence/reports/scoring-contour-mode.md). No L2/L3 credit: ML-A4 and ML-C3 L3:auto stay with M4-C08 (ADR-0040).
- Revisit when: OA-09 or DS-REC-I takes show unfair or too lenient scores; the calibration screen measures a residual outside ±35 ms (TL-K3.S); the contour of a prepared song proves a worse target than the notes on DS-REC-I takes (SP-K6.R).
