---
id: lc2-md2-tlk5-749
evidence: ML-E4 (TL-K5 in RC-SIM LC-2/MD2: events against the in-process decode at nice 19, the worker policy and the decode and scan code paths)
wp: WP-M5-07
traces: DR-EX14, DR-AD11, DR-HW04, TL-K5, LC-1, LC-2, ADR-0018, ADR-0021
date: 2026-12-16
commit: main 310a466f (release build of the extension; arms with code changes of this branch are named per arm)
---

# TL-K5 under LC-2/MD2: what #751 changed, what it did not, where the events are

Issue [#749](https://github.com/naturelle137/UltraStar-nova/issues/749). Aggregates and song ids (first 4 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path. Same harness, profile (`rc-sim/0.2-uncalibrated`), chunk rules and song order as [lc2-md2-baseline](lc2-md2-baseline.md) (`usn-lc2run`, 3 background songs per chunk). Raw runs: `$USN_WORK_DIR/runs/lc2-nice19`, `lc2x-batch`, `lc2x-stream`, `lc2x-scan`, `lc2x-ctl` (`chunks.jsonl`). The report states figures. No threshold is edited, no level is credited, no `passes` is claimed.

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

## 5. Cause and limits

- Cause not established. What the data exclude within the sample: the harness and the RC-SIM profile (§4), the priority of the in-process decode (#751), the worker's scheduling class (SCHED_BATCH), the buffer size of the decode, the priority of the scan thread. What the data point to: the moments are those of the largest memory changes of the worker (model load and first inference at the start of `separate`; release of up to 2.9 GB of resident set when a worker ends, followed by the next decode and worker start), not a CPU share. Not yet separated: memory-bandwidth contention, page zeroing and freeing, the first-touch cost of the stream's own buffers at the opening. No trace of the audio thread was taken.
- Next experiment ([#749](https://github.com/naturelle137/UltraStar-nova/issues/749), then WP-M5-08, [#738](https://github.com/naturelle137/UltraStar-nova/issues/738)): arms between "no worker" and "worker present": a queue filled but the worker not started until the song ends; the worker started and idle; the in-process decode only. Each paired by song on the 30 gate songs against this control, on a quiet host.
- One chunk per song and arm; uncalibrated profile; the host was shared (other jobs stopped the harness several times, invalid chunks are not counted unless stated); LC-1 figures come from other days and builds.
