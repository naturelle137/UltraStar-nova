---
id: scoring-rules-v1
evidence: ML-E2 (offline re-scoring)
wp: WP-M2-36 (DR-AD04, M2-C05, M2-C15)
rules: usn.scoring-rules/1 against usn.scoring-rules/0
---

# Scoring rules v1 against v0 (offline)

## 1. Decision rules (committed before v1 is scored on DS-REC-R)

Candidate: rules v1 with `timing_tolerance_s` = 0.04 (SPEC.md §Rules v1). The value follows from the calibration bound of ADR-0034 and from KPI-10 on DS-SYN (±50 ms ties the 1-beat shift on 3 of 10 songs; ±40 ms does not). No DS-REC-R data entered the choice.

Data: the stored product pitch logs of [scoring-baseline-classic](scoring-baseline-classic.md): `wp-m2-28-dev-lc1` (RC-DEV, §3.5), `wp-m2-28-sim5` (RC-SIM, §5), `wp-m2-28-take2-lc1` (take 2, §4); placed replays only; reference scoring `usn.scoring`; song data of the take. No new replay or recording.

| Rule | v1 is acceptable only if |
|---|---|
| R0 input | the offline v0 total of every stored log equals the stored product total (else the evaluation is invalid) |
| R1 KPI-10 F | on DS-SYN, 10 songs: detune and shift totals strictly decrease, silence 0 |
| R2 TL-K6.D | v1 range ≤ 2 % of max (F) for every recording, RC-DEV and RC-SIM logs |
| R3 ordering | median v1 score perfect > deviating > poor on each of the 5 songs |
| R4 discrimination | on each song, both gaps (perfect − deviating, deviating − poor) are ≥ 0.75 × the v0 gap |
| R5 timing | perfect takes, every RC-DEV replay's frames shifted late by s, loss(s) = score(0) − score(s), median over replays per recording: v1 loss(20 ms) ≤ 2 % and v1 loss(40 ms) ≤ half of v0 loss(40 ms), on every recording |

If any of R1..R5 fails at ±40 ms, ±30 ms and then ±20 ms are judged by the same rules and the first that passes is adopted; if none passes, the rules stay v0. sigma_take and rho_take are recomputed and reported; they have no threshold.
