---
id: wp-m1-54-playback
evidence: ML-E1 diagnostic (no credit, no threshold at L1); headless null-driver run, not RC-SIM, not a display
wp: WP-M1-54
traces: DR-N18, DR-IF01, DR-IF02, DR-IF06, DR-IF09, DR-AP03, DR-AP04, ADR-0015 a, ADR-0020, ML-C5 L1, ML-C1 L1, TL-K7, R-27
stack: Godot 4.7.2-stable + gdext 0.5.6 + Rust core (`product/core`)
date: 2026-12-02
---

# WP-M1-54: classic song through the song model on the audio clock

Code: [product/](../../../product/README.md) (`usn-core` modules `song`, `playback`, `wav`; scene `product/godot/highway.gd`). Inputs: DS-FIX only (committed `.txt` fixtures; generated click audio of the sync song under a temporary directory; no corpus).

## 1. What was demonstrated

| Claim | Evidence |
|---|---|
| Classic `.txt` is read only through the song model | `song.rs` is the only consumer of the codec: `.txt` -> `usn-codec` -> `usn-songmodel` check -> model JSON; timeline, event log and trace read that JSON (`product/tests/tests/contract.rs` `only_the_song_module_reads_the_classic_txt`) |
| Codec behaviour pinned to the shared suite | the product uses the same `usn-codec` crate the conformance suite (`tests/conformance/codec`) runs in `core/crates/codec/tests/conformance.rs`; no second parser, so no duplicated logic (no TD row) |
| Every DS-FIX fixture plays to its end or is refused with a reason code | `ds_fix_fixtures_play_end_to_end_through_the_model`: non-defect fixtures run frame by frame to the end and yield a valid presentation trace; defect fixtures are refused with a catalogued code |
| No independent wall-clock song timer; no disk wait in the real-time path | `Playback` takes song time as an argument and has no clock, sleep or file access; the song audio is decoded into memory at startup and the output callback only copies from it (`song_time_has_no_wall_clock_source`) |
| End to end in the real boundary | `test_sync_song_plays_end_to_end_and_tl_k7_first_value`: Godot + gdext + null driver, sync song plays until the clock passes the last note, event log valid (`t_sel`, `t_play`, `line_shown`, `note_shown` for 10 notes, `song.end`), no xrun, no title in the log |
| Presentation timestamps and xruns in the event log | `note_shown` / `line_shown` are emitted after the draw of the frame that first shows them; xruns as before (`xrun`, source `playback`) |

## 2. TL-K7 first value (sync song, no threshold at L1)

Trace: presentation timing trace v0 written by the product (`--usn-present-trace`), validated by `usn.presentcontract` (no violation), TL-K7 by the same module with the click times of the sync song as audio onsets (`song_origin_ms` = first audio callback minus one buffer, from the audio clock).

| Quantity | Value |
|---|---|
| markers matched | 10 / 10 |
| display offset, max abs | 12.6 ms (range -4.1 … +12.6 ms) |
| drift slope | +31.9 ms/min over 9 s (10 points; not a drift estimate) |
| accumulated drift | 4.7 ms |
| jitter | 5.4 ms |
| presentation uncertainty | one frame, 16.667 ms |

Limits: the run is headless with the null audio driver on a loaded host. The null driver advances the clock from monotonic time, so the value measures the clock-to-frame path (interpolation, frame scheduling) and says nothing about device latency or clock drift against a real output. Present time is the post-draw monotonic time snapped to the nominal 60 Hz grid, without vblank provenance. No audio is captured; the onsets are the generated click positions. No threshold applies at L1 and no maturity credit follows from this value.

## 3. Open limits

- The timeline contract takes the model as JSON text per call, so each frame re-parses the model; fine for the fixtures, to be measured on a full-length song before M1 closes (frame-time budget of WP-M1-52 harness).
- Song audio must be 16-bit PCM WAV at the device rate; other formats are refused with `audio-format-unsupported` (no decoder or resampler yet).
- Device output latency is not part of the clock (WP-M1-52 §2), so the offset to the audible onset is not measured.
