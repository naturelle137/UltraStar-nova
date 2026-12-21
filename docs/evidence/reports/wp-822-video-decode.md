---
id: wp-822-video-decode
evidence: diagnostic, no credit, no threshold; RC-SIM LC-1 (rc-sim/0.2-uncalibrated) with every chunk hygiene-invalid (host busy); the decode ladder is shown by unit and integration tests and in the chunk records
issue: 822
traces: PFS-30, PFS-42, TL-K5, TL-K7, LC-1, ADR-0018, ADR-0021, ADR-0038
date: 2026-12-21
---

# Issue 822: prepared video files and the decode fallback

Code: `product/core/crates/video/src/ladder.rs`, `player.rs`, `stage.rs`; harness `usn-syncrun run --video | --no-video` (`tools/src/usn/syncrun.py`) around `usn-productrun`. Run records: `$USN_WORK_DIR/runs/wp-822-*/chunks.jsonl` (not committed; no lyrics in this report).

## 1. Prepared song carries the video

Real DS-DEV song (`video-only`, one `.mp4`, prepared with the shipped worker, `usn-prep/8-contour`): the generated `song.txt` holds `#VIDEO:<file>.mp4` and `#VIDEOGAP:0`; 497 notes, range -5..12 semitones, 2 octave jumps; the hand-made chart of `dev-songs/reference` has 434 notes, range -4..11, 3 octave jumps, and the same first lines. Screenshot of the play screen with the video behind notes and lyrics: [play-prepared-video.png](../../pr-artifacts/agent-9980-822/play-prepared-video.png) (1920x1080, gamescope headless, song time 70 s). The written folder `.txt` and the export carry the tags too (tests `folderwrite::tests`, `correction::tests`); a song prepared earlier shows its video on load (`song::tests`).

## 2. Decode fallback

`usn_video::ladder`: window of 30 due frames; 6 late ones make a step; one step per window, never back up within a video. Rungs: decode size 100 / 75 / 50 % of 1280x720, then frame rate 1/2 and 1/3 at 50 %. Audio threads, notes and lyrics are not touched (decoding runs on the video thread only). A step is logged on stderr (`usn-video: decode step 1280x720@1/1 -> 960x540@1/1 (late frames 6 of 30 due)`) and reported in the control state `play_video.decode` / `decode_steps`; `usn-productrun` copies both into the song pass, `usn-syncrun` into the chunk record (`video`). Proof: `player::tests::a_clock_the_decoder_cannot_follow_steps_the_decode_down_and_a_steady_one_never` (a clock 8x too fast takes the size step first, smaller frames arrive; a real-time clock takes none), `ladder::tests`.

## 3. RC-SIM LC-1, two DS-GATE songs

Plan: TL-K5 and TL-K7 of `usn-syncrun` on two DS-GATE-C songs with a synthetic 1920x1080 30 fps H.264 video beside them (`--video`), against the same songs without any video (`--no-video`). **Result: no credit.** The shared dev PC was never quiet: every chunk had 71-87 % CPU use outside the scope (limit 10 %, metrics.md 2.2), so RC-SIM marked every chunk invalid and TL-K5/TL-K7 are not credited for either arm. Only one gate song produced chunks in this window; the second was not reached. What the records do show:

| chunk | host load outside the scope (whole / CPUs 2-5, %) | TL-K5 events (all passes) | TL-K7 sync song max abs offset (ms) | TL-K7 gate song max abs offset (ms) | video: last rung, steps, decoded, late |
|---|---|---|---|---|---|
| plain-r1 | 78 / 61 | 0 | 82.503 | 694.539 | - |
| video-r1 | 85 / 65 | 2 | 70.55 | 2874.731 | 960x540@1/1, 1, 1, 29 |
| plain-r2 | 86 / 70 | 0 | 40.486 | 842.33 | - |
| video-r2 | 84 / 65 | 2 | 1128.546 | 793.283 | 960x540@1/1, 1, 4, 26 |
| plain-r3 | 87 / 71 | 1 | 140.799 | 4295.166 | - |
| video-r3 | 84 / 65 | 1 | 102.94 | 965.687 | 960x540@1/1, 1, 5, 25 |
| plain-r4 | 87 / 71 | 0 | 18.762 | 1633.344 | - |
| video-r4 | 77 / 58 | 1 | 19.204 | 971.086 | 960x540@1/1, 1, 10, 20 |

Reading (diagnostic only): the TL-K7 offsets of the gate song are large with and without a video (host-induced render stalls), so on this host they say nothing about the video. The sync song (short, no video) fails the same way in some chunks. The ladder took 0-1 steps in most video chunks, with the decoder starved to a few frames (decoded 1-10) by the load. TL-K5 events: 6 in the four video chunks, 1 in the four plain ones; at this host load that is no attribution, but the quiet-host run must look at it first. Not shown: a TL-K5/TL-K7 pass or fail with video on a quiet host.

## 4. Open

Valid LC-1 runs of two DS-GATE songs with video on a quiet host: `usn-syncrun run --run NAME --phase k7 --songs <id>,<id> --video` (and `--no-video` as control) under `with-corpus`; the report of that run decides acceptance item 3 of the issue.
