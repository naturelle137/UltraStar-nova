---
id: wp-m1-52-integration
evidence: ML-E1/ML-E2 diagnostic (no credit, no threshold); RC-SIM only (rc-sim/0.2-uncalibrated), six hygiene-valid runs of the fixture-tone app shell (§3.1)
wp: WP-M1-52
traces: DR-AD01, DR-N18, DR-SUB01, DR-SUB15, DR-IF10, DR-AP03, ADR-0028, R-26
stack: Godot 4.7.2-stable (official binary, GDScript scene) + gdext 0.5.6 (API 4.6, runtime 4.7.2) + Rust core (`product/core`) + cpal 0.18.2 PipeWire backend
date: 2026-12-05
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

## 3. Runs

### 3.1 Hygiene-valid RC-SIM runs, 2026-12-05 (#335)

Dev-PC RC-SIM values of an uncalibrated profile. No threshold is judged, no NUC or calibrated-hardware claim, no maturity credit.

Environment: dev PC (i9-10900K, 20 CPUs, Bazzite, kernel 7.3.5-ogc3.1.fc45, KDE Plasma session running), iGPU `8086:9bc5` (dGPU hidden from Vulkan by the device selection), profile `rc-sim/0.2-uncalibrated` with ballast (recorded share 0.50–0.501 in every run); product at commit 71aae16, release build (rustc 1.100.0 in usn-dev, `libusn_gdext.so` SHA-256 `1c010139ac82793d28b1d3585af91bf72cb07b0837bd055bbc38d2bcdbc3106e`), Godot 4.7.2-stable, gamescope 3.17.0-ogc1+, PipeWire 1.6.11.

Method: §2, `product/tests/measure.py --seconds 30 --lc LC-1` (cpal, private null sink `usn_m52_sink`, headless gamescope 1280×720 at 60 Hz) on the host, one run at a time under the RC-SIM host lock. `LC-1` is only the record label: the run has the fixture tone and no 1080p display, song, microphone, live pitch or scoring (metrics.md §2.4). Window: scheduler quiet-host window from 17:33 CET (no new agent jobs admitted); nothing was frozen or stopped, and one agent job of another project kept running tests in its toolbox. A run was started when host busy and busy on CPUs 2–5 + 12–15 over the preceding 5 s were both ≤ 7 %. Sampling ended after five valid runs; run 7 was added for the cross-check below. All 7 runs started are listed; each exited 0 with no PID or container violation. Records carry the #384 fix.

| # | Run directory / RC-SIM run | Host non-scope (%) | Group non-scope (%) | Verdict |
|---|---|---:|---:|---|
| 1 | `m52-20261205T174034` / `rcsim-20261205T164034Z-2750230` | 21.79 | 14.74 | invalid (host, group) |
| 2 | `m52-20261205T174115` / `rcsim-20261205T164116Z-2752068` | 0.08 | 0.00 | valid |
| 3 | `m52-20261205T174207` / `rcsim-20261205T164207Z-2752901` | 0.12 | 0.00 | valid |
| 4 | `m52-20261205T174243` / `rcsim-20261205T164244Z-2753364` | 0.32 | 0.00 | valid |
| 5 | `m52-20261205T174320` / `rcsim-20261205T164320Z-2753927` | 0.16 | 0.00 | valid |
| 6 | `m52-20261205T174356` / `rcsim-20261205T164356Z-2754399` | 3.25 | 0.24 | valid |
| 7 | `m52-20261205T174504` / `rcsim-20261205T164504Z-2760255` | 5.49 | 0.12 | valid |

Values of the valid runs (run 1 is invalid; its values are not evidence). Definitions: §2.

| # | Clock steps backwards | xruns | Frame interval p50 / p99 / max (ms) | Frames / sampled time (s) | Drift (ppm) | \|clock − wall\| p99 / max (ms) | Product peak RSS (MiB) | Product process CPU (s) | Scope peak memory (MiB) |
|---|---:|---:|---|---|---:|---|---:|---:|---:|
| 2 | 0 | 0 | 16.8 / 19.6 / 21.8 | 1798 / 29.94 | +4.5 | 2.9 / 4.2 | 179 | 1.2 | 255 |
| 3 | 0 | 0 | 17.7 / 20.6 / 22.8 | 1798 / 29.95 | −3.8 | 4.3 / 5.4 | 179 | 1.2 | 251 |
| 4 | 0 | 0 | 17.3 / 20.6 / 22.7 | 1798 / 29.95 | −1.6 | 3.6 / 4.4 | 179 | 1.2 | 254 |
| 5 | 0 | 0 | 16.7 / 20.3 / 30.7 | 1799 / 29.96 | +0.2 | 3.8 / 4.9 | 179 | 1.2 | 250 |
| 6 | 0 | 0 | 18.5 / 21.2 / 30.0 | 1799 / 29.96 | +3.0 | 4.3 / 5.1 | 179 | 1.3 | 254 |
| 7 | 0 | 0 | 17.4 / 20.4 / 21.9 | 1799 / 29.96 | −4.1 | 3.9 / 4.7 | 179 | 1.2 | 251 |

Hygiene cross-check (run 7): per-process CPU time of every process outside the scope except the RC-SIM harness, sampled each second over a 41.2 s span enclosing the run, was 43.9 CPU s = 5.32 % of 20 CPUs (40.6 s of it the other job's Godot process, 1.2 s the sampler); the record says 5.49 %. The spans differ and processes living shorter than 1 s can be missed, so this supports the host figure and does not replace it. The group figure was not cross-checked; it is floored at 0, so 0.00 means the `/proc/stat` time of those CPUs did not exceed the scope's cgroup time.

### 3.2 Invalid RC-SIM attempts, 2026-12-03/04 (#335), no values

No run meets metrics.md §2.2 (non-scope use ≤ 10 % of all host CPUs and of CPUs 2–5 + 12–15), so no product value is reported. Clock monotonicity, xruns, frame pacing and drift were recorded in each run record and are not evidence.

Environment: dev PC (i9-10900K, 20 CPUs, Bazzite, kernel 7.3.5-ogc3.1.fc45, KDE Plasma session running), iGPU `8086:9bc5`, profile `rc-sim/0.1.1-uncalibrated`; product at commit 776c8ab, release build (rustc 1.100.0 in usn-dev, `libusn_gdext.so` SHA-256 `f382c0d02edcd70d43011585786135ab60cafd7a5210ba104d50e593a60e0387`), Godot 4.7.2-stable, gamescope 3.17.0-ogc1+, PipeWire 1.6.11. No NUC or calibrated-hardware claim.

Method: §2, `product/tests/measure.py --seconds 30 --lc LC-1` (cpal, private null sink, headless gamescope 1280×720 at 60 Hz) on the host. `LC-1` is only the record label: the run has the fixture tone and no 1080p display, song, microphone, live pitch or scoring (metrics.md §2.4). Window: scheduler quiet-host window 2026-12-03 23:26 to 2026-12-04 00:11 CET (no new agent jobs admitted, running ones continued; nothing paused or frozen); run 22 followed it. A run was started when host busy over the preceding 5 s was ≤ 8 % (runs 1–2), ≤ 14 % (runs 3–10) or ≤ 9 % (runs 11–21); run 22 had no gate and sampled per-process CPU. All 22 runs started are listed; each exited 0 with no PID or container violation.

Host figure: these records were written without the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix, so `hygiene.host_nonscope_pct` reads too low ([double-subtracted scope CPU](README.md#rc-sim-records-with-double-subtracted-scope-cpu)). Corrected = recorded + `100 × scope.cpu_usage_s / (20 × wall_s)` (about 9.9 points here). The tool marked 15 runs valid; all of them exceed 10 % when corrected. The group figure is unaffected.

| # | Run directory / RC-SIM run | Host recorded (%) | Host corrected (%) | Group (%) | Tool verdict | Verdict (failed limit) |
|---|---|---|---|---|---|---|
| 1 | `m52-20261203T234653` / `rcsim-20261203T224653Z-282243` | 8.77 | 18.60 | 14.15 | invalid | invalid (host, group) |
| 2 | `m52-20261203T235520` / `rcsim-20261203T225520Z-295246` | 5.15 | 15.02 | 10.48 | invalid | invalid (host, group) |
| 3 | `m52-20261203T235717` / `rcsim-20261203T225717Z-300103` | 4.42 | 14.27 | 10.71 | invalid | invalid (host, group) |
| 4 | `m52-20261203T235759` / `rcsim-20261203T225759Z-301059` | 4.45 | 14.36 | 11.57 | invalid | invalid (host, group) |
| 5 | `m52-20261203T235840` / `rcsim-20261203T225840Z-302191` | 3.15 | 13.02 | 7.47 | valid | invalid (host) |
| 6 | `m52-20261203T235921` / `rcsim-20261203T225921Z-303080` | 4.92 | 14.78 | 11.20 | invalid | invalid (host, group) |
| 7 | `m52-20261204T000003` / `rcsim-20261203T230003Z-304664` | 3.79 | 13.70 | 9.49 | valid | invalid (host) |
| 8 | `m52-20261204T000044` / `rcsim-20261203T230044Z-305510` | 3.90 | 13.73 | 9.49 | valid | invalid (host) |
| 9 | `m52-20261204T000126` / `rcsim-20261203T230126Z-306240` | 3.36 | 13.24 | 8.91 | valid | invalid (host) |
| 10 | `m52-20261204T000207` / `rcsim-20261203T230207Z-306848` | 3.30 | 13.19 | 8.88 | valid | invalid (host) |
| 11 | `m52-20261204T000345` / `rcsim-20261203T230345Z-309240` | 3.63 | 13.53 | 9.84 | valid | invalid (host) |
| 12 | `m52-20261204T000427` / `rcsim-20261203T230427Z-309699` | 3.10 | 13.00 | 9.21 | valid | invalid (host) |
| 13 | `m52-20261204T000508` / `rcsim-20261203T230508Z-310431` | 3.15 | 13.02 | 7.92 | valid | invalid (host) |
| 14 | `m52-20261204T000550` / `rcsim-20261203T230550Z-310998` | 3.29 | 13.17 | 9.97 | valid | invalid (host) |
| 15 | `m52-20261204T000631` / `rcsim-20261203T230631Z-311807` | 3.62 | 13.54 | 11.82 | invalid | invalid (host, group) |
| 16 | `m52-20261204T000712` / `rcsim-20261203T230712Z-312476` | 3.31 | 13.21 | 9.91 | valid | invalid (host) |
| 17 | `m52-20261204T000754` / `rcsim-20261203T230754Z-312993` | 3.72 | 13.60 | 10.37 | invalid | invalid (host, group) |
| 18 | `m52-20261204T000836` / `rcsim-20261203T230836Z-313780` | 2.97 | 12.86 | 8.45 | valid | invalid (host) |
| 19 | `m52-20261204T000918` / `rcsim-20261203T230918Z-314297` | 2.71 | 12.61 | 7.35 | valid | invalid (host) |
| 20 | `m52-20261204T000959` / `rcsim-20261203T230959Z-315004` | 3.08 | 12.97 | 9.18 | valid | invalid (host) |
| 21 | `m52-20261204T001040` / `rcsim-20261203T231040Z-315486` | 2.72 | 12.62 | 9.47 | valid | invalid (host) |
| 22 | `m52-20261204T001139` / `rcsim-20261203T231139Z-316507` | 3.33 | 13.23 | 8.67 | valid | invalid (host) |

Source of the non-scope load, per-process CPU time over 18 s inside run 22 (CPU s): `plasmashell` 17.3, `baloo_file` 11.2, `kwin_wayland` 10.0, RC-SIM harness (subtracted by the check) 4.3, each kernel worker about 0.5; scope processes 35.9. A 15 s sample just after run 22 with no measurement running: `plasmashell` 0.94, `kwin_wayland` 0.60, `baloo_file` 0.26 CPUs, together 1.80 CPUs = 9.0 % of 20. In that window the desktop session alone therefore took most of the 10 % budget [HYPOTHESIS: a valid run needs this load absent; why `plasmashell` used about one CPU was not analysed].

### 3.3 Invalid RC-SIM attempts, 2026-12-04 09:01–09:03 CET (#335), no values

Records with the #384 fix, profile `rc-sim/0.1.1-uncalibrated`, product commit 3bdb4db, `libusn_gdext.so` SHA-256 `02d6b618a10aab580760c0f95b949d2fc4b85d4aa5e4538b55b7a6389769c496`, otherwise §2 with 30 s runs. The other HQ job units and the scheduler were frozen for the window and thawed afterwards; compiler processes in a separately scoped toolbox kept running. Each command exited 0 with no violation.

| Run directory / RC-SIM run | Host non-scope (%) | Group non-scope (%) | Verdict |
|---|---:|---:|---|
| `m52-20261204T090101` / `rcsim-20261204T080101Z-3995350` | 30.35 | 28.17 | invalid (host, group) |
| `m52-20261204T090132` / `rcsim-20261204T080132Z-3996510` | 89.04 | 81.19 | invalid (host, group) |
| `m52-20261204T090206` / `rcsim-20261204T080206Z-3998781` | 63.88 | 55.63 | invalid (host, group) |

### 3.4 Invalid diagnostic runs, 2026-12-01 (first integration)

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
- In the valid runs (§3.1) the scene delivered 1798–1799 frames in about 29.95 s (mean interval 16.66–16.67 ms) with p99 19.6–21.2 ms and max 30.7 ms. No frame-pacing threshold is judged. Under the overload of §3.4 p99 was 135–168 ms. The scene is a few labels, so this says nothing about a note highway; NUC behaviour is **unmeasured**.
- Clock and drift in §3.1 are against a PipeWire null sink, which has no hardware sample clock: the drift figures say nothing about a physical output device.
- xruns: with `cpal` the stall heuristic (callback gap > 2.5× buffer) and the stream error callback counted 0–1 events; the null driver counted 10 late wake-ups under load. The heuristic is not validated against induced xruns (no induced-xrun run was made).
- Not measured: output latency, A/V offset, capture, controller input latency, NUC performance, the LC-1 load itself (1920×1080, song, microphone, live pitch, scoring).
- A cold `godot --import` of the product aborts after registering the extension, and `product/build.sh` hides it ([#381](https://github.com/naturelle137/UltraStar-nova/issues/381)).
- The cpal PipeWire backend is chosen provisionally for the first integration; the sink was a null sink, so the physical device path is untested.
