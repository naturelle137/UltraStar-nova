---
id: vm-08-sensitivity-v2
evidence: ML-E2 (DS-DEV, RC-DEV offline); basis for VM-10
wp: WP-M4-02 (#692)
traces: VM-08, VM-10, DR-EX06, DR-M20, ADR-0034, ADR-0013, SP-K2, SP-K3, SP-K4, SP-K6.S, ML-C12, ML-C13
date: 2026-12-14
---

# VM-08 under scoring rules v1: candidate SP-K2..SP-K4 F/Q values

Aggregates only; no song text, ids or audio. This report proposes values. It sets none and edits no threshold (VM-10: cto, separate metrics.md PR before any judged ML-T2 evidence, ML-R5). Repeats [vm-08-sensitivity-v1](vm-08-sensitivity-v1.md) with `usn.vm08 run --rules 1`; grids, hop, seeds, margins and bootstrap are unchanged. Below, "report v1" is that earlier report (rules v0), "v1" without qualifier is scoring rules v1 (ADR-0034, ±40 ms per note).

## 1. ADR-0013 fields

| Field | Value |
|---|---|
| Serves | TL-P4 / BZ-10 |
| Hypothesis | the v1 tolerance loosens the timing candidates |
| Metric | SP-K2..K4 (diagnostic) |
| Decision rule | candidate = margin crossing as in report v1 |
| Timebox | 1 job |
| Fallback | keep the report v1 values, note they were derived under rules v0. **Not used:** every quantity except SP-K4 was derived |
| Outcome | hypothesis confirmed for SP-K3, no effect on SP-K2, SP-K4 not derivable (as before) |

## 2. Result

Candidate = method-KPI level where the median SP-K6.S ratio (rules v1) reaches the margin (F 0.90, Q 0.95). 95 % CI: song-level bootstrap. n = 279 songs, 5 ms hop (the hop preferred in report v1 §3.2). Difference = this report minus report v1 (5 ms).

| KPI quantity | F: rules v1 (95 % CI) | F: report v1 | F: diff | Q: rules v1 (95 % CI) | Q: report v1 | Q: diff | 20 ms hop F / Q |
|---|---|---|---|---|---|---|---|
| SP-K2 pitch match share, min | 0.898 [0.897, 0.899] | 0.898 | 0.000 | 0.948 [0.947, 0.949] | 0.948 | 0.000 | 0.898 / 0.948 |
| SP-K3 (i) median \|onset dev.\|, max | 43.5 ms [41.8, 45.3] | 36.5 | +7.1 | 32.0 ms [31.1, 33.1] | 22.1 | +9.9 | 44.9 / 32.2 |
| SP-K3 (ii) \|GAP error\|, data early | 69.1 ms [68.7, 69.9] | 25.3 | +43.9 | 64.6 ms [64.4, 64.9] | 22.6 | +42.0 | 57.1 / 52.4 |
| SP-K3 (ii), data late | 69.1 ms [68.8, 69.8] | 30.1 | +39.0 | 64.6 ms [64.4, 64.9] | 27.5 | +37.0 | 74.8 / 67.4 |
| SP-K4 syllable share | not derivable | not derivable | | not derivable | not derivable | | |

| ID | Finding | Marker |
|---|---|---|
| V8b-1 | SP-K2 does not move: the tolerance is timing only and pitch errors (+3 semitones) cost the same ticks. The candidates are stable over hop, seeds 2 and 3 (0.898 / 0.948 to 0.949) and strata (F 0.893 to 0.901, Q 0.944 to 0.950, n ≥ 10). | `[DERIVED]` |
| V8b-2 | The timing candidates loosen strongly. A global offset up to 40 ms is absorbed (ratio 1.000 at every level to 60 ms, §4), so the crossing sits where the remaining lateness passes about half a beat: median beat 54 ms (report v1 V8-3). Late and early now agree (69.1 / 69.1 ms F; 64.6 / 64.6 ms Q); the sign asymmetry of report v1 at 5 ms (5 ms) is gone; at 20 ms hop it remains (early 57.1, late 74.8 ms F), the hop bias of report v1 §3.2. | `[DERIVED]` |
| V8b-3 | The offset crossing is a cliff, not a slope: the ratio is 1.000 at 60 ms and 0.78 at 80 ms (F), 0.77 / 0.78 at 100 ms. The interpolated 69 / 65 ms lie inside one grid step of 20 ms and carry that resolution. The bootstrap CI (±1 ms) measures song sampling only, not the grid. A finer grid between 60 and 80 ms was not run. | `[DERIVED]`; grid effect `[HYPOTHESIS]` |
| V8b-4 | Jitter (i): F 43.5 ms, Q 32.0 ms, +7 / +10 ms over report v1. Seeds 2 and 3 give 43.5 to 43.8 / 31.9 to 32.2 ms. 18 of 279 songs never fall below the F margin at sigma 300 ms (jitter is clamped, report v1 §3.3). | `[DERIVED]` |
| V8b-5 | Non-additivity (V8-1) holds under rules v1. Joint injection of pitch, late offset and jitter, each at its rules-v1 single-error candidate level (F: 10.2 % notes, 69.1 ms, sigma 108.7 ms; Q: 5.2 %, 64.6 ms, sigma 58.0 ms): median ratio 0.753 [0.744, 0.764] at F levels and 0.881 [0.875, 0.886] at Q levels (report v1: 0.751 / 0.867); p10 0.669 / 0.789. Meeting every candidate only just can miss the SP-K6.S margin by about 0.15 (F) / 0.07 (Q). | `[DERIVED]` |
| V8b-6 | SP-K4 is not derivable: rules v1 read no lyric text either; the median ratio is 1.000 at every shift level while the syllable share falls from 1.000 to 0.000 (all 279 songs). The AC-T1 row 4 fallback of report v1 (V8-R2) stays. | `[DERIVED]` |
| V8b-7 | Strata (5 ms, n ≥ 10 without `other`, point values): SP-K3 (i) F 37.4 (rap) to 50.0 ms (decade 1970), Q 27.5 to 35.1 ms; (ii) early F 64.5 (tempo t3) to 70.4 ms (decade 1990), Q 56.4 to 64.9 ms; late F 67.5 to 71.3 ms, Q 63.7 to 65.6 ms. The spread in (ii) is smaller than in report v1 (21 to 29 ms) because the tolerance dominates over tempo. | `[DERIVED]` |
| V8b-8 | Limit: the performance is a perfect DS-SYN singer. A real singer uses part of the ±40 ms, so the timing candidates are a ceiling for data error, not a budget on top of singer error. SP-K6.R is not covered. | limit |

## 3. Which metrics.md values would change

Proposal to the cto; no threshold is edited here (VM-10). Rounding as in report v1 (nearest ms).

| metrics.md value | Now (report v1, rules v0) | Proposed (rules v1, 5 ms) | Marker |
|---|---|---|---|
| SP-K2 F / Q | ≥ 0.90 / ≥ 0.95 | unchanged | `[PROPOSAL]` |
| SP-K3 F | median (i) ≤ 36 ms and (ii) ≤ 25 ms | (i) ≤ 44 ms, (ii) ≤ 69 ms (both signs) | `[PROPOSAL]` |
| SP-K3 Q | median (i) ≤ 22 ms and (ii) ≤ 23 ms | (i) ≤ 32 ms, (ii) ≤ 65 ms (both signs) | `[PROPOSAL]` |
| SP-K4 F / Q | provisional H values | unchanged, cto-confirmed (V8b-6) | `[PROPOSAL]` |

| ID | Recommendation to the cto | Marker |
|---|---|---|
| V8b-R1 | Take the SP-K3 values only with V8b-3 in view: (ii) 69 / 65 ms is a cliff position at 20 ms grid resolution, so a conservative choice is the last grid level at ratio 1.000 (60 ms) for F and Q. Both are listed; the decision is the cto's. | `[PROPOSAL]` |
| V8b-R2 | The loosened SP-K3 limits sit above the 50 ms onset tolerance of SP-K3 (iii) and TL-K3.S Q; SP-K3 (ii) alone no longer guards onset accuracy. Keep (i) as the tighter check and the end-to-end SP-K6.S as binding product check (V8b-5; metrics.md VM-10 note). | `[PROPOSAL]` |
| V8b-R3 | metrics.md VM-10 note "revisit when scoring rules v1 land" is discharged by this report once the cto decides; the closing text is the cto's PR. SP-K3 #425 (under-read of large offsets, report v1 §6) is unaffected. | `[PROPOSAL]` |

## 4. Curves (median SP-K6.S ratio, rules v1, 5 ms hop)

Full curves with CI and p10 in the [JSON](vm-08-sensitivity-v2.json). Medians (x = measured KPI mean):

| Injected | x (ms) | median |
|---|---|---|
| jitter sigma 20 / 40 / 60 / 100 / 200 / 300 ms | 13.4 / 24.8 / 32.7 / 42.3 / 54.1 / 59.6 | 0.998 / 0.974 / 0.948 / 0.906 / 0.846 / 0.813 |
| offset (either sign) 0 to 60 ms | 0 to 60 | 1.000 at every level |
| offset early 80 / 100 / 150 / 200 ms | 80 / 100 / 150 / 200 | 0.781 / 0.767 / 0.588 / 0.515 |
| offset late 80 / 100 / 150 / 200 ms | 80 / 100 / 150 / 200 | 0.780 / 0.778 / 0.607 / 0.528 |

Pitch curve equals report v1 §4.1 (e.g. 10 % of notes: x 0.900, median 0.902).

Song-share view (each song against its own ratio; report v1 §4.6 form, 5 ms): F / Q tolerated level: pitch 9.0 / 3.7 % of notes; jitter sigma 79.8 / 43.5 ms (18 songs never below the F margin); offset early 59.0 / 53.2 ms; offset late 66.9 / 62.8 ms.

## 5. Method, stamps, recomputation

Method as report v1 §2 except: scoring `usn.scoring-rules/1` for clean and degraded data (ratio = score(degraded) / score(clean), both under v1); the joint levels are the rules-v1 single-error candidate levels. DS-DEV of `split/v2`, all 279 songs scored, `.txt` hash checked against the frozen manifest; DS-HO never read (KPI-G40, M1-R5); corpus through the read-only wrapper; nothing of the corpus copied.

| Stamp | Value |
|---|---|
| metrics.md / KPI blocks | see JSON `stamps` (SP-K2 v1, SP-K3 v1, SP-K4 v1, SP-K6 v1 at metrics.md 0.9) |
| Split / gate list / manifest | `split-v2` / `gate-c-v1` / manifest sha256 in the JSON |
| RC / LC | RC-DEV, offline / n/a (pure computation, no performance KPI) |
| Code commit | `606277a` plus the `--rules` switch of this PR |
| Methods / models | `usn.scoring-rules/1`, `usn.degrade/0-prototype synthetic`; no models |
| Runs | `job9292-vm08-dev-5ms-r1` ([JSON](vm-08-sensitivity-v2.json)), `job9292-vm08-dev-20ms-r1` ([JSON](vm-08-sensitivity-v2-hop20ms.json)), under `$USN_WORK_DIR/runs/` |

Recompute (GOV-RV2): `with-corpus uv run --project tools python -m usn.vm08 recompute docs/evidence/reports/vm-08-sensitivity-v2.json` (same for `-hop20ms`); both byte-identical on 2026-12-14. Report v1 (default `--rules 0`) still recomputes byte-identical with the changed code. Rerun: `python -m usn.vm08 run --rules 1 …` (tools/README.md); about 22 min (20 ms, 14 processes) and 1 to 2 h (5 ms, 8 processes) on a shared host.
