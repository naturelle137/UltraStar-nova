---
id: product-audio-sync
evidence: ML-E2 (TL-K5 at product 17deab1, KPI-01 at product b169fb9, TL-K7 at product a7c9f94, measured with the product on DS-GATE-C); no credit proposed; TL-K5 re-measured at 798420d (§4.4)
wp: WP-M2-08, WP-M2-31, WP-M2-35, WP-M2-40
traces: DR-N19, DR-N21, TL-K5, TL-K7, KPI-01, DS-GATE-C, AC-P1 row 2, ML-C18 L2, ML-C1 L2, VM-02, VM-04
date: 2026-12-09
---

# TL-K5, TL-K7 and KPI-01 measured with the product on DS-GATE-C (WP-M2-08, WP-M2-31, WP-M2-35)

Ids only (song ids of [corpus-v2](../manifests/corpus-v2.jsonl) = ids of [gate-c-v1](../splits/gate-c-v1.json); no title, artist, lyric or path). Per-pass numbers: TL-K5 and KPI-01 in [product-audio-sync-rerun.json](product-audio-sync-rerun.json), TL-K7 in [product-audio-sync.json](product-audio-sync.json). Recordings, logs and per-run reports stay under `$USN_WORK_DIR/runs/` (run ids in the JSONs).

## 1. Result

| Item | Result |
|---|---|
| TL-K5 exposure | 2.977 h of DS-GATE-C playback (48 counted passes, all 30 songs; 18 passes are repeats, 15 of them of busy runs): **meets** the exposure of the procedure (>= 2 h) |
| TL-K5 at `798420d2044a` (with #534) | **passes F, RC-DEV, busy host**: 33 counted passes, 25 of the 30 songs, 2.066 h (>= 2 h): 0 events, at start 0 and in play 0; 0 per hour, exact Poisson 95 % upper bound 1.79 per hour, rule of three 1.45 per hour (both above the F rate of 1 per hour: the exposure shows the rate, not a bound below it). All 33 passes hold a repeated capture stamp among the first 32 buffers, none has an `xrun` (§4.4) |
| TL-K5 against F, at `17deab1` (before #534) | **fail**: 6 events, 2.02 per hour (exact Poisson 95 % CI 0.74..4.39). All 6 are stream-start events (§4.2); **in play 0 events** (rule of three: upper bound 1.01 per hour; exact two-sided 1.24, §4.3) |
| TL-K7 song count | DS-FIX sync song (33 passes) and 30 DS-GATE-C songs: **meets** the procedure (sync song and >= 5 gate songs) |
| TL-K7 audio↔display against F | 14,096 of 14,097 gate markers measured, all within the window (offset −12.4..+55.9 ms); the one unmatched marker (song `9725fec8`, §5.1) leaves that song **not shown to pass**: tool verdict `incomplete`; no marker outside the window |
| TL-K7 audio↔scoring drift against F | at `a7c9f94`: **fail**, 3 of 30 songs above 25 ms (37.5, 36.8, 29.8 ms), the other 27 at most 15.0 ms. After the fix of [#472](https://github.com/naturelle137/UltraStar-nova/issues/472) the 3 songs re-measured in RC-SIM (§5.4) have 0.007..0.031 ms; the other 27 are not re-measured |
| KPI-01 (software path, AT-02) | RTL 10 sessions × 20 stimuli: mean 42.72 ms, SD 0.019 ms; FB 200/200 matched, median 44.9 ms, p95 56.0 ms (§6); output stream 1024 frames (§6); no device path |
| AC-P1 row 2 | **not met**: TL-K5 F holds at `798420d` (§4.4), TL-K7 F is not shown (display, one song) |
| Credit | **none proposed** (§8) |
| Defect issue | [#524](https://github.com/naturelle137/UltraStar-nova/issues/524) late repeated capture stamp at song start: 256 microphone frames dropped, one xrun |

Thresholds are those of metrics.md as on `main`; this report neither restates nor changes them.

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / maturity-levels.md | At each measured product commit: TL-K5 (`798420d`, §4.4) 0.14 / 0.17; TL-K5 (`17deab1`) 0.13 / 0.16, counted per metrics.md 0.14 §2.2 host hygiene (a) (TL-K5 v2: busy runs count); KPI-01 (`b169fb9`) 0.13 / 0.16; TL-K7 §5.1..5.3 (`a7c9f94`) 0.12 / 0.14; §5.4 (`5e3801b`) 0.12 / 0.16. TL-K5 v1, TL-K7 v1, KPI-01 v1 |
| Split / gate list | none / gate-c/v1 (file sha256 `5ba96e14…`), corpus manifest sha256 `69c49262…` (checked against the gate file at run start) |
| RC / LC | RC-DEV (dev PC, host, unrestricted; no RC-SIM, no calibration stamp applies). LC-1 as far as the host allows: full song, lyrics and notes, microphone capture on a device, live pitch, scoring (§3, §9) |
| Product commit | TL-K5 (§4.4): `798420d2044a` (main with #534; every run report stamps this head). TL-K5 (§4.1..4.3): `17deab1289d1` (main with #512; release library built from it, `product/build.sh --release`, Godot 4.7.2; every run report stamps this head). KPI-01: `b169fb944e8a` (main after #474, 1024-frame output buffer). TL-K7 (§5.1..5.3): `a7c9f94b1662`; §5.4: `5e3801bd6201` |
| Tools | TL-K5: `usn-productrun` and `usn.dropouts` as at `17deab1` (§4.4: as at `798420d`) (with #508 and the realtime recorders of #512). KPI-01: `b169fb9`; TL-K7: `a7c9f94`. Prototype assumptions P-1..P-7 of their docstrings apply (§9) |
| Methods | TL-K5: `usn-productrun --song <gate .txt> --skip rtl --skip fb` (1 gate song and one sync song pass per run); KPI-01: `usn-productrun --sessions 10 --stimuli 20`; AT-02 two private null sinks, host PipeWire 1.6.11 |
| Display | nested headless gamescope 1920×1080 at 60 Hz (AMD RX 6900 XT, Mesa radeonsi) |
| Seeds | none |
| Corpus access | read-only through the owner wrapper (M1-R1); marked 48 kHz copies of the songs only under `USN_WORK_DIR` |

## 3. Procedure as run, and deviations

1. TL-K5 window 2026-12-08 00:06..05:53. The other agent jobs and the desktop session kept running (metrics.md §2.2: no job exclusivity). A run was started only after a 30 s sample of host CPU use of at most 10 % and held the RC-SIM host lock (`usn-rcsim.lock`) while it ran, so no other measured run of the dev PC overlapped it. Non-run CPU use = host CPU use minus the CPU time of the run's own scope (cgroup `cpu.stat`), 5 s samples. A run is **busy** if its average is above 10 % (metrics.md §2.2 host hygiene); busy runs count (§2.2 (a)). Of 48 runs 15 are busy (10.3..31.5 %), 33 not (0.6..9.5 %) (§7).
2. A pass counts iff it played to `song.end` and its recorders got realtime scheduling (`recorder_realtime`, P-7). All 96 passes of the 48 runs got it: **no pass is excluded for this reason**. Events in the first second after `t_play` are stream-start events (§4.2).
3. Run order: gate list order, one song per run, a busy run repeated at once (both count); then 3 repeat passes of the first songs. TL-K7 and KPI-01 runs: §5, §6 (KPI-01 with the other agent jobs frozen).

4. **No visible window.** The display was the nested headless gamescope (during the TL-K7 and KPI-01 runs the desktop session had no active output: `wl_output` absent, a window presents about 1 frame/s). A PATH shim raised its output from the tool's 1280×720 to 1920×1080 (60 Hz); no tool or product code changed. Present times are those of the product's frame loop inside that compositor (frame period 16.68 ms stated in every trace); they are not scan-out times of a physical display.
5. The product played a 48 kHz mono copy of each corpus song (music at 0.25, a click at every note start of voice 0), decoded by the host ffmpeg (prototype assumption P-2 of `usn.productrun`); the product's own MP3/FLAC decoder is not in this path. The song audio is therefore not the corpus file itself.
6. AT-02 only: output captured from the sink monitor, microphone = a PipeWire source fed with injected tones. **No device path:** converters, device buffers and real round-trip latency are not measured (AT-03 not available, OQ-18).

## 3a. Control of the measurement chain (no product)

pw-cat plays the rendered reference of four gate songs (0.256 h, host non-run CPU 0.7..1.4 %) into a private null sink; two independent recorders (that of `usn.productrun`, at normal priority) record its monitor; `usn.dropouts` aligns both. Result: **0 events in all 8 recordings**. Recorder, sink and alignment do not generate events on a quiet host; limit: pw-cat, not the product's cpal stream, plays.

## 4. TL-K5

### 4.1 Totals

| Quantity | Counted passes |
|---|---|
| Passes / songs | 48 / 30 (15 of busy runs) |
| Exposure | 2.977 h |
| Events at stream start | 6 (2.02 per hour, CI 0.74..4.39) |
| Events in play | 0 (0 per hour; rule of three upper bound 1.01, exact two-sided 1.24) |
| Rate, all events | 2.02 per hour; CI 0.74..4.39 (95 %, exact) |
| Entries per source before de-duplication | backend xrun 7, captured output 0, capture timestamps 6 |
| Recorder scheduling | `recorder_realtime` true in 48 of 48 |
| Verdict | fail |

DS-FIX sync song (48 runs, 0.125 h): 13 stream-start events, no event in play. The product requests 1024 frames for the output stream (#474); the capture stream stays at the server default of 256 frames. The product's PipeWire callback threads (`pw_out`, `pw_in`; scheduling policy sampled every 1 s) were realtime in all 48 runs; in one run (`productrun-20261208T053957-408ac2`) `pw_in` was also sampled without it (sample order not recorded). RC-SIM-STRESS: not run (metrics.md §2.1 triggers it only for RC-SIM results; none here).

### 4.2 Stream-start events

6 of 48 counted passes have one stream-start event, 4..37 ms after `t_play`:

| Song id (prefix) | ms after `t_play` | Non-run CPU mean / peak 5 s (%) |
|---|---|---|
| `018d13ad20a4` (repeat pass) | 37 | 7.8 / 96.2 |
| `0563b2a8d8ca` (busy run) | 17 | 10.3 / 50.8 |
| `0727de9fab06` (repeat pass) | 4 | 3.2 / 18.6 |
| `2408c96face5` | 23 | 7.8 / 90.2 |
| `d8dc103780ad` | 4 | 1.0 / 4.5 |
| `f5ea9e88837a` (busy run) | 19 | 15.8 / 97.1 |

Each is a product `xrun`, 5 of 6 with a capture-timestamp discontinuity, and nothing in the captured output. Over all 96 passes of the 48 runs every pass with an `xrun` repeats a capture stamp after two regular buffers, and no other pass has one; the product then drops that buffer's 256 microphone frames ([#524](https://github.com/naturelle137/UltraStar-nova/issues/524)). Playback is not affected. metrics.md TL-K5 has no stream-start exemption, so these events decide the verdict. The 4 events of runs that are not busy already give 1.99 per hour over 2.012 h, so the 2 events of busy runs do not decide it and are not re-measured (§2.2 (a)).

### 4.3 In-play events

None in the 48 counted passes; no playback `xrun` and no event in the captured output anywhere in them. 20 of them had a 5 s non-run CPU peak above 40 % (42.7..97.9 %). The 95 % upper bounds of §4.1 lie above the F rate: 2 h show the rate, not a bound below it.

### 4.4 Re-measurement with the stream-start fix (WP-M2-40)

Product `798420d2044a` (main with #534, `product/build.sh --release`, Godot 4.7.2), procedure of §3 (one gate song and the sync song per run, host lock, 5 s non-run CPU samples, nested gamescope 1920×1080, realtime recorders), per-pass numbers in [product-audio-sync-tlk5-534.json](product-audio-sync-tlk5-534.json). Two sessions: 2026-12-09 07:34..09:36 (14 runs, songs 1..6 of the gate list) and 14:58..16:55 (19 runs, songs 7..25 in gate list order, one run each). Other agent jobs and the desktop session kept the host busy; no run was repeated for host load and none was excluded for it: busy runs count (metrics.md 0.14 §2.2 host hygiene (a)). Valid-run rule applied here: the run completed and its recorders got realtime scheduling.

| Quantity | Value |
|---|---|
| Runs / busy (mean non-run CPU > 10 %) | 33 / 19 |
| Non-run CPU, per run | mean 1.1..57.2 % (average of the 33 means 15.0 %, median 10.6 %); 5 s peak 5.9..98.7 % (31 of 33 runs above 10 %, 20 above 40 %) |
| Counted passes / songs / exposure | 33 / 25 / 2.066 h (required >= 2 h; the 8 gate passes of the first session that rule 0.13 excluded count: 0.511 h) |
| Events (3 sources, P-5 of #534) | at start 0, in play 0, together 0; 0 per hour, exact 95 % CI 0..1.79, one-sided upper 1.45, rule of three 1.45 per hour |
| Passes whose first 32 capture stamps hold a repeat | 33 of 33; xrun events in those passes: 0 |
| Recorder realtime | true in all 33 passes and all 33 sync passes; no pass excluded for it. Product `pw_out`/`pw_in` realtime was sampled in 12 of the 33 runs (granted in all), not in the 21 others |
| Sync song | 33 passes, 0.086 h, 0 events |
| Excluded passes / runs | none |
| RC-SIM-STRESS | not run (metrics.md §2.1 triggers only for RC-SIM results) |
| Verdict (`usn.syncdrop.tl_k5`) | `pass` (0 events in 2.066 h, F rate 1 per hour); no foreign CPU burst was subtracted, none decides the verdict: no event exists, so no event pass lies in a >10 % 5 s sample and none is re-measured |

Reading: before #534 6 of 48 passes had a stream-start xrun; with it 0 of 33, although every one holds a repeated stamp at start, so the repeat is kept and no longer counted. TL-K5 F holds on RC-DEV with LC-1 as far as the host allows (§3, §9). The 95 % upper bound (1.79 per hour) lies above F, as in §4.3: 2 h show the measured rate, not a bound below it. The 5 songs not played (30 gate songs, 25 played) are outside this exposure; the product commit predates the later main commits, which are not measured.

AT-02 limits: RTL is the software path only (no converters, no device buffers, no driver latency); the larger output buffer does not show in it (null sink, 42.7 ms as with 256 frames), so its latency cost on a real device (about 16 ms more buffering at 48 kHz) is unmeasured. FB timestamps are those of the product's frame loop in a headless compositor with ±16.7 ms uncertainty. Real-device latency stays unmeasured (AT-03, OQ-18). These are measured values; KPI-01 has no F at L1/L2 ("reported").

## 7. Busy runs (counted)

15 TL-K5 runs at `17deab1` averaged more than 10 % non-run CPU use (10.3..31.5 %) and were repeated when measured. Under metrics.md 0.14 §2.2 (a) they count: their gate passes (0.965 h) hold no event in play and 2 at stream start (§4.2), and are in the totals of §4.1. The 8 busy runs at `798420d` are in §4.4. No run was incomplete or lacked realtime recorders. Run ids and CPU figures: `runs` of [product-audio-sync-rerun.json](product-audio-sync-rerun.json).

## 8. Credit proposal (GOV-RV2: none proposed)

| Level | Condition (maturity-levels.md) | Status | Unmet |
|---|---|---|---|
| ML-C18 L2 | TL-K5 ≥F; latency measured (KPI-01); compensation concept | KPI-01 measured (§6, at `b169fb9`); TL-K5 F **holds** at `798420d` (§4.4; at `17deab1` it failed at stream start, §4.2) | ML-C18 is L0 today, so L1 evidence is open (ML-R1); compensation concept and licence-admission clause not assessed here |
| ML-C1 L2 | TL-K7, TL-K5 ≥F over whole songs | TL-K5 F holds at `798420d` (§4.4); TL-K7 scoring drift of the 3 failing songs within F after the fix (§5.4), display not shown for one song; TL-K7 was measured at `a7c9f94`, TL-K5 at `798420d`, not one product commit | TL-K7 display for song `9725fec8`; TL-K7 not re-measured on the product with #534 |
| ML-C1 L3 | L2 plus product flow and CI timeline test | ML-R1: L2 not credited | ML-C1 L2 |

ML-D dependencies of these rows: ML-D02 (c) (ML-C23 ≥ L1 and a frozen gate list) holds; ML-D05 (ML-C5 L1 for ML-C1 L1) holds. ML-D23 (ML-C18 L2 before ML-C1, ML-C2, ML-C3 L4) is unmet and stays so until ML-C18 L2. The L2 clause "every third-party component used passes licence admission, technology choice recorded" was not assessed here. This report claims no maturity level and no exit; the PR is not a credit PR.

The TL-K5 condition of ML-C18 L2 and ML-C1 L2 is met by §4.4 as evidence ML-E2 (RC-DEV, busy host counted per metrics.md 0.14); the PR names the open items above and credits nothing.

## 9. Limits

- Host noise: TL-K5 (§4.4: 19 of 33 runs above 10 % non-run CPU, counted per metrics.md 0.14 §2.2 (a)) ran beside other agent jobs and an interactive desktop session. Busy runs count (§3, metrics.md §2.2 (a)), so counted passes include heavy foreign load (§4.2, §4.3); this is the harsher condition for a pass, not a quiet-host figure. Holding the host lock kept other measured runs and lock-taking load experiments out of the TL-K5 runs.
- No physical display, no device path (§3 items 4, 6). Headless present times, a 48 kHz mono copy of the song audio, and prototype assumptions P-1..P-7 of the tools (clock placement, constant lag per recording of up to one recorder chunk of about 21 ms, TL-K7 audio markers by injected clicks) apply.
- TL-K5 sources: the product event log and the capture log of one session per pass; output events by alignment with the rendered reference (tolerance 0.002 full scale).
- RC-DEV evidence only: no claim for RC-SIM, the reference platform or Q.
- Tools: the run driver (host sampling, run order) and the aggregation of per-run reports into the JSONs (events and exposures added per metrics.md; stream-start = first second after `t_play`; thread-policy sampling) are scripts kept outside the repository. The rerun JSON holds the per-pass numbers needed to recompute totals and verdicts with `usn.syncdrop.tl_k5`.

## 10. Regeneration

On the host with a quiet PipeWire, `W` = owner corpus wrapper (M1-R1), from the repository root at `17deab1` (KPI-01: `b169fb9`; TL-K7: `a7c9f94`):

```sh
product/build.sh --release
# TL-K5, one song per run: gamescope shim (output 1920x1080) first in PATH
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --song <gate-c/v1 .txt> --skip rtl --skip fb
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix -- uv run --project tools --locked usn-productrun --sessions 10 --stimuli 20
```

Events and exposures of the counted passes add; a pass counts when it played to `song.end` and its recorders are realtime, busy or not (metrics.md §2.2 (a)).
