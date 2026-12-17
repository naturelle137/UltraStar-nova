---
id: lc2-md2-tlk5-749
evidence: ML-E4 (TL-K5 in RC-SIM LC-2/MD2: events against the in-process decode at nice 19, the worker policy and the decode and scan code paths)
wp: WP-M5-07
traces: DR-EX14, DR-AD11, DR-HW04, TL-K5, LC-1, LC-2, ADR-0018, ADR-0021
date: 2026-12-17
commit: main 310a466f (§1-§4); main 4cfc5249 plus `usn-lc2run --worker` (§5, release build of the extension); main 097a9e1c plus `--worker threads1` (§6); main a95ff7aa plus the CPU limit during play (§7, first 12 songs); main 89dfe96a (§7, other 18 songs)
---

# TL-K5 under LC-2/MD2: what #751 changed, what it did not, where the events are

Issue [#749](https://github.com/naturelle137/UltraStar-nova/issues/749). Aggregates and song ids (first 4 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path. Same harness, profile (`rc-sim/0.2-uncalibrated`), chunk rules and song order as [lc2-md2-baseline](lc2-md2-baseline.md) (`usn-lc2run`, 3 background songs per chunk). Raw runs: `$USN_WORK_DIR/runs/lc2-nice19`, `lc2x-batch`, `lc2x-stream`, `lc2x-scan`, `lc2x-ctl`, `lc2y-*`, `lc2z-*`, `lc2v-*`, `lc2u-*`, `lc2t*` (`chunks.jsonl`). The report states figures. No threshold is edited, no level is credited, no `passes` is claimed.

## 1. Result

| Item | Figure |
|---|---|
| Baseline ([lc2-md2-baseline](lc2-md2-baseline.md), before #751: decode in the game process at default priority) | 46 events in 3.84 h, 63 counted chunks |
| Rerun on main 310a466f (#751: the in-process decode of a background preparation at nice 19), first 4 gate songs of the pre-registered order (`lc2-nice19`) | **3 events in 0.24 h**, 4 eligible chunks, 3 of 4 songs (`0563`, `0727`, `0800`, one event each); the baseline has events on the same 3 songs |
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

Not a TL-K5 figure: with the gate song separated before play (the shipped path since #766, `USN_SEPARATE_READY` unset) every chunk shows 117 to 306 captured-output events, with the queue (`lc2y-shipped`: 4 of 4 chunks, 117, 307, 161, 142 events, 563 .. 681 s wall) and without it (`lc2z-ctlship`: `0563` 117, `0727` 306, backend xruns 0). The first events are 2 s apart, the backend xrun counts stay at 0 to 4: this looks like the comparison of the captured output with the reference not holding for the shipped play path (stems, player voice through the speakers), not like a stall. Not verified. TL-K5 figures with the shipped play path need that comparison reworked first (not done here).

## 6. Worker limited to one thread

`usn-lc2run run --worker threads1`: the shipped worker with `--threads 1` (the stub appends it to the worker's arguments; the last value wins), everything else as `real`. Pair `real` on the same build (release build of main 097a9e1c plus this change), same songs, same order, runs `lc2w-threads1` and `lc2w-real`, one chunk per song, `USN_SEPARATE_READY=off` as in §5. All 8 chunks on a quiet host (non-scope host load 0.3 .. 1.3 %), queue covered the play over the whole window (1.0).

| Arm | Chunks | Exposure | TL-K5 events | Chunks with events | Sources (backend xruns / capture timestamps / captured output) |
|---|---|---|---|---|---|
| `real` (worker at the default thread count) | 4 (`0563`, `0727`, `0800`, `c515`) | 0.23 h | **5** (1, 1, 1, 2) | 4 | 9 / 1 / 3 |
| `threads1` (`--threads 1`) | 4 (same songs) | 0.23 h | **1** (`c515`) | 1 | 0 / 0 / 1 |

Within this sample a worker limited to one thread has fewer events than the worker at the default thread count (1 against 5, 1 of 4 chunks against 4 of 4), and none on three of the four songs; it does not reach the control of §4 (`c515` still shows one captured-output event). The lever is therefore the worker's parallel compute (CPU share or memory bandwidth of its threads), not its presence (§5). One chunk per song and arm, 4 of the 30 gate songs: a direction, not a rate. The cost is preparation time (one thread against `cpu/2`) and was not measured here.

## 7. Worker on one CPU while a song plays

Product change (`usn-core` `prepare::set_play_active`, `platform::set_cpus_of`): while the game's session is playing, every thread of a background worker is restricted to one CPU (the last of the CPUs it was given); at the end of play it gets them back, a worker started during play is limited at once, and its threads started later are limited again at each progress event. The worker's own thread count is unchanged (fixed at its start). `USN_WORKER_PLAY_CPUS=all` switches the limit off. The unit test starts a real multi-threaded child and reads the CPU mask of each of its threads.

`usn-lc2run run --worker capped` is the shipped worker with the limit (the product default); `--worker real` runs it with `USN_WORKER_PLAY_CPUS=all` (the pair). Release build of main a95ff7aa plus this change for the first 12 gate songs (runs `lc2v-real`, `lc2v-capped`), release build of main 89dfe96a for the other 18 (runs `lc2u-real`, `lc2u-capped`, song list in the pre-registered order). All 30 gate songs, one eligible chunk per song and arm (the first one; non-scope host load <= 10 %, queue covered, a chunk the harness could not start is no chunk), `USN_SEPARATE_READY=off` as in §5. The arms alternated in rounds of two chunks on the shared host (other jobs ran at the same time within the limit). Four songs (`0727`, `84b4`, `8ae8`, `9725`) have a second eligible `real` chunk, not counted.

| Arm | Songs | Exposure | TL-K5 events | Songs with events | Sources (backend xruns / capture timestamps / captured output) | Events at play start (<= 12 s) / after 150 s |
|---|---|---|---|---|---|---|
| `real` (no limit) | 30 | 1.83 h | **20** | 17 | 24 / 4 / 17 | 4 / 16 |
| `capped` (one CPU during play) | 30 | 1.83 h | **7** | 6 (`018d`, `18db`, `2408`, `9953`, `b4bd`, `f18f`) | 11 / 6 / 3 | 6 / 1 |
| LC-1, same songs | 137 chunks | 8.73 h | 0 | 0 | | |

The limit has 65 % fewer events than the unlimited worker (7 against 20, 6 of 30 songs against 17 of 30; the `real` arm repeats the rate of §1 and §5, 20 events in 1.83 h against 24 in 1.83 h in the baseline). The 16 events of the unlimited worker after 150 s (the hand-over between two preparations, the decode of the next song, §2) are 1 with the limit (`b4bd`, 277 s, stage `assemble`); what remains sits at the opening of the stream (6 of 7, first 12 s, stages `pitch` and `separate`; the unlimited arm has 4 there). The limit does not reach the control of §4 or LC-1: 7 events in 1.83 h against 0 in 8.73 h. One chunk per song and arm; no test of significance.

Songs `018d`, `18db`, `2408` (events in the first 12 songs with the limit): 6 further `capped` chunks (runs `lc2t1-capped`, `lc2t2-capped`, 2 per song, 0.36 h) have **0 events**; 3 `real` chunks (`lc2t1-real`, 0.18 h) have 2 events (`018d`). Together the three songs have 3 events in 9 `capped` chunks (0.54 h) against 3 events in 6 `real` chunks (0.36 h): the events are sporadic at the stream opening, not tied to these songs. The rate with the limit is about 3.8 events per hour (7 in 1.83 h) against 0 in 8.73 h at LC-1; the 95 % upper bound of LC-1 alone is 0.34 events per hour, so the two differ.

Cost (SP-K8): the finished preparations of the counted chunks have an RTF (wall time of the worker per second of audio; background songs prepared while the gate song plays and after) of 1.05 mean / 0.93 median without the limit (33 preparations) and 1.32 mean / 1.24 median with it (30 preparations): +25 % mean, +34 % median. The share of each preparation that overlapped the play differs between the arms (the table of the report JSON: `overlap`), the audio lengths differ, so the figure is not a clean per-CPU cost.

## 8. Cause and limits

- Cause not established. What the data exclude within the sample: the harness and the RC-SIM profile (§4), the priority of the in-process decode (#751), the worker's scheduling class (SCHED_BATCH), the buffer size of the decode, the priority of the scan thread, the in-process decode itself, the queue state and the worker's presence (§5). What the data point to: the worker's parallel computation during play (§5, §6, §7: one thread or one CPU removes most events), at the moments of its largest memory changes (model load and first inference at the start of `separate`; release of up to 2.9 GB of resident set when a worker ends, followed by the next decode and worker start; §2). Not yet separated: memory-bandwidth contention against CPU share, page zeroing and freeing, the first-touch cost of the stream's own buffers at the opening. No trace of the audio thread was taken.
- Done for #749: the one-CPU limit during play (§7): 65 % fewer events over the 30 gate songs. Open (not done here): the 7 events that remain with the limit against the LC-1 level (6 of 7 at the opening of the stream, cause not traced); the comparison on the shipped play path (gate song separated before play, stems): the comparison of the captured output with the reference does not hold for it (§5), so its TL-K5 figure needs that comparison reworked first; WP-M5-10 ([#778](https://github.com/naturelle137/UltraStar-nova/issues/778)) decides whether a process model or a pause replaces the limit (WP-M5-08 [#738](https://github.com/naturelle137/UltraStar-nova/issues/738) is closed). No threshold is edited, no level is credited.
- One chunk per song and arm; uncalibrated profile; the host was shared (other jobs stopped the harness several times and made some chunks invalid); LC-1 figures come from other days and builds.
