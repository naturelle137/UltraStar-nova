---
id: ac-p2-input-scoring
evidence: ML-E4 (RC-SIM LC-1, uncalibrated profile) + ML-E2 (KPI-10)
wp: WP-M3-03 (#599), #620, #625
traces: AC-P2 rows 2 and 3, DR-M10, TL-K4.S, TL-K3.S, KPI-01, TL-K6.D, KPI-10, ML-C2, ML-C3, ML-C18, DS-SYN, DS-REC-R, LC-1
date: 2026-12-11
---

# AC-P2 rows 2 and 3: live input and scoring reproducibility in RC-SIM LC-1

Machine-readable: [ac-p2-input-scoring.json](ac-p2-input-scoring.json). Definitions and thresholds: [metrics.md](../../strategy/metrics.md) (not restated). Tool: `usn-liveinput` ([tools/README](../../../tools/README.md)).

## 1. Verdicts

| AC-P2 row | KPI | Value | F | Q |
|---|---|---|---|---|
| 2 | TL-K4.S sung (DS-REC-R), RPA | 0.991 [0.989, 0.993] | pass | pass |
| 2 | TL-K4.S synthetic (DS-SYN), RPA; voicing false alarm | 0.994 [0.992, 0.997]; 0.017 | pass | pass |
| 2 | TL-K3.S, onset error (n = 25,038) | p95 \|e\| 23.7 ms, median −7.9 ms | pass | pass |
| 2 | KPI-01.FB, feedback latency (200 of 200) | p95 57.6 ms, median 41.8 ms | pass | pass |
| 3 | TL-K6.D, max score range over 15 recordings × 10 replays, all replays | 0.00 % (median SD 0.00 %) | pass | pass |

**Rows 2 and 3 pass Q.** Row 3 failed Q before the fixes of #625 (1.65 % on product `4b416b8`, take offsets up to 23 ms); §4 gives the cause.

| Also reported | Value |
|---|---|
| KPI-01.RTL (AT-02 software path) | mean 42.69 ms, SD 0.00 ms over 10 sessions: stable (F pass) |
| KPI-10 F, product binary `usn-scoring`, rules v1 | pass on 10 of 10 DS-SYN songs |
| Device latency | **not measured**: AT-02 fallback, no electrical loopback (OQ-18) |

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / KPI blocks | 0.15; TL-K3 v1, TL-K4 v2, TL-K6 v2, KPI-01 v1, KPI-10 v1 |
| RC / LC | `rc-sim/0.2-uncalibrated` (ballast, no `--no-ballast`) / LC-1, nested headless gamescope 1920×1080 at 60 Hz |
| Product commit (release, Godot 4.7.2) | replays: `9fb088e`; KPI-01: the same binary, run from the checkout at `804a20a`. `product/` differs from `9fb088e` only by the TL-K2.P `t_play` stamp of #617, which touches no capture, pitch or scoring path |
| Method / rules | MPM live pitch (ADR-0031); `usn.scoring-rules/1` |
| Split / gate list / seeds | none / gate-c/v1 / DS-REC-R 20261205, DS-SYN 1, bootstrap 1 (2000 resamples, by song) |
| Latency compensation | 42.72 ms (KPI-01.RTL in RC-SIM, set before the replays; the re-run gives 42.69 ms) |
| Runs (`$USN_WORK_DIR/runs/`) | `job8523-rec2` (sung), `job8523-syn2` (synthetic, takes `job8435-syn2`), their chunk records `*-rcsim`, `productrun-20261211T182832-e2cdf3` in `job8523-kpi01-rcsim` |

## 3. Procedure and deviations

1. One replay (`usn.scorebase.replay_once`, aligned) is AT-02: the product plays the take as song audio, records the monitor of its own output sink and writes pitch log and event log. It gives score (TL-K6.D), pitch frames (TL-K4.S) and onsets (TL-K3.S). Reading of AT-02 for scoring: ADR-0034.
2. DS-REC-R v1: 15 takes on 5 gate songs, 10 replays each. DS-SYN: 11 DS-FIX songs, pure tones with 20 cents vibrato, exact truth, one replay. Assumptions P-1..P-6: docstring of `usn.liveinput`.
3. **Parallel instances.** 5 product instances per RC-SIM run (6 for DS-SYN) instead of the single one of LC-1, to fit the shared host lock. This is a heavier load than LC-1.
4. Host hygiene (metrics.md §2.2): TL-K6 counts busy runs; TL-K4.S and TL-K3.S use valid runs only (60 sung and 11 synthetic replays). Of 42 chunks, 14 are valid and 28 busy: other jobs on the shared host took up to 84 % non-scope CPU (limit 10 %). TL-K6.D therefore held under a far heavier foreign load than a valid run allows.
5. KPI-01: `usn-productrun`, 10 sessions × 20 stimuli, one valid run (non-scope CPU 5.2 %).
6. DS-SYN WAVs end with 1 s of silence, as the DS-REC-R takes do.
7. KPI-01.FB present times are those of the product's frame loop in a headless compositor, not scan-out times of a display.

## 4. TL-K6.D: where the take offsets came from (#625)

All 15 recordings give identical scores in all 10 replays (range 0.00 %, no replay failed or displaced). The placement rule of scoring-baseline-classic §3.4 excludes no replay.

On product `4b416b8` the range was 1.65 %: a take sat up to 23 ms off on the song clock (median of the recording about 8 ms) and the 10 ms frame grid of the live pitch moved with it. Two causes, both in the product, neither in the harness stream graph:

1. **Anchor on the wake-up time.** The song time of capture sample 0 was the first capture callback minus the first output callback, both read when the callback ran. A callback runs up to a buffer late under load. PipeWire hands both streams the time of the graph cycle (`pw_time.now`), which is exact: in a diagnostic run (20 replays on a debug-instrumented build `884c19c`, work run `job8523-dbgload`; the instrumentation is not committed) the first callbacks woke up to 18.6 ms late (4 of 20 more than 4 ms), and the spread of the placement offset per recording fell from up to 17.5 ms to at most 0.44 ms once each replay's lateness was subtracted. Playback and capture now take the cycle time (`clock::cycle_ns`); a stamp off the monotonic clock falls back to the wake-up time.
2. **Frame grid at the capture start.** The detector's 10 ms grid began at capture sample 0, which lies a whole number of audio cycles (21.33 ms) after the song start, varying from replay to replay. With offsets already within 0.7 ms, 30 replays (run `job8523-rec`, `884c19c`) still gave score ranges up to 0.52 %; replays with the same grid phase scored identically. The grid now lies on song time (`Live::new` skips the samples before the first grid point), so the same singing gives the same frames wherever the capture started.

The stored microphone calibration stays valid: the anchor moves by the wake-up lateness only, not by a constant (KPI-01.RTL 42.85 → 42.69 ms).

## 5. TL-K4.S and TL-K3.S detail

Time alignment, diagnostic only: RPA with the logged frames moved by the given amount (positive = earlier). The judged value is at 0.

| Shift (ms) | −10 | −5 | 0 | +5 | +10 |
|---|---|---|---|---|---|
| sung | 0.982 | 0.989 | 0.991 | 0.983 | 0.961 |
| synthetic | 0.956 | 0.994 | 0.994 | 0.982 | 0.982 |

(Means over replays; the judged values of §1 are means per song.)

- **Sung reference.** TL-K4 version 2 drops the tracker frames over silence: 13,286 of 114,524. With all frames (version 1) the sung RPA is 0.897, below F. Against the generator f0 (diagnostic): RPA 0.976, voicing false alarm 0.023.
- Sung detail: voicing recall 0.995, octave-error share 0.004.
- TL-K3.S: recall 0.905, precision 0.974 (sung). Synthetic: recall 0.68 (adjacent notes without a gap give no onset), p95 6.5 ms, n = 78. Busy-run replays are not in TL-K3.S.

## 6. Existing evidence

Nothing is linked in place of a measurement. The RC-SIM TL-K6.D run with rules v1 ([scoring-rules-v1](scoring-rules-v1.md) §10, `81cfb26`) precedes changes to capture and app code (#565, #588). #597 changes how the play screen is rendered (shader compilation, optional frame log), so the load of LC-1 should be checked at the release candidate (M3-R5).

## 7. Credit proposal (GOV-RV2)

| Level | Proposal | Basis |
|---|---|---|
| ML-C3 L4:classic | **propose** | TL-K6.D ≥F in RC-SIM under playback and recording (all replays); KPI-10 F; L3 current |
| ML-C3 L5[P2] | **propose** | TL-K6.D ≥Q (0.00 %, headline marked as TL-K6.D while TL-K6.L is unavailable, metrics.md TL-K6), TL-K4.S and TL-K3.S ≥Q in RC-SIM under playback and recording; the CTO judges the level |
| ML-C2 L4 | no | TL-K4.S F and KPI-01 pass in RC-SIM; credit not assessed here (ML-D23) |
| ML-C18 L4/L5 | no | TL-K5 is WP-M3-02; device latency not measured (OQ-18) |

## 8. Limits (R-35)

Synthetic voices and tones only: no real singer, microphone or room. Five songs for the sung set. Uncalibrated RC-SIM on the development PC; no claim about the real NUC. The AT-02 replay records the monitor of the product's own sink, so it does not exercise the start of an independent source or a device with its own clock; TL-K6.L (AT-03) stays open (OQ-18).

## 9. Reproduce

Host, release build, owner corpus wrapper `W` (inside it: `bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --`):

```sh
uv run --project tools usn-rcsim run --lc LC-1 --run-id K -- uv run --project tools usn-productrun
W uv run --project tools usn-liveinput syn --run-id SYN
W uv run --project tools usn-liveinput drive --take-run SYN --run-id S --replays 1 --latency-ms 42.72 --instances 6
W uv run --project tools usn-liveinput drive --take-run ds-rec-r-v1 --run-id R --replays 10 --latency-ms 42.72 --instances 5
W uv run --project tools usn-liveinput report --rec R --syn S --syn-takes SYN --kpi01 PRODUCTRUN --kpi01-rcsim K --score-impl product/target/release/usn-scoring --out docs/evidence/reports/ac-p2-input-scoring.json
```

Row 2 alone needs `--replays 1` for both data sets; the report then has no TL-K6.
