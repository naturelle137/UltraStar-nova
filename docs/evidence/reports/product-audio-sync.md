---
id: product-audio-sync
evidence: ML-E2 (TL-K5 at product ecc4d47, KPI-01 at product b169fb9, TL-K7 at product a7c9f94, measured with the product on DS-GATE-C); no credit proposed
wp: WP-M2-08, WP-M2-31
traces: DR-N19, DR-N21, TL-K5, TL-K7, KPI-01, DS-GATE-C, AC-P1 row 2, ML-C18 L2, ML-C1 L2, VM-02, VM-04
date: 2026-12-07
---

# TL-K5, TL-K7 and KPI-01 measured with the product on DS-GATE-C (WP-M2-08, WP-M2-31)

Ids only (song ids of [corpus-v2](../manifests/corpus-v2.jsonl) = ids of [gate-c-v1](../splits/gate-c-v1.json); no title, artist, lyric or path). Per-pass numbers: TL-K5 and KPI-01 in [product-audio-sync-rerun.json](product-audio-sync-rerun.json), TL-K7 in [product-audio-sync.json](product-audio-sync.json). Recordings, logs and per-run reports stay under `$USN_WORK_DIR/runs/` (run ids in the JSONs).

## 1. Result

| Item | Result |
|---|---|
| TL-K5 exposure | 2.012 h of DS-GATE-C playback (33 counted passes, all 30 songs; 3 passes are repeats): **meets** the exposure of the procedure (>= 2 h) |
| TL-K5 against F | **fail**: 21 events, 10.44 per hour (exact Poisson 95 % CI 6.5..16.0). Of these 20 are in play (9.94 per hour, CI 6.1..15.4; in 6 of the 33 passes, §4.3) and 1 is a stream-start event (0.50 per hour, §4.2). The in-play events alone fail F |
| TL-K7 song count | DS-FIX sync song (33 passes) and 30 DS-GATE-C songs: **meets** the procedure (sync song and >= 5 gate songs) |
| TL-K7 audio↔display against F | 14,096 of 14,097 gate markers measured, all within the window (offset −12.4..+55.9 ms); the one unmatched marker (song `9725fec8`, §5.1) leaves that song **not shown to pass**: tool verdict `incomplete`; no marker outside the window |
| TL-K7 audio↔scoring drift against F | at `a7c9f94`: **fail**, 3 of 30 songs above 25 ms (37.5, 36.8, 29.8 ms), the other 27 at most 15.0 ms. After the fix of [#472](https://github.com/naturelle137/UltraStar-nova/issues/472) the 3 songs re-measured in RC-SIM (§5.4) have 0.007..0.031 ms; the other 27 are not re-measured |
| KPI-01 (software path, AT-02) | RTL 10 sessions × 20 stimuli: mean 42.72 ms, SD 0.019 ms; FB 200/200 matched, median 44.9 ms, p95 56.0 ms (§6); output stream 1024 frames (§6); no device path |
| AC-P1 row 2 | **not met** (TL-K5 F fails; TL-K7 F not shown) |
| Credit | **none proposed** (§8) |
| Defect issue | [#510](https://github.com/naturelle137/UltraStar-nova/issues/510) dropouts in play under background host load |

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / maturity-levels.md | At each measured product commit: TL-K5 (`ecc4d47`) 0.13 / 0.16; KPI-01 (`b169fb9`) 0.13 / 0.16; TL-K7 §5.1..5.3 (`a7c9f94`) 0.12 / 0.14; §5.4 (`5e3801b`) 0.12 / 0.16. TL-K5 v1, TL-K7 v1, KPI-01 v1 |
| Split / gate list | none / gate-c/v1 (file sha256 `5ba96e14…`), corpus manifest sha256 `69c49262…` (checked against the gate file at run start) |
| RC / LC | RC-DEV (dev PC, host, unrestricted; no RC-SIM, no calibration stamp applies). LC-1 as far as the host allows: full song, lyrics and notes, microphone capture on a device, live pitch, scoring (§3, §9) |
| Product commit | TL-K5: `ecc4d47f6ef6` (main with #494; release library built from it, `product/build.sh --release`, Godot 4.7.2; the run reports stamp the checkout head `ecc4d47f6ef6` or `e67523d89eeb`, which do not differ in `product/` or `tools/`). KPI-01: `b169fb944e8a` (main after #474, 1024-frame output buffer). TL-K7 (§5.1..5.3): `a7c9f94b1662`; §5.4: `5e3801bd6201` |
| Tools | TL-K5: `usn-productrun` as at `ecc4d47`; source (3) re-analysed from the stored capture logs with `usn.dropouts` as at `c944e65` (#508). KPI-01: `b169fb9`; TL-K7: `a7c9f94`. Prototype assumptions P-1..P-7 of their docstrings apply (§9) |
| Methods | TL-K5: `usn-productrun --song <gate .txt> --skip rtl --skip fb` (1 gate song and one sync song pass per run); KPI-01: `usn-productrun --sessions 10 --stimuli 20`; AT-02 two private null sinks, host PipeWire 1.6.11 |
| Display | nested headless gamescope 1920×1080 at 60 Hz (AMD RX 6900 XT, Mesa radeonsi) |
| Seeds | none |
| Corpus access | read-only through the owner wrapper (M1-R1); marked 48 kHz copies of the songs only under `USN_WORK_DIR` |

## 3. Procedure as run, and deviations

1. TL-K5 window 2026-12-07 07:26..15:10 (host reboot at 09:44 between two valid runs). The other agent jobs and the desktop session kept running (metrics.md §2.2: no job exclusivity); a run was started only after a 30 s sample of host CPU use of at most 10 % (6 % for the earliest runs). Non-run CPU use = host CPU use minus the CPU time of the run's own scope (cgroup `cpu.stat`), 5 s samples. A run is **valid** iff its average is at most 10 % (metrics.md §2.2 host hygiene, used as the meaning of "quiet host" for RC-DEV, an assumption). Of 51 runs 33 are valid (3.0..9.6 %), 18 rejected (§7).
2. A pass counts iff its run is valid and the pass played to `song.end`. Events in the first second after `t_play` are stream-start events (§4.2).
3. Run order: gate list order, one song per run, an invalid run repeated at once; then 3 repeat passes of the first songs to reach 2 h. TL-K7 and KPI-01 runs: §5, §6 (KPI-01 with the other agent jobs frozen).

4. **No visible window.** The display was the nested headless gamescope (during the TL-K7 and KPI-01 runs the desktop session had no active output: `wl_output` absent, a window presents about 1 frame/s). A PATH shim raised its output from the tool's 1280×720 to 1920×1080 (60 Hz); no tool or product code changed. Present times are those of the product's frame loop inside that compositor (frame period 16.68 ms stated in every trace); they are not scan-out times of a physical display.
5. The product played a 48 kHz mono copy of each corpus song (music at 0.25, a click at every note start of voice 0), decoded by the host ffmpeg (prototype assumption P-2 of `usn.productrun`); the product's own MP3/FLAC decoder is not in this path. The song audio is therefore not the corpus file itself.
6. AT-02 only: output captured from the sink monitor, microphone = a PipeWire source fed with injected tones. **No device path:** converters, device buffers and real round-trip latency are not measured (AT-03 not available, OQ-18).

## 3a. Control of the measurement chain (no product)

pw-cat plays the rendered reference of four gate songs (0.256 h, host non-run CPU 0.7..1.4 %) into a private null sink; two independent recorders (the one of `usn.productrun`) record its monitor; `usn.dropouts` aligns both. Result: **0 events in all 8 recordings**. Recorder, sink and alignment do not generate the events of §4; limit: pw-cat, not the product's cpal stream, plays.

## 4. TL-K5

### 4.1 Totals

| Quantity | Counted passes (valid runs) |
|---|---|
| Passes / songs | 33 / 30 |
| Exposure | 2.012 h |
| Events at stream start | 1 (0.50 per hour, CI 0.01..2.8) |
| Events in play | 20 (9.94 per hour, CI 6.1..15.4) |
| Rate, all events | 10.44 per hour; CI 6.5..16.0 (95 %, exact) |
| Entries per source before de-duplication | backend xrun 37, captured output 15, capture timestamps 20 |
| Verdict | fail |

DS-FIX sync song (33 valid runs, 0.086 h): 3 stream-start events, no event in play. Events in the captured output of the counted gate passes: 11 discontinuities, 3 dropouts of 5.333 ms, 1 of 16 ms. The product requests 1024 frames for the output stream (#474); the capture stream stays at the server default of 256 frames. RC-SIM-STRESS: not run (metrics.md §2.1 triggers it only for RC-SIM results; none here).

### 4.2 Stream-start events

One of 33 counted passes has a stream-start event: one product `xrun` 34 ms after `t_play`, no event in the captured output. The start burst of the capture stream (several buffers with one `capture_ns`) raises no event in the other passes (#494 in the product, #508 in the tool).

### 4.3 In-play events

All 20 in-play events lie in 6 of the 33 counted passes. All 6 carry product `xrun` events, 5 also events in the captured output. Per pass:

| Song id (prefix) | Events in play | Non-run CPU mean / peak 5 s (%) |
|---|---|---|
| `99534494befe` | 6 | 8.8 / 55.8 |
| `b4bd5b07a96c` | 5 | 6.8 / 57.4 |
| `1b96c440fd3c` | 3 | 9.6 / 27.7 |
| `2408c96face5` | 3 | 8.7 / 16.6 |
| `1d30cb6e0311` | 2 | 8.8 / 18.8 |
| `361afc076bbc` | 1 | 7.1 / 15.4 |

The other 27 passes (1.61 h, peaks up to 21.8 %) have no event in play. The peaks of the two groups overlap, so no load threshold separates them, and no event is subtracted from the verdict. The cause is not isolated ([#510](https://github.com/naturelle137/UltraStar-nova/issues/510)).

## 5. TL-K7

Markers: note starts of voice 0. Audio timeline: click onsets in the output capture; display timeline: presentation timestamps of the product trace; scoring timeline: injected tones (one per second) against the product's `onset_detected` positions. Resolution 1 ms; presentation-timestamp uncertainty ±16.7 ms (one frame), inherited by every offset.

### 5.1 Audio↔display

| Item | DS-FIX sync song | DS-GATE-C |
|---|---|---|
| Passes / markers measured | 33 / 330 of 330 | 33 / 14,096 of 14,097 |
| Offset min..max (ms, + = audio ahead of picture) | −5.3..+28.1 | −12.4..+55.9 |
| Every event inside the F window | yes (33 of 33 passes) | yes for all measured events; 1 marker unmatched |

The unmatched marker (marker 554 of song `9725fec8d765`) has an audio onset and no matching display event; its pass is not shown to pass. No marker lay outside the window. Accumulated display drift per pass (regression slope × duration, reported only): at most 25.7 ms.

### 5.2 Audio↔scoring drift

7,238 of 7,238 injected tones matched in the gate passes. Accumulated drift per song: median 0.04 ms; 27 of 30 songs at most 15.0 ms; `0727de9fab06` 37.5 ms, `8ae83319c6ab` 36.8 ms, `18dbff982b78` 29.8 ms (steps in the offset, [#472](https://github.com/naturelle137/UltraStar-nova/issues/472)). The sync song gives 0.014 ms in all 33 passes.

### 5.3 Per gate song

| Song id (prefix) | Passes | Exposure h | Display offset min..max ms | Markers matched | Scoring drift ms (max over passes) |
|---|---|---|---|---|---|
| `018d13ad20a4` | 2 | 0.1321 | -7.2..34.2 | 912/912 | 8.0 |
| `0563b2a8d8ca` | 2 | 0.1005 | -7.5..26.6 | 852/852 | 0.0 |
| `0727de9fab06` | 2 | 0.1241 | -8.8..28.7 | 1100/1100 | 37.5 |
| `0800ebc96e7b` | 1 | 0.0593 | -6.2..55.9 | 629/629 | 4.9 |
| `18dbff982b78` | 1 | 0.0532 | -5.4..26.6 | 393/393 | 29.8 |
| `1b96c440fd3c` | 1 | 0.0734 | -2.8..26.0 | 453/453 | 0.0 |
| `1d30cb6e0311` | 1 | 0.0625 | -7.0..29.6 | 658/658 | 12.5 |
| `2408c96face5` | 1 | 0.0606 | -5.8..25.5 | 356/356 | 0.0 |
| `361afc076bbc` | 1 | 0.0624 | -8.4..24.1 | 451/451 | 0.0 |
| `4ad315626228` | 1 | 0.0343 | -3.9..25.1 | 478/478 | 0.1 |
| `514d487fd0d3` | 1 | 0.0840 | -2.0..28.2 | 420/420 | 0.0 |
| `749516b45fd1` | 1 | 0.0707 | -3.2..28.6 | 402/402 | 0.0 |
| `84b4016a9f57` | 1 | 0.0495 | -4.3..26.6 | 280/280 | 0.1 |
| `8ae83319c6ab` | 1 | 0.0686 | -6.1..24.6 | 365/365 | 36.8 |
| `9725fec8d765` | 1 | 0.0578 | -7.2..42.3 | 599/600 | 10.0 |
| `99534494befe` | 1 | 0.0628 | -4.4..28.0 | 248/248 | 0.1 |
| `9994ce5d5f5b` | 1 | 0.0584 | -5.7..25.5 | 422/422 | 0.0 |
| `a25f25198728` | 1 | 0.0787 | -7.9..24.5 | 595/595 | 0.0 |
| `b2a156ccba6e` | 1 | 0.0770 | -6.9..34.2 | 743/743 | 15.0 |
| `b4bd5b07a96c` | 1 | 0.0778 | -6.1..24.9 | 452/452 | 0.0 |
| `b759d0c7fcd1` | 1 | 0.0696 | -4.6..27.6 | 338/338 | 0.0 |
| `b97c48d01326` | 1 | 0.0537 | -6.0..26.0 | 390/390 | 0.0 |
| `c515ac087a02` | 1 | 0.0593 | -12.4..20.7 | 491/491 | 0.0 |
| `cf6c9c692d2d` | 1 | 0.0489 | -8.4..24.0 | 221/221 | 0.0 |
| `d5720ad9b7ba` | 1 | 0.0537 | -5.9..23.8 | 292/292 | 0.0 |
| `d8dc103780ad` | 1 | 0.0411 | -5.1..27.6 | 185/185 | 0.1 |
| `f18f03fd4a26` | 1 | 0.0546 | -9.3..27.2 | 334/334 | 4.6 |
| `f43e47697cab` | 1 | 0.0616 | -2.5..29.2 | 253/253 | 0.0 |
| `f5ea9e88837a` | 1 | 0.0483 | -3.5..25.7 | 231/231 | 0.0 |
| `fdb1d23f87f6` | 1 | 0.0733 | -3.4..28.4 | 553/553 | 7.1 |

Drift and offsets: per pass (product `a7c9f94`).

### 5.4 Scoring drift of the 3 failing songs after the capture-clock fix (#472)

| Item | Value |
|---|---|
| Product commit | `5e3801bd6201` |
| Run | `productrun-20261206T085140-cfe6ee` inside RC-SIM (`usn-rcsim run --lc LC-1 --no-ballast`, run `rcsim-20261206T074959Z-2900939`, profile `rc-sim/0.2-uncalibrated`): valid, non-scope host CPU 3.17 %, no violation |
| Command | `usn-productrun --song <3 gate .txt> --display headless --skip rtl --skip fb`: the sync song and the 3 songs, one pass each |
| Result | all 3 songs: accumulated scoring drift **at most 0.031 ms** (F: 25 ms): met |

| Song id (prefix) | Markers matched (display) | Injected tones matched | Scoring drift ms |
|---|---|---|---|
| `0727de9fab06` | 550/550 | 223 | 0.031 |
| `8ae83319c6ab` | 365/365 | 247 | 0.010 |
| `18dbff982b78` | 393/393 | 191 | 0.007 |

Sync song: 0.014 ms. Limits: single pass per song; headless display (the nested gamescope refused to start inside the tool sandbox, `/tmp/.X11-unix` ownership), so display offsets of this run (at most 22.6 ms in magnitude) are not reported against F; the other 27 songs are not re-measured; RC-SIM profile uncalibrated. Per-run JSON stays under `$USN_WORK_DIR/runs/`. TL-K7 as a whole keeps "not shown to pass" through song `9725fec8` (§5.1).

## 6. KPI-01 (software path)

One run (`productrun-20261207T033817-fe81dd`, valid, product `b169fb9`, other jobs frozen), product restarted for every session. `pw-dump` during a pass shows the product's output stream at `node.latency 1024/48000` and no latency request on its capture stream.

| Quantity | Value | Sessions / stimuli |
|---|---|---|
| KPI-01.RTL (calibration offset, software loopback: product microphone = output monitor) | mean 42.72 ms, SD 0.019 ms; per-session 42.69..42.76 ms | 10 sessions × 20 stimuli, no failed session |
| KPI-01.FB (injected tone → first pitch-indicator update of the presentation trace) | median 44.9 ms, p95 56.0 ms | 10 sessions, 200 of 200 stimuli matched |

AT-02 limits: RTL is the software path only (no converters, no device buffers, no driver latency); the larger output buffer does not show in it (null sink, 42.7 ms as with 256 frames), so its latency cost on a real device (about 16 ms more buffering at 48 kHz) is unmeasured. FB timestamps are those of the product's frame loop in a headless compositor with ±16.7 ms uncertainty. Real-device latency stays unmeasured (AT-03, OQ-18). These are measured values; KPI-01 has no F at L1/L2 ("reported").

## 7. Invalid runs (not counted)

18 TL-K5 runs averaged more than 10 % non-run CPU use (10.3..35.4 %) and were repeated. Their gate passes (1.146 h) hold 557 events in play in 14 passes and 3 at stream start; they are in no total. One earlier attempt (5 songs in one run, headless display, 37 % non-run CPU) is rejected the same way. Run ids and CPU figures: `runs` and `excluded_attempt` of [product-audio-sync-rerun.json](product-audio-sync-rerun.json).

## 8. Credit proposal (GOV-RV2: none proposed)

| Level | Condition (maturity-levels.md) | Status | Unmet |
|---|---|---|---|
| ML-C18 L2 | TL-K5 ≥F; latency measured (KPI-01); compensation concept | KPI-01 measured (§6, at `b169fb9`); TL-K5 F **fails** (in play, §4.3) | TL-K5 F ([#510](https://github.com/naturelle137/UltraStar-nova/issues/510)); ML-C18 is L0 today, so L1 evidence is also open (ML-R1) |
| ML-C1 L2 | TL-K7, TL-K5 ≥F over whole songs | TL-K5 F fails; TL-K7 scoring drift of the 3 failing songs within F after the fix (§5.4), display not shown for one song | TL-K5 F ([#510](https://github.com/naturelle137/UltraStar-nova/issues/510)), TL-K7 display for song `9725fec8` |
| ML-C1 L3 | L2 plus product flow and CI timeline test | ML-R1: L2 not credited | ML-C1 L2 |

ML-D dependencies of these rows: ML-D02 (c) (ML-C23 ≥ L1 and a frozen gate list) holds; ML-D05 (ML-C5 L1 for ML-C1 L1) holds. ML-D23 (ML-C18 L2 before ML-C1, ML-C2, ML-C3 L4) is unmet and stays so until ML-C18 L2. The L2 clause "every third-party component used passes licence admission, technology choice recorded" was not assessed here, since the KPI condition already fails. This report claims no maturity level and no exit; the PR is not a credit PR.

## 9. Limits

- Host noise: TL-K5 ran beside other agent jobs and an interactive desktop session. Validity is the 10 % average non-run CPU figure (§3); a valid run can still contain a short load peak (§4.3).
- No physical display, no device path (§3 items 4, 6). Headless present times, a 48 kHz mono copy of the song audio, and prototype assumptions P-1..P-7 of the tools (clock placement, constant lag per recording of up to one recorder chunk of about 21 ms, TL-K7 audio markers by injected clicks) apply.
- TL-K5 sources: the product event log and the capture log of one session per pass; output events by alignment with the rendered reference (tolerance 0.002 full scale).
- RC-DEV evidence only: no claim for RC-SIM, the reference platform or Q.
- Tools: the run driver (host sampling, run order) and the aggregation of per-run reports into the JSONs (events and exposures added per metrics.md; stream-start = first second after `t_play`) are scripts kept outside the repository. The rerun JSON holds the per-pass numbers needed to recompute totals and verdicts with `usn.syncdrop.tl_k5`. Source (3) re-analysis: the reconstruction reproduced the recorded counts of the run-time tool per pass; for one pass of a rejected run with an output event at stream start the run-time start count is kept.

## 10. Regeneration

On the host with a quiet PipeWire, `W` = owner corpus wrapper (M1-R1), from the repository root at `ecc4d47` (KPI-01: `b169fb9`; TL-K7: `a7c9f94`):

```sh
product/build.sh --release
# TL-K5, one song per run: gamescope shim (output 1920x1080) first in PATH
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --song <gate-c/v1 .txt> --skip rtl --skip fb
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --sessions 10 --stimuli 20
```

Events and exposures of the counted runs add; a run counts only when its non-run CPU use is at most 10 %. TL-K5 source (3) is that of `usn.dropouts` at `c944e65` or later.
