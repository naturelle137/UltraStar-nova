---
id: wp-m1-52-integration
evidence: ML-E1/ML-E2 diagnostic (no credit, no threshold); RC-SIM indicative only, every run invalid (host hygiene)
wp: WP-M1-52
traces: DR-AD01, DR-N18, DR-SUB01, DR-SUB15, DR-IF10, DR-AP03, ADR-0028, R-26
stack: Godot 4.7.2-stable (official binary, GDScript scene) + gdext 0.5.6 (API 4.6, runtime 4.7.2) + Rust core (`product/core`) + cpal 0.18.2 PipeWire backend
date: 2026-12-01
---

# WP-M1-52: Godot / gdext / Rust boundary and audio clock

Code: [product/](../../../product/README.md). Inputs: a synthetic 440 Hz tone generated in Rust (no corpus, no song). Run records: `$USN_WORK_DIR/runs/m52-*/result.json` (not committed). Harness: `product/tests/measure.py`.

## 1. What was demonstrated

| Claim | Evidence |
|---|---|
| The real boundary builds and loads: Rust `cdylib` (gdext) loaded by Godot 4.7.2; API 4.6 library on a 4.7.2 runtime | `godot-rust (API v4.6.stable.official, runtime v4.7.2.stable.official, safeguards strict)` in every run; `product/tests/test_headless.py` |
| Rust audio clock reaches a Godot scene | the scene reads `UsnApp.clock_ms()` every frame (`product/godot/main.gd`); headless test: after 0.6 s of the null driver `clock_ms` ≥ 300; measured runs below read it per rendered frame |
| Clock semantics | frames delivered to the output by completed callbacks, interpolated within one buffer by monotonic time since the last callback (never ahead by more than one buffer); wait-free writer (seqlock); deterministic unit/contract tests with injected time |
| Real device path | cpal PipeWire output stream to a private null sink `usn_m52_sink`; backend `cpal` reported in the state query and the run record |
| Event log, control interface, no network | `usn.eventlog/0` validated by `usn-eventlog` rules (`product/tests/test_headless.py`); no inet socket in the running process (`/proc/PID/fd` against `/proc/net/{tcp,udp,raw}[6]`) |

## 2. Method

Host (not usn-dev; ADR-0021), release build of the Rust core, Godot binary from `~/.local/share/usn-godot/`. `usn-rcsim run --lc LC-1` wraps `gamescope --backend headless --prefer-vk-device 8086:9bc5 -W 1280 -H 720 -r 60 -- godot --display-driver x11 --audio-driver Dummy` (Godot's own audio output off, so only the Rust output runs; Intel UHD 630 iGPU selected as RC-SIM does, `gl_compatibility`). The scene walks the normal user flow (select "play", start) and samples, once per rendered frame, monotonic time, frames delivered and the interpolated clock; a Rust summary is written after N s. Derived values: frame interval = difference of consecutive sample times; drift = least-squares slope of delivered frames over monotonic time against the nominal rate; clock-minus-wall = |interpolated clock − monotonic elapsed| per sample after the first (includes the drift and the sub-buffer interpolation error). The tone is not captured, so no audible-output, latency or A/V offset claim is made. Output device latency is not part of the clock.

## 3. Runs (all invalid)

Every run is **invalid** under RC-SIM v0.1 hygiene: host load by other processes outside the scope was 69–84 % of host CPU (limit 10 %; load average 39–52 on 20 CPUs from parallel agent jobs). No measured-PID or container violations occurred (`violations: []`). Treat all numbers as diagnostic of an overloaded host, not of the product.

| Run (`m52-…`) | Driver | Length | xruns | Frame interval p50 / p99 / max (ms) | Drift (ppm) | \|clock − wall\| p99 / max (ms) | Peak RSS (MiB) | Process CPU (s) | Host non-scope CPU |
|---|---|---|---|---|---|---|---|---|---|
| 20261201T132318 | cpal | 20 s | 0 | 17.4 / 141 / 288 | +273 (first−last estimator) | 2.9 / 6.2 | 181 | 12.7 | 84 % |
| 20261201T132353 | cpal | 30 s | 0 | 18.0 / 149 / 352 | −209 (first−last) | 4.7 / 8.1 | 172 | 16.4 | 78 % |
| 20261201T132428 | null | 30 s | 0 | 18.2 / 168 / 224 | +68 (first−last) | 2.6 / 7.9 | 169 | 20.5 | 84 % |
| 20261201T132613 | cpal | 30 s | 1 | 17.8 / 159 / 233 | −335 (regression) | 25.6 / 34.4 | 173 | 15.0 | 76 % |
| 20261201T132649 | null | 30 s | 10 | 18.4 / 135 / 302 | +103 (regression) | 7.6 / 118.9 | 170 | 11.3 | 69 % |

Clock went backwards in no run. The first-minus-last drift estimator is quantised by the callback size (about ±700 ppm over 30 s); it was replaced by the regression for the last two runs. Under this load the sign and size of the drift are not reproducible, so no drift figure is claimed. The RC-SIM scope peak memory (includes gamescope, X server and the shader caches) was 254–708 MB; it is not a product figure.

## 4. Findings and limits

- The boundary works: no API-compatibility, thread-ownership or FFI-lifetime failure appeared. The control reader is a Rust thread; the audio callback only does atomic stores.
- The 60 fps presentation target was not met under this host load (p50 ≈ 18 ms, p99 135–168 ms); whether it holds on a quiet host or the NUC profile is **unmeasured**. The scene is a few labels, so this says nothing about a note highway.
- xruns: with `cpal` the stall heuristic (callback gap > 2.5× buffer) and the stream error callback counted 0–1 events; the null driver counted 10 late wake-ups under load. The heuristic is not validated against induced xruns (no induced-xrun run was made).
- Not measured: output latency, A/V offset, capture, controller input latency, NUC performance, clean RC-SIM runs. A valid run needs a quiet host (hygiene ≤ 10 %); repeat with `product/tests/measure.py` when no other job runs.
- The cpal PipeWire backend is chosen provisionally for the first integration; the sink was a null sink, so the physical device path is untested.
