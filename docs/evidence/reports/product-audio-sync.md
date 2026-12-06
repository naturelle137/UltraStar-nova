---
id: product-audio-sync
evidence: ML-E2 (TL-K5, TL-K7, KPI-01 measured with the product on DS-GATE-C); no credit proposed
wp: WP-M2-08
traces: DR-N19, DR-N21, TL-K5, TL-K7, KPI-01, DS-GATE-C, AC-P1 row 2, ML-C18 L2, ML-C1 L2, VM-02, VM-04
date: 2026-12-06
---

# TL-K5, TL-K7 and KPI-01 measured with the product on DS-GATE-C (WP-M2-08)

Ids only (song ids of [corpus-v2](../manifests/corpus-v2.jsonl) = ids of [gate-c-v1](../splits/gate-c-v1.json); no title, artist, lyric or path). Per-pass numbers: [product-audio-sync.json](product-audio-sync.json). Recordings, logs and per-run reports stay under `$USN_WORK_DIR/runs/` (run ids in the JSON; `job7654/runs.jsonl` is the run ledger).

## 1. Result

| Item | Result |
|---|---|
| TL-K5 exposure | 2.012 h of DS-GATE-C playback (33 counted passes, all 30 songs): **meets** the exposure of the procedure (>= 2 h) |
| TL-K5 against F | **fail**: 51 events, 25.3 per hour (exact Poisson 95 % CI 18.9..33.3). Without the 27 stream-start events (§4.2): 24 events, 11.9 per hour (CI 7.6..17.7): fail as well |
| TL-K7 song count | DS-FIX sync song (33 passes) and 30 DS-GATE-C songs: **meets** the procedure (sync song and >= 5 gate songs) |
| TL-K7 audio↔display against F | 14,096 of 14,097 gate markers measured, all within the window (offset −12.4..+55.9 ms); the one unmatched marker (song `9725fec8`, §5.1) leaves that song **not shown to pass**: tool verdict `incomplete`; no marker outside the window |
| TL-K7 audio↔scoring drift against F | at `a7c9f94`: **fail**, 3 of 30 songs above 25 ms (37.5, 36.8, 29.8 ms), the other 27 at most 15.0 ms. After the fix of [#472](https://github.com/naturelle137/UltraStar-nova/issues/472) the 3 songs re-measured in RC-SIM (§5.4) have 0.007..0.031 ms; the other 27 are not re-measured |
| KPI-01 (software path, AT-02) | RTL 10 sessions × 20 stimuli: mean 42.79 ms, SD 0.032 ms; FB 200/200 matched, median 50.7 ms, p95 65.3 ms (§6); no device path |
| AC-P1 row 2 | **not met** (TL-K5 F and TL-K7 F fail) |
| Credit | **none proposed** (§8) |
| Defect issues | [#470](https://github.com/naturelle137/UltraStar-nova/issues/470) in-play dropouts, [#471](https://github.com/naturelle137/UltraStar-nova/issues/471) capture stamps at stream start, [#472](https://github.com/naturelle137/UltraStar-nova/issues/472) scoring drift steps |

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / maturity-levels.md | 0.12 (unchanged between the product commit and this report; TL-K5 v1, TL-K7 v1, KPI-01 v1) / 0.14 at the product commit |
| Split / gate list | none / gate-c/v1 (file sha256 `5ba96e14…`), corpus manifest sha256 `69c49262…` (checked against the gate file at run start) |
| RC / LC | RC-DEV (dev PC, host, unrestricted; no RC-SIM, no calibration stamp applies). LC-1 as far as the host allows: full song, lyrics and notes, microphone capture on a device, live pitch, scoring (§3, §9) |
| Product commit | `a7c9f94b1662` (worktree clean for every run; `product/build.sh --release`, Godot 4.7.2) |
| Tools | `usn-productrun` and `usn.dropouts` as at `a7c9f94`; prototype assumptions P-1..P-7 of their docstrings apply (§9) |
| Methods | `usn-productrun --song <gate .txt> --skip rtl --skip fb` per song (one run = sync song pass + one song pass), then `usn-productrun --sessions 10 --stimuli 20`; AT-02 two private null sinks, host PipeWire 1.6.11 |
| Display | nested headless gamescope 1920×1080 at 60 Hz (AMD RX 6900 XT, Mesa radeonsi) |
| Seeds | none |
| Corpus access | read-only through the owner wrapper (M1-R1); marked 48 kHz copies of the songs only under `USN_WORK_DIR` |

## 3. Procedure as run, and deviations

1. Every run started only after the host's total CPU use averaged at most 8 % of its 20 CPUs over 30 s. Non-run CPU use = host CPU use minus the CPU time of the run's own scope (cgroup `cpu.stat`), averaged over the run. A run is **valid** iff that figure is at most 10 % (the figure of metrics.md §2.2 host hygiene; used here as the meaning of "quiet host" for RC-DEV, an assumption: §2.2 itself defines it for RC-SIM). Valid runs: 34 of 49 (33 song runs and the KPI-01 run); non-run CPU use of the valid runs: 0.54..9.06 %, mean 3.5 %. Other HQ jobs ran throughout; no job was stopped or frozen.
2. A song run counts for TL-K5 and TL-K7 iff valid and both passes (sync song, gate song) played to `song.end`. Invalid runs were repeated; the 15 invalid runs (§7) are not counted.
3. All 30 songs once, then three repeats (`018d13ad20a4`, `0563b2a8d8ca`, `0727de9fab06`) until the gate exposure reached 2 h. TL-K5 exposure counts gate songs only (the DS-FIX sync passes, 0.086 h, are reported separately and not added).
4. **No visible window.** The desktop session has no active output (`wl_output` absent; a window presents about 1 frame/s), so the display was the nested headless gamescope. A PATH shim raised its output from the tool's 1280×720 to 1920×1080 (60 Hz); no tool or product code changed. Present times are those of the product's frame loop inside that compositor (frame period 16.68 ms stated in every trace); they are not scan-out times of a physical display.
5. The product played a 48 kHz mono copy of each corpus song (music at 0.25, a click at every note start of voice 0), decoded by the host ffmpeg (prototype assumption P-2 of `usn.productrun`); the product's own MP3/FLAC decoder is not in this path. The song audio is therefore not the corpus file itself.
6. AT-02 only: output captured from the sink monitor, microphone = a PipeWire source fed with injected tones. **No device path:** converters, device buffers and real round-trip latency are not measured (AT-03 not available, OQ-18).

## 3a. Control of the measurement chain (no product)

pw-cat plays the rendered reference of four gate songs (0.256 h, host non-run CPU 0.7..1.4 %) into a private null sink; two independent recorders (the one of `usn.productrun`) record its monitor; `usn.dropouts` aligns both. Result: **0 events in all 8 recordings**. Recorder, sink and alignment do not generate the events of §4; limit: pw-cat, not the product's cpal stream, plays.

## 4. TL-K5

### 4.1 Totals

| Quantity | Value |
|---|---|
| Counted passes / songs | 33 / 30 |
| Exposure | 2.0119 h |
| Events (union, 100 ms merged) | 51 |
| Rate | 25.35 per hour; CI 18.87..33.33 (95 %, exact) |
| Per source before merging | backend xruns 8, captured output 17, capture buffer timestamps 61 |
| Verdict | fail |
| DS-FIX sync song (33 passes, 0.0856 h, reported separately) | 27 events, all at stream start (§4.2); no in-play event |

Events in play: 24 in 10 of 33 passes; at stream start: 27 in 27 passes; 3 passes have 0 events. Event kinds in the captured output (gate passes): dropout (5.333 ms of silence inserted) 7, discontinuity −5.333 ms 5, discontinuity 0 ms 4, discontinuity −10.667 ms 1: one or two 256-frame buffers each. Backend xruns are rare against them: the product counts a callback gap only above 2.5 × the buffer, so a one-buffer slip is not seen by it ([#470](https://github.com/naturelle137/UltraStar-nova/issues/470)).

### 4.2 Stream-start events

The first capture buffers of a stream share one `capture_ns`; `usn.dropouts` counts the zero interval as a discontinuity at `t_play`. Audio loss is not shown there (source 2 has no event). Reported inside the totals above, as the procedure reads; the diagnostic without them is in §1. Decision and fix: [#471](https://github.com/naturelle137/UltraStar-nova/issues/471).

### 4.3 Load dependence (post hoc, not part of the procedure)

Counted passes by the host's non-run CPU use: at most 5 %: 1.41 h, 2 in-play events; above 5 % up to 10 %: 0.60 h, 22 in-play events. Rejected runs (§7): up to 191 events in one pass at 16..48 % non-run CPU. The control (§3a) at the same hygiene shows none. A run on a host with the other jobs stopped would give the value without this load; it was not made.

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

| Song id (prefix) | Passes | Exposure h | TL-K5 events (at start / in play) | Display offset min..max ms | Markers matched | Scoring drift ms (max over passes) |
|---|---|---|---|---|---|---|
| `018d13ad20a4` | 2 | 0.1321 | 6 (1 / 5) | -7.2..34.2 | 912/912 | 8.0 |
| `0563b2a8d8ca` | 2 | 0.1005 | 2 (2 / 0) | -7.5..26.6 | 852/852 | 0.0 |
| `0727de9fab06` | 2 | 0.1241 | 2 (2 / 0) | -8.8..28.7 | 1100/1100 | 37.5 |
| `0800ebc96e7b` | 1 | 0.0593 | 5 (1 / 4) | -6.2..55.9 | 629/629 | 4.9 |
| `18dbff982b78` | 1 | 0.0532 | 3 (0 / 3) | -5.4..26.6 | 393/393 | 29.8 |
| `1b96c440fd3c` | 1 | 0.0734 | 0 (0 / 0) | -2.8..26.0 | 453/453 | 0.0 |
| `1d30cb6e0311` | 1 | 0.0625 | 5 (1 / 4) | -7.0..29.6 | 658/658 | 12.5 |
| `2408c96face5` | 1 | 0.0606 | 1 (1 / 0) | -5.8..25.5 | 356/356 | 0.0 |
| `361afc076bbc` | 1 | 0.0624 | 1 (1 / 0) | -8.4..24.1 | 451/451 | 0.0 |
| `4ad315626228` | 1 | 0.0343 | 0 (0 / 0) | -3.9..25.1 | 478/478 | 0.1 |
| `514d487fd0d3` | 1 | 0.0840 | 1 (1 / 0) | -2.0..28.2 | 420/420 | 0.0 |
| `749516b45fd1` | 1 | 0.0707 | 1 (1 / 0) | -3.2..28.6 | 402/402 | 0.0 |
| `84b4016a9f57` | 1 | 0.0495 | 1 (1 / 0) | -4.3..26.6 | 280/280 | 0.1 |
| `8ae83319c6ab` | 1 | 0.0686 | 2 (1 / 1) | -6.1..24.6 | 365/365 | 36.8 |
| `9725fec8d765` | 1 | 0.0578 | 3 (1 / 2) | -7.2..42.3 | 599/600 | 10.0 |
| `99534494befe` | 1 | 0.0628 | 1 (1 / 0) | -4.4..28.0 | 248/248 | 0.1 |
| `9994ce5d5f5b` | 1 | 0.0584 | 1 (1 / 0) | -5.7..25.5 | 422/422 | 0.0 |
| `a25f25198728` | 1 | 0.0787 | 1 (1 / 0) | -7.9..24.5 | 595/595 | 0.0 |
| `b2a156ccba6e` | 1 | 0.0770 | 3 (1 / 2) | -6.9..34.2 | 743/743 | 15.0 |
| `b4bd5b07a96c` | 1 | 0.0778 | 1 (1 / 0) | -6.1..24.9 | 452/452 | 0.0 |
| `b759d0c7fcd1` | 1 | 0.0696 | 1 (1 / 0) | -4.6..27.6 | 338/338 | 0.0 |
| `b97c48d01326` | 1 | 0.0537 | 1 (1 / 0) | -6.0..26.0 | 390/390 | 0.0 |
| `c515ac087a02` | 1 | 0.0593 | 1 (1 / 0) | -12.4..20.7 | 491/491 | 0.0 |
| `cf6c9c692d2d` | 1 | 0.0489 | 0 (0 / 0) | -8.4..24.0 | 221/221 | 0.0 |
| `d5720ad9b7ba` | 1 | 0.0537 | 1 (1 / 0) | -5.9..23.8 | 292/292 | 0.0 |
| `d8dc103780ad` | 1 | 0.0411 | 1 (1 / 0) | -5.1..27.6 | 185/185 | 0.1 |
| `f18f03fd4a26` | 1 | 0.0546 | 3 (1 / 2) | -9.3..27.2 | 334/334 | 4.6 |
| `f43e47697cab` | 1 | 0.0616 | 1 (0 / 1) | -2.5..29.2 | 253/253 | 0.0 |
| `f5ea9e88837a` | 1 | 0.0483 | 1 (1 / 0) | -3.5..25.7 | 231/231 | 0.0 |
| `fdb1d23f87f6` | 1 | 0.0733 | 1 (1 / 0) | -3.4..28.4 | 553/553 | 7.1 |

Events: union per pass, summed over the passes of the song. Drift and offsets: per pass.

### 5.4 Scoring drift of the 3 failing songs after the capture-clock fix (#472)

| Item | Value |
|---|---|
| Product commit | `5e3801bd6201` (contains the fix of [#472](https://github.com/naturelle137/UltraStar-nova/issues/472), PR #473; `product/build.sh --release`) |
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

One run (`productrun-20261206T063702-7a1225`, valid, non-run CPU 0.62 %), product restarted for every session.

| Quantity | Value | Sessions / stimuli |
|---|---|---|
| KPI-01.RTL (calibration offset, software loopback: product microphone = output monitor) | mean 42.79 ms, SD 0.032 ms; per-session 42.74..42.83 ms | 10 sessions × 20 stimuli, no failed session |
| KPI-01.FB (injected tone → first pitch-indicator update of the presentation trace) | median 50.7 ms, p95 65.3 ms | 10 sessions, 200 of 200 stimuli matched |

AT-02 limits: RTL is the software path only (no converters, no device buffers, no driver latency); FB timestamps are those of the product's frame loop in a headless compositor with ±16.7 ms uncertainty. Real-device latency stays unmeasured (AT-03, OQ-18). These are measured values; KPI-01 has no F at L1/L2 ("reported").

## 7. Invalid runs (not counted)

15 song runs exceeded 10 % non-run CPU use; ids and figures in the JSON (`invalid_runs`): `2408c96face5` ×5 (15.8..48.3 %), `d8dc103780ad` ×7 (11.6..48.7 %), `749516b45fd1` (31.5 %), `f43e47697cab` (11.3 %), `0563b2a8d8ca` (17.9 %). Their in-play events (0..191 per pass) are not in any total. One earlier smoke run at host load 20 gave an unalignable capture and is not in the ledger.

## 8. Credit proposal (GOV-RV2: none proposed)

| Level | Condition (maturity-levels.md) | Status | Unmet |
|---|---|---|---|
| ML-C18 L2 | TL-K5 ≥F; latency measured (KPI-01); compensation concept | KPI-01 measured (§6); TL-K5 F **fails** | TL-K5 F ([#470](https://github.com/naturelle137/UltraStar-nova/issues/470)); ML-C18 is L0 today, so L1 evidence is also open (ML-R1) |
| ML-C1 L2 | TL-K7, TL-K5 ≥F over whole songs | TL-K5 F fails; TL-K7 scoring drift of the 3 failing songs within F after the fix (§5.4), display not shown for one song | TL-K5 F ([#470](https://github.com/naturelle137/UltraStar-nova/issues/470)), TL-K7 display for song `9725fec8` |
| ML-C1 L3 | L2 plus product flow and CI timeline test | ML-R1: L2 not credited | ML-C1 L2 |

ML-D dependencies of these rows: ML-D02 (c) (ML-C23 ≥ L1 and a frozen gate list) holds; ML-D05 (ML-C5 L1 for ML-C1 L1) holds. ML-D23 (ML-C18 L2 before ML-C1, ML-C2, ML-C3 L4) is unmet and stays so until ML-C18 L2. The L2 clause "every third-party component used passes licence admission, technology choice recorded" was not assessed here, since the KPI condition already fails. This report claims no maturity level and no exit; the PR is not a credit PR.

## 9. Limits

- Host noise: other jobs ran throughout; validity is the 10 % non-run CPU figure (§3), and the in-play dropout count depends on it (§4.3). The result is the product under that load, not under an idle host.
- No physical display, no device path (§3 items 4, 6). Headless present times, a 48 kHz mono copy of the song audio, and prototype assumptions P-1..P-7 of the tools (clock placement, constant lag per recording of up to one recorder chunk of about 21 ms, TL-K7 audio markers by injected clicks) apply.
- TL-K5 sources: the product event log and the capture log of one session per pass; output events by alignment with the rendered reference (tolerance 0.002 full scale).
- RC-DEV evidence only: no claim for RC-SIM, the reference platform or Q.
- Tools: the aggregation of per-run reports into the JSON (events added, exposures added per metrics.md) used a script kept outside the repository; the JSON holds every per-pass number needed to recompute totals and verdicts with `usn.syncdrop.tl_k5`.

## 10. Regeneration

On the host with a quiet PipeWire, `W` = owner corpus wrapper (M1-R1), from the repository root at `a7c9f94`:

```sh
product/build.sh --release
# per song: gamescope shim (output 1920x1080) first in PATH
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --song <gate-c/v1 .txt> --skip rtl --skip fb
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --sessions 10 --stimuli 20
```

Events and exposures of the counted runs add; a run counts only when its non-run CPU use is at most 10 %.
