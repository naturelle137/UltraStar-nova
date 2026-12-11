---
id: ac-p2-input-scoring
evidence: ML-E4 (RC-SIM LC-1, uncalibrated profile) + ML-E2 (KPI-10)
wp: WP-M3-03 (#599), #620
traces: AC-P2 rows 2 and 3, DR-M10, TL-K4.S, TL-K3.S, KPI-01, TL-K6.D, KPI-10, ML-C2, ML-C3, ML-C18, DS-SYN, DS-REC-R, LC-1
date: 2026-12-11
---

# AC-P2 rows 2 and 3: live input and scoring reproducibility in RC-SIM LC-1

Machine-readable: [ac-p2-live-input.json](ac-p2-live-input.json) (row 2), [ac-p2-input-scoring.json](ac-p2-input-scoring.json) (row 3). Definitions and thresholds: [metrics.md](../../strategy/metrics.md) (not restated). Tool: `usn-liveinput` ([tools/README](../../../tools/README.md)).

## 1. Verdicts

| AC-P2 row | KPI | Value | F | Q |
|---|---|---|---|---|
| 2 | TL-K4.S sung (DS-REC-R), RPA | 0.986 [0.983, 0.990] | pass | pass |
| 2 | TL-K4.S synthetic (DS-SYN), RPA; voicing false alarm | 0.993 [0.991, 0.995]; 0.018 | pass | pass |
| 2 | TL-K3.S, onset error (n = 7,316) | p95 \|e\| 26.0 ms, median −7.9 ms | pass | pass |
| 2 | KPI-01.FB, feedback latency (200 of 200) | p95 54.6 ms, median 39.3 ms | pass | pass |
| 3 | TL-K6.D, max score range over 15 recordings, all replays | 1.65 % (median SD 0.18 %) | pass | **fail** |

**Row 2 passes Q. Row 3 fails Q** (TL-K6.D, on product commit `4b416b8`, §2), miss issue [#625](https://github.com/naturelle137/UltraStar-nova/issues/625).

| Also reported | Value |
|---|---|
| KPI-01.RTL (AT-02 software path) | mean 42.85 ms, SD 0.34 ms over 10 sessions: stable (F pass) |
| KPI-10 F, product binary `usn-scoring`, rules v1 | pass on 10 of 10 DS-SYN songs |
| Device latency | **not measured**: AT-02 fallback, no electrical loopback (OQ-18) |

## 2. Stamps (KPI-G42)

| Stamp | Row 2 | Row 3 |
|---|---|---|
| metrics.md / KPI blocks | 0.15; TL-K3 v1, TL-K4 v2, KPI-01 v1 | 0.14; TL-K6 v2, KPI-10 v1 |
| Product commit (release, Godot 4.7.2) | `f60e35a`; KPI-01: `7c46cc3` (differs in the end of play only) | `4b416b8`; tool commits `129d8f2`, `4ea8dda`, `abb3747`, `product/` identical to `4b416b8` |
| Runs (`$USN_WORK_DIR/runs/`) | `job8485-rec2` (sung), `job8485-syn3` (synthetic, takes `job8435-syn2`), their chunk records `*-rcsim`, `productrun-20261211T043038-d93aae` in `job8485-kpi01-a1` | `job8435-rec`, chunk records `job8435-*-c*-rcsim` |

Both rows: RC `rc-sim/0.2-uncalibrated` (ballast, no `--no-ballast`) / LC-1, nested headless gamescope 1920×1080 at 60 Hz; MPM live pitch (ADR-0031); `usn.scoring-rules/1`; split none, gate list gate-c/v1; seeds DS-REC-R 20261205, DS-SYN 1, bootstrap 1 (2000 resamples, by song); latency compensation 42.72 ms (KPI-01.RTL in RC-SIM).

## 3. Procedure and deviations

1. One replay (`usn.scorebase.replay_once`, aligned) is AT-02: the product plays the take as song audio, records the monitor of its own output sink and writes pitch log and event log. It gives score (TL-K6.D), pitch frames (TL-K4.S) and onsets (TL-K3.S). Reading of AT-02 for scoring: ADR-0034.
2. DS-REC-R v1: 15 takes on 5 gate songs. DS-SYN: 11 DS-FIX songs, pure tones with 20 cents vibrato, exact truth. Assumptions P-1..P-6: docstring of `usn.liveinput`.
3. Row 2 needs one placed replay per take from a valid run (17 sung, 11 synthetic); row 3 uses 10 or more.
4. **Parallel instances.** 5 product instances per RC-SIM run (6 for DS-SYN) instead of the single one of LC-1, to fit the shared host lock. Engine frame rate over the sung replays 38.3..59.4 fps; the lowest values come from busy runs. This is a heavier load than LC-1.
5. Host hygiene (metrics.md §2.2): TL-K6 counts busy runs; TL-K4.S and TL-K3.S use valid runs only. Row 2: 8 chunks, 7 valid, 1 busy. Row 3: of 40 chunks with replays, 33 valid, 5 busy, 2 without a run record (interrupted; nothing from them counts).
6. KPI-01: `usn-productrun`, 10 sessions × 20 stimuli, one valid run.
7. DS-SYN WAVs end with 1 s of silence, as the DS-REC-R takes do.
8. KPI-01.FB present times are those of the product's frame loop in a headless compositor, not scan-out times of a display.

## 4. TL-K6.D per recording

Range in % of max score. "All": every replay, the judged figure. "Placed" (diagnostic only, not judged): the placement rule of scoring-baseline-classic §3.4 excludes a replay whose take sits more than 5 ms from the recording's median onset offset, or steps inside the song.

| Recording | All n | Range | Placed n | Range | SD (placed) |
|---|---|---|---|---|---|
| 0800ebc96e7b.deviating | 10 | 0.48 | 10 | 0.48 | 0.19 |
| 0800ebc96e7b.perfect | 12 | 0.19 | 10 | 0.19 | 0.06 |
| 0800ebc96e7b.poor | 12 | 0.30 | 10 | 0.19 | 0.07 |
| 1d30cb6e0311.deviating | 12 | 0.91 | 10 | 0.46 | 0.13 |
| 1d30cb6e0311.perfect | 11 | 0.29 | 10 | 0.16 | 0.05 |
| 1d30cb6e0311.poor | 12 | 0.43 | 10 | 0.43 | 0.15 |
| 2408c96face5.deviating | 11 | 0.54 | 10 | 0.50 | 0.18 |
| 2408c96face5.perfect | 12 | 0.27 | 10 | 0.21 | 0.06 |
| 2408c96face5.poor | 11 | 0.47 | 10 | 0.47 | 0.18 |
| 361afc076bbc.deviating | 11 | 0.68 | 10 | 0.62 | 0.24 |
| 361afc076bbc.perfect | 13 | 0.67 | 10 | 0.36 | 0.14 |
| 361afc076bbc.poor | 11 | 0.94 | 10 | 0.94 | 0.26 |
| d5720ad9b7ba.deviating | 13 | 1.65 | 10 | 0.29 | 0.11 |
| d5720ad9b7ba.perfect | 12 | 0.30 | 10 | 0.30 | 0.09 |
| d5720ad9b7ba.poor | 12 | 0.51 | 11 | 0.51 | 0.15 |

- **Q fails on all replays** (1.65 %, F passes). The maximum comes from one replay of `d5720ad9b7ba.deviating` whose take sat 23 ms off on the song clock (median of the recording about 8 ms).
- With the placement rule the maximum is 0.94 %. It excludes 24 replays here (0 on RC-DEV and 1 on RC-SIM in M2) and the verdict would depend on it; metrics.md has no such exclusion, so this figure supports no Q verdict.
- Where the offsets come from (stream graph under load or the product's capture clock) is not shown.

## 5. TL-K4.S and TL-K3.S detail

Time alignment, diagnostic only: RPA with the logged frames moved by the given amount (positive = earlier). The judged value is at 0.

| Shift (ms) | −10 | −5 | 0 | +5 | +10 |
|---|---|---|---|---|---|
| sung | 0.979 | 0.985 | 0.987 | 0.981 | 0.961 |
| synthetic | 0.954 | 0.992 | 0.993 | 0.985 | 0.985 |

(Means over replays; the judged values of §1 are means per song.)

- **Sung reference.** TL-K4 version 2 drops the tracker frames over silence: 13,286 of 114,524. With all frames (version 1) the sung RPA is 0.897 [0.885, 0.910], below F. Against the generator f0 (diagnostic): RPA 0.964, voicing false alarm 0.029.
- Sung detail: voicing recall 0.990, octave-error share 0.003.
- TL-K3.S: recall 0.903, precision 0.977 (sung). Synthetic: recall 0.68 (adjacent notes without a gap give no onset), p95 7 ms, n = 77. With the busy and displaced replays included: p95 25.6 ms, same verdicts.

## 6. Existing evidence

Nothing is linked in place of a measurement. The RC-SIM TL-K6.D run with rules v1 ([scoring-rules-v1](scoring-rules-v1.md) §10, `81cfb26`) precedes changes to capture and app code (#565, #588), and TL-K4.S had no RC-SIM run. Main has since gained #585, #597, #611 and #613 (song preparation, FSR shader build, song-list preview). Capture, pitch and scoring are unchanged by them; #597 changes how the play screen is rendered (shader compilation, optional frame log), so the load of LC-1 should be checked at the release candidate (M3-R5). Row 3 also predates the #620 changes to the live pitch estimate and the end of play and is not repeated with them.

## 7. Credit proposal (GOV-RV2)

| Level | Proposal | Basis |
|---|---|---|
| ML-C3 L4:classic | **propose** | TL-K6.D ≥F in RC-SIM under playback and recording (all replays); KPI-10 F; L3 current |
| ML-C3 L5[P2] | no | TL-K6.D misses Q (#625) |
| ML-C2 L4 | no | TL-K4.S F and KPI-01 pass in RC-SIM; credit not assessed here (ML-D23) |
| ML-C18 L4/L5 | no | TL-K5 is WP-M3-02; device latency not measured (OQ-18) |

## 8. Limits (R-35)

Synthetic voices and tones only: no real singer, microphone or room. Five songs for the sung set. Uncalibrated RC-SIM on the development PC; no claim about the real NUC.

## 9. Reproduce

Host, release build, owner corpus wrapper `W` (inside it: `bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --`):

```sh
uv run --project tools usn-rcsim run --lc LC-1 --run-id K -- uv run --project tools usn-productrun
W uv run --project tools usn-liveinput syn --run-id SYN
W uv run --project tools usn-liveinput drive --take-run SYN --run-id S --replays 1 --latency-ms 42.72 --instances 6
W uv run --project tools usn-liveinput drive --take-run ds-rec-r-v1 --run-id R --latency-ms 42.72 --instances 5
W uv run --project tools usn-liveinput report --rec R --syn S --syn-takes SYN --kpi01 PRODUCTRUN --kpi01-rcsim K --score-impl product/target/release/usn-scoring --out docs/evidence/reports/ac-p2-live-input.json
```

Row 2 alone needs `--replays 1` for both data sets; the report then has no TL-K6. Row 3 needs `--replays 10`.
