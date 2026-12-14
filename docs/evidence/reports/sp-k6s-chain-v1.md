---
id: sp-k6s-chain-v1
evidence: ML-E2 (RC-DEV offline, DS-DEV) — end-to-end SP-K6.S of the preparation chain under scoring rules v1
wp: WP-M4-04 (DR-M20; issue #694)
traces: SP-K6.S, SP-K2, SP-K3, VM-08, TL-K1 oracle (theta_a), AC-P3 row 2 (synthetic part), ML-C15, ML-C12, ML-C3, ADR-0034, ADR-0035, ADR-0013, KPI-G08, KPI-G40, KPI-G42
kpis: SP-K6 version 1, SP-K2 version 3, SP-K3 version 3 (metrics.md 0.15; stamps in the JSON)
tool: `usn_prep.chaingen` (chain, per song) + `usn.chainscore` (scoring, aggregation); tests `tools/tests/test_chainscore.py`
host: dev PC, host execution, CPU only, 2 threads per song, 8 songs per batch under the RC-SIM host lock; no timing or resource claim
stamps: split v2 (manifest sha256 2e906d39…); gate list gate-c-v1; RC-DEV; Spleeter ONNX sha256 5e37dba9…; scoring rules v1 (`usn.scoring-rules/1`); generation run `694-chain-dev275` (commit fc95a3d at start, resumed at 88d893e, see §7), scoring run `sp-k6s-chain-v1b`; order seed `694-chain:20261205`, bootstrap seed 20261214 (2000 resamples)
data: DS-DEV only (KPI-G40, M1-R5), all 275 single-voice songs; no DS-HO song; corpus read-only through the owner wrapper
---

# SP-K6.S of the preparation chain on DS-DEV under rules v1 (WP-M4-04)

Aggregates only: [sp-k6s-chain-v1.json](sp-k6s-chain-v1.json) (no lyrics, no song ids, no per-song rows). Per-song rows and the generated song files (they hold the reference lyrics) stay under `$USN_WORK_DIR/runs/` (ADR-0021). The report is a **baseline for WP-M4-05**. It judges nothing: no L2 credit, no threshold edited, no ML-C12, ML-C13 or ML-C15 level credited.

## 1. Result

| Question | Result |
|---|---|
| Population | DS-DEV 279 songs, 4 multi-voice songs excluded (one voice is prepared, ADR-0032), **275 prepared and scored**; 0 chain errors, 0 songs with an unscorable reference. |
| SP-K6.S, chain of ADR-0035 (arm `chain`) | median **0.730** [0.715, 0.745], macro mean 0.713 [0.698, 0.728], p10 0.534, minimum 0.321. |
| Share at or above the VM-08 F margin 0.90 (theta_a of the TL-K1 oracle, per song) | **8 of 275 = 2.9 %** (Wilson 95 % [1.5, 5.6]); English 8 of 216, German 0 of 50, other 0 of 9. |
| Which of SP-K2, SP-K3 the score follows | **SP-K2.** Spearman rho with SP-K2 match 0.947 [0.929, 0.959]; with SP-K3 onset F 0.441 [0.335, 0.535]; with minus SP-K3 (i) 0.351 [0.245, 0.451]. Per song SP-K6.S exceeds SP-K2 match by 0.011 [0.007, 0.015] on average (188 of 275 songs above). |
| False positives with recall (arm `chain`) | 12.4 % of the note time lies outside the reference notes; recall 81.2 % of the sung reference time under a note. In songs with a pause between sung notes: 14.6 % outside, 17.6 % of the pause time carries notes, 180 of 182 songs have a note in a pause. |

Margin read-out (no judgement): neither arm, in either direction of the score (§3), has a median ratio at the 0.90 margin; the VM-08 candidate SP-K2 value that reaches the margin is 0.898 ([vm-08-sensitivity-v1](vm-08-sensitivity-v1.md)), the chain has SP-K2 0.702.

## 2. Per arm (n = 275 prepared of 275; 95 % song-bootstrap CI, Wilson for shares, KPI-G08)

Both arms start from the same Spleeter 2stems vocals stem and the same pYIN contour (`usn.contour/1`), pair the notes with the reference text (timing removed, the known-lyrics condition of [st1-downstream-l2](st1-downstream-l2.md)), assemble with `usn_prep.song.build` and re-import (KPI-16).

- `chain`: the chain of ADR-0035, nothing between contour and pairing. Its SP-K2 and SP-K3 values equal those of the `spleeter` arm of st1-downstream-l2 (0.702, 61.1 ms, 37.3 ms): the generation reproduces that run.
- `gated`: lead gate and fill without words (#589) and the glide and octave clean-up (#585) of the product chain (`usn_prep.worker.run`) before pairing. Not run: the speech-to-text evidence (W-1) and the mono-source flag; the fixed, known text replaces recognised words.

| Measure | `chain` | `gated` |
|---|---|---|
| SP-K6.S (issue form), median | 0.730 [0.715, 0.745] | 0.748 [0.732, 0.768] |
| SP-K6.S (issue form), macro mean | 0.713 [0.698, 0.728] | 0.732 [0.719, 0.745] |
| SP-K6.S (issue form), p10 / minimum | 0.534 / 0.321 | 0.583 / 0.364 |
| Songs at or above 0.90 | 8 (2.9 % [1.5, 5.6]) | 8 (2.9 % [1.5, 5.6]) |
| Over the oracle score of the chart (VM-08 form), median / songs ≥ 0.90 | 0.731 / 11 | 0.749 / 10 |
| SP-K6.S (metrics.md form, §3), median | 0.509 [0.498, 0.528] | 0.535 [0.521, 0.548] |
| Songs at or above 0.90 (metrics.md form) | 0 (Wilson [0, 1.4] %) | 0 |
| SP-K2 match, macro mean | 0.702 [0.687, 0.717] | 0.727 [0.714, 0.740] |
| SP-K3 (i) / (ii), median over songs | 61.1 / 37.3 ms | 66.1 / 39.6 ms |
| SP-K3 onset F ±50 ms (diagnostic), macro mean | 0.361 | 0.365 |

The two medians differ by 0.018 and the intervals overlap; this report does not compare the arms (no paired test, no margin). By language (`chain`, issue form), median: English 0.728 [0.711, 0.745] (n = 216), German 0.734 [0.701, 0.768] (n = 50), other 0.733 [0.629, 0.797] (n = 9, reported only).

Definition (issue form, the rule of #694): the DS-SYN perfect performance of the generated notes (`usn.fixtures.synth` family `perfect`, 20 ms pitch frames) is scored against the first voice of the hand-made chart with `usn.scoring` rules v1 (ADR-0034, timing tolerance 40 ms); SP-K6.S per song = total over the maximum of 10 000 points. The perfect performance of the chart itself (oracle) earns at least 0.99 in 272 songs; in 3 songs it is lower (minimum 0.407; cause not investigated), which caps their ratio; the over-the-oracle form removes that cap.

## 3. Two directions of the score

metrics.md SP-K6.S is defined the other way round: a DS-SYN perfect performance rendered from the classic `.txt` is scored against the auto data, over its score against the classic data. [vm-08-sensitivity-v1](vm-08-sensitivity-v1.md) used that direction. The issue defines the generated notes as the performance and the chart as the scoring data. The report carries both (`sp_k6_s` and `sp_k6_s_metrics_md_form` in the JSON):

| Direction | Reads as | `chain` median | `gated` median |
|---|---|---|---|
| Issue form: generated notes sung, scored against the chart | share of the chart's ticks the generated notes hit (recall of the chart) | 0.730 | 0.748 |
| metrics.md form: chart sung, scored against the generated data | what a perfect singer earns on the prepared song; notes outside the chart enlarge the maximum and earn nothing (false positives count) | 0.509 | 0.535 |

The metrics.md form is lower by 0.22 in both arms because the generator adds notes that the chart does not have (§5). It correlates with SP-K2 less strongly (rho 0.530 `chain`, 0.501 `gated`; with SP-K3 onset F 0.324, 0.251; with the issue form 0.524, 0.489). Which form is the binding product check is not decided here; it is a cto question when WP-M4-05 sets its target (a decision request is not opened by this report: no threshold or definition is edited).

## 4. Which KPI the score follows

SP-K6.S (issue form) follows SP-K2, not SP-K3, in both arms:

| Per-song relation | `chain` | `gated` |
|---|---|---|
| rho(SP-K6.S, SP-K2 match) | 0.947 [0.929, 0.959] | 0.921 [0.896, 0.939] |
| rho(SP-K6.S, SP-K3 onset F) | 0.441 [0.335, 0.535] | 0.365 [0.254, 0.462] |
| rho(SP-K6.S, −SP-K3 (i)) | 0.351 [0.245, 0.451] | 0.319 [0.204, 0.420] |
| mean SP-K6.S − SP-K2 | +0.011 [0.007, 0.015] | +0.005 [−0.000, 0.009] |
| mean SP-K6.S − SP-K3 onset F | +0.352 | +0.367 |

Reading: rules v1 forgive a timing error up to ±40 ms per note and ignore the octave (ADR-0034), as SP-K2 does; the score is the pitch match with a timing allowance. SP-K3 onset F at ±50 ms is far lower (0.36) and the score is above it in 274 of 275 songs in each arm, so SP-K3 is not what the score measures at the current error sizes. [vm-08-sensitivity-v1](vm-08-sensitivity-v1.md) V8-1 (errors do not add) concerned injected errors; here the pitch share alone fixes the ratio.

## 5. False positives and recall of the generator

Measured per song against the hand-made chart (note time; `usn_prep.leadeval` definitions, moved to `usn.chainscore`): **outside** = generated note time further than 0.25 s from every reference note; **pause** = reference gap of 5 s or more (0.5 s margin) in which notes should be absent (instrumental, crowd only); **recall** = share of the pitched reference time under any generated note. #589 found instrument parts by listening to single songs; the subset below is every song where the chart has a pause between sung notes (a solo or a crowd part, not intro or outro): 182 of 275 songs. The chart marks no solo explicitly, so a long pause is the proxy.

| Population | Arm | outside | notes in pause | recall | songs with a note in a pause | songs with more than 10 % outside |
|---|---|---|---|---|---|---|
| all 275 songs | `chain` | 12.4 % [11.3, 13.4] | 15.5 % [13.9, 17.4] (268 songs have a pause) | 81.2 % [80.0, 82.4] | 241 of 268 | 141 of 275 |
| all 275 songs | `gated` | 8.1 % [7.2, 8.9] | 9.1 % [7.7, 10.6] | 85.1 % [84.2, 85.9] | 208 of 268 | 87 of 275 |
| pause between sung notes (182) | `chain` | 14.6 % [13.3, 15.9] | 17.6 % [15.5, 19.6] | 80.5 % [79.1, 82.0] | 180 of 182 | 114 of 182 |
| pause between sung notes (182) | `gated` | 9.3 % [8.2, 10.3] | 10.0 % [8.3, 11.7] | 84.4 % [83.4, 85.4] | 166 of 182 | 72 of 182 |

The generator places notes in nearly every long pause of the chart; the lead gate of #589 lowers the false-positive share by about a third and raises recall by 4 points, on the same songs. Gated notes outside the chart remain (8.1 %), and the issue form of SP-K6.S does not see them at all: a note that the chart does not have costs nothing there. The metrics.md form sees them (§3). Ad-libs and backing singing that the chart omits count as outside (the `.txt` is the reference of "lead sings", lead-gate report).

## 6. Not judged, residual risks

- The report states values, no verdict: no F or Q threshold for SP-K6.S exists (metrics.md note after VM-08: "This note sets no SP-K6.S threshold"); the 0.90 margin is the `[HYPOTHESIS]` of VM-08 and the theta_a of the TL-K1 oracle, used here only as the counting line the issue names.
- Known-lyrics condition (reference text without timing), not plain-text or recognised lyrics (ST3-R, OQ-13): pairing quality with recognised words is not in these values. The `gated` arm is the product chain without the speech-to-text evidence and without the mono-source flag.
- Synthetic performance (DS-SYN) with exact pitch and timing: no human singer, no input device, no latency; the real-singer part of AC-P3 row 2 (SP-K6.R, DS-REC) is not measured.
- DS-DEV is one owner's structurally screened corpus, English-heavy (216 of 275 songs); other languages n = 9. No held-out confirmation (KPI-G40). The reference charts have their own errors (R-07); a chart-side defect lowers every song's ratio, and 3 charts cap their own score below 0.99.
- No preparation time or resource is measured (no SP-K8/K9 claim); the host was shared with other jobs while the run held the host lock per batch.
- Nothing in the product changed: this is a measurement. The #589/#585 lessons about checking a preparation change on a real song against its hand-made chart (range, octave jumps, play-screen text) are not triggered; the real-song check of the gated chain stands in [wp-m2-34-lead-gate](wp-m2-34-lead-gate.md).

## 7. Reproduce and provenance

```
W=with-corpus  # owner wrapper; NUMBA_CACHE_DIR must point to a fresh directory (a stale numba cache of the venv segfaults pYIN)
$W uv run --project product/prep python -m usn_prep.chaingen 694-chain-dev275     # resumable, host lock per batch of 8
$W uv run --project tools python -m usn.chainscore run --run-id sp-k6s-chain-v1b --gen-run 694-chain-dev275 \
    --split-version v2 --manifest $USN_WORK_DIR/manifests/corpus-v2.jsonl
$W uv run --project tools python -m usn.chainscore report --run-id sp-k6s-chain-v1b --out docs/evidence/reports/sp-k6s-chain-v1.json
$W uv run --project tools python -m usn.chainscore recompute docs/evidence/reports/sp-k6s-chain-v1.json   # {"ok": true}
```

Provenance: the generation run started at commit fc95a3d with batches of 4 songs; after 8 songs it was stopped and resumed at commit 88d893e with batches of 8 (throughput only; the batch size changes no output; the 3 songs of the interrupted batch were regenerated). The scoring tool gained the metrics.md direction, the over-the-oracle form and the pause-between-notes subset after a first full scoring of the same generated songs; the report is from the final scoring run, whose stamps name its own commit. Earlier scoring runs of the same generated songs (smoke and dry runs on 2 and 16 songs, one full run without the metrics.md form) are not used.
