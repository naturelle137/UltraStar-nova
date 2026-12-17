---
id: sp-k6r-pilot
evidence: ML-E2, ML-E3 (pilot, harness proof; not credited) — SP-K6.R runner on the recorded DS-REC-I takes
wp: WP-M4-10 (DR-M20, M4-C06 pilot part; issue #775)
traces: SP-K6, SP-K6.R, VM-07, VM-09, ML-C15, ML-C3, AC-P3 row 2 (harness), OQ-16, DR-N31, ADR-0040, ADR-0034, ADR-0039, KPI-G40, KPI-G41, DS-REC-I, R-13, R-35
kpis: SP-K6 version 2 (metrics.md 0.17; stamps in the JSON)
tool: `usn.k6r` (`usn-eval run --candidate usn.k6r`, then `usn-k6r --aggregate`); tests `tools/tests/test_k6r.py`
host: dev PC, host execution, CPU only; RC-DEV, no timing or resource claim
stamps: split v2 (manifest sha256 2e906d39…); gate list gate-c-v1; RC-DEV; Spleeter ONNX (usn_prep.worker); scoring rules v1 (`usn.scoring-rules/1`); ledger entry HO-0002 (run `k6r-pilot-v2`, method `k6r@2`); product commit 734b8afb
data: DS-REC-I takes of singer S1 (consent S1, scope local evaluation only); 3 songs, all DS-HO (KPI-G40); song ids as first 8 hex digits only
---

# SP-K6 pilot on the recorded DS-REC-I takes (WP-M4-10)

Aggregates only: [sp-k6r-pilot.json](sp-k6r-pilot.json) (no title, path, lyrics or audio; per-take rows and generated song files stay under `$USN_WORK_DIR`, ADR-0021). **No verdict.** n = 6 performances of one singer on 3 songs, below the n >= 40 of SP-K6 (metrics.md SP-K6 tolerance): F and Q of SP-K6.R are not judged, ADR-0040 is neither confirmed nor reverted, no L2 credit (ML-C15 L2, ML-C3 L2:auto), no threshold, chain or scoring parameter was changed on these figures.

## 1. What ran

| Step | Result |
|---|---|
| Bleed precondition (#757) | `usn-dsreci rejudge` with the specific check (#780) cleared every flag: 0 of 6 takes excluded (count 0, no reason). Takes are never deleted. |
| Runner | Committed with tests on synthetic takes (#781) before the first real take was scored; extended here by the `usn-eval` candidate `k6r@2` and the persisted-contour reader. |
| Ledger | HO-0001 (`k6r@1`) was written before the auto side ran, then **consumed by an aborted run**: the false-positive step crashed on the first song on the persisted contour format (a list row, not a dict; the synthetic tests had no contour file). No score or figure was produced or read. The fix and a test with the real format were committed, HO-0002 (`k6r@2`) logged before the rerun, and the rerun produced every figure below. |
| Auto data | Product chain with the known-lyrics condition (arm `gated` of `usn_prep.chaingen`: lead gate, clean-up, pairing with the reference text, contour as the worker persists it), from the original audio of the 3 songs. |
| Scoring | Take time to song time (`song_start_s`), `usn.scoring` rules v1; classic chart, auto data in contour mode (as shipped, ADR-0040) and in notes mode. delta = auto − classic in % of max. |

## 2. Figures (n = 6 takes, 3 songs, one singer)

| Measure | Contour mode (shipped) | Notes mode |
|---|---|---|
| Classic score, range over takes | 10.3 .. 24.9 % of max | same |
| delta, bias (95 % bootstrap CI) | +0.16 (−1.43, +1.56) | −0.33 (−1.76, +0.88) |
| SD(delta) | 1.96 | 1.90 |
| rho (auto vs classic, per take) | 0.60 | 0.60 |
| delta per take | +2.80, +0.52, +0.29, −3.30, +0.27, +0.37 | +1.76, +0.84, +0.07, −3.82, −0.38, −0.45 |

sigma_take / rho_take (classic side, VM-09): pooled over the 3 take pairs sigma_take = 4.04 (% of max), rho_take = 0.50; per song n = 1 pair, so no per-song value exists. n = 3 pairs is far below the KPI-13 minimum; the values are an order of magnitude only.

False positives next to recall (mean over takes): generated note time outside the sung regions of the take 17.2 %; voiced contour frames outside 17.3 %; the take's unsung pauses (>= `chainscore.GAP_S`) covered by generated notes 5.0 % (4.1 % for pauses between sung parts). The sung regions come from the take, so a pause in which the singer was silent counts even when the original has a voice there: the shares overstate false positives on sections the singer skipped.

## 3. What the figures allow

- The harness works end to end on the real takes: takes in, bleed verdicts, classic and auto scores in both modes, deltas, sigma_take / rho_take, `sp_k6_r`, false positives, ledger use through `usn-eval run`.
- Order of magnitude: the spread of delta (SD about 2 % of max, bias within about ±0.3) is about half of the pooled sigma_take (about 4 % of max). With n = 6 this is a reading of the scale, not a comparison against F or Q.
- Which take drives it: the second take of song 05f593d2 has delta −3.3 (contour) and −3.8 (notes), its classic score is the one that is higher than the auto score by that margin; four of the other five takes lie within ±1, one (019e8ad7, take 1) at +2.8 / +1.8. Notes and contour mode differ by at most about 1 % of max on every take.
- Observation to check before the full run, not a finding: the classic scores of all six takes are low (10..25 % of max). Delta is therefore measured near the floor of the scale, where a mode difference has little room to show. The cause (singer's pitch accuracy, octave handling under rules v1, uncompensated microphone-to-song delay) was not examined and nothing was tuned; the full run should read the take-to-song offset first.

## 4. What the full run needs

- Takes still missing per M4-C06 / M4-S2: 34 of the 40 normal takes, the 4 poor takes, a second singer (OB-04.1, owner work).
- Ledger: HO-0001 and HO-0002 are the two SP-K6 runs per strand and milestone that KPI-G41 allows for F3/M4. The full M4-C06 run and the M4-C09 held-out run together need a third entry, which needs a cto note and reviewer approval (`usn-eval ledger add --approval`), or have to be the same run. HO-0001 was spent by a harness crash, not by a measurement.
- Per-song rows of ADR-0040 item 3 (confirm-or-revert) wait for n >= 40.
