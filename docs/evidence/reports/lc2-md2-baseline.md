---
id: lc2-md2-baseline
evidence: ML-E4 (TL-K5, TL-K7, SP-K8, SP-K9, TL-K8 in RC-SIM LC-2/MD2 on the DS-GATE-C songs of AC-P2 row 1, shipped worker priority)
wp: WP-M5-07
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, SP-K8, SP-K9, TL-K5, TL-K7, TL-K8, KPI-G33, LC-1, LC-2, BZ-19, ADR-0018, ADR-0021, ADR-0040
date: 2026-12-16
commit: main 7af559eb (product and tools; `usn-lc2run` of this branch), release build of the extension
---

# LC-2/MD2 baseline: background preparation against play, shipped worker priority

Aggregates and song ids (first 8 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path. Per song, per source and per event figures: [lc2-md2-baseline.json](lc2-md2-baseline.json) (`usn-lc2run report --run lc2-main --run lc2-retry`). Raw runs: `$USN_WORK_DIR/runs/lc2-main/` and `lc2-retry/` (`chunks.jsonl`). The report states figures and differences. No threshold is edited, no level is credited, no `passes` is claimed.

## 1. Result

| Item | LC-2/MD2 (this run) | LC-1 (same songs, [ac-p2-sync](ac-p2-sync.md)) |
|---|---|---|
| Gate songs measured | **30 of 30** (30 eligible chunks of 64; the rest invalid, §2) | 30 of 30 |
| TL-K5 events, counted exposure | **46 events in 3.84 h** over 63 chunks (rule §2.2 (a): busy chunks count); on the 30 eligible chunks alone **24 events in 1.83 h**, 20 of 30 songs with at least one event | **0 events in 8.73 h** (137 chunks) |
| TL-K5 sources (all counted chunks) | 75 backend xruns, 24 captured-output events, 18 capture timestamp discontinuities (an event can carry several) | 0 |
| TL-K5 event time after play start | 16 at stream start (-0.08 .. +0.01 s), 5 within 60 s, 25 after 150 s; preparation stage then running: decode 17, separate 15, pitch 8, assemble 6 | – |
| TL-K7 late events (>= +45 ms), eligible chunks | 15 of 12665 markers; 0 non-isolated; 95 % upper bound of the rate 0.182 % (rule of E41/#655, <= 0.5 %) | 9 on the same songs (verdict chunk) |
| TL-K7 drift (<= 10 ms) | 30 of 30 songs; median 1.15 ms | 30 of 30 |
| TL-K7 display (Q window) | 28 of 30 songs in the baseline; `9725fec8` and `d5720ad9` incomplete passes (599 of 600 and 291 of 292 markers matched), offsets -253 .. +385 ms and -29 .. +58 ms; both complete and display_ok in the repeat (§3.2) | 30 of 30 |
| Queue coverage of the play window | 1.00 on all counted chunks (3 background songs per chunk, median play 220 s) | – |
| SP-K8 RTF, all 30 preparations finished in the window | p50 1.02, p90 1.56, max 1.94, min 0.79 | – |
| SP-K8 RTF, 13 preparations with >= 90 % of their run inside the play window | p50 0.96, p90 1.57 (max), min 0.79 | – |
| SP-K9 summed profile | game CPU mean 22 % (max 27 %), worker CPU mean 70 % (max 84 %) of one CPU; scope memory peak 4.51 GB (35 % of 12 GiB), RSS peak game 0.63 GB, worker 2.92 GB; 0 OOM kills; worker nice observed 19 | – |
| TL-K8 (resfit, RAM) | RAM F and Q fit; storage not measured here | – |

Profile `rc-sim/0.2-uncalibrated` on all chunks. **The figures are uncalibrated**; the RC-SIM record of each chunk names calibration status and profile.

## 2. Design and rules

- One chunk = one `usn-rcsim run --lc LC-2/MD2` (host lock, ballast, quota) of one product process; private library of one gate song plus three further gate songs (the next ones in `gate-c-v1` order, wrapping) as plain audio files. The harness puts them into the product's own queue through the song list (shipped path, nothing suppressed, worker `nice` 19 from `platform/linux.rs`), waits 20 s of worker steady state, plays the gate song with the AT-02 tones into the microphone and reads TL-K5 and TL-K7 as `usn-syncrun` does.
- Credit: TL-K5 counts for every completed pass (busy or not, metrics.md 2.2 (a)); TL-K7, SP-K8 and SP-K9 only for a chunk with a valid RC-SIM record, a quiet host and a queue that worked over >= 95 % of the play window. 32 chunks were invalid (host busy: other agent jobs on the shared host exceeded the 10 % non-scope limit), one had no TL-K7 credit, and one failed before the result (extension not imported in the fresh checkout); all stay in the JSON as records. Each song had at most four tries per run; three songs got a second run (`lc2-retry`).
- LC-1 reference: verdict chunk per song for TL-K7, TL-K5 of the eligible final-product chunks of AC-P2 row 1.
- The run spans 01:20 .. 08:10 on one day on a shared host; chunks of one song were not run back to back.

## 3. Disturbances (LC-2/MD2 shows, LC-1 does not)

1. **TL-K5 (critical for DR-EX14)**: with a queue preparing at `nice` 19, 46 events in 3.84 h against 0 in 8.73 h in LC-1; present in every preparation stage and at every point of the play window; clusters at stream start and from ~170 s on. Cause not established: the data separate neither CPU contention nor memory-bandwidth or I/O contention; `nice` does not stop the worker's FFmpeg/ONNX threads from competing for cores and caches with the audio threads. Issue: [#749](https://github.com/naturelle137/UltraStar-nova/issues/749); where the events are and what does not move them: [lc2-md2-tlk5-749](lc2-md2-tlk5-749.md).
2. **TL-K7 display on two songs** ([#750](https://github.com/naturelle137/UltraStar-nova/issues/750)): the baseline run showed `9725fec8` and `d5720ad9` as incomplete passes with offsets far outside the Q window; LC-1 shows none. The display timeline matched a note shown late by value and could lose it or give it a neighbour's time; it now keeps each note's own present time (#753). Repeat under LC-2/MD2 (`usn-lc2run run --keep-traces`, eligible chunks, same build, valid host): `9725fec8` 600 of 600 markers matched, offsets -27.6 .. +270.6 ms, one isolated late event (marker 294), display_ok; `d5720ad9` 292 of 292, -26.9 .. +11.9 ms, display_ok. The baseline chunks kept no trace; the traces of the repeat are under `$USN_WORK_DIR/runs/lc2-750c/*/traces/`. One repeat per song; LC-1 not repeated (30 of 30 in the baseline).
3. TL-K7 late events 15 against 9 on the same songs, all isolated; within the rate rule; no separate issue.

## 4. For DR-AD11 and the next experiment

- Preparing in the background at the shipped priority is **not** undisturbed play on this profile: TL-K5 fails in 20 of 30 songs; the figure for the DR-AD11 input is "0 events in 8.7 h without, 24 events in 1.8 h (valid host) with a queue of three songs".
- Preparation speed meanwhile: RTF p50 1.0, i.e. about real time of the song audio; a three-song queue outlasts a 3.7 min song.
- Next experiment: priority policy comparison under LC-2/MD2 (WP-M5-08: `nice`, SCHED_BATCH, cgroup CPU weight and a worker thread cap), paired by song on these 30 songs and with the same chunk rules; plus a run with the worker paused during play as the upper bound of what priority can achieve.
- Chain-dependent figures are re-measured if ADR-0040 is reverted (M5-RP3).

## 5. Limits

- Uncalibrated profile; one run per song (valid chunk), no repetition; LC-1 figures come from other days and builds (final product of AC-P2).
- Event causes are candidates (stage, time) only; no tracing of the audio thread was done.
- Some commit stamps in the JSON carry `-dirty` (uncommitted harness code of this branch in the checkout); the product sources equal main 7af559eb.
