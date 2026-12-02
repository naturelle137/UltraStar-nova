---
id: wp-m1-56-live-pitch
evidence: ML-E1 diagnostic (no credit, no threshold at L1); replay run headless, device run on the host PipeWire (RC-DEV, AT-02), not RC-SIM
wp: WP-M1-56
traces: DR-N18, DR-IF07, DR-AD02 default, DR-EX03, ML-C2 L1, AT-02, TL-K4.S
stack: Godot 4.7.2-stable + gdext 0.5.6 + Rust core (`product/core`), pitch method `usn-pitch` (plain YIN)
date: 2026-12-02
---

# WP-M1-56: microphone capture and live pitch

Code: [product/](../../../product/README.md) (`usn-core` module `capture`, `usn-gdext` `UsnApp`, scene `product/godot/highway.gd`). Method seam: `capture::Live` takes mono samples and returns DR-IF07 frames; the detector behind it is `usn-pitch` (YIN, 50 frames/s, algorithmic delay 20 ms, [pitch crate](../../../product/core/crates/pitch)); replacing the method replaces that one type.

## 1. What was demonstrated

| Claim | Evidence |
|---|---|
| Duplex capture, default and configured device | `capture::start_device` opens the input beside the output (`--usn-audio=device --usn-mic=device`); `$USN_MIC_DEVICE` / `device:NAME` select by description or id, a miss lists the available devices |
| Real-time path does no disk, lock or inference | the input callback only downmixes into a wait-free ring (`capture::Shared`); the render thread drains and runs the detector |
| Frames {song time (compensated), f0/unvoiced, confidence, onset} | song time = detector time + song time of capture sample 0 (first capture callback vs the audio-clock origin) - `--usn-mic-latency-ms`; `capture::Live` unit tests |
| Live display | `UsnApp.pitch_json()` -> `highway.gd` draws the newest voiced frame on the sing line (octave-folded to the note rows, size by confidence) |
| Replay mode, deterministic | `--usn-mic=WAV`: same WAV, same frame log (`test_injected_syn_performance_gives_live_pitch_frames_and_tl_k4s_first_value` runs twice and compares; `replay_frames_equal_offline_analysis_whatever_the_chunking` compares with `usn_pitch::analyze`); the log validates with `usn.frames` |
| Frames logged | `--usn-pitch-log` (stream JSON), `onset_detected` events with song time |
| Xruns observable | capture callback gaps > 2.5 buffers, device errors and ring overruns count as capture xruns -> `xrun` events with source `capture`; an overrun becomes silence of the lost length so frame times stay aligned |

## 2. TL-K4.S first values (no threshold at L1)

DS-SYN `perfect` performance (pure timbre, no vibrato, 5 notes, 3 s) of a 5-note song, metric `usn.metrics.tl_k4s_perf` (WP-M1-42, 50 cent tolerance).

| Run | n voiced / unvoiced | RPA | voicing recall | voicing false alarm |
|---|---|---|---|---|
| replay (WAV as microphone, CI test) | 125 / 40 | 0.96 | 0.976 | 0.05 |
| device (AT-02 null sink `usn_at02_mic` -> product input, host PipeWire) | 102 / 47 | 1.00 | 1.00 | 0.00 |

The truth frames are the DS-SYN note f0 on the detector frame grid (note edges included). The device run injects the WAV with `usn.audio at02 inject` about 440 ms after the song start; the first voiced frame is stamped at 0.44 s and truth is shifted by that 440 ms (best RPA over offsets of -200..1500 ms), so the offset is the injection delay of the test script, not a product latency. Two `onset_detected` events at 440 and 2440 ms match the two voiced runs.

## 3. Limits

- Input and output device latency are not measured by the product; `--usn-mic-latency-ms` is a manual compensation (default 0). Round-trip latency (TL-K6) needs the WP-M1-32 loopback measurement and is not part of this value.
- The device run was one short run on a shared host PipeWire (other `usn_at02_mic*` sinks exist); no repetition, no quantum sweep, no xrun was induced on capture. Xrun events for capture are covered by the ring and counter unit tests, not by a device fault.
- Plain YIN, no postprocessing; onset = first voiced frame after unvoiced. Octave-folded display only; scoring uses the frames unfolded (WP-M1-57).
- Device input must be 32-bit float; other formats are refused with a message.
