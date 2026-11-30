---
id: dr-ex02-slice-b
evidence: ML-E1/ML-E2 diagnostic (no credit, no threshold); RC-SIM indicative only
wp: WP-M1-35
traces: DR-N10, DR-EX02, DR-EX03, ML-F3, ML-F2 (latency part), DR-TE01..DR-TE05, DR-TC05, DR-TC07, DR-TC09, KPI-08 (subset), R-18, SR-H1.F1, SR-SY-P1
bundle: B (Godot 4.7.2-stable, GDScript; built-in audio, input, translations)
date: 2026-11-30
---

# DR-EX02 / DR-EX03 slice B: Godot 4

Experiment: [experiments/DR-EX02-slice-b/](../../../experiments/DR-EX02-slice-b/README.md) (fields, reproduce commands). Inputs: DS-FIX song `version-modern` (4.04 s, harmonic tone with vibrato, 9 notes; `usn-fixtures generate --set ds-fix-audio`, seed 1), no corpus, no lyrics. Measurement: dev PC, host (not usn-dev; ADR-0021), nested `gamescope --backend headless -W 1920 -H 1080 -r 60` on the Intel UHD 630 iGPU, Godot `gl_compatibility`, X11 display driver, PulseAudio driver (PipeWire pulse layer). Run records: `USN_WORK_DIR/runs/<id>/` (ids below; not committed). All numbers diagnostic. The host was shared with other agent jobs (load average ≈ 17 on 20 CPUs during the RC-SIM runs); numbers carry that noise.

## 1. Gate results and DR-EX02 elements

| Element | Result | Evidence |
|---|---|---|
| TC01 licence | pass | Engine MIT; bundled third-party parts permissive (register row, docs/legal/third-party.md) [DERIVED upstream COPYRIGHT.txt 4.7.2] |
| TC09 Gamescope + controller | pass (nested headless backend; nested on a visible desktop, `--backend wayland/sdl`, not run) | `slice-b-ui`, `slice-b-play` |
| Host-runnability of the dev build (ADR-0021, DR-DX02) | pass | Official prebuilt binary (sha512 checked against release `SHA512-SUMS.txt`), unpacked to `~/.local/share/usn-godot/`, no root, no toolchain, `ldd` without missing libraries, not in a container; `slice_b.py host-check` → `ok: true`. `godot --headless --import` creates the generated `.godot/` cache (gitignored) |
| Note highway 1080p60 in nested Gamescope on the iGPU | pass | `slice-b-play`: 1197 frames in 20 s, frametime p50/p95/p99 = 16.7/16.7/16.7 ms, 1 frame > 20 ms (107 ms max at start-up); adapter Intel UHD 630. Caveat: minimal highway (9 notes per 4 s loop, one voice, `_draw` rectangles with glow layers); no fill-rate-heavy effects, no video |
| DS-FIX song playback | pass | `AudioStreamWAV` from the generated 48 kHz mono WAV, looped gapless |
| AT-02 capture | pass | Song output routed into the AT-02 null sink (`PULSE_SINK`), engine microphone = `usn_at02_mic.monitor` (`PULSE_SOURCE`); 960 512 frames captured in 20 s, 0 capture-buffer discards after the first second |
| Live pitch, simplest classical method | pass | NSDF autocorrelation (12 kHz, 32 ms window, 20 ms hop, parabolic interpolation) on a worker thread in GDScript: 1.2 ms median / 2.4 ms max per estimate, no frame impact. `slice-b-play`: voiced agreement 0.98 against the fixture truth, 245 frames inside notes (≥ 60 ms from note edges) all voiced, 100 % within 50 cents, median |error| 8.7 cents, 0 octave errors. Hit counter on the highway counts frames, not scored notes |
| Duplex audio | pass | Playback and capture run simultaneously from one process, 0 discards, no dropouts in `slice-b-probe` (steady 1 kHz tone, `usn-audio discontinuity`: 0 events). Playback/capture clock drift not measured |
| Observable xruns | **limitation** | Godot exposes no xrun/underrun API: the methods of `AudioServer`, `AudioEffectCapture`, `AudioStreamPlayer`, `AudioStreamPlayback` whose names contain xrun/underrun/overrun/discarded/pushed are `AudioEffectCapture.get_discarded_frames` and `get_pushed_frames` (capture ring overflow only). Induced 200 ms engine stall (`SIGSTOP`, `slice-b-probe-xrun`): the capture-discontinuity method flagged one dropout of 8192 samples (171 ms); engine-side discards 0; `pw-top` ERR 0 for the engine's pulse-layer streams and the AT-02 sink. Xruns are observable by capture discontinuity only (DR-EX03 fallback) |
| Controller navigation | pass | `slice-b-ui`: virtual Xbox-360-class gamepad (`/dev/uinput`, USB 045e:028e) → Godot id 1: D-pad Down (focus Play → Language), A (locale de), A (locale en), D-pad Up, A (start playing): 6/6 steps, 7 pad events seen by the engine. A physical flight-rudder device (id 0) was also present |
| One de/en screen via the bundle's i18n | pass | `.po` catalogues (`en.po`, `de.po`) loaded by `locale/translations`, runtime switch `TranslationServer.set_locale`: "Play"/"Spielen", "Language: en"/"Sprache: de". Plurals, number/date formatting and hard-coded-string detection (KPI-09) not tested |
| DR-EX03 quantum sweep | done | §2 |
| Indicative `usn-rcsim` run (LC-1-like) | PID-in-scope pass; both runs invalid for host hygiene | §3 |

## 2. DR-EX03: quantum and latency sweep

Method: PipeWire `clock.force-quantum` Q (restored to 0 afterwards) × two 12 s runs per setting: `play` (song as microphone signal, pitch analysis) and `probe` (steady 1 kHz tone, monitor recorded by `usn-audio` and analysed with `usn-audio discontinuity`). Second block: engine output latency (`--audio-output-latency`) at Q = 256. "Pitch delay" = offset of the detected-pitch voiced mask against the truth that maximises agreement (5 ms grid): sum of capture path, half the 32 ms window and stamping error; not a calibrated KPI-01 latency. Sweep file: `slice-b-sweep-1796022207`.

| Graph quantum | Engine out latency ms (set → reported) | Engine stream QUANT out/in | Play: frames / p99 ms / >20 ms | Pitch: delay ms / voiced agreement / ≤50 ct | Tone dropouts (start s, samples) | pw-top ERR | Run ids |
|---|---|---|---|---|---|---|---|
| 128 | default → 27 | 512/1024 | 716 / 16.7 / 3 | 75 / 0.973 / 1.0 | (1.76, 512), (9.3, 512) | 0 | `slice-b-q128-ldef-play-1796021961`, `slice-b-q128-ldef-probe-1796021974` |
| 256 | default → 32 | 512/1024 | 716 / 17.0 / 3 | 80 / 0.98 / 1.0 | none | 0 | `slice-b-q256-ldef-play-1796021988`, `slice-b-q256-ldef-probe-1796022001` |
| 512 | default → 28 | 512/1024 | 719 / 16.7 / 2 | 35 / 0.908 / 0.979 | none | 0 | `slice-b-q512-ldef-play-1796022015`, `slice-b-q512-ldef-probe-1796022028` |
| 1024 | default → 35 | 512/1024 | 714 / 26.3 / 12 | 80 / 0.96 / 1.0 | none | 0 | `slice-b-q1024-ldef-play-1796022043`, `slice-b-q1024-ldef-probe-1796022056` |
| 2048 | default → 43 | 512/1024 | 718 / 16.7 / 1 | 70 / 0.905 / 1.0 | (2.81, 2048) | 0 | `slice-b-q2048-ldef-play-1796022070`, `slice-b-q2048-ldef-probe-1796022083` |
| 256 | 5 → 14 | 256/1024 | 716 / 20.0 / 6 | 75 / 0.975 / 1.0 | (4.13, 512) | 0 | `slice-b-q256-l5-play-1796022097`, `slice-b-q256-l5-probe-1796022111` |
| 256 | 10 → 24 | 512/1024 | 716 / 16.8 / 3 | 70 / 0.977 / 1.0 | none | 0 | `slice-b-q256-l10-play-1796022126`, `slice-b-q256-l10-probe-1796022139` |
| 256 | 20 → 51 | 4800/1024 | 715 / 19.6 / 7 | 70 / 0.962 / 1.0 | none | 0 | `slice-b-q256-l20-play-1796022153`, `slice-b-q256-l20-probe-1796022166` |
| 256 | 40 → 95 | 3136/1024 | 718 / 18.6 / 5 | 120 / 0.968 / 1.0 | none | 0 | `slice-b-q256-l40-play-1796022180`, `slice-b-q256-l40-probe-1796022194` |

Findings:
- The graph quantum is honoured (driver node QUANT = Q for 128..2048), but the engine's own PulseAudio streams keep their buffers: playback stream 512 frames and capture stream 1024 frames at the default setting, independent of Q. The engine-side lever is the output latency setting (reported output latency 14 ms at 5 ms requested, 24 ms at 10, 51 ms at 20, 95 ms at 40; the playback stream QUANT then jumps to 256/512/4800/3136). The capture side showed no setting.
- Pitch delay stayed at 70–80 ms from Q = 128 to 2048 (35 ms at Q = 512 is an estimator outlier: agreement 0.91, flat over lags; 120 ms at 40 ms output latency): the input path, not the graph quantum, dominates. KPI-01.FB F is not judged here.
- Frametimes were unaffected by Q and latency (p99 16.7–20 ms; the Q = 1024 play run had 12 frames > 20 ms, host noise).
- Three of nine steady-tone captures contained quantum-sized dropouts (Q = 128: two of 512 samples; Q = 2048: one of 2048; 5 ms output latency: one of 512) while `pw-top` ERR stayed 0 for the engine and AT-02 nodes. Cause (engine underrun or host scheduling on a shared, non-RT machine) is not separable with these tools; the discontinuity method sees what ERR does not.
- Device timestamps: only `AudioServer.get_output_latency()` and `get_time_since_last_mix()` (output side); no input device timestamps.

## 3. RC-SIM (indicative, no credit)

`usn-rcsim run --lc LC-1` around the harness (gamescope, engine, `pw-cat` and the Python driver all inside the scope; iGPU variables applied by the wrapper, `--prefer-vk-device` set from them):

| Run | PID-in-scope | Violations | Host hygiene (non-scope CPU, limit 10 %) | Valid | Frametime p50/p95/p99 ms (frames > 20 ms) | Pitch ≤ 50 ct |
|---|---|---|---|---|---|---|
| `slice-b-rcsim-lc1` (inner `slice-b-rcsim-play`) | 164 samples, in scope | none | 16.8 % host, 31.0 % on the scope's CPUs | no (exit 3) | 16.7 / 18.1 / 28.7 (33 of 1176) | 1.0 |
| `slice-b-rcsim-lc1-b` (inner `slice-b-rcsim-play-b`) | in scope | none | 23.5 % host, 39.4 % on the scope's CPUs | no (exit 3) | 16.7 / 27.0 / 63.5 (96 of 1074) | 1.0 |

Cause of invalidity: host hygiene (other agent jobs on the dev PC), not host-runnability or TC07: the product ran, stayed in the scope and produced results. Under the 4-core/200 % quota the highway still held 60 fps at the median and live pitch was unaffected; tail frames degrade under the quota plus host noise. A hygiene-valid repeat belongs to a quiet host window and the DR-AD01 comparison with slice A.

Peak RSS 182 MB, process CPU 2.4 s per 20 s (≈ 12 % of one core) unscoped (`slice-b-play`).

## 4. Other findings

- **Gamescope device selection**: with the RC-SIM iGPU variables (`DRI_PRIME`, `MESA_VK_DEVICE_SELECT`) alone, Godot rendered on the Intel GPU but Gamescope's compositor stayed on the discrete GPU: ≈ 40 fps (p50 18.5–20 ms, p95 52–57 ms, three runs, ids not kept). With `--prefer-vk-device VENDOR:DEVICE` the highway holds 60 fps. The wrapper's exported variables are not sufficient for a nested Gamescope run; the harness adds the flag. Input to the RC-SIM/DR-AD01 notes.
- **Gamepad bindings**: Godot 4.7.2 has no default gamepad binding on `ui_accept` (`ui_accept_has_joy_default: false` in every run); D-pad focus navigation works out of the box. A/B bindings added in code must use `device = -1`; with the default device 0 the press of pad id 1 did not activate the button.
- `RenderingServer.frame_post_draw` did not fire in this setup; screenshots wait two process frames instead. A plain X11 window outside Gamescope captured a blank frame (not investigated; not the target path).
- The AT-02 sink is host-global: other jobs using `usn_at02_mic` concurrently produce phase events in tone captures (seen in two induced runs); runs here were repeated or filtered by looking at dropouts only.
- GDScript is adequate for one pitch estimator at 20 ms hop on a worker thread (1.2 ms); multi-voice or hop ≤ 5 ms would approach a native extension (TC07 note for DR-AD01).

## 5. Decision rule (docs/planning/milestone-01.md WP-M1-35)

Bundle B stays in the race iff TC01, TC09 and host-runnability pass and xruns are observable: TC01, TC09 (nested headless) and host-runnability pass; xruns are observable only through the DR-EX03 fallback (capture discontinuity), not through the library. [PROPOSAL] keep bundle B, record the xrun limitation as a DR-AD01 criterion (a native audio sidecar or extension would change TC07/TC05); the verdict belongs to WP-M1-37 and the cto together with slice A.

## 6. Reproduce

See the experiment README. Gate script: `scripts/check.sh`; the harness is not part of the gate (experiments are never imported by tools, ADR-0022).
