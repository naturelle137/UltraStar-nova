---
id: ac-p2-start
evidence: ML-E4 (TL-K2.P in RC-SIM LC-1 on DS-GATE-C); AC-P2 row 4; no credit proposed (§7)
wp: WP-M3-04
traces: AC-P2 row 4, TL-K2.P, KPI-G09, KPI-G42, DS-GATE-C, LC-1, ML-C4, DR-M10, AT-02
date: 2026-12-10
commit: 0dd25ae (product and harness of the counted run)
---

# AC-P2 row 4: time to the first singable line of a prepared song, RC-SIM LC-1

Counts, song ids and numbers only; no title, artist, lyric or path. Per-session records and every RC-SIM run (valid or not) of the counted run: [ac-p2-start.json](ac-p2-start.json); raw run: `$USN_WORK_DIR/runs/job8436-tlk2c/`.

## 1. Verdict

| Threshold (TL-K2.P) | Result (n = 90 = 30 songs x 3; all defined) | Verdict |
|---|---|---|
| F: median <= 10 s | 1.344 s | **pass** |
| Q: p90 <= 5 s | 1.717 s (KPI-G09) | **pass** |

RC-SIM is uncalibrated (R-19); no claim about the real reference machine. RC-SIM-STRESS is not triggered: the margin to Q is 66 % (trigger below 20 %).

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| KPI block | TL-K2 v1 |
| Gate list / manifest | `gate-c/v1` (30 songs, manifest sha256 `69c49262…b6259`); corpus-v2 full manifest sha256 `2e906d39…4caa` |
| RC / LC | `rc-sim/0.2-uncalibrated`, LC-1: CPUs 2-5, ballast share 0.501, MemoryMax 12G, iGPU only (`MESA_VK_DEVICE_SELECT=8086:9bc5!`; gamescope selected the UHD Graphics 630) |
| Product | release build of 0dd25ae (`product/core` and `product/godot`), default view settings, player setup of #588 passed with its defaults |
| Harness | `product/tests/tlk2_product.py --rc-sim --reps 3 --validate 20` at 0dd25ae |
| Seeds | song order per repetition: `random.Random(20261206)` |
| Corpus access | read-only through the owner wrapper |

## 3. Procedure

As [tl-k2-product](tl-k2-product.md) §2 (one product process per repetition with the library imported and scanned; per song all files evicted from the page cache with `posix_fadvise(POSIX_FADV_DONTNEED)`, then chosen in the list; chosen again at once for P-warm), with these differences:

| Item | As run |
|---|---|
| Scope | validation and each repetition round are one `usn-rcsim run --lc LC-1` each: gamescope and product inside the scope, harness outside |
| Busy runs | a busy run is discarded whole and repeated (metrics.md §2.2 rule (b)) |
| Input devices | `/dev/input` hidden from the product (§6) |
| Selection | through the control interface; `t_sel` is that selection |

### 3.1 Display (deviation)

Nested gamescope with the **headless** backend, 1920x1080 at 60 Hz, instead of a visible window: frames are rendered on the iGPU and timed, but not scanned out to a display. Presentation delay of a real compositor output is not included. The margin to Q (3.3 s) is far larger than any such delay.

### 3.2 t_play validation at AT-02

| Quantity | Value |
|---|---|
| Valid sessions | 20 / 20 |
| Click onset at the sink monitor minus `t_play` | +2.1 ms to +7.5 ms, median +7.1 ms |
| Largest absolute offset | 7.5 ms against the 10 ms tolerance: **within tolerance** |

## 4. Result

| Quantity (s) | n | median | p90 (KPI-G09) |
|---|---|---|---|
| **TL-K2.P** | 90 | **1.344** | **1.717** |
| TL-K2.raw, P | 90 | 15.692 | 38.266 |
| TL-K2, P-warm (diagnostic) | 90 | 1.327 | 1.731 |
| TL-K2.raw, P-warm | 90 | 15.681 | 38.251 |

- Per-session TL-K2.P: 0.447 s to 1.911 s; spread within a song at most 99 ms. It grows with the audio length (the song is decoded before play). TL-K2.raw is dominated by the intro (`d_intro` 0.8 s to 42.9 s).
- Cold against warm: median paired difference 20 ms (range -57 ms to +93 ms).
- Line 1 was on screen before its first note in every session (preview at least 779 ms). No xrun, no load error, no duet, 0.0 of every audio file resident after eviction.
- Memory peak of a round's scope: at most 1.93 GB, no OOM kill (information only; TL-K8 is WP-M3-05).

### 4.1 Counted RC-SIM runs

| Run id | Host non-scope CPU, mean | CPUs 2-5 and siblings |
|---|---|---|
| `job8436-tlk2c-validate-1796923097395` | 0.56 % | 0.14 % |
| `job8436-tlk2c-round1-1796924538237` | 2.11 % | 0.32 % |
| `job8436-tlk2c-round2-1796937268777` | 1.32 % | 1.52 % |
| `job8436-tlk2c-round3-1796937393625` | 1.48 % | 1.66 % |

## 5. Runs not counted

| Run | Why not counted | Values (not evidence) |
|---|---|---|
| `job8436-tlk2` (f4df490) | `t_play` validation 10.7 ms > 10 ms: run invalid (§6 defect 1) | median 1.337 s, p90 1.688 s |
| `job8436-tlk2b` (ad63804) | `t_play` validation 12.3 ms (§6 defect 2); round 1: the product left through its menu during the library scan, at the second another job created a virtual gamepad (§6 defect 3; cause inferred from the logs) | none |
| `job8436-tlk2c`, 11 round attempts | busy (host non-scope 22 % to 57 %): 5 of round 1, 6 of round 2 | discarded by the harness |
| `job8436-trial` | 3-song trial of the harness | none |

## 6. Defects found and fixed in this WP

| # | Defect | Fix |
|---|---|---|
| 1 | `t_play` was stamped by the first 60 Hz frame that saw audio, not by the audio backend (TL-K2 definition). It entered TL-K2.P, since `t_line1 = t_play + d_intro` | `t_play` carries the time of the first output buffer |
| 2 | The event log keeps `t_ms` monotonic, so an event logged between that buffer and the next frame pushed `t_play` back | the pending `t_play` is written before any other event |
| 3 | Harness: the product reads every joypad of the host | `/dev/input` is hidden from it |
| 4 | Harness: a repeated validation run read the events of the discarded one | reads start at the current end of the log |

Values measured before fix 1 ([tl-k2-product](tl-k2-product.md), [exit-M2](exit-M2.md) §5.3) carry `t_play` late by up to one frame, so they are not too low; their verdicts stand.

## 7. Credits

None proposed. ML-C4 L4/L5 also need TL-K8 (WP-M3-05) and ML-C4 L3:full (WP-M3-08, ML-R1); this report is their TL-K2.P input.

## 8. Limits

- Display: §3.1. RC-SIM uncalibrated; the UHD 630 is not the reference iGPU (R-19).
- One host, one corpus of one owner (R-07); storage speed is not limited by the profile, and the corpus drive is the dev PC's external disk.
- Prepared songs here are classic songs; auto songs with cached artefacts (MD2) are not in DS-GATE-C.
- Microphone input is a silent WAV replay (AT-02); a real device open is not part of the wait.
- The monitor recorder's own capture latency is not calibrated.

## 9. Recompute (GOV-RV2)

```
# host; W = owner corpus wrapper, after product/build.sh --release
W uv run --project tools --locked python -I product/tests/tlk2_product.py --run-id NEW_ID --rc-sim --reps 3 --validate 20
# result: $USN_WORK_DIR/runs/NEW_ID/summary.json, sessions.jsonl, rounds.jsonl
```
