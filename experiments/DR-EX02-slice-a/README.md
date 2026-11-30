# DR-EX02 slice A (WP-M1-33): Rust + Bevy + cpal/PipeWire + symphonia + fluent-rs

Disposable spike (ADR-0022): not imported by product or tools; kept shortcuts are listed below. Result and verdict: [docs/evidence/reports/dr-ex02-slice-a.md](../../docs/evidence/reports/dr-ex02-slice-a.md).

| Field | Content |
|---|---|
| served capability | TL-P1/TL-P5 + BZ-14, BZ-17 |
| hypothesis | DR-EX02 / DR-EX03: bundle A renders a note highway + live pitch at 1080p60 in nested Gamescope on the iGPU, with controller input, duplex audio, a translated screen and observable xruns; its dev build runs on the host |
| metric | TL-K5 (indicative), KPI-01.FB, KPI-08 subset, peak RSS (diagnostic) |
| decision rule | bundle stays in the race iff TC01, TC09 and host-runnability pass and xruns are observable |
| timebox | 1 implement job (size S); at most one extension by the cto (DR §5) |
| stop | TC01/TC09 fail, not host-runnable, or xruns not observable -> drop bundle |
| fallback | reserve bundle (RP-02); ML-A9 desktop path |

## Contents
- `src/main.rs` Bevy 0.20.1 app: controller-navigable menu (de/en), 2D note highway, live-pitch cursor, frame-time + audio + pitch report (JSON).
- `src/audio.rs` cpal 0.18.2 native PipeWire host: duplex 48 kHz, symphonia 0.6.1 WAV decode, xrun counters (backend `ErrorKind::Xrun` and app-side callback-gap), capture -> pitch thread.
- `src/pitch.rs` normalised autocorrelation f0 (simplest classical method) with unit tests; `src/i18n.rs` fluent-rs catalogues (`i18n/*.ftl`, German/English plurals) with unit test.
- `scripts/`: `at02.sh` (AT-02 PipeWire null sink as microphone), `vpad.py` (virtual gamepad via `/dev/uinput`), `run-inner.sh` (nested Gamescope 1920x1080@60 -> app), `run.sh` (one run on the host; optional RC-SIM), `sweep.sh` (DR-EX03 quantum sweep + xrun injection), `summarize.py` (Markdown table).

## Reproduce
```
export USN_WORK_DIR=<dir> CARGO_TARGET_DIR=<dir>/target
(cd tools && uv run usn-fixtures generate --set ds-fix-audio)        # DS-FIX WAVs + truth under USN_WORK_DIR/fixtures
# build (container usn-dev, fedora-toolbox:44; once: sudo dnf install rust cargo gcc pkgconf-pkg-config alsa-lib-devel systemd-devel wayland-devel libxkbcommon-devel pipewire-devel clang)
distrobox enter usn-dev -- bash -c 'cd experiments/DR-EX02-slice-a && cargo build --release && cargo test --release'
# measured runs on the HOST, never via distrobox enter (ADR-0021); needs gamescope, PipeWire, /dev/uinput access
experiments/DR-EX02-slice-a/scripts/sweep.sh                          # quanta 64..1024, xrun injection, no-vsync headroom
experiments/DR-EX02-slice-a/scripts/run.sh rcsim256 256 rcsim         # RC-SIM LC-1-like run (usn-rcsim wrapper)
python3 experiments/DR-EX02-slice-a/scripts/summarize.py "$USN_WORK_DIR/runs"
```

## Spike shortcuts (not product-grade)
- Output callback allocates in the input callback (`Vec` per block via `mpsc`); product must use a lock-free ring.
- Song fixture is the 4 s DS-FIX `version-modern` tone render; frame statistics cover 244 frames only.
- Controller tested with a synthetic uinput pad (left stick + South); no physical pad.
- Highway uses plain 2D sprites; no lyrics, no video, no scoring.
