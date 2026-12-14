---
id: ac-p2-sync
evidence: ML-E4 (TL-K7 Q and TL-K5 in RC-SIM LC-1 on DS-GATE-C); AC-P2 row 1; milestone PR 2 of 2 of WP-M3-02 (TL-K7 complete, TL-K5 Q exposure of 10 h reached on the final product, §4.3); credit proposals §6
wp: WP-M3-02
traces: AC-P2 row 1, TL-K5, TL-K7, ML-C1, ML-C18, ML-D23, LC-1, DS-GATE-C, DS-FIX, RC-SIM, RC-SIM-STRESS
date: 2026-12-14
commit: 00197d2 (harness `usn-syncrun`); product and tools of main 23b3651, 3991d2b and 606277a (release builds)
---

# AC-P2 row 1: TL-K7 Q and TL-K5 in RC-SIM LC-1 on DS-GATE-C (all 30 songs measured; TL-K5 Q met on the final product)

Counts, song ids (first 8 hex digits of the ids of [gate-c-v1](../splits/gate-c-v1.json)) and numbers only; no title, artist, lyric or path. Every chunk (valid or not), every TL-K5 event with its source and the per-song TL-K7 values: [ac-p2-sync.json](ac-p2-sync.json). Raw runs: `$USN_WORK_DIR/runs/wp-m3-02/` (`chunks.jsonl`) and `$USN_WORK_DIR/runs/wp-m3-02-NNNN-*/` (RC-SIM record, scope report, product report).

## 1. Verdict

| Item | Result | Verdict |
|---|---|---|
| TL-K7 Q song coverage | sync song (30 credited passes) and **30 of 30** gate songs credited | **complete** |
| TL-K7 Q audio↔display (+45 / -125 ms, rule of E41/#655) | 0 events below -125 ms. Verdict chunk per song: 29 songs with 0 non-isolated late events; 9 isolated late events of 12665 (0.071 %), 95 % upper bound **0.124 %** <= 0.5 %; sync song 30 of 30 passes within (-25.0 .. +26.1 ms). **`fdb1d23f` missed once**: first credited chunk had 2 adjacent late events (notes 287, 288, up to +91.6 ms, non-isolated); the repeat chunk shows 1 isolated late event (note 19, +71.6 ms). Latest-chunk convention: pass | **pass by the latest-chunk convention, with one recorded miss** (§3.6, §3.7, [#668](https://github.com/naturelle137/UltraStar-nova/issues/668)) |
| TL-K7 Q audio↔scoring drift (<= 10 ms) | all 30 gate songs (0.01 .. 7.97 ms) and all 30 sync passes | **pass** |
| TL-K5 Q (0 events over >= 10 h) | **Final product** (lead-in of [#682](https://github.com/naturelle137/UltraStar-nova/pull/682), builds `c28e251` and main `606277a`, identical product code): **10.047 h counted, 0 events** (0 backend xruns, 0 capture timestamp discontinuities, 0 captured-output events; 314 stream starts), §4.3; exact one-sided 95 % upper bound of the rate 0.30 events/h. Before the fix: 6.275 h and 42 events (38 at stream start, §4), a further 2 captured-output events on builds from 5938a4a before the lead-in (§4.1, §4.2); those builds do not count toward the 10 h | **pass on the final product (AT-02)**; the earlier fail of §4 stays as measured on the earlier builds |
| RC-SIM-STRESS (metrics.md §2.1) | not triggered by the original TL-K7/TL-K5 verdicts; separately run for #671 (§4.1), with 2 captured-output events after the product fix | see §4.1 |
| ML-C1 / ML-C18 L4/L5 | TL-K5 criterion of ML-C18 L4 (>= F under load) and L5 (>= Q) met within AT-02; no level proposed (§6) | see §6 |

Defects recorded (#668 is the resolved TL-K7 miss of §3.6, status §3.7; #648 is resolved by the rule of E41/#655 after the product fix #653): [#647](https://github.com/naturelle137/UltraStar-nova/issues/647) (TL-K5, critical), [#668](https://github.com/naturelle137/UltraStar-nova/issues/668) (TL-K7, minor), [#648](https://github.com/naturelle137/UltraStar-nova/issues/648) (TL-K7, major).

## 2. Stamps and design

| Stamp | Value |
|---|---|
| KPI block | TL-K5 v2, TL-K7 v1 (metrics.md as on main 23b3651) |
| Gate list | `gate-c/v1` (30 songs), corpus-v2 manifest |
| RC / LC | `rc-sim/0.2-uncalibrated`, LC-1 (CPUs 2-5, ballast, quota); RC-SIM is uncalibrated (R-19); no claim about the real reference machine |
| Product / tools | release build of main 23b3651 (build with the toolbox Cargo; the release NOTICES step is skipped because that step needs Cargo and `uv` in one place, the measured library and engine are not affected); harness `usn-syncrun` at 00197d2 (first chunk `23b3651-dirty`: the harness file was not yet committed) |
| Audio | AT-02 two private null sinks (software path); no device path (OQ-18) |
| Chunk | one `usn-rcsim run --lc LC-1` of `usn-productrun --song <gate .txt> --skip rtl --skip fb`: sync song pass and one gate song pass (about 4.4 min), under the host lock; 83 chunks, 5.934 h of wall time (build of main 3991d2b for chunks 50..82, §3.5) |
| Credit rules | TL-K5: every completed pass counts, busy or not (§2.2 (a)). TL-K7: only a chunk with a valid RC-SIM record and own 5 s host samples (final partial interval included, scope and own CPU subtracted once) whose weighted means of non-scope use are within 10 % on the whole host and on CPUs 2-5 and siblings. A busy chunk is kept as a record and the song repeated |
| TL-K7 level | judged here against **Q** from the raw offsets (metrics.md TL-K7 Q as decided in E41/#655: early side -125 ms zero events; a late event beyond +45 ms counts only if isolated, i.e. both neighbouring events within +45 ms; rate bound over all measured gate-song events; scoring drift <= 10 ms); `usn-productrun` itself still reports against F |
| Song order | pre-registered: list order of the gate file, one credit per song, then repeats of busy chunks |

Display: the dev-PC session **had an active display output** (Wayland and X11 set; DP-2 and DP-3 connected). The product did not use it: `usn-productrun` runs the product in nested gamescope with the **headless backend** (1280x720 at 60 Hz, composed on the iGPU in RC-SIM). This is recorded as a deviation from "the session's active output"; the presented frame times come from the product's own present timestamps, with the stated uncertainty of one frame (±16.7 ms).

Host: the dev PC was shared with other agent jobs (load 3..19). Of 83 chunks, 52 were busy (TL-K7 not credited, TL-K5 counted); the 20 credited chunks had a mean non-scope use of at most 9.3 % (peak sample 40.0 %, whole host) and at most 5.4 % on CPUs 2-5.

## 3. TL-K7 Q

### 3.1 Sync song

20 passes (17 chunks supply the song verdicts in the same way; the chunks that supply the song verdicts: 12 of `wp-m3-02`, 5 of `wp-m3-02-648-r2`, §3.2): offsets -22.5 .. +26.1 ms, all markers matched, scoring drift <= 10 ms in all.

### 3.2 Gate songs measured in the first window (20)

The table shows the first measurement (run `wp-m3-02`, build main 23b3651). The Q verdict of a song is its latest credited chunk: five songs were measured again after the look-ahead fix (§3.4, run `wp-m3-02-648-r2`), the other 12 count from `wp-m3-02`. Verdicts re-derived from the stored per-event offsets, no new measurement: `usn-syncrun report --run wp-m3-02 --later-run wp-m3-02-648-r2` ([ac-p2-sync.json](ac-p2-sync.json)). Over the verdict chunks: 7587 events, 6 beyond +45 ms (all isolated), 0 below -125 ms, rate 0.079 %, one-sided 95 % Clopper-Pearson upper bound 0.156 % (limit 0.5 %).

| Song | Markers matched | Display offset min .. max (ms) | Scoring drift (ms) | Q |
|---|---|---|---|---|
| `018d13ad` | 456/456 | -9.0 .. +56.7 | 2.00 | pass (re-measured, §3.4) |
| `0563b2a8` | 426/426 | -11.9 .. +26.1 | 0.01 | pass |
| `0727de9f` | 550/550 | -12.3 .. +27.4 | 4.57 | pass |
| `0800ebc9` | 629/629 | -7.1 .. +34.5 | 2.49 | pass |
| `18dbff98` | 393/393 | -8.4 .. +23.8 | 4.93 | pass |
| `1b96c440` | 453/453 | -7.4 .. +39.5 | 4.90 | pass |
| `1d30cb6e` | 658/658 | -7.3 .. +32.0 | 4.36 | pass |
| `2408c96f` | 356/356 | -6.3 .. +28.4 | 4.92 | pass |
| `361afc07` | 451/451 | -8.6 .. +31.1 | 0.81 | pass |
| `4ad31562` | 478/478 | -9.1 .. +71.2 | 2.66 | pass (re-measured, §3.4) |
| `514d487f` | 420/420 | -6.0 .. +59.8 | 1.42 | pass (re-measured, §3.4) |
| `749516b4` | 402/402 | -7.9 .. +29.3 | 5.29 | pass |
| `84b4016a` | 280/280 | -7.4 .. +27.0 | 2.02 | pass |
| `8ae83319` | 365/365 | -6.8 .. +29.5 | 0.01 | pass |
| `9725fec8` | 600/600 | -12.5 .. +51.9 | 6.10 | pass (re-measured, §3.4) |
| `99534494` | 248/248 | -11.5 .. +27.9 | 3.24 | pass |
| `9994ce5d` | 422/422 | -7.2 .. +97.0 | 1.97 | pass (re-measured, §3.4) |
In the first measurement the five songs had each 1 event (9994ce5d: 2) beyond +45 ms among 365..600; medians 8..13 ms, 95th percentiles 21..28 ms, slopes within ±0.3 ms/min: isolated late presentations, not an offset or drift (cause: §3.4, [#648](https://github.com/naturelle137/UltraStar-nova/issues/648)).

### 3.3 Remaining 10 songs

Measured in the window of §3.6; none is open any more.

### 3.4 Re-measurement of the five songs with late events after the look-ahead fix (#648)

Build: release of main a749fa5 (includes [#653](https://github.com/naturelle137/UltraStar-nova/pull/653), the frame shows the song time of its expected presentation), same RC-SIM LC-1 chunk and credit rules as §1, new run `wp-m3-02-648-r2` (`usn-syncrun run --phase k7 --songs ...`), quiet host in all 5 chunks, 5 of 5 credited, 0 TL-K5 events.

| Song | Events | Offset range (ms) | Median / p95 (ms) | Events > +45 ms | Q (rule of E41) |
|---|---|---|---|---|---|
| `018d13ad` | 456/456 | -25.9 .. +14.0 | -7.4 / +4.6 | 0 | pass |
| `4ad31562` | 478/478 | -22.4 .. +47.6 | -6.4 / +5.6 | 1 (note 0), isolated | pass |
| `514d487f` | 420/420 | -29.0 .. +10.9 | -9.4 / +3.3 | 0 | pass |
| `9725fec8` | 600/600 | -27.3 .. +116.9 | -6.0 / +8.4 | 4 (notes 360, 363, 380, 388), all isolated | pass |
| `9994ce5d` | 422/422 | -26.7 .. +64.7 | -7.8 / +5.0 | 1 (note 28), isolated | pass |

The fix moves the bulk by about -17 ms (median +8..+13 before, -6..-9 now; p95 +21..+28 before, +3..+8 now; sync song -22.5 .. +11.5 ms in 5 passes) and removes the structural lateness. Isolated events beyond +45 ms remain (6 events in 3 songs; before: 6 in 5 songs); under the rule of E41 each is isolated (no neighbouring event beyond +45 ms), so every song passes.

Cause, from a second run with the per-frame log (`USN_PRODUCTRUN_FRAME_LOG=1`: `--usn-frame-log` per song pass, `frames.json` beside the trace; run `wp-m3-02-648-fl`, 3 chunks, quiet host): every event beyond +30 ms coincides with one frame whose interval to the previous frame is 45..78 ms instead of 16.7 ms (note 0 of `4ad31562`: 66 ms, +45.3; note 28 of `9994ce5d`: 78 ms, +50.1; note 114 of `4ad31562`: 45 ms, +32.7), and the frame that ends the long interval is the frame that shows the note. The core tick of those frames takes at most 2.6 ms (`tick_ms`), so the stall is in the draw or present of that frame after the audio clock was read, not in the timeline. A late frame is a late picture: the product cannot show the note earlier after the stall, so only the stall count (host, iGPU, compositor) or the window limits the result. 8 intervals above 30 ms in 3 chunks (7400..12600 frames each); 3 of them end in a frame that shows a note start. The 117 ms events of `9725fec8` (6 events beyond +35 ms in one chunk) did not repeat in the frame-log chunk (0 events), so they are intermittent stalls, not a property of the song.

Decision (CEO, E41, [#655](https://github.com/naturelle137/UltraStar-nova/issues/655)): TL-K7 Q tolerates isolated single-frame stalls on the late side (metrics.md TL-K7 Q); the verdicts above apply it. The remaining songs fall under the same rule.

### 3.5 Window of 2026-12-12 (3 more songs)

Build: release of main 3991d2b (includes #648 fix #653 and #647 fix), 20 chunks (`wp-m3-02-0063` .. `0082`), 100 min budget, host lock held per chunk. First attempt of the window: 13 chunks failed at once (exit 1, `Komet` not declared: the Godot class cache of the fresh worktree was missing; fixed with one `--import`, the failed chunks are kept in `chunks.jsonl`, none credited). Then 20 chunks: 3 credited, 17 busy (non-scope use above 10 %, mostly other agent jobs, load 5..8); `b2a156cc` needed 15 chunks until one was quiet, `b759d0c7` is next in order.

| Song | Events | Offset range (ms) | Scoring drift (ms) | Events > +45 ms | Q (rule of E41) |
|---|---|---|---|---|---|
| `a25f2519` | 595/595 | -25.2 .. +14.8 | 3.45 | 0 | pass |
| `b2a156cc` | 743/743 | -25.7 .. +55.1 | 1.61 | 1 (note 0), isolated | pass |
| `b4bd5b07` | 452/452 | -25.5 .. +72.0 | 3.74 | 1 (note 0), isolated | pass |

Both late events sit on note 0 of the song (first frame after start), isolated. Rate over the 20 songs: 8 of 9377 events (0.085 %), exact one-sided 95 % bound 0.154 % <= 0.5 %.

### 3.6 Window of 2026-12-12, evening (the last 10 songs)

Build: release of main e99c204 (product identical to 3991d2b; docs only since), run `wp-m3-02` chunks `0083` .. `0095` plus run `wp-m3-02-598-fdb` (5 chunks), host lock held per chunk, sampler and credit rules as §1. Display: same as §2 (the dev-PC session had an active Wayland/X11 output, not used; nested headless gamescope, recorded deviation). 13 chunks of `wp-m3-02`: 10 credited (one per remaining song, none beyond the first quiet one), 3 busy; 0 TL-K5 events.

| Song | Events | Offset range (ms) | Scoring drift (ms) | Events > +45 ms | Q (rule of E41) |
|---|---|---|---|---|---|
| `b759d0c7` | 338/338 | -24.2 .. +13.8 | 2.94 | 0 | pass |
| `b97c48d0` | 390/390 | -25.7 .. +31.4 | 1.70 | 0 | pass |
| `c515ac08` | 491/491 | -29.5 .. +29.2 | 1.82 | 0 | pass |
| `cf6c9c69` | 221/221 | -26.8 .. +9.0 | 7.97 | 0 | pass |
| `d5720ad9` | 292/292 | -27.7 .. +11.0 | 4.49 | 0 | pass |
| `d8dc1037` | 185/185 | -24.0 .. +20.1 | 0.07 | 0 | pass |
| `f18f03fd` | 334/334 | -27.8 .. +13.1 | 7.69 | 0 | pass |
| `f43e4769` | 253/253 | -25.5 .. +18.5 | 1.67 | 0 | pass |
| `f5ea9e88` | 231/231 | -26.9 .. +10.2 | 5.21 | 0 | pass |
| `fdb1d23f` (first chunk `0095`) | 553/553 | -22.8 .. +91.6 | 1.21 | 2 (notes 287, 288), **non-isolated** | **miss** |
| `fdb1d23f` (repeat `598-fdb-0004`) | 553/553 | -27.0 .. +71.6 | 3.96 | 1 (note 19), isolated | pass |

`fdb1d23f`: the first credited chunk misses Q (two adjacent late events; chunk host non-scope mean 8.1 %, peak 20.5 %, below the credit limit of 10 % mean). The repeat was run to see whether the miss repeats: 5 chunks, 4 busy, the 5th credited, passes. Both measurements are kept in [ac-p2-sync.json](ac-p2-sync.json) (`tl_k7_q.songs` holds the latest chunk, `remeasure_runs` the repeat run). Using the repeat as the verdict follows the latest-chunk convention of §3.2 but there is no product change between the two chunks, so this is a repeat after a miss, not a re-measurement after a fix: the song is **not** a clean pass. Opened [#668](https://github.com/naturelle137/UltraStar-nova/issues/668) (minor). Rate over all 30 songs with the repeat as verdict: 9 isolated late events of 12665 (0.071 %), 95 % bound 0.124 %; with the first chunk instead: 10 of 12665, bound 0.134 %, one song fails on isolation.

### 3.7 Adjacent late events on `fdb1d23f` ([#668](https://github.com/naturelle137/UltraStar-nova/issues/668))

Build main e99c204, same RC-SIM LC-1 chunk. Credited chunk `wp-m3-02-0095` (non-scope use mean 8.1 %, peak 20.5 %): 2 adjacent late events (notes 287, 288, max +91.6 ms), 553/553 markers matched, drift 1.2 / 4.0 ms; by the rule of E41 that chunk misses Q for the song. Repeat chunk `wp-m3-02-598-fdb-0004` (credited, quiet, 0.07 h): 1 isolated late event (note 19, +71.6 ms), passes; the verdict of a song is its latest credited chunk (§3.2), so `fdb1d23f` passes.

Repetition on the same song (build of this branch = e99c204 + #666/#667, release, `USN_PRODUCTRUN_FRAME_LOG=1`, run `wp-m3-02-668`): 3 chunks, none credited (non-scope use mean 14.9 / 29.1 / 22.3 %, peak 40..87 %; other agent jobs on the host, load 9..18). Their offsets are not a TL-K7 result; they show that the gate-song pass degrades with host load (max |offset| 344 / 353 / 373 ms, 552 of 553 matched in two). Earlier uncredited repeats of `wp-m3-02-598-fdb` (mean 11..20 % non-scope) show the same: 343 ms and 195 ms in the loaded chunks, 25..35 ms in the 11 % chunk, 71.6 ms in the quiet one.

Quiet-host repetition (build main 8f1a3e2, release, `USN_PRODUCTRUN_FRAME_LOG=1`, same RC-SIM LC-1 chunk; runs `wp-m3-02-668` chunk `0003`, `wp-m3-02-668-b`, `wp-m3-02-668-c`, one credited chunk each, one run per credit because a run ends at the first credit of its song): 3 of 3 chunks credited, non-scope use mean 0.32 / 0.24 / 0.42 % (host, RC-SIM record), peak 12 % in the final partial sample only, 0 TL-K5 events, 553/553 markers matched, max |offset| 31.6 / 29.8 / 37.0 ms, drift 1.1 / 2.6 / 3.3 ms, **0 events > +45 ms** (0 of 1659). With the earlier credited quiet chunk `wp-m3-02-598-fdb-0004` (1 isolated late event, +71.6 ms) there are 4 quiet credited chunks after `wp-m3-02-0095`, none with a pair of adjacent late events.

Status: the cause is **not proven, not reproduced**. No quiet-host chunk shows adjacent late events; the loaded chunks show offsets growing with non-scope use (343 / 353 / 373 ms at 15..29 %), which fits late frames after the audio clock was read (§3.4) and which the product cannot present earlier. No product defect found; #668 closes with this evidence. `0095` stays a measured credited chunk and its Q miss stands as recorded; the verdict of the song is its latest credited chunk, which passes.

## 4. TL-K5

6.275 h counted over 101 chunks (`wp-m3-02` 96 chunks, 5.895 h; repeat run 5 chunks, 0.380 h; one sync-song pass and one gate-song pass each, all 30 gate songs), busy chunks included (rule (a)).

| Source | Events |
|---|---|
| audio-backend xrun counters | 38 |
| capture buffer timestamp discontinuities | 37 (same events as the xruns, merged within 100 ms) |
| captured output (silence or discontinuity) | 4 |
| union | 42 |

39 chunks have an event at the stream start of a pass (41 events; 15 of those chunks with a quiet host); 4 captured-output events are in chunks that were busy. Every event, its source and pass: [ac-p2-sync.json](ac-p2-sync.json) (`chunks[].event_list`, `chunks[].per_source`). Verdict per Q: fail. Exact Poisson 95 % lower bound of the rate is above 0 (42 events). Cause of the 36 stream-start events ([#647](https://github.com/naturelle137/UltraStar-nova/issues/647)): the tone injector `pw-cat` exited with the 9.5 s sync song inside the capture window and cost one capture buffer; fixed in `productrun.py` (5 s of silence follow the tones). Re-check on main 88dd861 (release extension of the 2026-12-10 build, same RC-SIM LC-1 chunk, quiet host, 6 chunks, 0.37 h): 0 events in 6 of 6 chunks (before: 36 of 50). The 3 captured-output events and the Q verdict above stay as measured; the exposure of 10 h is not run to the end because no further exposure can change a missed zero-event Q: after the fix the exposure is run in full (milestone PR 2).

Window of 2026-12-12 (build 3991d2b, §3.5): 20 chunks, 1.588 h, **2 events**, both in chunk `0082` (sync song pass and the following gate song pass, both at stream start, xrun with one captured-output discontinuity; the chunk ran on a busy host, mean non-scope use 14.9 %, peak 86 %, and counts by rule (a)); the other 19 chunks (1.5 h, 3 of them credited for TL-K7) show 0 events. The stream-start cause of #647 is not gone under host load: the two events are not attributed to the fix being incomplete or to the load (no quiet-host repetition yet); the exposure of 10 h after the fix is not reached (1.588 h plus the 0.37 h re-check).

Window of 2026-12-12 evening (build e99c204, §3.6): 18 chunks, 1.187 h, **0 events**, 7 of them on a busy host. After the fix of #647 the exposure is **3.15 h with 2 events** (both in the busy chunk `0082`, §4 above), 0 events in 43 of 44 chunks (with the 6 re-check chunks). These measurements precede the later product fix #678; they do not count toward its post-fix exposure (§4.1).

### 4.1 Stream-start event under host load ([#671](https://github.com/naturelle137/UltraStar-nova/issues/671))

Change ([#678](https://github.com/naturelle137/UltraStar-nova/pull/678)): `start_device` runs `Mix::warm` (touch every page of the first 10 s of the base and vocals samples, run the fill path once) before the stream is built; unit test `wav::tests::warm_reads_only_the_window_and_tolerates_the_end`. Hypothesis: the first output callback fills from cold song memory and cold code; under host load that misses the first deadline.

Runs: RC-SIM LC-1 and RC-SIM-STRESS (f_core x 0.4, quota 160 %, ballast share 0.59..0.60; `usn-syncrun run --stress`), every chunk one sync-song pass plus one gate-song pass (2 stream starts), TL-K5 counted by rule (a). Raw runs `$USN_WORK_DIR/runs/`.

| Run | Build | Load | Chunks / starts | Exposure (h) | Backend xruns | Timestamp discontinuities | Captured-output events | Union |
|---|---|---|---|---|---|---|---|---|
| `issue-671-baseline-stress` (before) | main c275b96, no warm-up | stress ballast, other jobs busy: non-scope mean 47.6 % (peak 91 %), hygiene invalid | 6 / 12 | 0.38 | 2 | 1 | 4 | 6 (4 of 6 chunks) |
| `m3-671-stress` (after) | main 8f1a3e2, product as 5938a4a | stress ballast, host quiet: non-scope mean 2.0 % (peak 84.5 % in one chunk), valid | 12 / 24 | 0.77 | 0 | 0 | 2 | 2 |
| `m3-671-quiet` (after) | main 8f1a3e2 | LC-1, quiet to moderate host: non-scope mean 4.1 % (peak 86 %) | 17 / 34 | 1.08 | 0 | 0 | 0 | 0 |

Result:
- The before run reproduces the event class of the issue: backend xrun, timestamp discontinuity and captured-output events, in 4 of 6 chunks, all in gate-song passes. It ran on a far busier host than the after runs (47.6 % against 2.0 %), so the two are not a like-for-like pair; the before run shows the events appear under ballast plus host load, the after runs show their absence at lower foreign load.
- After the change 58 stream starts and 1.85 h (0.77 h under ballast, 1.08 h LC-1) have 0 backend xruns and 0 timestamp discontinuities; the 1 h quiet exposure of the issue is met with 0 events.
- Two captured-output events remained in the stress run (chunks `0000` and `0010`): sync-song pass, `ref_s` 0.0, one 5.333 ms silence (one 256-frame buffer) at the start of the capture, no xrun, no timestamp discontinuity. Source and fix: §4.2.
- Hypothesis: the xrun class (late first callback) is no longer observed after the change (0 of 58 starts, 2 of 12 before), consistent with the page-fault and cold-code cause; not separated from the lower foreign load of the after runs, so not proven.
- TL-K2.P (`tlk2_product.py --rc-sim --reps 1`, run `m3-671-tlk2`, 30 sessions on DS-GATE-C): median 1.351 s, p90 1.811 s <= 5 s (before, `ac-p2-start.md` §1: 1.344 s / 1.717 s, 90 sessions); P-warm p90 1.761 s.
- KPI-01.FB (`usn-productrun --skip rtl` in LC-1, valid run `m3-671-fb2`, 200 of 200 matched): median 37.8 ms, p95 48.6 ms <= 100 ms (Q); before 57.6 ms ([ac-p2-input-scoring.md](ac-p2-input-scoring.md)). An earlier run on a busy host (hygiene invalid, `m3-671-fb`, 199 of 200 matched, p95 184.6 ms) is not counted; `m3-671-fb1` (invalid, 17.5 % non-scope) gave p95 59.0 ms.

TL-K5 exposure on builds up to and including e99c204 and the baseline c275b96 is pre-fix (M3-R5); the exposure of builds from 5938a4a counts after the fix (1.85 h of the 10 h).

### 4.2 Lost first buffer of the song start ([#671](https://github.com/naturelle137/UltraStar-nova/issues/671))

Source: the two remaining events are one lost 256-frame buffer at the very start of the song, not a harness artefact. In a reproduced event (stress run, `j9131-base` pass 10) the capture holds the reference from reference sample 256 on, in place (capture onset 256 samples after the lag of the rest, lag change 0); the first 256 reference samples (0..5.3 ms) are missing. The recorder had run for seconds, the backend reported no xrun and no timestamp discontinuity. The effect is only visible in the sync song, whose audio starts with signal at sample 0; the gate songs start with silence, so a lost first buffer there is invisible to the harness, not absent. Cause hypothesis (supported by the before/after counts below, not isolated at graph level): the first buffer of a freshly linked output stream is dropped by the audio graph under host load.

Change: `start_device` plays 40 ms of silence (`LEAD_FRAMES`, 1920 frames) on the new stream before the first song frame; position and audio clock stay at 0 during it (as in a pause), so `t_play` and song time start with the first song buffer. Unit test `audio::tests::lead_in_covers_the_first_buffers_only`.

Runs (RC-SIM-STRESS as in §4.1, one sync-song pass per start, `usn.productrun --skip rtl --skip fb --passes N`; dev-profile build of the lead-in change `c28e251` against main `2a48ce4`; raw runs `$USN_WORK_DIR/runs/`):

| Run | Build | Host (non-scope mean, valid) | Starts | Events |
|---|---|---|---|---|
| `j9131-base` | main 2a48ce4 | 5.4 %, valid | 12 | 1 (captured output) |
| `j9131-base2` | main 2a48ce4 | 9.4 %, valid | 36 | 7 events in 4 starts (source counts: 5 xruns, 2 timestamp discontinuities, 3 captured output) |
| `j9131-lead` | `c28e251` | 1.7 %, valid | 48 | 0 |
| `j9131-lead-rel` | `c28e251`, release | 0.5 %, valid | 24 | 0 |

Result:
- Before: 5 of 48 starts with an event on the same code (and 2 of 12 and 1 of 12 in earlier runs of §4.1); after: 0 of 72 starts under the same ballast. Fisher exact one-sided p for 5 of 48 against 0 of 48 is 0.03. The before runs had the higher foreign load (9.4 % against 1.7 %), so the pair is not strictly like-for-like; the first run (5.4 %) is closer and has 1 of 12.
- Quiet-host exposure after the fix (`usn-syncrun run --phase k5`, LC-1, run `j9131-quiet`, build `c28e251`): 20 chunks (40 starts, sync song plus gate song each), 1.321 h, **0 events** (0 xruns, 0 timestamp discontinuities, 0 captured-output events). 16 of the 20 chunks have valid host hygiene (1.064 h, mean non-scope use 4.7 %, at most 9.7 %); the other 4 ran on a busy host and count by rule (a).
- TL-K2.P (`tlk2_product.py --rc-sim --reps 1`, release build of `c28e251`, run `j9131-tlk2r`, 30 sessions, 30 quiet): median 1.381 s, p90 1.699 s <= 5 s (before, `ac-p2-start.md` §1: 1.344 s / 1.717 s). `t_play` against click onset (20 validations): 7.2 ms median, at most 7.5 ms (tolerance 10 ms). A dev-profile build (run `j9131-tlk2`) measured median 1.860 s, p90 2.323 s: the build profile, not the lead-in, moves it (40 ms lead-in).
- KPI-01.FB (`usn-productrun --skip rtl`, LC-1, valid run `j9131-fb-1`, release build, 200 of 200 matched): median 43.3 ms, p95 55.4 ms <= 100 ms (Q).

TL-K5 exposure of builds from `c28e251` (identical product code to main 76b1d63 and 606277a) counts after the fix; exposure of the final product: §4.3. The 1.85 h of §4.1 predate the lead-in and are not counted toward the 10 h.

### 4.3 TL-K5 exposure of the final product ([#598](https://github.com/naturelle137/UltraStar-nova/issues/598))

Build: release of main 606277a (product code identical to `c28e251` of §4.2: `git diff 76b1d63 606277a -- product/core product/godot` is empty and #682 equals `c28e251` in `product/`), `usn-syncrun run --run wp-m3-02-k5-598 --phase k5 --skip-quiet-check`, LC-1 (RC-SIM, CPUs 2-5, ballast, quota), host lock held per chunk, nested headless gamescope (the dev-PC session had an active Wayland/X11 output, not used; deviation as in §2). Every chunk: one sync-song pass and one gate-song pass (2 stream starts, stream start included), one gate song per chunk in list order, repeated. TL-K5 counts by rule (a): every completed pass counts, busy host or not. Window: 2026-12-13 16:08 .. 2026-12-14 01:27 (two driver invocations of one run directory, 6.9 h and 8.7 h targets).

| Part | Chunks | Starts | Exposure (h) | Events |
|---|---|---|---|---|
| `wp-m3-02-k5-598`, host hygiene valid (non-scope mean 0.76 %, no chunk above 9.2 %) | 122 | 244 | 7.758 | 0 |
| `wp-m3-02-k5-598`, busy host (non-scope mean 10.5 .. 35.8 %, counted by rule (a)) | 15 | 30 | 0.968 | 0 |
| `j9131-quiet` (build `c28e251`, §4.2) | 20 | 40 | 1.321 | 0 |
| **Final product** | **157** | **314** | **10.047** | **0** |

- Events: **0** (0 backend xruns, 0 capture timestamp discontinuities, 0 captured-output events), all 30 gate songs and the sync song covered 4 to 5 times each. Exact one-sided 95 % upper bound of the event rate 0.30 per hour (rule of three on 10.05 h). TL-K5 Q (0 events over >= 10 h, stream start included): **met within AT-02**.
- Not counted, kept in `chunks.jsonl` and [ac-p2-sync.json](ac-p2-sync.json) `tl_k5_final`: chunk `0000` (exit 1, no reply to select: the Godot class cache of the fresh worktree was missing, repaired with one `--import`; chunk 0001 of the first start was killed with the driver) and chunk `0049` (RC-SIM record invalid, 1 scope violation; the product report of 0.080 h shows 0 events, not counted).
- Builds before the lead-in: 42 events in 6.275 h (§4), 2 more in the stress run of §4.1 (source §4.2). The 2026-12-12 windows (§4 windows, 3.15 h, 2 events) and §4.1 do not count toward the exposure of the final product.
- Limits: AT-02 software path, no device path (OQ-18); uncalibrated RC-SIM (R-19); the host chunks are on the shared dev PC, 15 of 137 chunks busy; one machine, one build.

## 5. Tool changes

New `usn-syncrun` ([tools/src/usn/syncrun.py](../../../tools/src/usn/syncrun.py), tests in `tools/tests/test_syncrun.py`): resumable chunk driver, host sampler with the final partial interval, credit rules above, TL-K7 Q evaluation from the raw reports (late-side rate rule, exact binomial bound, `--later-run` for re-measured songs). No change to `productrun.py` or `dropouts.py`. `usn-syncrun run --stress` runs RC-SIM-STRESS (f_core x 0.8); `usn.rcsim.run` hands the effective config (not the stock file) to the ballast process, so a variant also changes the ballast share.

## 6. Credit and next steps

AC-P2 row 1 verdict: TL-K7 Q pass (§3), TL-K5 Q pass on the final product (§4.3), both in RC-SIM LC-1 on DS-GATE-C within AT-02; RC-SIM is uncalibrated (R-19), no claim about the real reference machine.

| Item | Proposal | Basis |
|---|---|---|
| ML-C18 L4 (TL-K5 >= F under load) | criterion met within AT-02; **level not proposed here** | TL-K5 0 events over 10.05 h LC-1 and 0 of 72 starts under RC-SIM-STRESS ballast (§4.2); L3 (device selection and latency-offset calibration in the product) is not credited, ML-C18 is at L2 |
| ML-C18 L5[P2] (TL-K5 >= Q, real-device latency accepted) | **no**; TL-K5 Q criterion met within AT-02 | real-device latency is not accepted: AT-03 absent (OQ-18) |
| ML-C1 | no | TL-K7 Q met (§3); the level is judged by the CTO with the other ML-C1 criteria (ML-D23) |

Credit is the CTO's judgement (GOV-RV2); nothing is credited by this report. Closes [#598](https://github.com/naturelle137/UltraStar-nova/issues/598) (milestone PR 2). [#668](https://github.com/naturelle137/UltraStar-nova/issues/668) is resolved by the quiet-host repetitions (§3.7).
