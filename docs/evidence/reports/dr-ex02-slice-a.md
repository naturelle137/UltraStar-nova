---
id: dr-ex02-slice-a
evidence: ML-E1 + ML-E2 (diagnostic; RC-SIM run invalid, no credit)
wp: WP-M1-33
bundle: A (Rust + Bevy 0.20.1 + cpal 0.18.2 PipeWire host + symphonia 0.6.1 + fluent-bundle 0.16.0)
---

# DR-EX02 slice A: verdict and measurements

Spike: `experiments/DR-EX02-slice-a/` (README: experiment fields, reproduce command). Input: DS-FIX `version-modern` (seed 1, synthetic tone render, no corpus, no lyrics); AT-02 virtual microphone (PipeWire null sink monitor fed by `pw-play`). Runs: host PC (Intel i9-10900K, iGPU Intel UHD 630 selected, AMD RX 6900 XT present and not used), release build, nested Gamescope 1920x1080@60, Fifo present. Run ids `dr-ex02-a-*` in the job's `USN_WORK_DIR/runs/` (job-local; numbers copied below). Evidence level: diagnostic (ML-E1/ML-E2); RC-SIM only indicative and invalid (below). Not a DR-AD01 decision (WP-M1-37, cto).

## 1. Verdict per DR-EX02 element

| Element | Result | Evidence |
|---|---|---|
| TC01 licence | pass | register rows in docs/legal/third-party.md (MIT/Apache-2.0, MPL-2.0 for symphonia); transitive crates not screened (ADR-0027: SBOM at DR-AD01) |
| Note highway 1080p60, nested Gamescope, iGPU | pass | Gamescope selects UHD 630; app adapter UHD 630 / Vulkan / Intel; 60.0 fps, p99 16.9-17.3 ms, max 17.0-19.7 ms, 0 of 244 frames >20 ms at quanta 64-1024; no-vsync headroom 214 fps (p99 9.0 ms). 2D sprites only, 4 s song |
| Duplex audio (output song + AT-02 capture) | pass | cpal PipeWire host, 48 kHz f32, callback = requested quantum (64/128/256/512/1024 frames), 0 gap events at all quanta on RC-DEV |
| Live pitch (autocorrelation) | pass (diagnostic) | ~200 voiced frames vs truth: median 6.2-7.6 cents, 97-100 % within 50 cents (lag from AT-02 start offset scan) |
| Controller navigation (TC09) | pass, limited | synthetic uinput pad (Xbox-360 id 045e:028e): left stick Y + South drive menu, start song. D-pad (BTN_DPAD / hat) was not mapped by gilrs for the synthetic device and is untested; no physical pad |
| One de/en screen via fluent-rs | pass | locale switch en->de by controller recorded in all runs; unit test: German/English plural selectors (`1 Note voraus`, `3 Noten voraus`) |
| Xruns observable (DR-EX03) | pass with limitation | app-side callback-gap counter caught the injected 60 ms output stall (1 gap event, max gap 60.1 ms, run `stall-q128`). cpal's backend `ErrorKind::Xrun` (PipeWire clock flag) did not fire and the PipeWire `pw-top` ERR column of the app nodes stayed 0: backend-reported xruns are not validated for callback stalls. DR-EX03 fallback applies: measure via discontinuity/gap, limitation recorded |
| Host-runnable dev build (TC07, ADR-0021) | pass, with conditions | built in `usn-dev` (Fedora 44, glibc 2.43, distro `rust`/`cargo` 1.100 plus `-devel` packages by `sudo dnf`); binary (94 MB release) runs unmodified on the host (glibc 2.44; `ldd`: libasound, libpipewire, libudev, libwayland resolved from host). The host itself has no Rust toolchain or ALSA/udev headers; a host-side user toolchain was not tried (`curl | sh` rustup install blocked in this job's sandbox) |
| RC-SIM run (LC-1-like) | invalid (hygiene), PID-in-scope pass | `rcsim-20261130T071242Z-2153996` (earlier tries `…T070608Z-2136870`, `…T070720Z-2140333`): `violations: []` (all PIDs in scope: gamescope, app, pw-play), exit 0, but non-scope CPU 19.4 % of host / 34.4 % of the product CPU group (limit 10 %). Cause: a concurrent RC-SIM job (another job's `usn.rcsim _kernel`) and `llama-server` on the same host, not host-runnability or TC07 |

Decision rule (WP-M1-33): TC01, TC09 and host-runnability pass and xruns are observable (via gap detection) -> bundle A stays in the race. Open conditions for DR-AD01: backend-reported xruns unvalidated; physical-controller test; host-side toolchain path; Bevy API churn (TC05, desk rating in stack-shortlist.md).

## 2. DR-EX03 quantum sweep (RC-DEV, idle host, iGPU, 244 play frames)

| run | quantum req→cb frames | out/in reported latency ms | backend xruns | gap events out/in | max gap ms out/in | fps | p99 ms | max ms | frames >20 ms | pitch median \|cents\| / ≤50 c | peak RSS kB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| q64 | 64→64 | 2.7/1.3 | 0 | 0/0 | 1.8/1.8 | 60.0 | 16.9 | 17.0 | 0/244 | 7.6 / 97 % | 141560 |
| q128 | 128→128 | 5.3/2.7 | 0 | 0/0 | 2.9/3.1 | 60.0 | 17.3 | 19.7 | 0/244 | 7.5 / 97 % | 142040 |
| q256 | 256→256 | 10.7/5.3 | 0 | 0/0 | 5.5/6.0 | 60.0 | 17.0 | 17.6 | 0/244 | 6.2 / 100 % | 141176 |
| q512 | 512→512 | 21.3/10.7 | 0 | 0/0 | 10.7/10.8 | 60.0 | 17.1 | 17.2 | 0/244 | 6.3 / 98 % | 140200 |
| q1024 | 1024→1024 | 42.7/21.3 | 0 | 0/0 | 21.5/21.5 | 60.0 | 17.0 | 17.5 | 0/244 | 6.2 / 100 % | 140800 |
| stall-q128 (60 ms stall injected) | 128→128 | 5.3/2.7 | 0 | 1/0 | 60.1/2.8 | 60.0 | 17.1 | 18.9 | 0/247 | 7.0 / 97 % | 141412 |
| novsync q256 | 256→256 | 10.7/5.3 | 0 | 0/0 | 8.7/6.6 | 214.4 | 9.0 | 10.6 | 0/945 | 6.2 / 99 % | 141344 |
| rcsim256 (INVALID, indicative only) | 256→256 | 10.7/5.3 | 0 | 2/0 | 23.3/12.2 | 55.4 | 46.1 | 60.1 | 68/231 | 6.1 / 99 % | 132456 |

A clean re-run of q256 after removing a stale duplicate AT-02 node (pre-existing during the sweep, same sink name) gave the same picture: 0 xruns/gaps, pitch 7.4 cents median / 97 % within 50 cents, 60.0 fps, 1 of 244 frames >20 ms (max 23.1 ms, host busy).

Latency columns are backend-reported (playback-minus-callback / callback-minus-capture instants; AT-02 fallback, no device loopback, KPI-01 not credited). Stable duplex without gap events down to a 64-frame quantum (1.3 ms at 48 kHz) on an idle host and the hardware sink. Frame times are diagnostic only (ANA-56). Peak RSS is VmHWM of the app process (diagnostic, TL-K8); Gamescope not included.

## 3. Findings for DR-AD01 / follow-up

- wgpu/Bevy ignored `MESA_VK_DEVICE_SELECT`/`DRI_PRIME` recorded by `usn-rcsim` and picked the discrete AMD GPU; `WGPU_ADAPTER_NAME=Intel` selects the iGPU (set in `run-inner.sh`). Any wgpu-based bundle needs this in the run harness; verify via the app's reported adapter, not the variables.
- RC-SIM LC-1 with a Bevy + Gamescope workload under the 200 % quota (4 cores x 0.5, uncalibrated profile) misses 60 fps (p99 46 ms) in the invalid run; indicative only, repeat on a quiet host before any use.
- PipeWire quantum is honoured per stream via cpal `BufferSize::Fixed`; no global PipeWire configuration was changed. The AT-02 null sink was created and unloaded per run.
- Not measured: KPI-01.FB feedback latency (needs AT-03 or t_play validation), TC07 harness callability of codec/scoring core, packaging, TC02.
