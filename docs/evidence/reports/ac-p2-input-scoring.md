---
id: ac-p2-input-scoring
evidence: ML-E4 (RC-SIM LC-1, uncalibrated profile) + ML-E2 (KPI-10)
wp: WP-M3-03 (#599)
traces: AC-P2 rows 2 and 3, DR-M10, TL-K4.S, TL-K3.S, KPI-01, TL-K6.D, KPI-10, ML-C2, ML-C3, ML-C18, DS-SYN, DS-REC-R, LC-1
date: 2026-12-11
---

# AC-P2 rows 2 and 3: live input and scoring reproducibility in RC-SIM LC-1

Machine-readable: [ac-p2-input-scoring.json](ac-p2-input-scoring.json). Definitions and thresholds: [metrics.md](../../strategy/metrics.md) (not restated). Tool: `usn-liveinput` ([tools/README](../../../tools/README.md)).

## 1. Verdicts

| AC-P2 row | KPI | Value | F | Q |
|---|---|---|---|---|
| 2 | TL-K4.S sung (DS-REC-R), RPA | 0.918 [0.905, 0.935] | pass | **fail** |
| 2 | TL-K4.S synthetic (DS-SYN), RPA; voicing false alarm | 0.968 [0.951, 0.979]; 0.020 | **fail** (RPA) | **fail** (RPA) |
| 2 | TL-K3.S, onset error (n = 54,178) | p95 \|e\| 19.2 ms, median −2.3 ms | pass | pass |
| 2 | KPI-01.FB, feedback latency (200 of 200) | p95 58.6 ms, median 48.3 ms | pass | pass |
| 3 | TL-K6.D, max score range over 15 recordings, all replays | 1.65 % (median SD 0.18 %) | pass | **fail** |

**Row 2 fails Q** (TL-K4.S), miss issue [#620](https://github.com/naturelle137/UltraStar-nova/issues/620). **Row 3 fails Q** (TL-K6.D), miss issue [#625](https://github.com/naturelle137/UltraStar-nova/issues/625).

| Also reported | Value |
|---|---|
| KPI-01.RTL (AT-02 software path) | mean 42.73 ms, SD 0.017 ms over 10 sessions: stable (F pass) |
| KPI-10 F, product binary `usn-scoring`, rules v1 | pass on 10 of 10 DS-SYN songs |
| Device latency | **not measured**: AT-02 fallback, no electrical loopback (OQ-18) |

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / KPI blocks | 0.14; TL-K3 v1, TL-K4 v1, TL-K6 v2, KPI-01 v1, KPI-10 v1 |
| RC / LC | `rc-sim/0.2-uncalibrated` (ballast, no `--no-ballast`) / LC-1, nested headless gamescope 1920×1080 at 60 Hz |
| Product commit | `4b416b8`, release build, Godot 4.7.2. The run records carry the tool commits `129d8f2`, `4ea8dda`, `abb3747`; `product/` is identical to `4b416b8` in all of them. KPI-01: `129d8f2` |
| Method / rules | MPM live pitch (ADR-0031); `usn.scoring-rules/1` |
| Split / gate list | none / gate-c/v1 |
| Seeds | DS-REC-R 20261205; DS-SYN 1; bootstrap 1 (2000 resamples, by song) |
| Latency compensation | 42.72 ms: the product's own calibration (KPI-01.RTL) in RC-SIM, fixed before the first replay |
| Runs (`$USN_WORK_DIR/runs/`) | `job8435-rec` (sung), `job8435-synrep2` (synthetic), chunk records `job8435-*-c*-rcsim`, `productrun-20261210T200521-73e6de` in `job8435-kpi01-b2` |

## 3. Procedure and deviations

1. One replay (`usn.scorebase.replay_once`, aligned) is AT-02: the product plays the take as song audio, records the monitor of its own output sink and writes pitch log and event log. It gives score (TL-K6.D), pitch frames (TL-K4.S) and onsets (TL-K3.S). Reading of AT-02 for scoring: ADR-0034.
2. DS-REC-R v1: 15 takes on 5 gate songs. DS-SYN: 11 DS-FIX songs, pure tones with 20 cents vibrato, exact truth. Assumptions P-1..P-6: docstring of `usn.liveinput`.
3. **Parallel instances.** 5 product instances per RC-SIM run (6 for DS-SYN) instead of the single one of LC-1, to fit the shared host lock. Engine frame rate over the sung replays 38.3..59.4 fps; the lowest values come from busy runs. This is a heavier load than LC-1.
4. Host hygiene (metrics.md §2.2): TL-K6 counts busy runs; TL-K4.S and TL-K3.S use valid runs only. Of 40 chunks with replays, 33 are valid, 5 busy and 2 have no run record (the job was interrupted; nothing from them counts).
5. KPI-01: `usn-productrun`, 10 sessions × 20 stimuli, one valid run (non-scope CPU 0.65 %). A first run was busy (13.4 %) and is discarded.
6. DS-SYN WAVs end with 1 s of silence, as the DS-REC-R takes do. A first pass without it (0.3 s) gave RPA 0.963: the product logs no pitch frames for about the last 0.35 s of a song, so the last note was cut.
7. KPI-01.FB present times are those of the product's frame loop in a headless compositor, not scan-out times of a display.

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
| sung | 0.941 | 0.932 | 0.917 | 0.898 | 0.876 |
| synthetic | 0.929 | 0.966 | 0.968 | 0.985 | 0.986 |

(Means over replays; the judged values of §1 are means per song.)

- **Q misses at every tried shift** (sung < 0.95, synthetic < 0.99).
- **The synthetic F miss depends on alignment:** 5 ms earlier, RPA is 0.985. The M2 value 0.9946 ([native-mpm](native-mpm.md), RC-DEV, `641e0ae`) aligned frames to the WAV by capture sample offset, not by the product's latency compensation. The detector code is unchanged since then, so the data show no detector regression.
- Sung and synthetic pull in opposite directions (their references differ: `usn-reftrack` against the generator).
- Sung detail: voicing recall 0.923, octave-error share 0.004. Against the generator f0 instead of the tracker reference (diagnostic): RPA 0.953, voicing false alarm 0.035.
- TL-K3.S: recall 0.909, precision 0.973 (sung). Synthetic: recall 0.68 (adjacent notes without a gap give no onset), p95 12 ms, n = 78. With the replays displaced per §4 included: p95 19.8 ms, same verdicts.

## 6. Existing evidence

Nothing is linked in place of a measurement. The RC-SIM TL-K6.D run with rules v1 ([scoring-rules-v1](scoring-rules-v1.md) §10, `81cfb26`) precedes changes to capture and app code (#565, #588), and TL-K4.S had no RC-SIM run. Main has since gained #585, #597, #611 and #613 (song preparation, FSR shader build, song-list preview). Capture, pitch and scoring are unchanged by them; #597 changes how the play screen is rendered (shader compilation, optional frame log), so the load of LC-1 should be checked at the release candidate (M3-R5).

## 7. Credit proposal (GOV-RV2)

| Level | Proposal | Basis |
|---|---|---|
| ML-C3 L4:classic | **propose** | TL-K6.D ≥F in RC-SIM under playback and recording (all replays); KPI-10 F; L3 current |
| ML-C3 L5[P2] | no | needs TL-K4.S Q and TL-K6.D Q |
| ML-C2 L4 | no | needs TL-K4.S F, missed on DS-SYN in RC-SIM |
| ML-C18 L4/L5 | no | TL-K5 is WP-M3-02; device latency not measured (OQ-18) |

Open for the CTO (in #620): whether the DS-SYN F miss at the product's compensation affects the L2/L3 credit of ML-C2 (ML-R3). This report changes no credit.

## 8. Limits (R-35)

Synthetic voices and tones only: no real singer, microphone or room. Five songs for the sung set. Uncalibrated RC-SIM on the development PC; no claim about the real NUC.

## 9. Reproduce

Host, release build, owner corpus wrapper `W` (inside it: `bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --`):

```sh
uv run --project tools usn-rcsim run --lc LC-1 --run-id K -- uv run --project tools usn-productrun
W uv run --project tools usn-liveinput syn --run-id SYN
W uv run --project tools usn-liveinput drive --take-run SYN --run-id S --replays 1 --latency-ms 42.72 --instances 6
W uv run --project tools usn-liveinput drive --take-run ds-rec-r-v1 --run-id R --latency-ms 42.72 --instances 5
W uv run --project tools usn-liveinput report --rec R --syn S --syn-takes SYN --kpi01 PRODUCTRUN --kpi01-rcsim K --score-impl product/target/release/usn-scoring --out docs/evidence/reports/ac-p2-input-scoring.json
```
