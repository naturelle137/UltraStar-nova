---
id: ac-p2-sync
evidence: ML-E4 (TL-K7 Q and TL-K5 in RC-SIM LC-1 on DS-GATE-C); AC-P2 row 1; milestone PR 1 of 2 of WP-M3-02; no credit proposed (§6)
wp: WP-M3-02
traces: AC-P2 row 1, TL-K5, TL-K7, ML-C1, ML-C18, ML-D23, LC-1, DS-GATE-C, DS-FIX, RC-SIM, RC-SIM-STRESS
date: 2026-12-12
commit: 00197d2 (harness `usn-syncrun`); product and tools of main 23b3651 (release build)
---

# AC-P2 row 1: TL-K7 Q and TL-K5 in RC-SIM LC-1 on DS-GATE-C (partial: 17 of 30 songs)

Counts, song ids (first 8 hex digits of the ids of [gate-c-v1](../splits/gate-c-v1.json)) and numbers only; no title, artist, lyric or path. Every chunk (valid or not), every TL-K5 event with its source and the per-song TL-K7 values: [ac-p2-sync.json](ac-p2-sync.json). Raw runs: `$USN_WORK_DIR/runs/wp-m3-02/` (`chunks.jsonl`) and `$USN_WORK_DIR/runs/wp-m3-02-NNNN-*/` (RC-SIM record, scope report, product report).

## 1. Verdict

| Item | Result | Verdict |
|---|---|---|
| TL-K7 Q song coverage | sync song (17 credited passes) and **17 of 30** gate songs credited; 13 not yet measured (§3.3) | **incomplete** |
| TL-K7 Q audio↔display (+45 / -125 ms) | 12 of 17 measured gate songs within the window; **5 fail** by one or two events each (§3.2); sync song 17 of 17 passes within (-8.7 .. +26.1 ms) | **fail** (Q missed; the miss does not depend on the 13 open songs) |
| TL-K7 Q audio↔scoring drift (<= 10 ms) | all 17 gate songs (0.01 .. 6.10 ms) and all 17 sync passes | pass for the measured songs |
| TL-K5 Q (0 events over >= 10 h) | **3.501 h** counted, **40 events** (11.4 per hour): 36 at stream start (backend xrun with capture stamp discontinuity), 3 in the captured output, §4 | **fail** (a single event misses Q; more exposure cannot repair it) |
| RC-SIM-STRESS (metrics.md §2.1) | not run: the trigger needs a pass with < 20 % margin or an event in a zero-event run; neither applies (TL-K5 and TL-K7 miss Q outright) | not triggered |
| ML-C1 / ML-C18 L4/L5 | no credit proposed; ML-C18 L4/L5 stays within AT-02 (OQ-18) and is not met | none |

Defects opened: [#647](https://github.com/naturelle137/UltraStar-nova/issues/647) (TL-K5, critical), [#648](https://github.com/naturelle137/UltraStar-nova/issues/648) (TL-K7, major).

## 2. Stamps and design

| Stamp | Value |
|---|---|
| KPI block | TL-K5 v2, TL-K7 v1 (metrics.md as on main 23b3651) |
| Gate list | `gate-c/v1` (30 songs), corpus-v2 manifest |
| RC / LC | `rc-sim/0.2-uncalibrated`, LC-1 (CPUs 2-5, ballast, quota); RC-SIM is uncalibrated (R-19); no claim about the real reference machine |
| Product / tools | release build of main 23b3651 (build with the toolbox Cargo; the release NOTICES step is skipped because that step needs Cargo and `uv` in one place, the measured library and engine are not affected); harness `usn-syncrun` at 00197d2 (first chunk `23b3651-dirty`: the harness file was not yet committed) |
| Audio | AT-02 two private null sinks (software path); no device path (OQ-18) |
| Chunk | one `usn-rcsim run --lc LC-1` of `usn-productrun --song <gate .txt> --skip rtl --skip fb`: sync song pass and one gate song pass (about 4.4 min), under the host lock; 50 chunks, 3.725 h of wall time |
| Credit rules | TL-K5: every completed pass counts, busy or not (§2.2 (a)). TL-K7: only a chunk with a valid RC-SIM record and own 5 s host samples (final partial interval included, scope and own CPU subtracted once) whose weighted means of non-scope use are within 10 % on the whole host and on CPUs 2-5 and siblings. A busy chunk is kept as a record and the song repeated |
| TL-K7 level | judged here against **Q** from the raw offsets (min/max of every event, +45 / -125 ms, scoring drift <= 10 ms); `usn-productrun` itself still reports against F |
| Song order | pre-registered: list order of the gate file, one credit per song, then repeats of busy chunks |

Display: the dev-PC session **had an active display output** (Wayland and X11 set; DP-2 and DP-3 connected). The product did not use it: `usn-productrun` runs the product in nested gamescope with the **headless backend** (1280x720 at 60 Hz, composed on the iGPU in RC-SIM). This is recorded as a deviation from "the session's active output"; the presented frame times come from the product's own present timestamps, with the stated uncertainty of one frame (±16.7 ms).

Host: the dev PC was shared with other agent jobs (load 3..19). Of 50 chunks, 33 were busy (TL-K7 not credited, TL-K5 counted); the 17 credited chunks had a mean non-scope use of at most 9.3 % (peak sample 40.0 %, whole host) and at most 5.4 % on CPUs 2-5.

## 3. TL-K7 Q

### 3.1 Sync song

17 credited passes: offsets -8.7 .. +26.1 ms, all markers matched, scoring drift <= 10 ms in all.

### 3.2 Gate songs measured (17)

| Song | Markers matched | Display offset min .. max (ms) | Scoring drift (ms) | Q |
|---|---|---|---|---|
| `018d13ad` | 456/456 | -9.0 .. +56.7 | 2.00 | **fail** (offset) |
| `0563b2a8` | 426/426 | -11.9 .. +26.1 | 0.01 | pass |
| `0727de9f` | 550/550 | -12.3 .. +27.4 | 4.57 | pass |
| `0800ebc9` | 629/629 | -7.1 .. +34.5 | 2.49 | pass |
| `18dbff98` | 393/393 | -8.4 .. +23.8 | 4.93 | pass |
| `1b96c440` | 453/453 | -7.4 .. +39.5 | 4.90 | pass |
| `1d30cb6e` | 658/658 | -7.3 .. +32.0 | 4.36 | pass |
| `2408c96f` | 356/356 | -6.3 .. +28.4 | 4.92 | pass |
| `361afc07` | 451/451 | -8.6 .. +31.1 | 0.81 | pass |
| `4ad31562` | 478/478 | -9.1 .. +71.2 | 2.66 | **fail** (offset) |
| `514d487f` | 420/420 | -6.0 .. +59.8 | 1.42 | **fail** (offset) |
| `749516b4` | 402/402 | -7.9 .. +29.3 | 5.29 | pass |
| `84b4016a` | 280/280 | -7.4 .. +27.0 | 2.02 | pass |
| `8ae83319` | 365/365 | -6.8 .. +29.5 | 0.01 | pass |
| `9725fec8` | 600/600 | -12.5 .. +51.9 | 6.10 | **fail** (offset) |
| `99534494` | 248/248 | -11.5 .. +27.9 | 3.24 | pass |
| `9994ce5d` | 422/422 | -7.2 .. +97.0 | 1.97 | **fail** (offset) |
The five failing songs each have 1 event (9994ce5d: 2) beyond +45 ms among 365..600; medians 8..13 ms, 95th percentiles 21..28 ms, slopes within ±0.3 ms/min. The misses are isolated late presentations, not an offset or drift (cause: §3.4, [#648](https://github.com/naturelle137/UltraStar-nova/issues/648)). Against F (+90 / -185) all pass except 9994ce5d (+97.0 ms).

### 3.3 Not yet measured (13)

`a25f2519`, `b2a156cc`, `b4bd5b07`, `b759d0c7`, `b97c48d0`, `c515ac08`, `cf6c9c69`, `d5720ad9`, `d8dc1037`, `f18f03fd`, `f43e4769`, `f5ea9e88`, `fdb1d23f`: no credited chunk (busy host). They remain for the next quiet-host window with `usn-syncrun run --run wp-m3-02 --phase k7`; the run directory resumes where it stopped.

### 3.4 Re-measurement of the five failing songs after the look-ahead fix (#648)

Build: release of main a749fa5 (includes [#653](https://github.com/naturelle137/UltraStar-nova/pull/653), the frame shows the song time of its expected presentation), same RC-SIM LC-1 chunk and credit rules as §1, new run `wp-m3-02-648-r2` (`usn-syncrun run --phase k7 --songs ...`), quiet host in all 5 chunks, 5 of 5 credited, 0 TL-K5 events.

| Song | Events | Offset range (ms) | Median / p95 (ms) | Events > +45 ms | Q |
|---|---|---|---|---|---|
| `018d13ad` | 456/456 | -25.9 .. +14.0 | -7.4 / +4.6 | 0 | pass |
| `4ad31562` | 478/478 | -22.4 .. +47.6 | -6.4 / +5.6 | 1 (note 0) | **fail** |
| `514d487f` | 420/420 | -29.0 .. +10.9 | -9.4 / +3.3 | 0 | pass |
| `9725fec8` | 600/600 | -27.3 .. +116.9 | -6.0 / +8.4 | 4 (notes 360, 380, 388; 363 at +45.3) | **fail** |
| `9994ce5d` | 422/422 | -26.7 .. +64.7 | -7.8 / +5.0 | 1 (note 28) | **fail** |

The fix moves the bulk by about -17 ms (median +8..+13 before, -6..-9 now; p95 +21..+28 before, +3..+8 now; sync song -22.5 .. +11.5 ms in 5 passes) and removes the structural lateness. Isolated events beyond +45 ms remain (6 events in 3 songs; before: 6 in 5 songs): the Q verdict per song is not yet pass.

Cause, from a second run with the per-frame log (`USN_PRODUCTRUN_FRAME_LOG=1`: `--usn-frame-log` per song pass, `frames.json` beside the trace; run `wp-m3-02-648-fl`, 3 chunks, quiet host): every event beyond +30 ms coincides with one frame whose interval to the previous frame is 45..78 ms instead of 16.7 ms (note 0 of `4ad31562`: 66 ms, +45.3; note 28 of `9994ce5d`: 78 ms, +50.1; note 114 of `4ad31562`: 45 ms, +32.7), and the frame that ends the long interval is the frame that shows the note. The core tick of those frames takes at most 2.6 ms (`tick_ms`), so the stall is in the draw or present of that frame after the audio clock was read, not in the timeline. A late frame is a late picture: the product cannot show the note earlier after the stall, so only the stall count (host, iGPU, compositor) or the window limits the result. 8 intervals above 30 ms in 3 chunks (7400..12600 frames each); 3 of them end in a frame that shows a note start. The 117 ms events of `9725fec8` (6 events beyond +35 ms in one chunk) did not repeat in the frame-log chunk (0 events), so they are intermittent stalls, not a property of the song.

Decision pending (GOV-DR2, window definition of TL-K7 Q; [#655](https://github.com/naturelle137/UltraStar-nova/issues/655)): until then Q stays failed for these songs and no credit is proposed.

## 4. TL-K5

3.501 h counted over 50 chunks (50 sync-song passes and 50 gate-song passes on 18 distinct gate songs), busy chunks included (rule (a)).

| Source | Events |
|---|---|
| audio-backend xrun counters | 36 |
| capture buffer timestamp discontinuities | 36 (same events as the xruns, merged within 100 ms) |
| captured output (silence or discontinuity) | 3 |
| union | 40 |

36 events are in the first pass of a product process (sync song, stream start), in 36 of 50 chunks, 15 of them in chunks with a quiet host; 3 captured-output events are in chunks that were busy. Every event, its source and pass: [ac-p2-sync.json](ac-p2-sync.json) (`chunks[].event_list`, `chunks[].per_source`). Verdict per Q: fail. Exact Poisson 95 % lower bound of the rate is above 0 (40 events). Cause of the 36 stream-start events ([#647](https://github.com/naturelle137/UltraStar-nova/issues/647)): the tone injector `pw-cat` exited with the 9.5 s sync song inside the capture window and cost one capture buffer; fixed in `productrun.py` (5 s of silence follow the tones). Re-check on main 88dd861 (release extension of the 2026-12-10 build, same RC-SIM LC-1 chunk, quiet host, 6 chunks, 0.37 h): 0 events in 6 of 6 chunks (before: 36 of 50). The 3 captured-output events and the Q verdict above stay as measured; the exposure of 10 h is not run to the end because no further exposure can change a missed zero-event Q: after the fix the exposure is run in full (milestone PR 2).

## 5. Tool changes

New `usn-syncrun` ([tools/src/usn/syncrun.py](../../../tools/src/usn/syncrun.py), tests in `tools/tests/test_syncrun.py`): resumable chunk driver, host sampler with the final partial interval, credit rules above, TL-K7 Q evaluation from the raw reports. No change to `productrun.py` or `dropouts.py`.

## 6. Credit and next steps

No credit is proposed (ML-C1, ML-C18 L4/L5: not met; AT-02 only, OQ-18). Open: the 13 songs (§3.3), the window decision of #648, then TL-K5 exposure of 10 h through the same driver and the final verdict of AC-P2 row 1 (milestone PR 2, `Closes #598`).
