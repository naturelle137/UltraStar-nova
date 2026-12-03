---
id: harness-self-consistency-v1
evidence: ML-E2 (harness self-consistency, AC-T1 row 1), ML-E1 (ML-C23 L1)
wp: WP-M1-22
traces: DR-N06, ML-C23 L1, ML-C23 L2, KPI-12, AC-T1 row 1, ADR-0012, ADR-0020, R-07, ML-D29, SR-SY-T1
date: 2026-12-03
---

# Harness self-consistency v1

Lyric-free: counts and pass shares only. Machine-readable report: [harness-self-consistency-v1.json](harness-self-consistency-v1.json). No threshold-bearing method is judged here; the "method under test" is the ground truth itself, unchanged or perturbed by a known amount.

## 1. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / KPI blocks | 0.6; SP-K1..SP-K4 block version 1 |
| Split / gate list | `split/v1` (procedure `split/1`, seed 20261203); `gate-c/v1` |
| DS-CUR | `cur/v1` (procedure `screen/1`, `screen-v1.toml`; reference screen `refscreen-v2` applied) |
| Manifest sha256 | `69c49262b8a0cfd43a66e3a31d70c45a6186a8587ec18666c1f032d9b1ae6259` (full manifest) |
| RC / LC | RC-DEV (no RC-SIM, per WP-M1-22); calibration n/a; LC n/a |
| Product commit | `26e98bd` (harness code of the runs; no product binary used) |
| Methods / models | `harness-self-consistency@1` (`usn.selfcheck`) / none; host `ffmpeg` 9.0.2 decodes SP-K1 excerpts to memory |
| Seeds | split 20261203; runs and bootstrap 20261203 |
| Runs (`$USN_WORK_DIR/runs/`) | `wp-m1-22-selfcheck-v1-sp-k1`, `wp-m1-22-selfcheck-v1-sp-k2`, `wp-m1-22-selfcheck-v1-sp-k3`, `wp-m1-22-selfcheck-v1-sp-k4`, `wp-m1-22-roundtrip-v1` |

## 2. Frozen baseline

| Item | Value | sha256 (pinned in `tools/tests/test_evidence_baseline.py`) |
|---|---|---|
| [cur-v1](../splits/cur-v1.json) | 374 of 525 songs kept; 151 excluded; 0 unreadable; 0 duplicates | `ed5c7d0f0262c600767eaa46ea36e8815e3f40e4f3f81ea9b860a366eb8f18fc` |
| [split-v1](../splits/split-v1.json) | DS-HO 112, DS-DEV 262; strata language × decade × tempo × solo/duet | `98affc5f32c94d52e8a27fb198e75d40e3d64a139bd064ee4ae9bc9914822bb4` |
| [held-out ledger](../ledger/held-out.jsonl) | present, no entries | — |

M1-R5: DS-HO songs were read only by manifest, reference screen, structural screening and split creation. Every run below is on DS-DEV; `usn.selfcheck` refuses DS-HO.

## 3. KPI-12 suite

| KPI-12 element (metrics.md §6.4) | Carrier | Result |
|---|---|---|
| Known-answer tests of every metric implementation | `tools/tests/test_metrics.py`, `test_scoring.py`, `test_sepmetrics.py`, `test_contourscore.py` | green in `scripts/check.sh` |
| `.txt` → annotation → `.txt` lossless on DS-FIX | `tools/tests/test_gt.py` | green |
| Split frozen and hashed | `tools/tests/test_evidence_baseline.py` (hash pins; split re-derived from the committed redacted manifest; DS-DEV ∪ DS-HO = DS-CUR, disjoint) | green |
| Held-out ledger present | same file | green |
| Residual-bias template filled | §6; KPI entries of the JSON report | filled |

CI result on the final head: PR checks (ML-E5).

## 4. Round trip on a corpus sample (all of DS-DEV)

| Check (`usn.gt.roundtrip`) | Songs passing |
|---|---|
| model equal after annotation | 262 / 262 |
| written `.txt` stable | 262 / 262 |
| re-parse equal | 262 / 262 |

Sample annotations (ML-C23 L1): 262 songs, 267 voices, 109,079 notes derived without a fatal error. Every one carries `RC-GT-DURATION-UNKNOWN` because `usn.gt` measures WAV only (audio: mp3 134, flac 126, m4a 2); the notes-within-audio check for these songs rests on the manifest durations used by `screen/1`. Issue [#370](https://github.com/naturelle137/UltraStar-nova/issues/370).

## 5. Metric sanity on DS-DEV

Per song the value is 1 only if every invariant holds in every voice with pitched notes (SP-K1: first such voice). Shares, n, Wilson 95 % CI and strata are in the JSON report.

| KPI | Invariants checked against the song's own ground truth | n | Share passing (95 % CI) |
|---|---|---|---|
| SP-K1 (a) VLI | 20 s excerpt of the real mix from the first pitched note, mono at the decoder rate: accompaniment = mix → 0 dB; = 0.5 × mix → −6.02 dB (±0.01); = silence → below −20 dB | 262 | 1.000 (0.986–1.000) |
| SP-K2 | identity → match 1, exact 1, octave error 0; +12 semitones → match 1, exact 0, octave error 1; +3 → match 0, transposition 3 | 262 | 1.000 (0.986–1.000) |
| SP-K3 | identity → onset deviation 0, GAP error 0, F 1, tempo error 0; +10 ms and BPM × 1.01 → 10 ms, 10 ms, F 1, 0.01; +100 ms → F < 1 | 262 | 1.000 (0.986–1.000) |
| SP-K4 | shift 0 / 0.2 s → syllables and lines 1; 0.4 s → syllables 0, lines 1; 1 s → 0, 0; nothing placed → 0, 0 | 262 | 1.000 (0.986–1.000) |

Limit: these show that the metric code, annotation derivation and run/report path return the expected values on real corpus data. They say nothing about the accuracy of any method, and not that the community `.txt` timing or pitch matches the audio. SP-K5..SP-K7 and TL-K3/TL-K4 are covered by known-answer tests only (no corpus method yet uses them at ML-T1).

## 6. Residual bias (R-07), filled

The `residual_bias_note_template` frozen in `cur-v1` wrongly says that no audio-based check ran and that non-WAV songs skip the duration checks ([#369](https://github.com/naturelle137/UltraStar-nova/issues/369)). The note that applies:

| Aspect | Observation |
|---|---|
| Exclusions by code (a song can carry several) | `RC-SCR-REF-UNKNOWN` 120, `-REF-FLAGGED` 3, `-GAP-IMPLAUSIBLE` 20, `-PITCH-RANGE` 13, `-PARSE-FATAL` 2, `-DURATION-LONGER` 1 |
| Dominant effect | the audio-based reference screen: songs whose mix the vocal-chroma screen cannot read are absent from DS-CUR (selection towards mixes with an audible melody) |
| Structural-only exclusions | 26 songs (16 GAP > 60 s or < 0, 10 pitch ceiling); likely includes well-formed songs with long intros or a high-octave notation ([#371](https://github.com/naturelle137/UltraStar-nova/issues/371)) |
| Kept share, all songs | 374 / 525 = 71 % |
| Under-represented (kept / all) | decade 1960s 9/14, 1970s 38/61, 1980s 73/114; tempo class t2 144/213, versus t1 136/178; duration ≥ 330 s class (d3) 12/26; genre tag "rock" 24/38, "new wave" 0/6, "rap" 2/5; romanian 0/2, french 1/3 |
| Over-represented | decade 2010s 92/114, 2020s 22/26; German 73/97 versus English 288/407 |
| Not stratified | genre, vocal style (rap share), voice register ([#371](https://github.com/naturelle137/UltraStar-nova/issues/371)) |
| DS-HO vs DS-DEV | English 87/112 vs 201/262; German 21/112 vs 52/262; duets 1 vs 5; genre tag absent 44/112 vs 95/262 |
| Small strata | duets (6) and every language except English and German are too few to judge |
| Remaining ground-truth risk | community timing and pitch errors that pass the screens; GAP errors under 1 s are not resolvable by the reference screen |
| Gate list overlap | of the 30 `gate-c/v1` songs 23 are in DS-DEV, 5 in DS-HO, 2 outside DS-CUR. Work on gate-list songs must not tune anything on the 5 DS-HO ones (KPI-G40) |
| Representativeness | corpus bias per KPI-G17 applies |

## 7. ML-C23 credit proposal (GOV-V1)

| Level | Requirement (maturity-levels.md §5, §2) | Evidence |
|---|---|---|
| L1 | `.txt` + audio → reference annotations for sample songs; metric code runs | §4, §5 (ML-E1 run records; ML-E2) |
| L2 | curated subset with frozen dev/held-out split; metrics for the KPIs in use validated for self-consistency; residual bias recorded | §2, §3, §5, §6 (ML-E2); decision record ADR-0012 (procedure) and ADR-0020 (tooling), FFmpeg admission in [third-party.md](../../legal/third-party.md) (ML-E7) |
| ML-D29 | ML-F4 evidence first | [ml-f4-coverage-v1](ml-f4-coverage-v1.md) |

## 8. Recompute (GOV-RV2)

Needs the run directories above and the corpus wrapper of the host.

```
uv run --project tools usn-report recompute docs/evidence/reports/harness-self-consistency-v1.json
uv run --project tools usn-report check docs/evidence/reports/harness-self-consistency-v1.json
# from scratch (new run ids):
uv run --project tools python -m usn.selfcheck roundtrip --split-version v1 --run-id ID
uv run --project tools usn-eval run --kpi SP-K1 --split dev --split-version v1 --candidate usn.selfcheck --form share --seed 20261203 --run-id ID   # likewise SP-K2..SP-K4
```

The round-trip rows are `$USN_WORK_DIR/runs/wp-m1-22-roundtrip-v1/results.jsonl` (id and three booleans).
