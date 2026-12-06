---
id: tl-k2-product
evidence: ML-E2 (TL-K2.P measured with the product on DS-GATE-C); diagnostic value (§3); no credit proposed
wp: WP-M2-16
traces: DR-N27, TL-K2, KPI-G09, DS-GATE-C, AC-P1 row 5, ML-C4, VM-02
date: 2026-12-06
---

# TL-K2.P, measured with the product on DS-GATE-C

Counts, song ids (prefix of the [corpus-v2](../manifests/corpus-v2.jsonl) id) and numbers only; no title, artist, lyric or path. Per-session records: [tl-k2-product.json](tl-k2-product.json); the raw run stays under `$USN_WORK_DIR/runs/job7655-tlk2/`.

## 1. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / KPI block | version 0.7 / TL-K2 v1 |
| Gate list / manifest | `gate-c/v1` (30 songs, procedure `gate-c/1`, seed 20261202, manifest sha256 `69c49262…b6259`); corpus-v2 full manifest sha256 `2e906d39…4caa`; all 30 songs found in the product library |
| RC / LC | RC-DEV on the dev PC (host, no RC-SIM, no LC); the F for L2 is at RC-DEV. The Q (RC-SIM LC-1) is not judged here |
| Product / harness | `product/core` and `product/godot` as at `2dcb28e`, release build (`product/build.sh --release`); harness `product/tests/tlk2_product.py` at `b14872a`. The run used that version; the later commit only makes a session wait for `t_play` as well (§4), which changes no logged value |
| Methods | control interface (DR-IF10); events `t_sel`, `t_play`, `line_shown` of the product event log (monotonic clock, ms); TL-K2 and aggregation by `usn.eventlog` (reference of the event-log conformance suite) |
| Seeds | song order per repetition: `random.Random(20261206)` |
| Corpus access | read-only through the owner wrapper (M1-R1); the harness only opens files for reading |

## 2. Procedure as run

1. Per repetition one new product process (3 in total), library imported and scanned, 2 s settled, list on show. Not restarted between songs.
2. Per song, in a seeded order: all files of the song folder evicted from the page cache with `posix_fadvise(POSIX_FADV_DONTNEED)`; residency of the audio file read back with `fincore` (0.0 of the file resident in all 90 sessions; limit 0.02); the song chosen in the list (`select`, `t_sel`); wait for `line_shown` line 1 and `t_play`; back to the list. **TL-K2.P**.
3. Immediately after, the same song chosen again without eviction, at once after the P session (played less than a minute before): **P-warm**, diagnostic.
4. 30 songs x 3 repetitions = 90 P sessions and 90 P-warm sessions. The sample is stratified by the gate list (duration, decade, tempo class); audio duration 152 s to 318 s, `d_intro` 0.8 s to 42.9 s (§5), 0 duets, so no voice screen counted.
5. Microphone input: a silent WAV replayed through `--usn-mic` (the song cannot be started without one). Audio output to a private null sink (`USN_AUDIO_DEVICE`, `PULSE_SINK`) through the product's real device driver (`--usn-audio=device`).

## 3. Deviations from the metrics.md TL-K2 procedure, and the status of the value

| # | Procedure condition | As run | Effect |
|---|---|---|---|
| D1 | Visible window on the dev PC | None. The dev-PC session had no active output while the job ran (Godot reported `screen_count = 0` under Wayland and X11, and rendered at 1 frame/s there). The product ran in a window of `gamescope --backend headless` (1280 x 720, 60 Hz, as the RC-SIM runs of `measure.py`), on the host | Frames are rendered and timed, but not shown on a display. **The values are diagnostic** |
| D2 | AT-02 input: PipeWire virtual source | Replayed WAV (`--usn-mic=WAV`), output on a null sink | The start wait does not depend on the sung input; the output path is the real one |
| D3 | Product restarted between repetitions only for the cold variant | Restarted between the 3 repetition rounds, not between sessions | Library loaded and settled at every round; eviction, not restart, makes P cold |
| D4 | Quiet host | Not enforced; measured per session: host CPU busy 2.9 % to 8.9 %, 1 min load average 0.2 to 1.3 (90 of 90 sessions at most 50 % busy, the rule of the harness) | Treated as quiet |

All other conditions hold: 30 songs (at least 20), 3 repetitions each, page-cache eviction without root, P-warm diagnostic, t_play validated (§4), selection by the control interface, KPI-G09 aggregation (89 samples, so the empirical percentile, not the maximum).

## 4. t_play validation at AT-02

A synthetic song (no corpus content) whose audio starts with a 5 ms click at sample 0 was played to the null sink through the product; the sink monitor was recorded (`parec`, 2 ms latency, reads timestamped on `CLOCK_MONOTONIC`, the clock of the event log) and the click onset compared with the logged `t_play`. 20 sessions, each given 3 s to play the click.

| Quantity | Value |
|---|---|
| Valid sessions | 20 / 20 |
| Onset minus `t_play` | -9.4 ms to +6.8 ms, median +5.4 ms; two clusters (+4.7..+6.8 ms, 12 sessions; -3.0..-9.4 ms, 8 sessions) |
| Largest absolute offset | 9.4 ms against the 10 ms tolerance: **within tolerance** |

The margin is 0.6 ms. The recorder's read jitter is below 0.5 ms (checked on a null sink alone); its own capture latency was not calibrated, so a constant offset of a few ms is not excluded. The two clusters are not explained here; `t_play` is logged by the per-frame tick of the product (60 Hz).

## 5. Result

| Quantity (s; n = song x repetition) | n | defined | median | p90 (KPI-G09) |
|---|---|---|---|---|
| **TL-K2.P** (diagnostic, D1) | 90 | 89 | **0.701** | 0.917 |
| TL-K2.raw, P | 90 | 89 | 15.137 | 38.050 |
| TL-K2, P-warm (diagnostic) | 90 | 90 | 0.717 | 0.885 |
| TL-K2.raw, P-warm | 90 | 90 | 15.250 | 38.050 |

- Per-song TL-K2.P: 0.233 s to 1.000 s, maximum over a song's repetitions 0.250 s to 1.000 s; spread within a song at most 0.050 s. It grows with the audio length (the whole song is decoded before play) and does not depend on the intro, which is subtracted.
- TL-K2.raw is dominated by the song's own intro (`d_intro` 0.8 s to 42.9 s); the raw value is reported as BZ-28 literally.
- Cold against warm files: median paired difference 0 ms (range -50 ms to +67 ms): the eviction did not change the wait, which is bound by decoding.
- Line 1 was on screen before its first note in every session (preview equals `d_intro`, at least 0.78 s). No xrun, no load error, no stderr `ERROR` line in the 3 rounds.
- **Against TL-K2.P F (median <= 10 s, RC-DEV): met** (0.701 s). The F is not restated or changed. Because of D1 the value is diagnostic; the repeat that makes it the headline needs a dev-PC session with an active output. The Q (p90 <= 5 s at RC-SIM) is not judged.

Invalid sessions: 1 of 90 (P, repetition 1, song `a25f2519`): no `t_play` in the session (`RC-EL-NO-T-PLAY`). The harness left the song 25 ms after line 1 was logged, before the next frame logged `t_play`; the P-warm session of the same song and repetitions 2 and 3 are valid (0.934 s, 0.950 s, 0.949 s). Harness cause, not a product defect; the harness now waits for both events. The session is counted in n and not in `defined` and is not replaced.

## 6. Per song

| Song id | Audio s | d_intro s | TL-K2.P ms (rep 1, 2, 3) | TL-K2.raw s (rep 1, 2, 3) | P-warm ms (rep 1, 2, 3) |
|---|---|---|---|---|---|
| `4ad31562` | 152 | 15.8 | 533, 516, 499 | 16.4, 16.4, 16.3 | 517, 534, 500 |
| `0563b2a8` | 183 | 1.4 | 633, 617, 617 | 2.1, 2.1, 2.1 | 617, 617, 617 |
| `84b4016a` | 185 | 2.4 | 633, 649, 633 | 3.0, 3.0, 3.0 | 665, 667, 634 |
| `f5ea9e88` | 186 | 3.1 | 583, 566, 583 | 3.7, 3.7, 3.7 | 567, 583, 566 |
| `18dbff98` | 195 | 1.0 | 650, 649, 683 | 1.6, 1.6, 1.7 | 649, 633, 650 |
| `cf6c9c69` | 197 | 37.8 | 250, 250, 233 | 38.0, 38.0, 38.0 | 249, 234, 250 |
| `d8dc1037` | 203 | 0.9 | 683, 666, 684 | 1.5, 1.5, 1.5 | 683, 683, 666 |
| `d5720ad9` | 205 | 15.9 | 250, 250, 251 | 16.2, 16.2, 16.2 | 267, 250, 250 |
| `b97c48d0` | 205 | 21.6 | 650, 650, 633 | 22.2, 22.2, 22.2 | 650, 633, 633 |
| `9994ce5d` | 222 | 10.1 | 783, 750, 750 | 10.9, 10.9, 10.9 | 750, 734, 750 |
| `9725fec8` | 222 | 2.2 | 700, 701, 700 | 3.0, 3.0, 3.0 | 749, 683, 683 |
| `f18f03fd` | 223 | 2.4 | 683, 699, 684 | 3.1, 3.1, 3.1 | 666, 684, 666 |
| `1d30cb6e` | 226 | 0.8 | 700, 700, 699 | 1.5, 1.5, 1.5 | 700, 732, 700 |
| `0800ebc9` | 227 | 18.4 | 299, 283, 284 | 18.7, 18.7, 18.7 | 300, 300, 300 |
| `99534494` | 233 | 14.4 | 717, 717, 716 | 15.1, 15.1, 15.1 | 717, 717, 717 |
| `361afc07` | 234 | 22.8 | 734, 733, 733 | 23.6, 23.6, 23.6 | 733, 783, 751 |
| `c515ac08` | 235 | 6.5 | 800, 767, 800 | 7.3, 7.3, 7.3 | 817, 784, 783 |
| `2408c96f` | 240 | 23.8 | 783, 750, 733 | 24.6, 24.6, 24.6 | 716, 733, 733 |
| `018d13ad` | 248 | 21.6 | 750, 783, 750 | 22.3, 22.4, 22.3 | 750, 767, 765 |
| `0727de9f` | 248 | 15.1 | 300, 299, 300 | 15.4, 15.4, 15.4 | 283, 283, 284 |
| `8ae83319` | 263 | 26.0 | 733, 717, 766 | 26.7, 26.7, 26.7 | 733, 733, 716 |
| `fdb1d23f` | 267 | 26.1 | 917, 883, 883 | 27.1, 27.0, 27.0 | 883, 884, 883 |
| `f43e4769` | 268 | 42.9 | 800, 833, 833 | 43.7, 43.7, 43.7 | 800, 817, 817 |
| `749516b4` | 268 | 0.9 | 818, 817, 816 | 1.7, 1.7, 1.7 | 834, 833, 834 |
| `b759d0c7` | 273 | 8.8 | 317, 334, 316 | 9.1, 9.2, 9.1 | 333, 317, 333 |
| `1b96c440` | 278 | 15.2 | 867, 867, 850 | 16.1, 16.1, 16.1 | 850, 834, 833 |
| `b2a156cc` | 284 | 1.3 | 883, 867, 883 | 2.2, 2.2, 2.2 | 883, 850, 885 |
| `a25f2519` | 286 | 38.6 | –, 934, 950 | –, 39.6, 39.6 | 949, 949, 999 |
| `b4bd5b07` | 289 | 9.1 | 950, 967, 933 | 10.0, 10.0, 10.0 | 966, 933, 934 |
| `514d487f` | 318 | 42.2 | 1000, 983, 1000 | 43.2, 43.2, 43.2 | 1016, 967, 967 |

Values are multiples of the 16.7 ms frame (`t_line1` is logged at presentation).

## 7. Defects

None in the product. D1 is a host condition (no active output on the dev PC while the job ran), not a product defect; the product started and played without a screen.

## 8. Credits

None proposed (ML-D08). ML-C4 stays as it is; this report is ML-E2 input for AC-P1 row 5 with the D1 limit.

## 9. Limits and residual bias

- Offscreen rendering (D1): the time from `t_sel` to the first presented frame is measured on gamescope's headless output, not on a display; presentation delay of a real compositor is not included.
- One host, one corpus of one owner (R-07); the corpus drive is exFAT on an external disk, and it made no difference once the file was evicted (decode-bound), so a slower medium is not covered.
- Mono silent microphone replay; a real microphone start (device open) is not part of the wait measured here.
- `t_play` validation has a 0.6 ms margin and an uncalibrated recorder offset (§4).
- No duet in the sample; the voice screen of a duet is counted as waiting by the definition but was not exercised.

## 10. Recompute (GOV-RV2)

```
# host; W = owner corpus wrapper (read-only mount), after product/build.sh --release (inside usn-dev)
W uv run --project tools --locked python -I product/tests/tlk2_product.py --run-id NEW_ID --reps 3 --validate 20 --display gamescope
# result: $USN_WORK_DIR/runs/NEW_ID/summary.json and sessions.jsonl (counts, ids, numbers)
# --display wayland|x11 runs the product in a window on the dev-PC session (needs an active output)
```
