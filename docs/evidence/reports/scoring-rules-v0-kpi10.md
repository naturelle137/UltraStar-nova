---
id: scoring-rules-v0-kpi10
evidence: ML-E1 + ML-E2 (first values, no threshold)
wp: WP-M1-38
rules: usn.scoring-rules/0 (rule version 0)
---

# Scoring rules v0: demo and KPI-10 F check

Spec and golden vectors: `tests/conformance/scoring/` (SPEC.md). Reference: `usn.scoring`. Input: DS-SYN families (fixtures.synth truth rendered to 20 ms pitch tracks), 10 synthetic songs from the DS-FIX generator (seed 1; normal, golden, freestyle notes). No corpus, no lyrics, no audio. Dev PC, unconstrained (ML-E2, no RC-SIM: pure computation, no measured KPI).

## ML-E1 demo (reproducible)
```
uv run --project tools usn-conformance seed-scoring        # rewrite vectors (no diff expected)
uv run --project tools usn-conformance scoring --impl "uv run --project tools usn-score"   # 20 golden vectors, ok
uv run --project tools usn-conformance kpi10               # KPI-10 F check, JSON report with rule version
uv run --project tools usn-score batch --song S.json --perf P.json   # one score
```

## ML-E2 first values: total points (max 10000), 10 songs

| Family | Level | min | median | max |
|---|---|---|---|---|
| perfect | - | 10000 | 10000 | 10000 |
| detune (% of pitched notes +300 cents) | 30 | 4715 | 6272.5 | 8009 |
| detune | 60 | 2133 | 3518.5 | 4904 |
| detune | 100 | 0 | 0 | 0 |
| shift (beats late) | 1 | 6852 | 7554 | 7999 |
| shift | 2 | 3704 | 5260 | 5997 |
| shift | 4 | 562 | 2155.5 | 2659 |
| silence | - | 0 | 0 | 0 |

## KPI-10 F check
Result: pass. All 10 songs: detune (0/30/60/100 %) and shift (0/1/2/4 beats) strictly decrease; silence 0 ≤ 100 points (1 %). No ties occurred, so no tolerance-implied equality is documented. F value "100 % of families monotone on every song" met. Q parts (DS-REC-I pairs, OA-09) are not part of this report.

Limits: synthetic tracks come from truth, not from a pitch tracker (input pitch error not included, ML-D07); vibrato is not modelled in the tracks; the tolerance and weights are `[PROPOSAL]` values (SPEC.md).

## Credit proposal (GOV-V2)
ML-C3 L1:classic: evidence = this report + `tools/tests/test_scoring.py` (golden vectors, KPI-10 F). The level cell in maturity-levels.md §4 is not edited here: ML-D06 needs ML-C2 L1 and ML-C5 L1 first, so the credit lands with M1-X3 (WP-M1-57) once those hold.
