---
id: lc2-md2-tlk5-749
evidence: ML-E4 (TL-K5 in RC-SIM LC-2/MD2: events against the in-process decode at nice 19, the worker policy and the decode and scan code paths)
wp: WP-M5-07
traces: DR-EX14, DR-AD11, DR-HW04, TL-K5, LC-1, LC-2, ADR-0018, ADR-0021
date: 2026-12-20
commit: main 310a466f (§1-§4); main 4cfc5249 plus `usn-lc2run --worker` (§5, release build of the extension); main 097a9e1c plus `--worker threads1` (§6); main a95ff7aa plus the CPU limit during play (§7, first 12 songs); main 89dfe96a (§7, other 18 songs); branch of #749 at 24a06e90 (§8, §9 before) and a38135e9 (§8, §9 after); branch of #749 at 6ceca0b7 (§9.1 diagnosis), eda29439 (§9.2) and bcabedcd (§9.3); main 0ef53f0c (§9.4)
---

# TL-K5 under LC-2/MD2: what #751 changed, what it did not, where the events are

Issue [#749](https://github.com/naturelle137/UltraStar-nova/issues/749). Aggregates and song ids (first 4 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path. Same harness, profile (`rc-sim/0.2-uncalibrated`), chunk rules and song order as [lc2-md2-baseline](lc2-md2-baseline.md) (`usn-lc2run`, 3 background songs per chunk). Raw runs: `$USN_WORK_DIR/runs/j9603-ship`, `j9603-after`, `j9783-graph`, `j9783-after`, `j9826-churn`, `j9826-abA`, `j9826-abB`, `j9826-after`, `j9875`, `lc2-nice19`, `lc2x-batch`, `lc2x-stream`, `lc2x-scan`, `lc2x-ctl`, `lc2y-*`, `lc2z-*`, `lc2v-*`, `lc2u-*`, `lc2t*` (`chunks.jsonl`). The report states figures. No threshold is edited, no level is credited, no `passes` is claimed.

## 1. Result

| Item | Figure |
|---|---|
| Baseline ([lc2-md2-baseline](lc2-md2-baseline.md), before #751: decode in the game process at default priority) | 46 events in 3.84 h, 63 counted chunks |
| Rerun on main 310a466f (#751: the in-process decode of a background preparation at nice 19), first 4 gate songs of the pre-registered order (`lc2-nice19`) | **3 events in 0.24 h**, 4 eligible chunks, 3 of 4 songs (`0563`, `0727`, `0800`, one event each); the baseline has events on the same 3 songs |
| Shipped play path with the worker started without `fork` (§9.2), 29 of the 30 gate songs | **2 events in 1.77 h** (all completed chunks: 4 in 2.82 h); TL-K5 not met |
| Same path with huge pages off in the worker (§9.3), 29 of the 30 gate songs | **1 event in 1.76 h** (all completed chunks: 3 in 2.79 h); TL-K5 not met |
| Same path, release build of main 0ef53f0c (§9.4), all 30 gate songs, one valid chunk each | **0 events in 1.83 h** (30 valid chunks; all 43 completed chunks: 1 event in 2.64 h, on a chunk with foreign host load) |
| LC-1 reference | 0 events in 8.73 h |

#751 does not remove TL-K5 events: 3 of the first 4 gate songs still show one. The rerun covers 4 of 30 gate songs (the shared host did not stay quiet long enough for more, see §4); it shows that events remain, not their rate.

## 2. Where the events are

Class of an event by time after play start `t` and the finish times of the queue jobs of the chunk: `start` = `t` <= 1 s (the stream opens), `boundary` = within -1 .. +2 s of the finish of a queue job (the worker of one song ends, the next song starts decoding), `other` = else.

| Run | Chunks | Events | start | boundary | other |
|---|---|---|---|---|---|
| Baseline (`lc2-main`, `lc2-retry`) | 63 | 46 | 16 | **23** | 7 |
| `lc2-nice19` (main 310a466f) | 4 | 3 | 1 | 2 | 0 |

In the baseline 39 of 46 events (85 %) sit in two moments: the opening of the stream and the hand-over between two preparations. At the opening the worker is in `separate` (spleeter model load and first inference) in 14 of 16 events; the baseline stage count (decode 17, separate 15, pitch 8, assemble 6) follows from these two moments, not from the stage as such. The stage field names the stage the queue reports at that second.

## 3. Arms: what does not change it

Three variants of the product, each built into the release extension, run on the songs with events (`0563`, `0727`, `0800`, `c515`, `7495`, `f43e`; not every arm finished all of them, the host stopped the harness when other jobs made it busy). One chunk per song and arm, no repetition: the counts show direction only.

| Arm | Change | Chunks | Events | start | boundary | other |
|---|---|---|---|---|---|---|
| `lc2x-batch` | worker at SCHED_BATCH plus nice 19 (DR-HW04) | 3 | 4 | 1 | 2 | 1 |
| `lc2x-stream` | the decode of a preparation and the stem checks stream through a 64 KiB buffer instead of holding the song (3 copies of up to 345 MB) in memory; this is the code of this PR | 4 | 4 | 2 | 2 | 0 |
| `lc2x-scan` | stream plus the library scan thread at nice 19 | 3 | 3 | 2 | 1 | 0 |

Events appear in 2 of 3, 4 of 4 and 3 of 3 chunks of the arms, as in `lc2-nice19` (3 of 4) and the baseline (20 of 30 songs). A scheduling class, a thread's niceness or the size of the in-process buffers does not separate them from the baseline within this sample. The scan-thread change is not in the code (it moved nothing). A worker with one thread (`--threads 1`) was planned and not run (the host stayed busy).

## 4. Control without a queue

`usn-lc2run run --background 0`: the same chunk (RC-SIM LC-2/MD2 ballast and quota, the product process, the AT-02 tones, the 20 s settle time) with no background song, so the worker never starts. One chunk per song, release build of this branch, run `lc2x-ctl`, songs `0563`, `0727`, `0800`, `c515`, `f43e` (each had events in the queue arms; `0563` four times).

| Item | Control (`--background 0`) | With the queue (§1 and §3: `lc2-nice19` and the three arms) |
|---|---|---|
| Chunks with a complete pass | 7 (4 on a valid host: non-scope host load <= 10 %; 3 on a busy host: 14 .. 39 %) | 14 |
| TL-K5 events | **0 in 0.39 h** (the 4 valid chunks alone: 0 in 0.20 h) | events in 12 of 14 chunks |

One further control chunk (`7495`) is not counted: the host stalled (wall time 643 s against about 250 s, non-scope load 22.7 %), 105 events, 102 of them captured-output events. It shows that a stalled host alone makes events; it is no control figure. The 7 counted chunks include 3 on a busy host and show none.

The events need the queue: with the same profile, ballast, songs and harness and no background song the 5 songs give 0 events, with a queue 12 of 14 chunks give some. The paused-worker arm of [#738](https://github.com/naturelle137/UltraStar-nova/issues/738) (worker present, not running) has events at the stream start as well, so the trigger sits between "no worker" and "worker present": the worker's resident memory and start, the in-process decode thread, or the queue state of the game process. This separates the harness and the profile from the cause; it does not name the cause. One chunk per song; small sample; no test of significance beyond the count.

## 5. Arms between no worker and a running worker

`usn-lc2run run --worker ARM`: the queue and the in-process decode are the product's; the worker command (`USN_PREP_CMD`) is a stand-in. Arms: `decode` (the worker ends at once: only the in-process decode of each queued song runs), `idle` (a worker process exists and does nothing: no model, no inference), `late` (queue filled, the real worker starts when the song has ended), `real` (the shipped worker), `ctl` (`real` with `--background 0`: no queue). Every arm sets `USN_SEPARATE_READY=off`: the gate song is not separated before it plays (a stand-in cannot do it; the arms differ in the worker only). Same profile, ballast, 20 s settle time and chunk rules as §4, build main 4cfc5249 plus this change. One chunk per song and arm, songs `0563`, `0727`, `0800`, `c515` (events in the queue arms of §3; `f43e` for `decode` only), no repetition. Chunks of a host with non-scope load above 10 % are marked invalid and not counted.

| Arm | Valid chunks | Exposure | TL-K5 events | Chunks with events |
|---|---|---|---|---|
| `ctl` (no queue) | 4 | 0.23 h | **0** | 0 |
| `decode` (in-process decode only) | 5 | 0.29 h | **0** | 0 |
| `late` (worker after the song) | 3 (`0727`, `0800`, `c515`) | 0.18 h | **0** | 0 |
| `idle` (worker present, idle) | 3 (`0563`, `0800`, `c515`) | 0.17 h | 1 (`c515`, backend xrun) | 1 |
| `real` (shipped worker, running) | 4 | 0.23 h | **4** (`0727` 1, `0800` 1, `c515` 2) | 3 |

`idle` on `0727` (host load 18.9 %, invalid) shows 2 events; it is not counted. The `real` arm (4 events in 0.23 h) matches the rate of §1 (3 in 0.24 h).

What the arms say within this sample: the in-process decode of queued songs, a queue that is full but not served, and a worker process that exists and idles produce no events; events appear when the worker computes during the play (`real`). The stand-ins match §4's control (`ctl`: 0). Together with §3 (a scheduling class, niceness, buffer size do not separate the baseline) the trigger is the worker's computation itself (separation inference, model load, its release of memory), not its presence, the queue or the decode. The sample cannot tell CPU from memory bandwidth, and `idle` has one event in 3 chunks (one source, a backend xrun).

The arms of §5 to §7 do not separate the gate song before it plays; the shipped play path, which does, is §8.

## 6. Worker limited to one thread

`usn-lc2run run --worker threads1`: the shipped worker with `--threads 1` (the stub appends it to the worker's arguments; the last value wins), everything else as `real`. Pair `real` on the same build (release build of main 097a9e1c plus this change), same songs, same order, runs `lc2w-threads1` and `lc2w-real`, one chunk per song, `USN_SEPARATE_READY=off` as in §5. All 8 chunks on a quiet host (non-scope host load 0.3 .. 1.3 %), queue covered the play over the whole window (1.0).

| Arm | Chunks | Exposure | TL-K5 events | Chunks with events | Sources (backend xruns / capture timestamps / captured output) |
|---|---|---|---|---|---|
| `real` (worker at the default thread count) | 4 (`0563`, `0727`, `0800`, `c515`) | 0.23 h | **5** (1, 1, 1, 2) | 4 | 9 / 1 / 3 |
| `threads1` (`--threads 1`) | 4 (same songs) | 0.23 h | **1** (`c515`) | 1 | 0 / 0 / 1 |

Within this sample a worker limited to one thread has fewer events than the worker at the default thread count (1 against 5, 1 of 4 chunks against 4 of 4), and none on three of the four songs; it does not reach the control of §4 (`c515` still shows one captured-output event). The lever is therefore the worker's parallel compute (CPU share or memory bandwidth of its threads), not its presence (§5). One chunk per song and arm, 4 of the 30 gate songs: a direction, not a rate. The cost is preparation time (one thread against `cpu/2`) and was not measured here.

## 7. Worker on one CPU while a song plays

Product change (`usn-core` `prepare::set_play_active`, `platform::set_cpus_of`): while the game's session is playing, every thread of a background worker is restricted to one CPU (the last of the CPUs it was given); at the end of play it gets them back, a worker started during play is limited at once, and its threads started later are limited again at each progress event. The worker's own thread count is unchanged (fixed at its start). `USN_WORKER_PLAY_CPUS=all` switches the limit off. The unit test starts a real multi-threaded child and reads the CPU mask of each of its threads.

`usn-lc2run run --worker capped` is the shipped worker with the limit (the product default); `--worker real` runs it with `USN_WORKER_PLAY_CPUS=all` (the pair). Release build of main a95ff7aa plus this change for the first 12 gate songs (runs `lc2v-real`, `lc2v-capped`), release build of main 89dfe96a for the other 18 (runs `lc2u-real`, `lc2u-capped`, song list in the pre-registered order). All 30 gate songs, one eligible chunk per song and arm (the first one; non-scope host load <= 10 %, queue covered, a chunk the harness could not start is no chunk), `USN_SEPARATE_READY=off` as in §5. The arms alternated in rounds of two chunks on the shared host (other jobs ran at the same time within the limit). Three songs (`84b4`, `8ae8`, `9725`) have a second eligible `real` chunk, not counted.

| Arm | Songs | Exposure | TL-K5 events | Songs with events | Sources (backend xruns / capture timestamps / captured output) | Events at play start (<= 12 s) / after 150 s |
|---|---|---|---|---|---|---|
| `real` (no limit) | 30 | 1.83 h | **20** | 17 | 24 / 4 / 18 | 3 / 17 |
| `capped` (one CPU during play) | 30 | 1.83 h | **7** | 6 (`018d`, `18db`, `2408`, `9953`, `b4bd`, `f18f`) | 11 / 6 / 3 | 6 / 1 |
| LC-1, same songs | 137 chunks | 8.73 h | 0 | 0 | | |

The limit has 65 % fewer events than the unlimited worker (7 against 20, 6 of 30 songs against 17 of 30; the `real` arm repeats the rate of §1 and §5, 20 events in 1.83 h against 24 in 1.83 h in the baseline). The 17 events of the unlimited worker after 150 s (the hand-over between two preparations, the decode of the next song, §2) are 1 with the limit (`b4bd`, 277 s, stage `assemble`); what remains sits at the opening of the stream (6 of 7, first 12 s, stages `pitch` and `separate`; the unlimited arm has 3 there). The limit does not reach the control of §4 or LC-1: 7 events in 1.83 h against 0 in 8.73 h. One chunk per song and arm; no test of significance.

Songs `018d`, `18db`, `2408` (events in the first 12 songs with the limit): 6 further `capped` chunks (runs `lc2t1-capped`, `lc2t2-capped`, 2 per song, 0.36 h) have **0 events**; 3 `real` chunks (`lc2t1-real`, 0.18 h) have 2 events (`018d`). Together the three songs have 3 events in 9 `capped` chunks (0.54 h) against 3 events in 6 `real` chunks (0.36 h): the events are sporadic at the stream opening, not tied to these songs. The rate with the limit is about 3.8 events per hour (7 in 1.83 h) against 0 in 8.73 h at LC-1; the 95 % upper bound of LC-1 alone is 0.34 events per hour, so the two differ.

Cost (SP-K8): the finished preparations of the counted chunks have an RTF (wall time of the worker per second of audio; background songs prepared while the gate song plays and after) of 1.06 mean / 0.94 median without the limit (30 preparations) and 1.32 mean / 1.24 median with it (30 preparations): +25 % mean, +32 % median. The share of each preparation that overlapped the play differs between the arms (the table of the report JSON: `overlap`), the audio lengths differ, so the figure is not a clean per-CPU cost.

## 8. The shipped play path (gate song separated before play, stems)

The shipped product separates a song that has its own `.txt` before it plays it and renders instrumental plus vocals stem (PFS-44). The harness compares the captured output with exactly that mix: the two stem files the product wrote for the chunk, vocals at the song-vocals level (default 100 %), clipped as the sink clips, channel 0 (`usn.productrun.stem_reference`). The stems are at 48 kHz, so the product does not resample them and the reference is sample-exact. A play with the player's own voice on has no reference and is refused. TL-K7 keeps the marked song audio for its markers.

Arm `shipped` (nice 19, one CPU during play, queue of three songs, gate song separated before play), all 30 gate songs, same profile and chunk rules as §7, release build. Counted: the first eligible chunk per song.

| Pass | Songs with an eligible chunk | Exposure | TL-K5 events | Songs with events | Sources (backend xruns / capture timestamps / captured output) | Events <= 12 s / 12-150 s / after 150 s |
|---|---|---|---|---|---|---|
| Before §9 (`j9603-ship`, commit 24a06e90: main 9818531f plus the reference of §8 and the trace) | 28 (`1d30`, `361a`: none) | 1.71 h | **15** | 11 | 29 / 9 / 11 | 3 / 4 / 8 |
| After §9 (`j9603-after`, commit a38135e9: main de4f93c9 plus the fix) | 30 | 1.83 h | **9** | 8 | 21 / 7 / 9 | **0** / 1 / 8 |

All counted chunks, busy or not (metrics.md 2.2 (a)): before 19 events in 2.52 h (41 chunks); after 9 events in 1.83 h (30 chunks). Against LC-1 (0 events in 8.73 h) the shipped play path under LC-2/MD2 fails TL-K5 in both passes. The capture now agrees with the reference: the 117 to 307 captured-output events per song of the old comparison are gone.

## 9. Start events: cause and fix

`USN_AUDIO_TRACE` (product, off by default) records every song output callback and every capture callback with its monotonic time and scheduling policy, and every gap, stamp fault and server xrun.

Trace of the before pass:
- The output callback thread is not the cause. It ran realtime from its second or third buffer (within about 12 ms of the first, inside the 40 ms silent lead-in). No chunk has a playback xrun within 1 s of `t_play` (0 of 41).
- The **capture stream** is. 16 of 41 chunks have a capture xrun within 1 s of `t_play`. The microphone stream is opened right after the output stream, and its first buffers come irregularly (on `0800`: 16 ms, then 0 ms between buffer stamps, against 5.3 ms nominal) while PipeWire links it. The product counts that as an xrun. Whether it fell before or after `t_play`, the end of the 40 ms lead-in, was chance: 4 of the 16 counted.

Fix: the silent start now lasts until the capture stream has delivered 8 callbacks in a row in time (between half and one and a half buffers apart), at least the 40 ms lead-in and at most 500 ms; with no capture device, or a replayed take, nothing waits. The disturbance of the opening then happens before the song. The audio disturbance itself is not removed: it now falls in the silence, where nothing is played or scored.

After the fix (all 30 songs, 30 chunks): **0** start events. 12 of 30 chunks still have a capture xrun within 1 s of `t_play`, every one of them before it; no chunk has a playback xrun there. A product test reads the trace and fails without the fix (`product/tests/test_live_score.py`: 6 capture callbacks before the song instead of more than 8). The wait lengthens the silent start: 69 ms against 40 ms in the chunk inspected.

The fix is for the start events only. The difference in the other events between the passes (12 before, 9 after) is within one chunk per song and is not credited to it.

### 9.1 The events at the hand-over: cause

After the start fix, 8 of 9 events came 186 to 267 s into the song, at the hand-over between two preparations. Output and capture callback thread were both late in the same cycle although realtime (`SCHED_RR`).

`usn-lc2run run --graph-trace` (`pw-profiler` outside the scope, `usn.graphtrace`) records signal, wake and finish of every node per graph cycle. Run `j9783-graph` (product as in §9 after), 5 songs, 3 events, all at a hand-over:
- The PipeWire daemon was on time: the driver ran at most 188 µs after the cycle's scheduled time.
- Both game nodes woke 5 to 75 µs after their signal and did not finish for several cycles (the gap follows 12 to 27 ms later). The cycle is lost inside the game process, on both threads at once.
- The audio gap comes 0.5, 0.7 and 2.9 s after the finished preparation is stored: the next song is decoded, then its worker is started.

Cause: the worker was started with `fork`. `platform::spawn_background` set `nice 19` and the parent-death signal between `fork` and `exec` (`pre_exec`), which makes std `fork` instead of `posix_spawn`. `fork` write-locks the whole address space of the game (decoded songs included) and marks it copy-on-write; a thread that then writes memory waits, at any priority. Measured apart from the product (C program, 800 MB resident, a thread writing one page per millisecond, idle host, no RC-SIM): longest write 5.8 ms with `fork` + `exec`, 0.00 ms with `posix_spawn`.

### 9.2 Fix and measurement

Fix: nothing runs between `fork` and `exec`, so std uses `posix_spawn`. The game sets the priority on the child; the worker ties itself to the game (`usn_prep.parent`: `nice 19`, `PR_SET_PDEATHSIG`) before its imports. A unit test counts `fork` handlers and fails when the worker is started with `fork`. Worker limit, queue and pause behaviour are unchanged.

Same 30 gate songs, shipped arm, profile and chunk rules as §8 (`j9783-after`, commit eda29439, with `--graph-trace`; before: `j9603-after` of §8, without it):

| Pass | Chunks | Songs | Exposure | TL-K5 events | Songs with events | Sources (backend xruns / capture timestamps / captured output) | Events <= 12 s / 12-150 s / after 150 s |
|---|---|---|---|---|---|---|---|
| Before, first eligible chunk per song | 30 | 30 | 1.84 h | **9** | 8 | 21 / 7 / 9 | 0 / 1 / 8 |
| After, first eligible chunk per song | 29 | 29 (`7495`: none, busy host) | 1.77 h | **2** | 1 (`0800`) | 4 / 1 / 2 | 0 / 0 / 2 |
| After, all completed chunks (metrics.md 2.2 (a)) | 44 | 30 | 2.82 h | **4** | 3 | 4 / 1 / 4 | 0 / 1 / 3 |

The events after the fix:
- 2 in one chunk (`0800`, 211.4 and 211.5 s), about 1 s after the new worker began to separate. One or both game threads ran 3 to 9 ms late, the daemon was on time. The same hand-over, a shorter stall; what holds the threads there: §9.3.
- 2 single events in the middle of a song (`514d` 154 s, `7495` 58 s), captured output only: no gap, no xrun, no hand-over, both in chunks on a busy host.

TL-K5 (0 events) is **not met**.

### 9.3 The events left after §9.2: page migration

The two events on `0800` (§9.2) came 0.3 s after the next worker began to separate. Their graph trace (`j9783-after`) differs from §9.1: both game nodes were signalled and did **not wake** for about 8 ms while every other node ran on time. Over the 44 + 5 graph traces of §9, late wake-ups of the game's nodes come in groups only at such hand-overs.

A hand-over happens once per chunk, so a reproducer made more of them (scratch harness, not in the repository): gate song `0800`, 8 background songs, each worker killed 30 s after its start, about 6 hand-overs per chunk, same profile and shipped play path. A sampler outside the scope read state, wait channel and run-queue delay of the game's realtime threads about every millisecond. In the first chunk (`j9826-churn`, 2 events) an audio thread sat in uninterruptible sleep in `softleaf_entry_wait_on_locked` (run-queue delay unchanged) up to about 9 ms: it had touched a page that the kernel was moving (page migration).

The host compacts memory for a huge page only where a program asks for one (`transparent_hugepage/enabled` and `defrag`: `madvise`), and NumPy asks for large arrays. The allocating thread then moves pages of any process itself. The worker does this at nice 19 on one CPU and can be preempted while pages are unmapped; a realtime thread that needs one waits for it (no priority inheritance).

Fix: the worker switches transparent huge pages off for itself (`PR_SET_THP_DISABLE`, inherited by what it starts, `usn_prep.parent`); a unit test reads `THP_enabled` of the worker and of its child. Worker limit, pause and queue are unchanged.

A/B on the reproducer (alternating, 3 chunks per arm, runs `j9826-abA`, `j9826-abB`; all valid; counters of `/proc/vmstat` over the chunk, host-wide):

| Per chunk | A: worker as in §9.2 | B: huge pages off in the worker |
|---|---|---|
| `compact_stall` | 7710, 7679, 9153 | **0, 0, 0** |
| `pgmigrate_success` (pages) | 22.6 M, 19.7 M, 19.8 M | 0, 0.17 M, 0 |
| Waits of a realtime thread on a migrating page | 1, 0, 8 | **0, 0, 0** |
| TL-K5 events | 0, 0, 1 | 0, 0, 0 |

The effect on preparation: one DS-DEV song, both ways, at nice 19 outside RC-SIM gives byte-identical `song.txt`, `contour.json` and stems; 96 s with huge pages, 82 s without (one run each, no compaction stall in either: the cost under fragmented memory is not measured by this).

Same 30 gate songs, shipped arm, profile and chunk rules as §9.2, with the fix (`j9826-after`, commit bcabedcd, with `--graph-trace`; the harness now records the two `/proc/vmstat` counters per chunk):

| Pass | Chunks | Songs | Exposure | TL-K5 events | Songs with events | Sources (backend xruns / capture timestamps / captured output) | Events <= 12 s / 12-150 s / after 150 s |
|---|---|---|---|---|---|---|---|
| First eligible chunk per song | 29 | 29 (`7495`: none, busy host) | 1.76 h | **1** | 1 (`cf6c`) | 2 / 1 / 0 | 1 / 0 / 0 |
| All completed chunks (metrics.md 2.2 (a)) | 45 | 30 | 2.79 h | **3** | 2 | 4 / 2 / 1 | 3 / 0 / 0 |

- The counted event is at 0.29 s after play start (`cf6c`): the capture thread alone woke about 5 ms late once, one page fault in the callback before; the output thread was on time. Its cause is **not established** (no kernel-side sample of that chunk).
- The other 2 are in one chunk on a busy host (`018d`, 1.7 and 2.1 s, host load 26 % outside the scope).
- No event later than 12 s into a song, and none seen in the captured output only. This pass is a weaker test of the hand-over than §9.2: 6 chunks had one during the song (14 in §9.2). The separation before play is faster without huge pages, so the song starts sooner after the first background preparation began, which then more often ends after the song.
- The host compacted during every chunk (`compact_stall` 152 to 4405 per chunk, median 701) although the worker no longer does: other jobs shared the host. Their compaction moves the game's pages too.
- Preparation: over the background songs prepared in both passes on a quiet host, the median RTF is unchanged (1.27 before, 1.29 after); the stage `separate` takes 0.32 of its former time, `pitch` 1.28, `lyrics` 1.00 (medians of per-song ratios; different runs on a shared host).

TL-K5 (0 events) is **not met** in this pass.

## 9.4 Re-measurement on main 0ef53f0c, with a sampler on the audio threads

Same harness, profile, 30 gate songs, shipped arm and chunk rules as §9.3 (`j9875`, release build of main 0ef53f0c, which holds §9.2 and §9.3, built once and left unchanged during the run; `--keep-traces --graph-trace`). The host was shared with other jobs (the harness stopped several times for "host not quiet" and retried), so a chunk counts as valid only with non-scope host load <= 10 % (`rcsim_valid`).

| Pass | Chunks | Songs | Exposure | TL-K5 events | Events <= 12 s |
|---|---|---|---|---|---|
| Valid chunks (one per song, the first valid) | 30 | 30 | 1.83 h | **0** | 0 |
| Invalid chunks (host load 10.7 .. 37.8 %, repeats of songs) | 13 | 8 | 0.81 h | 1 | 0 |
| All completed chunks (metrics.md 2.2 (a)) | 43 | 30 | 2.64 h | **1** | 0 |

- The one event: song `9953`, 68.3 s into the play, stage `pitch`, a captured-output event only (no backend xrun, no capture timestamp fault), in a chunk with non-scope host load 12.3 % (peak 58.7 %). The product's own trace of that chunk (`USN_AUDIO_TRACE`) has 15,359 output and 15,360 capture callbacks, none later than 9 ms after the previous one, no gap, stamp or server record. The product kept its timing; the event is attributed to the foreign load on the recording side; not established beyond that. Two other chunks of `9953` (also invalid, 11.2 and 24.3 %) have none.
- `/proc/vmstat` `compact_stall` per chunk: 215 .. 933 on the valid chunks (median 459), 215 .. 3,464 on all. The worker no longer compacts (§9.3); the stalls are other jobs'. No chunk with 0 stalls, no event in a valid chunk.
- Sampler outside the scope (scratch script, not in the repository): state, wait channel, run-queue delay and page-fault counters of the game's realtime threads about every 0.7 ms for 15 s after each new realtime thread appeared (the opening of a stream); 107 windows, 2.12 million samples. The output thread (`pw_out`) and the capture thread (`pw_in`) were asleep in `ep_poll`, in a futex wait or running in all but 87 samples. One sample of the output thread (5.7 s into a window, no event) waited in `softleaf_entry_wait_on_locked` (page migration). In 16 windows the capture thread sat in uninterruptible sleep in `synchronize_rcu_normal` for 1 .. 11 ms in the first milliseconds of its life, before its first callbacks: that falls into the silent start that waits for 8 callbacks in time (§9), which is the reason the start has no event.
- Against LC-1 (0 events in 8.73 h): 0 events in 1.83 h cannot show the same rate as LC-1 (95 % upper bound of the rate 1.6 events per hour here, 0.34 at LC-1), but it differs from the rate before the fixes: the limited worker of §7 had 3.8 events per hour (7 in 1.83 h); with that rate 0 in 1.83 h has a probability of about 0.1 %. One chunk per song; uncalibrated profile; the NUC is not measured.

TL-K5 (0 events) is met on the valid chunks of the shipped play path; no threshold is edited, no level is credited, no `passes` is claimed.

## 10. Cause and limits

- Start events: cause named and fixed (§9); none in the 43 chunks of §9.4.
- Hand-over events: the `fork` of the worker start, fixed (§9.1, §9.2).
- Waits on pages under migration: compaction for huge pages by the worker, fixed (§9.3).
- Result (§9.4): 0 events in 1.83 h on 30 valid chunks; 1 event in 2.64 h over all chunks, on a chunk with foreign host load. Compaction by programs outside the product is not under its control. Worker limit, pause and queue are decided in [ADR-0045](../../decisions/0045-preparation-process-model.md) and are not changed here. The experiment switches `USN_EXPERIMENT_PLAY_PAUSE` and the numeric `USN_WORKER_PLAY_CPUS` are not in the product; `USN_WORKER_PLAY_CPUS=all` stays as the uncapped arm of the measurement.
- Earlier arms (§1 to §7): what the data exclude within the sample: the harness and the RC-SIM profile (§4), the priority of the in-process decode (#751), the worker's scheduling class (SCHED_BATCH), the buffer size of the decode, the priority of the scan thread, the in-process decode itself, the queue state and the worker's presence (§5). The trigger of the events during play is the worker's computation (§5 to §7); how it reaches the game's audio threads is in §9.1 and §9.3.
- One chunk per song and pass; uncalibrated profile; the host was shared (other jobs made some chunks invalid); LC-1 figures come from other days and builds; the NUC is not measured; no threshold is edited, no level is credited.
